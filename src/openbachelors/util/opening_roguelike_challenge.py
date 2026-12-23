from .opening_mission import grant_mission_reward


PHANTOM_ENCOUNTERS = "rogue_1_challenge_07"
WATER_PERCEPTION = "rogue_2_challenge_01"
WATER_HEALING = "rogue_2_challenge_10"
SAMI_MERCHANT = "rogue_3_challenge_03"
SAMI_MERCHANT_GOBLET = "rogue_3_relic_legacy_158"
SAMI_MERCHANT_LANCE = "rogue_3_relic_res_1"
SAMI_GUARD = "rogue_3_challenge_06"
SAMI_TRAVELER = "rogue_3_challenge_07"
SAMI_TRAVELER_RUN = "samiTravelerInvestigation"
SAMI_TRAVELER_VERSION = 1
SAMI_INVESTIGATION_MARKERS = {
    SAMI_MERCHANT: ("samiMerchantInvestigation", 1),
    SAMI_TRAVELER: (SAMI_TRAVELER_RUN, SAMI_TRAVELER_VERSION),
}
SARKAZ_CURSES = "rogue_4_challenge_03"
YAN_COPPERS = "rogue_5_challenge_02"

# An init row alone does not provide a playable preset. See the investigation audit.
CHALLENGE_STARTING_RELICS = {
    "rogue_1_challenge_02": ("rogue_1_relic_sp01", "rogue_1_relic_q35"),
    "rogue_1_challenge_03": ("rogue_1_relic_m07", "rogue_1_relic_r32"),
    PHANTOM_ENCOUNTERS: ("rogue_1_relic_r30", "rogue_1_relic_r31", "rogue_1_relic_m03"),
    "rogue_1_challenge_10": ("rogue_1_relic_q28", "rogue_1_relic_r32", "rogue_1_relic_r31"),
    WATER_PERCEPTION: ("rogue_2_relic_fight_124",),
    "rogue_2_challenge_09": (
        "rogue_2_relic_fight_84", "rogue_2_relic_fight_81", "rogue_2_relic_fight_133",
    ),
    WATER_HEALING: ("rogue_2_relic_fight_130", "rogue_2_relic_fight_104", "rogue_2_relic_fight_29"),
    "rogue_3_challenge_01": ("rogue_3_relic_legacy_30",),
    SAMI_MERCHANT: (SAMI_MERCHANT_GOBLET, SAMI_MERCHANT_LANCE),
    SAMI_GUARD: (),
    SAMI_TRAVELER: ("rogue_3_relic_legacy_75", "rogue_3_relic_legacy_78", "rogue_3_relic_legacy_81"),
    "rogue_4_challenge_01": (
        "rogue_4_relic_legacy_54", "rogue_4_relic_legacy_53", "rogue_4_relic_legacy_173",
    ),
    SARKAZ_CURSES: (
        "rogue_4_relic_curse_1", "rogue_4_relic_curse_3",
        "rogue_4_relic_curse_4", "rogue_4_relic_curse_5",
    ),
    YAN_COPPERS: (),
}
CHALLENGE_PREREQUISITES = {
    WATER_HEALING: ("rogue_2_challenge_09",),
    SAMI_MERCHANT: ("rogue_3_challenge_01",),
    SAMI_GUARD: ("rogue_3_challenge_01",),
    SAMI_TRAVELER: ("rogue_3_challenge_01",),
    SARKAZ_CURSES: ("rogue_4_challenge_01", "rogue_4_challenge_02"),
}
BATTLE_NODES = {"BATTLE_NORMAL", "BATTLE_ELITE", "BATTLE_BOSS"}


def opening_challenge_variant(game, progress=None):
    if game["mode"] != "CHALLENGE":
        return None
    preset = game["predefined"]
    if preset in (SAMI_MERCHANT, SAMI_TRAVELER):
        key, version = SAMI_INVESTIGATION_MARKERS[preset]
        if (
            progress is None or progress.get(key) != version
            or game["theme"] != "rogue_3" or game["modeGrade"] != 0
        ):
            return None
    return preset


def opening_challenge_definition(theme, challenge_id):
    if not isinstance(challenge_id, str) or challenge_id not in CHALLENGE_STARTING_RELICS:
        return None
    if challenge_id not in theme["challenges"]:
        return None
    row = theme["challenges"][challenge_id]
    if row["challengeUnlockDesc"] is not None and challenge_id not in CHALLENGE_PREREQUISITES:
        return None
    tasks = row["challengeTasks"]
    if row["defaultTaskId"] not in tasks or not all(
        _supported_task(task) for _, task in tasks
    ):
        return None
    if not all(item_id in theme["items"] for item_id in CHALLENGE_STARTING_RELICS[challenge_id]):
        return None
    return row


def _supported_task(task):
    kind = task["completionClass"]
    params = task["completionParams"].copy()
    if kind in ("ZONE_ENTER", "LEVEL_REACH"):
        return len(params) == 1
    if len(params) != 2:
        return False
    _, target = params
    if kind == "CERTAIN_ZONE_ENTER":
        return target.startswith("zone_") and target.removeprefix("zone_").isdigit()
    if kind == "NODE_ENTER":
        return set(target.split(",")) <= BATTLE_NODES
    if kind == "ITEM_GET":
        return target in ("GOLD", "RELIC")
    return kind == "ITEM_COST" and target in ("GOLD", "DICE_POINT")


def opening_challenge_init(theme, grade, challenge_id):
    if challenge_id in (SAMI_MERCHANT, SAMI_TRAVELER) and grade != 0:
        return None
    if opening_challenge_definition(theme, challenge_id) is None:
        return None
    return next(
        (
            row for _, row in theme["init"]
            if row["modeId"] == "CHALLENGE" and row["modeGrade"] == grade
            and row["predefinedId"] == challenge_id
            and row["initialRecruitGroup"] is not None
        ),
        None,
    )


def opening_challenge_is_unlocked(outer, challenge_id):
    predecessors = CHALLENGE_PREREQUISITES.get(challenge_id)
    if predecessors is None:
        return True
    history = outer["challenge"]
    return any(
        (previous in history["grade"] and history["grade"][previous] >= 2)
        or (previous in history["reward"] and bool(history["reward"][previous]))
        for previous in predecessors
    )


def opening_challenge_progress(outer):
    if "challenge" not in outer:
        outer["challenge"] = {}
    challenge = outer["challenge"]
    for field in ("reward", "grade", "collect", "highScore"):
        if field not in challenge:
            challenge[field] = {}
    return challenge


def opening_challenge_levels(theme, game, progress=None):
    preset = opening_challenge_variant(game, progress)
    if preset not in CHALLENGE_STARTING_RELICS:
        return None
    level_tables = theme["detailConst"]["predefinedLevelTable"]
    key = f"CHALLENGE_{game['modeGrade']}_{preset}"
    return level_tables[key]["levels"] if key in level_tables else None


def opening_challenge_experience(battle_type, kills, *, guard_lane=False):
    # An accepted result provides the total kills. Credit each at the normal
    # enemy rate and use the battle node's multiplier.
    multiplier = 30 if guard_lane else {
        "cntBattleNormal": 10, "cntBattleElite": 15, "cntBattleBoss": 30,
    }[battle_type]
    return max(0, kills) * multiplier


def opening_challenge_node_rewards(theme, current, node_type):
    if node_type == "SACRIFICE" and opening_challenge_variant(current["game"]) == SARKAZ_CURSES:
        yield theme["gameConst"]["populationItemId"], 3
        yield theme["gameConst"]["goldItemId"], 2
        yield theme["gameConst"]["keyItemId"], 1


def _task_progress(theme, task, facts, level, challenge_id):
    kind = task["completionClass"]
    params = task["completionParams"].copy()
    required = int(params[0])
    if kind == "LEVEL_REACH":
        return min(level, required), required
    if kind == "ZONE_ENTER":
        floor = max((fact["floor"] for fact in facts if fact["kind"] == "floor_enter"), default=0)
        return min(floor, required), required

    target = params[1]
    if kind == "CERTAIN_ZONE_ENTER":
        floor = int(target.removeprefix("zone_"))
        achieved = sum(
            fact["kind"] == "floor_enter" and fact["floor"] == floor for fact in facts
        )
    elif kind == "NODE_ENTER":
        node_types = set(target.split(","))
        achieved = sum(
            fact["kind"] == "node_enter" and fact["nodeType"] in node_types for fact in facts
        )
    elif kind == "ITEM_GET":
        items = theme["items"]
        gold = theme["gameConst"]["goldItemId"] if challenge_id == SAMI_MERCHANT and target == "GOLD" else None
        achieved = sum(
            fact["count"] for fact in facts if fact["kind"] == "item_gain"
            and fact["itemId"] in items and items[fact["itemId"]]["type"] == target
            and (gold is None or (fact["itemId"] == gold and fact.get("source") == "battle" and fact["count"] > 0))
        )
    elif target == "DICE_POINT":
        items = theme["items"]
        achieved = sum(
            fact["count"] for fact in facts if fact["kind"] == "item_cost"
            and fact["itemId"] in items and items[fact["itemId"]]["type"] == target
        )
    else:
        achieved = sum(fact.get("goldCost", 0) for fact in facts if fact["kind"] == "shop_purchase")
    return min(achieved, required), required


def opening_challenge_tasks(theme, challenge_id, facts, level):
    row = opening_challenge_definition(theme, challenge_id)
    if row is None:
        return []
    return [
        {"taskId": task_id, "progress": list(_task_progress(theme, task, facts, level, challenge_id))}
        for task_id, task in row["challengeTasks"]
    ]


def _tasks_completed(tasks):
    return bool(tasks) and all(task["progress"][0] >= task["progress"][1] for task in tasks)


def describe_opening_challenge(brief, theme, tasks):
    if not tasks:
        return
    primary = theme["challenges"][brief["predefined"]]["defaultTaskId"]
    progress = {task["taskId"]: task["progress"] for task in tasks}
    brief["innerMission"] = _tasks_completed(tasks)
    brief["innerMissionProcess"] = progress.pop(primary)
    brief["innerMissionProcessAddition"] = progress


def settle_opening_roguelike_challenge(player_data, theme, outer, brief, tasks):
    row = opening_challenge_definition(theme, brief["predefined"])
    if row is None:
        return None
    challenge = opening_challenge_progress(outer)
    challenge_id = row["challengeId"]
    rewards = challenge["reward"]
    before = challenge_id in rewards and bool(rewards[challenge_id])
    completed = _tasks_completed(tasks)
    items = []
    if completed and not before:
        for _, reward in row["rewards"]:
            grant_mission_reward(player_data, reward, items)
        rewards[challenge_id] = 1
    if completed:
        grades = challenge["grade"]
        grades[challenge_id] = max(2, grades[challenge_id] if challenge_id in grades else 0)
    return {
        "items": items,
        "before": before,
        "complete": completed,
        "tasks": tasks,
        "score": 0,
        "isHighScore": False,
    }
