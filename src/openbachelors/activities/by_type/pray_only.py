"""PRAY_ONLY 幸运墙: each game day the player opens tokens on a wall and keeps the largest amount of 合成玉."""
import random

from fastapi import APIRouter, Request

from ...limit_reset import set_back
from ...mission.missions import DAY_SECONDS, mission_day
from ...util.const_json_loader import const_json_loader
from ...util.faketime import faketime
from ...util.player_data import player_data_decorator
from ..base import Activity
from ..common import dyn_row, grant, open_state, saved_state, support_probe


ACTIVITY_TYPE = "PRAY_ONLY"
PRAY_RULES = "data/opening_pray_only.json"

router = APIRouter()


@support_probe
def supported(activity_id: str) -> bool:
    rules = const_json_loader[PRAY_RULES]
    slots = dyn_row(activity_id)["slotCount"]
    return type(slots) is int and slots >= rules["dailyPicks"] + rules["bonusPicks"]


def refresh(player_data, activity_id: str, timestamp: int) -> None:
    """Clear the wall on a new game day; extra picks count only on the day right after the draw that gave them."""
    state = saved_state(player_data, ACTIVITY_TYPE, activity_id)
    day = mission_day(timestamp)
    last = state["lastTs"] if "lastTs" in state else -1
    if last >= 0 and mission_day(last) >= day:
        return
    extra = state["extraCount"] if "extraCount" in state else 0
    picks = const_json_loader[PRAY_RULES]["dailyPicks"]
    if last >= 0 and day - mission_day(last) == 1:
        picks += extra
    if "praying" not in state or state["praying"] or state["prayDaily"] != picks:
        state["lastTs"], state["extraCount"], state["prayDaily"] = last, extra, picks
        state["praying"], state["prayMaxIndex"], state["prayArray"] = False, -1, []


def reset_wall(player_data, activity_id: str, timestamp: int) -> None:
    """Move today's draw to before 04:00, so the wall is cleared as on the next day."""
    state = saved_state(player_data, ACTIVITY_TYPE, activity_id)
    set_back(state, "lastTs", mission_day(timestamp) * DAY_SECONDS - 4 * 3600)


@router.post("/activity/prayOnly/getReward")
@player_data_decorator
async def activity_prayOnly_getReward(player_data, request: Request):
    payload = await request.json()
    activity_id, picks = payload.get("activityId"), payload.get("prayArray")
    timestamp = int(faketime())
    state = open_state(player_data, ACTIVITY_TYPE, supported, activity_id, timestamp)
    if state is None:
        return {"rewards": []}
    refresh(player_data, activity_id, timestamp)
    slots = dyn_row(activity_id)["slotCount"]
    if (
        state["praying"] or not isinstance(picks, list) or len(picks) != state["prayDaily"]
        or any(type(slot) is not int or not 0 <= slot < slots for slot in picks) or len(set(picks)) != len(picks)
    ):
        return {"rewards": []}
    rules = const_json_loader[PRAY_RULES].copy()
    amounts, weights = zip(*rules["tiers"])
    drawn = random.choices(amounts, weights, k=len(picks))
    best = max(range(len(picks)), key=drawn.__getitem__)
    state["prayArray"] = [{"index": slot, "count": count} for slot, count in zip(picks, drawn)]
    state["prayMaxIndex"], state["praying"], state["lastTs"] = picks[best], True, timestamp
    state["extraCount"] = rules["bonusPicks"] if drawn[best] < rules["bonusBelow"] else 0
    return {"rewards": grant(player_data, [{"type": "DIAMOND_SHD", "id": "4003", "count": drawn[best]}], {})}


ENTRY = Activity(id=ACTIVITY_TYPE, supported=supported, refresh=refresh, router=router, limits_reset=reset_wall)
