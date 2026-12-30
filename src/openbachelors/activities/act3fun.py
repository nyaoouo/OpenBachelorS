"""Barrage Fortress. Each winning run has one boss and its own six-part score."""

import json

from ..const.filepath import ACTIVITY_TABLE
from ..content.requests import refused
from ..quest.stage import COMPLETE, FAILED, PASSED
from ..util.const_json_loader import const_json_loader
from .april_battle import AprilBattle, stage_rewards
from .common import battle_kills


EVENT = "act3fun"
RULES = "data/act3fun_rules.json"


def _data():
    return const_json_loader[ACTIVITY_TABLE]["actFunData"]


def _initial():
    return {"stages": {key: {"state": 0, "scores": []} for key, _ in _data()["scoreDict"]}}


def _playable(state, stage_id):
    if stage_id not in state["stages"]:
        return False
    conditions = _data()["stages"][stage_id]["unlockCondition"]
    return all(state["stages"][row["stageId"]]["state"] >= PASSED for _, row in conditions or ())


def _legacy():
    return {
        "result": 0, "apFailReturn": 0, "expScale": 0, "goldScale": 0, "rewards": [], "firstRewards": [],
        "unlockStages": [], "unusualRewards": [], "additionalRewards": [], "furnitureRewards": [],
        "alert": [], "suggestFriend": False, "score": 0, "scoreItem": [0] * 6, "rank": [0], "inRank": True,
    }


def _score(stage_id, summary, won):
    rules = const_json_loader[RULES]
    row = rules["stages"][stage_id]
    kills = battle_kills(summary)
    ordinary = sum(kills[key] for _, key in row["ordinary"])
    battle = summary.get("battleData") or {}
    if isinstance(battle, str):
        battle = json.loads(battle)
    seconds = max(0, int(battle.get("completeTime") or 0))
    unit = row["unit"] if won else 0
    time_points = rules["timeNumerator"] // seconds if won and seconds else 0
    return [ordinary, ordinary * unit, int(won), unit * rules["bossUnits"], seconds, time_points]


def _settle(player_data, stage_id, summary):
    rank = summary.get("completeState")
    if rank not in (FAILED, PASSED, COMPLETE):
        raise refused("无效的战斗结果")
    state = player_data["aprilFool"][EVENT]
    stage = state["stages"][stage_id]
    won = rank >= PASSED
    first = stage["state"] < PASSED and won
    before = {key for key, _ in state["stages"] if _playable(state, key)}
    stage["state"] = max(stage["state"], rank)
    parts = _score(stage_id, summary, won)
    total = sum(parts[1::2])
    if won and total > max(stage["scores"].copy(), default=-1):
        stage["scores"] = [total]

    response = _legacy()
    rivals = _data()["scoreDict"][stage_id]
    response.update(scoreItem=parts, score=total, inRank=won and any(total > r["playerScore"] for _, r in rivals))
    # The client locates the current row by score even on a run below the personal best.
    response["rank"] = [total]
    response["unlockStages"] = [key for key, _ in state["stages"] if key not in before and _playable(state, key)]
    if first:
        response["firstRewards"] = stage_rewards(player_data, stage_id)
    return response


ENTRY = AprilBattle(id=EVENT, initial=_initial, playable=_playable, settle=_settle, legacy=_legacy, ap_fail_return=0)
