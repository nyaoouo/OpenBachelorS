"""CHECKIN_ONLY 签到活动: sign-in lists, some with chosen rewards (月饼) or extra sign-ins (红包)."""
from fastapi import APIRouter, Request

from ...util.faketime import faketime
from ...util.player_data import player_data_decorator
from ...side_story.events import grant_side_story_token, side_story_shop_id, side_story_token_id
from ..base import Activity, CHECK_IN_OWNERS
from ..common import (
    CLAIMABLE, CLAIMED, grant, open_state, reset_signed_day, rewards_supported, saved_state, signed_days, support_probe,
    table_row,
)


ACTIVITY_TYPE = "CHECKIN_ONLY"
# The dynOpt of an extra sign-in (Act33SignRedpackDetailView), and the status of one not reached yet.
EXTRA_CLAIM, EXTRA_LOCKED = "ex", 2

router = APIRouter()


def _days(row):
    return [row["checkInList"][str(index)] for index in range(len(row["checkInList"]))]


def _choice_days(dynamic):
    return {question["showDay"] for question in dynamic["dynCheckInDict"].values()}


@support_probe
def supported(activity_id: str) -> bool:
    """A sign-in list; a chosen reward needs a list for every option, a chosen day a reward to choose."""
    try:
        row = table_row(ACTIVITY_TYPE, activity_id)
        days, dynamic = _days(row), row.get("dynCheckInData")
        rewards = [day["itemList"] for day in days if not day.get("isDynItem")]
        chosen = {index for index, day in enumerate(days) if day.get("isDynItem")}
        if dynamic:
            options = dynamic["dynItemDict"]
            rewards += options.values()
            if dynamic["initOption"] not in dynamic["dynCheckInDict"] or not chosen <= _choice_days(dynamic):
                return False
            if any(
                question["showDay"] in chosen and not set(question["optionList"]) <= options.keys()
                for question in dynamic["dynCheckInDict"].values()
            ):
                return False
        elif chosen:
            return False
        for extra in row.get("extraCheckinList") or []:
            if type(extra["absolutData"]) is not int or type(extra["relativeData"]) is not int:
                return False
            rewards.append(extra["itemList"])
        if owner := CHECK_IN_OWNERS.get(activity_id):
            token = side_story_token_id(owner)
            return bool(days and token and side_story_shop_id(owner)) and all(
                entry and all(
                    item["type"] == "ACTIVITY_ITEM" and item["id"] == token and item["count"] > 0
                    for item in entry
                )
                for entry in rewards
            )
        return bool(days) and all(rewards_supported(entry) for entry in rewards)
    except IndexError:
        return False


def refresh(player_data, activity_id: str, timestamp: int) -> None:
    """Sign one more day in on the first visit of each game day, and unlock the extra sign-ins reached."""
    row = table_row(ACTIVITY_TYPE, activity_id)
    state = saved_state(player_data, ACTIVITY_TYPE, activity_id)
    if "history" not in state:
        state["history"], state["dynOpt"], state["extraHistory"] = [], [], []
    # The client finds the question of the day by the last option, so the chain starts at the initial one.
    if row.get("dynCheckInData") and not state["dynOpt"].copy():
        state["dynOpt"] = [row["dynCheckInData"]["initOption"]]
    saved = state["history"].copy()
    history = signed_days(player_data, activity_id, saved, len(row["checkInList"]), timestamp)
    if history != saved:
        state["history"] = history
    if extras := row.get("extraCheckinList"):
        old = state["extraHistory"].copy()
        new = [
            CLAIMED if index < len(old) and old[index] == CLAIMED
            else CLAIMABLE if timestamp >= extra["absolutData"] or len(history) >= extra["relativeData"]
            else EXTRA_LOCKED
            for index, extra in enumerate(extras)
        ]
        if new != old:
            state["extraHistory"] = new


def _claim(state, row, index, option):
    """Mark one sign-in claimed and return its reward list, None when it cannot be claimed."""
    field = "extraHistory" if option == EXTRA_CLAIM else "history"
    history = state[field].copy() if field in state else []
    if type(index) is not int or not 0 <= index < len(history) or history[index] != CLAIMABLE:
        return None
    if option == EXTRA_CLAIM:
        rewards = row["extraCheckinList"][index]["itemList"]
    else:
        day, dynamic = _days(row)[index], row.get("dynCheckInData")
        rewards = day["itemList"]
        if dynamic and index in _choice_days(dynamic):
            chosen, questions = state["dynOpt"].copy(), dynamic["dynCheckInDict"]
            question = questions.get(chosen[-1]) if chosen else None
            if question is None or question["showDay"] != index or option not in question["optionList"]:
                return None
            state["dynOpt"] = chosen + [option]
            if day.get("isDynItem"):
                rewards = dynamic["dynItemDict"][option]
    history[index] = CLAIMED
    state[field] = history
    return rewards


@router.post("/activity/getActivityCheckInReward")
@player_data_decorator
async def activity_getActivityCheckInReward(player_data, request: Request):
    payload = await request.json()
    activity_id = payload.get("activityId")
    state = open_state(player_data, ACTIVITY_TYPE, supported, activity_id, int(faketime()))
    if state is None:
        return {"items": []}
    row = table_row(ACTIVITY_TYPE, activity_id)
    rewards = _claim(state, row, payload.get("index"), payload.get("dynOpt"))
    if rewards is None:
        return {"items": []}
    if owner := CHECK_IN_OWNERS.get(activity_id):
        for item in rewards:
            grant_side_story_token(player_data, item["id"], item["count"], owner)
        return {"items": rewards}
    return {"items": grant(player_data, rewards, row.get("apSupplyOutOfDateDict") or {})}


ENTRY = Activity(
    id=ACTIVITY_TYPE, supported=supported, refresh=refresh, router=router, limits_reset=reset_signed_day,
)
