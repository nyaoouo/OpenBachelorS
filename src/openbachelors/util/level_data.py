from collections.abc import Mapping
from dataclasses import dataclass
from json import loads
from struct import Struct, error as StructError, pack, pack_into, unpack_from

from . import level_schemas
from .gacha_bundle import read_bundle, stored_bundle
from .stock_base import StockError

HEADER_SIZE = 128
BASE_REVISION = "f05471a"
REVISIONS = level_schemas.REVISIONS
MAX_DEPTH = 64
WRAPPED_TABLE = "clz_Torappu_EnemyDatabase_AttributesData"

_BOOL, _INT, _FLOAT, _STRING, _TABLE, _VECTOR = range(6)
_SCALARS = {
    "bool": (_BOOL, "?"), "byte": (_INT, "b"), "ubyte": (_INT, "B"), "short": (_INT, "h"), "ushort": (_INT, "H"),
    "int": (_INT, "i"), "uint": (_INT, "I"), "long": (_INT, "q"), "ulong": (_INT, "Q"), "float": (_FLOAT, "f"),
    "double": (_FLOAT, "d"),
}
_ERRORS = (StructError, IndexError, UnicodeError, RecursionError, OverflowError)
_BUNDLE_ERRORS = _ERRORS + (StockError, KeyError, ZeroDivisionError, ValueError)
_SERIALIZED_VERSIONS = (17, 22)
_TEXT_ASSET = 49
_SCRIPT_CLASS = 114
_U32 = Struct("<I").unpack_from
_I32 = Struct("<i").unpack_from
_U16 = Struct("<H").unpack_from
_U32BE = Struct(">I").unpack_from
_OFFSETS = {}
_VTABLES = {}
_LAYOUTS = {}


class LevelDataError(ValueError):
    pass


class _Fault(Exception):
    def __init__(self, message):
        super().__init__(message)
        self.path = []


class _Type:
    __slots__ = ("kind", "scalar", "size", "lo", "hi", "unpack", "pack_into", "fmt", "table", "enum", "elem")

    def __init__(self, kind):
        self.kind = kind
        self.size = 4
        self.scalar = self.table = self.enum = self.elem = self.lo = self.hi = self.fmt = None


class _Table:
    __slots__ = ("name", "slots", "by_name", "names")


class _Enum:
    __slots__ = ("members", "all")


class _Layout:
    __slots__ = ("root", "tables", "enums")


def _short(name):
    return name.rsplit("_", 1)[-1]


def _layout(revision):
    if type(revision) is not str or revision not in level_schemas.LAYOUTS:
        raise LevelDataError(f"unknown level schema revision {revision!r}")
    layout = _LAYOUTS.get(revision)
    if layout is None:
        layout = _LAYOUTS[revision] = _compile(revision)
    return layout


def _compile(revision):
    root, table_index, enum_index = level_schemas.LAYOUTS[revision]
    layout = _Layout()
    layout.tables = {name: _Table() for name in table_index}
    layout.enums, bases = {}, {}
    for name, variant in enum_index.items():
        base, members = level_schemas.ENUMS[name][variant]
        enum = _Enum()
        enum.members = dict(members)
        enum.all = enum.members.get("ALL")
        layout.enums[_short(name)] = enum
        bases[name] = (base, _short(name))

    def build(spec):
        if spec.startswith("["):
            vector = _Type(_VECTOR)
            vector.elem = build(spec[1:-1])
            return vector
        if spec == "string":
            return _Type(_STRING)
        if spec in layout.tables:
            link = _Type(_TABLE)
            link.table = layout.tables[spec]
            return link
        enum = None
        if spec in bases:
            spec, enum = bases[spec]
        kind, fmt = _SCALARS[spec]
        scalar = _Type(kind)
        scalar.scalar, scalar.enum, scalar.fmt = spec, enum, fmt
        packer = Struct("<" + fmt)
        scalar.size, scalar.unpack, scalar.pack_into = packer.size, packer.unpack_from, packer.pack_into
        if kind == _INT:
            bits = 8 * packer.size
            scalar.lo, scalar.hi = (0, (1 << bits) - 1) if fmt.isupper() else (-(1 << bits - 1), (1 << bits - 1) - 1)
        return scalar

    for name, variant in table_index.items():
        table = layout.tables[name]
        table.name = name
        fields = level_schemas.TABLES[name][variant]
        table.slots = tuple((index, field, build(spec)) for index, (field, spec) in enumerate(fields))
        table.by_name = {slot[1]: slot for slot in table.slots}
        table.names = frozenset(table.by_name)
    layout.root = layout.tables[root]
    return layout


def _offsets(count):
    reader = _OFFSETS.get(count)
    if reader is None:
        reader = _OFFSETS[count] = Struct(f"<{count}H").unpack_from
    return reader


def _vtable(count):
    packer = _VTABLES.get(count)
    if packer is None:
        packer = _VTABLES[count] = Struct(f"<HH{count}H").pack
    return packer


def _fault_of(error):
    if isinstance(error, StructError):
        return _Fault("truncated or out of range")
    return _Fault(f"{type(error).__name__}: {error}")


def _failure(fault):
    path = "LevelData"
    for part in reversed(fault.path):
        path += part if part.startswith("[") else "." + part
    return LevelDataError(f"{path}: {fault.args[0]}")


def enum_members(name, revision=BASE_REVISION):
    layout = _layout(revision)
    enum = layout.enums.get(name) if type(name) is str else None
    if enum is None:
        raise LevelDataError(f"unknown enum {name!r} in revision {revision}")
    return dict(enum.members)


class _Reader:
    def __init__(self, buf):
        self.buf = buf
        self.size = self.left = len(buf)

    def table(self, pos, table, depth):
        if depth > MAX_DEPTH:
            raise _Fault(f"nested deeper than {MAX_DEPTH}")
        self.left -= 1
        if self.left < 0:
            raise _Fault("more objects than bytes")
        buf = self.buf
        vtable = pos - _I32(buf, pos)[0]
        if vtable < 0:
            raise _Fault("vtable before the buffer")
        length = _U16(buf, vtable)[0]
        if length < 4 or length & 1 or vtable + length > self.size:
            raise _Fault("bad vtable")
        count = (length - 4) >> 1
        offsets = _offsets(count)(buf, vtable + 4)
        slots = table.slots
        if count > len(slots) and any(offsets[len(slots):]):
            raise _Fault(f"vtable of {table.name} has slots beyond the revision's table")
        out = {}
        for (_, name, kind), offset in zip(slots, offsets):
            if offset:
                at = pos + offset
                try:
                    if kind.kind < _STRING:
                        out[name] = kind.unpack(buf, at)[0]
                        if kind.kind == _BOOL and buf[at] > 1:
                            raise _Fault("bool byte is not 0 or 1")
                    else:
                        out[name] = self.ref(at, kind, depth)
                except _Fault as fault:
                    fault.path.append(name)
                    raise
                except _ERRORS as error:
                    fault = _fault_of(error)
                    fault.path.append(name)
                    raise fault from None
        return out

    def ref(self, at, kind, depth):
        buf = self.buf
        target = at + _U32(buf, at)[0]
        if kind.kind == _TABLE:
            return self.table(target, kind.table, depth + 1)
        self.left -= 1
        if self.left < 0:
            raise _Fault("more objects than bytes")
        count = _U32(buf, target)[0]
        start = target + 4
        if kind.kind == _STRING:
            if start + count > self.size:
                raise _Fault("string out of bounds")
            return buf[start:start + count].decode("utf-8", "surrogateescape")
        element = kind.elem
        if depth + 1 > MAX_DEPTH:
            raise _Fault(f"nested deeper than {MAX_DEPTH}")
        if start + count * element.size > self.size:
            raise _Fault("vector out of bounds")
        if element.kind < _STRING:
            return list(unpack_from(f"<{count}{element.fmt}", buf, start))
        items = []
        for index in range(count):
            try:
                items.append(self.ref(start + 4 * index, element, depth + 1))
            except _Fault as fault:
                fault.path.append(f"[{index}]")
                raise
        return items


def decode(fb, revision=BASE_REVISION):
    layout = _layout(revision)
    if not isinstance(fb, (bytes, bytearray, memoryview)):
        raise LevelDataError(f"level data must be bytes-like, not {type(fb).__name__}")
    try:
        reader = _Reader(bytes(fb))
        return reader.table(_U32(reader.buf, 0)[0], layout.root, 1)
    except _Fault as fault:
        raise _failure(fault) from None
    except _ERRORS as error:
        raise _failure(_fault_of(error)) from None


def _integer(value, kind):
    if type(value) is not int and (not isinstance(value, int) or isinstance(value, bool)):
        raise _Fault(f"expected an integer, got {type(value).__name__}")
    if not kind.lo <= value <= kind.hi:
        raise _Fault(f"{value} is outside {kind.scalar} range")


def _number(value, kind):
    if kind.kind == _INT:
        _integer(value, kind)
    elif kind.kind == _BOOL:
        if not isinstance(value, bool):
            raise _Fault(f"expected a bool, got {type(value).__name__}")
    elif not isinstance(value, (int, float)) or isinstance(value, bool):
        raise _Fault(f"expected a number, got {type(value).__name__}")


class _Writer:
    def __init__(self):
        self.buf = bytearray(4)
        self.vtables = {}

    def table(self, obj, table, depth):
        if depth > MAX_DEPTH:
            raise _Fault(f"nested deeper than {MAX_DEPTH}")
        if not isinstance(obj, Mapping):
            raise _Fault(f"expected a mapping, got {type(obj).__name__}")
        extra = obj.keys() - table.names
        if extra:
            raise _Fault(f"{sorted(map(repr, extra))[0]} is not a field of {table.name}")
        present = [slot for slot in table.slots if slot[1] in obj]
        present.sort(key=_by_size)
        placed, cursor, align = [], 4, 4
        for slot in present:
            size = slot[2].size
            cursor += -cursor % size
            placed.append(cursor)
            cursor += size
            if size > align:
                align = size
        count = max((slot[0] for slot in present), default=-1) + 1
        offsets = [0] * count
        for slot, offset in zip(present, placed):
            offsets[slot[0]] = offset
        vtable = _vtable(count)(4 + 2 * count, cursor, *offsets)
        buf = self.buf
        vtable_pos = self.vtables.get(vtable)
        if vtable_pos is None:
            buf.extend(bytes(len(buf) & 1))
            vtable_pos = self.vtables[vtable] = len(buf)
            buf.extend(vtable)
        buf.extend(bytes(-len(buf) % align))
        start = len(buf)
        buf.extend(bytes(cursor))
        pack_into("<i", buf, start, start - vtable_pos)
        for slot, offset in zip(present, placed):
            name, kind = slot[1], slot[2]
            value = obj[name]
            at = start + offset
            try:
                if kind.kind < _STRING:
                    _number(value, kind)
                    kind.pack_into(buf, at, value)
                else:
                    pack_into("<I", buf, at, self.ref(value, kind, depth) - at)
            except _Fault as fault:
                fault.path.append(name)
                raise
            except _ERRORS as error:
                fault = _fault_of(error)
                fault.path.append(name)
                raise fault from None
        return start

    def ref(self, value, kind, depth):
        buf = self.buf
        if kind.kind == _TABLE:
            return self.table(value, kind.table, depth + 1)
        if kind.kind == _STRING:
            if not isinstance(value, str):
                raise _Fault(f"expected a string, got {type(value).__name__}")
            raw = value.encode("utf-8", "surrogateescape")
            buf.extend(bytes(-len(buf) % 4))
            position = len(buf)
            buf.extend(pack("<I", len(raw)) + raw + b"\0")
            return position
        element = kind.elem
        if not isinstance(value, list):
            raise _Fault(f"expected a list, got {type(value).__name__}")
        if depth + 1 > MAX_DEPTH:
            raise _Fault(f"nested deeper than {MAX_DEPTH}")
        count = len(value)
        buf.extend(bytes(-len(buf) % 4))
        if element.kind < _STRING:
            for index, item in enumerate(value):
                try:
                    _number(item, element)
                except _Fault as fault:
                    fault.path.append(f"[{index}]")
                    raise
            if element.size == 8 and (len(buf) + 4) % 8:
                buf.extend(bytes(4))
            position = len(buf)
            buf.extend(pack(f"<I{count}{element.fmt}", count, *value))
            return position
        position = len(buf)
        buf.extend(pack("<I", count) + bytes(4 * count))
        for index, item in enumerate(value):
            try:
                child = self.ref(item, element, depth + 1)
            except _Fault as fault:
                fault.path.append(f"[{index}]")
                raise
            at = position + 4 + 4 * index
            pack_into("<I", buf, at, child - at)
        return position


def _by_size(slot):
    return -slot[2].size


def encode(level, revision=BASE_REVISION):
    layout = _layout(revision)
    writer = _Writer()
    try:
        root = writer.table(level, layout.root, 1)
    except _Fault as fault:
        raise _failure(fault) from None
    except _ERRORS as error:
        raise _failure(_fault_of(error)) from None
    out = writer.buf
    pack_into("<I", out, 0, root)
    out.extend(bytes(-len(out) % 4))
    return bytes(out)


def _same_shape(source, target):
    if source.kind != target.kind:
        return False
    if source.kind == _VECTOR:
        return _same_shape(source.elem, target.elem)
    return source.kind == _TABLE or source.scalar == target.scalar


def _expect(value, kind):
    if kind.kind == _TABLE:
        ok = isinstance(value, Mapping)
    elif kind.kind == _VECTOR:
        ok = isinstance(value, list)
    elif kind.kind == _STRING:
        ok = isinstance(value, str)
    elif kind.kind == _BOOL:
        ok = isinstance(value, bool)
    elif kind.kind == _INT:
        ok = isinstance(value, int) and not isinstance(value, bool)
    else:
        ok = isinstance(value, (int, float)) and not isinstance(value, bool)
    if not ok:
        raise _Fault(f"expected {('a bool', 'an integer', 'a number', 'a string', 'a mapping', 'a list')[kind.kind]}, "
                     f"got {type(value).__name__}")


class _Converter:
    def __init__(self, source, target):
        self.source, self.target = _layout(source), _layout(target)
        self.counts = {"dropped": 0, "filled": 0, "remapped": 0}
        self.same = source == target

    def table(self, value, source, target):
        if not isinstance(value, Mapping):
            raise _Fault(f"expected a mapping, got {type(value).__name__}")
        out = {}
        for name, item in value.items():
            slot = source.by_name.get(name) if type(name) is str else None
            if slot is None:
                raise _Fault(f"{name!r} is not a field of {source.name}")
            try:
                _expect(item, slot[2])
                kept = target.by_name.get(name)
                if kept is None:
                    if slot[2].kind > _FLOAT or item != 0:
                        raise _Fault(f"retired field holds {item!r}")
                    self.counts["dropped"] += 1
                else:
                    out[name] = self.value(item, slot[2], kept[2])
            except _Fault as fault:
                fault.path.append(name)
                raise
        if target.name == WRAPPED_TABLE and not self.same:
            for _, name, kind in target.slots:
                if name not in out:
                    out[name] = self.wrapper(kind)
                    self.counts["filled"] += 1
        return out

    def wrapper(self, kind):
        if kind.kind != _TABLE:
            raise _Fault("an attribute is not a wrapper table")
        defined, value = kind.table.by_name.get("m_defined"), kind.table.by_name.get("m_value")
        if defined is None or value is None or defined[2].kind != _BOOL or value[2].kind > _FLOAT:
            raise _Fault(f"{kind.table.name} is not a numeric or bool wrapper")
        return {"m_defined": False, "m_value": (False, 0, 0.0)[value[2].kind]}

    def value(self, item, source, target):
        if not _same_shape(source, target):
            raise _Fault("the field changed kind")
        if source.kind == _TABLE:
            return self.table(item, source.table, target.table)
        if source.kind == _VECTOR:
            out = []
            for index, element in enumerate(item):
                try:
                    _expect(element, source.elem)
                    out.append(self.value(element, source.elem, target.elem))
                except _Fault as fault:
                    fault.path.append(f"[{index}]")
                    raise
            return out
        if source.kind != _STRING and source.enum and target.enum:
            old, new = self.source.enums[source.enum].all, self.target.enums[target.enum].all
            if old is not None and new is not None and item == old and old != new:
                self.counts["remapped"] += 1
                return new
        return item


def convert(level, source, target=BASE_REVISION):
    converter = _Converter(source, target)
    if REVISIONS.index(source) > REVISIONS.index(target):
        raise LevelDataError(f"cannot convert down from {source} to {target}")
    if not isinstance(level, Mapping):
        raise LevelDataError(f"LevelData: expected a mapping, got {type(level).__name__}")
    try:
        return converter.table(level, converter.source.root, converter.target.root), converter.counts
    except _Fault as fault:
        raise _failure(fault) from None
    except _ERRORS as error:
        raise _failure(_fault_of(error)) from None


@dataclass(frozen=True)
class LevelAsset:
    name: str
    header: bytes
    flatbuffer: bytes | None
    problem: str | None


_OBJECT_ROWS = {22: Struct("<qQIi"), 17: Struct("<qIIi")}
_NODE_SIZES = {22: 32, 17: 24}


class _Bundle:
    __slots__ = ("prelude", "directory", "cab", "version", "data_offset", "first", "rows", "texts")


def _bad(reason):
    return LevelDataError(f"level bundle: {reason}")


def _text(cab, start, size):
    length = _U32(cab, start)[0]
    if 4 + length > size:
        raise _bad("TextAsset name out of bounds")
    try:
        name = cab[start + 4:start + 4 + length].decode()
    except UnicodeError:
        raise _bad("TextAsset name is not UTF-8") from None
    script = (4 + length + 3) & ~3
    count = _U32(cab, start + script)[0]
    if (script + 4 + count + 3) & ~3 != size:
        raise _bad(f"TextAsset {name!r} does not fill its object")
    return name, start + script + 4, count


def _serialized(cab):
    version = _U32BE(cab, 8)[0]
    if version not in _SERIALIZED_VERSIONS:
        raise _bad(f"SerializedFile version {version} is not 17 or 22")
    if cab[16]:
        raise _bad("SerializedFile is big-endian")
    if version == 22:
        file_size, data_offset = unpack_from(">QQ", cab, 24)
        start = 48
    else:
        file_size, data_offset = _U32BE(cab, 4)[0], _U32BE(cab, 12)[0]
        start = 20
    if file_size != len(cab) or not 0 < data_offset <= len(cab):
        raise _bad("SerializedFile sizes are inconsistent")
    pos = cab.index(b"\0", start) + 5
    tree = cab[pos]
    types = _U32(cab, pos + 1)[0]
    if tree > 1 or types > len(cab):
        raise _bad("SerializedFile type table is inconsistent")
    pos += 5
    classes = []
    for _ in range(types):
        class_id = _I32(cab, pos)[0]
        classes.append(class_id)
        pos += 7 + (16 if class_id == _SCRIPT_CLASS else 0) + 16
        if tree:
            nodes, strings = unpack_from("<II", cab, pos)
            pos += 8 + nodes * _NODE_SIZES[version] + strings
            if version == 22:
                pos += 4 + 4 * _U32(cab, pos)[0]
    count = _U32(cab, pos)[0]
    row = _OBJECT_ROWS[version]
    first = (pos + 4 + 3) & ~3
    if first + count * row.size > data_offset:
        raise _bad("object table is out of bounds")
    bundle = _Bundle()
    bundle.cab, bundle.version, bundle.data_offset, bundle.first = cab, version, data_offset, first
    bundle.rows = list(row.iter_unpack(cab[first:first + count * row.size]))
    data_size = len(cab) - data_offset
    spans, path_ids, bundle.texts = [], set(), {}
    for index, (path_id, offset, size, type_id) in enumerate(bundle.rows):
        if not 0 <= type_id < len(classes) or offset + size > data_size or path_id in path_ids:
            raise _bad(f"object {index} is inconsistent")
        path_ids.add(path_id)
        spans.append((offset, size))
        if classes[type_id] == _TEXT_ASSET:
            name, start, length = _text(cab, data_offset + offset, size)
            bundle.texts[name] = None if name in bundle.texts else (index, start, length)
    spans.sort()
    if any(spans[at][0] + spans[at][1] > spans[at + 1][0] for at in range(len(spans) - 1)):
        raise _bad("objects overlap")
    return bundle


def _walk(member):
    if member[:8] != b"UnityFS\0":
        raise _bad("not a UnityFS bundle")
    prelude, directory, data = read_bundle(member)
    directory, cab = bytes(directory), bytes(data)
    nodes, offset, size = unpack_from(">IQQ", directory, 0)
    end = directory.index(b"\0", 24)
    if nodes != 1 or offset or size != len(cab) or not directory.startswith(b"CAB-", 24) or end + 1 != len(directory):
        raise _bad("expected exactly one CAB node")
    bundle = _serialized(cab)
    bundle.prelude, bundle.directory = bytes(prelude), directory
    return bundle


def _open(member):
    if not isinstance(member, (bytes, bytearray, memoryview)):
        raise LevelDataError(f"level bundle must be bytes-like, not {type(member).__name__}")
    try:
        return _walk(bytes(member))
    except LevelDataError:
        raise
    except _BUNDLE_ERRORS as error:
        raise _bad(f"truncated or inconsistent ({type(error).__name__})") from None


def _problem(payload):
    try:
        loads(payload)
        return "json"
    except (ValueError, RecursionError):
        pass
    return "short" if len(payload) < HEADER_SIZE + 4 else None


def read_levels(member):
    bundle = _open(member)
    levels = {}
    for name, text in bundle.texts.items():
        if text is None:
            levels[name] = LevelAsset(name, b"", None, "duplicate")
            continue
        _, start, length = text
        payload = bundle.cab[start:start + length]
        if problem := _problem(payload):
            levels[name] = LevelAsset(name, b"", None, problem)
        else:
            levels[name] = LevelAsset(name, payload[:HEADER_SIZE], payload[HEADER_SIZE:], None)
    return levels


def write_levels(member, payloads):
    if not isinstance(payloads, Mapping):
        raise LevelDataError(f"level payloads must be a mapping, not {type(payloads).__name__}")
    bundle = _open(member)
    cab, base = bundle.cab, bundle.data_offset
    replaced = {}
    for name, payload in payloads.items():
        text = bundle.texts.get(name)
        if text is None:
            raise _bad(f"level {name!r} is absent or duplicated")
        if not isinstance(payload, (bytes, bytearray, memoryview)):
            raise LevelDataError(f"level {name!r}: payload must be bytes-like, not {type(payload).__name__}")
        if problem := _problem(cab[text[1]:text[1] + text[2]]):
            raise _bad(f"level {name!r} is not a FlatBuffer level ({problem})")
        replaced[text[0]] = bytes(payload)
    if not replaced:
        return bytes(member)
    meta, data = bytearray(cab[:base]), bytearray()
    row = _OBJECT_ROWS[bundle.version]
    for index, (path_id, offset, size, type_id) in enumerate(bundle.rows):
        data += bytes(-len(data) % 8)
        start = base + offset
        if index in replaced:
            payload = replaced[index]
            length = _U32(cab, start)[0]
            record = cab[start:start + ((4 + length + 3) & ~3)] + pack("<I", len(payload)) + payload
            record += bytes(-len(record) % 4)
        else:
            record = cab[start:start + size]
        row.pack_into(meta, bundle.first + index * row.size, path_id, len(data), len(record), type_id)
        data += record
    data += bytes(-len(data) % 8)
    if bundle.version == 22:
        pack_into(">Q", meta, 24, len(meta) + len(data))
    else:
        pack_into(">I", meta, 4, len(meta) + len(data))
    cab = bytes(meta + data)
    directory = bytearray(bundle.directory)
    pack_into(">Q", directory, 12, len(cab))
    return stored_bundle(bundle.prelude, directory, cab)
