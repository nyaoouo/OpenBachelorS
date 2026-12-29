"""Rhodes Island Epic records the best rank and unlocks one stage on a first pass."""

from ..const.filepath import ACTIVITY_TABLE
from ..content.requests import refused
from ..quest.stage import COMPLETE, FAILED, PASSED
from ..util.const_json_loader import const_json_loader
from .april_battle import AprilBattle, stage_rewards


EVENT = "act7fun"


def _config():
    return const_json_loader[ACTIVITY_TABLE]["actFunData"]["act7FunData"]


def _initial():
    return {"stages": {_config()["constData"]["defaultStage"]: 0}}


def _playable(state, stage_id):
    return stage_id in state["stages"] and stage_id in _config()["stageAdditionMap"]


def _settle(player_data, stage_id, summary):
    rank = summary.get("completeState")
    if rank not in (FAILED, PASSED, COMPLETE):
        raise refused("无效的战斗结果")
    stages = player_data["aprilFool"][EVENT]["stages"]
    first = stages[stage_id] < PASSED <= rank
    stages[stage_id] = max(stages[stage_id], rank)
    unlocked = []
    if first:
        order = [key for key, _ in _config()["stageAdditionMap"]]
        index = order.index(stage_id) + 1
        if index < len(order) and order[index] not in stages:
            stages[order[index]] = 0
            unlocked.append(order[index])
    return {
        "completeState": rank,
        "rewards": stage_rewards(player_data, stage_id) if first else [],
        "unlockedStages": unlocked,
    }


def _legacy():
    return {"completeState": PASSED, "rewards": [], "unlockedStages": ""}


ENTRY = AprilBattle(id=EVENT, initial=_initial, playable=_playable, settle=_settle, legacy=_legacy)
