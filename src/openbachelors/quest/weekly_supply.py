import json
from pathlib import Path
from struct import pack, pack_into

from ..const.filepath import STAGE_TABLE
from ..util import gacha_bundle, gacha_schedule, stock_base
from ..util.const_json_loader import const_json_loader
from ..util.helper import get_asset_filename
from ..util.resource_runtime_state import active_resources
from ..util.runtime_assets import active_roots, generated_path, source_path as stock_path, version_key
from ..util.stock_base import StockError


SETTINGS_PATH = Path("admin_data/weekly_supply.json")
OPEN_WINDOW = gacha_schedule.OPEN_WINDOW
WEEKLY_ZONES = tuple(f"weekly_{index}" for index in range(1, 10))


def stock_version():
    return gacha_schedule.base_version()


def version_prefix():
    return stock_version().rsplit("-", 1)[0] + "-"


def local_stock_version():
    key = version_key("weekly")
    return version_prefix() + "a" + key if key else version_prefix() + "a0000000"


def entry_name():
    return stock_base.stock_index().locate("stage")


def asset_name():
    return stock_base.asset_filename("stage")


def configured():
    if active := active_resources():
        return active.settings["weeklySupply"]
    try:
        return json.loads(SETTINGS_PATH.read_bytes())["enabled"] is True
    except FileNotFoundError:
        return False


def source_path():
    return stock_path(stock_version(), get_asset_filename(entry_name()))


def asset_path():
    return generated_path(local_stock_version(), get_asset_filename(entry_name()))


def current_row():
    """The weekly force-open row with the latest start: (id, start, end)."""
    rows = [
        (row["startTime"], row["id"], row["endTime"])
        for _, row in const_json_loader[STAGE_TABLE]["forceOpenTable"]
        if tuple(zone for _, zone in row["forceOpenList"]) == WEEKLY_ZONES
    ]
    if not rows:
        raise StockError("关卡表中没有资源关全开记录。")
    start, row_id, end = max(rows)
    return row_id, start, end


def row_start_field(data, position, row_id):
    """Start field position if the table holding `position` is the weekly row `row_id`, else None."""
    found = stock_base.table_at(data, position)
    if found is None:
        return None
    try:
        id_field, start_field, end_field, list_field = [stock_base.field(data, found[0], slot) for slot in range(4)]
        zones = tuple(stock_base.string(data, item) for item in stock_base.vector_slots(data, list_field))
        matched = (
            stock_base.string(data, id_field) == row_id and zones == WEEKLY_ZONES
            and start_field == position and end_field == start_field + 8
        )
    except (*stock_base.PARSE_ERRORS, TypeError):
        return None
    return start_field if matched else None


def locate_row(data):
    """Position of the current row's start field in the stage table bundle, found by its id, zone list and window."""
    row_id, start, end = current_row()
    window = pack("<qq", start, end)
    rows = []
    position = data.find(window)
    while position >= 0:
        if (field_position := row_start_field(data, position, row_id)) is not None:
            rows.append(field_position)
        position = data.find(window, position + 1)
    if len(rows) != 1:
        raise StockError("关卡表中的资源关全开记录在客户端数据中找不到或不唯一。")
    return rows[0]


def read_stage_table(path=None):
    name = entry_name()
    return gacha_bundle.read_bundle(
        stock_base.read_member_checked(path if path is not None else stock_base.local_path(name), name)
    )


def check():
    """Read-only: the stage table bundle is locatable and holds the current weekly row."""
    path = stock_base.local_path(entry_name())
    return stock_base.memoized("weekly", [path], lambda: locate_row(read_stage_table(path)[2]))


def unavailable_reason():
    if active_resources() is not None:
        return None
    if gate := gacha_schedule.schedule_gate():
        return "资源关全周开放不可用：" + gate
    try:
        check()
    except StockError as error:
        stock_base.log_off("weekly-supply", str(error))
        return str(error)
    return None


def enabled():
    if active := active_resources():
        return active.settings["weeklySupply"]
    return configured() and unavailable_reason() is None and asset_path().is_file()


def zone_is_open(zone_id, timestamp):
    start, end = OPEN_WINDOW
    return zone_id in WEEKLY_ZONES and start <= timestamp <= end and enabled()


def prepare_asset():
    if reason := unavailable_reason():
        raise ValueError(reason)
    gacha_bundle.load_stock_manifest(stock_path(stock_version(), "hot_update_list.json"))
    if active_roots().generated is None or not asset_path().is_file():
        gacha_schedule.write_atomic(asset_path(), build_asset(source_path()))


def save_settings(value):
    if value:
        prepare_asset()
    gacha_schedule.write_atomic(SETTINGS_PATH, json.dumps({"enabled": value}).encode())


def build_asset(source):
    header, directory, data = read_stage_table(Path(source))
    start_field = locate_row(data)
    pack_into("<qq", data, start_field, *OPEN_WINDOW)
    return gacha_bundle.pack_asset(entry_name(), header, directory, data)


def active_resource_version(res_version):
    if not enabled():
        return res_version
    if res_version == stock_version():
        return local_stock_version()
    suffix = res_version.removeprefix(version_prefix())
    # The outer marker preserves whether the source contains CC and/or a gacha schedule.
    marker = {"b": "d", "c": "a", "f": "e"}[suffix[0]]
    return version_prefix() + marker + suffix[1:]


def source_version(res_version):
    if res_version == local_stock_version():
        return stock_version()
    suffix = res_version.removeprefix(version_prefix())
    if suffix != res_version and len(suffix) == 8:
        marker = {"a": "c", "d": "b", "e": "f"}.get(suffix[0])
        if marker is not None:
            return version_prefix() + marker + suffix[1:]
    return None
