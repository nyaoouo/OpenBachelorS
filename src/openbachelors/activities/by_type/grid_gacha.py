"""GRID_GACHA 兔子谷矿区: one beacon per game day and a final-day guarantee."""
import random

from fastapi import APIRouter, HTTPException, Request

from ...limit_reset import set_back
from ...mission.missions import mission_day
from ...util.const_json_loader import const_json_loader
from ...util.faketime import faketime
from ...util.player_data import player_data_decorator
from ..base import Activity, table_rows
from ..common import dyn_row, grant, open_state, saved_state, support_probe


ACTIVITY_TYPE = "GRID_GACHA"
RULES = "data/opening_grid_gacha.json"
CALENDAR = "opening_grid_gacha"
CELLS = range(100)
NORMAL, CRITICAL, GRAND = 0, 1, 2
router = APIRouter()


@support_probe
def supported(activity_id: str) -> bool:
    row = dyn_row(activity_id)
    return activity_id in const_json_loader[RULES] and all(row[key] for key in ("rule", "name1", "name2", "name3"))


def _position(cell):
    return [cell // 10, cell % 10]


def _today(player_data, activity_id, timestamp):
    row = table_rows()[activity_id]
    day = mission_day(timestamp)
    start, end = mission_day(row["startTime"]), mission_day(row["endTime"])
    calendars = player_data.extra_save.save_obj.setdefault(CALENDAR, {})
    first = start if timestamp <= row["endTime"] else day
    calendar = calendars.setdefault(activity_id, {"first": first, "day": first - 1, "hit": False})
    today = max(day, calendar["day"])
    last = calendar["first"] + end - start
    if today > last:
        # The original dialog indexes both lines for any nonempty position. Expire its entry instead.
        calendar["day"] = last + 1
        activities = player_data["activity"]
        if ACTIVITY_TYPE in activities and activity_id in activities[ACTIVITY_TYPE]:
            del activities[ACTIVITY_TYPE][activity_id]
        return None

    state = saved_state(player_data, ACTIVITY_TYPE, activity_id)
    if today > calendar["day"]:
        if "grandPositions" not in state:
            initial = const_json_loader[RULES][activity_id]["initialVeins"]
            state["grandPositions"] = [_position(cell) for cell in random.sample(CELLS, initial)]
        elif state["openedType"] == GRAND and len(state["grandPositions"]) > 1:
            # The same-day result screen needs its hit to remain marked.
            positions = state["grandPositions"].copy()
            positions.remove(state["openedPosition"].copy())
            state["grandPositions"] = positions
        calendar["day"] = today
        state["firstDay"], state["lastDay"] = today == calendar["first"], today == last
        state["openedPosition"], state["openedType"], state["rewardCount"] = [], -1, 0
    return calendar


def refresh(player_data, activity_id: str, timestamp: int) -> None:
    _today(player_data, activity_id, timestamp)


def reset_beacon(player_data, activity_id: str, timestamp: int) -> None:
    calendar = player_data.extra_save.save_obj.get(CALENDAR, {}).get(activity_id, {})
    set_back(calendar, "day", mission_day(timestamp))


@router.post("/activity/gridGacha/gacha")
@player_data_decorator
async def activity_gridGacha_gacha(player_data, request: Request):
    activity_id = (await request.json()).get("activityId")
    timestamp = int(faketime())
    state = open_state(player_data, ACTIVITY_TYPE, supported, activity_id, timestamp)
    if state is None:
        raise HTTPException(400, "Activity unavailable")
    calendar = _today(player_data, activity_id, timestamp)
    if calendar is None or calendar["day"] != mission_day(timestamp) or len(state["openedPosition"]):
        raise HTTPException(400, "No mining attempt available")

    rules = const_json_loader[RULES][activity_id]
    veins = state["grandPositions"].copy()
    guaranteed = state["lastDay"] and not calendar["hit"]
    position = random.choice(veins) if guaranteed else _position(random.choice(CELLS))
    added = []
    if position in veins:
        kind, count = GRAND, rules["grandCount"]
        calendar["hit"] = True
    else:
        if random.random() < rules["criticalChance"]:
            kind, count = CRITICAL, random.choice(rules["criticalCounts"].copy())
        else:
            kind, count = NORMAL, rules["normalCount"]
        used = {10 * x + y for x, y in [*veins, position]}
        choices = [cell for cell in CELLS if cell not in used]
        added = [_position(cell) for cell in random.sample(choices, rules["addedVeins"])]
        state["grandPositions"] = veins + added
    state["openedPosition"], state["openedType"], state["rewardCount"] = position, kind, count
    calendar["lastResult"] = {"day": calendar["day"], "position": position, "type": kind, "count": count}
    rewards = grant(player_data, [{"id": "4003", "type": "DIAMOND_SHD", "count": count}], {})
    return {"openedPosition": position, "openedType": kind, "addGrandPosition": added, "rewards": rewards}


ENTRY = Activity(id=ACTIVITY_TYPE, supported=supported, refresh=refresh, router=router, limits_reset=reset_beacon)
