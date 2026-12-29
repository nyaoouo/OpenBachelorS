"""act54side 月行水上: the cards collected by battles, their spreads and the final reward."""
from random import getrandbits, sample

from fastapi import APIRouter, Depends, Request

from ..const.filepath import ACTIVITY_TABLE
from ..content.requests import require_opening_missions
from ..util.const_json_loader import const_json_loader
from ..util.faketime import faketime
from ..user.guide import STAGE_STATES
from ..mission.missions import grant_mission_reward
from ..push_message import message, push
from ..side_story.events import (
    refresh_side_story_entry, side_story_can_enter, side_story_rewards_open, sync_side_story_wallet,
)
from ..util.player_data import player_data_decorator
from .base import SideStoryPlay


MOON_ACTIVITY_ID = "act54side"
MOON_ACTIVITY_TYPE = "TYPE_ACT54SIDE"
MOON_NORMAL_ZONE = "act54side_zone1"
MOON_CARD_LOCKED, MOON_CARD_AVAILABLE, MOON_CARD_COLLECTED = range(3)
MOON_SPREAD_LOCKED, MOON_SPREAD_AVAILABLE, MOON_SPREAD_COMPLETE = 0, 2, 3
MOON_REWARD_LOCKED, MOON_REWARD_AVAILABLE, MOON_REWARD_CLAIMED = range(3)

router = APIRouter(dependencies=[Depends(require_opening_missions)])


def moon_activity_data():
    return const_json_loader[ACTIVITY_TABLE]["activity"][MOON_ACTIVITY_TYPE][MOON_ACTIVITY_ID]


def moon_spread_cards(state, count):
    card_map = state["cardMap"]
    collected = [card_id for card_id, _ in moon_activity_data()["cards"] if card_map[card_id] == MOON_CARD_COLLECTED]
    if len(collected) < count:
        return []
    return [{"id": card_id, "upright": bool(getrandbits(1))} for card_id in sample(collected, count)]


def refresh_moon_activity(player_data, state):
    config = moon_activity_data()
    stages = player_data["dungeon"]["stages"]

    def passed(stage_id):
        return stage_id in stages and stages[stage_id]["state"] >= STAGE_STATES["PASS"]

    for field, default in (("favorList", []), ("cardMap", {}), ("spreads", {}), ("rewardState", MOON_REWARD_LOCKED)):
        if field not in state:
            state[field] = default
    outer_open = passed(config["constData"]["divinationUnlockStageId"])
    if "outerOpen" not in state or (outer_open and not state["outerOpen"]):
        state["outerOpen"] = outer_open

    cards = state["cardMap"]
    for card_id, card in config["cards"]:
        if card_id not in cards:
            cards[card_id] = MOON_CARD_LOCKED
        if cards[card_id] == MOON_CARD_LOCKED and passed(card["unlockStageId"]):
            cards[card_id] = MOON_CARD_AVAILABLE

    spreads = state["spreads"]
    for spread_id, _ in config["spreads"]:
        if spread_id not in spreads:
            spreads[spread_id] = {"state": MOON_SPREAD_LOCKED, "cards": []}
    for spread_id, spread in config["spreads"]:
        record = spreads[spread_id]
        prerequisite = spread["unlockSpreadId"]
        if (
            record["state"] < MOON_SPREAD_AVAILABLE and state["outerOpen"]
            and (not spread["unlockStageId"] or passed(spread["unlockStageId"]))
            and (not prerequisite or spreads[prerequisite]["state"] == MOON_SPREAD_COMPLETE)
        ):
            record["state"] = MOON_SPREAD_AVAILABLE
        count = len(spread["spreadInfoList"])
        if record["state"] == MOON_SPREAD_AVAILABLE and len(record["cards"]) != count:
            if layout := moon_spread_cards(state, count):
                # The native reveal button requires every slot to have a card model.
                record["cards"] = layout
    if state["rewardState"] == MOON_REWARD_LOCKED and all(
        spreads[spread_id]["state"] == MOON_SPREAD_COMPLETE
        for spread_id, spread in config["spreads"] if spread["availTimesDivination"] != -1
    ):
        state["rewardState"] = MOON_REWARD_AVAILABLE


def refresh(player_data, activity_id: str, timestamp: int) -> None:
    refresh_moon_activity(player_data, player_data["activity"][MOON_ACTIVITY_TYPE][activity_id])


def collect_moon_cards(player_data, battle_times):
    state = sync_side_story_wallet(player_data, MOON_ACTIVITY_ID)
    refresh_moon_activity(player_data, state)
    cards = state["cardMap"]
    available = [card_id for card_id, status in cards if status == MOON_CARD_AVAILABLE]
    for card_id in sample(available, min(battle_times, len(available))):
        cards[card_id] = MOON_CARD_COLLECTED


def _battle_paid(player_data, attempt, stage_config, battle_times):
    if stage_config["zoneId"] == MOON_NORMAL_ZONE and stage_config["apCost"] > 0:
        collect_moon_cards(player_data, battle_times)


def _story_finished(player_data, stage_id, response, timestamp):
    if stage_id != moon_activity_data()["constData"]["divinationUnlockStageId"]:
        return
    delta = player_data.sav_pending_delta_json.modified_dict
    if delta.get("activity", {}).get(MOON_ACTIVITY_TYPE, {}).get(MOON_ACTIVITY_ID, {}).get("outerOpen"):
        push(response, message("act54sideOuterOpen", {"actId": MOON_ACTIVITY_ID}))


def _notify_spreads(state, changes, response):
    # A spread can be available before there are enough cards to reveal it.
    for spread_id, record in changes.get("spreads", {}).items():
        if record.get("cards") and state["spreads"][spread_id]["state"] == MOON_SPREAD_AVAILABLE:
            push(response, message("act54sideSpreadCollected", {"actId": MOON_ACTIVITY_ID, "spreadId": spread_id}))


def _battle_counted(player_data, attempt, summary, response, first_complete):
    if attempt.get("sideStoryActivityId") != MOON_ACTIVITY_ID or not attempt.get("settledBattleTimes"):
        return
    delta = player_data.sav_pending_delta_json.modified_dict
    changes = delta.get("activity", {}).get(MOON_ACTIVITY_TYPE, {}).get(MOON_ACTIVITY_ID, {})
    cards = changes.get("cardMap", {})
    if attempt["firstClear"]:
        unlocked = [key for key, row in moon_activity_data()["cards"]
                    if row["unlockStageId"] == attempt["stageId"] and cards.get(key)]
        if unlocked:
            push(response, message("act54sideNewCardUnlock", {"actId": MOON_ACTIVITY_ID, "cards": unlocked}))
    for key, status in cards.items():
        if status == MOON_CARD_COLLECTED:
            push(response, message("act54sideNewCardGet", {"actId": MOON_ACTIVITY_ID, "cardId": key}))
    _notify_spreads(player_data["activity"][MOON_ACTIVITY_TYPE][MOON_ACTIVITY_ID], changes, response)


def _current_state(player_data, activity_id):
    timestamp = int(faketime())
    if activity_id == MOON_ACTIVITY_ID and side_story_can_enter(player_data) and side_story_rewards_open(timestamp, activity_id):
        refresh_side_story_entry(player_data, timestamp)
        return player_data["activity"][MOON_ACTIVITY_TYPE][activity_id]


@router.post("/activity/act54side/reading")
@player_data_decorator
async def activity_moon_reading(player_data, request: Request):
    payload = await request.json()
    state = _current_state(player_data, payload.get("activityId"))
    spread_id = payload.get("spreadId")
    if state is None or not isinstance(spread_id, str):
        return {"result": 1, "rewards": []}
    config = moon_activity_data()
    if spread_id not in config["spreads"]:
        return {"result": 1, "rewards": []}
    record = state["spreads"][spread_id]
    spread = config["spreads"][spread_id]
    first = record["state"] == MOON_SPREAD_AVAILABLE
    repeat = record["state"] == MOON_SPREAD_COMPLETE and spread["availTimesDivination"] == -1
    if not (first or repeat):
        return {"result": 1, "rewards": []}

    count = len(spread["spreadInfoList"])
    cards = moon_spread_cards(state, count) if repeat else record["cards"]
    if len(cards) != count:
        return {"result": 1, "rewards": []}
    if repeat:
        record["cards"] = cards
    record["state"] = MOON_SPREAD_COMPLETE
    refresh_moon_activity(player_data, state)

    rewards = []
    if first:
        for _, reward in spread["rewards"]:
            grant_mission_reward(player_data, reward, rewards)
    response = {"result": 0, "rewards": rewards}
    if first:
        changes = player_data.sav_pending_delta_json.modified_dict["activity"][MOON_ACTIVITY_TYPE][MOON_ACTIVITY_ID]
        _notify_spreads(state, changes, response)
    return response


@router.post("/activity/act54side/getFinalReward")
@player_data_decorator
async def activity_moon_final_reward(player_data, request: Request):
    payload = await request.json()
    state = _current_state(player_data, payload.get("activityId"))
    if state is None or state["rewardState"] != MOON_REWARD_AVAILABLE:
        return {"result": 1, "rewards": []}
    rewards = []
    grant_mission_reward(player_data, moon_activity_data()["constData"]["finalReward"], rewards)
    state["rewardState"] = MOON_REWARD_CLAIMED
    return {"result": 0, "rewards": rewards}


ENTRY = SideStoryPlay(
    id=MOON_ACTIVITY_ID, refresh=refresh, battle_paid=_battle_paid, router=router,
    battle_counted=_battle_counted, story_finished=_story_finished,
)
