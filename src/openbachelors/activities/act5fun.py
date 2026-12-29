"""IM uses reported round results and the final fund from the client's minigame."""

from ..char_build.equipment import battle_stats
from ..const.filepath import ACTIVITY_TABLE
from ..content.requests import refused
from ..quest.stage import COMPLETE, FAILED, PASSED
from ..util.const_json_loader import const_json_loader
from .april_battle import AprilBattle, stage_rewards


EVENT = "act5fun"
RULES = "data/act5fun_rules.json"


def _config():
    return const_json_loader[ACTIVITY_TABLE]["actFunData"]["act5FunData"]


def _initial():
    row = _config()["constData"]
    return {"stageState": {row["storyStageId"]: 0, row["betStageId"]: 0}, "highScore": 0}


def _playable(state, stage_id):
    row = _config()["constData"]
    story = row["storyStageId"]
    return stage_id == story or (stage_id == row["betStageId"] and state["stageState"][story] == COMPLETE)


def _results(summary):
    data = _config()
    score, rounds, wins = 0, {}, {}
    for key, n in (battle_stats(summary).get("extraBattleInfo") or {}).items():
        if not n:
            continue
        match key.split(","):
            case ["SIMPLE", "money", value] if value.isdigit():
                score = min(int(value), data["constData"]["maxFund"])
            case ["DETAILED", "player", index, outcome] if index.isdigit() and outcome in ("win", "lose"):
                rounds[int(index)] = outcome == "win"
            case ["SIMPLE", npc, outcome] if npc in data["npcData"] and outcome in ("win", "lose"):
                wins.setdefault(npc, 0)
                if outcome == "win":
                    wins[npc] += n
    current = best = 0
    for index in sorted(rounds):
        current = current + 1 if rounds[index] else 0
        best = max(best, current)
    streak = best if const_json_loader[RULES]["streak"] == "longest" else current
    return score, wins, {"totalWin": sum(rounds.values()), "streak": streak, "totalRound": len(rounds)}


def _settle(player_data, stage_id, summary):
    rank = summary.get("completeState")
    if rank not in (FAILED, PASSED, COMPLETE):
        raise refused("无效的战斗结果")
    score, npcs, result = _results(summary)
    state = player_data["aprilFool"][EVENT]
    stages = state["stageState"]
    const = _config()["constData"]
    bet = stage_id == const["betStageId"]
    if rank >= PASSED:
        threshold = const["minFundDrop"] + int(not const_json_loader[RULES]["includeMinimum"])
        rank = COMPLETE if not bet or score >= threshold else PASSED
    first = stages[stage_id] < COMPLETE and rank == COMPLETE
    stages[stage_id] = max(rank, stages[stage_id])
    record = bet and rank >= PASSED and score > state["highScore"]
    if record:
        state["highScore"] = score
    return {
        "result": rank, "score": score, "isHighScore": record, "npcResult": npcs, "playerResult": result,
        "reward": stage_rewards(player_data, stage_id) if first else [],
    }


def _legacy():
    return {
        "result": COMPLETE, "score": 999999999, "isHighScore": False,
        "npcResult": {f"act5fun_npc_{i:02}": 10 for i in range(1, 6)},
        "playerResult": {"totalWin": 10, "streak": 10, "totalRound": 10}, "reward": [],
    }


ENTRY = AprilBattle(id=EVENT, initial=_initial, playable=_playable, settle=_settle, legacy=_legacy)
