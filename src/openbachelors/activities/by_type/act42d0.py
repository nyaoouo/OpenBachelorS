"""纷争演绎. The activity owns its stage rows, ratings and wave missions."""

from uuid import uuid4

from fastapi import APIRouter, Depends, Request

from ...char_build.equipment import battle_stats
from ...const.filepath import ACTIVITY_TABLE, MEDAL_TABLE
from ...content.requests import json_payload, refused, require_opening_missions
from ...medals.activity import award_opening_side_story_medal
from ...medals.activity_battle import publish_counter_progress
from ...mission.missions import grant_mission_reward
from ...push_message import message, push
from ...quest.stage import COMPLETE, FAILED, PASSED, battle_error
from ...side_story.events import current_side_story_battle_end, side_story_can_enter, side_story_rewards_open
from ...side_story.reopen import ACTIVITY_TYPES
from ...util.const_json_loader import const_json_loader
from ...util.faketime import faketime
from ...util.helper import decode_battle_log
from ...util.player_data import player_data_decorator
from ..base import SideStoryPlay
from ..common import saved_state


ACTIVITY_TYPE = "TYPE_ACT42D0"
ACTIVITY_IDS = tuple(key for key, kind in ACTIVITY_TYPES.items() if kind == ACTIVITY_TYPE)
ATTEMPT = "opening_strife_battle"
ASSISTS = "opening_strife_assists"
AREA_MEDAL = "Act42D0UnlockArea"
ASSIST_MEDAL = "Act42D0UseAssistPassStage"
CHALLENGE_MEDAL = "Act42D0FinishChallenge"
ITEM_MEDAL = "GotItemBeforeTime"
router = APIRouter(dependencies=[Depends(require_opening_missions)])


def _config(activity_id):
    return const_json_loader[ACTIVITY_TABLE]["activity"][ACTIVITY_TYPE][activity_id]


def _area(config, area_id):
    stages = {
        key: {"rating": 0} for key, stage in config["stageInfoData"] if stage["areaId"] == area_id
    }
    return {"canUseBuff": False, "stages": stages}


def refresh(player_data, activity_id, timestamp):
    state = saved_state(player_data, ACTIVITY_TYPE, activity_id)
    if "areas" not in state:
        config = _config(activity_id)
        first = min(config["areaInfoData"], key=lambda pair: pair[1]["sortId"])[0]
        # A missing area is locked. An empty challenge list looks fully cleared to the client.
        state["areas"] = {first: _area(config, first)}
        state["spStages"] = {
            key: {"missions": {
                row["missionId"]: {"target": 1, "value": 0, "state": 0}
                for _, row in stage["challengeMissionData"]
            }}
            for key, stage in config["challengeInfoData"]
        }
        state["milestone"] = 0
        state["milestoneRecv"] = []
        state["theHardestStage"] = ""
    return state


def _rules(activity_id):
    own = set(const_json_loader[ACTIVITY_TABLE]["basicInfo"][activity_id]["ungroupedMedalIds"].copy())
    rules = [
        rule for _, rule in const_json_loader[MEDAL_TABLE]["medalList"]
        if rule["medalId"] in own or rule["originMedal"] in own
    ]
    return sorted(rules, key=lambda rule: bool(rule["originMedal"]))


def _battle_medals(player_data, state, attempt, timestamp, passed):
    activity_id = attempt["sideStoryActivityId"]
    activity = const_json_loader[ACTIVITY_TABLE]["basicInfo"][activity_id]
    assists = player_data.extra_save.save_obj.setdefault(ASSISTS, {})
    if passed and attempt["usedAssist"]:
        assists[activity_id] = assists.get(activity_id, 0) + 1
    completed = sum(
        all(mission["state"] > 0 for _, mission in stage["missions"]) for _, stage in state["spStages"]
    )
    for rule in _rules(activity_id):
        template = rule["template"]
        if template == AREA_MEDAL:
            if rule["unlockParam"][1] not in state["areas"]:
                continue
        elif template in (ASSIST_MEDAL, CHALLENGE_MEDAL):
            count = assists.get(activity_id, 0) if template == ASSIST_MEDAL else completed
            target = int(rule["unlockParam"][1])
            if count < target:
                publish_counter_progress(player_data, activity, rule, timestamp, count, target)
                continue
        else:
            continue
        award_opening_side_story_medal(player_data, rule, timestamp, activity_id=activity_id, attempt=attempt)


def _start(player_data, payload, challenge):
    activity_id, stage_id = payload["actId"], payload["stageId"]
    now = int(faketime())
    if (
        activity_id not in ACTIVITY_IDS or not side_story_can_enter(player_data)
        or not side_story_rewards_open(now, activity_id)
    ):
        return battle_error("Activity is unavailable")
    end = current_side_story_battle_end(activity_id)
    if end is None or now > end:
        return battle_error("Battles have closed")
    state = refresh(player_data, activity_id, now)
    config = _config(activity_id)
    buffs = []
    if challenge:
        if stage_id not in config["challengeInfoData"]:
            return battle_error("Unknown challenge")
    else:
        if stage_id not in config["stageInfoData"]:
            return battle_error("Unknown stage")
        area_id = config["stageInfoData"][stage_id]["areaId"]
        if area_id not in state["areas"]:
            return battle_error("Area is locked")
        buffs = payload.get("buffs") or []
        if buffs and not state["areas"][area_id]["canUseBuff"]:
            return battle_error("Effects are locked")
        effects = config["effectInfoData"]
        if len(buffs) != len(set(buffs)) or any(key not in effects for key in buffs):
            return battle_error("Invalid effects")
        if sum(effects[key]["cost"] for key in buffs) > config["areaInfoData"][area_id]["costLimit"]:
            return battle_error("Effect cost exceeds area limit")

    extra = player_data.extra_save.save_obj
    previous = extra.get(ATTEMPT)
    selection = {
        "sideStoryActivityId": activity_id, "stageId": stage_id, "challenge": challenge, "buffs": buffs,
        "sideStoryBattleEnd": end, "usedAssist": payload.get("assistFriend") is not None,
    }
    if previous and "response" not in previous and all(previous[key] == value for key, value in selection.items()):
        return {"result": 0, "battleId": previous["battleId"]}
    battle_id = str(uuid4())
    extra[ATTEMPT] = {**selection, "battleId": battle_id, "stageConfigTs": now, "practice": False}
    return {"result": 0, "battleId": battle_id}


def _normal_result(state, config, attempt, passed):
    stage_id = attempt["stageId"]
    stage = config["stageInfoData"][stage_id]
    area_id = stage["areaId"]
    area = state["areas"][area_id]
    notice = None
    if not passed:
        if not area["canUseBuff"]:
            area["canUseBuff"] = True
            notice = message("act42d0CanUseBuff", {"actId": attempt["sideStoryActivityId"], "areaId": area_id})
        return 0, 0, notice

    cost = sum(config["effectInfoData"][key]["cost"] for key in attempt["buffs"])
    ratings = config["stageRatingInfoData"]
    rating = max(
        row["ratingLevel"] for _, row in ratings[stage_id]["milestoneData"] if cost <= row["costUpLimit"]
    )
    gained = 0
    for key, record in area["stages"]:
        # Clearing a harder fight also completes every rank of the easier ones in its area.
        tiers = ratings[key]["milestoneData"]
        if key == stage_id:
            target = rating
        elif config["stageInfoData"][key]["sortId"] < stage["sortId"]:
            target = max(row["ratingLevel"] for _, row in tiers)
        else:
            continue
        previous = record["rating"]
        if previous < target:
            gained += sum(row["milestoneCount"] for _, row in tiers if previous < row["ratingLevel"] <= target)
            record["rating"] = target

    areas = config["areaInfoData"]
    current = areas[area_id]
    if not cost and current["nextAreaStage"] == stage_id:
        for key, row in areas:
            if row["sortId"] == current["sortId"] + 1 and key not in state["areas"]:
                state["areas"][key] = _area(config, key)
                notice = message("act42d0UnlockNewArea", {"actId": attempt["sideStoryActivityId"], "areaId": key})

    hardest = state["theHardestStage"]
    if not hardest:
        state["theHardestStage"] = stage_id
    else:
        best = config["stageInfoData"][hardest]
        if (current["sortId"], stage["sortId"]) > (areas[best["areaId"]]["sortId"], best["sortId"]):
            state["theHardestStage"] = stage_id
    return rating, gained, notice


def _waves(summary):
    # StrifeGameMode reports success after just one wave. Only its counter proves how many finished.
    counters = battle_stats(summary).get("extraBattleInfo") or {}
    for key, count in counters.items():
        if not count or not key.endswith(",strife_finish_wave"):
            continue
        kind, finished, total, _ = key.split(",")
        if kind == "DETAILED" and finished.isdigit() and total.isdigit() and int(finished) <= int(total):
            return int(finished)
    return 0


def _challenge_result(state, config, stage_id, summary):
    waves = _waves(summary)
    gained = 0
    missions = state["spStages"][stage_id]["missions"]
    for _, row in config["challengeInfoData"][stage_id]["challengeMissionData"]:
        mission = missions[row["missionId"]]
        if row["sortId"] <= waves and not mission["state"]:
            mission["value"] = mission["target"]
            mission["state"] = 1
            gained += row["milestoneCount"]
    return waves, gained


def _finish(player_data, payload, challenge):
    activity_id = payload["actId"]
    attempt = player_data.extra_save.save_obj.get(ATTEMPT)
    if not attempt or attempt["sideStoryActivityId"] != activity_id or attempt["challenge"] != challenge:
        return battle_error("Battle is no longer active")
    try:
        summary = decode_battle_log(player_data, payload["data"])
    except ValueError:
        return battle_error("Invalid battle result")
    if summary.get("battleId") != attempt["battleId"]:
        return battle_error("Battle is no longer active")
    if "response" in attempt:
        return attempt["response"].copy()
    if summary.get("completeState") not in (FAILED, PASSED, COMPLETE):
        return battle_error("Invalid battle result")
    if "battleData" not in summary and "battleData" in payload:
        summary["battleData"] = payload["battleData"]

    now = int(faketime())
    config = _config(activity_id)
    state = refresh(player_data, activity_id, now)
    # Honor the start reservation even if the administrator changed the selected event.
    notice = None
    if challenge:
        progress, gained = _challenge_result(state, config, attempt["stageId"], summary)
        passed = progress > 0
        result = {"progress": progress}
    else:
        passed = summary["completeState"] >= PASSED
        rating, gained, notice = _normal_result(state, config, attempt, passed)
        result = {"ratingLv": rating, "buffs": attempt["buffs"]}
    state["milestone"] += gained
    _battle_medals(player_data, state, attempt, now, passed)
    result.update(
        result=0, stageId=attempt["stageId"], isNew=gained > 0, milestoneGot=gained,
        milestoneAfter=state["milestone"], finishTs=now,
    )
    attempt["response"] = result.copy()
    if notice is not None:
        push(result, notice)
    return result


@router.post("/activity/act42d0/battleStart")
@player_data_decorator
async def activity_act42d0_battleStart(player_data, request: Request):
    return _start(player_data, await json_payload(request), False)


@router.post("/activity/act42d0/battleFinish")
@player_data_decorator
async def activity_act42d0_battleFinish(player_data, request: Request):
    return _finish(player_data, await json_payload(request), False)


@router.post("/activity/act42d0/challengeStart")
@player_data_decorator
async def activity_act42d0_challengeStart(player_data, request: Request):
    return _start(player_data, await json_payload(request), True)


@router.post("/activity/act42d0/challengeFinish")
@player_data_decorator
async def activity_act42d0_challengeFinish(player_data, request: Request):
    return _finish(player_data, await json_payload(request), True)


@router.post("/activity/act42d0/recvMilestone")
@player_data_decorator
async def activity_act42d0_recvMilestone(player_data, request: Request):
    payload = await json_payload(request)
    activity_id = payload["actId"]
    now = int(faketime())
    if (
        activity_id not in ACTIVITY_IDS or not side_story_can_enter(player_data)
        or not side_story_rewards_open(now, activity_id)
    ):
        raise refused("当前活动未开放")
    state = refresh(player_data, activity_id, now)
    received = state["milestoneRecv"].copy()
    requested = set(payload["milestones"])
    items, paid = [], set()
    for _, row in _config(activity_id)["milestoneData"]:
        key = row["milestoneId"]
        if key in requested and key not in received and state["milestone"] >= row["tokenNum"]:
            grant_mission_reward(player_data, row["item"], items)
            received.append(key)
            paid.add(row["item"]["id"])
    if paid:
        state["milestoneRecv"] = received
        for rule in _rules(activity_id):
            if rule["template"] == ITEM_MEDAL and rule["unlockParam"][1] in paid:
                award_opening_side_story_medal(player_data, rule, now, activity_id=activity_id)
    return {"items": items}


ENTRY = SideStoryPlay(
    id=ACTIVITY_TYPE, keys=ACTIVITY_IDS, refresh=refresh, router=router, coin_field=None,
    medal_templates=frozenset({AREA_MEDAL, ASSIST_MEDAL, CHALLENGE_MEDAL, ITEM_MEDAL}),
)
