from functools import partial
from io import BytesIO
from struct import pack, pack_into, unpack_from
from typing import NamedTuple
from zipfile import ZipFile

from . import gacha_bundle, gacha_linkage_asset
from .patch import BundleCompiler, ResourcePatchError
from .stock_base import PARSE_ERRORS

TEXT_ASSET = 49
SIGN_HEADER_SIZE = 128


def _pack_member(name, header, directory, data):
    archive = gacha_bundle.pack_asset(name, header, directory, data, stable=True)
    with ZipFile(BytesIO(archive)) as package:
        return package.read(name)


def _fixed_field(key, size, allow_text, allow_i32=False):
    is_i32 = allow_i32 and len(key) == 2 and key[1] == "i32"
    numbers = key[:1] if is_i32 else key
    if len(key) not in ((1, 2) if allow_text or is_i32 else (1,)) or any(type(part) is not int for part in numbers):
        raise ResourcePatchError(f"Invalid fixed-width field: {key}")
    offset = key[0]
    width = 4 if is_i32 else key[1] if len(key) == 2 else 8
    if offset < 0 or width <= 0 or offset + width > size:
        raise ResourcePatchError(f"Fixed-width field is outside the bundle: {key}")
    return offset, width


def _read_fixed_fields(name, bundle, keys, *, allow_text=False, allow_i32=False):
    _, _, data = gacha_bundle.read_bundle(bundle)
    fields = {}
    for key in keys:
        offset, width = _fixed_field(key, len(data), allow_text, allow_i32)
        if len(key) == 1:
            fields[key] = unpack_from("<q", data, offset)[0]
        elif key[1] == "i32":
            fields[key] = unpack_from("<i", data, offset)[0]
        else:
            try:
                fields[key] = data[offset:offset + width].decode("utf-8")
            except UnicodeError as error:
                raise ResourcePatchError(f"Invalid UTF-8 at {name} field {key}") from error
    return fields


def _fixed_field_bytes(key, value, width):
    if len(key) == 1 and type(value) is int and -(1 << 63) <= value < (1 << 63):
        return pack("<q", value)
    if len(key) == 2 and key[1] == "i32":
        if type(value) is int and -(1 << 31) <= value < (1 << 31):
            return pack("<i", value)
    elif len(key) == 2 and isinstance(value, str):
        encoded = value.encode("utf-8")
        if len(encoded) == width:
            return encoded
    raise ResourcePatchError(f"Value does not fit fixed-width field: {key}")


def _apply_fixed_fields(name, bundle, edits, *, allow_text=False, allow_i32=False):
    header, directory, data = gacha_bundle.read_bundle(bundle)
    changes = []
    for edit in edits:
        offset, width = _fixed_field(edit.key, len(data), allow_text, allow_i32)
        changes.append((offset, _fixed_field_bytes(edit.key, edit.value, width)))
    end = 0
    for offset, value in sorted(changes):
        if offset < end:
            raise ResourcePatchError(f"Fixed-width fields overlap in {name}")
        end = offset + len(value)
        data[offset:end] = value
    return _pack_member(name, header, directory, data)


def _script_path_id(key):
    if len(key) != 1 or type(key[0]) is not int or not -(1 << 63) <= key[0] < (1 << 63):
        raise ResourcePatchError(f"Invalid MonoScript PathID: {key}")
    return key[0]


def _read_scripts(name, bundle, keys):
    _, directory, data = gacha_bundle.read_bundle(bundle)
    gacha_linkage_asset.check_layout(directory, data)
    records = gacha_linkage_asset.script_records(data)
    fields = {}
    for key in keys:
        record = records.get(_script_path_id(key))
        fields[key] = record.hex() if record is not None else None
    return fields


def _add_scripts(name, bundle, edits):
    header, directory, data = gacha_bundle.read_bundle(bundle)
    gacha_linkage_asset.check_layout(directory, data)
    records = {}
    for edit in edits:
        path_id = _script_path_id(edit.key)
        if edit.expected is not None or not isinstance(edit.value, str) or path_id in records:
            raise ResourcePatchError(f"MonoScript patches can only add unique PathIDs: {path_id}")
        try:
            record = bytes.fromhex(edit.value)
        except ValueError as error:
            raise ResourcePatchError(f"Invalid MonoScript record at PathID {path_id}") from error
        if not record or record.hex() != edit.value:
            raise ResourcePatchError(f"Invalid MonoScript record at PathID {path_id}")
        records[path_id] = record
    edited = gacha_linkage_asset.append_script_records(data, dict(sorted(records.items())))
    directory = bytearray(directory)
    pack_into(">Q", directory, 12, len(edited))
    return _pack_member(name, header, directory, edited)


class TextAsset(NamedTuple):
    path_id: int
    row: int
    start: int
    size: int
    body: int
    end: int


def text_assets(data):
    try:
        _, classes, first, count = gacha_linkage_asset.object_rows(data)
        _, _, data_offset = unpack_from(">IQQ", data, 20)
        step = gacha_linkage_asset.OBJECT_SIZE
        assets = []
        for row in range(first, first + count * step, step):
            path_id, offset, size, type_id = unpack_from(gacha_linkage_asset.OBJECT_FORMAT, data, row)
            if classes[type_id] != TEXT_ASSET:
                continue
            start = data_offset + offset
            name_length, = unpack_from("<I", data, start)
            body = start + 8 + name_length + -name_length % 4
            length, = unpack_from("<I", data, body - 4)
            if body + length + -length % 4 != start + size or start + size > len(data):
                raise ValueError("TextAsset size does not match its script")
            assets.append(TextAsset(path_id, row, start, size, body, body + length))
        return assets
    except PARSE_ERRORS as error:
        raise ResourcePatchError("Bundle holds no readable TextAsset layout") from error


def _is_text_key(key):
    return len(key) == 2 and key[1] == "utf8"


def _text_asset(key, assets):
    if type(key[0]) is not int:
        raise ResourcePatchError(f"Invalid string field: {key}")
    for asset in assets:
        if asset.body + SIGN_HEADER_SIZE <= key[0] <= asset.end - 4:
            return asset
    raise ResourcePatchError(f"String field is outside the FlatBuffer: {key}")


def _read_text(data, asset, key):
    target = key[0] + unpack_from("<I", data, key[0])[0]
    if target + 4 > asset.end or target + 4 + unpack_from("<I", data, target)[0] > asset.end:
        raise ResourcePatchError(f"String field points outside the FlatBuffer: {key}")
    try:
        return data[target + 4:target + 4 + unpack_from("<I", data, target)[0]].decode("utf-8")
    except UnicodeError as error:
        raise ResourcePatchError(f"Invalid UTF-8 at string field {key}") from error


def _read_i64_fields(name, bundle, keys):
    texts = [key for key in keys if _is_text_key(key)]
    if not texts:
        return _read_fixed_fields(name, bundle, keys, allow_text=True)
    fields = _read_fixed_fields(name, bundle, [key for key in keys if not _is_text_key(key)], allow_text=True)
    _, _, data = gacha_bundle.read_bundle(bundle)
    assets = text_assets(data)
    for key in texts:
        fields[key] = _read_text(data, _text_asset(key, assets), key)
    return fields


def _grow_text_asset(data, asset, strings):
    tail = bytearray(-(asset.end - asset.body) % 4)
    for offset, text in sorted(strings.items(), reverse=True):
        encoded = text.encode("utf-8")
        pack_into("<I", data, offset, asset.end + len(tail) - offset)
        tail += pack("<I", len(encoded)) + encoded + bytes(1 + -(len(encoded) + 1) % 4)
    grown = bytearray(data[asset.start:asset.end]) + tail
    length = len(grown) - (asset.body - asset.start)
    pack_into("<I", grown, asset.body - 4 - asset.start, length)
    grown += bytes(-length % 4)
    gap = -asset.size % 8
    rest = data[asset.start + asset.size:]
    padding = b""
    if rest:
        if len(rest) < gap or any(rest[:gap]):
            raise ResourcePatchError("TextAsset is followed by an unexpected object layout")
        rest, padding = rest[gap:], bytes(-len(grown) % 8)
    shift = len(grown) + len(padding) - asset.size - gap
    data[asset.start:] = grown + padding + rest
    pack_into("<I", data, asset.row + 16, len(grown))
    _, _, first, count = gacha_linkage_asset.object_rows(data)
    _, _, data_offset = unpack_from(">IQQ", data, 20)
    step = gacha_linkage_asset.OBJECT_SIZE
    for row in range(first, first + count * step, step):
        offset, = unpack_from("<Q", data, row + 8)
        if row != asset.row and data_offset + offset >= asset.start + asset.size:
            pack_into("<Q", data, row + 8, offset + shift)


def _apply_i64_fields(name, bundle, edits):
    texts = [edit for edit in edits if _is_text_key(edit.key)]
    if not texts:
        return _apply_fixed_fields(name, bundle, edits, allow_text=True)
    header, directory, data = gacha_bundle.read_bundle(bundle)
    assets = text_assets(data)
    if unpack_from(">Q", data, 24)[0] != len(data) or unpack_from(">QQ", directory, 4) != (0, len(data)):
        raise ResourcePatchError(f"Bundle {name} has an unexpected size layout")
    strings = {}
    for edit in texts:
        _text_asset(edit.key, assets)
        if not isinstance(edit.value, str) or edit.key[0] in strings:
            raise ResourcePatchError(f"Invalid string edit: {edit.key}")
        try:
            edit.value.encode("utf-8")
        except UnicodeError as error:
            raise ResourcePatchError(f"Invalid UTF-8 at string field {edit.key}") from error
        strings[edit.key[0]] = edit.value
    ordered = sorted(strings)
    if any(later - earlier < 4 for earlier, later in zip(ordered, ordered[1:])):
        raise ResourcePatchError(f"String fields overlap in {name}")
    plain = tuple(edit for edit in edits if not _is_text_key(edit.key))
    for edit in plain:
        offset, width = _fixed_field(edit.key, len(data), True)
        if any(offset < field + 4 and field < offset + width for field in strings):
            raise ResourcePatchError(f"Fixed-width field overlaps a string field: {edit.key}")
    if plain:
        header, directory, data = gacha_bundle.read_bundle(_apply_fixed_fields(name, bundle, plain, allow_text=True))
    for asset in sorted(assets, key=lambda item: item.start, reverse=True):
        grouped = {offset: value for offset, value in strings.items() if asset.body <= offset < asset.end}
        if grouped:
            current = next(item for item in text_assets(data) if item.path_id == asset.path_id)
            _grow_text_asset(data, current, grouped)
    pack_into(">Q", data, 24, len(data))
    directory = bytearray(directory)
    pack_into(">Q", directory, 12, len(data))
    return _pack_member(name, header, directory, data)


def field_compilers():
    return {
        "flatbuffer-i64": BundleCompiler("2", _read_i64_fields, _apply_i64_fields),
        "mono-script": BundleCompiler("1", _read_scripts, _add_scripts),
        "gacha-field": BundleCompiler(
            "1", partial(_read_fixed_fields, allow_text=True), partial(_apply_fixed_fields, allow_text=True),
        ),
        "flatbuffer-fixed": BundleCompiler(
            "1", partial(_read_fixed_fields, allow_text=True, allow_i32=True),
            partial(_apply_fixed_fields, allow_text=True, allow_i32=True),
        ),
    }
