from collections.abc import Callable
from hashlib import md5, sha256
from io import BytesIO
from struct import unpack_from
from zipfile import BadZipFile, ZipFile
from zlib import error as ZipDataError

from ..crisis_v2 import assets as crisis
from .gacha_bundle import read_bundle
from .gacha_linkage_asset import check_bundle, mono_script
from .helper import get_asset_filename
from ..crisis_v2.season import LOCAL_CATALOG_REWARD_END, LOCAL_CATALOG_START
from .entry_hub import HUB_ADDRESS
from .resource_inputs import AssetInput, Digest
from .resource_patch import (
    AddBundle, AddressEdit, BundleArchive, BundleIndexEdit, BundleMetadata, FieldEdit, Patch, ResourcePatchError,
)
from .resource_patch_hub import ENTRY_HUB_COMPILER
from .resource_patch_index import AssetRoute, BundleRoute
from .stock_base import StockIndex


def crisis_member_names(index: StockIndex) -> tuple[str, str, str]:
    """Resolve the season table, shared scripts and terminal hub in the selected base index."""
    return index.locate("crisis"), index.scripts_name(), index.locate("hub")


def crisis_archive_inputs(season: crisis.CrisisSeason, platform: str = "Android") -> dict[str, AssetInput]:
    return {
        name: AssetInput(
            platform, season.archive_version, get_asset_filename(name),
            complete_members=((name, Digest("md5", checksum, member_size)),), transport_size=transport_size,
        )
        for name, (_, checksum, transport_size, member_size) in season.art.items()
    }


def all_crisis_archive_inputs() -> list[AssetInput]:
    """The art of every defined season, configured or not."""
    return [asset for season in crisis.SEASONS for asset in crisis_archive_inputs(season).values()]


def _artwork(season, name, payload):
    marker, checksum, transport_size, member_size = season.art[name]
    if not isinstance(payload, bytes) or len(payload) != transport_size:
        raise ResourcePatchError(f"Crisis artwork transport has an unexpected size: {name}")
    try:
        with ZipFile(BytesIO(payload)) as archive:
            if archive.namelist() != [name]:
                raise ResourcePatchError(f"Crisis artwork transport does not contain exactly {name}")
            member = archive.read(name)
    except (BadZipFile, KeyError, RuntimeError, NotImplementedError, ZipDataError) as error:
        raise ResourcePatchError(f"Invalid crisis artwork transport: {name}") from error
    if len(member) != member_size or md5(member).hexdigest() != checksum:
        raise ResourcePatchError(f"Crisis artwork member does not match its archive identity: {name}")
    return AddBundle(name, BundleArchive(payload, sha256(member).hexdigest()), BundleMetadata(hash=marker, md5=checksum))


def crisis_patch(
    index: StockIndex, read_member: Callable[[str], bytes], read_transport: Callable[[str], bytes],
) -> Patch | None:
    """Declare season edits using checked base members and archived artwork transports."""
    season = crisis.active_season()
    if season is None:
        return None
    table, scripts, hub = crisis_member_names(index)
    check_bundle(read_member(scripts), scripts, crisis.SCRIPTS)
    _, _, data = read_bundle(read_member(table))
    window = crisis.locate_window(data, season)
    edits = [
        FieldEdit(table, "flatbuffer-i64", (offset,), unpack_from("<q", data, offset)[0], value)
        for offset, value in ((window, LOCAL_CATALOG_START), (window + 8, LOCAL_CATALOG_REWARD_END))
    ]
    edits.extend(
        FieldEdit(scripts, "mono-script", (path_id,), None, mono_script(name, properties, "Torappu.UI.CrisisV2").hex())
        for path_id, name, properties in crisis.SCRIPTS
    )
    edits.append(FieldEdit(
        hub, ENTRY_HUB_COMPILER, (HUB_ADDRESS, season.id), None, f"{season.directory}/entry/img_home",
    ))
    for name, directory, assets, dependencies in (
        (season.bundle, season.directory, season.assets, (scripts,)),
        (season.theme_bundle, "arts/ui/stage/hometheme", (f"{season.id}.png",), ()),
    ):
        edits.extend((
            _artwork(season, name, read_transport(name)),
            BundleIndexEdit(name, None, BundleRoute(name, direct=dependencies)),
        ))
        edits.extend(
            AddressEdit(address, None, AssetRoute(address, name, asset, path))
            for address, asset, path in crisis.resource_addresses(directory, assets)
        )
    return Patch("crisis-entry", tuple(edits))
