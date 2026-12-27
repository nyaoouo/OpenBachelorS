from functools import cache

from ...mission.missions import grant_mission_reward
from . import THEMES
from .challenge_tasks import preset_levels, supported_task, task_progress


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


def investigation_rules(game, progress=None):
    """The registered rules of the run's investigation, None in another run."""
    registration = investigation(challenge_variant(game, progress))
    return registration[1] if registration is not None else None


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
        supported_task(task) for _, task in tasks
    ):
        return None
    if not all(item_id in theme["items"] for item_id in (*preset.starting_relics, *preset.random_relics)):
        return None
    return row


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
        ),
        None,
    )


def challenge_is_unlocked(outer, challenge_id):
    registration = _investigations().get(challenge_id)
    if registration is None or registration[1].prerequisites is None:
        return True
    history = outer["challenge"]
    if challenge_id in history["grade"] and history["grade"][challenge_id] >= UNLOCKED:
        return True
    finished = sum(
        (previous in history["grade"] and history["grade"][previous] >= COMPLETE)
        or (previous in history["reward"] and bool(history["reward"][previous]))
        for previous in registration[1].prerequisites
    )
    return finished >= registration[1].prerequisite_count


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
    return preset_levels(theme, preset, game["modeGrade"])


def challenge_experience(battle_type, kills, *, guard_lane=False):
    # An accepted result provides the total kills. Credit each at the normal
    # enemy rate and use the battle node's multiplier.
    multiplier = 30 if guard_lane else {
        "cntBattleNormal": 10, "cntBattleElite": 15, "cntBattleBoss": 30,
    }[battle_type]
    return max(0, kills) * multiplier


def challenge_tasks(theme, challenge_id, facts, level, ending=None):
    row = challenge_definition(theme, challenge_id)
    if row is None:
        return []
    return [
        {
            "taskId": task_id,
            "progress": list(task_progress(theme, task, facts, level, preset=challenge_id, ending=ending)),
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
