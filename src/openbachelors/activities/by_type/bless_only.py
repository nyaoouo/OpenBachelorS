"""BLESS_ONLY 新春签到: daily sign-ins, and a packet of 合成玉 with an operator's blessing on each festival."""
from fastapi import APIRouter, Request

from ...util.faketime import faketime
from ...util.player_data import player_data_decorator
from ..base import Activity
from ..common import (
    CLAIMABLE, CLAIMED, dyn_row, grant, open_state, rewards_supported, saved_state, signed_days,
)


ACTIVITY_TYPE = "BLESS_ONLY"
# BlessOnlyCheckInState.DISABLE: a festival not reached yet.
LOCKED = 2

router = APIRouter()


def _days(row):
    return [row["checkInInfos"][str(index)] for index in range(len(row["checkInInfos"]))]


def _festivals(row):
    return sorted(row["festivalInfoList"], key=lambda festival: festival["order"])


def supported(activity_id: str) -> bool:
    try:
        row = dyn_row(activity_id)
        days, festivals = _days(row), _festivals(row)
        return (
            bool(days) and all(rewards_supported(entry["itemList"]) for entry in days + festivals)
            and all(
                festival["charList"] and type(festival["absoluteTime"]) is int
                and type(festival["relativeDate"]) is int for festival in festivals
            )
        )
    except (AttributeError, KeyError, TypeError, ValueError):
        return False


def refresh(player_data, activity_id: str, timestamp: int) -> None:
    """Sign one more day in, and open each packet whose date has come or whose sign-in count is reached."""
    row = dyn_row(activity_id)
    state = saved_state(player_data, ACTIVITY_TYPE, activity_id)
    if "history" not in state:
        state["history"], state["festivalHistory"], state["lastTs"] = [], [], -1
    saved = state["history"].copy()
    history = signed_days(player_data, activity_id, saved, len(row["checkInInfos"]), timestamp)
    if history != saved:
        state["history"], state["lastTs"] = history, timestamp
    old = state["festivalHistory"].copy()
    packets = []
    for index, festival in enumerate(_festivals(row)):
        packet = dict(old[index]) if index < len(old) else {"state": LOCKED, "charId": ""}
        if packet["state"] != CLAIMED:
            reached = timestamp >= festival["absoluteTime"] or len(history) >= festival["relativeDate"]
            packet["state"] = CLAIMABLE if reached else LOCKED
        packets.append(packet)
    if packets != old:
        state["festivalHistory"] = packets


@router.post("/activity/actBlessOnly/getCheckInReward")
@player_data_decorator
async def activity_actBlessOnly_getCheckInReward(player_data, request: Request):
    payload = await request.json()
    activity_id, index, festival = payload.get("activityId"), payload.get("index"), payload.get("isFestival")
    state = open_state(player_data, ACTIVITY_TYPE, supported, activity_id, int(faketime()))
    field = "festivalHistory" if festival == 1 else "history"
    history = state[field].copy() if state is not None and field in state else []
    if festival not in (0, 1) or type(index) is not int or not 0 <= index < len(history):
        return {"items": []}
    row = dyn_row(activity_id)
    if festival:
        if history[index]["state"] != CLAIMABLE:
            return {"items": []}
        entry = _festivals(row)[index]
        # The client renders the chosen operator of a claimed packet, so one is chosen at the claim.
        history[index] = {"state": CLAIMED, "charId": entry["charList"][0]}
    else:
        if history[index] != CLAIMABLE:
            return {"items": []}
        entry = _days(row)[index]
        history[index] = CLAIMED
    state[field] = history
    return {"items": grant(player_data, entry["itemList"], row.get("apSupplyOutOfDateDict") or {})}


@router.post("/activity/actBlessOnly/changeFestivalChar")
@player_data_decorator
async def activity_actBlessOnly_changeFestivalChar(player_data, request: Request):
    payload = await request.json()
    activity_id, index, char = payload.get("activityId"), payload.get("index"), payload.get("newChar")
    state = open_state(player_data, ACTIVITY_TYPE, supported, activity_id, int(faketime()))
    packets = state["festivalHistory"].copy() if state is not None and "festivalHistory" in state else []
    if type(index) is int and 0 <= index < len(packets) and packets[index]["state"] == CLAIMED:
        if char in _festivals(dyn_row(activity_id))[index]["charList"]:
            packets[index] = {"state": CLAIMED, "charId": char}
            state["festivalHistory"] = packets
    return {}


ENTRY = Activity(id=ACTIVITY_TYPE, supported=supported, refresh=refresh, router=router)
