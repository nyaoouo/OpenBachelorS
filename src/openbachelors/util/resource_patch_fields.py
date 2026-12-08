from functools import partial
from io import BytesIO
from struct import pack, pack_into, unpack_from
from zipfile import ZipFile

from . import gacha_bundle, gacha_linkage_asset
from .resource_patch import BundleCompiler, ResourcePatchError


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


def field_compilers():
    return {
        "flatbuffer-i64": BundleCompiler("1", _read_fixed_fields, _apply_fixed_fields),
        "mono-script": BundleCompiler("1", _read_scripts, _add_scripts),
        "gacha-field": BundleCompiler(
            "1", partial(_read_fixed_fields, allow_text=True), partial(_apply_fixed_fields, allow_text=True),
        ),
        "flatbuffer-fixed": BundleCompiler(
            "1", partial(_read_fixed_fields, allow_text=True, allow_i32=True),
            partial(_apply_fixed_fields, allow_text=True, allow_i32=True),
        ),
    }
