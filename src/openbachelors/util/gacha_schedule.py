import json
import os
from contextlib import contextmanager
from contextvars import ContextVar
from hashlib import sha256
from pathlib import Path
from tempfile import NamedTemporaryFile

from ..const.filepath import CHARACTER_TABLE, CONFIG_JSON, GACHA_DATA, GACHA_TABLE, RES_EXCEL_DIRPATH
from ..const.region import GAME_REGION, GameRegion
from . import gacha_professions
from .const_json_loader import const_json_loader
from .faketime import faketime
from .resource_runtime_state import active_resources
from .runtime_assets import active_version, version_key
from .stock_base import base_banners, base_client_version, base_version  # noqa: F401
from .stock_base import log_off


SCHEDULE_PATH = Path("admin_data/gacha_schedule.json")
HISTORY_CATALOG = "data/gacha_history_catalog.json"
SHOP_CLIENT_TABLE = RES_EXCEL_DIRPATH + "shop_client_table.json"
OPEN_WINDOW = (1546300800, 2145916799)
CLOSED_WINDOW = (2145916798, 2145916799)
_effective_schedule = None
_preparing_schedule = ContextVar("preparing_gacha_schedule", default=None)

# The later reruns carry the same limited operators.
RETIRED_POOLS = {"LINKAGE_17_0_1", "LINKAGE_36_0_1"}
LINKAGE_NATIVE_UI_POOLS = {"LINKAGE_65_0_1", "LINKAGE_74_0_1", "LINKAGE_74_0_3", "LINKAGE_77_0_1"}

_table_pools = (None, frozenset())
_inertia_candidates = (None, frozenset(), {})
_INERTIA_RULES = {"DOUBLE", "CLASSIC_DOUBLE", "NORMAL"}


def history_catalog():
    """Pools a history source can restore: the catalog without the pools whose banner is in the base."""
    if HISTORY_CATALOG not in const_json_loader:
        return {}
    banners = base_banners()
    catalog = const_json_loader[HISTORY_CATALOG].copy()
    return {pool_id: spec for pool_id, spec in catalog.items() if pool_id.lower() not in banners}


def table_pool_ids():
    global _table_pools
    rows = const_json_loader[GACHA_TABLE]["gachaPoolClient"]
    if _table_pools[0] is not rows.json_obj:
        _table_pools = (rows.json_obj, frozenset(row["gachaPoolId"] for _, row in rows))
    return _table_pools[1]


def inertia_candidates() -> frozenset[str]:
    global _inertia_candidates
    rows = const_json_loader[GACHA_TABLE]["gachaPoolClient"]
    cached = _inertia_candidates
    if cached[0] is not rows.json_obj:
        last = {}
        for _, row in rows:
            rule = row["gachaRuleType"]
            if rule not in _INERTIA_RULES:
                continue
            window = _table_window(row)
            if window is None:
                continue
            opens, closes = window
            order = closes, opens, row["gachaPoolId"]
            if rule not in last or order > last[rule]:
                last[rule] = order
        anchors = {pool_id: closes for closes, _, pool_id in last.values()}
        cached = _inertia_candidates = rows.json_obj, frozenset(anchors), anchors
    return cached[1]


def inertia_pools() -> frozenset[str]:
    active = active_resources()
    if active is None:
        return frozenset()
    candidates = inertia_candidates()
    record = active.settings.get("gachaInertiaPoolIds")
    if not isinstance(record, list):
        record = []
    eligible = frozenset(pool_id for pool_id in candidates if pool_id in record)
    for pool_id in sorted(candidates - eligible):
        log_off("inertia-headhunting", f"{pool_id} is absent from the resource publication")
    return eligible


def is_schedulable(pool_id):
    """A current gacha pool whose banner is in the base or whose banner a history source can restore."""
    if active := active_resources():
        return pool_id in active.settings["gachaPoolIds"]
    if pool_id in gacha_professions.POOLS:
        return False
    if pool_id not in table_pool_ids():
        return False
    if pool_id.lower() in base_banners():
        return True
    return HISTORY_CATALOG in const_json_loader and pool_id in const_json_loader[HISTORY_CATALOG]


def stock_schedule_supported():
    config = const_json_loader[CONFIG_JSON]
    return (
        GAME_REGION == GameRegion.GAME_REGION_CN
        and "opening_mode" in config
        and bool(config["opening_mode"])
        and not config["mod"]
    )


def schedule_gate():
    """Why the overlays are unavailable as a one-line Chinese reason, or None when they are supported."""
    config = const_json_loader[CONFIG_JSON]
    if GAME_REGION != GameRegion.GAME_REGION_CN:
        return "资源覆盖仅支持国服。"
    if "opening_mode" not in config or not config["opening_mode"]:
        return "资源覆盖需要开启开荒存档模式。"
    if config["mod"]:
        return "资源覆盖不支持模组模式。"
    selected = active_version()
    if selected not in (None, base_version()):
        return f"已选定的资源版本 {selected} 与当前版本 {base_version()} 不同。"
    return None


def schedule_supported():
    return schedule_gate() is None


def load_configured_schedule():
    if active := active_resources():
        return {**active.settings["gachaSchedule"], **active.settings.get("gachaPending", {})}
    try:
        return json.loads(SCHEDULE_PATH.read_bytes())
    except FileNotFoundError:
        return {}


def load_schedule():
    preparing = _preparing_schedule.get()
    if preparing is not None:
        return preparing.copy()
    if active := active_resources():
        return active.settings["gachaSchedule"].copy()
    if _effective_schedule is not None:
        return _effective_schedule.copy()
    return load_configured_schedule()


def load_schedule_for_settlement():
    schedule = load_schedule()
    if active := active_resources():
        # Retaining the request protects existing contracts from conversion while its art is pending.
        schedule.update((pool_id, "open") for pool_id, mode in active.settings.get("gachaPending", {}).items() if mode == "open")
    elif _effective_schedule is not None:
        # A deferred publication must not convert contracts that the saved schedule would keep active.
        desired = without_retired_pools(load_configured_schedule())
        schedule.update(
            (pool_id, "open") for pool_id, mode in desired.items()
            if mode == "open" and pool_id in table_pool_ids()
        )
    return schedule


def set_effective_schedule(schedule):
    global _effective_schedule
    _effective_schedule = schedule.copy() if schedule is not None else None


@contextmanager
def preparing_schedule(schedule):
    token = _preparing_schedule.set(schedule)
    try:
        yield
    finally:
        _preparing_schedule.reset(token)


def without_retired_pools(schedule):
    return {pool_id: mode for pool_id, mode in schedule.items() if pool_id not in RETIRED_POOLS}


def write_atomic(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = None
    try:
        with NamedTemporaryFile(dir=path.parent, delete=False) as f:
            temporary = Path(f.name)
            f.write(data)
            f.flush()
            os.fsync(f.fileno())
        os.replace(temporary, path)
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)


def needs_linkage_script_asset(schedule):
    return any(schedule.get(pool_id) == "open" for pool_id in LINKAGE_NATIVE_UI_POOLS)


def contract_shop_window(shop, mode):
    if mode == "open":
        return OPEN_WINDOW
    return shop["startTime"], shop["endTime"]


def open_contract_shop_windows(schedule):
    return {
        pool_id: contract_shop_window(shop, "open")
        for _, shop in const_json_loader[SHOP_CLIENT_TABLE]["ls"]
        if (pool_id := shop["gachaPoolId"]) and schedule.get(pool_id) == "open" and is_schedulable(pool_id)
    }


def resource_versions(schedule):
    if not schedule:
        return (base_version(),)
    serialized = json.dumps(schedule, sort_keys=True)
    if namespace := version_key("gacha"):
        serialized += ":" + namespace
    generations = [1]
    if needs_linkage_script_asset(schedule):
        generations.append(2)
    if open_contract_shop_windows(schedule):
        generations.append(3)
    prefix = base_version().rsplit("-", 1)[0]
    return tuple(
        f"{prefix}-b" + sha256(f"gacha-{generation}:{serialized}".encode()).hexdigest()[:7]
        for generation in reversed(generations)
    )


def resource_version(schedule, *, previous=False):
    versions = resource_versions(schedule)
    return versions[-1] if previous else versions[0]


def schedule_pools():
    pools = {
        row["gachaPoolId"]: row
        for _, row in const_json_loader[GACHA_TABLE]["gachaPoolClient"]
        if is_schedulable(row["gachaPoolId"])
    }
    pools.update(
        (pool.id, pool.schedule_row()) for pool in gacha_professions.POOLS.values() if is_schedulable(pool.id)
    )
    return pools


def _table_window(pool):
    if "openTime" in pool and "endTime" in pool:
        opens, closes = pool["openTime"], pool["endTime"]
        if type(opens) is int and type(closes) is int:
            return opens, closes
    return None


def pool_window(pool, mode):
    if mode == "open":
        return OPEN_WINDOW
    if mode == "closed":
        return CLOSED_WINDOW
    if mode is None and pool["gachaPoolId"] in inertia_candidates():
        return pool["openTime"], OPEN_WINDOW[1]
    return pool["openTime"], pool["endTime"]


def pool_live_window(pool: dict, timestamp: int, mode: str | None = None) -> tuple[int, int] | None:
    if type(timestamp) is not int:
        raise ValueError("The pool timestamp must be an integer")
    pool_id = pool["gachaPoolId"]
    if mode is None and (pool_id in RETIRED_POOLS or is_schedulable(pool_id)) and schedule_supported():
        mode = load_schedule().get(pool_id)
    if pool_id in RETIRED_POOLS and mode != "open":
        return None
    if mode == "open":
        return OPEN_WINDOW if OPEN_WINDOW[0] <= timestamp <= OPEN_WINDOW[1] else None
    if mode == "closed":
        return None
    window = _table_window(pool)
    if window is None:
        return None
    opens, closes = window
    if opens <= timestamp <= closes:
        return window
    if opens <= timestamp <= OPEN_WINDOW[1] and pool_id in inertia_pools():
        if _inertia_candidates[2].get(pool_id, OPEN_WINDOW[1]) < timestamp:
            return opens, OPEN_WINDOW[1]
    return None


def pool_is_live(pool, mode=None):
    return pool_live_window(pool, int(faketime()), mode) is not None


def list_schedule_pools(schedule, overrides):
    if not schedule_supported():
        return []
    table = const_json_loader[GACHA_TABLE]["gachaPoolClient"]
    limited_ids = {
        pool["limitParam"]["limitedCharId"] for _, pool in table if pool["limitParam"]
    }
    gacha_data = const_json_loader[GACHA_DATA]
    limited_data = gacha_data["limit_info"]
    featured = gacha_data["up_char_info"]
    for _, pool in table:
        pool_id = pool["gachaPoolId"]
        if pool["gachaRuleType"] == "LINKAGE" and pool_id in featured:
            for _, rate in featured[pool_id]:
                limited_ids.update(char_id for _, char_id in rate["char_id_lst"])
    characters = const_json_loader[CHARACTER_TABLE]
    rows = []
    active = active_resources()
    effective = active.settings["gachaSchedule"] if active else (schedule if _effective_schedule is None else _effective_schedule)
    for pool_id, pool in schedule_pools().items():
        limited = {pool["limitParam"]["limitedCharId"]} if pool["limitParam"] else set()
        if pool_id in limited_data:
            for _, rate in limited_data[pool_id]["weight_up_char_info"]:
                limited.update(char_id for _, char_id in rate["char_id_lst"])
        if pool["gachaRuleType"] == "LINKAGE" and pool_id in featured:
            for _, rate in featured[pool_id]:
                limited.update(char_id for _, char_id in rate["char_id_lst"])
        limited.update(row["id"] for row in overrides.get(pool_id, ()) if row["id"] in limited_ids)
        display_name = pool["gachaPoolName"]
        if pool["gachaRuleType"] == "DOUBLE" and pool_id in featured:
            stars = featured[pool_id]["TIER_6"]["char_id_lst"]
            display_name = "标准选调 · " + " / ".join(characters[char_id]["name"] for _, char_id in stars)
        elif pool_id == "NORM_79_0_4":
            display_name = "联合行动"
        mode = schedule.get(pool_id, "default")
        rows.append({
            "id": pool_id,
            "name": display_name,
            "limited": sorted(characters[char_id]["name"] for char_id in limited),
            "active": pool_is_live(pool, effective.get(pool_id, "default")),
            "mode": mode,
            "originalStart": pool["openTime"],
            "originalEnd": pool["endTime"],
            "profession": gacha_professions.POOLS[pool_id].label if pool_id in gacha_professions.POOLS else None,
        })
    return rows
