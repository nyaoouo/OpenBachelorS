from pathlib import Path
from struct import pack, pack_into, unpack_from

from . import stock_base
from .gacha_bundle import pack_asset, read_bundle
from .gacha_linkage_asset import object_rows, unity_string
from .stock_base import PARSE_ERRORS, StockError


HUB_ADDRESS = "dyn/arts/ui/stage/[uc]homeentry/entry_hub.asset"
ASSET_BUNDLE = 142
ROW_FORMAT = "<qQIi"
ROW_SIZE = 24
MAX_HUB_ENTRIES = 1024


def entry_name():
    return stock_base.stock_index().locate("hub")


def asset_name():
    return stock_base.asset_filename("hub")


def string_vector(record, pos):
    """(count, end) of a vector of short printable strings at `pos`, or None."""
    if pos % 4 or pos + 4 > len(record):
        return None
    count, = unpack_from("<I", record, pos)
    if not 0 < count <= MAX_HUB_ENTRIES:
        return None
    cursor = pos + 4
    for _ in range(count):
        if cursor + 4 > len(record):
            return None
        size, = unpack_from("<I", record, cursor)
        text = record[cursor + 4:cursor + 4 + size]
        if not 0 < size < 128 or len(text) != size or not all(32 <= byte < 127 for byte in text):
            return None
        cursor += 4 + size
        cursor += -cursor % 4
    return count, cursor


def vector_offsets(record):
    """Offsets of the key vector and the value vector, the record's last field, in an entry_hub record."""
    name_size, = unpack_from("<I", record, 28)
    first = (32 + name_size + 3) & ~3
    pairs = []
    for keys in range(first, len(record), 4):
        found = string_vector(record, keys)
        if found is None:
            continue
        for values in range(found[1], len(record), 4):
            if string_vector(record, values) == (found[0], len(record)):
                pairs.append((keys, values))
        if pairs:
            # The end of a stored name can read as a shorter vector, so only the first, enclosing one counts.
            break
    if not pairs and record[-8:] == bytes(8):  # a hub without entries ends in two empty vectors
        return len(record) - 8, len(record) - 4
    if len(pairs) != 1:
        raise StockError("终端入口图索引的键值列表" + ("不唯一。" if pairs else "找不到。"))
    return pairs[0]


def hub_record(data, address_key):
    """Return the table row and byte range of a hub registered at a Unity address."""
    _, classes, first, count = object_rows(data)
    _, _, data_offset = unpack_from(">IQQ", data, 20)
    rows = [(first + i * ROW_SIZE, *unpack_from(ROW_FORMAT, data, first + i * ROW_SIZE)) for i in range(count)]
    bundles = [row for row in rows if classes[row[4]] == ASSET_BUNDLE]
    if len(bundles) != 1:
        raise StockError("终端入口图索引缺少资源容器对象。")
    _, _, start, size, _ = bundles[0]
    record = data[data_offset + start:data_offset + start + size]
    pos = 4 + unpack_from("<I", record, 0)[0]
    pos += -pos % 4
    pos += 4 + 12 * unpack_from("<I", record, pos)[0]
    entries, = unpack_from("<I", record, pos)
    pos += 4
    path_ids = []
    for _ in range(entries):
        length, = unpack_from("<I", record, pos)
        address = record[pos + 4:pos + 4 + length].decode()
        pos += 4 + length
        pos += -pos % 4
        _, _, _, path_id = unpack_from("<iiiq", record, pos)
        pos += 20
        if address == address_key:
            path_ids.append(path_id)
    matches = [row for row in rows if len(path_ids) == 1 and row[1] == path_ids[0]]
    if len(matches) != 1:
        raise StockError("终端入口图索引缺少 entry_hub 对象。")
    row_pos, _, start, size, _ = matches[0]
    return row_pos, data_offset, start, size


def hub_layout(data):
    """(object row position, record start, record size, key offset, value offset) of the entry_hub object."""
    row_pos, data_offset, start, size = hub_record(data, HUB_ADDRESS)
    hub = data[data_offset + start:data_offset + start + size]
    keys, values = vector_offsets(hub)
    return row_pos, start, size, keys, values


def check_layout(directory, data):
    try:
        if unpack_from(">I", directory, 0)[0] != 2:
            raise StockError("终端入口图索引的资源目录结构与预期不符。")
        return hub_layout(data)
    except StockError:
        raise
    except PARSE_ERRORS as error:
        raise StockError("无法解析终端入口图索引。") from error


def read_hub(path=None):
    name = entry_name()
    bundle = stock_base.read_member_checked(path if path is not None else stock_base.local_path(name), name)
    return read_bundle(bundle)


def check():
    """Read-only: the hub bundle is locatable and its object, keys and values can be found."""
    path = stock_base.local_path(entry_name())

    def derive():
        _, directory, data = read_hub(path)
        return check_layout(directory, data)

    return stock_base.memoized("hub", [path], derive)


def extend_hub(record, key, address, keys, values):
    count, = unpack_from("<I", record, keys)
    values_count, = unpack_from("<I", record, values)
    if values_count != count:
        raise StockError("终端入口图索引的键值数量不一致。")
    count_bytes = pack("<I", count + 1)
    return (
        record[:keys] + count_bytes
        + record[keys + 4:values] + unity_string(key)
        + count_bytes + record[values + 4:] + unity_string(address)
    )


def build_asset(source, key, address):
    header, directory, data = read_hub(Path(source))
    return _build_hub(entry_name(), header, directory, data, key, address)


def build_bundle(name, bundle, key, address, *, hub_address=HUB_ADDRESS):
    return _build_hub(name, *read_bundle(bundle), key, address, hub_address=hub_address)


def _build_hub(name, header, directory, data, key, address, *, hub_address=HUB_ADDRESS):
    nodes, = unpack_from(">I", directory)
    if nodes not in (1, 2):
        raise StockError("活动入口图索引的资源目录结构与预期不符。")
    row_pos, data_offset, start, size = hub_record(data, hub_address)
    _, cab_size, data_offset = unpack_from(">IQQ", data, 20)
    hub = data[data_offset + start:data_offset + start + size]
    keys, values = vector_offsets(hub)
    record = extend_hub(hub, key, address, keys, values)

    # Move only entry_hub. The original textures still reference unchanged offsets in resS.
    cab = data[:cab_size] + bytes(-cab_size % 8)
    start = len(cab)
    cab += record
    pack_into(">Q", cab, 24, len(cab))
    pack_into("<QI", cab, row_pos + 8, start - data_offset, len(record))

    directory = bytearray(directory)
    pack_into(">Q", directory, 12, len(cab))
    if nodes == 2:
        res_node = directory.index(0, 24) + 1
        pack_into(">Q", directory, res_node, len(cab))
    return pack_asset(name, header, directory, cab + data[cab_size:], stable=True)
