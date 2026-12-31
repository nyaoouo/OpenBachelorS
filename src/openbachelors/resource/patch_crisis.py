import asyncio
from collections.abc import Callable, Sequence
from hashlib import md5, sha256
from io import BytesIO
from struct import unpack_from
from zipfile import BadZipFile, ZipFile
from zlib import error as ZipDataError

from ..crisis_v2 import assets as crisis
from ..crisis_v2 import rune_icon
from .gacha_bundle import read_bundle
from .gacha_linkage_asset import check_bundle, mono_script
from ..util.helper import get_asset_filename
from ..crisis_v2.season import LOCAL_CATALOG_REWARD_END, LOCAL_CATALOG_START
from .entry_hub import HUB_ADDRESS
from .inputs import AssetInput, Digest
from .patch import (
    AddBundle, AddressEdit, BundleArchive, BundleIndexEdit, BundleMetadata, FieldEdit, Patch, ResourcePatchError,
)
from .patch_hub import ENTRY_HUB_COMPILER
from .patch_index import AssetRoute, BundleRoute
from .sources import packaged_cdn_input
from .stock_base import StockIndex, log_off


RUNE_HUB = "arts/ui/[uc]crisisv2.ab"
RUNE_HUB_ADDRESS = "dyn/arts/ui/[uc]crisisv2/runeicon/rune_icon_hub.asset"


def icon_archive_input():
    row = rune_icon.archive()
    return packaged_cdn_input({**row, "cdnVersion": row["path"].split("/")[0]})


def icon_patch(hub, payload):
    row = rune_icon.archive()
    name = row["member"]
    edits = [
        AddBundle(name, BundleArchive(payload, row["memberSha256"]), BundleMetadata(hash=row["hash"])),
        BundleIndexEdit(name, None, BundleRoute(name)),
    ]
    keys = rune_icon.icon_keys()
    for address, asset, path in crisis.resource_addresses(
        "arts/ui/crisis/runeicon", (f"{key}.png" for key in keys), "assets/torappu/dynamicassets/",
    ):
        edits.append(AddressEdit(address, None, AssetRoute(address, name, asset, path)))
        edits.append(FieldEdit(hub, ENTRY_HUB_COMPILER, (RUNE_HUB_ADDRESS, keys[asset]), None, address))
    return Patch("crisis-rune-icon", tuple(edits))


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
    return [asset for season in crisis.SEASONS for asset in crisis_archive_inputs(season).values()] + [icon_archive_input()]


def season_art_inputs() -> dict[str, dict[str, AssetInput]]:
    """The art inputs of every defined season, by season id."""
    return {season.id: crisis_archive_inputs(season) for season in crisis.SEASONS}


async def acquire_season_art(art: dict, try_acquire: Callable) -> dict:
    """The acquired bundles of the seasons that have all of them; a season lacking one stays out."""
    async def acquire(season_id, inputs):
        found = {}
        for asset in inputs.values():
            result, reason = await try_acquire(asset)
            if result is None:
                log_off(f"crisis-season:{season_id}", reason)
                return {}
            found[asset] = result
        return found

    acquired = {}
    for found in await asyncio.gather(*(acquire(*season) for season in art.items())):
        acquired.update(found)
    return acquired


def acquired_seasons(art: dict, acquired: dict) -> tuple[list[crisis.CrisisSeason], dict[str, AssetInput]]:
    """The seasons whose art was acquired, and the input of each of their bundles."""
    ids = [season_id for season_id, inputs in art.items() if all(asset in acquired for asset in inputs.values())]
    return [crisis.SEASONS.get(i) for i in ids], {name: asset for i in ids for name, asset in art[i].items()}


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
    seasons: Sequence[crisis.CrisisSeason],
) -> Patch | None:
    """Declare the edits of all seasons with art, using checked base members and archived artwork transports."""
    if not seasons:
        return None
    table, scripts, hub = crisis_member_names(index)
    check_bundle(read_member(scripts), scripts, crisis.SCRIPTS)
    _, _, data = read_bundle(read_member(table))
    edits = [
        FieldEdit(scripts, "mono-script", (path_id,), None, mono_script(name, properties, "Torappu.UI.CrisisV2").hex())
        for path_id, name, properties in crisis.SCRIPTS
    ]
    cards = crisis.CARD_BUNDLE
    edits.extend((AddBundle(cards, crisis.CARDS.read_bytes()), BundleIndexEdit(cards, None, BundleRoute(cards))))
    for season in seasons:
        window = crisis.locate_window(data, season)
        edits.extend(
            FieldEdit(table, "flatbuffer-i64", (offset,), unpack_from("<q", data, offset)[0], value)
            for offset, value in ((window, LOCAL_CATALOG_START), (window + 8, LOCAL_CATALOG_REWARD_END))
        )
        edits.append(FieldEdit(hub, ENTRY_HUB_COMPILER, (HUB_ADDRESS, season.id), None, season.card))
        address, asset, path = crisis.card_route(season)
        edits.append(AddressEdit(address, None, AssetRoute(address, cards, asset, path)))
        for name, directory, assets, dependencies in (
            (season.bundle, season.directory, season.assets, (scripts,) if season.shared_scripts else ()),
            (season.theme_bundle, "arts/ui/stage/hometheme", (f"{season.id}.png",), ()),
        ):
            edits.extend((
                _artwork(season, name, read_transport(name)),
                BundleIndexEdit(name, None, BundleRoute(name, direct=dependencies)),
            ))
            edits.extend(
                AddressEdit(address, None, AssetRoute(address, name, asset, path))
                for address, asset, path in crisis.resource_addresses(directory, assets, season.asset_root)
            )
    return Patch("crisis-entry", tuple(edits))
