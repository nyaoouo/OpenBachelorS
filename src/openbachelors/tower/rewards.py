from ..const.filepath import CHARACTER_TABLE, CLIMB_TOWER_TABLE
from ..util.const_json_loader import const_json_loader
from ..char_build.char_template import current_profession
from ..mission.missions import grant_mission_reward
from .game import TOWER_RUN, tower_run_dispatch
from .missions import TOWER_MISSIONS, tower_mission_target
from .records import tower_record
from .seasons import (
    tower_layer_ledger,
    record_opening_tower_layers,
    refresh_opening_tower_season,
)


def record_opening_tower_dispatch_progress(
    player_data, timestamp, *, dispatch_id, tower_id, is_hard,
    cleared_layers, counted_missions, source, previously_cleared=0,
    god_card_id="", squad_char_ids=(),
):
    table = const_json_loader[CLIMB_TOWER_TABLE]
    info = refresh_opening_tower_season(player_data, timestamp)
    if (
        not cleared_layers or dispatch_id != info["dispatchId"]
        or tower_id not in info["towers"].copy()
    ):
        return
    if source == "sweep" and info["startTs"] < table["detailConst"]["recordNoResetStartTime"]:
        return

    record_opening_tower_layers(player_data, table, dispatch_id, tower_id, cleared_layers)

    stages = table["towers"][tower_id]["hardLevels" if is_hard else "levels"]
    battle = {
        "tower_id": tower_id, "difficulty": "HARD" if is_hard else "NORMAL",
        "previously_cleared": previously_cleared, "cleared_layers": cleared_layers,
        "full_clear": bool(stages) and cleared_layers == len(stages),
        "full_crossing": bool(stages) and previously_cleared < len(stages) == cleared_layers,
        "god_card_id": god_card_id, "squad_char_ids": squad_char_ids,
    }
    missions = player_data["tower"]["season"]["missions"]
    for _, mission_id in table["missionGroup"][info["id"]]["missionIds"]:
        if mission_id in counted_missions:
            continue
        rule = table["missionData"][mission_id]
        entry = TOWER_MISSIONS.get(rule["template"])
        try:
            matches = entry is not None and entry.matches is not None and entry.matches(rule, source, battle)
        except ValueError:
            matches = False
        if not matches:
            continue

        target = tower_mission_target(rule)
        if mission_id not in missions:
            missions[mission_id] = {"value": 0, "target": target, "hasRecv": False}
        state = missions[mission_id]
        if not state["hasRecv"] and state["value"] < target:
            state["value"] += 1
            state["target"] = target
        counted_missions.append(mission_id)


def record_opening_tower_recruit(player_data, timestamp, card):
    table = const_json_loader[CLIMB_TOWER_TABLE]
    info = refresh_opening_tower_season(player_data, timestamp)
    run = player_data.extra_save.save_obj.get(TOWER_RUN)
    status = player_data["tower"]["current"]["status"]
    if (
        run is None or tower_run_dispatch(run) != info["dispatchId"]
        or status["tower"] not in info["towers"].copy()
        or card["charId"] not in const_json_loader[CHARACTER_TABLE]
    ):
        return

    profession = current_profession(card)
    missions = player_data["tower"]["season"]["missions"]
    for _, mission_id in table["missionGroup"][info["id"]]["missionIds"]:
        rule = table["missionData"][mission_id]
        entry = TOWER_MISSIONS.get(rule["template"])
        if entry is None or entry.recruited is None or not entry.recruited(rule, profession):
            continue
        target = tower_mission_target(rule)
        if mission_id not in missions:
            missions[mission_id] = {"value": 0, "target": target, "hasRecv": False}
        state = missions[mission_id]
        if not state["hasRecv"] and state["value"] < target:
            state["value"] += 1


def reached_tower_layers(player_data, table, season, tower_id):
    """(layers which count as cleared in this dispatch, layers already claimed in it)."""
    history = tower_layer_ledger(player_data, table)["dispatches"].get(season["dispatchId"], {}).get(tower_id, {})
    cleared = history.get("cleared", 0)
    records = player_data["tower"]["outer"]["towers"]
    if (
        season["startTs"] >= table["detailConst"]["recordNoResetStartTime"]
        and tower_id in season["replicatedTowers"].copy() and tower_id in records
    ):
        record = records[tower_id]
        cleared = max(cleared, record["best"], record["hardBest"])
    return cleared, history.get("claimed", [])


def claim_opening_tower_layers(player_data, timestamp, tower_id, layer_numbers):
    table = const_json_loader[CLIMB_TOWER_TABLE]
    info = refresh_opening_tower_season(player_data, timestamp)
    if tower_id not in info["towers"].copy():
        return []

    ledger = tower_layer_ledger(player_data, table)
    dispatch_id = info["dispatchId"]
    cleared, prior_claims = reached_tower_layers(player_data, table, info, tower_id)
    claimed = prior_claims.copy()
    items = []
    for _, row in table["towers"][tower_id]["taskInfo"]:
        level = row["levelNum"]
        if level > cleared or level not in layer_numbers or level in claimed:
            continue
        for _, reward in row["rewards"]:
            grant_mission_reward(player_data, reward, items)
        claimed.append(level)
    if claimed != prior_claims:
        claimed.sort()
        record = ledger["dispatches"].setdefault(dispatch_id, {}).setdefault(tower_id, {})
        record["claimed"] = claimed
        tower_record(player_data, tower_id)["reward"] = claimed
    return items


def claim_opening_tower_missions(player_data, timestamp, mission_ids):
    table = const_json_loader[CLIMB_TOWER_TABLE]
    info = refresh_opening_tower_season(player_data, timestamp)
    group = table["missionGroup"][info["id"]]
    missions = player_data["tower"]["season"]["missions"]
    items = []
    for _, mission_id in group["missionIds"]:
        if mission_id not in mission_ids:
            continue
        rule = table["missionData"][mission_id]
        entry = missions[mission_id]
        if entry["hasRecv"] or entry["value"] < tower_mission_target(rule):
            continue
        for _, reward in rule["rewards"]:
            grant_mission_reward(player_data, reward, items)
        entry["hasRecv"] = True
    return items
