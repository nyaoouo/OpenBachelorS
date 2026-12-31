"""FLOAT_PARADE 产业合作洽谈会: one contract per game day, with a sponsor for a complete industry."""
from fastapi import APIRouter, Request

from ...mission.missions import mission_day
from ...util.const_json_loader import const_json_loader
from ...util.faketime import faketime
from ...util.player_data import player_data_decorator
from ...util.run_random import draws_outside_run
from ..base import Activity, table_rows
from ..common import grant, open_state, rewards_supported, saved_state, support_probe, table_row


ACTIVITY_TYPE = "FLOAT_PARADE"
HISTORY = "opening_float_parade"
RULES = "data/opening_float_parade.json"
router = APIRouter()


@support_probe
def supported(activity_id: str) -> bool:
    row = table_row(ACTIVITY_TYPE, activity_id)
    days, tactics = row["dailyDataDic"], row["tacticList"]
    for index, day in enumerate(days):
        group = day["eventGroupId"]
        pool = row["rewardPools"][group]
        if day["dayIndex"] != index or group not in row["groupInfos"]:
            return False
        if not all(pool.keys() <= tactic["rewardVar"].keys() for tactic in tactics):
            return False
        if not rewards_supported([event["reward"] for event in pool.values()]):
            return False
        if day["extReward"] and not rewards_supported([day["extReward"]]):
            return False
    return bool(days and tactics)


def _today(player_data, activity_id, timestamp, state, row):
    history = player_data.extra_save.save_obj.setdefault(HISTORY, {}).setdefault(activity_id, {"contracts": {}})
    basic = table_rows()[activity_id]
    today = mission_day(timestamp)
    if basic["startTime"] <= timestamp <= basic["rewardEndTime"]:
        start = mission_day(basic["startTime"])
    else:
        start = history.setdefault("firstDay", today)
    elapsed = today - start
    total = len(row["dailyDataDic"])
    index = min(max(0, elapsed + history.get("ahead", 0)), total - 1)
    # A limit reset lets a finished cell give way to the next one, once, on the day of the reset.
    if str(index) in history["contracts"] and history.get("reset") == today and index + 1 < total:
        index += 1
    result = history["contracts"].get(str(index))
    # FloatParadeMainDlg reads day while open, day - 1 once closed. A missed last day stays open: the page has no empty result.
    available = elapsed >= 0 and result is None
    shown = {"day": index if available else index + 1, "canRaffle": available, "result": result}
    if state.copy() != shown:
        state["day"], state["canRaffle"], state["result"] = shown["day"], available, result
    return history, elapsed


def refresh(player_data, activity_id: str, timestamp: int) -> None:
    state = saved_state(player_data, ACTIVITY_TYPE, activity_id)
    _today(player_data, activity_id, timestamp, state, table_row(ACTIVITY_TYPE, activity_id))


def close(player_data, timestamp: int) -> None:
    for activity_id in player_data.extra_save.save_obj.get(HISTORY, {}):
        state = saved_state(player_data, ACTIVITY_TYPE, activity_id)
        if state["canRaffle"]:
            state["day"], state["canRaffle"] = state["day"] + 1, False


def reset_contract(player_data, activity_id: str, timestamp: int) -> None:
    refresh(player_data, activity_id, timestamp)
    history = player_data.extra_save.save_obj[HISTORY][activity_id]
    if not saved_state(player_data, ACTIVITY_TYPE, activity_id)["canRaffle"]:
        history["reset"] = mission_day(timestamp)


def _weights(row, tactic, pool):
    """Local estimate: place each column's minimum at the display threshold."""
    floor = row["constData"]["lowStandard"]
    scale = const_json_loader[RULES]["variationScale"]
    return [
        floor + scale * (tactic["rewardVar"][key] - min(t["rewardVar"][key] for t in row["tacticList"]))
        for key in pool
    ]


@router.post("/activity/floatParade/raffle")
@player_data_decorator
async def activity_floatParade_raffle(player_data, request: Request):
    payload = await request.json()
    activity_id, strategy = payload.get("activityId"), payload.get("strategy")
    timestamp = int(faketime())
    state = open_state(player_data, ACTIVITY_TYPE, supported, activity_id, timestamp)
    empty = {"awards": [], "zoneAwards": []}
    if state is None:
        return empty
    row = table_row(ACTIVITY_TYPE, activity_id)
    history, elapsed = _today(player_data, activity_id, timestamp, state, row)
    contracts = history["contracts"]
    tactic = next((t for t in row["tacticList"] if t["id"] == strategy), None)
    if not state["canRaffle"] or type(strategy) is not int or tactic is None:
        return empty

    index = state["day"]
    day = row["dailyDataDic"][index]
    group = day["eventGroupId"]
    pool = row["rewardPools"][group]
    rng = draws_outside_run(f"{activity_id}:{index}")
    event = rng.choices(list(pool), weights=_weights(row, tactic, pool))[0]
    result = {"strategy": strategy, "eventId": event}
    contracts[str(index)] = result
    # A cell signed ahead of the calendar moves the later days up, so the next real day gives the one after it.
    if index - elapsed > history.get("ahead", 0):
        history["ahead"] = index - elapsed
        history.pop("reset", None)
    state["day"], state["canRaffle"], state["result"] = index + 1, False, result
    # The sponsor is part of the last contract, only if no day of this industry was missed.
    sponsor = day["extReward"]
    complete = sponsor and all(
        str(item["dayIndex"]) in contracts for item in row["dailyDataDic"] if item["eventGroupId"] == group
    )
    return {
        "awards": grant(player_data, [pool[event]["reward"]], {}),
        "zoneAwards": grant(player_data, [sponsor], {}) if complete else [],
    }


ENTRY = Activity(
    id=ACTIVITY_TYPE, supported=supported, refresh=refresh, close=close, router=router, limits_reset=reset_contract,
)
