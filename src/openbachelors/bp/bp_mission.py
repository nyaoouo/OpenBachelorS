from fastapi import APIRouter, Depends, HTTPException, Request

from ..const.filepath import ACTIVITY_TABLE
from ..util.const_json_loader import const_json_loader
from ..util.faketime import faketime
from ..util.opening_mission import (
    MISSION_PERIODS,
    claim_opening_main_missions,
    claim_opening_mainline_outfit_group,
    claim_opening_missions,
    claim_opening_side_story_missions,
    exchange_opening_mission_rewards,
    grant_mission_reward,
    refresh_opening_missions,
)
from ..util.opening_side_story import (
    MOON_ACTIVITY_ID,
    MOON_REWARD_AVAILABLE,
    MOON_REWARD_CLAIMED,
    MOON_SPREAD_AVAILABLE,
    MOON_SPREAD_COMPLETE,
    grant_side_story_token,
    live_side_stories,
    moon_activity_data,
    moon_spread_cards,
    refresh_moon_activity,
    refresh_side_story_entry,
    side_story_can_enter,
    side_story_rewards_open,
)
from ..util.opening_terra_meal import claim_terra_meal_handbook
from ..util.player_data import is_opening_mode, player_data_decorator


def require_opening_missions():
    if not is_opening_mode():
        raise HTTPException(status_code=404, detail="Not Found")


router = APIRouter(dependencies=[Depends(require_opening_missions)])


def _current_dream_state(player_data, activity_id, timestamp):
    if activity_id != "act45side" or not side_story_can_enter(player_data) or not side_story_rewards_open(timestamp, activity_id):
        return None
    refresh_side_story_entry(player_data, timestamp)
    return player_data["activity"]["TYPE_ACT45SIDE"][activity_id]


@router.post("/activity/act45side/confirmChar")
@player_data_decorator
async def activity_confirm_dream_characters(player_data, request: Request):
    payload = await request.json()
    state = _current_dream_state(player_data, payload.get("activityId"), int(faketime()))
    if state is None or not state["platformUnlock"]:
        return {"result": 1}
    for char_id, value in state["charState"]:
        if value == 1:
            state["charState"][char_id] = 2
    return {"result": 0}


@router.post("/activity/act45side/confirmMail")
@player_data_decorator
async def activity_confirm_dream_mail(player_data, request: Request):
    payload = await request.json()
    activity_id = payload.get("activityId")
    timestamp = int(faketime())
    state = _current_dream_state(player_data, activity_id, timestamp)
    if state is None:
        return {"result": 1, "rewards": []}
    data = const_json_loader[ACTIVITY_TABLE]["activity"]["TYPE_ACT45SIDE"][activity_id]
    rewards = []
    for _, mail in data["mailData"]:
        if state["mailState"][mail["mailId"]] == 1:
            for _, item in mail["rewards"]:
                if item["type"] == "ACTIVITY_ITEM":
                    if grant_side_story_token(player_data, item["id"], item["count"]):
                        rewards.append(item.copy())
                else:
                    grant_mission_reward(player_data, item, rewards)
            state["mailState"][mail["mailId"]] = 2
    return {"result": 0, "rewards": rewards}


def _current_moon_state(player_data, activity_id):
    timestamp = int(faketime())
    if activity_id == MOON_ACTIVITY_ID and side_story_can_enter(player_data) and side_story_rewards_open(timestamp, activity_id):
        refresh_side_story_entry(player_data, timestamp)
        return player_data["activity"]["TYPE_ACT54SIDE"][activity_id]


@router.post("/activity/act54side/reading")
@player_data_decorator
async def activity_moon_reading(player_data, request: Request):
    payload = await request.json()
    state = _current_moon_state(player_data, payload.get("activityId"))
    spread_id = payload.get("spreadId")
    if state is None or not isinstance(spread_id, str):
        return {"result": 1, "rewards": []}
    config = moon_activity_data()
    if spread_id not in config["spreads"]:
        return {"result": 1, "rewards": []}
    record = state["spreads"][spread_id]
    spread = config["spreads"][spread_id]
    first = record["state"] == MOON_SPREAD_AVAILABLE
    repeat = record["state"] == MOON_SPREAD_COMPLETE and spread["availTimesDivination"] == -1
    if not (first or repeat):
        return {"result": 1, "rewards": []}

    count = len(spread["spreadInfoList"])
    cards = moon_spread_cards(state, count) if repeat else record["cards"]
    if len(cards) != count:
        return {"result": 1, "rewards": []}
    if repeat:
        record["cards"] = cards
    record["state"] = MOON_SPREAD_COMPLETE
    refresh_moon_activity(player_data, state)

    rewards = []
    if first:
        for _, reward in spread["rewards"]:
            grant_mission_reward(player_data, reward, rewards)
    return {"result": 0, "rewards": rewards}


@router.post("/activity/act54side/getFinalReward")
@player_data_decorator
async def activity_moon_final_reward(player_data, request: Request):
    payload = await request.json()
    state = _current_moon_state(player_data, payload.get("activityId"))
    if state is None or state["rewardState"] != MOON_REWARD_AVAILABLE:
        return {"result": 1, "rewards": []}
    rewards = []
    grant_mission_reward(player_data, moon_activity_data()["constData"]["finalReward"], rewards)
    state["rewardState"] = MOON_REWARD_CLAIMED
    return {"result": 0, "rewards": rewards}


@router.post("/act36side/confirmDexNavReward")
@player_data_decorator
async def activity_terra_meal_claim_handbook(player_data, request: Request):
    payload = await request.json()
    activity_id = payload.get("actId") if isinstance(payload, dict) else None
    return {"reward": claim_terra_meal_handbook(player_data, activity_id, int(faketime()))}


@router.post("/activity/confirmActivityMission")
@player_data_decorator
async def activity_confirmActivityMission(player_data, request: Request):
    payload = await request.json()
    return {"items": claim_opening_side_story_missions(player_data, payload.get("activityId"), [payload.get("missionId")])}


@router.post("/activity/confirmActivityMissionList")
@player_data_decorator
async def activity_confirmActivityMissionList(player_data, request: Request):
    payload = await request.json()
    mission_ids = payload.get("missionIds")
    if not isinstance(mission_ids, list):
        return {"items": []}
    return {"items": claim_opening_side_story_missions(player_data, payload.get("activityId"), mission_ids)}


@router.post("/mission/confirmMultiGroupMissionList")
@player_data_decorator
async def mission_confirmMultiGroupMissionList(player_data, request: Request):
    payload = await request.json()
    mission_ids = payload.get("missionIds") if isinstance(payload, dict) else None
    if not isinstance(mission_ids, list):
        return {"items": []}
    items = []
    for activity_id in live_side_stories(int(faketime())):
        items.extend(claim_opening_side_story_missions(player_data, activity_id, mission_ids))
    return {"items": items}


@router.post("/mission/confirmMission")
@player_data_decorator
async def mission_confirmMission(player_data, request: Request):
    payload = await request.json()
    items = claim_opening_missions(player_data, [payload["missionId"]])
    return {"result": 0, "items": items}


@router.post("/mission/confirmMissionList")
@player_data_decorator
async def mission_confirmMissionList(player_data, request: Request):
    payload = await request.json()
    mission_ids = next(
        (
            payload[key] for key in ("missionIds", "missionIdList", "missions")
            if key in payload
        ),
        [payload["missionId"]] if "missionId" in payload else [],
    )
    items = claim_opening_missions(player_data, mission_ids)
    return {"result": 0, "items": items}


@router.post("/mission/confirmMissionGroup")
@player_data_decorator
async def mission_confirmMissionGroup(player_data, request: Request):
    group_id = (await request.json())["missionGroupId"]
    return {"items": claim_opening_mainline_outfit_group(player_data, group_id)}


@router.post("/mission/autoConfirmMissions")
@player_data_decorator
async def mission_autoConfirmMissions(player_data, request: Request):
    payload = await request.json()
    kind = payload.get("type", "MAIN")
    if kind == "MAIN":
        return {"result": 0, "items": claim_opening_main_missions(player_data)}
    refresh_opening_missions(player_data)
    missions = player_data["mission"]["missions"]
    ids = [mission_id for mission_id, _ in missions[kind]] if kind in missions else []
    items = claim_opening_missions(player_data, ids)
    if kind in MISSION_PERIODS:
        items.extend(exchange_opening_mission_rewards(player_data, kind, []))
    return {"result": 0, "items": items}


@router.post("/mission/exchangeMissionRewards")
@player_data_decorator
async def mission_exchangeMissionRewards(player_data, request: Request):
    payload = await request.json()
    wanted = list(payload.get("rewardIds", [])) + list(payload.get("indexList", []))
    wanted.extend(
        payload[key] for key in ("targetRewardsId", "rewardId", "index") if key in payload
    )
    kind = payload.get("type")
    if kind is None:
        kind = "WEEKLY" if any(
            isinstance(reward, str) and reward.startswith("reward_weekly_")
            for reward in wanted
        ) else "DAILY"
    items = exchange_opening_mission_rewards(player_data, kind, wanted)
    return {"result": 0, "items": items}
