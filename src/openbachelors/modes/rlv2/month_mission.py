from copy import deepcopy
from dataclasses import replace

from ...const.filepath import CHARACTER_TABLE, ROGUELIKE_TOPIC_TABLE
from ...util.const_json_loader import const_json_loader
from . import theme_of
from .challenge_tasks import gold_spent
from .meta import sync_roguelike_talent_points
from .month_team import MONTH_TEAM, delivered_month, start_month_team
from .progress import ORDINARY_MODES
from ...util.run_random import draws_outside_run
from ...util.schedule_inertia import occurrence_id


RUN_MONTH_MISSION = "monthMission"
_BOARD_OCCURRENCES = "roguelikeMonthBoardOccurrences"
_SAVED_BOARDS = "roguelikeMonthSavedBoards"
SLOT_TYPES = ("A", "B", "C", "C")
EMPTY_BOARD = {"updateId": "", "refresh": 0, "list": []}
FACT_AMOUNTS = {
    "BuyItemInStore": ("shop_purchase", "count"),
    "KillEnemy": ("battle_finish", "kills"),
    "UsePopulation": ("recruit", "hopeCost"),
}
# play actions that only some themes have: template -> the run facts it counts
ACTION_FACTS = {
    "UseTotem": ("totem_use",),
    "UseAlchemy": ("alchemy",),
    "MoveByScrap": ("scrap_move",),
    "TempUpgrade": ("temp_upgrade",),
    "CompleteNodeMission": ("mission_complete",),
}
CORE_TEMPLATES = {
    "PassEnding", "SaveGold", "GainCharacter", "PassFloor", "PassNode", "GainCerternProfession",
    *FACT_AMOUNTS,
}
# template -> (row) -> can it be played, from the facts which the shared battle, recruit and node code records
COMMON_TASKS = {
    **dict.fromkeys((
        "PerfectBattle", "CntBattlePawn", "KillCerternEnemy", "AccelerateLevel", "AccelerateCharacter",
        "FreeGainCharacter", "UseGold", "KillBoss", "HelpfulGainCharacter",
    ), lambda row: True),
    "PassNodeType": lambda row: row["paramList"][1] == "INCIDENT",
    "GainItem": lambda row: row["paramList"][1] == "ACTIVE_TOOL",
}


def _either(first, second):
    return second if first is None else lambda row: first(row) or second(row)


def _level_at_start(player_data, board):
    if not any(slot["mission"]["tmpl"] == "AccelerateLevel" for slot in board["list"]):
        return {}
    return {"startLevel": player_data["rlv2"]["current"]["player"]["property"]["level"]}


def with_common_tasks(monthly):
    """The month content of a theme which also counts the common templates."""
    own_started = monthly.task_started

    def task_started(player_data, board):
        more = {} if own_started is None else own_started(player_data, board)
        return {**_level_at_start(player_data, board), **more}

    tasks = {**monthly.tasks, **{
        template: _either(monthly.tasks.get(template), playable) for template, playable in COMMON_TASKS.items()
    }}
    return replace(monthly, tasks=tasks, task_started=task_started)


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
    if (
        template in CORE_TEMPLATES
        or (template == "GainItem" and row["paramList"][1] == "RELIC")
        or (template == "PassNodeType" and row["paramList"][1] == "BATTLE_ELITE")
    ):
        return True
    monthly = theme_of(theme_id).monthly
    if template in monthly.tasks and monthly.tasks[template](row):
        return True
    return bool(route_tasks and template in monthly.route_tasks and monthly.route_tasks[template](row))


def uncounted_month_tasks(theme_id, detail):
    """{template: ids} of the tasks no run of the theme can count; they are never drawn."""
    tasks = {}
    for _, row in detail["monthMission"]:
        if not _supported(theme_id, row, route_tasks=True):
            tasks.setdefault(row["template"], []).append(row["id"])
    return tasks


def normal_endings(progress):
    endings = progress["record"]["endingCnt"]
    return endings["NORMAL"] if "NORMAL" in endings else {}


def _route_tasks_available(theme_id, detail, progress):
    opened = theme_of(theme_id).monthly.route_tasks_open
    return progress is not None and opened is not None and opened(detail, progress)


def _slot(theme_id, detail, grade, occupied, progress=None):
    route_tasks = _route_tasks_available(theme_id, detail, progress)
    task_open = theme_of(theme_id).monthly.task_open
    pool = [
        row for _, row in detail["monthMission"]
        if row["taskClass"] == grade and row["id"] not in occupied
        and _supported(theme_id, row, route_tasks=route_tasks)
        and (task_open is None or task_open(row, progress, route_tasks))
    ]
    if not pool:
        return None
    draws = draws_outside_run(f"mission:{theme_id}:{grade}:{sorted(occupied)}")
    row = draws.choices(pool, weights=[row["innerClassWeight"] for row in pool])[0]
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


def refresh_roguelike_month_board(progress, theme_id, timestamp, extra):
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


def start_roguelike_month_missions(player_data, game, run_progress):
    if game["mode"] == MONTH_TEAM:
        start_month_team(game, run_progress)
        return
    theme_id = game["theme"]
    period = _period(theme_id, game["start"])
    if period is None or not _eligible(period[0], game):
        return
    progress = player_data["rlv2"]["outer"][theme_id]
    extra = player_data.extra_save.save_obj
    board = refresh_roguelike_month_board(progress, theme_id, game["start"], extra)
    if board is None or progress["bp"]["point"] >= period[2]:
        return
    monthly = theme_of(theme_id).monthly
    run_progress[RUN_MONTH_MISSION] = {
        "theme": theme_id,
        "updateId": board["updateId"],
        "slots": {
            str(index): slot["mission"]["id"]
            for index, slot in enumerate(board["list"])
            if slot["mission"]["state"] == 0 and (
                monthly.task_counted is None
                or monthly.task_counted(slot["mission"]["id"], game, progress, run_progress)
            )
        },
    }
    if monthly.task_started is not None:
        run_progress[RUN_MONTH_MISSION].update(monthly.task_started(player_data, board))
    if occurrence := extra.get(_BOARD_OCCURRENCES, {}).get(theme_id):
        run_progress[RUN_MONTH_MISSION]["occurrence"] = occurrence


def replace_roguelike_month_mission(player_data, theme_id, index, timestamp, run_progress):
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


def _completed_floors(facts, brief):
    visited = {fact["floor"] for fact in facts if fact["kind"] == "floor_enter"}
    completed = {floor - 1 for floor in visited if floor > 1}
    if brief["success"] and brief["level"] in visited:
        completed.add(brief["level"])
    return completed


def _positive_count(value):
    return value if type(value) is int and value > 0 else 0


def specific_enemy_kills(row, facts, counted_stage=None):
    """Kills of the enemies the task names; counted_stage(stage_id) leaves out battles of other stages."""
    enemies = set(row["paramList"][1].split(","))
    total = 0
    for fact in facts:
        counts = fact.get("enemyKills")
        if fact["kind"] != "battle_finish" or not isinstance(counts, dict):
            continue
        if counted_stage is not None and not counted_stage(fact.get("stageId")):
            continue
        total += sum(_positive_count(counts.get(enemy)) for enemy in enemies)
    return total


def _delta(row, facts, detail, brief, result, *, level_ups=0):
    template = row["template"]
    own_count = theme_of(brief["theme"]).monthly.task_count
    if own_count is not None and (counted := own_count(row, facts, detail)) is not None:
        return counted
    if template == "CntBattlePawn":
        return sum(_positive_count(fact.get("deployments")) for fact in facts if fact["kind"] == "battle_finish")
    if template == "PerfectBattle":
        return sum(
            fact.get("perfect") is True and fact.get("won") is True
            for fact in facts if fact["kind"] == "battle_finish"
        )
    if template == "GrowSeed":
        return sum(_positive_count(fact.get("count")) for fact in facts if fact["kind"] == "seed_identify")
    if template in ("KillCerternEnemy", "KillBoss"):
        return specific_enemy_kills(row, facts)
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
        return gold_spent(facts, detail)
    if template == "PassBattleStage":
        # Several eligible bosses also appear outside a hunt.
        stages = set(row["paramList"][1].split(","))
        return len({
            fact["reportId"] for fact in facts
            if fact["kind"] == "hunt_escape" and fact.get("reportId") and fact["stageId"] in stages
        })
    if template == "SoldItemInStore":
        return sum(
            fact["kind"] == "scrap_sale" and fact["itemType"] == "SCRAP" and fact["count"] == 1
            for fact in facts
        )
    if template in FACT_AMOUNTS:
        kind, amount = FACT_AMOUNTS[template]
        return sum(fact[amount] for fact in facts if fact["kind"] == kind)
    if template in ACTION_FACTS:
        return sum(fact["kind"] in ACTION_FACTS[template] for fact in facts)
    if template == "PassEnding":
        return int(bool(brief["success"] and brief["ending"]))
    if template == "SaveGold":
        return result["buffBankPut"]
    if template == "PassFloor":
        return len(_completed_floors(facts, brief))
    if template == "PassFloorDuringVariation":
        varied = {fact["floor"] for fact in facts if fact["kind"] == "floor_variation"}
        return len(varied & _completed_floors(facts, brief))
    if template == "PassNode":
        return sum(fact["kind"] == "node_enter" and fact["nodeType"] != "EMPTY" for fact in facts)
    if template == "PassNodeType":
        return sum(
            fact["kind"] == "node_enter" and fact["nodeType"] == row["paramList"][1]
            for fact in facts
        )
    if template == "CerternItem":
        return sum(fact["kind"] == "item_gain" and fact["itemId"] == row["paramList"][1] for fact in facts)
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
            return len(recruits)
        characters = const_json_loader[CHARACTER_TABLE]
        professions = set(row["paramList"][1].split(","))
        return sum(
            fact["charId"] in characters and characters[fact["charId"]]["profession"] in professions
            for fact in recruits
        )
    return 0


def settle_roguelike_month_missions(player_data, brief, result, run_progress, timestamp, *, started):
    """PRTS: a run given up in its opening settles nothing."""
    theme_id = brief["theme"]
    progress = player_data["rlv2"]["outer"][theme_id]
    points = progress["bp"]["point"]
    empty = {"before": [], "after": []}, {"cnt": 0, "from": points, "to": points}, 0
    captured = run_progress.get(RUN_MONTH_MISSION)
    if not started or not captured or captured["theme"] != theme_id:
        return empty

    extra = player_data.extra_save.save_obj
    board = refresh_roguelike_month_board(progress, theme_id, timestamp, extra)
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
        if theme_of(theme_id).talents_from_level:
            owned = progress["buff"]["pointOwned"]
            sync_roguelike_talent_points(player_data, theme_id)
            growth = progress["buff"]["pointOwned"] - owned
    return {"before": before, "after": after}, {"cnt": earned, "from": points, "to": points + earned}, growth
