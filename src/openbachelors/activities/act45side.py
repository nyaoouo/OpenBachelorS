"""act45side 无忧梦呓: the platform's operators and mails."""
from fastapi import APIRouter, Depends, Request

from ..const.filepath import ACTIVITY_TABLE
from ..content.requests import require_opening_missions
from ..util.const_json_loader import const_json_loader
from ..util.faketime import faketime
from ..user.guide import STAGE_STATES
from ..mission.missions import grant_mission_reward
from ..push_message import message, push
from ..side_story.events import (
    grant_side_story_token,
    refresh_side_story_entry,
    side_story_battle_activity,
    side_story_can_enter,
    side_story_rewards_open,
)
from ..util.player_data import player_data_decorator
from .base import SideStoryPlay


ACTIVITY_ID = "act45side"
ACTIVITY_TYPE = "TYPE_ACT45SIDE"

router = APIRouter(dependencies=[Depends(require_opening_missions)])


def refresh(player_data, activity_id: str, timestamp: int) -> None:
    state = player_data["activity"][ACTIVITY_TYPE][activity_id]
    data = const_json_loader[ACTIVITY_TABLE]["activity"][ACTIVITY_TYPE][activity_id]
    stages = player_data["dungeon"]["stages"]

    def passed(stage_id):
        return stage_id in stages and stages[stage_id]["state"] >= STAGE_STATES["PASS"]

    if "favorList" not in state:
        state["favorList"] = []
    platform_unlocked = passed(data["constData"]["entryStageId"])
    if "platformUnlock" not in state or (platform_unlocked and not state["platformUnlock"]):
        state["platformUnlock"] = platform_unlocked
    for field, rows, key, unlocked in (
        ("charState", data["charData"], "charId", lambda row: passed(row["unlockStageId"])),
        ("mailState", data["mailData"], "mailId", lambda row: row["sendTime"] <= timestamp),
    ):
        if field not in state:
            state[field] = {}
        for _, row in rows:
            item = row[key]
            if item not in state[field] or (state[field][item] == 0 and unlocked(row)):
                state[field][item] = int(unlocked(row))


def _battle_counted(player_data, attempt, summary, response, first_complete):
    if not attempt.get("firstClear") or side_story_battle_activity(attempt) != ACTIVITY_ID:
        return
    delta = player_data.sav_pending_delta_json.modified_dict
    changed = delta.get("activity", {}).get(ACTIVITY_TYPE, {}).get(ACTIVITY_ID, {})
    data = const_json_loader[ACTIVITY_TABLE]["activity"][ACTIVITY_TYPE][ACTIVITY_ID]
    stage = attempt["stageId"]
    if stage == data["constData"]["entryStageId"] and changed.get("platformUnlock"):
        push(response, message("act45sideUnlockPlatform", {"actId": ACTIVITY_ID}))
    states = changed.get("charState", {})
    unlocked = [key for key, row in data["charData"] if row["unlockStageId"] == stage and states.get(key) == 1]
    if unlocked:
        push(response, message("act45sideUnlockChar", {"actId": ACTIVITY_ID, "charList": unlocked}))


def _current_state(player_data, activity_id, timestamp):
    if activity_id != ACTIVITY_ID or not side_story_can_enter(player_data) or not side_story_rewards_open(timestamp, activity_id):
        return None
    refresh_side_story_entry(player_data, timestamp)
    return player_data["activity"][ACTIVITY_TYPE][activity_id]


@router.post("/activity/act45side/confirmChar")
@player_data_decorator
async def activity_confirm_dream_characters(player_data, request: Request):
    payload = await request.json()
    state = _current_state(player_data, payload.get("activityId"), int(faketime()))
    if state is None or not state["platformUnlock"]:
        return {"result": 1}
    for char_id, value in state["charState"]:
        if value == 1:
            state["charState"][char_id] = 2
    return {"result": 0}


@router.post("/activity/act45side/confirmMail")
@player_data_decorator
async def activity_confirm_dream_mail(player_data, request: Request):
    payload = await request.json()
    activity_id = payload.get("activityId")
    timestamp = int(faketime())
    state = _current_state(player_data, activity_id, timestamp)
    if state is None:
        return {"result": 1, "rewards": []}
    data = const_json_loader[ACTIVITY_TABLE]["activity"][ACTIVITY_TYPE][activity_id]
    rewards = []
    for _, mail in data["mailData"]:
        if state["mailState"][mail["mailId"]] == 1:
            for _, item in mail["rewards"]:
                if item["type"] == "ACTIVITY_ITEM":
                    if grant_side_story_token(player_data, item["id"], item["count"]):
                        rewards.append(item.copy())
                else:
                    grant_mission_reward(player_data, item, rewards)
            state["mailState"][mail["mailId"]] = 2
    return {"result": 0, "rewards": rewards}


ENTRY = SideStoryPlay(id=ACTIVITY_ID, refresh=refresh, router=router, battle_counted=_battle_counted)
