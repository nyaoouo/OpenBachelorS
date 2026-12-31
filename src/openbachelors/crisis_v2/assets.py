import json
from collections.abc import Mapping
from dataclasses import dataclass
from hashlib import md5, sha256
from io import BytesIO
from pathlib import Path
from struct import pack, pack_into
from zipfile import BadZipFile, ZIP_DEFLATED, ZipFile

from ..const.filepath import CRISIS_V2_TABLE
from ..registry import Entry, Registry
from ..resource import gacha_bundle, gacha_history, gacha_linkage_asset, stock_base
from ..gacha import schedule
from ..resource import entry_hub
from ..util.const_json_loader import const_json_loader
from ..util.helper import get_asset_filename
from .season import (
    LOCAL_CATALOG_REWARD_END, LOCAL_CATALOG_START, crisis_catalog, map_gaps, official_season_id, selected_season,
)
from ..resource.state import active_resources
from ..resource.runtime_assets import generated_path, source_path, version_key
from ..resource.stock_base import StockError


SEASONS_DATA = "data/opening_crisis_seasons.json"
CARDS = Path("data/crisis_home_cards/cards.ab")
CARD_BUNDLE = "arts/ui/stage/crisis_home_cards.ab"
GACHA_VERSION_MARKER = "f"
SCRIPTS = (
    (-9056857990360666414, "CrisisV2SeasonAtlasResHolder", "3db7f91ef10e7fac6a9a663a22e4773c"),
    (1982648692164491783, "CrisisV2EntrySeasonResHolder", "c334a02c44035ae2a8c2fcc1f66d2912"),
)


@dataclass(frozen=True, kw_only=True)
class CrisisSeason(Entry):
    """The entry art of one season; `id` is the season id of the client tables."""

    archive_version: str  # official resource version the two bundles come from
    season_art: tuple[str, str, int, int]  # version hash, md5, size, unpacked size
    theme_art: tuple[str, str, int, int]  # the same of the home theme bundle
    assets: tuple[str, ...]  # files of the season bundle, below its directory
    asset_root: str = "dyn/"  # where the bundles keep their assets
    shared_scripts: bool = True  # the season bundle refers to the client's shared script bundle

    @property
    def directory(self) -> str:
        return f"crisisv2seasons/[uc]{self.id}"

    @property
    def bundle(self) -> str:
        return self.directory + ".ab"

    @property
    def theme_bundle(self) -> str:
        return f"spritepack/ui_zone_home_theme_{self.id}.ab"

    @property
    def card(self) -> str:
        """Address of the terminal card, which the client draws at native size; `img_home` is too large for it."""
        return f"arts/ui/stage/[uc]homeentry/{self.id}"

    @property
    def art(self) -> Mapping[str, tuple[str, str, int, int]]:
        return {self.bundle: self.season_art, self.theme_bundle: self.theme_art}


def _art(row):
    return row["hash"], row["md5"], row["totalSize"], row["abSize"]


def _seasons():
    return tuple(
        CrisisSeason(
            id=season_id, archive_version=row["archiveVersion"], season_art=_art(row["seasonBundle"]),
            theme_art=_art(row["themeBundle"]), assets=tuple(row["assets"]),
            asset_root=row.get("assetRoot", "dyn/"), shared_scripts=row.get("sharedScripts", True),
        )
        for season_id, row in const_json_loader[SEASONS_DATA].copy().items()
    )


SEASONS = Registry("crisis-seasons", _seasons)


def asset_path(res_version, filename):
    return generated_path(res_version, filename)


def stock_version():
    return schedule.base_version()


def version_prefix():
    return stock_version().rsplit("-", 1)[0] + "-"


def local_version():
    # The id changes with the published seasons, so a client never keeps the manifest of another set.
    ids = ",".join(season.id for season in published_seasons())
    return version_prefix() + "c" + (version_key(f"crisis:{ids}") or sha256(ids.encode()).hexdigest()[:7])


def table_entry():
    return stock_base.stock_index().locate("crisis")


def season_window(season):
    table = const_json_loader[CRISIS_V2_TABLE]["seasonInfoDataMap"]
    if season.id not in table:
        raise StockError(f"危机合约数据表中没有赛季 {season.id}。")
    return table[season.id]["startTs"], table[season.id]["endTs"]


def locate_window(data, season):
    window = pack("<qq", *season_window(season))
    positions = []
    position = data.find(window)
    while position >= 0:
        positions.append(position)
        position = data.find(window, position + 1)
    return stock_base.only(positions, "危机合约赛季档期")


def read_season_table(path=None):
    name = table_entry()
    return gacha_bundle.read_bundle(
        stock_base.read_member_checked(path if path is not None else stock_base.local_path(name), name)
    )


def archive_path(season, name, roots=None):
    return source_path(season.archive_version, get_asset_filename(name), roots)


def check_archive(season, name, roots=None):
    """The archive art file is local and equals its recorded size and md5, as `publish_manifest` requires."""
    path = archive_path(season, name, roots)
    version_hash, md5_hash, size, raw_size = season.art[name]
    try:
        if path.stat().st_size != size:
            raise ValueError("size")
        read_bundle(path, dict(name=name, md5=md5_hash, abSize=raw_size))
    except FileNotFoundError as error:
        raise StockError(f"缺少危机合约赛季资源 {path.name}。") from error
    except (OSError, BadZipFile, KeyError, ValueError) as error:
        raise StockError(f"危机合约赛季资源与记录不符：{path.name}。") from error


def season_art_state(roots=None):
    """The seasons whose art is local and as recorded, and the reason for each of the others."""
    ready, reasons = [], {}
    for season in SEASONS:
        paths = [archive_path(season, name, roots) for name in season.art]
        try:
            if missing := next((path for path in paths if not path.is_file()), None):
                raise StockError(f"缺少危机合约赛季资源 {missing.name}。")
            stock_base.memoized(
                f"crisis-art:{season.id}", paths, lambda: [check_archive(season, name, roots) for name in season.art],
            )
        except StockError as error:
            reasons[season.id] = str(error)
        else:
            ready.append(season)
    return tuple(ready), reasons


def check(roots=None):
    """Read-only: the entry overlay's inputs are local and checked for the seasons with art; a failure names its file."""
    seasons, reasons = season_art_state(roots)
    if not seasons:
        raise StockError(next(iter(reasons.values()), "没有定义任何危机合约赛季。"))
    index = stock_base.stock_index()
    names = (index.name, gacha_linkage_asset.entry_name(), table_entry(), entry_hub.entry_name())
    for path in (source_path(stock_version(), get_asset_filename(name), roots) for name in names):
        if not path.is_file():
            raise StockError(f"缺少危机合约入口所需的资源 {path.name}。")
    gacha_linkage_asset.check(SCRIPTS)
    entry_hub.check()
    table = stock_base.local_path(table_entry())

    def windows():
        data = read_season_table(table)[2]
        return [locate_window(data, season) for season in seasons]

    stock_base.memoized("crisis-table:" + ",".join(season.id for season in seasons), [table], windows)


def stock_overlay_available(roots=None):
    if not schedule.stock_schedule_supported():
        return False
    try:
        check(roots)
    except StockError as error:
        stock_base.log_off("crisis-entry", str(error))
        return False
    return True


def active_resource_version(res_version):
    if not supported() or not stock_overlay_available():
        return res_version
    if res_version == stock_version():
        return local_version()
    return version_prefix() + GACHA_VERSION_MARKER + res_version[-7:]


def published_seasons():
    """The seasons whose entry art is published; empty keeps the entry overlay off."""
    if active := active_resources():
        ids = active.settings.get("activeCrisisSeason") or ()
        # A publication made before all seasons were published names one season.
        ids = (ids,) if isinstance(ids, str) else ids
        return tuple(season for season in SEASONS if season.id in ids)
    return season_art_state()[0]


def publication_gap():
    """Why the active publication opens no crisis entry, or None."""
    return None if published_seasons() else "当前资源发布不含任何危机合约赛季的入口资源。"


def unpublished_reasons():
    """Why each defined season that is not published has no entry."""
    if not active_resources():
        return season_art_state()[1]
    published = published_seasons()
    return {season.id: "当前资源发布不含该赛季的入口资源。" for season in SEASONS if season not in published}


def entry_reasons(season_ids):
    """Why each of these seasons cannot show its entry; a season that can is left out."""
    reasons = unpublished_reasons()
    for season_id in season_ids:
        if not SEASONS.get(season_id):
            reasons[season_id] = "缺少赛季入口资源的定义。"
    return reasons


def season_overlay_items():
    from .shop import season_shop_items

    reasons = unpublished_reasons()
    if len(reasons) == len(tuple(SEASONS)):
        reasons = {}  # with no season published, the row crisis-entry says why
    official = official_season_id()
    if official and not SEASONS.get(official):
        reasons[official] = f"{SEASONS_DATA} 中没有赛季 {official} 的定义，无法为它启用终端的危机合约入口。"
    elif official and crisis_catalog(official) is None:
        reasons[official] = "缺少可用的赛季地图数据。"
    if official in reasons and (current := selected_season()):
        reasons[official] += f"当前开放 {current}。"
    items = [{"id": f"crisis-season:{key}", "state": "off", "reason": reason} for key, reason in reasons.items()]
    items.extend(season_shop_items())
    return items + [{"id": key, "state": "off", "reason": reason} for key, reason in map_gaps()]


def supported():
    return schedule.schedule_supported() and published_seasons()


def source_version(res_version):
    if not supported():
        return None
    if res_version == local_version():
        return stock_version()
    if res_version.startswith(version_prefix() + GACHA_VERSION_MARKER) and len(res_version) == len(stock_version()):
        return version_prefix() + "b" + res_version[-7:]
    return None


def archive_asset(filename):
    for season in SEASONS:
        if any(filename == get_asset_filename(name) for name in season.art):
            return source_path(season.archive_version, filename)
    return None


def resource_addresses(directory, entries, asset_root):
    for entry in entries:
        stem = entry.rsplit(".", 1)[0]
        yield f"{directory}/{stem}", stem.rsplit("/", 1)[-1], f"{asset_root}{directory}/{entry}"


def card_route(season):
    return season.card, season.id, f"dyn/{season.card}.png"


def extend_crisis_index(index, seasons):
    reader = gacha_history
    data = index[reader.PAYLOAD_OFFSET:]
    raw_count, bundles, assets = reader.read_index(data)
    scripts = next(
        number for number, bundle in enumerate(bundles)
        if reader.string(data, reader.field(data, bundle, 0)) == gacha_linkage_asset.entry_name()
    )
    additions = [(CARD_BUNDLE, tuple(card_route(season) for season in seasons), 0, [], [])]
    for season in seasons:
        additions.append((
            season.bundle, tuple(resource_addresses(season.directory, season.assets, season.asset_root)),
            0, [scripts] if season.shared_scripts else [], [],
        ))
        theme = resource_addresses("arts/ui/stage/hometheme", (season.id + ".png",), season.asset_root)
        additions.append((season.theme_bundle, tuple(theme), 0, [], []))
    return reader.extend_index(index, raw_count, bundles, assets, additions)


def read_bundle(path, entry):
    with ZipFile(path) as archive:
        data = archive.read(entry["name"])
    digest = entry["md5"]
    if len(data) != entry["abSize"] or (len(digest) == 32 and md5(data).hexdigest() != digest):
        raise ValueError(f"Resource bundle does not match its manifest: {entry['name']}")
    return data


def build_season_table(seasons):
    header, directory, data = read_season_table()
    # Keep the client DB's active windows consistent with the local server seasons.
    for position in [locate_window(data, season) for season in seasons]:
        pack_into("<qq", data, position, LOCAL_CATALOG_START, LOCAL_CATALOG_REWARD_END)
    return gacha_bundle.pack_asset(table_entry(), header, directory, data)


def build_entry_hub(source, seasons):
    hub = None
    for season in seasons:
        if hub is None:
            hub = entry_hub.build_asset(source, season.id, season.card)
            continue
        with ZipFile(BytesIO(hub)) as archive:
            bundle = archive.read(entry_hub.entry_name())
        hub = entry_hub.build_bundle(entry_hub.entry_name(), bundle, season.id, season.card)
    return hub


def replace_asset_entry(entry, asset):
    with ZipFile(BytesIO(asset)) as archive:
        bundle = archive.read(entry["name"])
    digest = md5(bundle).hexdigest()
    entry.update(hash=digest, md5=digest, totalSize=len(asset), abSize=len(bundle))


def publish_manifest(res_version, manifest, index_path, scripts_path):
    seasons = published_seasons()
    entries = {entry["name"]: entry for entry in manifest["abInfos"]}
    index_entry = entries[manifest["manifestName"]]
    scripts_entry = entries[gacha_linkage_asset.entry_name()]
    index = extend_crisis_index(read_bundle(index_path, index_entry), seasons)
    scripts = gacha_linkage_asset.build_script_archive(
        read_bundle(scripts_path, scripts_entry), SCRIPTS, "Torappu.UI.CrisisV2",
    )
    season_table = build_season_table(seasons)
    hub_filename = get_asset_filename(entry_hub.entry_name())
    hub = build_entry_hub(source_path(stock_version(), hub_filename), seasons)
    replace_asset_entry(entries[table_entry()], season_table)
    hub_entry = entries[entry_hub.entry_name()]
    replace_asset_entry(hub_entry, hub)
    # The client can download the modified hub separately from the stock lpack_init5.
    del hub_entry["pid"]
    next_cid = max(row["cid"] for row in manifest["abInfos"] + (manifest.get("packInfos") or [])) + 1
    art = [item for season in seasons for item in season.art.items()]
    for cid, (name, (version_hash, md5_hash, size, raw_size)) in enumerate(art, next_cid):
        entry = dict(name=name, hash=version_hash, md5=md5_hash, totalSize=size, abSize=raw_size, cid=cid)
        path = archive_asset(get_asset_filename(name))
        if path.stat().st_size != size:
            raise ValueError(f"Resource archive size does not match its manifest: {name}")
        read_bundle(path, entry)
        manifest["abInfos"].append(entry)
    cards = gacha_bundle.pack_asset(CARD_BUNDLE, *gacha_bundle.read_bundle(CARDS.read_bytes()), stable=True)
    entry = dict(name=CARD_BUNDLE, cid=next_cid + len(art))
    replace_asset_entry(entry, cards)
    manifest["abInfos"].append(entry)

    digest = md5(index).hexdigest()
    name = digest + ".idx"
    index_archive = BytesIO()
    with ZipFile(index_archive, "w", ZIP_DEFLATED, compresslevel=3) as archive:
        archive.writestr(name, index)
    index_entry.update(
        name=name, hash=res_version, md5=digest, totalSize=index_archive.tell(), abSize=len(index),
    )
    scripts_entry.update(gacha_linkage_asset.script_archive_entry(scripts))
    manifest.update(versionId=res_version, manifestName=name)
    schedule.write_atomic(asset_path(res_version, get_asset_filename(name)), index_archive.getvalue())
    schedule.write_atomic(asset_path(res_version, get_asset_filename(gacha_linkage_asset.entry_name())), scripts)
    schedule.write_atomic(asset_path(res_version, get_asset_filename(table_entry())), season_table)
    schedule.write_atomic(asset_path(res_version, hub_filename), hub)
    schedule.write_atomic(asset_path(res_version, get_asset_filename(CARD_BUNDLE)), cards)
    schedule.write_atomic(asset_path(res_version, "hot_update_list.json"), json.dumps(manifest).encode())
    return manifest
