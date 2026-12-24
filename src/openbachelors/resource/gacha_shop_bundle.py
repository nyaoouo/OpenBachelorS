from pathlib import Path
from struct import pack, pack_into

from . import stock_base
from ..util.const_json_loader import const_json_loader
from ..gacha.schedule import SHOP_CLIENT_TABLE, write_atomic
from ..util.helper import get_asset_filename
from .runtime_assets import generated_path
from .stock_base import StockError


def entry_name():
    return stock_base.stock_index().locate("shop")


def asset_name():
    return stock_base.asset_filename("shop")


def asset_path(res_version):
    return generated_path(res_version, get_asset_filename(entry_name()))


def shop_window_offsets(data, pool_ids):
    """Offsets of the start/end timestamp pairs of the shop rows of `pool_ids`, or the failing pool's reason."""
    offsets = {}
    for _, row in const_json_loader[SHOP_CLIENT_TABLE]["ls"]:
        pool_id = row["gachaPoolId"]
        if pool_id not in pool_ids:
            continue
        original = pack("<qq", row["startTime"], row["endTime"])
        offset = data.find(original)
        coin = row["LMTGSId"].encode() + b"\0"
        pool = pool_id.encode() + b"\0"
        # The FlatBuffer row stores both timestamps before its coin and pool IDs.
        coin_offset = data.find(coin, offset + 16, offset + 80)
        if (
            offset < 0 or data.find(original, offset + 1) >= 0 or coin_offset < 0
            or data.find(pool, coin_offset + len(coin), offset + 120) < 0
        ):
            raise StockError(f"{pool_id} 的客户端契约交换所档期与服务端记录不符。")
        offsets[pool_id] = offset
    return offsets


def read_shop_bundle(path=None):
    from .gacha_bundle import read_bundle

    name = entry_name()
    bundle = stock_base.read_member_checked(path if path is not None else stock_base.local_path(name), name)
    return read_bundle(bundle)


def check_shop():
    """Read-only: the shop bundle is locatable and readable."""
    stock_base.memoized("shop", [stock_base.local_path(entry_name())], read_shop_bundle)


def check_pool_row(pool_id):
    _, _, data = stock_base.memoized("shop", [stock_base.local_path(entry_name())], read_shop_bundle)
    shop_window_offsets(data, {pool_id})


def patch_shop_bundle(source, windows):
    header, directory, data = read_shop_bundle(Path(source))
    offsets = shop_window_offsets(data, windows.keys())
    for pool_id, window in windows.items():
        pack_into("<qq", data, offsets[pool_id], *window)
    return header, directory, data


def publication_path(res_version):
    return generated_path(res_version, "gacha_shop_publication")


def has_publication(res_version):
    return publication_path(res_version).is_file()


def publication_ready(res_version):
    try:
        state = publication_path(res_version).read_bytes()
    except FileNotFoundError:
        return False
    filename = asset_name()
    return state == b"ready" and filename is not None and generated_path(res_version, filename).is_file()


def mark_publication(res_version, *, ready):
    write_atomic(publication_path(res_version), b"ready" if ready else b"pending")


def publish_shop_bundle(source, res_version, windows):
    from .gacha_bundle import pack_asset

    parts = patch_shop_bundle(source, windows)
    write_atomic(asset_path(res_version), pack_asset(entry_name(), *parts))
