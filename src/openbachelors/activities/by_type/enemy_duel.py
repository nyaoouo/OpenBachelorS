"""争锋频道 · 自娱自乐: the solo gift contest with seven NPCs."""
from uuid import uuid4

from fastapi import APIRouter, Request

from ...const.filepath import ACTIVITY_TABLE, MEDAL_TABLE, STAGE_TABLE
from ...content.requests import json_payload
from ...limit_reset import set_back
from ...medals.activity import award_opening_side_story_medal
from ...mission.missions import mission_day
from ...quest.stage import battle_error
from ...side_story.events import current_side_story_battle_end, side_story_can_enter, side_story_rewards_open
from ...side_story.reopen import ACTIVITY_TYPES
from ...util.battle_log_logger import log_battle_log_if_necessary
from ...util.const_json_loader import const_json_loader
from ...util.faketime import faketime
from ...util.helper import decode_battle_log
from ...util.player_data import player_data_decorator
from ..base import SideStoryPlay
from ..common import saved_state
from ..milestones import MILESTONES, REWARD_MEDAL


ACTIVITY_TYPE = "ENEMY_DUEL"
ACTIVITY_IDS = tuple(key for key, kind in ACTIVITY_TYPES.items() if kind == ACTIVITY_TYPE)
RANK_MEDAL = "ActivityEnemyDuelRank"
ATTEMPT = "opening_enemy_duel"
DAILY = "opening_enemy_duel_day"
router = APIRouter()


def _config(activity_id):
    return const_json_loader[ACTIVITY_TABLE]["activity"][ACTIVITY_TYPE][activity_id]


def refresh(player_data, activity_id, timestamp):
    state = saved_state(player_data, ACTIVITY_TYPE, activity_id)
    if "milestone" not in state:
        state["milestone"] = {"point": 0, "got": []}
    if "modeInfo" not in state:
        state["modeInfo"] = {}
        state["globalBan"] = False
    modes = state["modeInfo"]
    stages = const_json_loader[STAGE_TABLE]["stageValidInfo"]
    for mode_id, mode in _config(activity_id)["modeData"]:
        # Only the last stage window is extended by a reopening.
        stage_id = max(mode["stageIds"].copy(), key=lambda key: stages[key]["startTs"])
        unlocked = not mode["isMultiPlayer"]
        if mode_id not in modes:
            modes[mode_id] = {"highScore": 0, "curStage": stage_id, "isUnlock": unlocked}
        elif modes[mode_id]["curStage"] != stage_id or modes[mode_id]["isUnlock"] != unlocked:
            modes[mode_id]["curStage"] = stage_id
            modes[mode_id]["isUnlock"] = unlocked
    days = player_data.extra_save.save_obj.setdefault(DAILY, {})
    day = mission_day(timestamp)
    if days.get(activity_id) != day:
        state["dailyMission"] = {"process": 0, "state": 0}
        days[activity_id] = day
    return state


def reset_daily(player_data, activity_id, timestamp):
    set_back(player_data.extra_save.save_obj.get(DAILY, {}), activity_id, mission_day(timestamp))


def _start(player_data, payload):
    activity_id, mode_id = payload["activityId"], payload["modeId"]
    timestamp = int(faketime())
    if (
        activity_id not in ACTIVITY_IDS or not side_story_can_enter(player_data)
        or not side_story_rewards_open(timestamp, activity_id)
    ):
        return battle_error("Activity is unavailable")
    end = current_side_story_battle_end(activity_id)
    modes = _config(activity_id)["modeData"]
    if timestamp > end or mode_id not in modes or modes[mode_id]["isMultiPlayer"]:
        return battle_error("Mode is unavailable")
    state = refresh(player_data, activity_id, timestamp)
    extra = player_data.extra_save.save_obj
    last = extra.get(ATTEMPT)
    if (
        last and "response" not in last and last["activityId"] == activity_id
        and last["modeId"] == mode_id and last["sideStoryBattleEnd"] == end
    ):
        return {"result": 0, "battleId": last["battleId"]}
    attempt = extra[ATTEMPT] = {
        "activityId": activity_id, "modeId": mode_id, "battleId": str(uuid4()),
        "stageId": state["modeInfo"][mode_id]["curStage"], "practice": False,
        "stageConfigTs": timestamp, "sideStoryBattleEnd": end,
    }
    return {"result": 0, "battleId": attempt["battleId"]}


def _ranks(players):
    # Players with nothing left stand in the order they were out, the last one first, as on the client's round page
    def standing(player):
        return player["money"], 0 if player["money"] else player["aliveRoundN"]

    rows, previous = [], None
    for index, player in enumerate(sorted(players, key=standing, reverse=True), 1):
        rank = rows[-1]["rank"] if standing(player) == previous else index
        previous = standing(player)
        rows.append({"id": player["id"], "rank": rank, "score": player["money"], "isPlayer": int(player["isPlayer"])})
    return rows


def _comment(config, mode_id, rank, score, record, counts):
    mode = config["modeData"][mode_id]["modeType"]
    rows = config["commentData"][mode]
    for row in sorted(rows.copy().values(), key=lambda r: r["priority"]):
        template, params = row["template"], row["param"]
        if (
            template.endswith("Rank") and rank == int(params[0])
            or template.endswith("NewRecord") and record
            or template.endswith("ScoreGT") and score > int(params[0])
            or template.endswith("ScoreLE") and score <= int(params[0])
            or template.endswith("MultiChoice") and counts["allIn"] and score == int(params[0])
            or template.endswith("NoChoice") and counts["skip"] and score == int(params[0])
        ):
            return row["commentId"]


def _points(state, config, rounds):
    const = config["constData"]
    # The reward page gives the three rates. Solo has no extraScoreData rank bonus.
    rates = const["modeOperationSkipParam"], const["modeOperationBetParam"], const["modeOperationAllinParam"]
    points = int(sum(config["basicScores"][i] * rates[row["choice"]] for i, row in enumerate(rounds)))
    daily = state["dailyMission"]
    added = min(points, const["dailyMissionParam"] - daily["process"])
    bonus = 0
    if added:
        daily["process"] += added
        if daily["process"] == const["dailyMissionParam"]:
            daily["state"] = 1
            bonus = const["dailyMissionReward"]["count"]
    track = state["milestone"]
    gained = min(points + bonus, config["milestoneList"][-1]["tokenNum"] - track["point"])
    if gained:
        track["point"] += gained
    return gained, {"add": added, "reward": bonus}


def _finish(player_data, payload):
    try:
        summary = decode_battle_log(player_data, payload["data"])
    except ValueError:
        return battle_error("Invalid battle result")
    attempt = player_data.extra_save.save_obj.get(ATTEMPT)
    activity_id = payload["activityId"]
    if not attempt or attempt["activityId"] != activity_id or attempt["battleId"] != summary.get("battleId"):
        return battle_error("Battle is no longer active")
    if "response" in attempt:
        return attempt["response"].copy()

    timestamp = int(faketime())
    state = refresh(player_data, activity_id, timestamp)
    config, mode_id = _config(activity_id), attempt["modeId"]
    mode = state["modeInfo"][mode_id]
    settle = payload["settle"]
    ranks = _ranks(settle["rankList"])
    player = next((r for r in ranks if r["isPlayer"]), None)
    rank, score = (player["rank"], player["score"]) if player else (0, 0)
    record = score > mode["highScore"]
    if record:
        mode["highScore"] = score
    rounds = settle["roundList"]
    counts = {"skip": 0, "normal": 0, "allIn": 0}
    for row in rounds:
        counts[("skip", "normal", "allIn")[row["choice"]]] += 1
    points, daily = _points(state, config, rounds)
    if rank and rounds:
        for _, rule in const_json_loader[MEDAL_TABLE]["medalList"]:
            if rule["template"] == RANK_MEDAL and rule["unlockParam"][0] == activity_id:
                if rank <= int(rule["unlockParam"][1]):
                    award_opening_side_story_medal(player_data, rule, timestamp, activity_id=activity_id, attempt=attempt)
    attempt["response"] = {
        "result": 0, "choiceCnt": counts, "commentId": _comment(config, mode_id, rank, score, record, counts),
        "isHighScore": record, "rankList": ranks, "bp": points, "dailyMission": daily,
    }
    return attempt["response"].copy()


@router.post("/activity/enemyDuel/singleBattleStart")
@player_data_decorator
async def activity_enemyDuel_singleBattleStart(player_data, request: Request):
    if player_data.is_opening:
        return _start(player_data, await json_payload(request))
    return {"result": 0, "battleId": "00000000-0000-0000-0000-000000000000"}


@router.post("/activity/enemyDuel/singleBattleFinish")
@player_data_decorator
async def activity_enemyDuel_singleBattleFinish(player_data, request: Request):
    payload = await json_payload(request)
    if player_data.is_opening:
        return _finish(player_data, payload)
    log_battle_log_if_necessary(player_data, payload["data"])
    ranks = [{"id": "1", "rank": 1, "score": 262900, "isPlayer": 1}]
    for npc_id, _ in _config(payload["activityId"])["npcData"]:
        if len(ranks) >= 8:
            break
        ranks.append({"id": npc_id, "rank": 2, "score": 0, "isPlayer": 0})
    return {
        "result": 0, "choiceCnt": {"skip": 0, "normal": 5, "allIn": 5},
        "commentId": "Comment_Operation_1", "isHighScore": False, "rankList": ranks,
        "bp": 0, "dailyMission": {"add": 0, "reward": 0},
    }


ENTRY = SideStoryPlay(
    id=ACTIVITY_TYPE, keys=ACTIVITY_IDS, refresh=refresh, router=router, coin_field=None,
    milestones=MILESTONES, medal_templates=frozenset({REWARD_MEDAL, RANK_MEDAL}), limits_reset=reset_daily,
)
