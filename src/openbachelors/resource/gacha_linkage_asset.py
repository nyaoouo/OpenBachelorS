from hashlib import md5
from io import BytesIO
from pathlib import Path
from struct import error as StructError, pack, pack_into, unpack_from
from zipfile import ZipFile

from . import stock_base
from .gacha_bundle import bundle_cab, pack_asset, read_bundle
from ..gacha.schedule import write_atomic
from ..util.helper import get_asset_filename
from .stock_base import PARSE_ERRORS, SHARED_BANNER_CABS, StockError


OBJECT_FORMAT = "<qQIi"
OBJECT_SIZE = 24
MONO_SCRIPT = 115

# Original MonoScripts from the V065 and V077 anonymous script bundles.
RULE_SCRIPTS = (
    (-8499765873132524980, "RecruitGachaRule1701", "efe599a6f61c4c2fa4bd31cbe2ba38fc"),
    (5173383185455012039, "RecruitGachaRuleLinkAgeLoop", "96c5b516f23c6621f305ac861865b882"),
)


def entry_name():
    return stock_base.stock_index().scripts_name()


def asset_name():
    return stock_base.asset_filename("scripts")


def check(scripts=RULE_SCRIPTS):
    """Read-only: the script bundle is locatable, holds the scripts CAB and takes `append_scripts` of `scripts`."""
    name = entry_name()
    path = stock_base.local_path(name)
    item = "linkage" if scripts is RULE_SCRIPTS else "linkage-extra"
    stock_base.memoized(item, [path], lambda: check_bundle(stock_base.read_member_checked(path, name), name, scripts))


def check_bundle(bundle, name, scripts):
    expected = next(cab for cab, role in SHARED_BANNER_CABS.items() if role == "scripts")
    found = bundle_cab(bundle)
    if found != expected:
        raise StockError(f"寻访脚本资源 {get_asset_filename(name)} 的 CAB 是 {found}，应为 {expected}。")
    _, directory, serialized = read_bundle(bundle)
    layout = check_layout(directory, serialized)
    require_absent(serialized, scripts)
    return layout


def check_layout(directory, serialized):
    try:
        matches = unpack_from(">I", directory, 0)[0] == 1 and unpack_from(">QQ", directory, 4) == (0, len(serialized))
    except StructError:
        matches = False
    if not matches:
        raise StockError("寻访脚本资源的目录结构与预期不符。")
    layout = object_layout(serialized)
    if MONO_SCRIPT not in layout[1]:
        raise StockError("寻访脚本资源没有脚本类型。")
    return layout


def object_layout(serialized):
    """Object count position and the class ID of each type of a v22 serialized file."""
    try:
        return parse_layout(serialized)
    except StockError:
        raise
    except PARSE_ERRORS as error:
        raise StockError("无法解析寻访脚本资源的序列化文件。") from error


def parse_layout(serialized):
    if unpack_from(">I", serialized, 8)[0] != 22:
        raise StockError("寻访脚本资源的序列化文件版本不受支持。")
    pos = serialized.index(b"\0", 48) + 5
    tree = serialized[pos]
    types, = unpack_from("<i", serialized, pos + 1)
    pos += 5
    classes = []
    for _ in range(types):
        class_id, = unpack_from("<i", serialized, pos)
        classes.append(class_id)
        pos += 7 + (16 if class_id == 114 else 0) + 16
        if tree:
            nodes, strings = unpack_from("<ii", serialized, pos)
            pos += 8 + nodes * 32 + strings
        dependencies, = unpack_from("<i", serialized, pos)
        pos += 4 + 4 * dependencies
    objects, = unpack_from("<i", serialized, pos)
    _, _, data_offset = unpack_from(">IQQ", serialized, 20)
    if not 0 < objects < 1_000_000 or pos + 4 + OBJECT_SIZE * objects > data_offset:
        raise StockError("寻访脚本资源的对象表与预期不符。")
    return pos, classes


def object_rows(serialized):
    """(count position, class IDs, first row position, row count) of the object table."""
    count_pos, classes = object_layout(serialized)
    count, = unpack_from("<I", serialized, count_pos)
    return count_pos, classes, (count_pos + 4 + 3) & ~3, count


def unity_string(text):
    raw = text.encode()
    return pack("<I", len(raw)) + raw + bytes(-len(raw) % 4)


def mono_script(name, properties_hash, namespace):
    name_field = unity_string(name)
    return (
        name_field + bytes(4) + bytes.fromhex(properties_hash) + name_field
        + unity_string(namespace) + unity_string("Assembly-CSharp.dll")
    )


def require_absent(serialized, scripts):
    """The serialized file holds none of `scripts` yet; returns the object rows."""
    _, _, index_start, count = object_rows(serialized)
    rows = [serialized[pos:pos + OBJECT_SIZE] for pos in range(index_start, index_start + count * OBJECT_SIZE, OBJECT_SIZE)]
    existing = {unpack_from("<q", row)[0] for row in rows}
    if any(path_id in existing for path_id, _, _ in scripts):
        raise StockError("寻访脚本资源已包含要追加的脚本。")
    return rows


def append_scripts(serialized, scripts, namespace):
    records = {
        path_id: mono_script(name, properties_hash, namespace)
        for path_id, name, properties_hash in scripts
    }
    if len(records) != len(scripts):
        raise StockError("寻访脚本资源有重复的 PathID。")
    return append_script_records(serialized, records)


def script_records(serialized):
    _, classes, first, count = object_rows(serialized)
    _, _, data_offset = unpack_from(">IQQ", serialized, 20)
    records = {}
    for pos in range(first, first + count * OBJECT_SIZE, OBJECT_SIZE):
        path_id, offset, size, type_id = unpack_from(OBJECT_FORMAT, serialized, pos)
        if classes[type_id] == MONO_SCRIPT:
            start = data_offset + offset
            records[path_id] = bytes(serialized[start:start + size])
    return records


def append_script_records(serialized, scripts):
    count_offset, classes, index_start, count = object_rows(serialized)
    mono_type = classes.index(MONO_SCRIPT)
    metadata_size, _, data_offset = unpack_from(">IQQ", serialized, 20)
    index_end = index_start + count * OBJECT_SIZE
    rows = [serialized[pos:pos + OBJECT_SIZE] for pos in range(index_start, index_end, OBJECT_SIZE)]
    if any(unpack_from("<q", row)[0] in scripts for row in rows):
        raise StockError("寻访脚本资源已包含要追加的脚本。")
    data = bytearray(serialized[data_offset:])
    # The stock file keeps its rows sorted by PathID.
    for path_id, record in scripts.items():
        data.extend(bytes(-len(data) % 8))
        rows.append(pack(OBJECT_FORMAT, path_id, len(data), len(record), mono_type))
        data.extend(record)
    rows.sort(key=lambda row: unpack_from("<q", row)[0])
    metadata = (
        bytearray(serialized[:count_offset]) + pack("<I", len(rows)) + serialized[count_offset + 4:index_start]
        + b"".join(rows) + serialized[index_end:data_offset]
    )
    pack_into(">IQQ", metadata, 20,
              metadata_size + OBJECT_SIZE * len(scripts), len(metadata) + len(data), len(metadata))
    return metadata + data


def build_script_archive(bundle, scripts, namespace):
    header, directory, serialized = read_bundle(bundle)
    check_layout(directory, serialized)
    data = append_scripts(serialized, scripts, namespace)
    directory = bytearray(directory)
    # The bundle has one member; only its size changes.
    pack_into(">Q", directory, 12, len(data))
    return pack_asset(entry_name(), header, directory, data)


def script_archive_entry(archive):
    with ZipFile(BytesIO(archive)) as package:
        bundle = package.read(entry_name())
    digest = md5(bundle).hexdigest()
    return {
        "name": entry_name(), "hash": digest, "md5": digest,
        "abSize": len(bundle), "totalSize": len(archive),
    }


def publish_rule_scripts(source, destination):
    bundle = stock_base.read_member_checked(Path(source), entry_name())
    archive = build_script_archive(bundle, RULE_SCRIPTS, "Torappu.UI.Recruit.GachaPlugins")
    write_atomic(destination, archive)
    return script_archive_entry(archive)
