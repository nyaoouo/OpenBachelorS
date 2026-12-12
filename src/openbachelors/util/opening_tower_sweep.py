from collections import Counter

from ..const.filepath import CLIMB_TOWER_TABLE
from .const_json_loader import const_json_loader
from .opening_tower import (
    grant_opening_tower_materials,
    opening_tower_material_budget,
    tower_error,
)
from .opening_tower_records import TOWER_NO_ASSIST_RECORDS
from .opening_tower_seasons import opening_tower_season, refresh_opening_tower_season


def opening_tower_sweep_best(player_data, table, dispatch, tower_id, is_hard, timestamp):
    details = table["detailConst"]
    if timestamp < details["sweepStartTime"] or tower_id not in dispatch["towers"].copy():
        return 0

    tower = table["towers"][tower_id]
    levels = tower["hardLevels" if is_hard else "levels"]
    if not levels:
        return 0

    record_key = "hardBest" if is_hard else "best"
    activity = player_data.extra_save.save_obj.get(TOWER_NO_ASSIST_RECORDS, {})
    best = activity.get(dispatch["dispatchId"], {}).get(tower_id, {}).get(record_key, 0)
    if (
        dispatch["startTs"] >= details["recordNoResetStartTime"]
        and tower_id in dispatch["replicatedTowers"].copy()
    ):
        known_dispatches = table["seasonInfos"]
        for dispatch_id, records in activity.items():
            season_id, separator, start = dispatch_id.partition("@")
            if season_id not in known_dispatches:
                continue
            previous = known_dispatches[season_id]
            try:
                previous_start = int(start) if separator else previous["startTs"]
            except ValueError:
                continue
            if previous_start < dispatch["startTs"] and tower_id in previous["towers"].copy():
                best = max(best, records.get(tower_id, {}).get(record_key, 0))

    minimum = details["sweepOpenDifficultLayer" if is_hard else "sweepOpenOrdinaryLayer"]
    best = min(best, len(levels))
    return best if best >= minimum else 0


def refresh_opening_tower_sweep_flags(player_data, timestamp):
    table = const_json_loader[CLIMB_TOWER_TABLE]
    dispatch = opening_tower_season(timestamp)
    for tower_id, record in player_data["tower"]["outer"]["towers"]:
        for is_hard, key in ((False, "canSweep"), (True, "canSweepHard")):
            available = bool(opening_tower_sweep_best(
                player_data, table, dispatch, tower_id, is_hard, timestamp
            ))
            if key not in record or record[key] != available:
                record[key] = available


def tower_sweep_card_debits(player_data, item_id, inst_ids, cost, timestamp):
    from .opening_sweep import SWEEP_ITEM_ID

    consumables = player_data["consumable"]
    if (
        item_id != SWEEP_ITEM_ID or item_id not in consumables
        or not isinstance(inst_ids, list) or len(inst_ids) != cost
    ):
        return None

    stock = consumables[item_id]
    debits = Counter(str(inst_id) for inst_id in inst_ids)
    for inst_id, count in debits.items():
        if inst_id not in stock:
            return None
        card = stock[inst_id]
        if card["count"] < count or 0 < card["ts"] <= timestamp:
            return None
    return stock, debits


def sweep_opening_tower(player_data, request_json, timestamp):
    from .opening_tower_rewards import record_opening_tower_dispatch_progress

    table = const_json_loader[CLIMB_TOWER_TABLE]
    dispatch = opening_tower_season(timestamp)
    if not isinstance(request_json, dict):
        return tower_error("Invalid Tower delegation")
    tower_id, is_hard = request_json.get("tower"), request_json.get("isHard")
    if not isinstance(tower_id, str) or not isinstance(is_hard, int) or is_hard not in (0, 1):
        return tower_error("Invalid Tower delegation")
    best = opening_tower_sweep_best(player_data, table, dispatch, tower_id, is_hard, timestamp)
    if not best:
        return tower_error("Tower delegation requires an available no-assist record")
    payment = tower_sweep_card_debits(
        player_data, request_json.get("itemId"), request_json.get("instIds"),
        table["detailConst"]["sweepCostCount"], timestamp,
    )
    if payment is None:
        return tower_error("Tower delegation cards are unavailable")

    amounts = opening_tower_material_budget(
        player_data, range(1, best + 1), timestamp, is_hard=is_hard
    )
    if not any(amounts.values()):
        return tower_error("Tower delegation has no material rewards")

    refresh_opening_tower_season(player_data, timestamp)
    stock, debits = payment
    # The client payload has no purchase ID, so a funded repeat spends another pair.
    for inst_id, count in debits.items():
        stock[inst_id]["count"] -= count
    rewards = grant_opening_tower_materials(player_data, amounts, timestamp)
    record_opening_tower_dispatch_progress(
        player_data, timestamp, dispatch_id=dispatch["dispatchId"], tower_id=tower_id,
        is_hard=is_hard, cleared_layers=best, counted_missions=[], source="sweep",
    )
    return {"reward": rewards, "ts": timestamp, "tower": tower_id, "isHard": is_hard, "best": best}
