from fastapi import APIRouter, Depends, Request

from ..activities import claim_activity_missions, refresh_activity_missions
from ..content.requests import require_opening_missions
from ..util.faketime import faketime
from ..mission.missions import (
    MISSION_PERIODS,
    claim_opening_main_missions,
    claim_opening_mainline_outfit_group,
    claim_opening_missions,
    claim_opening_side_story_missions,
    exchange_opening_mission_rewards,
    refresh_opening_missions,
)
from ..side_story.events import live_side_stories
from ..util.player_data import player_data_decorator


router = APIRouter(dependencies=[Depends(require_opening_missions)])


def _claim_activity(player_data, activity_id, mission_ids):
    response = {}
    items = claim_opening_side_story_missions(player_data, activity_id, mission_ids, response=response)
    items.extend(claim_activity_missions(player_data, mission_ids, activity_id))
    response["items"] = items
    return response


@router.post("/activity/confirmActivityMission")
@player_data_decorator
async def activity_confirmActivityMission(player_data, request: Request):
    payload = await request.json()
    return _claim_activity(player_data, payload.get("activityId"), [payload.get("missionId")])


@router.post("/activity/confirmActivityMissionList")
@player_data_decorator
async def activity_confirmActivityMissionList(player_data, request: Request):
    payload = await request.json()
    mission_ids = payload.get("missionIds")
    if not isinstance(mission_ids, list):
        return {"items": []}
    return _claim_activity(player_data, payload.get("activityId"), mission_ids)


@router.post("/mission/confirmMultiGroupMissionList")
@player_data_decorator
async def mission_confirmMultiGroupMissionList(player_data, request: Request):
    payload = await request.json()
    mission_ids = payload.get("missionIds") if isinstance(payload, dict) else None
    if not isinstance(mission_ids, list):
        return {"items": []}
    response = {"items": []}
    items = response["items"]
    for activity_id in live_side_stories(int(faketime())):
        items.extend(claim_opening_side_story_missions(player_data, activity_id, mission_ids, response=response))
    items.extend(claim_activity_missions(player_data, mission_ids))
    return response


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
        refresh_activity_missions(player_data, int(faketime()))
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
    refresh_activity_missions(player_data, int(faketime()))
    return {"result": 0, "items": items}
