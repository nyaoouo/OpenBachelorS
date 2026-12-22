from collections.abc import Mapping
import re
from struct import Struct, error as StructError, pack, pack_into, unpack_from

MAX_DEPTH = 64

BOOL, INT, FLOAT, STRING, TABLE, VECTOR, DICT = range(7)
SCALARS = {
    "bool": (BOOL, "?"), "byte": (INT, "b"), "ubyte": (INT, "B"), "short": (INT, "h"), "ushort": (INT, "H"),
    "int": (INT, "i"), "uint": (INT, "I"), "long": (INT, "q"), "ulong": (INT, "Q"), "float": (FLOAT, "f"),
    "double": (FLOAT, "d"),
}
ERRORS = (StructError, IndexError, UnicodeError, RecursionError, OverflowError)
_U32 = Struct("<I").unpack_from
_I32 = Struct("<i").unpack_from
_U16 = Struct("<H").unpack_from
_OFFSETS = {}
_VTABLES = {}


class Fault(Exception):
    def __init__(self, message):
        super().__init__(message)
        self.path = []


class Type:
    __slots__ = ("kind", "scalar", "size", "lo", "hi", "unpack", "pack_into", "fmt", "table", "elem", "enum",
                 "names", "values", "int_key")

    def __init__(self, kind):
        self.kind = kind
        self.size = 4
        self.scalar = self.table = self.elem = self.lo = self.hi = self.fmt = None
        self.enum = self.names = self.values = self.int_key = None


class Table:
    __slots__ = ("name", "slots", "by_name", "names")


def scalar_type(spec):
    kind, fmt = SCALARS[spec]
    scalar = Type(kind)
    scalar.scalar, scalar.fmt = spec, fmt
    packer = Struct("<" + fmt)
    scalar.size, scalar.unpack, scalar.pack_into = packer.size, packer.unpack_from, packer.pack_into
    if kind == INT:
        bits = 8 * packer.size
        scalar.lo, scalar.hi = (0, (1 << bits) - 1) if fmt.isupper() else (-(1 << bits - 1), (1 << bits - 1) - 1)
    return scalar


def fill_table(table, name, fields, build):
    table.name = name
    table.slots = tuple((index, field, build(spec)) for index, (field, spec) in enumerate(fields))
    table.by_name = {slot[1]: slot for slot in table.slots}
    table.names = frozenset(table.by_name)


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


def fault_of(error):
    if isinstance(error, StructError):
        return Fault("truncated or out of range")
    return Fault(f"{type(error).__name__}: {error}")


def fault_path(root, fault):
    path = root
    for part in reversed(fault.path):
        path += part if part.startswith("[") else "." + part
    return f"{path}: {fault.args[0]}"


def check_number(value, kind):
    if kind.kind == INT:
        if type(value) is not int and (not isinstance(value, int) or isinstance(value, bool)):
            raise Fault(f"expected an integer, got {type(value).__name__}")
        if not kind.lo <= value <= kind.hi:
            raise Fault(f"{value} is outside {kind.scalar} range")
    elif kind.kind == BOOL:
        if not isinstance(value, bool):
            raise Fault(f"expected a bool, got {type(value).__name__}")
    elif not isinstance(value, (int, float)) or isinstance(value, bool):
        raise Fault(f"expected a number, got {type(value).__name__}")


class Reader:
    """FlatBuffer reader over a compiled layout; subclasses decide how absent fields and scalars surface."""

    def __init__(self, buf):
        self.buf = buf
        self.size = self.left = len(buf)

    def absent(self, out, name, kind):
        pass

    def scalar(self, at, kind):
        value = kind.unpack(self.buf, at)[0]
        if kind.kind == BOOL and self.buf[at] > 1:
            raise Fault("bool byte is not 0 or 1")
        return value

    def scalars(self, start, count, element):
        return list(unpack_from(f"<{count}{element.fmt}", self.buf, start))

    def table(self, pos, table, depth):
        if depth > MAX_DEPTH:
            raise Fault(f"nested deeper than {MAX_DEPTH}")
        self.left -= 1
        if self.left < 0:
            raise Fault("more objects than bytes")
        buf = self.buf
        vtable = pos - _I32(buf, pos)[0]
        if vtable < 0:
            raise Fault("vtable before the buffer")
        length = _U16(buf, vtable)[0]
        if length < 4 or length & 1 or vtable + length > self.size:
            raise Fault("bad vtable")
        count = (length - 4) >> 1
        offsets = _offsets(count)(buf, vtable + 4)
        slots = table.slots
        if count > len(slots) and any(offsets[len(slots):]):
            raise Fault(f"vtable of {table.name} has slots beyond the revision's table")
        offsets += (0,) * (len(slots) - count)
        out = {}
        for (_, name, kind), offset in zip(slots, offsets):
            try:
                if not offset:
                    self.absent(out, name, kind)
                elif kind.kind <= FLOAT:
                    out[name] = self.scalar(pos + offset, kind)
                else:
                    out[name] = self.ref(pos + offset, kind, depth)
            except Fault as fault:
                fault.path.append(name)
                raise
            except ERRORS as error:
                fault = fault_of(error)
                fault.path.append(name)
                raise fault from None
        return out

    def ref(self, at, kind, depth):
        buf = self.buf
        target = at + _U32(buf, at)[0]
        if kind.kind == TABLE:
            return self.table(target, kind.table, depth + 1)
        self.left -= 1
        if self.left < 0:
            raise Fault("more objects than bytes")
        count = _U32(buf, target)[0]
        start = target + 4
        if kind.kind == STRING:
            if start + count > self.size:
                raise Fault("string out of bounds")
            return buf[start:start + count].decode("utf-8", "surrogateescape")
        if depth + 1 > MAX_DEPTH:
            raise Fault(f"nested deeper than {MAX_DEPTH}")
        if kind.kind == DICT:
            return self.dictionary(start, count, kind, depth)
        element = kind.elem
        if start + count * element.size > self.size:
            raise Fault("vector out of bounds")
        if element.kind <= FLOAT:
            return self.scalars(start, count, element)
        items = []
        for index in range(count):
            try:
                items.append(self.ref(start + 4 * index, element, depth + 1))
            except Fault as fault:
                fault.path.append(f"[{index}]")
                raise
        return items

    def dictionary(self, start, count, kind, depth):
        if start + count * 4 > self.size:
            raise Fault("vector out of bounds")
        out = {}
        for index in range(count):
            at = start + 4 * index
            try:
                row = self.table(at + _U32(self.buf, at)[0], kind.table, depth + 2)
                key = row["key"]
                if key is None:
                    raise Fault("entry has no key")
                if kind.int_key:
                    key = str(key)
                if key in out:
                    raise Fault(f"duplicate key {key!r}")
                out[key] = row["value"]
            except Fault as fault:
                fault.path.append(f"[{index}]")
                raise
        return out


def _by_size(slot):
    return -slot[2].size


class Writer:
    """FlatBuffer writer over a compiled layout; subclasses decide which fields are written and how scalars convert."""

    null_vector_items = False

    def __init__(self):
        self.buf = bytearray(4)
        self.vtables = {}

    def present(self, obj, table):
        return [slot for slot in table.slots if slot[1] in obj]

    def scalar_value(self, value, kind):
        check_number(value, kind)
        return value

    def table(self, obj, table, depth):
        if depth > MAX_DEPTH:
            raise Fault(f"nested deeper than {MAX_DEPTH}")
        if not isinstance(obj, Mapping):
            raise Fault(f"expected a mapping, got {type(obj).__name__}")
        extra = obj.keys() - table.names
        if extra:
            raise Fault(f"{sorted(map(repr, extra))[0]} is not a field of {table.name}")
        present = self.present(obj, table)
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
                if kind.kind <= FLOAT:
                    kind.pack_into(buf, at, self.scalar_value(value, kind))
                else:
                    pack_into("<I", buf, at, self.ref(value, kind, depth) - at)
            except Fault as fault:
                fault.path.append(name)
                raise
            except ERRORS as error:
                fault = fault_of(error)
                fault.path.append(name)
                raise fault from None
        return start

    def ref(self, value, kind, depth):
        buf = self.buf
        if kind.kind == TABLE:
            return self.table(value, kind.table, depth + 1)
        if kind.kind == STRING:
            if not isinstance(value, str):
                raise Fault(f"expected a string, got {type(value).__name__}")
            raw = value.encode("utf-8", "surrogateescape")
            buf.extend(bytes(-len(buf) % 4))
            position = len(buf)
            buf.extend(pack("<I", len(raw)) + raw + b"\0")
            return position
        if kind.kind == DICT:
            if depth + 1 > MAX_DEPTH:
                raise Fault(f"nested deeper than {MAX_DEPTH}")
            return self.dictionary(value, kind, depth)
        element = kind.elem
        if not isinstance(value, list):
            raise Fault(f"expected a list, got {type(value).__name__}")
        if depth + 1 > MAX_DEPTH:
            raise Fault(f"nested deeper than {MAX_DEPTH}")
        count = len(value)
        buf.extend(bytes(-len(buf) % 4))
        if element.kind <= FLOAT:
            numbers = []
            for index, item in enumerate(value):
                try:
                    numbers.append(self.scalar_value(item, element))
                except Fault as fault:
                    fault.path.append(f"[{index}]")
                    raise
            if element.size == 8 and (len(buf) + 4) % 8:
                buf.extend(bytes(4))
            position = len(buf)
            buf.extend(pack(f"<I{count}{element.fmt}", count, *numbers))
            return position
        position = len(buf)
        buf.extend(pack("<I", count) + bytes(4 * count))
        for index, item in enumerate(value):
            if item is None and self.null_vector_items:
                fault = Fault("a vector element cannot be null")
                fault.path.append(f"[{index}]")
                raise fault
            try:
                child = self.ref(item, element, depth + 1)
            except Fault as fault:
                fault.path.append(f"[{index}]")
                raise
            at = position + 4 + 4 * index
            pack_into("<I", buf, at, child - at)
        return position

    def dictionary(self, value, kind, depth):
        if not isinstance(value, Mapping):
            raise Fault(f"expected a mapping, got {type(value).__name__}")
        buf = self.buf
        count = len(value)
        buf.extend(bytes(-len(buf) % 4))
        position = len(buf)
        buf.extend(pack("<I", count) + bytes(4 * count))
        for index, (key, item) in enumerate(value.items()):
            try:
                if not isinstance(key, str):
                    raise Fault(f"expected a string key, got {type(key).__name__}")
                if kind.int_key:
                    if not re.fullmatch(r"-?(?:0|[1-9][0-9]*)", key):
                        raise Fault(f"key {key!r} is not a canonical integer")
                    key = int(key)
                child = self.table({"key": key, "value": item}, kind.table, depth + 2)
            except Fault as fault:
                fault.path.append(f"[{index}]")
                raise
            at = position + 4 + 4 * index
            pack_into("<I", buf, at, child - at)
        return position


def decode_buffer(reader_class, fb, root, failure):
    """Decode the FlatBuffer `fb` rooted at table `root`; `failure(fault)` builds the exception to raise."""
    try:
        reader = reader_class(bytes(fb))
        return reader.table(_U32(reader.buf, 0)[0], root, 1)
    except Fault as fault:
        raise failure(fault) from None
    except ERRORS as error:
        raise failure(fault_of(error)) from None


def encode_model(writer_class, model, root, failure):
    """Encode `model` as a FlatBuffer rooted at table `root`; `failure(fault)` builds the exception to raise."""
    writer = writer_class()
    try:
        position = writer.table(model, root, 1)
    except Fault as fault:
        raise failure(fault) from None
    except ERRORS as error:
        raise failure(fault_of(error)) from None
    out = writer.buf
    pack_into("<I", out, 0, position)
    out.extend(bytes(-len(out) % 4))
    return bytes(out)
