import io
import json
import re
from functools import lru_cache
from hashlib import md5
from pathlib import Path
from struct import pack, pack_into, unpack_from
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

from ..const.filepath import GACHA_TABLE
from . import gacha_shop_bundle, stock_base
from ..util.const_json_loader import const_json_loader
from .gacha_history import revision_history
from ..gacha.schedule import (
    base_version, inertia_candidate, open_contract_shop_windows, pool_window, resource_version, resource_versions, schedule_pools,
    write_atomic,
)
from ..util.helper import get_asset_filename
from .runtime_assets import generated_path
from .stock_base import PARSE_ERRORS, StockError

OPEN_LABEL = "本地开放中"
COMPRESSION_MASK = 0x3F
_database = (None, None)


def decode_lz4(data, swapped):
    return _decoded_block(bytes(data), swapped)


@lru_cache(maxsize=256)
def _decoded_block(data, swapped):
    output = bytearray()
    cursor, end, size = 0, len(data), 0
    low, high = (1, 0) if swapped else (0, 1)
    while cursor < end:
        token = data[cursor]
        cursor += 1
        literals, length = (token & 15, token >> 4) if swapped else (token >> 4, token & 15)
        if literals:
            if literals == 15:
                extra = 255
                while extra == 255:
                    extra = data[cursor]
                    cursor += 1
                    literals += extra
            output += data[cursor:cursor + literals]
            cursor += literals
            size += literals
        if cursor == end:
            break
        distance = data[cursor + low] | data[cursor + high] << 8
        cursor += 2
        if length == 15:
            extra = 255
            while extra == 255:
                extra = data[cursor]
                cursor += 1
                length += extra
        length += 4
        start = size - distance
        if length <= distance:
            output += output[start:start + length]
        else:
            output += (output[start:] * (length // distance + 1))[:length]
        size += length
    return bytes(output)


def forget_blocks():
    _decoded_block.cache_clear()


def read_directory(bundle):
    # The base bundle has an LZ4 index and game-specific LZ4 blocks.
    header = bundle.index(b"\0", bundle.index(b"\0", 12) + 1) + 1
    _, compressed, _, flags = unpack_from(">QIII", bundle, header)
    legacy = bundle[8:12] == b"\x00\x00\x00\x06" and b"\x002017." in bundle[12:header]
    start = header + 20 if legacy else (header + 35) & ~15
    cursor = len(bundle) - compressed if flags & 0x80 else start
    index = bundle[cursor:cursor + compressed]
    if flags & COMPRESSION_MASK:
        index = decode_lz4(index, swapped=False)
    data = start if flags & 0x80 else cursor + compressed
    return header, index, data if legacy else (data + 15) & ~15


def bundle_cab(bundle):
    """Internal CAB name of a bundle's first serialized file."""
    try:
        _, index, _ = read_directory(bundle)
    except PARSE_ERRORS as error:
        raise StockError("无法解析资源包的目录。") from error
    found = re.search(rb"CAB-[0-9a-f]{32}", index)
    if found is None:
        raise StockError("资源包中找不到内部 CAB 名称。")
    return found[0].decode()


def read_bundle(bundle):
    try:
        header, index, cursor = read_directory(bundle)
        data = bytearray()
        block_count = unpack_from(">I", index, 16)[0]
        for block in range(block_count):
            size, compressed, flags = unpack_from(">IIH", index, 20 + block * 10)
            codec = flags & COMPRESSION_MASK
            chunk = bundle[cursor:cursor + compressed]
            cursor += compressed
            chunk = decode_lz4(chunk, swapped=codec == 4) if codec else chunk
            if len(chunk) != size:
                raise ValueError("卡池资源的数据块长度不符。")
            data += chunk
        return bundle[:header], index[20 + block_count * 10:], data
    except PARSE_ERRORS as error:
        raise StockError("无法解码原始资源包。") from error


def entry_name():
    return stock_base.stock_index().locate("gacha")


def asset_name():
    return stock_base.asset_filename("gacha")


def load_database(path):
    """Decoded base gacha database and its reference map, cached per manifest md5."""
    global _database
    name = entry_name()
    key = (name, stock_base.manifest_entry(name).get("md5"), stock_base.signature(Path(path)))
    if _database[0] != key:
        bundle = stock_base.read_member_checked(Path(path), name)
        try:
            header, directory, data = read_bundle(bundle)
            data = bytes(data)
            _database = (key, (header, directory, data, stock_base.references(data)))
        except PARSE_ERRORS as error:
            raise StockError("无法解码原始卡池数据。") from error
    return _database[1]


def database():
    return load_database(stock_base.local_path(entry_name()))


def locate_pool(db, pool_id, mode=None, *, base_banners=None):
    """Positions of a pool's start, end, carousel start, carousel end and summary in the database, verified.

    Both continued and manually opened pools need the summary to hold the open label.
    The snapshot composer supplies the banner set from its own verified manifest.
    """
    _, _, data, refs = db
    pool = next(
        (row for _, row in const_json_loader[GACHA_TABLE]["gachaPoolClient"] if row["gachaPoolId"] == pool_id), None,
    )
    if pool is None:
        raise StockError(f"{pool_id} 不在当前卡池表中。")
    if base_banners is None:
        base_banners = stock_base.base_banners()
    base_pool = pool_id.lower() in base_banners
    carousel = [row for _, row in const_json_loader[GACHA_TABLE]["carousel"] if row["poolId"] == pool_id]
    if base_pool and len(carousel) != 1:
        raise StockError(f"{pool_id} 在轮播表中没有唯一记录。")
    rows, shown = [], []
    for start, slots in stock_base.string_tables(data, refs, pool_id).items():
        opens = stock_base.int64_slots(data, start, slots, pool["openTime"])
        closes = stock_base.int64_slots(data, start, slots, pool["endTime"])
        if not (opens and closes):
            continue
        summary = stock_base.string_slots(data, start, slots, pool["gachaPoolSummary"])
        if summary:
            rows.append((opens, closes, summary))
        if base_pool and stock_base.string_slots(data, start, slots, carousel[0]["spriteId"]):
            shown.append((opens, closes))
    if len(rows) != 1:
        raise StockError(f"{pool_id} 的卡池记录在客户端数据中找不到或不唯一。")
    opens, closes, summary = (stock_base.only(positions, f"{pool_id} 的档期") for positions in rows[0])
    carousel_start = carousel_end = None
    if base_pool:
        if len(shown) != 1:
            raise StockError(f"{pool_id} 的轮播记录在客户端数据中找不到或不唯一。")
        carousel_start, carousel_end = (stock_base.only(positions, f"{pool_id} 的轮播档期") for positions in shown[0])
    verify_pool(data, pool, mode, (opens, closes, carousel_start, carousel_end), summary)
    return opens, closes, carousel_start, carousel_end, summary


def verify_pool(data, pool, mode, cells, summary):
    """The located cells hold the server's old values and the summary can take the open label."""
    pool_id = pool["gachaPoolId"]
    for offset, old in zip(cells, (pool["openTime"], pool["endTime"], pool["openTime"], pool["endTime"])):
        if offset is not None and unpack_from("<q", data, offset)[0] != old:
            raise StockError(f"{pool_id} 的客户端档期与服务端记录不符。")
    original = pool["gachaPoolSummary"].encode()
    if data[summary:summary + len(original)] != original:
        raise StockError(f"{pool_id} 的客户端档期文案与服务端记录不符。")
    if mode in (None, "open") and len(original) < len(OPEN_LABEL.encode()):
        raise StockError(f"{pool_id} 的客户端档期文案过短，放不下“{OPEN_LABEL}”。")


def check_pool(pool_id, mode=None):
    return locate_pool(database(), pool_id, mode)


def build_asset(source, schedule):
    db = load_database(source)
    header, directory, stock_data, _ = db
    data = bytearray(stock_data)
    pools = schedule_pools()
    for pool_id, mode in schedule.items():
        pool = pools[pool_id]
        start, end, carousel_start, carousel_end, summary = locate_pool(db, pool_id, mode)
        opens, closes = pool_window(pool, mode)
        for offset, new in ((start, opens), (end, closes), (carousel_start, opens), (carousel_end, closes)):
            if offset is not None:
                pack_into("<q", data, offset, new)
        if mode == "open":
            label = OPEN_LABEL.encode().ljust(len(pool["gachaPoolSummary"].encode()))
            data[summary:summary + len(label)] = label

    return pack_asset(entry_name(), header, directory, data)


def stored_bundle(header, directory, data):
    # The stored UnityFS bundle that pack_asset ships inside its zip.
    header, directory = bytes(header), bytes(directory)
    index = bytes(16) + pack(">IIIH", 1, len(data), len(data), 0) + directory
    legacy = header[8:12] == b"\x00\x00\x00\x06" and b"\x002017." in header[12:]
    prefix_size = len(header) + 20 if legacy else (len(header) + 35) & ~15
    index_size = len(index) if legacy else (len(index) + 15) & ~15
    flags = 0x40 if legacy else 0x240
    header += pack(">QIII", prefix_size + index_size + len(data), len(index), len(index), flags)
    return b"".join((header.ljust(prefix_size, b"\0"), index.ljust(index_size, b"\0"), data))


def pack_asset(name, header, directory, data, *, stable=False):
    # Ship a stored UnityFS block inside a compressed download archive.
    bundle = stored_bundle(header, directory, data)
    result = io.BytesIO()
    with ZipFile(result, "w", ZIP_DEFLATED) as archive:
        archive.writestr(ZipInfo(name) if stable else name, bundle, ZIP_DEFLATED)
    return result.getvalue()


def asset_path(res_version):
    return generated_path(res_version, get_asset_filename(entry_name()))


def publish_asset(source, schedule, stock_manifest):
    res_version = resource_version(schedule)
    path = asset_path(res_version)
    if open_contract_shop_windows(schedule) and not gacha_shop_bundle.asset_path(res_version).is_file():
        raise ValueError("缺少已生成的寻访数据契约交换所资源。")
    if path.is_file():
        published_manifest(stock_manifest, res_version)
        return
    asset = build_asset(source, schedule)
    published_manifest(stock_manifest, res_version, asset=asset)
    write_atomic(path, asset)


def is_published_version(res_version, *, require_shop=False):
    base = base_version()
    prefix = base.rsplit("-", 1)[0] + "-b"
    if not res_version.startswith(prefix) or len(res_version) != len(base):
        return False
    filename = asset_name()
    return (
        filename is not None
        and generated_path(res_version, filename).is_file()
        and (
            not (require_shop or gacha_shop_bundle.has_publication(res_version))
            or gacha_shop_bundle.publication_ready(res_version)
        )
    )


def legacy_schedule_with_inertia(schedule):
    pool_id = inertia_candidate()
    if pool_id is not None and pool_id.lower() in stock_base.base_banners():
        return {**schedule, pool_id: None}
    return schedule


def legacy_inertia_version(schedule):
    augmented = legacy_schedule_with_inertia(schedule)
    if augmented == schedule:
        return None
    version = resource_version(augmented)
    return version if is_published_version(version, require_shop=bool(open_contract_shop_windows(augmented))) else None


def active_resource_version(schedule):
    if version := legacy_inertia_version(schedule):
        return version
    versions = resource_versions(schedule)
    if len(versions) == 1:
        return versions[0]
    current, *previous = versions
    if is_published_version(current, require_shop=bool(open_contract_shop_windows(schedule))):
        return current
    return next((version for version in previous if is_published_version(version)), base_version())


def load_stock_manifest(base_manifest):
    manifest = json.loads(Path(base_manifest).read_bytes())
    if problem := stock_base.manifest_problem(manifest, base_version()):
        raise ValueError(problem)
    return manifest


def published_manifest(manifest, res_version, *, asset=None):
    if asset is None:
        asset = asset_path(res_version).read_bytes()
    name = entry_name()
    with ZipFile(io.BytesIO(asset)) as archive:
        bundle = archive.read(name)
    digest = md5(bundle).hexdigest()
    entries = [entry for entry in manifest["abInfos"] if entry["name"] != name]
    next_cid = max(
        entry["cid"] for entry in manifest["abInfos"] + (manifest.get("packInfos") or [])
    ) + 1
    entries.append({
        "name": name, "hash": digest, "md5": digest,
        "totalSize": len(asset), "abSize": len(bundle),
        "cid": next_cid,
    })
    shop_patch = gacha_shop_bundle.asset_path(res_version)
    if shop_patch.is_file():
        shop_name = gacha_shop_bundle.entry_name()
        shop_entry = next((entry for entry in entries if entry["name"] == shop_name), None)
        if shop_entry is None:
            raise ValueError("热更新清单缺少当前的寻访数据契约交换所资源。")
        with ZipFile(shop_patch) as archive:
            shop_bundle = archive.read(shop_name)
        shop_digest = md5(shop_bundle).hexdigest()
        shop_entry.update(
            hash=shop_digest, md5=shop_digest,
            totalSize=shop_patch.stat().st_size, abSize=len(shop_bundle),
        )
    history = revision_history(res_version)
    if history:
        current = next((entry for entry in entries if entry["name"] == manifest.get("manifestName")), None)
        if current is None:
            raise ValueError("找不到可供合并的当前资源索引。")
        current.update(history["index"], hash=res_version)
        manifest["manifestName"] = current["name"]
        replacement = history.get("linkageScripts")
        if replacement:
            original = next((entry for entry in entries if entry["name"] == replacement["name"]), None)
            if original is None:
                raise ValueError("热更新清单缺少当前的寻访脚本资源。")
            original.update(replacement)
        archived = list(history.get("dependencies", ())) + [banner["entry"] for banner in history["banners"]]
        entries.extend(dict(entry, cid=cid) for cid, entry in enumerate(archived, start=next_cid + 1))
    manifest["versionId"] = res_version
    manifest["abInfos"] = entries
    return manifest
