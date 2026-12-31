"""GRID_GACHA_V2 矿区采掘: one beacon per game day and one guaranteed vein per segment."""
import random

from fastapi import APIRouter, Request

from ...limit_reset import set_back
from ...mission.missions import mission_day
from ...util.const_json_loader import const_json_loader
from ...util.faketime import faketime
from ...util.player_data import player_data_decorator
from ..base import Activity, table_rows
from ..common import dyn_row, grant, open_state, saved_state, support_probe


ACTIVITY_TYPE = "GRID_GACHA_V2"
RULES = "data/opening_grid_gacha_v2.json"
CALENDAR = "opening_grid_gacha_v2"
SEGMENT_ENDS = tuple(const_json_loader[RULES]["segmentEnds"].copy())
CELLS = range(100)
NORMAL, CRITICAL, GRAND = 0, 1, 2
WAITING, GOT, MISSED = 0, 1, 2

router = APIRouter()


def _amounts(activity_id):
    row = dyn_row(activity_id)
    low, high = map(int, row["criticalCount"].split("~"))
    return int(row["normalCount"]), low, high, int(row["grandCount"])


@support_probe
def supported(activity_id: str) -> bool:
    normal, low, high, grand = _amounts(activity_id)
    return 0 < normal < low <= high < grand


def _position(cell):
    return {"x": cell // 10, "y": cell % 10}


def _segment(day):
    return next((i for i, end in enumerate(SEGMENT_ENDS) if day <= end), None)


def _refresh(player_data, activity_id, timestamp, state, *, drawing=False):
    day = mission_day(timestamp)
    calendars = player_data.extra_save.save_obj.setdefault(CALENDAR, {})
    if activity_id not in calendars:
        # Reopened pages keep their original start time. The first local visit starts the 14-day calendar.
        row = table_rows()[activity_id]
        first = mission_day(row["startTime"]) if timestamp <= row["endTime"] else day
        calendars[activity_id] = {"first": first, "day": first - 1}
    calendar = calendars[activity_id]
    previous = calendar["day"] - calendar["first"] + 1
    if day <= calendar["day"] or previous > SEGMENT_ENDS[-1]:
        return previous
    number = day - calendar["first"] + 1
    # A draw crossing the deadline would animate the expired cell 0. Publish expiry on the next sync.
    if drawing and number > SEGMENT_ENDS[-1]:
        return number
    calendar["day"] = day
    if "matrix" not in state:
        state["matrix"] = [_position(cell) for cell in random.sample(CELLS, 3)]
        state["bestSegments"] = [WAITING] * len(SEGMENT_ENDS)
    segments = state["bestSegments"].copy()
    for i, end in enumerate(SEGMENT_ENDS):
        if number > end and segments[i] == WAITING:
            segments[i] = MISSED
    state["bestSegments"] = segments
    expired = number > SEGMENT_ENDS[-1]
    if expired and previous == SEGMENT_ENDS[-1] and state["today"]["done"]:
        return number
    guaranteed = number in SEGMENT_ENDS and segments[_segment(number)] == WAITING
    state["bestRatio"] = 1.0 if guaranteed else len(state["matrix"]) / len(CELLS)
    # 10*x+y+1 = 0 is the Lua model's empty selection on an expired page.
    state["today"] = {
        "done": int(expired), "isGift": 0, "pos": {"x": 0, "y": -1}, "count": 0, "type": -1, "newPosition": [],
    }
    return number


def refresh(player_data, activity_id: str, timestamp: int) -> None:
    _refresh(player_data, activity_id, timestamp, saved_state(player_data, ACTIVITY_TYPE, activity_id))


def reset_beacon(player_data, activity_id: str, timestamp: int) -> None:
    calendar = player_data.extra_save.save_obj.get(CALENDAR, {}).get(activity_id, {})
    set_back(calendar, "day", mission_day(timestamp))


@router.post("/activity/gridGachaV2/doTodayGacha")
@player_data_decorator
async def activity_gridGachaV2_doTodayGacha(player_data, request: Request):
    activity_id = (await request.json()).get("activityId")
    timestamp = int(faketime())
    state = open_state(player_data, ACTIVITY_TYPE, supported, activity_id, timestamp)
    if state is None:
        return {"items": []}
    day = _refresh(player_data, activity_id, timestamp, state, drawing=True)
    segment = _segment(day)
    if segment is None or state["today"]["done"]:
        return {"items": []}

    normal, low, high, grand = _amounts(activity_id)
    matrix = state["matrix"].copy()
    segments = state["bestSegments"].copy()
    guaranteed = day == SEGMENT_ENDS[segment] and segments[segment] == WAITING
    pos = random.choice(matrix) if guaranteed else _position(random.choice(CELLS))
    added = []
    if pos in matrix:
        kind, count = GRAND, grand
        segments[segment] = GOT
        if len(matrix) > 1:
            matrix.remove(pos)
    else:
        rules = const_json_loader[RULES]
        if random.random() < rules["criticalChance"]:
            kind, count = CRITICAL, random.randrange(low, high + 1, rules["criticalStep"])
        else:
            kind, count = NORMAL, normal
        occupied = {10 * p["x"] + p["y"] for p in [*matrix, pos]}
        added = [_position(cell) for cell in random.sample([cell for cell in CELLS if cell not in occupied], 2)]
        matrix.extend(added)
    state["matrix"] = matrix
    state["bestSegments"] = segments
    state["bestRatio"] = len(matrix) / len(CELLS)
    state["today"] = {
        "done": 1, "isGift": int(guaranteed), "pos": pos, "count": count, "type": kind, "newPosition": added,
    }
    return {"items": grant(player_data, [{"type": "DIAMOND_SHD", "id": "4003", "count": count}], {})}


ENTRY = Activity(id=ACTIVITY_TYPE, supported=supported, refresh=refresh, router=router, limits_reset=reset_beacon)
