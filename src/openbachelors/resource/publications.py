import asyncio
from concurrent.futures import ThreadPoolExecutor
from dataclasses import asdict, dataclass
from functools import lru_cache
from hashlib import sha256
import json
import logging
import os
from pathlib import Path
import re
from tempfile import NamedTemporaryFile
from threading import Event, Lock
from types import MappingProxyType
from typing import Mapping

from .. import features
from ..features.base import check_distinct, check_key_overlap
from ..util import startup_progress
from ..util.helper import get_asset_filename, is_valid_asset_filename, is_valid_res_version
from .inputs import (
    AssetInput, Digest, InvalidResource, ObjectRef, ResourceCache, ResourceUnavailable, acquisition_lock,
    copy_published_file, run_file_operation,
)
from .patch import MemberIdentity
from .state import record_warning
from ..util.windows_sharing import retry_windows_sharing as _retry_windows_sharing


MANIFEST = "hot_update_list.json"
logger = logging.getLogger(__name__)
RESOURCE_SETTING_KEYS = {
    "pool-schedules": ("gachaSchedule", "gachaPending"),
    "weekly-supply": ("weeklySupply",),
    "side-story-reopen": ("sideStoryReopen",),
    "growth-cost": ("growthCost",),
    "garrison-editions": ("garrisonEditions",),
    "custom-operators": ("customOperators", "customOperatorFiles"),
}
APPLIED_RESOURCE_DRAFT = "appliedResourceDraft"
# Keys the hubs write into publication settings beyond the requested ones; a feature key may not touch them.
BUILT_IN_EFFECTIVE_KEYS = frozenset((
    "sideStoryReopenReason", "listedEvents", "listedEventReasons", "wokenEvents",
    "activeCrisisSeason", "cosmeticCovers", "cosmeticReasons", "cosmeticTab", "cosmeticTabReason", "cosmeticCoverReasons",
    "cosmeticCoverState", "gachaPoolIds", "gachaInertiaPoolIds", "roguelikeMonthInertia", "campaignInertia", "growthCostEffective",
    "growthCostReason", "classicIcons", "generatorFingerprint", "garrisonArchives", "garrisonMissing", "garrisonInstalled",
    "garrisonChosen", "filledTables",
    APPLIED_RESOURCE_DRAFT,
    "customOperatorReason", "customOperatorIds", "customOperatorFiles",
))
_FEATURE_DEFAULTS = {f.setting.key: f.setting.default for f in features.FEATURES if f.setting}
_RESERVED_KEYS = (
    *(key for keys in RESOURCE_SETTING_KEYS.values() for key in keys), "rogueRepair", "crisis", "generatorFingerprint",
)
check_distinct("key", _FEATURE_DEFAULTS, _RESERVED_KEYS)
check_key_overlap(_FEATURE_DEFAULTS, (*_RESERVED_KEYS, *BUILT_IN_EFFECTIVE_KEYS))
RESOURCE_SETTING_KEYS.update({f.setting.scope: (f.setting.key,) for f in features.FEATURES if f.setting})
POOL_SETTING_KEYS = RESOURCE_SETTING_KEYS["pool-schedules"]
TRANSPORT_STORE_WORKERS = 8


class ResourcePublicationError(ValueError):
    pass


class ResourceRevisionConflict(ResourcePublicationError):
    pass


@dataclass(frozen=True)
class FrozenDownload:
    name: str
    size: int
    members: tuple[MemberIdentity, ...]
    base_version: str | None
    ref: ObjectRef | None


@dataclass(frozen=True)
class FrozenResources:
    version: str
    digest: str
    descriptor: str
    base_version: str
    manifest: Path
    files: Mapping[str, FrozenDownload]
    cache: ResourceCache


@dataclass(frozen=True)
class ActiveResources:
    revision: int
    version: str
    digest: str
    descriptor: str
    settings: dict
    job_id: str
    previous_version: str | None = None


@dataclass(frozen=True)
class ResourceSettingsDraft:
    revision: int
    changes: dict
    # Older drafts used None for a replacement of the entire pool schedule.
    pool_ids: tuple[str, ...] | None = ()


def changed_resource_settings(active, desired):
    changes = {
        key: desired[key]
        for keys in RESOURCE_SETTING_KEYS.values()
        if any(active.get(key, _FEATURE_DEFAULTS.get(key)) != desired.get(key) for key in keys)
        for key in keys
        if key in desired
    }
    # A partial publication can consume the draft without installing all requested editions.
    if set(desired.get("garrisonEditions", ())).difference(active.get("garrisonInstalled", ())):
        changes["garrisonEditions"] = desired["garrisonEditions"]
    return changes


def pool_selection(settings, pool_id):
    return tuple(settings.get(key, {}).get(pool_id) for key in POOL_SETTING_KEYS)


def rebase_pool_settings(active, changes, pool_ids):
    rebased = {key: value for key, value in changes.items() if key not in POOL_SETTING_KEYS}
    if not pool_ids:
        return rebased
    for key in POOL_SETTING_KEYS:
        selected = active.get(key, {}).copy()
        saved = changes.get(key, {})
        for pool_id in pool_ids:
            if pool_id in saved:
                selected[pool_id] = saved[pool_id]
            else:
                selected.pop(pool_id, None)
        rebased[key] = selected
    return rebased


def check_digest(value):
    if not isinstance(value, str) or re.fullmatch(r"[0-9a-f]{64}", value) is None:
        raise ResourcePublicationError("Expected a full resource publication digest")


def check_version(version):
    if not isinstance(version, str) or not version or not is_valid_res_version(version):
        raise ResourcePublicationError("Invalid resource publication version")


def json_bytes(data):
    return json.dumps(data, ensure_ascii=False, sort_keys=True, allow_nan=False, separators=(",", ":")).encode()


def write_atomic(path, contents):
    path.parent.mkdir(parents=True, exist_ok=True)
    with NamedTemporaryFile(dir=path.parent, suffix=".partial", delete=False) as stream:
        temporary = Path(stream.name)
    try:
        with temporary.open("wb") as stream:
            stream.write(contents)
            stream.flush()
            os.fsync(stream.fileno())
        replace_record(temporary, path)
    finally:
        temporary.unlink(missing_ok=True)


def replace_record(temporary, path):
    _retry_windows_sharing(os.replace, temporary, path)


def decode_record(contents, name):
    try:
        data = json.loads(contents)
    except ValueError as error:
        raise ResourcePublicationError(f"Invalid resource record {name}") from error
    if not isinstance(data, dict):
        raise ResourcePublicationError(f"Invalid resource record {name}")
    return data


def read_json(path):
    try:
        contents = _retry_windows_sharing(path.read_bytes)
    except FileNotFoundError:
        return None
    return decode_record(contents, path.name)


def read_activation(path):
    data = read_json(path)
    if data is None:
        return None
    try:
        active = ActiveResources(**data)
    except TypeError as error:
        raise ResourcePublicationError("Invalid resource activation record") from error
    check_version(active.version)
    check_digest(active.digest)
    check_digest(active.descriptor)
    if active.previous_version is not None:
        check_version(active.previous_version)
    if (
        type(active.revision) is not int or active.revision < 1
        or not isinstance(active.settings, dict) or not isinstance(active.job_id, str) or not active.job_id
    ):
        raise ResourcePublicationError("Invalid resource activation record")
    return active


def read_manifest(contents, version):
    try:
        data = json.loads(contents)
    except ValueError as error:
        raise ResourcePublicationError("Invalid resource publication manifest") from error
    if not isinstance(data, dict) or data.get("versionId") != version:
        raise ResourcePublicationError("Resource version does not match its manifest")
    return data


def check_downloads(manifest, downloads):
    bundles = manifest["abInfos"]
    packs = manifest.get("packInfos") or []
    rows = bundles + packs
    entries = {get_asset_filename(row["name"]): row for row in rows}
    if len(entries) != len(rows) or entries.keys() != downloads.keys():
        raise ResourcePublicationError("Manifest and download map disagree")
    members = {row["name"]: [] for row in packs}
    for row in bundles:
        name = row["name"]
        members[name] = [row]
        if pack := row.get("pid"):
            members[pack].append(row)
    for filename, entry in entries.items():
        download = downloads[filename]
        if not is_valid_asset_filename(filename) or (entry["name"], entry["totalSize"]) != (download.name, download.size):
            raise ResourcePublicationError(f"Invalid download map entry: {filename}")
        declared = {member.name: member for member in download.members}
        expected = members[entry["name"]]
        if len(declared) != len(download.members) or declared.keys() != {row["name"] for row in expected}:
            raise ResourcePublicationError(f"Invalid download map members: {filename}")
        for row in expected:
            member = declared[row["name"]]
            if member.size != row["abSize"] or (len(row["md5"]) == 32 and member.md5 != row["md5"]):
                raise ResourcePublicationError(f"Invalid download map member identity: {member.name}")


def same_member(before, after, name):
    before_member = next((member for member in before.members if member.name == name), None)
    after_member = next((member for member in after.members if member.name == name), None)
    if before_member is None or after_member is None or before_member.size != after_member.size:
        return False
    if before_member.sha256 and after_member.sha256:
        return before_member.sha256 == after_member.sha256
    if before_member.md5 and after_member.md5:
        return before_member.md5 == after_member.md5
    if before.ref and after.ref:
        return before.ref == after.ref
    return None


def check_update_markers(previous, proposed, candidate):
    if previous.version == proposed.version:
        return
    baseline = read_manifest(previous.manifest.read_bytes(), previous.version)
    old_rows = {row["name"]: row for row in baseline["abInfos"]}
    for row in candidate["abInfos"]:
        name = row["name"]
        old = old_rows.get(name)
        if old is None or (row["hash"] != old["hash"] and row["md5"] != old["md5"]):
            continue
        filename = get_asset_filename(name)
        before, after = previous.files[filename], proposed.files[filename]
        if before.ref is None and after.ref is None:
            continue
        match same_member(before, after, name):
            case False:
                raise ResourcePublicationError(f"Resource {name} reused an update marker for different content")
            case None:
                record_warning("resource-publication:update-markers", f"{name} 沿用了更新标记，但无法比对内容。")


def read_download(data):
    ref = ObjectRef(**data["ref"]) if data["ref"] else None
    download = FrozenDownload(
        data["name"], data["size"], tuple(MemberIdentity(**member) for member in data["members"]), data["base_version"], ref,
    )
    if ref is None:
        check_version(download.base_version)
    elif ref.kind != "transport" or ref.size != download.size or download.base_version is not None:
        raise ResourcePublicationError(f"Invalid frozen transport: {download.name}")
    return download


def path_signature(path):
    entry = path.stat()
    return entry.st_size, entry.st_mtime_ns, entry.st_ino


@lru_cache(maxsize=8)
def load_frozen(root, version, record_signature, manifest_signature):
    directory = root / "versions" / version
    record_path = directory / "downloads.json"
    contents = _retry_windows_sharing(record_path.read_bytes)
    record = decode_record(contents, record_path.name)
    manifest_path = directory / MANIFEST
    manifest = _retry_windows_sharing(manifest_path.read_bytes)
    check_digest(record["digest"])
    check_version(record["base_version"])
    files = {name: read_download(data) for name, data in record["files"].items()}
    if sha256(manifest).hexdigest() != record["manifest_sha256"]:
        raise ResourcePublicationError("Resource version does not match its manifest")
    return FrozenResources(
        version, record["digest"], sha256(contents).hexdigest(), record["base_version"],
        manifest_path, MappingProxyType(files), ResourceCache(root / "cache"),
    )


class ResourcePublications:
    def __init__(self, state_root, generated_root, *, retained_generated=()):
        self.state = Path(state_root).resolve() / "resource-manager"
        self.generated = Path(generated_root).resolve() / "resource-manager"
        self.retained = tuple(Path(root).resolve() / "resource-manager" for root in retained_generated)
        self.cache = ResourceCache(self.generated / "cache")
        self.active_path = self.state / "active.json"
        self.draft_path = self.state / "draft.json"
        self._prepared = None

    def current(self):
        return read_activation(self.active_path)

    def draft(self, active):
        receipt = active.settings.get(APPLIED_RESOURCE_DRAFT, {})
        applied = receipt.get("revision", 0)
        record = read_json(self.draft_path)
        if record is None:
            return ResourceSettingsDraft(applied, changed_resource_settings(active.settings, active.settings))
        revision = record.get("revision")
        changes = record.get("changes")
        pool_ids = record.get("pool_ids")
        if (type(revision) is not int or revision < 0 or not isinstance(changes, dict)
                or pool_ids is not None and (not isinstance(pool_ids, list) or not all(isinstance(pool, str) for pool in pool_ids))):
            raise ResourcePublicationError("Invalid resource settings draft")
        if revision < applied:
            return ResourceSettingsDraft(applied, changed_resource_settings(active.settings, active.settings))
        if revision == applied:
            consumed = {key for scope in receipt.get("scopes", ()) for key in RESOURCE_SETTING_KEYS.get(scope, ())}
            changes = {key: value for key, value in changes.items() if key not in consumed}
            if any(key in consumed for key in POOL_SETTING_KEYS):
                pool_ids = ()
            elif pool_ids is not None:
                consumed_pools = set(receipt.get("pool_ids", ()))
                pool_ids = tuple(pool for pool in pool_ids if pool not in consumed_pools)
        if pool_ids is not None:
            pool_ids = tuple(pool_ids)
            changes = rebase_pool_settings(active.settings, changes, pool_ids)
        changes = changed_resource_settings(active.settings, {**active.settings, **changes})
        if not changes.keys() & set(POOL_SETTING_KEYS):
            pool_ids = ()
        return ResourceSettingsDraft(revision, changes, pool_ids)

    async def stage_settings(self, update, *, scope):
        async with acquisition_lock(self.state / "activation.lock"):
            return await run_file_operation(self._stage_settings, update, scope)

    def _stage_settings(self, update, scope):
        active = self.current()
        if active is None:
            raise ResourceRevisionConflict("已生效资源尚未就绪。")
        draft = self.draft(active)
        desired = update({**active.settings, **draft.changes})
        changes = changed_resource_settings(active.settings, desired)
        pool_ids = draft.pool_ids
        if not changes.keys() & set(POOL_SETTING_KEYS):
            pool_ids = ()
        elif scope == "pool-schedules" and pool_ids is not None:
            affected = {pool for key in POOL_SETTING_KEYS for settings in (active.settings, desired)
                        for pool in settings.get(key, {})}
            pool_ids = tuple(sorted(pool for pool in affected
                                    if pool_selection(active.settings, pool) != pool_selection(desired, pool)))
        if changes != draft.changes or pool_ids != draft.pool_ids:
            draft = ResourceSettingsDraft(draft.revision + 1, changes, pool_ids)
            write_atomic(self.draft_path, json_bytes(asdict(draft)))
        return active, draft

    def _receipt_path(self, job_id):
        name = sha256(job_id.encode()).hexdigest()
        return self.state / "commits" / f"{name}.json"

    def result(self, job_id):
        active = self.current()
        if active is not None and active.job_id == job_id:
            return active
        receipt = read_activation(self._receipt_path(job_id))
        if receipt is not None and receipt.job_id != job_id:
            raise ResourcePublicationError("Resource receipt does not match its task")
        return receipt

    def _version_path(self, version):
        return self.state / "published" / f"{version}.json"

    def _write_receipt(self, active):
        path = self._receipt_path(active.job_id)
        previous = read_activation(path)
        if previous is None:
            write_atomic(path, json_bytes(asdict(active)))
        elif previous != active:
            raise ResourcePublicationError("Resource task has conflicting commit receipts")
        marker = self._version_path(active.version)
        known = read_json(marker)
        record = {"digest": active.digest, "descriptor": active.descriptor}
        if known is None:
            write_atomic(marker, json_bytes(record))
        elif known != record:
            raise ResourcePublicationError("Published resource version already has a different digest")

    def _remember(self, frozen):
        manifest = frozen.manifest
        self._prepared = (
            manifest, path_signature(manifest.with_name("downloads.json")), path_signature(manifest), frozen,
        )
        return frozen

    def _frozen(self, root, version):
        directory = root / "versions" / version
        try:
            record = path_signature(directory / "downloads.json")
            manifest = path_signature(directory / MANIFEST)
        except FileNotFoundError:
            return None
        prepared = self._prepared
        if prepared and prepared[:3] == (directory / MANIFEST, record, manifest):
            return prepared[3]
        return load_frozen(root, version, record, manifest)

    def _find(self, version, digest, descriptor=None):
        for root in (self.generated, *self.retained):
            frozen = self._frozen(root, version)
            if frozen is not None:
                if frozen.digest != digest or (descriptor is not None and frozen.descriptor != descriptor):
                    raise ResourcePublicationError(f"Conflicting published resource version: {version}")
                return frozen
        return None

    def _published_identity(self, version):
        active = self.current()
        if active is not None and version == active.version:
            return active.digest, active.descriptor
        marker = read_json(self._version_path(version))
        if marker is not None:
            check_digest(marker["digest"])
            check_digest(marker["descriptor"])
            return marker["digest"], marker["descriptor"]

    def snapshot(self, version):
        check_version(version)
        identity = self._published_identity(version)
        return self._find(version, *identity) if identity is not None else None

    def manages(self, version):
        check_version(version)
        return self._published_identity(version) is not None or any(
            (root / "versions" / version / "downloads.json").is_file()
            for root in (self.generated, *self.retained)
        )

    def _verify_files(self, frozen):
        for download in frozen.files.values():
            if download.ref is not None:
                if frozen.cache.object_path(download.ref).stat().st_size != download.ref.size:
                    raise InvalidResource("cached object size changed")
                startup_progress.tick()

    def _write_frozen(self, version, digest, base_version, manifest, files, expected_descriptor=None):
        directory = self.generated / "versions" / version
        metadata = {
            "digest": digest, "base_version": base_version, "manifest_sha256": sha256(manifest).hexdigest(),
            "files": {name: asdict(download) for name, download in files.items()},
        }
        encoded = json_bytes(metadata)
        descriptor = sha256(encoded).hexdigest()
        if expected_descriptor is not None and descriptor != expected_descriptor:
            raise ResourcePublicationError(f"Frozen resource descriptor changed: {version}")
        write_atomic(directory / MANIFEST, manifest)
        write_atomic(directory / "downloads.json", encoded)
        return self._remember(FrozenResources(
            version, digest, descriptor, base_version, directory / MANIFEST, MappingProxyType(files), self.cache,
        ))

    async def prepare(self, candidate):
        """Freeze a candidate for later activation without exposing its version to clients."""
        check_version(candidate.version)
        check_version(candidate.base_version)
        check_digest(candidate.digest)
        check_digest(candidate.build_key)
        version_lock = self.generated / "locks" / f"version-{candidate.version}.lock"
        build_lock = self.generated / "locks" / f"build-{candidate.build_key}.lock"
        async with acquisition_lock(build_lock), acquisition_lock(version_lock), self.cache.storage_lock():
            return await run_file_operation(self._prepare, candidate)

    def _store_transports(self, payloads):
        """Store each distinct payload once, concurrently; the caller holds the storage lock."""
        def store(digest, payload):
            ref = self.cache.store_transport(payload, digest)
            startup_progress.tick()
            return ref

        if not payloads:
            return {}
        with ThreadPoolExecutor(min(TRANSPORT_STORE_WORKERS, len(payloads))) as pool:
            return dict(zip(payloads, pool.map(store, (digest for digest, _ in payloads), payloads.values())))

    def _prepare(self, candidate):
        manifest = read_manifest(candidate.manifest, candidate.version)
        check_downloads(manifest, candidate.downloads)
        path = self.generated / "builds" / f"{candidate.build_key}.json"
        known = read_json(path)
        if known is not None and (known["version"], known["digest"]) != (candidate.version, candidate.digest):
            raise ResourcePublicationError("One resource build key produced different content")
        published = self._published_identity(candidate.version)
        if published is not None and published[0] != candidate.digest:
            raise ResourcePublicationError(f"Conflicting published resource version: {candidate.version}")
        previous = self._find(candidate.version, candidate.digest, published[1] if published else None)
        if previous is not None and previous.manifest.read_bytes() != candidate.manifest:
            raise ResourcePublicationError(f"Conflicting candidate resource version: {candidate.version}")
        payloads = {}
        for name, download in candidate.downloads.items():
            if download.payload is not None:
                if len(download.payload) != download.size:
                    raise ResourcePublicationError(f"Candidate transport does not match its identity: {name}")
                payloads[download.sha256, download.size] = download.payload
            elif download.base_version != candidate.base_version:
                raise ResourcePublicationError(f"Unrelated baseline transport in candidate: {name}")
        refs = self._store_transports(payloads)
        files = {
            name: FrozenDownload(
                download.name, download.size, download.members, download.base_version,
                refs[download.sha256, download.size] if download.payload is not None else None,
            )
            for name, download in candidate.downloads.items()
        }
        if previous is not None and previous.files != files:
            raise ResourcePublicationError(f"Resource version already has a different download map: {candidate.version}")
        if previous is not None and previous.cache.root == self.cache.root:
            frozen = previous
        else:
            expected_descriptor = published[1] if published else known["descriptor"] if known else None
            frozen = self._write_frozen(
                candidate.version, candidate.digest, candidate.base_version, candidate.manifest, files, expected_descriptor,
            )
        record = {"version": frozen.version, "digest": frozen.digest, "descriptor": frozen.descriptor}
        if (known is not None and known != record) or (published is not None and published != (frozen.digest, frozen.descriptor)):
            raise ResourcePublicationError(f"Frozen resource descriptor changed: {frozen.version}")
        if known is None:
            write_atomic(path, json_bytes(record))
        return frozen

    def cached_build(self, build_key):
        check_digest(build_key)
        receipt = Path("builds") / f"{build_key}.json"
        known = read_json(self.generated / receipt)
        retained = known is None
        if retained:
            # Restore copied only the active version. A retained key may name a different build.
            for root in self.retained:
                known = read_json(root / receipt)
                if known is not None:
                    break
        if known is None:
            return None
        check_version(known["version"])
        frozen = self._frozen(self.generated, known["version"])
        if frozen is None:
            return None
        if (frozen.digest, frozen.descriptor) != (known["digest"], known["descriptor"]):
            if retained:
                return None
            raise ResourcePublicationError("Resource build cache returned a different version identity")
        try:
            self._verify_files(frozen)
        except (FileNotFoundError, InvalidResource):
            return None
        if retained:
            write_atomic(self.generated / receipt, json_bytes(known))
        return frozen

    async def activate(self, frozen, settings, *, base_revision, job_id, draft_revision=None, still_current=None):
        if not isinstance(settings, dict) or not isinstance(job_id, str) or not job_id:
            raise ResourcePublicationError("Resource activation needs settings and a task ID")
        if type(base_revision) is not int or base_revision < 0:
            raise ResourceRevisionConflict("Invalid base resource settings revision")
        settings = json.loads(json_bytes(settings))
        async with acquisition_lock(self.state / "activation.lock"):
            return await run_file_operation(
                self._activate, frozen, settings, base_revision, job_id, draft_revision, still_current,
            )

    def _activate(self, frozen, settings, base_revision, job_id, draft_revision=None, still_current=None):
        approved = self._frozen(self.generated, frozen.version)
        if approved is None or (approved.digest, approved.descriptor) != (frozen.digest, frozen.descriptor):
            raise ResourcePublicationError(f"Resource version is not prepared in this generation: {frozen.version}")
        if draft_revision is not None:
            # Commit the applied draft marker atomically with the resources it produced.
            settings[APPLIED_RESOURCE_DRAFT] = {"revision": draft_revision, "scopes": sorted(RESOURCE_SETTING_KEYS)}
        completed = self.result(job_id)
        if completed is not None:
            previous_settings = completed.settings.copy()
            comparable_settings = settings.copy()
            if draft_revision is None:
                previous_settings.pop(APPLIED_RESOURCE_DRAFT, None)
                comparable_settings.pop(APPLIED_RESOURCE_DRAFT, None)
            if (
                (completed.version, completed.digest, completed.descriptor, json_bytes(previous_settings))
                != (frozen.version, frozen.digest, frozen.descriptor, json_bytes(comparable_settings))
            ):
                raise ResourceRevisionConflict("Resource task has already committed other settings")
            return completed
        active = self.current()
        revision = active.revision if active else 0
        if revision != base_revision:
            raise ResourceRevisionConflict("Resource settings changed while preparing the candidate")
        if draft_revision is not None:
            draft = self.draft(active) if active is not None else None
            if draft is None or draft.revision != draft_revision or not draft.changes:
                raise ResourceRevisionConflict("保存的资源设定已更新，请重新确认后重建。")
        elif active is not None:
            self._consume_draft_scopes(active, settings)
        self._verify_files(approved)
        if active is not None:
            baseline = self._find(active.version, active.digest, active.descriptor)
            if baseline is None:
                raise ResourcePublicationError(f"The current resource version is unavailable: {active.version}")
            if approved.version != baseline.version:
                self._check_updates(baseline, approved)
            startup_progress.tick()
            self._write_receipt(active)
            startup_progress.tick()
        result = ActiveResources(
            revision + 1, frozen.version, frozen.digest, frozen.descriptor, settings, job_id, active.version if active else None,
        )
        if still_current is not None and not still_current(settings):
            raise ResourceRevisionConflict("Resource window changed while preparing activation")
        write_atomic(self.active_path, json_bytes(asdict(result)))
        return result

    def _consume_draft_scopes(self, active, settings):
        try:
            draft = self.draft(active)
        except (ResourcePublicationError, OSError) as error:
            logger.warning("Could not check saved resource settings during publication: %s", error)
            return
        satisfied = {
            scope for scope, keys in RESOURCE_SETTING_KEYS.items()
            if draft.changes.keys() & set(keys)
            and all(settings.get(key) == draft.changes[key] for key in keys if key in draft.changes)
        }
        satisfied_pools = {
            pool for pool in draft.pool_ids or ()
            if pool_selection(settings, pool) == pool_selection(draft.changes, pool)
        }
        if satisfied or satisfied_pools:
            previous = active.settings.get(APPLIED_RESOURCE_DRAFT, {})
            if previous.get("revision") == draft.revision:
                satisfied.update(previous["scopes"])
                satisfied_pools.update(previous.get("pool_ids", ()))
            settings[APPLIED_RESOURCE_DRAFT] = {
                "revision": draft.revision, "scopes": sorted(satisfied), "pool_ids": sorted(satisfied_pools),
            }

    def _check_updates(self, baseline, approved):
        candidate = read_manifest(approved.manifest.read_bytes(), approved.version)
        check_update_markers(baseline, approved, candidate)
        for path in (self.state / "published").glob("*.json"):
            version = path.stem
            if version in (baseline.version, approved.version):
                continue
            check_version(version)
            marker = read_json(path)
            frozen = self._find(version, marker["digest"], marker["descriptor"])
            if frozen is not None:
                check_update_markers(frozen, approved, candidate)

    async def restore_active(self):
        """Copy the committed publication into a launcher candidate's own generation."""
        async with acquisition_lock(self.state / "activation.lock"):
            active = self.current()
            if active is None:
                return None
            lock = self.generated / "locks" / f"version-{active.version}.lock"
            async with acquisition_lock(lock):
                frozen = self._find(active.version, active.digest, active.descriptor)
                if frozen is None:
                    raise ResourcePublicationError(f"The current resource version is unavailable: {active.version}")
                if frozen.cache.root == self.cache.root:
                    await run_file_operation(self._verify_files, frozen)
                    return frozen
                async with self.cache.storage_lock():
                    await self._restore_objects(frozen)
                    return await run_file_operation(self._write_restored, frozen)

    def _write_restored(self, frozen):
        manifest = self.generated / "versions" / frozen.version / MANIFEST
        # A version is discoverable only after both files exist. Publish its download map last.
        copy_published_file(frozen.manifest, manifest)
        copy_published_file(frozen.manifest.with_name("downloads.json"), manifest.with_name("downloads.json"))
        return self._remember(FrozenResources(
            frozen.version, frozen.digest, frozen.descriptor, frozen.base_version,
            manifest, frozen.files, self.cache,
        ))

    async def _restore_objects(self, frozen):
        files = {}
        for filename, download in frozen.files.items():
            if download.ref is not None:
                files.setdefault(download.ref, filename)
        if not files:
            return

        pending = iter(files.items())
        lock = Lock()
        stopped = Event()

        def copy():
            while True:
                with lock:
                    if stopped.is_set():
                        return
                    item = next(pending, None)
                if item is None:
                    return
                ref, filename = item
                try:
                    self.cache.copy_object(frozen.cache.object_path(ref), ref)
                except BaseException as error:
                    stopped.set()
                    return ref, filename, error
                startup_progress.tick()

        loop = asyncio.get_running_loop()
        workers = min(TRANSPORT_STORE_WORKERS, len(files))
        with ThreadPoolExecutor(workers) as pool:
            copies = asyncio.gather(*(loop.run_in_executor(pool, copy) for _ in range(workers)))
            try:
                failures = await asyncio.shield(copies)
            except asyncio.CancelledError:
                stopped.set()
                while not copies.done():
                    try:
                        await asyncio.shield(copies)
                    except asyncio.CancelledError:
                        continue
                raise

        for failure in failures:
            if failure is not None:
                ref, filename, error = failure
                if isinstance(error, InvalidResource):
                    asset = AssetInput("Android", frozen.version, filename, transport=(Digest("sha256", ref.sha256, ref.size),))
                    raise ResourceUnavailable(asset, [("retained publication", str(error))])
                raise error
