"""REWARD_ONLY 特别招募: choose one queue of operators, then recruit one of them once."""
import random

from fastapi import APIRouter, Request

from ...const.filepath import CHARACTER_TABLE
from ...util.const_json_loader import const_json_loader
from ...util.faketime import faketime
from ...util.player_data import player_data_decorator
from ...quest.stage import PASSED
from ...user.operator_reward import award_opening_operator
from ..base import Activity
from ..common import dyn_row, open_state, saved_state


ACTIVITY_TYPE = "REWARD_ONLY"

router = APIRouter()


def supported(activity_id: str) -> bool:
    try:
        row = dyn_row(activity_id)
        pools = row["rewardPoolDataDict"]
        return (
            type(row["constData"]["claimStartTime"]) is int and bool(pools)
            and all(
                pool["charIdList"] and all(char in const_json_loader[CHARACTER_TABLE] for char in pool["charIdList"])
                for pool in pools.values()
            )
        )
    except (AttributeError, KeyError, TypeError, ValueError):
        return False


def refresh(player_data, activity_id: str, timestamp: int) -> None:
    state = saved_state(player_data, ACTIVITY_TYPE, activity_id)
    if "choice" not in state:
        state["choice"], state["hit"] = "", ""


def _open_queue(player_data, payload, timestamp):
    """(state, table row, queue id) of a request on a queue while the operator is not yet recruited, else None."""
    activity_id, pool_id = payload.get("activityId"), payload.get("poolId")
    state = open_state(player_data, ACTIVITY_TYPE, supported, activity_id, timestamp)
    if state is None or "hit" not in state or state["hit"]:
        return None
    row = dyn_row(activity_id)
    if not isinstance(pool_id, str) or pool_id not in row["rewardPoolDataDict"]:
        return None
    return state, row, pool_id


@router.post("/activity/actRewardOnly/setChoice")
@player_data_decorator
async def activity_actRewardOnly_setChoice(player_data, request: Request):
    queue = _open_queue(player_data, await request.json(), int(faketime()))
    if queue is not None:
        state, _, pool_id = queue
        state["choice"] = pool_id
    return {}


@router.post("/activity/actRewardOnly/getReward")
@player_data_decorator
async def activity_actRewardOnly_getReward(player_data, request: Request):
    timestamp = int(faketime())
    queue = _open_queue(player_data, await request.json(), timestamp)
    if queue is None:
        return {}
    state, row, pool_id = queue
    level = row["constData"].get("unlockLevelId")
    stages = player_data["dungeon"]["stages"]
    if timestamp < row["constData"]["claimStartTime"] or (
        level and (level not in stages or stages[level]["state"] < PASSED)
    ):
        return {}
    char_id = random.choice(row["rewardPoolDataDict"][pool_id]["charIdList"])
    state["choice"], state["hit"] = pool_id, char_id
    # 本招募为【中坚获取】 (official notice), so a duplicate pays the classic token.
    return {"charGet": award_opening_operator(player_data, char_id, timestamp, classic=True)}


ENTRY = Activity(id=ACTIVITY_TYPE, supported=supported, refresh=refresh, router=router)
