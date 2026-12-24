from fastapi import APIRouter, Request

from ..const.filepath import ACTIVITY_TABLE
from ..util.const_json_loader import const_json_loader
from ..util.faketime import faketime
from ..util.player_data import player_data_decorator
from .base import Activity
from .common import grant, open_state, rewards_supported, saved_state


ACTIVITY_TYPE = "SWITCH_ONLY"
# SwitchOnlyPlayerRewardStatus in the client's SwitchOnlyDefine.lua.
AVAILABLE, GOT = 1, 2
ROW_KEYS = {"constData", "rewards", "rewardShowDatas", "sortIdDict", "apSupplyOutOfDateDict"}

router = APIRouter()


def _row(activity_id):
    return const_json_loader[ACTIVITY_TABLE]["activity"][ACTIVITY_TYPE][activity_id].copy()


def supported(activity_id: str) -> bool:
    """Tiers the page shows, with no field beyond the known ones that could hold an unlock condition."""
    try:
        row = _row(activity_id)
        rewards = row["rewards"]
        return (
            not any(value for key, value in row.items() if key not in ROW_KEYS)
            and bool(rewards) and rewards.keys() == row["rewardShowDatas"].keys()
            and all(rewards_supported(tier) for tier in rewards.values())
        )
    except (AttributeError, KeyError, TypeError, ValueError):
        return False


def refresh(player_data, activity_id: str, timestamp: int) -> None:
    """Unlock every tier; the official unlock is a platform-wide view count this server does not have."""
    state = saved_state(player_data, ACTIVITY_TYPE, activity_id)
    saved = state["rewards"].copy() if "rewards" in state else {}
    unlocked = saved | {tier: max(saved.get(tier, AVAILABLE), AVAILABLE) for tier in _row(activity_id)["rewards"]}
    if unlocked != saved:
        state["rewards"] = unlocked


@router.post("/activity/getSwitchOnlyReward")
@player_data_decorator
async def activity_getSwitchOnlyReward(player_data, request: Request):
    payload = await request.json()
    activity_id, tier = payload.get("activityId"), payload.get("reward")
    state = open_state(player_data, ACTIVITY_TYPE, supported, activity_id, int(faketime()))
    claimed = state["rewards"].copy() if state is not None and "rewards" in state else {}
    if not isinstance(tier, str) or claimed.get(tier) != AVAILABLE:
        return {"items": []}
    row = _row(activity_id)
    if tier not in row["rewards"]:
        return {"items": []}
    claimed[tier] = GOT
    state["rewards"] = claimed
    return {"items": grant(player_data, row["rewards"][tier], row.get("apSupplyOutOfDateDict") or {})}


ACTIVITY = Activity(types=(ACTIVITY_TYPE,), supported=supported, refresh=refresh, router=router)
