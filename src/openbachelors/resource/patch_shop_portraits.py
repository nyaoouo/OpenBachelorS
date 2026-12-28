from collections import defaultdict
from dataclasses import replace
from io import BytesIO
from struct import unpack_from
from zipfile import ZipFile

from ..const.filepath import SKIN_TABLE
from ..util.const_json_loader import const_json_loader
from .gacha_bundle import read_bundle
from .gacha_linkage_asset import unity_string
from .entry_hub import hub_record
from ..shop.home_cosmetic_assets import pack_picture_hub
from .patch import AddressEdit, BundleCompiler, FieldEdit, Patch, ResourcePatchError
from .stock_base import PARSE_ERRORS


PATCH_ID = "skin-shop-portraits"
SHOP = "Arts/ShopSkinPortraits/"
HUB = SHOP.lower() + "portrait_hub"
HUB_ASSET = f"dyn/{HUB}.asset"
PORTRAIT_DIRECTORIES = (SHOP, "Arts/CharPortraits/Skins/", "Arts/CharPortraits/")
PACK_CONFIG = unity_string("Torappu.UI.Editor.AutoPackConfig.NoTag")


def hub_name(index):
    if HUB not in index.addresses:
        raise ResourcePatchError("当前资源索引没有时装商店缩图索引。")
    return index.addresses[HUB].bundle


def _read_vector(record, start):
    count, = unpack_from("<I", record, start)
    pos = start + 4
    values = []
    for _ in range(count):
        size, = unpack_from("<I", record, pos)
        end = pos + 4 + size
        if size == 0 or end > len(record):
            raise ResourcePatchError("时装商店缩图索引含无效字符串。")
        values.append(record[pos + 4:end].decode())
        pos = (end + 3) & ~3
    return values, pos


def _read_hub(member, asset=HUB_ASSET):
    header, directory, data = read_bundle(member)
    try:
        row, offset, start, size = hub_record(data, asset)
        record = data[offset + start:offset + start + size]
        # AutoPackSpriteHub ends with its configuration name and two parallel string vectors.
        keys_start = record.index(PACK_CONFIG) + len(PACK_CONFIG)
        keys, values_start = _read_vector(record, keys_start)
        values, end = _read_vector(record, values_start)
    except PARSE_ERRORS as error:
        raise ResourcePatchError("无法读取时装商店缩图索引。") from error
    if len(keys) != len(values) or len(set(keys)) != len(keys) or end != len(record):
        raise ResourcePatchError("时装商店缩图索引的键值列表不匹配。")
    return header, directory, data, row, record[:keys_start], dict(zip(keys, values, strict=True))


def _read_fields(name, member, keys):
    *_, pictures = _read_hub(member)
    return {key: pictures.get(key[0]) for key in keys}


def _apply_fields(name, member, edits, asset=HUB_ASSET):
    *layout, pictures = _read_hub(member, asset)
    for edit in edits:
        pictures[edit.key[0]] = edit.value
    with ZipFile(BytesIO(pack_picture_hub(name, *layout, pictures))) as archive:
        return archive.read(name)


PORTRAIT_COMPILER = BundleCompiler("1", _read_fields, _apply_fields)


def _shop_portrait_ids():
    return {
        skin[field].lower()
        for skin_id, skin in const_json_loader[SKIN_TABLE]["charSkins"]
        if "@" in skin_id and skin["displaySkin"]["skinName"]
        for field in ("portraitId", "spPortraitId")
        if field in skin and skin[field]
    }


def shop_portrait_patch(index, name, member):
    *_, pictures = _read_hub(member)
    by_key = {key.lower(): address for key, address in pictures.items()}
    edits, unresolved = [], []
    missing_routes = defaultdict(dict)
    for portrait_id in sorted(_shop_portrait_ids()):
        current = by_key.get(portrait_id)
        if current is not None and current.lower() in index.addresses:
            continue
        for directory in PORTRAIT_DIRECTORIES:
            address = directory + portrait_id
            route = index.addresses.get(address.lower())
            if route is None:
                continue
            if current is None:
                edits.append(FieldEdit(name, PATCH_ID, (portrait_id,), None, address))
            else:
                missing_routes[current.lower()][portrait_id] = route
            break
        else:
            unresolved.append(portrait_id)
    for address, portraits in missing_routes.items():
        routes = set(portraits.values())
        if len(routes) == 1:
            route, = routes
            edits.append(AddressEdit(address, None, replace(route, address=address)))
        else:
            unresolved.extend(portraits)
    return (Patch(PATCH_ID, tuple(edits)) if edits else None), unresolved
