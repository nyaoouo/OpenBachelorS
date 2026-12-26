from collections import defaultdict
from collections.abc import Callable, Mapping
from dataclasses import asdict, dataclass
from hashlib import md5, sha256
from heapq import heapify, heappop, heappush
from io import BytesIO
import json
import re
from types import MappingProxyType
from zipfile import ZIP_DEFLATED, BadZipFile, ZipFile, ZipInfo
from zlib import error as ZipDataError

from . import stock_base
from ..util.helper import get_asset_filename, is_valid_asset_filename, is_valid_res_version
from .patch_index import (
    AssetRoute, BundleRoute, ResourceIndex, ResourceIndexError, read_resource_index, write_resource_index,
)
from .state import record_warning


COMPOSER_VERSION = 4
LOGICAL_NAME_ITEM = "resource-publication:logical-names"
Progress = Callable[[int, int, str], None]


class ResourcePatchError(ValueError):
    pass


@dataclass(frozen=True)
class BundleArchive:
    payload: bytes
    member_sha256: str


@dataclass(frozen=True)
class BundleMetadata:
    cat: int | None = None
    meta: int | None = None
    hash: str | None = None
    md5: str | None = None
    thash: str | None = None


@dataclass(frozen=True)
class AddBundle:
    name: str
    member: bytes | BundleArchive
    metadata: BundleMetadata | None = None


@dataclass(frozen=True)
class ReplaceBundle:
    name: str
    expected: str | None
    member: bytes | BundleArchive
    metadata: BundleMetadata | None = None


@dataclass(frozen=True)
class RemoveBundle:
    name: str
    expected: str


@dataclass(frozen=True)
class FieldEdit:
    bundle: str
    compiler: str
    key: tuple[str | int, ...]
    expected: object
    value: object


@dataclass(frozen=True)
class BundleIndexEdit:
    name: str
    expected: BundleRoute | None
    value: BundleRoute | None


@dataclass(frozen=True)
class AddressEdit:
    address: str
    expected: AssetRoute | None
    value: AssetRoute | None


Operation = AddBundle | ReplaceBundle | RemoveBundle | FieldEdit | BundleIndexEdit | AddressEdit


@dataclass(frozen=True)
class Patch:
    id: str
    operations: tuple[Operation, ...]
    requires: tuple[str, ...] = ()
    inputs: tuple[str, ...] = ()
    parameters: object = None


@dataclass(frozen=True)
class BundleCompiler:
    revision: str
    read_fields: Callable[[str, bytes, tuple[tuple[str | int, ...], ...]], Mapping]
    apply: Callable[[str, bytes, tuple[FieldEdit, ...]], bytes]


@dataclass(frozen=True)
class MemberIdentity:
    name: str
    md5: str | None
    size: int
    sha256: str | None = None


@dataclass(frozen=True)
class Download:
    name: str
    size: int
    members: tuple[MemberIdentity, ...]
    base_version: str | None = None
    payload: bytes | None = None
    sha256: str | None = None


@dataclass(frozen=True)
class Candidate:
    base_version: str
    version: str
    digest: str
    build_key: str
    manifest: bytes
    index: bytes
    downloads: Mapping[str, Download]


def _json(value):
    try:
        return json.dumps(value, ensure_ascii=False, sort_keys=True, allow_nan=False, separators=(",", ":")).encode()
    except (TypeError, ValueError) as error:
        raise ResourcePatchError("Patch values must be canonical JSON") from error


def _is_digest(value, length):
    return isinstance(value, str) and len(value) == length and re.fullmatch(r"[0-9a-f]+", value) is not None


def _manifest_metadata(name, metadata):
    if metadata is None:
        return {}
    if not isinstance(metadata, BundleMetadata):
        raise ResourcePatchError(f"Invalid protocol metadata declaration for {name}")
    if metadata.cat is not None and (type(metadata.cat) is not int or not 0 <= metadata.cat < 2 ** 31):
        raise ResourcePatchError(f"Invalid resource category for {name}")
    if metadata.meta is not None and (type(metadata.meta) is not int or metadata.meta not in (0, 1)):
        raise ResourcePatchError(f"Invalid resource metadata flag for {name}")
    if metadata.thash is not None and (
        not isinstance(metadata.thash, str) or re.fullmatch(r"[A-Za-z0-9+/]{12}", metadata.thash) is None
    ):
        raise ResourcePatchError(f"Invalid resource thash for {name}")
    for field_name, value in (("hash", metadata.hash), ("md5", metadata.md5)):
        if value is not None and not (_is_digest(value, 4) or _is_digest(value, 32)):
            raise ResourcePatchError(f"Invalid declared {field_name} for {name}")
    if (_is_digest(metadata.hash, 4) or _is_digest(metadata.md5, 4)) and (
        metadata.hash != metadata.md5 or metadata.meta != 1
    ):
        raise ResourcePatchError(f"Invalid short update marker for {name}")
    return {key: value for key, value in asdict(metadata).items() if value is not None}


def _order_patches(patches):
    by_id = {}
    for patch in patches:
        if not patch.id or not isinstance(patch.id, str) or patch.id in by_id:
            raise ResourcePatchError(f"Invalid or duplicate patch ID: {patch.id}")
        by_id[patch.id] = patch
    waiting = {key: set(patch.requires) for key, patch in by_id.items()}
    dependents = defaultdict(list)
    ready = [key for key in waiting if not waiting[key]]
    heapify(ready)
    for key, dependencies in waiting.items():
        if absent := sorted(dependencies - by_id.keys()):
            raise ResourcePatchError(f"Patch {key} is missing dependencies: {', '.join(absent)}")
        for dependency in dependencies:
            dependents[dependency].append(key)
    ordered = []
    while ready:
        key = heappop(ready)
        ordered.append(by_id[key])
        for dependent in dependents[key]:
            waiting[dependent].remove(key)
            if not waiting[dependent]:
                heappush(ready, dependent)
    if len(ordered) != len(by_id):
        remaining = sorted(key for key, dependencies in waiting.items() if dependencies)
        raise ResourcePatchError(f"Patch dependency cycle: {', '.join(remaining)}")
    return ordered


def _describe(operation, hashes=None):
    if isinstance(operation, AddBundle | ReplaceBundle):
        if isinstance(operation.member, BundleArchive):
            if not _is_digest(operation.member.member_sha256, 64) or not isinstance(operation.member.payload, bytes):
                raise ResourcePatchError(f"Invalid transport identity for {operation.name}")
            content = [operation.member.member_sha256, _hash_once(operation.member.payload, hashes)]
        else:
            if not isinstance(operation.member, bytes) or not operation.member:
                raise ResourcePatchError(f"Missing binary member for resource {operation.name}")
            content = [_hash_once(operation.member, hashes)]
        expected = operation.expected if isinstance(operation, ReplaceBundle) else None
        return [type(operation).__name__, operation.name, expected, content, _manifest_metadata(operation.name, operation.metadata)]
    if isinstance(operation, RemoveBundle | FieldEdit | BundleIndexEdit | AddressEdit):
        return [type(operation).__name__, asdict(operation)]
    raise ResourcePatchError(f"Unsupported resource patch operation: {type(operation).__name__}")


def _sha256(data):
    return sha256(data).hexdigest()


def _hash_once(data, hashes):
    """SHA-256 of `data`, memoised by object identity in `hashes` (which keeps `data` alive) when given."""
    if hashes is None:
        return _sha256(data)
    if id(data) not in hashes:
        hashes[id(data)] = data, _sha256(data)
    return hashes[id(data)][1]


def _claim(claims, key, patch, operation, hashes=None):
    description = _json(_describe(operation, hashes))
    if key in claims:
        previous, _, previous_description = claims[key]
        if description != previous_description:
            raise ResourcePatchError(f"Patch conflict at {key}: {previous} and {patch}")
        return
    claims[key] = patch, operation, description


def _collect(patches, hashes=None):
    assets, fields, routes, addresses = {}, {}, {}, {}
    for patch in patches:
        for operation in patch.operations:
            if isinstance(operation, AddBundle | ReplaceBundle | RemoveBundle):
                _claim(assets, operation.name, patch.id, operation, hashes)
            elif isinstance(operation, FieldEdit):
                if not operation.key or any(type(key) not in (str, int) for key in operation.key):
                    raise ResourcePatchError(f"Invalid field key for {operation.bundle}: {operation.key}")
                _claim(fields, (operation.bundle, operation.key), patch.id, operation, hashes)
            elif isinstance(operation, BundleIndexEdit):
                _claim(routes, operation.name, patch.id, operation, hashes)
            elif isinstance(operation, AddressEdit):
                _claim(addresses, operation.address, patch.id, operation, hashes)
            else:
                raise ResourcePatchError(f"Unsupported resource patch operation: {type(operation).__name__}")
    by_bundle = defaultdict(list)
    for _, operation, _ in fields.values():
        by_bundle[operation.bundle].append(operation)
    for name, edits in by_bundle.items():
        if name in assets or len({edit.compiler for edit in edits}) != 1:
            raise ResourcePatchError(f"Patch conflict between bundle operations or editors for {name}")
        edits.sort(key=lambda edit: _json(edit.key))
    return assets, by_bundle, routes, addresses


def _field_input_digests(names, supplied):
    if supplied is None:
        supplied = {}
    if not isinstance(supplied, Mapping):
        raise ResourcePatchError("Verified field member SHA-256 values must be mapped by bundle name")
    digests = {}
    for name in sorted(names):
        digest = supplied.get(name)
        if not _is_digest(digest, 64):
            raise ResourcePatchError(f"Missing verified field member SHA-256 for {name}")
        digests[name] = digest
    return digests


def _build_key(manifest, raw_index, ordered, compilers, field_member_digests, hashes=None):
    compiler_ids = {op.compiler for patch in ordered for op in patch.operations if isinstance(op, FieldEdit)}
    if missing := sorted(compiler_ids - compilers.keys()):
        raise ResourcePatchError(f"Missing bundle compilers: {', '.join(missing)}")
    patches = []
    for patch in ordered:
        if any(not _is_digest(digest, 64) for digest in patch.inputs):
            raise ResourcePatchError(f"Patch {patch.id} declares an incomplete input digest")
        patches.append([
            patch.id, sorted(set(patch.requires)), sorted(set(patch.inputs)), patch.parameters,
            sorted((_describe(operation, hashes) for operation in patch.operations), key=_json),
        ])
    return _sha256(_json([
        COMPOSER_VERSION, _sha256(manifest), _sha256(raw_index), patches,
        {name: compilers[name].revision for name in sorted(compiler_ids)},
        field_member_digests,
    ]))


def composition_key(manifest_bytes, raw_index, patches, *, compilers=None, field_member_digests=None):
    """Return the identity of pinned compiler inputs before running any compiler."""
    ordered = _order_patches(patches)
    names = {operation.bundle for patch in ordered for operation in patch.operations if isinstance(operation, FieldEdit)}
    digests = _field_input_digests(names, field_member_digests)
    return _build_key(manifest_bytes, raw_index, ordered, compilers if compilers is not None else {}, digests, {})


def _wire_name(name):
    if not isinstance(name, str) or "\\" in name or any(part in ("", ".", "..") for part in name.split("/")):
        raise ResourcePatchError(f"Invalid logical bundle name: {name}")
    filename = get_asset_filename(name)
    if not is_valid_asset_filename(filename):
        raise ResourcePatchError(f"Invalid download filename for {name}: {filename}")
    return filename


def _resources(data, wire_names=None):
    entries, packs = {}, {}
    numbers, filenames = set(), {}
    for group, rows in ((entries, data["abInfos"]), (packs, data.get("packInfos") or ())):
        for entry in rows:
            name, number = entry["name"], entry["cid"]
            if (
                type(number) is not int or number <= 0 or number in numbers
                or type(entry.get("totalSize")) is not int or entry["totalSize"] <= 0
                or type(entry.get("abSize")) is not int or entry["abSize"] < 0
            ):
                raise ResourcePatchError(f"Invalid resource entry or duplicate cid for {name}")
            filename = _wire_name(name)
            key = filename.casefold()
            if key in filenames:
                raise ResourcePatchError(f"Download filename conflict at {filename}: {filenames[key]} and {name}")
            checksum = entry.get("md5")
            if not isinstance(entry.get("hash"), str) or not (
                _is_digest(checksum, 32) or (group is entries and _is_digest(checksum, 4)) or (group is packs and checksum == "")
            ):
                raise ResourcePatchError(f"Invalid resource checksum entry for {name}")
            filenames[key] = name
            if wire_names is not None:
                wire_names[name] = filename
            numbers.add(number)
            group[name] = entry
    for name, entry in entries.items():
        if "pid" in entry and (not isinstance(entry["pid"], str) or entry["pid"] not in packs):
            raise ResourcePatchError(f"Unknown packed resource for {name}: {entry['pid']}")
    return entries, packs


def _load_manifest(manifest_bytes, raw_index, wire_names=None):
    try:
        data = json.loads(manifest_bytes)
    except (ValueError, UnicodeError) as error:
        raise ResourcePatchError("Malformed resource manifest") from error
    version = data.get("versionId") if isinstance(data, dict) else None
    if not isinstance(version, str) or not version or not is_valid_res_version(version):
        raise ResourcePatchError("Invalid base resource version")
    if stock_base.manifest_problem(data, version):
        raise ResourcePatchError("Malformed resource manifest")
    entries, packs = _resources(data, wire_names)
    index_name = data["manifestName"]
    index = entries.get(index_name)
    if (
        index is None or not index_name.endswith(".idx") or "pid" in index
        or not _is_digest(index.get("md5"), 32) or md5(raw_index).hexdigest() != index["md5"]
        or len(raw_index) != index["abSize"]
    ):
        raise ResourcePatchError("Base resource index does not match its manifest digest or size")
    return data, entries, packs


def _assert_index(index_name, entries, bundles):
    entries_only = entries.keys() - bundles.keys() - {index_name}
    bundles_only = bundles.keys() - entries.keys()
    if entries_only:
        raise ResourcePatchError(f"Resource is missing a bundle index route: {min(entries_only)}")
    if bundles_only or index_name in bundles:
        raise ResourcePatchError(f"Bundle index route is missing a manifest entry: {min(bundles_only or {index_name})}")


def _read_member(name, entry, read_member):
    if read_member is None:
        raise ResourcePatchError(f"Missing verified member reader for {name}")
    member = read_member(name)
    if not isinstance(member, bytes) or not stock_base.matches_entry(member, entry):
        raise ResourcePatchError(f"Verified member does not match the base manifest: {name}")
    return member


def _read_field_inputs(entries, fields, read_member, supplied):
    declared = _field_input_digests(fields, supplied) if supplied is not None else None
    members, digests = {}, {}
    for name in sorted(fields):
        if name not in entries:
            raise ResourcePatchError(f"Bundle editor refers to a missing resource: {name}")
        member = _read_member(name, entries[name], read_member)
        members[name] = member
        digests[name] = declared[name] if declared is not None else _sha256(member)
    return members, digests


def _check_expected(name, expected, entry, read_member):
    member = None
    if expected is None:
        return _read_member(name, entry, read_member)
    if _is_digest(expected, 32) and _is_digest(entry.get("md5"), 32):
        actual = entry["md5"]
    elif _is_digest(expected, 32) or _is_digest(expected, 64):
        member = _read_member(name, entry, read_member)
        actual = md5(member).hexdigest() if len(expected) == 32 else _sha256(member)
    else:
        raise ResourcePatchError(f"Invalid expected member digest for {name}")
    if actual != expected:
        raise ResourcePatchError(f"Bundle {name} did not match its expected member digest")
    return member


def _archive(name, member):
    buffer = BytesIO()
    info = ZipInfo(name)
    info.create_system = 0
    with ZipFile(buffer, "w", ZIP_DEFLATED, compresslevel=3) as package:
        package.writestr(info, member, compress_type=ZIP_DEFLATED, compresslevel=3)
    return buffer.getvalue()


def _member_archive(name, value):
    if isinstance(value, BundleArchive):
        try:
            with ZipFile(BytesIO(value.payload)) as package:
                if package.namelist() != [name]:
                    raise ResourcePatchError(f"Transport does not contain exactly the expected member: {name}")
                member = package.read(name)
        except (BadZipFile, RuntimeError, OSError, ZipDataError) as error:
            raise ResourcePatchError(f"Invalid transport for resource {name}") from error
        if not member:
            raise ResourcePatchError(f"Transport contains an empty member: {name}")
        return member, value.payload
    if not isinstance(value, bytes) or not value:
        raise ResourcePatchError(f"Missing binary member for resource {name}")
    return value, _archive(name, value)


def _update_entry(entry, member, archive, metadata=None):
    name = entry["name"]
    checksum = md5(member).hexdigest()
    declared = _manifest_metadata(name, metadata)
    full_md5 = declared.get("md5")
    if _is_digest(full_md5, 32) and full_md5 != checksum:
        raise ResourcePatchError(f"Resource {name} does not match its declared MD5")
    entry.update(md5=checksum, hash=checksum, abSize=len(member), totalSize=len(archive))
    entry.update(declared)
    return MemberIdentity(name, checksum, len(member), _sha256(member))


def _apply_field_edits(name, original, edits, compiler):
    keys = tuple(edit.key for edit in edits)
    fields = compiler.read_fields(name, original, keys)
    for edit in edits:
        if edit.key not in fields or _json(fields[edit.key]) != _json(edit.expected):
            raise ResourcePatchError(f"Bundle {name} field {edit.key} did not contain its expected value")
    compiled = compiler.apply(name, original, tuple(edits))
    if not isinstance(compiled, bytes) or not compiled:
        raise ResourcePatchError(f"Compiler did not produce a binary member for {name}")
    try:
        fields = compiler.read_fields(name, compiled, keys)
    except stock_base.PARSE_ERRORS as error:
        raise ResourcePatchError(f"Compiled bundle {name} could not be read for field verification") from error
    for edit in edits:
        if edit.key not in fields or _json(fields[edit.key]) != _json(edit.value):
            raise ResourcePatchError(f"Bundle {name} field {edit.key} did not contain its requested compiled value")
    return compiled


def _require_new_markers(previous, updated, previous_member, member, member_identity):
    if previous is None:
        return
    unchanged = previous_member == member if previous_member is not None else previous["md5"] == member_identity.md5
    if not unchanged:
        # A client skips downloading when either of these markers matches its existing manifest.
        for marker in ("hash", "md5"):
            if previous[marker] == updated[marker]:
                raise ResourcePatchError(f"Changed resource {updated['name']} reuses its previous {marker} update marker")


def _apply_routes(values, edits):
    for key, (patch, operation, _) in sorted(edits.items()):
        if values.get(key) != operation.expected:
            raise ResourcePatchError(f"Patch {patch} route {key} did not match its expected base value")
        if operation.value is None:
            values.pop(key, None)
        else:
            values[key] = operation.value


def _member_identity(entry):
    checksum = entry.get("md5")
    return MemberIdentity(entry["name"], checksum if _is_digest(checksum, 32) else None, entry["abSize"])


def _downloads(version, entries, packs, wire_names, generated, hashes=None):
    downloads = {}
    pack_members = defaultdict(list)
    for name, entry in entries.items():
        filename = wire_names[name]
        if name in generated:
            payload, member = generated[name]
            members = (member,)
            downloads[filename] = Download(name, entry["totalSize"], members, payload=payload, sha256=_hash_once(payload, hashes))
        else:
            members = (_member_identity(entry),)
            downloads[filename] = Download(name, entry["totalSize"], members, base_version=version)
        if pack := entry.get("pid"):
            pack_members[pack].extend(members)
    for name, pack in packs.items():
        downloads[wire_names[name]] = Download(name, pack["totalSize"], tuple(pack_members[name]), base_version=version)
    return downloads


def _retire_packs(entries, packs, retired):
    # A stock pack cannot serve an older member under a manifest that has replaced or removed it.
    for entry in entries.values():
        if entry.get("pid") in retired:
            del entry["pid"]
    for name in retired:
        del packs[name]


def _apply_assets(entries, packs, protected, assets, fields, *, compilers, read_member, field_members, on_compile):
    generated, removed, retired = {}, set(), set()
    next_cid = max(entry["cid"] for entry in (*entries.values(), *packs.values())) + 1
    names = sorted(assets.keys() | fields.keys())
    for finished, name in enumerate(names, 1):
        metadata = None
        previous_member = field_members.get(name)
        if name == protected or name in packs:
            raise ResourcePatchError(f"Patch may not directly modify the index or packed transport: {name}")
        entry = entries.get(name)
        previous = entry.copy() if entry is not None else None
        if name in fields:
            value = _apply_field_edits(name, previous_member, fields[name], compilers[fields[name][0].compiler])
        else:
            patch, operation, _ = assets[name]
            if isinstance(operation, AddBundle):
                if entry is not None:
                    raise ResourcePatchError(f"Patch {patch} expected an unused bundle name: {name}")
                entry = entries[name] = {"name": name, "cid": next_cid}
                next_cid += 1
            else:
                if entry is None:
                    raise ResourcePatchError(f"Patch {patch} expected an existing bundle: {name}")
                previous_member = _check_expected(name, operation.expected, entry, read_member)
            if isinstance(operation, RemoveBundle):
                if pack := entry.get("pid"):
                    retired.add(pack)
                removed.add(name)
                del entries[name]
                if on_compile is not None:
                    on_compile(finished, len(names), name)
                continue
            value = operation.member
            metadata = operation.metadata
        if pack := entry.get("pid"):
            retired.add(pack)
        member, archive = _member_archive(name, value)
        member_identity = _update_entry(entry, member, archive, metadata)
        _require_new_markers(previous, entry, previous_member, member, member_identity)
        generated[name] = archive, member_identity
        if on_compile is not None:
            on_compile(finished, len(names), name)
    _retire_packs(entries, packs, retired)
    return generated, removed


def _warn_logical_duplicates(bundles, assets):
    """Warn once per logical name that two or more published bundles share, when a patch added one of them."""
    added = {name for name, (_, operation, _) in assets.items() if isinstance(operation, AddBundle)}
    groups = defaultdict(list)
    for name in bundles:
        groups[stock_base.logical_name(name)].append(name)
    for logical, found in sorted(groups.items()):
        if len(found) > 1 and added.intersection(found):
            record_warning(
                LOGICAL_NAME_ITEM, f"资源逻辑名重复：{logical}（{'、'.join(sorted(found))}），客户端会把它们视作同一下载。",
            )


def compose(
    manifest_bytes, raw_index, patches, *, read_member=None, compilers=None, field_member_digests=None,
    on_compile: Progress | None = None, parsed_index: ResourceIndex | None = None,
):
    """Compose a resource candidate from a pinned base and verified member inputs without publishing it."""
    compilers = compilers if compilers is not None else {}
    wire_names = {}
    data, entries, packs = _load_manifest(manifest_bytes, raw_index, wire_names)
    base_version, old_index_name = data["versionId"], data["manifestName"]
    ordered = _order_patches(patches)
    hashes = {}
    assets, fields, route_edits, address_edits = _collect(ordered, hashes)
    field_members, actual_digests = _read_field_inputs(entries, fields, read_member, field_member_digests)
    build_key = _build_key(manifest_bytes, raw_index, ordered, compilers, actual_digests, hashes)

    try:
        original = parsed_index
        if original is None or original.raw is not raw_index:
            original = read_resource_index(raw_index)
        _assert_index(old_index_name, entries, original.bundles)
        generated, removed = _apply_assets(
            entries, packs, old_index_name, assets, fields, compilers=compilers, read_member=read_member,
            field_members=field_members, on_compile=on_compile,
        )
        bundles, addresses = original.bundles.copy(), original.addresses.copy()
        _apply_routes(bundles, route_edits)
        _apply_routes(addresses, address_edits)
        for name in removed:
            if name in route_edits and name in bundles:
                raise ResourcePatchError(f"Cannot update the bundle index route for removed resource {name}")
            bundles.pop(name, None)
        _assert_index(old_index_name, entries, bundles)
        _warn_logical_duplicates(bundles, assets)
        new_index = write_resource_index(original, bundles, addresses)
    except ResourceIndexError as error:
        raise ResourcePatchError(str(error)) from error

    index_entry = None
    if new_index != raw_index:
        index_name = f"{md5(new_index).hexdigest()}.idx"
        if index_name in entries or index_name in packs:
            raise ResourcePatchError(f"Generated index name conflicts with an existing bundle: {index_name}")
        new_archive = _archive(index_name, new_index)
        index_entry = entries.pop(old_index_name)
        index_entry["name"] = index_name
        member_identity = _update_entry(index_entry, new_index, new_archive)
        index_entry["hash"] = ""
        entries = {index_name: index_entry, **entries}
        data["manifestName"] = index_name
        generated[index_name] = new_archive, member_identity

    if not assets and not fields and new_index == raw_index:
        downloads = _downloads(base_version, entries, packs, wire_names, generated, hashes)
        return Candidate(base_version, base_version, _sha256(manifest_bytes), build_key, manifest_bytes, raw_index, MappingProxyType(downloads))

    data["abInfos"] = list(entries.values())
    data["packInfos"] = list(packs.values())
    data["versionId"] = ""
    wire_names.clear()
    entries, packs = _resources(data, wire_names)
    downloads = _downloads(base_version, entries, packs, wire_names, generated, hashes)
    digest = _sha256(_json([
        base_version, _sha256(manifest_bytes), data,
        {filename: download.sha256 for filename, download in downloads.items() if download.payload is not None},
    ]))
    prefix = base_version.rpartition("-")[0] or base_version
    version = f"{prefix}-{digest[:16]}"
    data["versionId"] = version
    if index_entry is not None:
        index_entry["hash"] = version
    return Candidate(base_version, version, digest, build_key, _json(data), new_index, MappingProxyType(downloads))
