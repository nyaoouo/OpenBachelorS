"""FLIP_ONLY 哗啦啦祈愿牌: daily draws without replacement and a final avatar."""
from fastapi import APIRouter, Request

from ...limit_reset import set_back
from ...mission.missions import DAY_SECONDS, ITEM_TABLE, mission_day
from ...util.const_json_loader import const_json_loader
from ...util.faketime import faketime
from ...util.player_data import player_data_decorator
from ...util.run_random import draws_outside_run
from ..base import Activity, table_rows
from ..common import dyn_row, grant, open_state, rewards_supported, saved_state, support_probe


ACTIVITY_TYPE = "FLIP_ONLY"
RULES = "data/opening_flip_only.json"
HISTORY = "opening_flip_only"
LOCKED, CLAIMABLE, CLAIMED = 0, 1, 2
router = APIRouter()


def _avatar(activity_id):
    # The pack also lists an expired collaboration ticket bound to its original pool.
    pack = dyn_row(activity_id)["grandRewards"]
    items = const_json_loader[ITEM_TABLE]["itemPackInfos"][pack["id"]]["content"]
    return [item.copy() for _, item in items if item["type"] == "PLAYER_AVATAR"]


@support_probe
def supported(activity_id: str) -> bool:
    data = dyn_row(activity_id)
    prizes = const_json_loader[RULES][activity_id]["prizes"].copy()
    return (
        len(prizes) == data["gridAmount"] - len(data["ignorePos"])
        and set(data["showPrizeId"]) <= prizes.keys()
        and rewards_supported(list(prizes.values())) and rewards_supported(_avatar(activity_id))
    )


def _today(player_data, activity_id, timestamp, state):
    basic = table_rows()[activity_id]
    start, end = mission_day(basic["startTime"]), mission_day(basic["endTime"])
    day = mission_day(timestamp)
    first = start if timestamp <= basic["endTime"] else day
    calendar = player_data.extra_save.save_obj.setdefault(HISTORY, {}).setdefault(activity_id, {"first": first})
    if "normalRewards" not in state:
        state["normalRewards"] = {}
        state["raffleCount"] = 0
        state["grandStatus"] = LOCKED
    if calendar.get("day") != day:
        calendar["day"] = day
        state["todayRaffleCount"] = 0
        state["luckyToday"] = False
        state["remainingRaffleCount"] = int(state["grandStatus"] == LOCKED and day - calendar["first"] <= end - start)
    return calendar


def refresh(player_data, activity_id: str, timestamp: int) -> None:
    _today(player_data, activity_id, timestamp, saved_state(player_data, ACTIVITY_TYPE, activity_id))


def reset_raffle(player_data, activity_id: str, timestamp: int) -> None:
    calendar = player_data.extra_save.save_obj.get(HISTORY, {}).get(activity_id, {})
    set_back(calendar, "day", mission_day(timestamp))


@router.post("/activity/actFlip/raffle")
@player_data_decorator
async def activity_actFlip_raffle(player_data, request: Request):
    payload = await request.json()
    activity_id, position = payload.get("activityId"), payload.get("position")
    now = int(faketime())
    state = open_state(player_data, ACTIVITY_TYPE, supported, activity_id, now)
    empty = {"rewards": [], "extraRaffle": 0}
    if state is None:
        return empty
    calendar = _today(player_data, activity_id, now, state)
    rules = const_json_loader[RULES][activity_id]
    prizes = rules["prizes"].copy()
    cards = state["normalRewards"]
    if (not state["remainingRaffleCount"] or type(position) is not int
            or not 0 <= position < len(prizes) or str(position) in cards):
        return empty

    used = {card["prizeId"] for _, card in cards}
    rng = draws_outside_run(f"{activity_id}:{calendar['day']}:{len(used)}")
    prize = rng.choice([key for key in prizes if key not in used])
    reward = prizes[prize]
    last = len(used) + 1 == len(prizes)
    extra = 0
    if not state["todayRaffleCount"] and not last:
        lucky = calendar.get("guaranteed") == calendar["day"] or rng.random() < rules["luckyChance"]
        calendar["guaranteed"] = None if lucky else calendar["day"] + 1
        state["luckyToday"] = lucky
        extra = int(lucky)
    cards[str(position)] = {**reward, "prizeId": prize, "ts": now}
    state["raffleCount"] += 1
    state["todayRaffleCount"] += 1
    state["remainingRaffleCount"] = extra
    if last:
        state["grandStatus"] = CLAIMABLE

    offset = (calendar["first"] - mission_day(table_rows()[activity_id]["startTime"])) * DAY_SECONDS
    expiry = {key: ts + offset for key, ts in dyn_row(activity_id)["apSupplyOutOfDateDict"].items()}
    return {"rewards": grant(player_data, [reward], expiry), "extraRaffle": extra}


@router.post("/activity/actFlip/getGrandReward")
@player_data_decorator
async def activity_actFlip_getGrandReward(player_data, request: Request):
    activity_id = (await request.json()).get("activityId")
    state = open_state(player_data, ACTIVITY_TYPE, supported, activity_id, int(faketime()))
    if state is None or "grandStatus" not in state or state["grandStatus"] != CLAIMABLE:
        return {"rewards": []}
    state["grandStatus"] = CLAIMED
    return {"rewards": grant(player_data, _avatar(activity_id), {})}


ENTRY = Activity(id=ACTIVITY_TYPE, supported=supported, refresh=refresh, router=router, limits_reset=reset_raffle)
