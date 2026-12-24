from fastapi import APIRouter, Request

from ..const.filepath import ACTIVITY_TABLE
from ..util.const_json_loader import const_json_loader
from ..util.faketime import faketime
from ..util.opening_mission import opening_mission_day
from ..util.player_data import player_data_decorator
from .base import Activity
from .common import grant, open_state, rewards_supported, saved_state


ACTIVITY_TYPE = "CHECKIN_ONLY"
COUNTED_DAYS = "opening_activity_checkin_day"
# The client's history holds one entry per signed day.
CLAIMED, CLAIMABLE = 0, 1

router = APIRouter()


def _row(activity_id):
    return const_json_loader[ACTIVITY_TABLE]["activity"][ACTIVITY_TYPE][activity_id].copy()


def _days(row):
    return [row["checkInList"][str(index)]["itemList"] for index in range(len(row["checkInList"]))]


def supported(activity_id: str) -> bool:
    """A plain sign-in list; chosen rewards and extra sign-ins are not handled."""
    try:
        row = _row(activity_id)
        if row.get("dynCheckInData") or row.get("extraCheckinList"):
            return False
        days = _days(row)
        return bool(days) and all(rewards_supported(rewards) for rewards in days)
    except (AttributeError, KeyError, TypeError, ValueError):
        return False


def refresh(player_data, activity_id: str, timestamp: int) -> None:
    """Sign one more day in on the first visit of each game day; a skipped day costs no reward."""
    state = saved_state(player_data, ACTIVITY_TYPE, activity_id)
    if "history" not in state:
        state["history"], state["dynOpt"], state["extraHistory"] = [], [], []
    history = state["history"].copy()
    counted = player_data.extra_save.save_obj.setdefault(COUNTED_DAYS, {})
    day = opening_mission_day(timestamp)
    if len(history) < len(_days(_row(activity_id))) and (not history or day > counted.get(activity_id, -1)):
        state["history"] = history + [CLAIMABLE]
        counted[activity_id] = day


@router.post("/activity/getActivityCheckInReward")
@player_data_decorator
async def activity_getActivityCheckInReward(player_data, request: Request):
    payload = await request.json()
    activity_id, index = payload.get("activityId"), payload.get("index")
    state = open_state(player_data, ACTIVITY_TYPE, supported, activity_id, int(faketime()))
    history = state["history"].copy() if state is not None and "history" in state else []
    if type(index) is not int or not 0 <= index < len(history) or history[index] != CLAIMABLE:
        return {"items": []}
    history[index] = CLAIMED
    state["history"] = history
    row = _row(activity_id)
    return {"items": grant(player_data, _days(row)[index], row.get("apSupplyOutOfDateDict") or {})}


ACTIVITY = Activity(types=(ACTIVITY_TYPE,), supported=supported, refresh=refresh, router=router)
