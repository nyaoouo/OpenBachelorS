import json
import os
from dataclasses import dataclass
from functools import lru_cache
from hashlib import file_digest, sha256
from pathlib import Path

from ..const.filepath import ASSET_DIRPATH


MANIFEST_NAME = "hot_update_list.json"
SIDE_STORY_RESOURCES = Path("data/side_story_resources")


@dataclass(frozen=True)
class Roots:
    release: Path | None
    generated: Path | None


def _root(value):
    if value is None:
        return None
    root = Path(value)
    if not root.is_absolute():
        raise ValueError("Managed asset roots must be absolute")
    return root


def active_roots():
    return Roots(
        _root(os.environ.get("OBS_ASSET_RELEASE_ROOT")),
        _root(os.environ.get("OBS_ASSET_GENERATED_ROOT")),
    )


@lru_cache(maxsize=4)
def _retained_roots(encoded):
    return tuple(
        Roots(_root(row.get("releaseRoot")), _root(row.get("generatedRoot")))
        for row in json.loads(encoded)
    )


def read_roots():
    current = active_roots()
    return (current, *_retained_roots(os.environ.get("OBS_ASSET_RETAINED_ROOTS", "[]")))


@lru_cache(maxsize=8)
def release_manifest(root):
    if root is None:
        return None, {}
    manifest = json.loads((root / "assets-release.json").read_bytes())
    return manifest.get("activeResVersion"), {row["path"]: row["sha256"] for row in manifest["files"]}


def active_version():
    return release_manifest(active_roots().release)[0]


def release_path(roots, version, filename):
    path = f"{version}/{filename}"
    if path in release_manifest(roots.release)[1]:
        return roots.release / path
    return None


@lru_cache(maxsize=4)
def packaged_assets(root):
    try:
        manifest = json.loads((root / "catalog.json").read_bytes())
    except FileNotFoundError:
        return {}
    return {row["path"]: row for row in manifest["files"]}


def packaged_path(version, filename):
    root = SIDE_STORY_RESOURCES.absolute()
    key = f"{version}/{filename}"
    if key in packaged_assets(root):
        return root / key
    return None


def explicit_roots(version):
    return next(
        (roots for roots in read_roots() if release_manifest(roots.release)[0] == version),
        None,
    )


def explicit_version_path(owner, version, filename):
    for roots in (owner, *read_roots()):
        path = release_path(roots, version, filename)
        if path is not None and path.is_file():
            return path
    return None


def generated_path(*parts):
    return (active_roots().generated or Path(ASSET_DIRPATH)).joinpath(*parts)


def download_path(version, filename, roots=None):
    roots = roots if roots is not None else active_roots()
    root = roots.generated / "downloads" if roots.generated is not None else Path(ASSET_DIRPATH)
    return root / version / filename


def source_path(version, filename, roots=None):
    roots = roots if roots is not None else active_roots()
    release = release_path(roots, version, filename)
    if release is not None:
        return release
    if packaged := packaged_path(version, filename):
        return packaged
    downloaded = download_path(version, filename, roots)
    return downloaded if downloaded.is_file() else Path(ASSET_DIRPATH) / version / filename


def version_key(purpose):
    generated = active_roots().generated
    if generated is None:
        return None
    return sha256(f"{generated}:{purpose}".encode()).hexdigest()[:7]


@dataclass(frozen=True)
class Publication:
    manifest: Path
    source_version: str
    files: dict[str, str]
    roots: Roots


def publication(version):
    for roots in read_roots():
        if roots.generated is None:
            continue
        directory = roots.generated / version / ".published"
        try:
            record = json.loads((directory / "files.json").read_bytes())
        except FileNotFoundError:
            continue
        return Publication(directory / MANIFEST_NAME, record["sourceVersion"], record["files"], roots)
    return None


def freeze_publication(version, manifest, source_version, paths):
    from ..gacha.schedule import write_atomic

    directory = generated_path(version, ".published")
    frozen_manifest = directory / MANIFEST_NAME
    write_atomic(frozen_manifest, manifest)
    record = {
        "sourceVersion": source_version,
        "files": {name: str(Path(path).absolute()) for name, path in paths.items()},
    }
    write_atomic(directory / "files.json", json.dumps(record).encode())
    return frozen_manifest


def digest(path):
    with path.open("rb") as source:
        return file_digest(source, "sha256").hexdigest()


def validate_release_identity(roots):
    if roots.release is None:
        return
    retained = read_roots()[1:]
    older_files = [release_manifest(item.release)[1] for item in retained]
    cache_roots = [Path(ASSET_DIRPATH)]
    cache_roots.extend(item.generated / "downloads" for item in retained if item.generated is not None)
    for name, expected in release_manifest(roots.release)[1].items():
        known = {files[name] for files in older_files if name in files}
        known.update(digest(root / name) for root in cache_roots if (root / name).is_file())
        if known and known != {expected}:
            raise ValueError(f"Managed asset would replace published bytes: {name}")


def validate_activation():
    from . import gacha_bundle
    from ..gacha import schedule as gacha_schedule
    from ..crisis_v2 import assets as crisis_v2_assets
    from ..quest import weekly_supply

    roots = active_roots()
    if roots.generated is None and roots.release is None:
        return
    validate_release_identity(roots)
    version = active_version()
    schedule = gacha_schedule.load_schedule()
    weekly = weekly_supply.configured()
    if version is not None:
        path = release_path(roots, version, MANIFEST_NAME)
        manifest = json.loads(path.read_bytes()) if path is not None else None
        if (
            not isinstance(manifest, dict)
            or manifest.get("versionId") != version
            or not isinstance(manifest.get("abInfos"), list)
        ):
            raise ValueError("Managed asset manifest does not match the active resource version")
        if publication(version):
            raise ValueError("The selected resource version is already a local publication")
    if version not in (None, gacha_schedule.base_version()):
        if schedule or weekly or any(
            crisis_v2_assets.stock_overlay_available(roots) for roots in read_roots()
        ):
            raise ValueError("The selected resource version cannot preserve the current local overlays")
        return
    if schedule:
        if (
            not gacha_schedule.schedule_supported()
            or not gacha_bundle.is_published_version(
                gacha_schedule.resource_version(schedule),
                require_shop=bool(gacha_schedule.open_contract_shop_windows(schedule)),
            )
        ):
            raise ValueError("The current local gacha schedule was not prepared in the candidate")
    if weekly and weekly_supply.unavailable_reason() is None:
        weekly_supply.prepare_asset()
