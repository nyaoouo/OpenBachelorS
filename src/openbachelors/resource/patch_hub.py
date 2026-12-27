from io import BytesIO
from struct import pack, pack_into, unpack_from
from zipfile import ZipFile

from . import entry_hub as terminal
from .gacha_bundle import pack_asset, read_bundle
from .gacha_linkage_asset import unity_string
from ..shop.home_cosmetic_assets import _read_values
from .patch import BundleCompiler, ResourcePatchError


ENTRY_HUB_COMPILER = "entry-hub"


def _group_keys(keys):
    groups = {}
    for key in keys:
        if len(key) != 2 or any(not isinstance(part, str) or not part for part in key):
            raise ResourcePatchError("Entry hub fields require a Unity address and a record key")
        groups.setdefault(key[0], []).append(key)
    return groups


def _hub_layout(data, address):
    row, base, start, size = terminal.hub_record(data, address)
    record = bytes(data[base + start:base + start + size])
    if len(record) != size:
        raise ResourcePatchError(f"Truncated entry hub record for {address}")
    keys, values = terminal.vector_offsets(record)
    names = _read_values(record, keys)
    key_end = terminal.string_vector(record, keys)[1] if names else values
    if len(set(names)) != len(names):
        raise ResourcePatchError(f"Duplicate record keys in entry hub {address}")
    return row, record[:keys], record[key_end:values], dict(zip(names, _read_values(record, values)))


def _serialized_bounds(name, directory, data):
    count, start, size = unpack_from(">IQQ", directory)
    data_start, = unpack_from(">Q", data, 32)
    if count not in (1, 2) or start != 0 or not data_start <= size <= len(data):
        raise ResourcePatchError(f"Unsupported entry hub bundle layout for {name}")
    stream = None
    if count == 2:
        stream = directory.index(0, 24) + 1
        if unpack_from(">Q", directory, stream)[0] != size:
            raise ResourcePatchError(f"Misaligned entry hub resource stream for {name}")
    elif size != len(data):
        raise ResourcePatchError(f"Unexpected entry hub resource stream for {name}")
    return data_start, size, stream


def _read_fields(name, member, keys):
    _, directory, data = read_bundle(member)
    _, size, _ = _serialized_bounds(name, directory, data)
    fields = {}
    for address, group in _group_keys(keys).items():
        _, _, _, entries = _hub_layout(data[:size], address)
        fields.update((key, entries.get(key[1])) for key in group)
    return fields


def _string_vector(values):
    if not 0 < len(values) <= terminal.MAX_HUB_ENTRIES or any(
        not 0 < len(value) < 128 or not all(" " <= char < "\x7f" for char in value) for value in values
    ):
        raise ResourcePatchError("Entry hub records require nonempty vectors of short printable strings")
    return pack("<I", len(values)) + b"".join(unity_string(value) for value in values)


def _apply_fields(name, member, edits):
    header, directory, data = read_bundle(member)
    data_start, size, stream = _serialized_bounds(name, directory, data)
    by_key = {edit.key: edit for edit in edits}
    cabinet = data[:size]
    originals = bytes(cabinet)
    seen_rows = set()
    for address, group in _group_keys(by_key).items():
        row, prefix, gap, entries = _hub_layout(originals, address)
        if row in seen_rows:
            raise ResourcePatchError(f"Multiple edited addresses refer to the same entry hub object in {name}")
        seen_rows.add(row)
        original = entries.copy()
        for key in group:
            value = by_key[key].value
            if value is None:
                entries.pop(key[1], None)
            elif isinstance(value, str):
                entries[key[1]] = value
            else:
                raise ResourcePatchError(f"Invalid entry hub route for {address}/{key[1]}")
        if original == entries:
            continue
        record = prefix + _string_vector(entries) + gap + _string_vector(entries.values())

        # Move only edited MonoBehaviour records so texture offsets in resS stay intact.
        cabinet.extend(bytes(-len(cabinet) % 8))
        start = len(cabinet)
        cabinet.extend(record)
        pack_into("<QI", cabinet, row + 8, start - data_start, len(record))

    if len(cabinet) == size:
        return member
    directory = bytearray(directory)
    pack_into(">Q", cabinet, 24, len(cabinet))
    pack_into(">Q", directory, 12, len(cabinet))
    if stream is not None:
        pack_into(">Q", directory, stream, len(cabinet))
    with ZipFile(BytesIO(pack_asset(name, header, directory, cabinet + data[size:], stable=True))) as archive:
        return archive.read(name)


def hub_compilers() -> dict[str, BundleCompiler]:
    return {ENTRY_HUB_COMPILER: BundleCompiler("1", _read_fields, _apply_fields)}
