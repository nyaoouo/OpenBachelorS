"""CHECKIN_ACCESS 专享月卡: the same reward once each game day, up to a number of days; missed days are lost."""
from fastapi import APIRouter, Request

from ...mission.missions import mission_day
from ...util.faketime import faketime
from ...util.player_data import player_data_decorator
from ..base import Activity
from ..common import COUNTED_DAYS, dyn_row, grant, open_state, rewards_supported, saved_state


ACTIVITY_TYPE = "CHECKIN_ACCESS"

router = APIRouter()


def supported(activity_id: str) -> bool:
    try:
        row = dyn_row(activity_id)
        return type(row["constData"]["dayCount"]) is int and rewards_supported(row["rewardItemPerDay"])
    except (AttributeError, KeyError, TypeError, ValueError):
        return False


def refresh(player_data, activity_id: str, timestamp: int) -> None:
    """`currentStatus` 1 while today's reward waits."""
    state = saved_state(player_data, ACTIVITY_TYPE, activity_id)
    count = state["rewardsCount"] if "rewardsCount" in state else 0
    claimed = player_data.extra_save.save_obj.get(COUNTED_DAYS, {}).get(activity_id, -1)
    status = int(count < dyn_row(activity_id)["constData"]["dayCount"] and mission_day(timestamp) > claimed)
    if "currentStatus" not in state or state["currentStatus"] != status:
        state["rewardsCount"], state["currentStatus"] = count, status


@router.post("/activity/actCheckinAccess/getCheckInReward")
@player_data_decorator
async def activity_actCheckinAccess_getCheckInReward(player_data, request: Request):
    activity_id = (await request.json()).get("activityId")
    timestamp = int(faketime())
    state = open_state(player_data, ACTIVITY_TYPE, supported, activity_id, timestamp)
    if state is None:
        return {"items": []}
    refresh(player_data, activity_id, timestamp)
    if state["currentStatus"] != 1:
        return {"items": []}
    player_data.extra_save.save_obj.setdefault(COUNTED_DAYS, {})[activity_id] = mission_day(timestamp)
    state["rewardsCount"] = state["rewardsCount"] + 1
    state["currentStatus"] = 0
    row = dyn_row(activity_id)
    return {"items": grant(player_data, row["rewardItemPerDay"], row.get("apSupplyOutOfDateDict") or {})}


ENTRY = Activity(id=ACTIVITY_TYPE, supported=supported, refresh=refresh, router=router)
