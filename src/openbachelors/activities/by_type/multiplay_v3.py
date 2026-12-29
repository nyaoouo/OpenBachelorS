"""促融共竞 training with the fixed practice partner."""

import re
from uuid import uuid4

from fastapi import APIRouter, Request

from ...const.filepath import ACTIVITY_TABLE
from ...content.requests import json_payload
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


ACTIVITY_TYPE = "MULTIPLAY_V3"
ACTIVITY_IDS = tuple(key for key, kind in ACTIVITY_TYPES.items() if kind == ACTIVITY_TYPE)
TRAINING = "opening_multiplay_v3_training"
router = APIRouter()


def _config(activity_id):
    return const_json_loader[ACTIVITY_TABLE]["activity"][ACTIVITY_TYPE][activity_id]


def _new_state(config):
    selected = [
        min((row["order"], key) for key, row in config["titleDataDict"] if row["isBack"] == back)[1]
        for back in (False, True)
    ]
    buff = min((row for _, row in config["squadEffectList"]), key=lambda row: row["sortId"])["id"]
    photos = [key for key, _ in config["photoTypeDataDict"]]
    return {
        "globalBan": False,
        "collection": {
            "info": {"finishCnt": 0, "mentorCnt": 0, "likeCnt": 0},
            "title": {"unlock": selected, "select": selected.copy()},
            "photo": {
                "template": {key: {} for key in photos},
                "album": {key: {"commit": False, "slot": dict.fromkeys(photos, "")}
                          for key, _ in config["photoWeeklyRewardDataDict"]},
            },
        },
        "milestone": {"point": 0, "got": []},
        "daily": {"process": 0, "state": 0},
        "troop": {
            "buff": {"unlock": [buff], "coin": 0, "star": 0},
            "squads": {row["modeType"]: {"prefer": [], "backup": [], "buffId": buff}
                       for _, row in config["squadInfoList"]},
        },
        "stage": {
            key: {"star": 0, "exScore": 0, "matchTimes": 0, "startTimes": 0, "finishTimes": 0}
            for key, _ in config["mapDataDict"]
        },
        "match": {"bannedUntilTs": 0, "lastModeList": [], "lastMentorType": 0, "lastReverse": 0},
        "scene": {"lastMate": []},
    }


def refresh(player_data, activity_id, timestamp):
    state = saved_state(player_data, ACTIVITY_TYPE, activity_id)
    training = player_data.extra_save.save_obj.setdefault(TRAINING, {})
    if activity_id not in training:
        # The upstream template already contains three-star training runs and a claimed track.
        group = player_data["activity"][ACTIVITY_TYPE]
        del group[activity_id]
        group[activity_id] = _new_state(_config(activity_id))
        state = group[activity_id]
        training[activity_id] = {}
    return state


def _open(player_data, activity_id, now):
    return (
        activity_id in ACTIVITY_IDS and side_story_can_enter(player_data)
        and side_story_rewards_open(now, activity_id)
    )


@router.post("/activity/multiplayerV3/getInfo")
@player_data_decorator
async def activity_multiplayerV3_getInfo(player_data, request: Request):
    payload = await json_payload(request)
    now = int(faketime())
    if player_data.is_opening and _open(player_data, payload["activityId"], now):
        refresh(player_data, payload["activityId"], now)
    return {}


@router.post("/activity/multiplayerV3/guideBattleStart")
@player_data_decorator
async def activity_multiplayerV3_guideBattleStart(player_data, request: Request):
    payload = await json_payload(request)
    if not player_data.is_opening:
        return {"result": 0, "battleId": "00000000-0000-0000-0000-000000000000"}
    activity_id, stage_id = payload["activityId"], payload["stageId"]
    now = int(faketime())
    if not _open(player_data, activity_id, now):
        return battle_error("Activity is unavailable")
    end = current_side_story_battle_end(activity_id)
    config = _config(activity_id)
    if end is None or now > end or stage_id not in config["mapDataDict"]:
        return battle_error("Training is unavailable")
    mode = config["mapTypeDataDict"][config["mapDataDict"][stage_id]["modeId"]]
    if mode["difficulty"] != "TRAINING" or now < config["mapModeDataDict"][mode["mode"]]["unlockTs"]:
        return battle_error("Training is unavailable")
    stages = refresh(player_data, activity_id, now)["stage"]
    required = mode["matchUnlockModeId"]
    if required:
        previous = config["mapTypeDataDict"][required]["stageIdInModeList"]
        if sum(stages[key]["star"] for _, key in previous) < mode["matchUnlockParam"]:
            return battle_error("Training is locked")
    attempt = player_data.extra_save.save_obj[TRAINING][activity_id]
    if attempt.get("stageId") != stage_id or attempt.get("end") != end or "response" in attempt:
        attempt.clear()
        attempt.update(stageId=stage_id, end=end, battleId=str(uuid4()))
        stages[stage_id]["startTimes"] += 1
    return {"result": 0, "battleId": attempt["battleId"]}


def _normal(report):
    # AddProgress sends the two display strings in order, even for an incomplete objective.
    targets = [
        {"complete": row["complete"], "progressShow": row["progress"],
         "progressValue": [float(value) for value in row["progress"]]}
        for row in report["targets"]
    ]
    return {"failTip": bool(report["fail"]), "targets": targets}


def _thresholds(config, stage):
    # The table lists goal margins, raft scores and wave counts only in the training descriptions.
    return [
        int(re.search(r"\d+", config["targetMissionDataDict"][key]["description"])[0])
        for _, key in stage["missionIdList"]
    ]


def _settle(config, attempt, record, payload):
    response = {
        "result": int(payload["giveUp"]), "mateQuit": False, "star": 0,
        "reward": {"item": [], "milestoneAdd": 0, "gainDailyReward": False},
        "sameChannel": False, "isFriend": False, "reverse": 0, "ts": int(faketime()), "newPhoto": False,
    }
    record["finishTimes"] += 1
    if payload["giveUp"]:
        return response

    stage = config["mapDataDict"][attempt["stageId"]]
    mode = config["mapTypeDataDict"][stage["modeId"]]["mode"].lower()
    report = payload[mode]
    if mode == "normal":
        result = _normal(report)
        stars = sum(row["complete"] for row in result["targets"])
    elif mode == "football":
        mine, other = report["goal"]
        score = mine - other
        stars = sum(score >= target for target in _thresholds(config, stage))
        result = {"goalMine": mine, "goalOther": other, "newGoal": score > record["exScore"]}
        record["exScore"] = max(record["exScore"], score)
    elif mode == "raft":
        score = report["score"]
        stars = sum(score >= target for target in _thresholds(config, stage))
        result = {"score": score, "newScore": score > record["exScore"]}
        record["exScore"] = max(record["exScore"], score)
    else:
        wave = report["wave"]
        thresholds = _thresholds(config, stage)
        stars = sum(wave >= target for target in thresholds)
        result = {
            "targets": [{"complete": wave >= target, "progressValue": [float(wave), float(target)]}
                        for target in thresholds],
            "damage": report["damage"], "damagePct": report["damagePct"], "bossKill": report["bossKill"],
            "newDamage": report["damage"] > record["exScore"],
        }
        record["exScore"] = max(record["exScore"], report["damage"])
    if mode in ("normal", "defence"):
        result["newStar"] = stars > record["star"]
    response[mode] = result
    response["star"] = stars
    record["star"] = max(record["star"], stars)
    return response


@router.post("/activity/multiplayerV3/guideBattleFinish")
@player_data_decorator
async def activity_multiplayerV3_guideBattleFinish(player_data, request: Request):
    payload = await json_payload(request)
    if not player_data.is_opening:
        return _legacy_finish(player_data, payload)
    activity_id = payload["activityId"]
    attempt = player_data.extra_save.save_obj.get(TRAINING, {}).get(activity_id)
    if not attempt:
        return battle_error("Battle is no longer active")
    try:
        summary = decode_battle_log(player_data, payload["data"])
    except ValueError:
        return battle_error("Invalid battle result")
    if summary.get("battleId") != attempt["battleId"]:
        return battle_error("Battle is no longer active")
    if "response" not in attempt:
        record = player_data["activity"][ACTIVITY_TYPE][activity_id]["stage"][attempt["stageId"]]
        attempt["response"] = _settle(_config(activity_id), attempt, record, payload)
    return {"data": attempt["response"].copy()}


def _legacy_finish(player_data, payload):
    log_battle_log_if_necessary(player_data, payload["data"])

    return {
        "data": {
            "result": 0,
            "mateQuit": False,
            "normal": {
                "failTip": False,
                "targets": [
                    {
                        "complete": True,
                        "progressShow": ["30", "30"],
                        "progressValue": [30, 30],
                    },
                    {
                        "complete": True,
                        "progressShow": ["5", "3"],
                        "progressValue": [5, 3],
                    },
                    {
                        "complete": True,
                        "progressShow": ["5", "5"],
                        "progressValue": [5, 5],
                    },
                ],
                "newStar": False,
            },
            "raft": {"score": 10000, "newScore": False},
            "defence": {
                "targets": [
                    {"complete": True, "progressValue": [4, 1]},
                    {"complete": True, "progressValue": [4, 2]},
                    {"complete": True, "progressValue": [4, 4]},
                ],
                "damage": 10000,
                "damagePct": 100,
                "bossKill": True,
                "newStar": False,
                "newDamage": False,
            },
            "star": 3,
            "reward": {"item": [], "milestoneAdd": 0, "gainDailyReward": False},
            "sameChannel": False,
            "isFriend": False,
            "reverse": 0,
            "ts": 1700000000,
            "newPhoto": False,
        },
    }


ENTRY = SideStoryPlay(id=ACTIVITY_TYPE, keys=ACTIVITY_IDS, refresh=refresh, router=router, coin_field=None)
