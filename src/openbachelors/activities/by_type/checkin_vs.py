"""CHECKIN_VS 端阳正午签到: sign-ins with a sweet or salty vote on the first days, then furniture by the taste."""
import random

from fastapi import APIRouter, Request

from ...mission.missions import mission_day
from ...util.faketime import faketime
from ...util.player_data import player_data_decorator
from ..base import Activity, table_rows
from ..common import (
    COUNTED_DAYS, grant, open_state, reset_signed_day, rewards_supported, saved_state, support_probe, table_row,
)


ACTIVITY_TYPE = "CHECKIN_VS"
# CheckinVsDefine.lua: TasteChoice and VoteRewardStatus.
NONE, SWEET, SALTY = 0, 1, 2
NORMAL, ACTIVE, GOT = 0, 1, 2

router = APIRouter()


def _winner(activity_id):
    """The side that leads and wins; the official count is over all players, which one server does not have."""
    return random.Random(f"checkin-vs:{activity_id}").choice((SWEET, SALTY))


def _taste(row, sweet, salty):
    """The client's tasteType of a player's votes: SWEET, SALT or DRAW."""
    taste = next(
        vote["plTaste"] for vote in row["voteTasteList"]
        if vote["plSweetNum"] == sweet and vote["plSaltyNum"] == salty
    )
    return row["tasteInfoDict"][str(taste)]["tasteType"]


@support_probe
def supported(activity_id: str) -> bool:
    try:
        row = table_row(ACTIVITY_TYPE, activity_id)
        days, total = row["checkInDict"], row["versusTotalDays"]
        rewards = [days[str(day + 1)]["rewardList"] for day in range(len(days))]
        rewards += [[row["tasteRewardDict"][kind]["rewardItem"]] for kind in ("SWEET", "SALT")]
        for sweet in range(total + 1):
            for salty in range(total + 1 - sweet):
                if sweet or salty:
                    _taste(row, sweet, salty)
        return bool(days) and all(rewards_supported(entry) for entry in rewards)
    except StopIteration:
        return False


def refresh(player_data, activity_id: str, timestamp: int) -> None:
    """One sign-in waits on each game day until the list is done; votes are open for the first days."""
    row = table_row(ACTIVITY_TYPE, activity_id)
    state = saved_state(player_data, ACTIVITY_TYPE, activity_id)
    day = mission_day(timestamp)
    signed_today = player_data.extra_save.save_obj.get(COUNTED_DAYS, {}).get(activity_id, -1) >= day
    old = {key: state[key] for key in state.copy()}
    new = {"sweetVote": 0, "saltyVote": 0, "signedCnt": 0, "todayVoteState": NONE, "voteRewardState": NORMAL} | old
    act_day = day - mission_day(table_rows()[activity_id]["startTime"]) + 1
    new["actDay"] = act_day
    new["availSignCnt"] = int(not signed_today and new["signedCnt"] < len(row["checkInDict"]))
    new["canVote"] = bool(new["availSignCnt"]) and act_day <= row["versusTotalDays"]
    if not signed_today:
        new["todayVoteState"] = NONE
    if new["voteRewardState"] != GOT:
        voted = new["sweetVote"] or new["saltyVote"]
        new["voteRewardState"] = ACTIVE if voted and act_day > row["versusTotalDays"] else NORMAL
    new["socialState"] = _winner(activity_id)
    for key, value in new.items():
        if key not in old or old[key] != value:
            state[key] = value


@router.post("/actcheckinvs/sign")
@player_data_decorator
async def actcheckinvs_sign(player_data, request: Request):
    payload = await request.json()
    activity_id, choice = payload.get("actId"), payload.get("tasteChoice")
    timestamp = int(faketime())
    state = open_state(player_data, ACTIVITY_TYPE, supported, activity_id, timestamp)
    if state is None:
        return {"items": []}
    refresh(player_data, activity_id, timestamp)
    row = table_row(ACTIVITY_TYPE, activity_id)
    voting = state["actDay"] <= row["versusTotalDays"]
    if not state["availSignCnt"] or type(choice) is not int or choice not in ((SWEET, SALTY) if voting else (NONE,)):
        return {"items": []}
    rewards = list(row["checkInDict"][str(state["signedCnt"] + 1)]["rewardList"])
    if voting:
        # A sign-in opened by a limit reset adds no vote: the taste table has one per voting day.
        if state["sweetVote"] + state["saltyVote"] < row["versusTotalDays"]:
            field = "sweetVote" if choice == SWEET else "saltyVote"
            state[field] = state[field] + 1
        state["todayVoteState"] = choice
    elif state["voteRewardState"] == ACTIVE:
        taste = _taste(row, state["sweetVote"], state["saltyVote"])
        if taste == "DRAW":
            taste = "SWEET" if _winner(activity_id) == SWEET else "SALT"
        rewards.append(row["tasteRewardDict"][taste]["rewardItem"])
        state["voteRewardState"] = GOT
    state["signedCnt"] = state["signedCnt"] + 1
    state["availSignCnt"], state["canVote"] = 0, False
    player_data.extra_save.save_obj.setdefault(COUNTED_DAYS, {})[activity_id] = mission_day(timestamp)
    return {"items": grant(player_data, rewards, row.get("apSupplyOutOfDateDict") or {})}


ENTRY = Activity(
    id=ACTIVITY_TYPE, supported=supported, refresh=refresh, router=router, limits_reset=reset_signed_day,
)
