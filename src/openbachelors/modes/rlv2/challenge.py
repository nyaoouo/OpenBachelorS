from functools import cache

from ...mission.missions import grant_mission_reward
from . import THEMES


# PlayerRoguelikeChallengeStatus: the client shows an investigation without a value here as locked.
UNLOCKED, COMPLETE = 1, 2
BATTLE_NODES = {"BATTLE_NORMAL", "BATTLE_ELITE", "BATTLE_BOSS"}


@cache
def _investigations():
    return {
        challenge_id: (theme.id, preset)
        for theme in THEMES
        for challenge_id, preset in theme.investigations.items()
    }


def investigation(challenge_id):
    """Look up the owning theme and rules of a supported investigation."""
    return _investigations().get(challenge_id) if isinstance(challenge_id, str) else None


def investigation_marker(challenge_id):
    registration = investigation(challenge_id)
    return registration[1].marker if registration is not None else None


def challenge_variant(game, progress=None):
    if game["mode"] != "CHALLENGE":
        return None
    preset = game["predefined"]
    registration = investigation(preset)
    if registration is not None and (marker := registration[1].marker) is not None:
        key, version = marker
        if (
            progress is None or progress.get(key) != version
            or game["theme"] != registration[0] or game["modeGrade"] != 0
        ):
            return None
    return preset


def challenge_definition(theme, challenge_id):
    # An init row alone does not provide a playable preset. See the investigation audit.
    registration = investigation(challenge_id)
    if registration is None:
        return None
    preset = registration[1]
    if challenge_id not in theme["challenges"]:
        return None
    row = theme["challenges"][challenge_id]
    if row["challengeUnlockDesc"] is not None and preset.prerequisites is None:
        return None
    tasks = row["challengeTasks"]
    if row["defaultTaskId"] not in tasks or not all(
        _supported_task(task) for _, task in tasks
    ):
        return None
    if not all(item_id in theme["items"] for item_id in preset.starting_relics):
        return None
    return row


def _supported_task(task):
    kind = task["completionClass"]
    params = task["completionParams"].copy()
    if kind in ("ZONE_ENTER", "LEVEL_REACH", "SPZONE_NODE_UNLOCK"):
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


def challenge_init(theme, grade, challenge_id):
    if investigation_marker(challenge_id) is not None and grade != 0:
        return None
    if challenge_definition(theme, challenge_id) is None:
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


def challenge_is_unlocked(outer, challenge_id):
    registration = _investigations().get(challenge_id)
    predecessors = registration[1].prerequisites if registration is not None else None
    if predecessors is None:
        return True
    history = outer["challenge"]
    return any(
        (previous in history["grade"] and history["grade"][previous] >= COMPLETE)
        or (previous in history["reward"] and bool(history["reward"][previous]))
        for previous in predecessors
    )


def challenge_progress(outer):
    if "challenge" not in outer:
        outer["challenge"] = {}
    challenge = outer["challenge"]
    for field in ("reward", "grade", "collect", "highScore"):
        if field not in challenge:
            challenge[field] = {}
    return challenge


def refresh_challenges(theme, outer):
    """Open every investigation which can be played here and whose prerequisites are met."""
    grades = challenge_progress(outer)["grade"]
    for challenge_id in _investigations():
        if (
            (challenge_id not in grades or grades[challenge_id] < UNLOCKED)
            and challenge_definition(theme, challenge_id) is not None and challenge_is_unlocked(outer, challenge_id)
        ):
            grades[challenge_id] = UNLOCKED


def predefined_levels(theme, game, progress=None):
    preset = challenge_variant(game, progress)
    if preset not in _investigations():
        return None
    level_tables = theme["detailConst"]["predefinedLevelTable"]
    key = f"CHALLENGE_{game['modeGrade']}_{preset}"
    return level_tables[key]["levels"] if key in level_tables else None


def challenge_experience(battle_type, kills, *, guard_lane=False):
    # An accepted result provides the total kills. Credit each at the normal
    # enemy rate and use the battle node's multiplier.
    multiplier = 30 if guard_lane else {
        "cntBattleNormal": 10, "cntBattleElite": 15, "cntBattleBoss": 30,
    }[battle_type]
    return max(0, kills) * multiplier


def _task_progress(theme, task, facts, level, *, battle_gold_only):
    kind = task["completionClass"]
    params = task["completionParams"].copy()
    required = int(params[0])
    if kind == "LEVEL_REACH":
        return min(level, required), required
    if kind == "ZONE_ENTER":
        floor = max((fact["floor"] for fact in facts if fact["kind"] == "floor_enter"), default=0)
        return min(floor, required), required
    if kind == "SPZONE_NODE_UNLOCK":
        found = sum(fact["count"] for fact in facts if fact["kind"] == "spzone_node_unlock")
        return min(found, required), required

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
        gold = theme["gameConst"]["goldItemId"] if battle_gold_only and target == "GOLD" else None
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


def challenge_tasks(theme, challenge_id, facts, level):
    row = challenge_definition(theme, challenge_id)
    if row is None:
        return []
    battle_gold_only = investigation(challenge_id)[1].battle_gold_only
    return [
        {
            "taskId": task_id,
            "progress": list(_task_progress(theme, task, facts, level, battle_gold_only=battle_gold_only)),
        }
        for task_id, task in row["challengeTasks"]
    ]


def _tasks_completed(tasks):
    return bool(tasks) and all(task["progress"][0] >= task["progress"][1] for task in tasks)


def describe_challenge(brief, theme, tasks):
    if not tasks:
        return
    primary = theme["challenges"][brief["predefined"]]["defaultTaskId"]
    progress = {task["taskId"]: task["progress"] for task in tasks}
    brief["innerMission"] = _tasks_completed(tasks)
    brief["innerMissionProcess"] = progress.pop(primary)
    brief["innerMissionProcessAddition"] = progress


def settle_roguelike_challenge(player_data, theme, outer, brief, tasks):
    row = challenge_definition(theme, brief["predefined"])
    if row is None:
        return None
    challenge = challenge_progress(outer)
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
        grades[challenge_id] = max(COMPLETE, grades[challenge_id] if challenge_id in grades else 0)
        refresh_challenges(theme, outer)
    return {
        "items": items,
        "before": before,
        "complete": completed,
        "tasks": tasks,
        "score": 0,
        "isHighScore": False,
    }
