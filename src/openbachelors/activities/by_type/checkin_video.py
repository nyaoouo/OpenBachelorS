"""CHECKIN_VIDEO 限时登录活动: a sign-in list whose days show a video or a picture."""
from fastapi import APIRouter, Request

from ...util.faketime import faketime
from ...util.player_data import player_data_decorator
from ..base import Activity
from ..common import (
    CLAIMABLE, CLAIMED, dyn_row, grant, open_state, rewards_supported, saved_state, signed_days,
)


ACTIVITY_TYPE = "CHECKIN_VIDEO"

router = APIRouter()


def _days(row):
    return [row["checkInList"][str(index)]["itemList"] for index in range(len(row["checkInList"]))]


def supported(activity_id: str) -> bool:
    try:
        days = _days(dyn_row(activity_id))
        return bool(days) and all(rewards_supported(rewards) for rewards in days)
    except (AttributeError, KeyError, TypeError, ValueError):
        return False


def refresh(player_data, activity_id: str, timestamp: int) -> None:
    state = saved_state(player_data, ACTIVITY_TYPE, activity_id)
    saved = state["history"].copy() if "history" in state else []
    total = len(dyn_row(activity_id)["checkInList"])
    history = signed_days(player_data, activity_id, saved, total, timestamp)
    if history != saved:
        state["history"] = history


@router.post("/activity/getActivityCheckInVideoReward")
@player_data_decorator
async def activity_getActivityCheckInVideoReward(player_data, request: Request):
    payload = await request.json()
    activity_id, index = payload.get("activityId"), payload.get("index")
    state = open_state(player_data, ACTIVITY_TYPE, supported, activity_id, int(faketime()))
    history = state["history"].copy() if state is not None and "history" in state else []
    # The client opens the video of the day by the index in the reply.
    if type(index) is not int or not 0 <= index < len(history) or history[index] != CLAIMABLE:
        return {"items": [], "index": index if type(index) is int else 0}
    history[index] = CLAIMED
    state["history"] = history
    row = dyn_row(activity_id)
    return {"items": grant(player_data, _days(row)[index], row.get("apSupplyOutOfDateDict") or {}), "index": index}


ENTRY = Activity(id=ACTIVITY_TYPE, supported=supported, refresh=refresh, router=router)
