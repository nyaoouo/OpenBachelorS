"""UNIQUE_ONLY 特别签到: one claim of a few rewards, leaving out those already owned where the table says so."""
from fastapi import APIRouter, Request

from ...util.faketime import faketime
from ...util.helper import get_char_num_id
from ...util.player_data import player_data_decorator
from ..base import Activity
from ..common import dyn_row, grant, open_state, rewards_supported, saved_state


ACTIVITY_TYPE = "UNIQUE_ONLY"
# The reward types whose ownership `needStorageCheck` can be checked.
CHECKED_TYPES = {"CHAR", "FURN"}

router = APIRouter()


def _owned(player_data, reward):
    if reward["type"] == "CHAR":
        return str(get_char_num_id(reward["id"])) in player_data["troop"]["chars"]
    furniture = player_data["building"]["furniture"]
    return reward["id"] in furniture and furniture[reward["id"]]["count"] > 0


def supported(activity_id: str) -> bool:
    try:
        entries = dyn_row(activity_id)["itemList"]
        return (
            rewards_supported([entry["rewardItem"] for entry in entries])
            and all(not entry["needStorageCheck"] or entry["rewardItem"]["type"] in CHECKED_TYPES for entry in entries)
        )
    except (AttributeError, KeyError, TypeError, ValueError):
        return False


def refresh(player_data, activity_id: str, timestamp: int) -> None:
    """The client reads `reward` 0 as claimed."""
    state = saved_state(player_data, ACTIVITY_TYPE, activity_id)
    if "reward" not in state:
        state["reward"] = 1


@router.post("/activity/loginOnlyUnique/getReward")
@player_data_decorator
async def activity_loginOnlyUnique_getReward(player_data, request: Request):
    activity_id = (await request.json()).get("activityId")
    state = open_state(player_data, ACTIVITY_TYPE, supported, activity_id, int(faketime()))
    if state is None or "reward" not in state or not state["reward"]:
        return {"reward": []}
    rewards = [
        entry["rewardItem"] for entry in dyn_row(activity_id)["itemList"]
        if not entry["needStorageCheck"] or not _owned(player_data, entry["rewardItem"])
    ]
    # The page offers no claim when everything is owned, so the claim stays open for it.
    if not rewards:
        return {"reward": []}
    state["reward"] = 0
    return {"reward": grant(player_data, rewards, {})}


ENTRY = Activity(id=ACTIVITY_TYPE, supported=supported, refresh=refresh, router=router)
