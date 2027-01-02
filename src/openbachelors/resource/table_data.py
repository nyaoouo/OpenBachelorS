import re
from struct import Struct, pack

from . import level_data, table_schemas
from .flatbuffer_model import (
    BOOL, DICT, ERRORS, FLOAT, INT, STRING, TABLE, VECTOR, Fault, Reader, Table, Type, Writer, decode_buffer,
    encode_model, fault_of, fault_path, fill_table, scalar_type,
)

BASE_REVISION = "f05471a"
REVISIONS = table_schemas.REVISIONS
_F32 = Struct("<f")
_LAYOUTS = {}


class TableDataError(ValueError):
    pass


class _Layout:
    __slots__ = ("logical", "root", "tables")


def _layout(logical, revision):
    schemas = table_schemas
    if logical in ("activity", "stage", "zone", "arkvent"):
        from . import garrison_schemas as schemas
    elif logical in ("character", "skill", "skin", "handbook_info", "charword"):
        from . import operator_schemas as schemas
    elif logical == "story":
        from . import story_schema as schemas
    elif logical == "sandbox_perm":
        from . import sandbox_schemas as schemas
    elif logical in ("roguelike_topic", "audio"):
        from . import roguelike_schemas as schemas
    elif logical == "story_review":
        from . import story_review_schemas as schemas

    if type(revision) is not str or revision not in schemas.LAYOUTS:
        raise TableDataError(f"unknown table schema revision {revision!r}")
    layouts = schemas.LAYOUTS[revision]
    if type(logical) is not str or logical not in layouts:
        raise TableDataError(f"unknown table {logical!r} in revision {revision}")
    layout = _LAYOUTS.get((revision, logical))
    if layout is None:
        layout = _LAYOUTS[revision, logical] = _compile(logical, layouts[logical], schemas)
    return layout


def _compile(logical, spec, schemas):
    root, table_index, enum_index = spec
    layout = _Layout()
    layout.logical = logical
    layout.tables = {name: Table() for name in table_index}
    enums = {}
    for name, variant in enum_index.items():
        base, members = schemas.ENUMS[name][variant]
        enums[name] = (base, name.rsplit("_", 1)[-1], {value: member for member, value in members},
                       {member: value for member, value in members})
    specs = {name: schemas.TABLES[name][variant] for name, variant in table_index.items()}

    def build(text):
        if text.startswith("["):
            inner = text[1:-1]
            # Enum keys can be names or unknown integers. Keep those entries as an ordered vector.
            if inner in specs and _is_dictionary(specs[inner]) and specs[inner][0][1] not in enums:
                entry = Type(DICT)
                entry.table = layout.tables[inner]
                key = build(specs[inner][0][1])
                if key.kind not in (STRING, INT):
                    raise TableDataError(f"{inner}: unsupported dictionary key {specs[inner][0][1]}")
                entry.int_key = key.kind == INT
                return entry
            vector = Type(VECTOR)
            vector.elem = build(inner)
            return vector
        if text == "string":
            return Type(STRING)
        if text in layout.tables:
            link = Type(TABLE)
            link.table = layout.tables[text]
            return link
        enum = None
        if text in enums:
            text, short, names, values = enums[text][0], enums[text][1], enums[text][2], enums[text][3]
            enum = (short, names, values)
        scalar = scalar_type(text)
        if enum:
            scalar.enum, scalar.names, scalar.values = enum
        return scalar

    for name, fields in specs.items():
        fill_table(layout.tables[name], name, fields, build)
    layout.root = layout.tables[root]
    return layout


def _is_dictionary(fields):
    return len(fields) == 2 and fields[0][0] == "key" and fields[1][0] == "value"


def _float32(raw):
    value = _F32.unpack(raw)[0]
    if value != value or value in (float("inf"), float("-inf")):
        return value
    for digits in range(1, 10):
        short = float(f"{value:.{digits}g}")
        if _F32.pack(short) == raw:
            return short
    return value


def _default(kind):
    if kind.kind == BOOL:
        return False
    if kind.kind == FLOAT:
        return 0.0
    if kind.names is not None:
        if 0 not in kind.names:
            raise Fault(f"{kind.enum} has no zero member for an absent field")
        return kind.names[0]
    return 0


class _Reader(Reader):
    def absent(self, out, name, kind):
        out[name] = None if kind.kind > FLOAT else _default(kind)

    def scalar(self, at, kind):
        if kind.scalar == "float":
            return _float32(self.buf[at:at + 4])
        value = super().scalar(at, kind)
        if kind.names is not None:
            return kind.names.get(value, value)
        return value

    def scalars(self, start, count, element):
        if element.scalar == "float" or element.names is not None:
            return [self.scalar(start + element.size * index, element) for index in range(count)]
        return super().scalars(start, count, element)


class _Writer(Writer):
    null_vector_items = True

    def scalar_value(self, value, kind):
        if kind.names is not None and isinstance(value, str):
            if value not in kind.values:
                raise Fault(f"{value!r} is not a member of {kind.enum}")
            return kind.values[value]
        return super().scalar_value(value, kind)

    def _packed(self, value, kind, name):
        try:
            return pack("<" + kind.fmt, self.scalar_value(value, kind))
        except Fault as fault:
            fault.path.append(name)
            raise
        except ERRORS as error:
            fault = fault_of(error)
            fault.path.append(name)
            raise fault from None

    def present(self, obj, table):
        present = [slot for slot in table.slots if obj.get(slot[1]) is not None]
        for slot in table.slots:
            if slot[1] in obj and obj[slot[1]] is None and slot[2].kind <= FLOAT:
                fault = Fault("a scalar cannot be null")
                fault.path.append(slot[1])
                raise fault
        # a scalar whose bytes are all zero is left out, as flatc and the official writer do (-0.0 is kept)
        return [
            slot for slot in present
            if slot[2].kind > FLOAT or any(self._packed(obj[slot[1]], slot[2], slot[1]))
        ]


def decode(fb, table, revision=BASE_REVISION):
    layout = _layout(table, revision)
    if not isinstance(fb, (bytes, bytearray, memoryview)):
        raise TableDataError(f"{table} data must be bytes-like, not {type(fb).__name__}")
    return decode_buffer(_Reader, fb, layout.root, lambda fault: TableDataError(fault_path(table, fault)))


def encode(model, table, revision=BASE_REVISION):
    layout = _layout(table, revision)
    return encode_model(_Writer, model, layout.root, lambda fault: TableDataError(fault_path(table, fault)))


def read_table(member, table):
    """The one script asset of `table` in its resource member."""
    try:
        assets = level_data.read_levels(member)
    except level_data.LevelDataError as error:
        raise TableDataError(f"{table}: {error}") from None
    script = "audio_data" if table == "audio" else f"{table}_table"
    pattern = re.compile(f"{script}[0-9a-f]{{6}}")
    found = [asset for name, asset in assets.items() if pattern.fullmatch(name)]
    if len(found) != 1 or found[0].flatbuffer is None:
        raise TableDataError(f"{table}: the member holds no single readable {script} script")
    return found[0]
