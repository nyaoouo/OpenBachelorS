import json
from hashlib import sha256
from pathlib import Path
from struct import pack_into, unpack_from
from threading import Lock
from zipfile import BadZipFile, ZipFile

from ..crisis_v2 import assets as crisis_v2_assets
from ..resource import runtime_assets, stock_base as stock
from ..resource.gacha_bundle import pack_asset, read_bundle
from ..resource.gacha_linkage_asset import unity_string
from ..gacha.schedule import write_atomic
from ..util.helper import get_asset_filename
from ..resource.entry_hub import hub_record, string_vector
from .home_bundles import (
    CATEGORY_TAB, HOME_BUNDLE_FIELDS, HOME_BUNDLE_PREFIX, home_bundle_definitions,
)
from ..resource.patch import ResourcePatchError, compose
from ..resource.patch_fields import field_compilers
from ..resource.patch_index import read_resource_index
from ..resource.state import active_resources


GP_HUB = "arts/shop/gpimages/gp_hub"
_lock = Lock()
_last_publication = None


def _background(item):
    return (
        f"arts/ui/homebackground/previewitem/{item}",
        (f"arts/ui/homebackground/itemicon/{item}", f"arts/ui/homebackground/artmagazinediyitem/{item}"),
        (f"arts/ui/homebackground/wrapper/{item}",),
    )


def _theme(item):
    return (
        f"arts/ui/hometheme/previewitem/{item}",
        (f"arts/items/icons/{item}", f"arts/ui/hometheme/artmagazinediyitem/{item}"),
        (f"arts/ui/hometheme/{item}",),
    )


def _avatar(item):
    icon = f"arts/ui/playeravatar/{item}"
    return icon, (icon,), (icon,)


def _name_card(item):
    icon = f"arts/items/icons/{item}"
    preview = f"arts/ui/namecardskin/artmagazinediyitem/{item}_0"
    return preview, (icon,), (icon, f"arts/ui/namecardskin/[uc]{item}/skin_style")


def _sticker(item):
    icon, preview = f"arts/items/icons/{item}", f"arts/ui/artmagazinesticker/{item}"
    return preview, (icon,), (icon, preview)


def _emoticon(item):
    icon = f"arts/items/icons/{item}"
    return icon, (icon,), (icon, f"ui/emoticon/theme/[uc]{item}/res_holder")


# Index addresses are lower-case whatever the item id's case.
_ADDRESSES = {
    "backgrounds": _background, "themes": _theme, "avatars": _avatar, "nameCards": _name_card, "stickers": _sticker,
    "emoticons": _emoticon,
}


def _selection(definition):
    field = [field for field, _ in HOME_BUNDLE_FIELDS if definition.get(field)][0]
    return _ADDRESSES[field](definition[field][0].lower())[:2]


def _required_addresses(definition):
    return {
        address for field, _ in HOME_BUNDLE_FIELDS for item in definition.get(field, ())
        for address in _ADDRESSES[field](item.lower())[2]
    }


def _asset_bundles(index, wanted):
    data = index[stock.PAYLOAD_OFFSET:]
    _, bundles, assets = stock.read_index(data)
    found = {}
    for row in assets:
        path = stock.string(data, stock.field(data, row, 0))
        if path in wanted:
            if path in found:
                raise stock.StockError(f"资源地址不唯一：{path}")
            bundle = bundles[stock.uint(data, stock.field(data, row, 1))]
            found[path] = stock.string(data, stock.field(data, bundle, 0))
    return found


def _read_values(record, offset):
    count = stock.uint(record, offset)
    cursor = offset + 4
    values = []
    for _ in range(count):
        size = stock.uint(record, cursor)
        values.append(record[cursor + 4:cursor + 4 + size].decode())
        cursor += 4 + ((size + 3) & ~3)
    return values


def _read_gift_hub(bundle):
    header, directory, raw = read_bundle(bundle)
    row, offset, start, size = hub_record(raw, f"dyn/{GP_HUB}.asset")
    record = raw[offset + start:offset + start + size]
    candidates = []
    for pos in range(32, len(record), 4):
        vector = string_vector(record, pos)
        if vector is None:
            continue
        count, value_start = vector
        if string_vector(record, value_start) != (count, len(record)):
            continue
        keys, values = _read_values(record, pos), _read_values(record, value_start)
        if (
            len(set(keys)) == count and all("/" not in key for key in keys)
            and all(value.lower().startswith("arts/") for value in values)
        ):
            candidates.append((pos, dict(zip(keys, values))))
    key_offset, pictures = stock.only(candidates, "组合包图片索引的键值列表")
    return header, directory, raw, row, record[:key_offset], pictures


def pack_picture_hub(entry, header, directory, data, row, prefix, pictures):
    file_count, cabinet_start, cabinet_size = unpack_from(">IQQ", directory)
    data_offset = unpack_from(">Q", data, 32)[0]
    if file_count not in (1, 2) or cabinet_start != 0 or not data_offset <= cabinet_size <= len(data):
        raise stock.StockError("未识别图片索引的资源结构。")
    record = prefix
    for column in (pictures, pictures.values()):
        record += len(pictures).to_bytes(4, "little") + b"".join(unity_string(value) for value in column)
    cabinet = data[:cabinet_size] + bytes(-cabinet_size % 8)
    start = len(cabinet)
    cabinet += record
    pack_into(">Q", cabinet, 24, len(cabinet))
    pack_into("<QI", cabinet, row + 8, start - data_offset, len(record))
    directory = bytearray(directory)
    pack_into(">Q", directory, 12, len(cabinet))
    if file_count == 2:
        second = directory.index(0, 24) + 1
        if unpack_from(">Q", directory, second)[0] != cabinet_size:
            raise stock.StockError("图片索引的资源流与清单不一致。")
        pack_into(">Q", directory, second, len(cabinet))
    elif cabinet_size != len(data):
        raise stock.StockError("图片索引存在未识别的资源流。")
    return pack_asset(entry, header, directory, cabinet + data[cabinet_size:], stable=True)


def _indexed_art_paths(definitions, pictures):
    desired = {GP_HUB}
    for definition in definitions:
        backdrop, icons = _selection(definition)
        desired.update((backdrop, *icons), _required_addresses(definition))
        if art := definition.get("art"):
            for suffix in ("_img", "_back", "_back_1"):
                if path := pictures.get(art.lower() + suffix):
                    desired.add(path.lower())
    return desired


def _project_pictures(definitions, indexed, pictures, art=None):
    """Point the gift hub at each definition's cover; `art` maps a definition id to its (list, detail) cover addresses."""
    covers, reasons = {}, {}
    for definition in definitions:
        good_id = HOME_BUNDLE_PREFIX + definition["id"]
        if missing := _required_addresses(definition).difference(indexed):
            reasons[good_id] = "当前资源索引缺少装扮地址：" + ", ".join(sorted(missing))
            continue
        original = definition.get("art")
        front = back = None
        if original:
            stem = original.lower()
            front = pictures.get(stem + "_img")
            back = pictures.get(stem + "_back") or pictures.get(stem + "_back_1")
            front = front if front and front.lower() in indexed else None
            back = back if back and back.lower() in indexed else None
        cover = original if front and back else "LocalHome_" + definition["id"]
        preview, icons = _selection(definition)
        front = front or next((path for path in icons if path in indexed), None)
        back = back or (preview if preview in indexed else None)
        if art and cover != original:
            listed, detailed = art.get(definition["id"], (None, None))
            front, back = listed or front, detailed or back
        if not front or not back:
            reasons[good_id] = "当前资源索引缺少同活动的礼包封面或装扮预览。"
            continue
        pictures[cover.lower() + "_img"] = front
        pictures[cover.lower() + "_back"] = back
        covers[good_id] = cover
    return covers, reasons


def _read_parent_entry(roots, base, files, entry):
    filename = get_asset_filename(entry["name"])
    path = Path(files[filename]) if filename in files else runtime_assets.source_path(base, filename, roots)
    return crisis_v2_assets.read_bundle(path, entry)


def _parent_files(parent_version, roots):
    base = stock.base_version()
    parent = runtime_assets.publication(parent_version)
    if parent is not None:
        if parent.source_version != base or parent.roots != roots:
            raise stock.StockError("装扮礼包的父版本与当前资源根不一致。")
        return base, parent.manifest, dict(parent.files)
    if parent_version != base:
        raise stock.StockError("装扮礼包的父资源版本尚未发布。")
    return base, runtime_assets.source_path(base, runtime_assets.MANIFEST_NAME, roots), {}


def _publish_ready(version, roots):
    ready = runtime_assets.publication(version)
    return bool(ready) and ready.roots == roots and ready.manifest.is_file() and all(
        Path(path).is_file() for path in ready.files.values()
    )


def _legacy_covers(roots):
    """The cover store with its donor read from the local archive, or why it has none."""
    from ..resource.patch_cosmetic_covers import DONOR_ARCHIVE_VERSION, DONOR_MEMBER
    from ..resource.patch_cosmetics import DONOR_MISSING_REASON, cover_donor_member, load_cover_store

    covers = load_cover_store()
    if not covers.usable:
        return covers
    try:
        path = runtime_assets.source_path(DONOR_ARCHIVE_VERSION, get_asset_filename(DONOR_MEMBER), roots)
        return covers.with_donor(cover_donor_member(path.read_bytes()))
    except ResourcePatchError as error:
        return covers.refused(str(error))
    except OSError:
        return covers.refused(DONOR_MISSING_REASON)


def _publish(parent_version, roots):
    covers = _legacy_covers(roots)
    try:
        return _publish_composed(parent_version, roots, covers)
    except ResourcePatchError as error:
        return (*_publish_hub_only(parent_version, roots), None, str(error), {}, covers.refused(str(error)).state)


def _publish_composed(parent_version, roots, covers):
    # resource.patch_cosmetics imports this module.
    from ..resource.patch_cosmetics import cosmetic_compilers, cosmetic_patches

    base, manifest_path, files = _parent_files(parent_version, roots)
    manifest_bytes = manifest_path.read_bytes()
    manifest = json.loads(manifest_bytes)
    if problem := stock.manifest_problem(manifest, parent_version):
        raise stock.StockError(problem)
    entries = stock.Manifest(manifest)
    members = {}

    def read_member(name):
        if name not in members:
            members[name] = _read_parent_entry(roots, base, files, entries.entries[name])
        return members[name]

    try:
        shop_name, shop_reason = stock.stock_index().locate("shop"), None
    except stock.StockError as error:
        shop_name, shop_reason = None, str(error)
    index = read_member(entries.index_name)
    result = cosmetic_patches(
        read_resource_index(index), read_member, shop_name=shop_name, shop_reason=shop_reason, covers=covers,
    )
    patches, published = result.patches, result[1:]
    if not patches:
        return parent_version, *published
    candidate = compose(
        manifest_bytes, index, patches, read_member=read_member,
        compilers={**field_compilers(), **cosmetic_compilers()},
    )
    version = candidate.version
    if _publish_ready(version, roots):
        return version, *published
    for filename, download in candidate.downloads.items():
        if download.payload is not None:
            files[filename] = runtime_assets.generated_path(version, filename)
            write_atomic(files[filename], download.payload)
    runtime_assets.freeze_publication(version, candidate.manifest, base, files)
    return version, *published


def _publish_hub_only(parent_version, roots):
    base, manifest_path, files = _parent_files(parent_version, roots)
    manifest = json.loads(manifest_path.read_bytes())
    if problem := stock.manifest_problem(manifest, parent_version):
        raise stock.StockError(problem)
    entries = stock.Manifest(manifest)
    index = _read_parent_entry(roots, base, files, entries.entries[entries.index_name])
    hub_entry = entries.entries[_asset_bundles(index, {GP_HUB})[GP_HUB]]
    bundle = _read_parent_entry(roots, base, files, hub_entry)
    header, directory, raw, row, prefix, pictures = _read_gift_hub(bundle)
    definitions = home_bundle_definitions()
    indexed = _asset_bundles(index, _indexed_art_paths(definitions, pictures))
    covers, reasons = _project_pictures(definitions, indexed, pictures)
    if not covers:
        return parent_version, covers, reasons
    archive = pack_picture_hub(hub_entry["name"], header, directory, raw, row, prefix, pictures)
    identity = sha256(f"home-cosmetic-art:{parent_version}:".encode() + archive).hexdigest()[:16]
    version = f"{base.rsplit('-', 1)[0]}-{identity}"
    if ready := runtime_assets.publication(version):
        if ready.roots == roots and ready.manifest.is_file() and all(Path(path).is_file() for path in ready.files.values()):
            return version, covers, reasons
    crisis_v2_assets.replace_asset_entry(hub_entry, archive)
    hub_entry.pop("pid", None)
    manifest["versionId"] = version
    filename = get_asset_filename(hub_entry["name"])
    local_path = runtime_assets.generated_path(version, filename)
    write_atomic(local_path, archive)
    files[filename] = local_path
    runtime_assets.freeze_publication(version, json.dumps(manifest).encode(), base, files)
    return version, covers, reasons


def publish_home_cosmetic_assets(parent_version):
    global _last_publication
    roots = runtime_assets.active_roots()
    key = roots, stock.base_version()
    with _lock:
        parent = runtime_assets.publication(parent_version)
        manifest_path = parent.manifest if parent else runtime_assets.source_path(
            stock.base_version(), runtime_assets.MANIFEST_NAME, roots
        )
        publication_key = key, parent_version, stock.signature(manifest_path)
        if roots.generated is None:
            return parent_version
        if _last_publication and _last_publication[0] == publication_key and _last_publication[1]:
            published_version = _last_publication[1]
            ready = runtime_assets.publication(published_version)
            if published_version == parent_version or (
                ready and ready.manifest.is_file() and all(Path(path).is_file() for path in ready.files.values())
            ):
                return published_version
        try:
            version, *published = _publish(parent_version, roots)
        except (*stock.PARSE_ERRORS, OSError, BadZipFile, TypeError) as error:
            reason = str(error) if isinstance(error, stock.StockError) else "缺少或无法读取当前礼包资源索引。"
            _last_publication = publication_key, None, {}, {
                HOME_BUNDLE_PREFIX + row["id"]: reason for row in home_bundle_definitions()
            }, None, reason, {}, None
            stock.log_off("home-cosmetic-bundles", reason)
            return parent_version
        _last_publication = publication_key, version, *published
        return version


def home_cosmetic_covers():
    if active := active_resources():
        return active.settings["cosmeticCovers"].copy()
    if _last_publication and _last_publication[0][0] == (runtime_assets.active_roots(), stock.base_version()):
        return _last_publication[2]
    return {}


def _legacy_publication():
    if _last_publication and _last_publication[0][0] == (runtime_assets.active_roots(), stock.base_version()):
        return _last_publication
    return None


def home_cosmetic_tab():
    if active := active_resources():
        return active.settings.get("cosmeticTab")
    return legacy[4] if (legacy := _legacy_publication()) else None


def _home_cosmetic_tab_item():
    if home_cosmetic_tab() == CATEGORY_TAB:
        return {"id": "home-cosmetic-tab", "state": "on", "reason": None}
    if active := active_resources():
        reason = active.settings.get("cosmeticTabReason")
    else:
        reason = legacy[5] if (legacy := _legacy_publication()) else None
    return {"id": "home-cosmetic-tab", "state": "off", "reason": reason or "装扮组合分类尚未发布。"}


def _home_cosmetic_cover_items():
    if active := active_resources():
        reasons, state = active.settings.get("cosmeticCoverReasons", {}), active.settings.get("cosmeticCoverState")
    elif legacy := _legacy_publication():
        reasons, state = legacy[6], legacy[7]
    else:
        reasons, state = {}, None
    items = [{"id": "home-cosmetic-covers", **state}] if state else []
    local = [HOME_BUNDLE_PREFIX + row["id"] for row in home_bundle_definitions()]
    return items + [
        {"id": f"home-cosmetic-cover:{good_id}", "state": "off", "reason": reasons[good_id]}
        for good_id in [*(good for good in local if good in reasons), *sorted(set(reasons) - set(local))]
    ]


def home_cosmetic_overlay_items():
    ready = home_cosmetic_covers()
    if active := active_resources():
        reasons = active.settings["cosmeticReasons"]
    else:
        reasons = _last_publication[3] if _last_publication and (
            _last_publication[0][0] == (runtime_assets.active_roots(), stock.base_version())
        ) else {}
    return [
        {"id": f"home-cosmetic-bundle:{good_id}", "state": "on" if good_id in ready else "off",
         "reason": None if good_id in ready else reasons.get(good_id, "装扮礼包资源尚未发布。")}
        for good_id in (HOME_BUNDLE_PREFIX + row["id"] for row in home_bundle_definitions())
    ] + [_home_cosmetic_tab_item(), *_home_cosmetic_cover_items()]
