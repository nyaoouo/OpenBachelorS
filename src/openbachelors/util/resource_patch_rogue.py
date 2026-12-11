from collections.abc import Callable
from dataclasses import dataclass
from hashlib import sha256
from io import BytesIO
from zipfile import BadZipFile, ZipFile
from zlib import error as ZipDataError

from . import stock_base
from .helper import get_asset_filename
from .resource_inputs import AssetInput
from .resource_patch import BundleArchive, BundleMetadata, Patch, ReplaceBundle, ResourcePatchError, _load_manifest
from .resource_runtime_sources import FILES_ITEM, _file_reason, _pinned_transport, pin_mismatch, pins_present


@dataclass(frozen=True)
class RogueSceneRepair:
    stage: str
    bundle: str


BLACKFLOW_REPAIR = RogueSceneRepair(
    stage="ro6_b_4", bundle="scenes/obt/roguelike/ro6/level_rogue6_b-4/level_rogue6_b-4.ab",
)


def _scene_entry(entries, repair):
    """The packed manifest entry of the scene, or None (after an off row) when no repair applies."""
    item = f"rogue-repair:{repair.stage}"
    entry = entries.get(repair.bundle)
    if entry is None:
        stock_base.log_off(item, "当前资源没有此关卡场景，无法修复。")
    elif "pid" not in entry:
        stock_base.log_off(item, "当前资源已单独提供此关卡场景，无需修复。")
    else:
        return entry
    return None


def rogue_repair_input(manifest_bytes, raw_index, *, enabled=False, repair=BLACKFLOW_REPAIR) -> AssetInput | None:
    """Declare the scene's standalone transport at the current version, or None when no repair applies."""
    if not enabled:
        return None
    manifest, entries, _ = _load_manifest(manifest_bytes, raw_index)
    entry = _scene_entry(entries, repair)
    if entry is None:
        return None
    return _transport_input(manifest["versionId"], entry, repair)


def _transport_input(version, entry, repair):
    filename, size = get_asset_filename(repair.bundle), entry["totalSize"]
    pin = _pinned_transport(version, filename, size)
    if pin is None:
        if pins_present():
            pin_mismatch(FILES_ITEM, _file_reason(filename), f"No verified transport identity for roguelike scene {repair.stage}")
        return AssetInput("Android", version, filename, transport_size=size, unverified=True)
    members = ((repair.bundle, pin.member),) if pin.member is not None else ()
    return AssetInput("Android", version, filename, transport=pin.transport, complete_members=members, transport_size=size)


def rogue_repair_patch(
    manifest_bytes, raw_index, read_transport: Callable[[AssetInput], bytes], *, enabled=False, repair=BLACKFLOW_REPAIR,
) -> Patch | None:
    """Publish the scene's standalone original separately from its aggregate pack."""
    if not enabled:
        return None
    manifest, entries, _ = _load_manifest(manifest_bytes, raw_index)
    patch_id, name = f"rogue-repair:{repair.stage}", repair.bundle
    entry = _scene_entry(entries, repair)
    if entry is None:
        return Patch(patch_id, (), parameters={"stage": repair.stage})
    payload = read_transport(_transport_input(manifest["versionId"], entry, repair))
    if not isinstance(payload, bytes):
        raise ResourcePatchError(f"Missing transport for roguelike scene {repair.stage}")
    try:
        with ZipFile(BytesIO(payload)) as package:
            if package.namelist() != [name]:
                raise ResourcePatchError(f"Unexpected archive membership for roguelike scene {repair.stage}")
            member = package.read(name)
    except (BadZipFile, OSError, RuntimeError, ZipDataError) as error:
        raise ResourcePatchError(f"Invalid archive for roguelike scene {repair.stage}") from error
    if not stock_base.matches_entry(member, entry):
        raise ResourcePatchError(f"Roguelike scene member checksum or size mismatch: {repair.stage}")

    archive = BundleArchive(payload, sha256(member).hexdigest())
    metadata = BundleMetadata(hash=entry["hash"], md5=entry["md5"])
    return Patch(
        patch_id, (ReplaceBundle(name, entry["md5"], archive, metadata),),
        inputs=(sha256(payload).hexdigest(),), parameters={"stage": repair.stage},
    )
