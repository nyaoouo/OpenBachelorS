from copy import deepcopy
from random import choices

from ..const.filepath import CHARACTER_TABLE, ROGUELIKE_TOPIC_TABLE
from .const_json_loader import const_json_loader
from .opening_roguelike_blackflow import BLACKFLOW_RULES
from .opening_roguelike_blackflow_residents import BLACKFLOW_RESIDENTS, RESIDENT_MIN_GRADE, RESIDENT_STRONGHOLD_CLEAR
from .opening_roguelike_meta import sync_opening_roguelike_talent_points
from .opening_roguelike_month_team import MONTH_TEAM, delivered_month, start_opening_month_team
from .opening_roguelike_progress import ORDINARY_MODES, opening_roguelike_grade_available
from .schedule_inertia import occurrence_id


RUN_MONTH_MISSION = "monthMission"
_BOARD_OCCURRENCES = "roguelikeMonthBoardOccurrences"
_SAVED_BOARDS = "roguelikeMonthSavedBoards"
_YAN_CANDLE_TASK = "rogue_5_task_14"
_BLACKFLOW_INCIDENT_TASK = "rogue_6_task_15"
_BLACKFLOW_BOSS_KILL_TASK = "rogue_6_task_20"
_BLACKFLOW_RESIDENT_TASK = "rogue_6_task_21"
_BLACKFLOW_ACTIVE_TOOL_TASK = "rogue_6_task_17"
BLACKFLOW_ACTIVE_TOOL_SHELF = "activeToolShelf"
SLOT_TYPES = ("A", "B", "C", "C")
EMPTY_BOARD = {"updateId": "", "refresh": 0, "list": []}
FACT_AMOUNTS = {
    "BuyItemInStore": ("shop_purchase", "count"),
    "KillEnemy": ("battle_finish", "kills"),
    "UsePopulation": ("recruit", "hopeCost"),
}
THEME_ACTIONS = {
    "UseTotem": ("rogue_3", "totem_use"),
    "UseAlchemy": ("rogue_4", "alchemy"),
    "CopperDraw": ("rogue_5", ("yan_copper_draw", "yan_copper_redraw")),
    "CandleCharacter": ("rogue_5", "yan_candle"),
    "MoveByScrap": ("rogue_6", "scrap_move"),
}
CORE_TEMPLATES = {
    "PassEnding", "SaveGold", "GainCharacter", "PassFloor", "PassNode", "GainCerternProfession",
    *FACT_AMOUNTS,
}


def _period(theme_id, timestamp):
    return _period_and_occurrence(theme_id, timestamp)[0]


def _period_and_occurrence(theme_id, timestamp):
    table = const_json_loader[ROGUELIKE_TOPIC_TABLE]
    if theme_id not in table["topics"] or theme_id not in table["details"]:
        return None, None
    topic = table["topics"][theme_id]
    if not topic["startTime"] <= timestamp < topic["fullStoredTime"]:
        return None, None
    detail = table["details"][theme_id]
    update = next(
        (entry for _, entry in detail["updates"]
         if entry["topicUpdateTime"] <= timestamp < entry["topicEndTime"]),
        None,
    )
    if update is None:
        delivered = delivered_month(theme_id, topic, detail, timestamp)
        milestones = detail["milestoneUpdates"]
        if delivered is not None and len(milestones):
            occurrence, _, row = delivered
            return (detail, row["updateId"], milestones[len(milestones) - 1]["maxBpCount"]), occurrence_id(
                theme_id, occurrence,
            )
        return None, None
    cap = next(
        (entry["maxBpCount"] for _, entry in detail["milestoneUpdates"]
         if entry["updateTime"] <= timestamp and (entry["endTime"] == -1 or timestamp < entry["endTime"])),
        None,
    )
    return ((detail, update["updateId"], cap) if cap is not None else None), None


def _supported(theme_id, row, *, route_tasks=False):
    template = row["template"]
    if template in (
        "AccelerateCharacter", "UseGold", "AccelerateLevel", "FreeGainCharacter",
        "CntBattlePawn", "PerfectBattle", "GrowSeed", "HelpfulGainCharacter", "KillCerternEnemy",
    ):
        return route_tasks and theme_id == "rogue_6"
    if template == "PassBattleStage":
        return route_tasks and theme_id == "rogue_6" and row["id"] == "rogue_6_task_29"
    if template == "SoldItemInStore":
        return (
            route_tasks and theme_id == "rogue_6"
            and row["id"] == "rogue_6_task_14" and row["paramList"][1] == "SCRAP"
        )
    if template in THEME_ACTIONS:
        return (
            route_tasks and THEME_ACTIONS[template][0] == theme_id
            and (template != "CandleCharacter" or row["id"] == _YAN_CANDLE_TASK)
        )
    if template == "GainItem":
        return row["paramList"][1] == "RELIC" or (
            route_tasks and theme_id == "rogue_6" and row["paramList"][1] == "ACTIVE_TOOL"
        )
    if template == "PassNodeType":
        node = row["paramList"][1]
        return (
            node == "BATTLE_ELITE" or (theme_id == "rogue_1" and node == "INCIDENT")
            or (route_tasks and theme_id == "rogue_3" and node == "SACRIFICE")
            or (route_tasks and theme_id == "rogue_6" and node in ("EMPLOY", "INCIDENT"))
            or (route_tasks and theme_id == "rogue_6" and row["id"] == _BLACKFLOW_RESIDENT_TASK
                and node == "BATTLE_SAVAGE")
        )
    return template in CORE_TEMPLATES


def _normal_endings(progress):
    endings = progress["record"]["endingCnt"]
    return endings["NORMAL"] if "NORMAL" in endings else {}


def _yan_candle_unlocked(progress):
    if progress is None:
        return False
    normal = _normal_endings(progress)
    return "ro5_ending_2" in normal and normal["ro5_ending_2"] > 0


def _route_tasks_available(theme_id, detail, progress):
    if progress is None or theme_id not in ("rogue_3", "rogue_4", "rogue_5", "rogue_6"):
        return False
    if theme_id == "rogue_6":
        return True
    from . import opening_roguelike_sami as sami, opening_roguelike_sarkaz as sarkaz

    normal = _normal_endings(progress)
    if theme_id == "rogue_5":
        return any(ending in normal and normal[ending] > 0 for ending, _ in detail["endings"])
    route = sami if theme_id == sami.THEME else sarkaz
    if route.DEFAULT_ENDING not in normal or normal[route.DEFAULT_ENDING] <= 0:
        return False
    if route is sarkaz:
        return True
    talents = progress["buff"]["unlocked"]
    return sami.TALENT in talents and bool(talents[sami.TALENT])


def _slot(theme_id, detail, grade, occupied, progress=None):
    route_tasks = _route_tasks_available(theme_id, detail, progress)
    candle_task = theme_id == "rogue_5" and _yan_candle_unlocked(progress)
    # Blackflow incidents start on the first difficulty with weather.
    incident_task = (
        theme_id == "rogue_6" and route_tasks and "collect" in progress and "modeGrade" in progress["collect"]
        and opening_roguelike_grade_available(progress, "NORMAL", 2)
    )
    resident_task = (
        theme_id == "rogue_6" and route_tasks and "collect" in progress and "modeGrade" in progress["collect"]
        and opening_roguelike_grade_available(progress, "NORMAL", RESIDENT_MIN_GRADE)
    )
    pool = [
        row for _, row in detail["monthMission"]
        if row["taskClass"] == grade and row["id"] not in occupied
        and _supported(theme_id, row, route_tasks=route_tasks)
        and (row["id"] != _YAN_CANDLE_TASK or candle_task)
        and (row["id"] != _BLACKFLOW_INCIDENT_TASK or incident_task)
        and (row["id"] != _BLACKFLOW_RESIDENT_TASK or resident_task)
    ]
    if not pool:
        return None
    row = choices(pool, weights=[row["innerClassWeight"] for row in pool])[0]
    return {
        "type": grade,
        "mission": {
            "id": row["id"], "type": grade, "tmpl": row["template"],
            "state": 0, "target": int(row["paramList"][0]), "value": 0,
        },
    }


def _new_board(theme_id, detail, update_id, progress):
    slots, occupied = [], set()
    for grade in SLOT_TYPES:
        slot = _slot(theme_id, detail, grade, occupied, progress)
        if slot is None:
            return None
        slots.append(slot)
        occupied.add(slot["mission"]["id"])
    limit = const_json_loader[ROGUELIKE_TOPIC_TABLE]["constant"]["monthlyTaskManualRefreshLimit"]
    return {"updateId": update_id, "refresh": limit, "list": slots}


def _current_board(progress, theme_id, period, extra, occurrence):
    detail, update_id, cap = period
    marker = extra.get(_BOARD_OCCURRENCES, {}).get(theme_id)
    if marker == occurrence and "mission" in progress:
        board = progress["mission"]
        if board["updateId"] == update_id or (occurrence is not None and board["updateId"]):
            return dict(board.copy(), updateId=update_id)
    if occurrence is not None:
        saved = extra.get(_SAVED_BOARDS, {}).get(occurrence)
        if saved is not None:
            return dict(deepcopy(saved), updateId=update_id)
    elif progress["bp"]["point"] >= cap:
        return None
    return _new_board(theme_id, detail, update_id, progress)


def _show_board(progress, theme_id, extra, occurrence, board):
    marker = extra.get(_BOARD_OCCURRENCES, {}).get(theme_id)
    previous = progress["mission"].copy() if "mission" in progress else None
    if marker is not None and marker != occurrence and previous and previous["updateId"]:
        extra.setdefault(_SAVED_BOARDS, {})[marker] = previous
    if board is None:
        if previous and previous["updateId"]:
            progress["mission"] = EMPTY_BOARD.copy()
    elif previous != board:
        progress["mission"] = board
    if occurrence is not None:
        extra.setdefault(_BOARD_OCCURRENCES, {})[theme_id] = occurrence
    elif _BOARD_OCCURRENCES in extra:
        extra[_BOARD_OCCURRENCES].pop(theme_id, None)


def refresh_opening_roguelike_month_board(progress, theme_id, timestamp, extra):
    period, occurrence = _period_and_occurrence(theme_id, timestamp)
    board = _current_board(progress, theme_id, period, extra, occurrence) if period is not None else None
    _show_board(progress, theme_id, extra, occurrence if board is not None else None, board)
    return board


def _eligible(detail, game):
    return game["mode"] in ORDINARY_MODES and not game["predefined"] and any(
        row["modeDifficulty"] == game["mode"]
        and row["grade"] == game["modeGrade"]
        and row["doMonthTask"]
        for _, row in detail["difficulties"]
    )


def start_opening_roguelike_month_missions(player_data, game, run_progress):
    if game["mode"] == MONTH_TEAM:
        start_opening_month_team(game, run_progress)
        return
    theme_id = game["theme"]
    period = _period(theme_id, game["start"])
    if period is None or not _eligible(period[0], game):
        return
    progress = player_data["rlv2"]["outer"][theme_id]
    extra = player_data.extra_save.save_obj
    board = refresh_opening_roguelike_month_board(progress, theme_id, game["start"], extra)
    if board is None or progress["bp"]["point"] >= period[2]:
        return
    # Only the local NORMAL 0 route produces candle facts.
    candle_task = (
        theme_id == "rogue_5" and game["mode"] == "NORMAL" and game["modeGrade"] == 0
        and _yan_candle_unlocked(progress)
    )
    run_progress[RUN_MONTH_MISSION] = {
        "theme": theme_id,
        "updateId": board["updateId"],
        "slots": {
            str(index): slot["mission"]["id"]
            for index, slot in enumerate(board["list"])
            if slot["mission"]["state"] == 0
            and (slot["mission"]["id"] != _YAN_CANDLE_TASK or candle_task)
            and (slot["mission"]["id"] != _BLACKFLOW_INCIDENT_TASK or game["modeGrade"] >= 2)
            and (slot["mission"]["id"] != _BLACKFLOW_RESIDENT_TASK or BLACKFLOW_RESIDENTS in run_progress)
            and (
                slot["mission"]["id"] != _BLACKFLOW_ACTIVE_TOOL_TASK
                or run_progress.get(BLACKFLOW_RULES, {}).get(BLACKFLOW_ACTIVE_TOOL_SHELF)
            )
        },
    }
    if theme_id == "rogue_6" and any(slot["mission"]["tmpl"] == "AccelerateLevel" for slot in board["list"]):
        run_progress[RUN_MONTH_MISSION]["startLevel"] = player_data["rlv2"]["current"]["player"]["property"]["level"]
    if occurrence := extra.get(_BOARD_OCCURRENCES, {}).get(theme_id):
        run_progress[RUN_MONTH_MISSION]["occurrence"] = occurrence


def replace_opening_roguelike_month_mission(player_data, theme_id, index, timestamp, run_progress):
    unavailable = {"result": 1, "error": "Integrated Strategies month mission is unavailable"}
    if not isinstance(theme_id, str) or type(index) is not int or index < 0:
        return unavailable
    period, occurrence = _period_and_occurrence(theme_id, timestamp)
    outer = player_data["rlv2"]["outer"]
    if period is None or theme_id not in outer:
        return unavailable
    detail, update_id, cap = period
    progress = outer[theme_id]
    extra = player_data.extra_save.save_obj
    board = _current_board(progress, theme_id, period, extra, occurrence)
    if (
        board is None or progress["bp"]["point"] >= cap or board["refresh"] <= 0
        or index >= len(board["list"]) or board["list"][index]["mission"]["state"] != 0
    ):
        return unavailable
    occupied = {slot["mission"]["id"] for slot in board["list"]}
    slot = _slot(theme_id, detail, board["list"][index]["type"], occupied, progress)
    if slot is None:
        return unavailable
    board["list"][index] = slot
    board["refresh"] -= 1
    _show_board(progress, theme_id, extra, occurrence, board)

    captured = run_progress.get(RUN_MONTH_MISSION)
    if (
        captured and captured["theme"] == theme_id and captured["updateId"] == update_id
        and captured.get("occurrence") == occurrence
    ):
        # A new offering cannot use facts from the expedition already in progress.
        captured["slots"].pop(str(index), None)
    return {}


def _positive_count(value):
    return value if type(value) is int and value > 0 else 0


def _specific_enemy_kills(row, facts, detail):
    enemies = set(row["paramList"][1].split(","))
    stages = detail["stages"]
    task_id = row["id"]
    requires_catalog_stage = task_id.startswith("rogue_6_task_")
    total = 0
    for fact in facts:
        counts = fact.get("enemyKills")
        if fact["kind"] != "battle_finish" or not isinstance(counts, dict):
            continue
        stage_id = fact.get("stageId")
        if requires_catalog_stage and (
            stage_id not in stages
            or (task_id == _BLACKFLOW_BOSS_KILL_TASK and stages[stage_id]["isBoss"] != 1)
        ):
            continue
        total += sum(_positive_count(counts.get(enemy)) for enemy in enemies)
    return total


def _delta(row, facts, detail, brief, result, *, level_ups=0):
    template = row["template"]
    if template == "CntBattlePawn":
        return sum(_positive_count(fact.get("deployments")) for fact in facts if fact["kind"] == "battle_finish")
    if template == "PerfectBattle":
        return sum(
            fact.get("perfect") is True and fact.get("won") is True
            for fact in facts if fact["kind"] == "battle_finish"
        )
    if template == "GrowSeed":
        return sum(_positive_count(fact.get("count")) for fact in facts if fact["kind"] == "seed_identify")
    if template == "KillCerternEnemy":
        return _specific_enemy_kills(row, facts, detail)
    if template == "AccelerateLevel":
        return level_ups
    if template == "AccelerateCharacter":
        return sum(fact["kind"] == "recruit" and fact["isUpgrade"] for fact in facts)
    if template == "HelpfulGainCharacter":
        return len({
            fact["ticketId"] for fact in facts
            if fact["kind"] == "recruit" and not fact["isUpgrade"] and fact.get("isAssist") is True
        })
    if template == "FreeGainCharacter":
        return sum(
            fact["kind"] == "recruit" and not fact["isUpgrade"] and fact.get("isTemporary", False)
            for fact in facts
        )
    if template == "UseGold":
        return sum(
            fact["cost"] if fact["kind"] == "shop_refresh" else fact.get("goldCost", 0)
            for fact in facts if fact["kind"] in ("shop_purchase", "shop_refresh", "choice_resolve")
        )
    if template == "PassBattleStage":
        # Several eligible bosses also appear outside a hunt.
        stages = set(row["paramList"][1].split(","))
        return len({
            fact["reportId"] for fact in facts
            if fact["kind"] == "hunt_escape" and fact.get("reportId") and fact["stageId"] in stages
        })
    if template == "BuyItemInStore" and brief["theme"] == "rogue_6":
        # The two merchant types share shop_purchase with EMPLOY operator hires.
        items = detail["items"]
        return sum(
            fact["count"] for fact in facts if fact["kind"] == "shop_purchase"
            and fact["itemId"] in items and items[fact["itemId"]]["type"] != "CHARACTER"
        )
    if template == "SoldItemInStore":
        return sum(
            fact["kind"] == "scrap_sale" and fact["itemType"] == "SCRAP" and fact["count"] == 1
            for fact in facts
        )
    if template in FACT_AMOUNTS:
        kind, amount = FACT_AMOUNTS[template]
        return sum(fact[amount] for fact in facts if fact["kind"] == kind)
    if template in THEME_ACTIONS:
        kinds = THEME_ACTIONS[template][1]
        kinds = (kinds,) if isinstance(kinds, str) else kinds
        return sum(fact["kind"] in kinds for fact in facts)
    if template == "PassEnding":
        return int(bool(brief["success"] and brief["ending"]))
    if template == "SaveGold":
        return result["buffBankPut"]
    if template == "PassFloor":
        visited = {fact["floor"] for fact in facts if fact["kind"] == "floor_enter"}
        completed = {floor - 1 for floor in visited if floor > 1}
        if brief["success"] and brief["level"] in visited:
            completed.add(brief["level"])
        return len(completed)
    if template == "PassNode":
        return sum(fact["kind"] == "node_enter" and fact["nodeType"] != "EMPTY" for fact in facts)
    if template == "PassNodeType":
        node_type = row["paramList"][1]
        if row["id"] == _BLACKFLOW_RESIDENT_TASK:
            return len({
                (fact["zoneIndex"], fact["nodeId"]) for fact in facts
                if fact["kind"] == RESIDENT_STRONGHOLD_CLEAR
            })
        if brief["theme"] == "rogue_6" and node_type in ("EMPLOY", "INCIDENT"):
            return len({
                (fact["zoneIndex"], fact["nodeId"]) for fact in facts
                if fact["kind"] == "node_enter" and fact["nodeType"] == node_type
            })
        return sum(
            fact["kind"] == "node_enter" and fact["nodeType"] == row["paramList"][1]
            for fact in facts
        )
    if template == "GainItem":
        items = detail["items"]
        item_type = row["paramList"][1]
        return sum(
            fact["kind"] == "item_gain" and fact["itemId"] in items
            and items[fact["itemId"]]["type"] == item_type
            for fact in facts
        )
    if template in ("GainCharacter", "GainCerternProfession"):
        recruits = [fact for fact in facts if fact["kind"] == "recruit" and not fact["isUpgrade"]]
        if template == "GainCharacter":
            if brief["theme"] == "rogue_6":
                # Zone-entry grants share the hire fact without using an EMPLOY node.
                return len(recruits) + sum(
                    fact["kind"] == "employ_hire" and fact.get("source") != "zone_into_reward" for fact in facts
                )
            return len(recruits)
        characters = const_json_loader[CHARACTER_TABLE]
        professions = set(row["paramList"][1].split(","))
        return sum(
            fact["charId"] in characters and characters[fact["charId"]]["profession"] in professions
            for fact in recruits
        )
    return 0


def settle_opening_roguelike_month_missions(player_data, brief, result, run_progress, timestamp):
    theme_id = brief["theme"]
    progress = player_data["rlv2"]["outer"][theme_id]
    points = progress["bp"]["point"]
    empty = {"before": [], "after": []}, {"cnt": 0, "from": points, "to": points}, 0
    captured = run_progress.get(RUN_MONTH_MISSION)
    if not captured or captured["theme"] != theme_id:
        return empty

    extra = player_data.extra_save.save_obj
    board = refresh_opening_roguelike_month_board(progress, theme_id, timestamp, extra)
    period, occurrence = _period_and_occurrence(theme_id, timestamp)
    if (
        period is None or board is None or captured["updateId"] != period[1]
        or captured.get("occurrence") != occurrence
        or not _eligible(period[0], brief) or points >= period[2]
    ):
        return empty

    detail, _, cap = period
    level_ups = 0
    if "startLevel" in captured:
        level = player_data["rlv2"]["current"]["player"]["property"]["level"]
        level_ups = max(0, level - captured["startLevel"])
    rows = {row["id"]: row for _, row in detail["monthMission"]}
    before = [slot["mission"].copy() for slot in board["list"]]
    earned = 0
    for index, slot in enumerate(board["list"]):
        mission = slot["mission"]
        mission_id = mission["id"]
        if (
            mission["state"] != 0 or captured["slots"].get(str(index)) != mission_id
            or mission_id not in rows or not _supported(theme_id, rows[mission_id], route_tasks=True)
        ):
            continue
        delta = _delta(rows[mission_id], run_progress.get("facts", ()), detail, brief, result, level_ups=level_ups)
        if delta <= 0:
            continue
        mission["value"] = min(mission["target"], mission["value"] + delta)
        if mission["value"] == mission["target"]:
            mission["state"] = 1
            earned += rows[mission_id]["tokenRewardNum"]

    after = [slot["mission"] for slot in board["list"]]
    if after != before:
        progress["mission"] = board
    earned = min(earned, cap - points)
    growth = 0
    if earned:
        progress["bp"]["point"] += earned
        if theme_id == "rogue_1":
            owned = progress["buff"]["pointOwned"]
            sync_opening_roguelike_talent_points(player_data, theme_id)
            growth = progress["buff"]["pointOwned"] - owned
    return {"before": before, "after": after}, {"cnt": earned, "from": points, "to": points + earned}, growth
