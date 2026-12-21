from collections.abc import Callable
from dataclasses import dataclass, field, replace
from io import BytesIO
import json
from pathlib import Path
from struct import unpack_from
from typing import NamedTuple
from zipfile import BadZipFile, ZipFile

from . import opening_home_cosmetic_assets as cosmetics, stock_base as stock
from .const_json_loader import const_json_loader
from .gacha_bundle import read_bundle
from .gacha_linkage_asset import object_rows
from .opening_home_cosmetic_bundles import (
    CATEGORY_SORT_ID, CATEGORY_TAB, CATEGORY_TAB_NAME, HOME_BUNDLE_PREFIX, home_bundle_definitions,
)
from .opening_shop import SHOP_CLIENT_TABLE
from .resource_patch import BundleCompiler, FieldEdit, Patch, ResourcePatchError
from .resource_patch_cosmetic_covers import (
    DONOR_MEMBER, DONOR_TRANSPORT_SIZE, SLOT_SIZES, cover_edits, cover_names,
)
from .resource_patch_index import ResourceIndex


GIFT_HUB_COMPILER = "gift-hub"
TAB_COMPILER = "flatbuffer-fixed"
TAB_PATCH = "home-cosmetic-tab"
TEXT_ASSET = 49
SCRIPT_HEADER = 128
PERM_TAB_TYPE = 2
ORIGINAL_NAME = "精选组合"
ORIGINAL_SORT_ID = 9997
# Slots of the 2.8.01 shop_client_table FlatBuffer (OpenArknightsFBS FBS/shop_client_table.fbs, "Update 2.8.01"):
# clz_Torappu_ShopClientData.tabDisplayData, its dict entry (key, value) and clz_Torappu_ShopGPTabDisplayData.
ROOT_TAB_DISPLAY_DATA = 10
ENTRY_KEY, ENTRY_VALUE = 0, 1
TAB_ID, TAB_NAME, TAB_TYPE, TAB_SORT_ID, TAB_START, TAB_END = 0, 1, 2, 7, 8, 9

COVER_DIRECTORY = Path("data/opening_home_cosmetic_covers")
COVER_MANIFEST = "home_cosmetic_covers.json"
COVER_PATCH = "home-cosmetic-covers"
COVER_BLOCKS = ((6, 6), (5, 5))
NO_COVER_REASON = "该礼包没有本地封面。"
DONOR_MISSING_REASON = "本机没有已验证的装扮封面底图。"
KINDS = ("list", "detail")
GIFT_SECTION = "giftPackages"
GIFT_PREFIX = "GP_"
ASTC_MAGIC = b"\x13\xab\xa1\x5c"


def _picture_key(key):
    if len(key) != 1 or not isinstance(key[0], str) or not key[0] or "/" in key[0]:
        raise ResourcePatchError("Gift hub fields require a picture key")
    return key[0]


def _read_fields(name, member, keys):
    *_, pictures = cosmetics._read_gift_hub(member)
    return {key: pictures.get(_picture_key(key)) for key in keys}


def _apply_fields(name, member, edits):
    *layout, pictures = cosmetics._read_gift_hub(member)
    original = pictures.copy()
    for edit in edits:
        key = _picture_key(edit.key)
        if not isinstance(edit.value, str) or not edit.value.lower().startswith("arts/"):
            raise ResourcePatchError(f"Invalid gift cover address for {key}")
        pictures[key] = edit.value
    if pictures == original:
        return member
    with ZipFile(BytesIO(cosmetics.pack_picture_hub(name, *layout, pictures))) as archive:
        return archive.read(name)


def cosmetic_compilers() -> dict[str, BundleCompiler]:
    return {GIFT_HUB_COMPILER: BundleCompiler("1", _read_fields, _apply_fields)}


def cosmetic_hub_name(index: ResourceIndex) -> str:
    if cosmetics.GP_HUB not in index.addresses:
        raise ResourcePatchError("The base resource index has no gift cover hub")
    return index.addresses[cosmetics.GP_HUB].bundle


@dataclass(frozen=True)
class CoverInputs:
    """The cover store of data/opening_home_cosmetic_covers/ and, once attached, its donor member."""

    present: bool = False
    reason: str | None = None
    block: tuple[int, int] = COVER_BLOCKS[0]
    slots: dict[str, dict[str, str]] = field(default_factory=dict)
    astc: dict[str, bytes] = field(default_factory=dict)
    notes: dict[str, str] = field(default_factory=dict)
    donor: bytes | None = None
    gift_slots: dict[str, dict[str, str]] = field(default_factory=dict)

    @property
    def usable(self):
        return self.present and self.reason is None

    def with_donor(self, member: bytes):
        return replace(self, donor=member)

    def refused(self, reason: str):
        if not self.present:
            return self
        return replace(self, reason=reason, slots={}, astc={}, notes={}, donor=None, gift_slots={})

    @property
    def state(self):
        if not self.present:
            return None
        return {"state": "on" if self.reason is None else "off", "reason": self.reason}


def _stems(covers):
    entries = covers.values()
    if not all(
        isinstance(entry, dict) and set(entry) == set(KINDS) and isinstance(entry["list"], str)
        and (entry["detail"] is None or isinstance(entry["detail"], str)) for entry in entries
    ):
        raise ValueError("封面条目不符合约定。")
    stems = {kind: {entry[kind] for entry in entries if entry[kind] is not None} for kind in KINDS}
    if stems["list"] & stems["detail"]:
        raise ValueError("同一封面图片出现在两种槽位。")
    names = {}
    for stem in sorted(stems["list"] | stems["detail"]):
        try:
            token = cover_names(stem).token
        except (TypeError, ValueError) as error:
            raise ValueError(f"封面文件名无效：{stem}") from error
        if names.setdefault(token, stem) != stem:
            raise ValueError(f"两个封面文件名的名称冲突：{names[token]}、{stem}")
    return stems


def _manifest(document):
    if not isinstance(document, dict) or document.get("schema") != 1:
        raise ValueError("封面清单版本不受支持。")
    block, slots, covers = document.get("block"), document.get("slots"), document.get("covers")
    if not isinstance(block, list) or not all(type(side) is int for side in block) or tuple(block) not in COVER_BLOCKS:
        raise ValueError("封面清单的压缩块不受支持。")
    if not isinstance(slots, dict) or {
        kind: tuple(size) if isinstance(size, list) else size for kind, size in slots.items()
    } != SLOT_SIZES:
        raise ValueError("封面清单的槽位尺寸不符。")
    if not isinstance(covers, dict):
        raise ValueError("封面清单没有封面条目。")
    gifts = document.get(GIFT_SECTION, {})
    if not isinstance(gifts, dict) or not all(isinstance(key, str) and key and "/" not in key for key in gifts):
        raise ValueError("封面清单的官方礼包条目无效。")
    if len({key.lower() for key in gifts}) != len(gifts):
        raise ValueError("封面清单的官方礼包标识重复。")
    if any(key.lower().startswith("localhome_") for key in gifts):
        raise ValueError("封面清单的官方礼包标识与本地封面冲突。")
    if any(isinstance(entry, dict) and entry.get("detail") is None for entry in gifts.values()):
        raise ValueError("官方礼包封面缺少详情图。")
    return tuple(block), covers, gifts, _stems({**covers, **{"gift:" + key: entry for key, entry in gifts.items()}})


def _astc_file(path, block, size):
    """The stem's bytes when its header and length match F8, else a reason."""
    try:
        data = path.read_bytes()
    except FileNotFoundError:
        return None, "缺少封面文件。"
    except OSError:
        return None, "封面文件无法读取。"
    header = ASTC_MAGIC + bytes((*block, 1)) + size[0].to_bytes(3, "little") + size[1].to_bytes(3, "little") + b"\x01\x00\x00"
    length = 16 + -(-size[0] // block[0]) * -(-size[1] // block[1]) * 16
    if data[:16] != header or len(data) != length:
        return None, "封面文件的头部或长度不符。"
    return data, None


def load_cover_store(directory: Path | None = None) -> CoverInputs:
    """Read and check the committed cover store; the donor is attached separately."""
    directory = COVER_DIRECTORY if directory is None else directory
    try:
        raw = (directory / COVER_MANIFEST).read_bytes()
    except FileNotFoundError:
        return CoverInputs()
    except OSError:
        return CoverInputs(present=True, reason="本地封面清单无法读取。")
    try:
        block, covers, gifts, stems = _manifest(json.loads(raw))
    except (ValueError, TypeError) as error:
        return CoverInputs(present=True, reason=f"本地封面清单无效：{error}")
    definitions = {row["id"] for row in home_bundle_definitions()}
    for unknown in sorted(covers.keys() - definitions):
        stock.log_off(COVER_PATCH, f"封面清单含有未知礼包：{unknown}")
    files, failed = {}, {}
    for kind in KINDS:
        for stem in sorted(stems[kind]):
            files[stem], failed[stem] = _astc_file(directory / f"{stem}.astc", block, SLOT_SIZES[kind])
    slots, notes = {}, {}
    for definition in sorted(definitions):
        entry = covers.get(definition)
        good = HOME_BUNDLE_PREFIX + definition
        if entry is None:
            notes[good] = NO_COVER_REASON
            continue
        slots[definition] = {kind: entry[kind] for kind in KINDS if entry[kind] is not None and files[entry[kind]] is not None}
        if problems := [f"{failed[entry[kind]]}（{entry[kind]}）" for kind in KINDS if entry[kind] and files[entry[kind]] is None]:
            notes[good] = "；".join(problems)
    gift_slots = {}
    for gift_id, entry in sorted(gifts.items()):
        if problems := [f"{failed[entry[kind]]}（{entry[kind]}）" for kind in KINDS if files[entry[kind]] is None]:
            notes[GIFT_PREFIX + gift_id] = "；".join(problems)
        else:
            gift_slots[gift_id] = {kind: entry[kind] for kind in KINDS}
    return CoverInputs(
        True, None, block, slots, {stem: data for stem, data in files.items() if data is not None}, notes,
        gift_slots=gift_slots,
    )


def cover_donor_member(transport: bytes) -> bytes:
    """The donor's member from its published archive; F10 checks the member itself."""
    if not isinstance(transport, bytes) or len(transport) != DONOR_TRANSPORT_SIZE:
        raise ResourcePatchError("封面底图的传输文件大小不符。")
    try:
        with ZipFile(BytesIO(transport)) as archive:
            if archive.namelist() != [DONOR_MEMBER]:
                raise ResourcePatchError("封面底图的传输文件成员不符。")
            return archive.read(DONOR_MEMBER)
    except (BadZipFile, KeyError, RuntimeError, NotImplementedError, EOFError) as error:
        raise ResourcePatchError("封面底图的传输文件无法读取。") from error


def _with_donor_checked(covers):
    covers = covers or CoverInputs()
    return covers.refused(DONOR_MISSING_REASON) if covers.usable and covers.donor is None else covers


def _cover_art(definitions, covers):
    """Per definition id: the (list, detail) addresses of its usable slots, None for a slot that keeps today's art."""
    return {
        definition["id"]: tuple(
            cover_names(covers.slots[definition["id"]][kind]).address if kind in covers.slots.get(definition["id"], {}) else None
            for kind in KINDS
        ) for definition in definitions
    }


def _gift_pictures(index, original, covers, pictures):
    """Point official packs' hub keys at their stems unless the base indexes that art; returns the filled keys."""
    def official(key):
        value = original.get(key)
        return value if isinstance(value, str) and value.lower() in index.addresses else None

    filled = []
    for gift_id, slots in sorted(covers.gift_slots.items()):
        stem = gift_id.lower()
        for suffix, kind in (("_img", "list"), ("_back", "detail")):
            key = stem + suffix
            if pictures.get(key) != original.get(key):
                stock.log_note(COVER_PATCH, f"官方礼包的封面键已被本地封面占用：{key}")
                continue
            if official(key):
                stock.log_note(COVER_PATCH, f"官方礼包已有封面，保留官方图：{key}")
                continue
            spare = official(stem + "_back_1") if suffix == "_back" else None
            replacement = spare or cover_names(slots[kind]).address
            if key in original:
                stock.log_note(COVER_PATCH, f"官方礼包的封面键未被索引，已改写为 {replacement}：{key}")
            if spare:
                stock.log_note(COVER_PATCH, f"官方礼包以 {stem}_back_1 代替 {key}：{spare}")
                pictures[key] = spare
                continue
            pictures[key] = replacement
            filled.append(key)
    return filled


def _cover_operations(covers, offer, pictures, gift_keys=()):
    by_address = {
        cover_names(stem).address: (stem, kind)
        for slots in (*covers.slots.values(), *covers.gift_slots.values()) for kind, stem in slots.items()
    }
    keys = [cover.lower() + suffix for cover in offer.values() for suffix in ("_img", "_back")] + list(gift_keys)
    used = {by_address[pictures[key]] for key in keys if pictures[key] in by_address}
    return tuple(
        operation for stem, kind in sorted(used, key=lambda item: item[::-1])
        for operation in cover_edits(covers.donor, stem, covers.astc[stem], covers.block, SLOT_SIZES[kind])
    )


def cosmetic_patch(
    index: ResourceIndex, read_member: Callable[[str], bytes], covers: CoverInputs | None = None,
) -> tuple[list[Patch], dict[str, str], dict[str, str], dict[str, str], dict | None]:
    """Return the hub and cover patches, the offer view, the cover reasons and the cover state for one publication."""
    covers = _with_donor_checked(covers)
    name = cosmetic_hub_name(index)
    *_, original = cosmetics._read_gift_hub(read_member(name))
    definitions = home_bundle_definitions()
    indexed = {
        address: index.addresses[address].bundle
        for address in cosmetics._indexed_art_paths(definitions, original)
        if address in index.addresses
    }

    def project(inputs):
        pictures = original.copy()
        art = _cover_art(definitions, inputs) if inputs.usable else None
        offer, reasons = cosmetics._project_pictures(definitions, indexed, pictures, art)
        gift_keys = _gift_pictures(index, original, inputs, pictures) if inputs.usable else []
        return pictures, offer, reasons, gift_keys

    pictures, offer, reasons, gift_keys = project(covers)
    operations = ()
    if covers.usable:
        try:
            operations = _cover_operations(covers, offer, pictures, gift_keys)
        except ResourcePatchError as error:
            covers = covers.refused(str(error))
            pictures, offer, reasons, gift_keys = project(covers)
    edits = tuple(
        FieldEdit(name, GIFT_HUB_COMPILER, (key,), original.get(key), value)
        for key, value in pictures.items() if original.get(key) != value
    )
    patches = [Patch("home-cosmetic-bundles", edits)] if edits else []
    if operations:
        patches.append(Patch(COVER_PATCH, operations))
    notes = {
        good: covers.notes[good] for good, cover in offer.items()
        if cover == "LocalHome_" + good.removeprefix(HOME_BUNDLE_PREFIX) and good in covers.notes
    }
    notes.update({
        good: note for good, note in covers.notes.items()
        if good.startswith(GIFT_PREFIX) and not good.startswith(HOME_BUNDLE_PREFIX)
    })
    return patches, offer, reasons, notes, covers.state


def _shop_flatbuffer(data):
    _, classes, first, count = object_rows(data)
    _, _, data_offset = unpack_from(">IQQ", data, 20)
    rows = [unpack_from("<qQIi", data, first + 24 * number) for number in range(count)]
    texts = [row for row in rows if classes[row[3]] == TEXT_ASSET]
    if len(texts) != 1:
        raise ResourcePatchError("客户端商店表没有唯一的文本资源。")
    _, begin, size, _ = texts[0]
    record = data_offset + begin
    cursor = record + 4 + unpack_from("<I", data, record)[0]
    cursor += -cursor % 4
    length = unpack_from("<I", data, cursor)[0]
    if cursor + 4 + length > record + size or length <= SCRIPT_HEADER:
        raise ResourcePatchError("客户端商店表的文本资源长度异常。")
    start = cursor + 4 + SCRIPT_HEADER
    return start, bytes(data[start:cursor + 4 + length])


def _tab_rows(fb):
    root = stock.target(fb, 0)
    rows = []
    for slot in stock.vector_slots(fb, stock.field(fb, root, ROOT_TAB_DISPLAY_DATA)):
        entry = stock.target(fb, slot)
        key = stock.string(fb, stock.field(fb, entry, ENTRY_KEY))
        rows.append((key, stock.target(fb, stock.field(fb, entry, ENTRY_VALUE))))
    return rows


def _int_field(fb, row, slot, fmt):
    pos = stock.field(fb, row, slot)
    return unpack_from(fmt, fb, pos)[0] if pos is not None else 0


def _check_category_row(fb, row, rows):
    tabs = const_json_loader[SHOP_CLIENT_TABLE]["tabDisplayData"]
    expected = next((tab for key, tab in tabs if key == CATEGORY_TAB), None)
    if expected is None or (expected["tabName"], expected["tabType"], expected["sortId"]) != (
        ORIGINAL_NAME, "PERM", ORIGINAL_SORT_ID,
    ):
        raise ResourcePatchError("服务端商店表的装扮组合页签与预期不符。")
    values = (
        stock.string(fb, stock.field(fb, row, TAB_ID)), stock.string(fb, stock.field(fb, row, TAB_NAME)),
        _int_field(fb, row, TAB_TYPE, "<i"), _int_field(fb, row, TAB_SORT_ID, "<i"),
        _int_field(fb, row, TAB_START, "<q"), _int_field(fb, row, TAB_END, "<q"),
    )
    if values != (
        CATEGORY_TAB, ORIGINAL_NAME, PERM_TAB_TYPE, ORIGINAL_SORT_ID, expected["tabStartTime"], expected["tabEndTime"],
    ):
        raise ResourcePatchError("客户端商店表的装扮组合页签与服务端记录不符。")
    ids = [stock.string(fb, stock.field(fb, other, TAB_ID)) for _, other in rows]
    if len(set(ids)) != len(ids):
        raise ResourcePatchError("客户端商店表的页签 ID 有重复。")
    if any(_int_field(fb, other, TAB_SORT_ID, "<i") >= CATEGORY_SORT_ID for _, other in rows if other != row):
        raise ResourcePatchError("客户端商店表已有页签排在装扮组合之后。")


def category_tab_patch(name, member) -> Patch:
    """Rename the retired 精选组合 row and sort it last; raises ResourcePatchError when a check fails."""
    try:
        _, _, data = read_bundle(member)
        start, fb = _shop_flatbuffer(data)
        rows = [row for key, row in _tab_rows(fb) if key == CATEGORY_TAB]
        if len(rows) != 1:
            raise ResourcePatchError("客户端商店表没有唯一的装扮组合页签。")
        row = rows[0]
        _check_category_row(fb, row, _tab_rows(fb))
        name_pos = stock.target(fb, stock.field(fb, row, TAB_NAME))
        if stock.references(fb, {name_pos})[name_pos] != [stock.field(fb, row, TAB_NAME)]:
            raise ResourcePatchError("客户端商店表的装扮组合页签名称被其他行共用。")
        width = len(ORIGINAL_NAME.encode())
        text = (start + name_pos + 4, width)
        sort_id = (start + stock.field(fb, row, TAB_SORT_ID), "i32")
    except ResourcePatchError:
        raise
    except (*stock.PARSE_ERRORS, BadZipFile) as error:
        raise ResourcePatchError("无法读取客户端商店表的页签。") from error
    return Patch(TAB_PATCH, (
        FieldEdit(name, TAB_COMPILER, text, ORIGINAL_NAME, CATEGORY_TAB_NAME),
        FieldEdit(name, TAB_COMPILER, sort_id, ORIGINAL_SORT_ID, CATEGORY_SORT_ID),
    ))


class Cosmetics(NamedTuple):
    patches: list
    covers: dict
    reasons: dict
    tab: str | None
    tab_reason: str | None
    cover_reasons: dict
    cover_state: dict | None


def cosmetic_patches(index, read_member, *, hub=True, shop_name=None, shop_reason=None, covers=None) -> Cosmetics:
    """Hub-cover, cover-bundle and category-tab patches for one publication."""
    covers = _with_donor_checked(covers)
    patches, offer, reasons, notes, state = [], {}, {}, {}, covers.state
    if hub:
        patches, offer, reasons, notes, state = cosmetic_patch(index, read_member, covers)
    tab, tab_reason = None, shop_reason
    if shop_name is not None:
        try:
            patches.append(category_tab_patch(shop_name, read_member(shop_name)))
        except (*stock.PARSE_ERRORS, BadZipFile, OSError) as error:
            tab_reason = str(error) if isinstance(error, ResourcePatchError) else "无法读取客户端商店表。"
        else:
            tab = CATEGORY_TAB
    return Cosmetics(patches, offer, reasons, tab, tab_reason, notes, state)
