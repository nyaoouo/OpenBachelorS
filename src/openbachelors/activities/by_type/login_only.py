"""LOGIN_ONLY 登录领取奖励: one reward list for logging in while the page is open."""
from fastapi import APIRouter, Request

from ...util.faketime import faketime
from ...util.player_data import player_data_decorator
from ..base import Activity
from ..common import grant, open_state, rewards_supported, saved_state, table_row


ACTIVITY_TYPE = "LOGIN_ONLY"

router = APIRouter()


def supported(activity_id: str) -> bool:
    try:
        return rewards_supported(table_row(ACTIVITY_TYPE, activity_id)["itemList"])
    except (AttributeError, KeyError, TypeError, ValueError):
        return False


def refresh(player_data, activity_id: str, timestamp: int) -> None:
    """The reward is there to claim from the first visit; the client reads `reward` 0 as claimed."""
    state = saved_state(player_data, ACTIVITY_TYPE, activity_id)
    if "reward" not in state:
        state["reward"] = 1


@router.post("/activity/loginOnly/getReward")
@player_data_decorator
async def activity_loginOnly_getReward(player_data, request: Request):
    activity_id = (await request.json()).get("activityId")
    state = open_state(player_data, ACTIVITY_TYPE, supported, activity_id, int(faketime()))
    if state is None or "reward" not in state or not state["reward"]:
        return {"reward": []}
    state["reward"] = 0
    row = table_row(ACTIVITY_TYPE, activity_id)
    return {"reward": grant(player_data, row["itemList"], row.get("apSupplyOutOfDateDict") or {})}


ENTRY = Activity(id=ACTIVITY_TYPE, supported=supported, refresh=refresh, router=router)
