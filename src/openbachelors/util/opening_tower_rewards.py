from ..const.filepath import CHARACTER_TABLE, CLIMB_TOWER_TABLE
from .const_json_loader import const_json_loader
from .opening_mission import grant_mission_reward
from .opening_tower import TOWER_RUN, opening_tower_run_dispatch
from .opening_tower_records import tower_record
from .opening_tower_seasons import (
    opening_tower_layer_ledger,
    record_opening_tower_layers,
    refresh_opening_tower_season,
    tower_mission_target,
)


def _squad_count(squad_char_ids, matches):
    characters = const_json_loader[CHARACTER_TABLE]
    return sum(1 for char_id in squad_char_ids if char_id in characters and matches(characters[char_id]))


def _mission_matches(rule, source, battle):
    template, param = rule["template"], rule["param"]
    before, after = battle["previously_cleared"], battle["cleared_layers"]
    if template == "TowerSettlePass":
        return (
            source in ("settlement", "sweep") and battle["full_clear"]
            and rule["bindTowerId"] == battle["tower_id"]
        )
    if template == "TowerSettleLayer":
        return (
            source != "settlement" and battle["difficulty"] in param[1].split(",")
            and before < int(param[2]) <= after
        )
    if source != "battle" or not template.startswith("TowerCard") or battle["god_card_id"] != param[1]:
        return False
    if template == "TowerCardPassLayer":
        return before < int(param[2]) <= after
    if not battle["full_crossing"]:
        return False
    if template == "TowerCardChallenge":
        return battle["tower_id"] == param[2]
    if template == "TowerCardSquad":
        return _squad_count(
            battle["squad_char_ids"],
            lambda row: param[3] in (row["nationId"], row["groupId"], row["teamId"]),
        ) >= int(param[2])
    if template == "TowerCardSquadWithProfession":
        professions = param[3].split("^")
        return _squad_count(
            battle["squad_char_ids"], lambda row: row["profession"] in professions
        ) >= int(param[2])
    return False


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
        try:
            matches = _mission_matches(rule, source, battle)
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


def record_opening_tower_recruit(player_data, timestamp, char_id):
    table = const_json_loader[CLIMB_TOWER_TABLE]
    info = refresh_opening_tower_season(player_data, timestamp)
    run = player_data.extra_save.save_obj.get(TOWER_RUN)
    status = player_data["tower"]["current"]["status"]
    characters = const_json_loader[CHARACTER_TABLE]
    if (
        run is None or opening_tower_run_dispatch(run) != info["dispatchId"]
        or status["tower"] not in info["towers"].copy() or char_id not in characters
    ):
        return

    profession = characters[char_id]["profession"]
    missions = player_data["tower"]["season"]["missions"]
    for _, mission_id in table["missionGroup"][info["id"]]["missionIds"]:
        rule = table["missionData"][mission_id]
        if rule["template"] != "TowerRecruit" or rule["param"][2] != profession:
            continue
        target = tower_mission_target(rule)
        if mission_id not in missions:
            missions[mission_id] = {"value": 0, "target": target, "hasRecv": False}
        state = missions[mission_id]
        if not state["hasRecv"] and state["value"] < target:
            state["value"] += 1


def claim_opening_tower_layers(player_data, timestamp, tower_id, layer_numbers, *, on_claim=None):
    table = const_json_loader[CLIMB_TOWER_TABLE]
    info = refresh_opening_tower_season(player_data, timestamp)
    if tower_id not in info["towers"].copy():
        return []

    ledger = opening_tower_layer_ledger(player_data, table)
    dispatch_id = info["dispatchId"]
    history = ledger["dispatches"].get(dispatch_id, {}).get(tower_id, {})
    cleared = history.get("cleared", 0)
    records = player_data["tower"]["outer"]["towers"]
    if (
        info["startTs"] >= table["detailConst"]["recordNoResetStartTime"]
        and tower_id in info["replicatedTowers"].copy() and tower_id in records
    ):
        record = records[tower_id]
        cleared = max(cleared, record["best"], record["hardBest"])
    prior_claims = history.get("claimed", [])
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
        if on_claim is not None:
            on_claim()
    return items


def claim_opening_tower_missions(player_data, timestamp, mission_ids, *, on_claim=None):
    table = const_json_loader[CLIMB_TOWER_TABLE]
    info = refresh_opening_tower_season(player_data, timestamp)
    group = table["missionGroup"][info["id"]]
    missions = player_data["tower"]["season"]["missions"]
    items = []
    claimed = False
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
        claimed = True
    if claimed and on_claim is not None:
        on_claim()
    return items
