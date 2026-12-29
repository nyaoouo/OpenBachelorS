"""ARKnoNIGHTS records single-run goals, best times and the two star rewards."""

from ..char_build.equipment import battle_stats
from ..const.filepath import ACTIVITY_TABLE
from ..content.requests import refused
from ..quest.drops import grant_battle_item
from ..quest.stage import COMPLETE, FAILED, PASSED
from ..util.const_json_loader import const_json_loader
from .april_battle import AprilBattle


EVENT = "act6fun"
RULES = "data/act6fun_rules.json"
COIN = "SIMPLE,enemy_5064_yrcoin,coin_collect_cnt"


def _config():
    return const_json_loader[ACTIVITY_TABLE]["actFunData"]["act6FunData"]


def _stage(stage_id):
    return {"stageId": stage_id, "achievements": {}, "speedrunning": 0, "state": 0}


def _initial():
    start = _config()["constData"]["defaultStage"]
    return {"stages": {start: _stage(start)}, "recvList": []}


def _playable(state, stage_id):
    return stage_id in state["stages"] and stage_id in _config()["stageAdditionMap"]


def _earned(rule, passed, counters, ms):
    if "pass" in rule and not passed:
        return False
    if "maxMs" in rule and not 0 < ms <= rule["maxMs"]:
        return False
    if "exits" in rule:
        prefixes = tuple(f"ATTRIBUTE,{enemy},HP_RATIO," for _, enemy in rule["exits"])
        return any(key.startswith(prefixes) and n > 0 for key, n in counters.items())
    if "counter" in rule:
        return counters.get(rule["counter"], 0) >= rule["minimum"]
    if "coins" in rule:
        return COIN in counters and rule["coins"][0] <= counters[COIN] <= rule["coins"][1]
    return True


def _settle(player_data, stage_id, summary):
    rank = summary.get("completeState")
    if rank not in (FAILED, PASSED, COMPLETE):
        raise refused("无效的战斗结果")
    stages = player_data["aprilFool"][EVENT]["stages"]
    stage = stages[stage_id]
    stage["state"] = max(stage["state"], rank)
    stats = battle_stats(summary)
    counters = stats.get("extraBattleInfo") or {}
    ms = int(stats.get("fixedPlayTime") or 0)
    passed = rank >= PASSED
    seconds = max(1, ms // 1000) if passed and ms > 0 else 0
    best = stage["speedrunning"]
    new_record = bool(seconds and (not best or seconds < best))
    if new_record:
        stage["speedrunning"] = seconds

    rules = const_json_loader[RULES]
    earned = stage["achievements"]
    for _, objective in _config()["stageAchievementMap"][stage_id]:
        key = objective["achievementId"]
        if key in earned or key not in rules["goals"]:
            continue
        rule = rules["goals"][key]
        if _earned(rule, passed, counters, ms):
            earned[key] = 1
            if "unlock" in rule and rule["unlock"] not in stages:
                stages[rule["unlock"]] = _stage(rule["unlock"])
    if passed and stage_id in rules["next"]:
        next_id = rules["next"][stage_id]
        if next_id not in stages:
            stages[next_id] = _stage(next_id)
    return {"completeState": rank, "passSec": seconds, "newRecord": new_record, "coin": counters.get(COIN, 0)}


def _claim(player_data, reward_id):
    rewards = _config()["achievementRewardList"]
    state = player_data["aprilFool"][EVENT]
    claimed = state["recvList"].copy()
    if reward_id not in rewards or reward_id in claimed:
        return []
    row = rewards[reward_id]
    if sum(len(stage["achievements"]) for _, stage in state["stages"]) < row["achievementCount"]:
        return []
    reward = row["reward"]
    state["recvList"] = [*claimed, reward_id]
    return [reward.copy()] if grant_battle_item(player_data, reward) else []


def _legacy():
    return {"completeState": PASSED, "passSec": 0, "newRecord": False, "coin": 0}


ENTRY = AprilBattle(id=EVENT, initial=_initial, playable=_playable, settle=_settle, legacy=_legacy, claim=_claim)
