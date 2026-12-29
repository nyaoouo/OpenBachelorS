from fastapi import APIRouter, Depends, Request

from ..activities import SIDE_STORIES
from ..content.requests import json_payload, refused, require_opening_missions
from ..mission.missions import grant_mission_reward
from ..side_story.events import (
    refresh_side_story_entry,
    replicate_reward,
    side_story_activity_type,
    side_story_can_enter,
    side_story_rewards_open,
)
from ..util.faketime import faketime
from ..util.player_data import player_data_decorator


router = APIRouter(dependencies=[Depends(require_opening_missions)])


def _claim(player_data, activity_id, milestone_ids=None):
    """Return the newly paid milestone ids and their reply, including any first-acquisition notices."""
    timestamp = int(faketime())
    play = SIDE_STORIES.get(activity_id) if isinstance(activity_id, str) else None
    if (
        play is None or play.milestones is None or not side_story_can_enter(player_data)
        or not side_story_rewards_open(timestamp, activity_id)
    ):
        raise refused("当前活动未开放")
    refresh_side_story_entry(player_data, timestamp)
    track = player_data["activity"][side_story_activity_type(activity_id)][activity_id]["milestone"]
    got, paid, response = track["got"].copy(), [], {"items": []}
    grant_item = play.milestones.grant_item
    for milestone_id, (points, rewards) in play.milestones.rows(activity_id).items():
        if milestone_id in got or track["point"] < points or (milestone_ids is not None and milestone_id not in milestone_ids):
            continue
        for reward in rewards:
            for grant in replicate_reward(player_data, activity_id, reward):
                if grant_item is not None and grant_item(player_data, activity_id, grant, response):
                    continue
                grant_mission_reward(player_data, grant, response["items"])
        paid.append(milestone_id)
    if paid:
        track["got"] = got + paid
        if play.milestones.claimed is not None:
            play.milestones.claimed(player_data, activity_id, timestamp)
    return paid, response


@router.post("/activity/rewardMilestone")
@player_data_decorator
async def activity_rewardMilestone(player_data, request: Request):
    payload = await json_payload(request)
    _, response = _claim(player_data, payload.get("activityId"), (payload.get("milestoneId"),))
    return response


@router.post("/activity/rewardAllMilestone")
@player_data_decorator
async def activity_rewardAllMilestone(player_data, request: Request):
    payload = await json_payload(request)
    paid, response = _claim(player_data, payload.get("activityId"))
    return {"milestoneList": paid, **response}
