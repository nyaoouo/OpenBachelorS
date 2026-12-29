"""Price of an advancedGacha draw: currencies, tickets and free pulls 寻访费用."""
from ..const.json_const import false
from ..const.filepath import GACHA_TABLE
from ..util.const_json_loader import const_json_loader
from .schedule import pool_is_live as opening_pool_is_live, pool_live_window
from ..mission.missions import mission_day


# Client GachaType.LimitSingle: the daily free pull of a limited pool.
FREE_PULL_USE_TKT = 3
FREE_PULL_DAY_KEY = "opening_free_pull_day"
# Client GachaType.UseItem: a single pull paid with a pool-bound single ticket named by itemId.
SINGLE_TICKET_USE_TKT = 4
# Client GachaType.ClassicSingleTicket: classic pools also accept ordinary singles with useTkt 1.
CLASSIC_SINGLE_TICKET_USE_TKT = 6
# Client RecruitDataConverter.GetAvailGachaSpecialTicket: ticket table per gachaRuleType.
POOL_TICKET_TABLES = {
    "LIMITED": "limitTenGachaItem",
    "LINKAGE": "linkageGachaItem",
}
EXCLUSIVE_TICKETS = {"EXCLUSIVE_TKT_GACHA": 1, "EXCLUSIVE_TKT_GACHA_10": 10}


def refresh_opening_free_pulls(player_data, timestamp):
    """Refresh limited free pulls once per 04:00 game day in official and recurring windows."""
    from datetime import datetime, timedelta, timezone
    from statistics import median

    from ..util.schedule_inertia import EveryMonths, anchor, repeat
    from ..resource.stock_base import log_off

    table = const_json_loader[GACHA_TABLE]
    rows = [row for _, row in table["freeGacha"]]
    last_end = anchor((row["openTime"], row["endTime"]) for row in rows)
    recurring_count = 0
    if last_end is None or timestamp > last_end:
        recent = sorted(rows, key=lambda row: row["openTime"])[-4:]
        if len(recent) < 4:
            log_off("inertia-free-pulls", "免费寻访的历史窗口少于四个，到期后无法续期。")
        else:
            china_time = timezone(timedelta(hours=8))
            starts = [datetime.fromtimestamp(row["openTime"], china_time) for row in recent]
            months = [start.year * 12 + start.month for start in starts]
            cadence = median(right - left for left, right in zip(months, months[1:]))
            last = recent[-1]
            if cadence <= 0:
                log_off("inertia-free-pulls", "免费寻访的历史窗口推不出月份周期，到期后无法续期。")
            elif repeat([(last["openTime"], last["endTime"])], EveryMonths(cadence), timestamp, after=last_end):
                recurring_count = last["freeCount"]

    limited = player_data["gacha"]["limit"]
    refreshed = player_data.extra_save.save_obj.setdefault(FREE_PULL_DAY_KEY, {})
    day = mission_day(timestamp)
    if recurring_count > 0:
        window_counts = {
            pool["gachaPoolId"]: recurring_count
            for _, pool in table["gachaPoolClient"]
            if pool["gachaRuleType"] == "LIMITED"
        }
        reset_ids = set(refreshed)
    else:
        window_counts = {
            row["poolId"]: row["freeCount"]
            for row in rows
            if row["freeCount"] > 0 and row["openTime"] <= timestamp <= row["endTime"]
        }
        reset_ids = refreshed.keys() | {row["poolId"] for row in rows}

    for _, pool in table["gachaPoolClient"]:
        pool_id = pool["gachaPoolId"]
        if pool_id not in window_counts or not opening_pool_is_live(pool):
            continue
        reset_ids.discard(pool_id)
        if refreshed.get(pool_id) == day:
            continue
        if pool_id not in limited:
            limited[pool_id] = {"poolCnt": 0, "recruitedFreeChar": false, "leastFree": 0}
        limited[pool_id]["leastFree"] = window_counts[pool_id]
        refreshed[pool_id] = day

    for pool_id in reset_ids:
        if recurring_count <= 0 and pool_id not in window_counts:
            refreshed.pop(pool_id, None)
        if pool_id in limited and limited[pool_id]["leastFree"]:
            limited[pool_id]["leastFree"] = 0


def exclusive_tickets(pool_id):
    table = const_json_loader[GACHA_TABLE]
    if "normalGachaItem" not in table:
        return {}
    return {
        row["itemId"]: 10 if row["isTen"] else 1
        for _, row in (table["normalGachaItem"] or ()) if row["gachaPoolId"] == pool_id
    }


def pool_tickets(pool, timestamp):
    """Special tickets the pool takes at `timestamp`: item id -> pulls one ticket covers."""
    rule = pool["gachaRuleType"]
    if rule == "SINGLE":
        # A local reopening shifts the sale and use window. Existing copies retain their own expiry.
        return exclusive_tickets(pool["gachaPoolId"]) if pool_live_window(pool, timestamp) else {}
    if rule not in POOL_TICKET_TABLES:
        return {}
    tickets = {}
    for _, row in const_json_loader[GACHA_TABLE][POOL_TICKET_TABLES[rule]]:
        if timestamp > row["endTime"]:
            continue
        if rule == "LIMITED":
            tickets[row["itemId"]] = 10
        elif row["gachaPoolId"] == pool["gachaPoolId"]:
            tickets[row["itemId"]] = 10 if row["isTen"] else 1
    return tickets


def held_count(player_data, key, timestamp):
    if isinstance(key, str):
        return player_data["status"][key]
    bucket, item_id = key
    if bucket == "free":
        limited = player_data["gacha"]["limit"]
        return limited[item_id]["leastFree"] if item_id in limited else 0
    consumable = player_data["consumable"]
    if item_id not in consumable:
        return 0
    return sum(entry["count"] for _, entry in consumable[item_id] if entry["ts"] < 0 or entry["ts"] >= timestamp)


def spend_cost(player_data, key, count, timestamp):
    if isinstance(key, str):
        player_data["status"][key] -= count
        return
    bucket, item_id = key
    if bucket == "free":
        player_data["gacha"]["limit"][item_id]["leastFree"] -= count
        return
    live = [entry for _, entry in player_data["consumable"][item_id] if entry["ts"] < 0 or entry["ts"] >= timestamp]
    for entry in sorted(live, key=lambda entry: (entry["ts"] < 0, entry["ts"])):
        taken = min(count, entry["count"])
        entry["count"] -= taken
        count -= taken


def get_opening_gacha_cost(request_json, draw_count, price, *, classic=False, special=None, free_pool=None):
    """Cost as {key: count}: a status field name, or ("consumable", id) / ("free", pool id)."""
    special = special or {}
    tickets = {
        "7003": ("gachaTicket", 1),
        "7004": ("tenGachaTicket", 10),
    }
    if classic:
        tickets.update(
            classic_gacha=("classicGachaTicket", 1),
            classic_gacha_10=("classicTenGachaTicket", 10),
        )
    item_list = request_json.get("itemList")
    if draw_count == 10 and item_list:
        currency = {
            "4003": ("diamondShard", 1),
            **{
                item_id: (field, pulls * price)
                for item_id, (field, pulls) in tickets.items()
            },
            **{
                item_id: (("consumable", item_id), pulls * price)
                for item_id, pulls in special.items()
            },
        }
        cost = {}
        total = 0
        for item in item_list:
            if not isinstance(item, dict):
                continue
            item_id = str(item.get("id"))
            count = item.get("count")
            if item_id not in currency or not isinstance(count, int) or count <= 0:
                return None
            field, value = currency[item_id]
            cost[field] = cost.get(field, 0) + count
            total += value * count
        return cost if total == draw_count * price else None

    use_tkt = request_json.get("useTkt", 0)
    if use_tkt == FREE_PULL_USE_TKT and draw_count == 1 and free_pool is not None:
        return {("free", free_pool): 1}
    if use_tkt == SINGLE_TICKET_USE_TKT and draw_count == 1:
        item_id = request_json.get("itemId")
        if isinstance(item_id, str) and special.get(item_id) == 1:
            return {("consumable", item_id): 1}
        return None
    if use_tkt == 0:
        return {"diamondShard": draw_count * price}
    if use_tkt == CLASSIC_SINGLE_TICKET_USE_TKT and classic and draw_count == 1:
        return {"classicGachaTicket": 1}
    if use_tkt in (1, 2):
        item_id = request_json.get("itemId")
        if item_id is None:
            if draw_count == 10:
                item_id = "classic_gacha_10" if classic else "7004"
            else:
                item_id = "7003"
        for ticket_id, (field, pulls) in tickets.items():
            if draw_count == pulls and item_id in (ticket_id, field):
                return {field: 1}
    return None
