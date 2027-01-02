"""TYPE_ACT4D0 战地秘闻. Both tracks draw on cumulative intelligence."""
import random

from fastapi import APIRouter, Depends, Request

from ...const.filepath import ACTIVITY_TABLE, STAGE_TABLE, STORY_REVIEW_TABLE
from ...content.requests import checked_payload, refused, require_opening_missions
from ...gacha import progression
from ...medals.award import refresh_opening_medals
from ...mission.missions import grant_mission_reward
from ...quest.drops import load_stage_drop_multiplier, scaled_drop_count
from ...quest.stage import COMPLETE, PASSED
from ...side_story.events import (
    mainline_event, replicate_reward, side_story_battle_activity, side_story_can_enter, side_story_reward_window,
    side_story_rewards_open,
)
from ...side_story.records import RECORDS
from ...side_story.reopen import ACTIVITY_TYPES, side_story_basic
from ...util.const_json_loader import const_json_loader
from ...util.faketime import faketime
from ...util.player_data import player_data_decorator
from ..base import SideStoryPlay
from ..common import saved_state


INTELLIGENCE_TYPE = "TYPE_ACT4D0"
ACTIVITIES = {
    key: row for key, row in const_json_loader[ACTIVITY_TABLE]["activity"][INTELLIGENCE_TYPE]
    if ACTIVITY_TYPES.get(key) == INTELLIGENCE_TYPE
}
router = APIRouter(prefix="/activity/typeAct4d0", dependencies=[Depends(require_opening_missions)])


def refresh(player_data, activity_id, timestamp):
    state = saved_state(player_data, INTELLIGENCE_TYPE, activity_id)
    data = ACTIVITIES[activity_id]
    if "story" not in state:
        state["story"] = {row["storyKey"]: 0 for _, row in data["storyInfoList"]}
    if "milestone" not in state:
        # The client treats an absent reward key as collected.
        remaining = {
            row["mileStoneId"]: 0
            for track in ("mileStoneItemList", "mileStoneStoryList") for _, row in data[track]
        }
        state["milestone"] = {"point": 0, "rewards": remaining}
    return state


def grant_points(player_data, activity_id, count):
    state = refresh(player_data, activity_id, int(faketime()))
    state["milestone"]["point"] += count


def _drop_points(player_data, attempt, summary, response, first_complete):
    if not ACTIVITIES or attempt["practice"] or attempt["completeState"] < PASSED or not side_story_can_enter(player_data):
        return
    if "openedRetro" in attempt:
        return
    key = side_story_battle_activity(attempt)
    if key is None:
        key = mainline_event(attempt)
    if key not in ACTIVITIES:
        return
    config = ACTIVITIES[key]
    stage = const_json_loader[STAGE_TABLE]["stages"][attempt["stageId"]]
    # Challenge versions have only the first-pass token, paid by the normal settlement.
    if stage["zoneId"] not in config["extraDropZones"].copy() or stage["difficulty"] != "NORMAL":
        return
    if stage["appearanceStyle"] == "HIGH_DIFFICULTY" or stage["stageType"] not in ("MAIN", "SUB", "DAILY", "ACTIVITY"):
        return
    count = stage["apCost"]
    if attempt["completeState"] < COMPLETE:
        count //= RECORDS.get(key).two_star_tokens_divisor
    multiplier = load_stage_drop_multiplier()
    total = sum(scaled_drop_count(count, multiplier, random) for _ in range(attempt["settledBattleTimes"]))
    if total > 0:
        grant_points(player_data, key, total)
        response["unusualRewards"].append({**config["tokenItem"].copy(), "count": total})


def _open(player_data, key):
    now = int(faketime())
    if key not in ACTIVITIES or not side_story_can_enter(player_data) or not side_story_rewards_open(now, key):
        raise refused("活动未开放")
    return refresh(player_data, key, now)


def _claim(player_data, body, track):
    key, reward_id = body["activityId"], body["rewardId"]
    state = _open(player_data, key)
    milestone = state["milestone"]
    row = next((item for _, item in ACTIVITIES[key][track] if item["mileStoneId"] == reward_id), None)
    if row is None or reward_id not in milestone["rewards"] or milestone["point"] < row["tokenNum"]:
        raise refused("情报进程奖励不可领取")
    del milestone["rewards"][reward_id]
    return state, row


def _sync_review(player_data, activity_id, key, *, read):
    # An event unlock also opens its archive. Prior coin purchases and repair claims stay intact.
    group = const_json_loader[STORY_REVIEW_TABLE][activity_id]
    path = next(row["storyId"] for _, row in ACTIVITIES[activity_id]["storyInfoList"] if row["storyKey"] == key)
    story_id = next(row["storyId"] for _, row in group["infoUnlockDatas"] if row["storyTxt"] == path)
    groups = player_data["storyreview"]["groups"]
    stories = groups[activity_id]["stories"].copy() if activity_id in groups else []
    entry = next((item for item in stories if item["id"] == story_id), None)
    if entry and entry["uts"] > 0:
        if read and not entry["rc"]:
            entry["rc"] = 1
            groups[activity_id]["stories"] = stories
        return
    now = int(faketime())
    before = progression.snapshot_before_story_unlock(player_data, now, activity_id)
    if entry is None:
        stories.append({"id": story_id, "uts": now, "rc": int(read)})
    else:
        entry.update(uts=now, rc=max(entry["rc"], int(read)))
    if activity_id not in groups:
        groups[activity_id] = {"rts": -1, "trailRewards": []}
    groups[activity_id]["stories"] = stories
    refresh_opening_medals(player_data, now)
    progression.notify_newly_eligible(player_data, before, now)


@router.post("/getReward")
@player_data_decorator
async def activity_typeAct4d0_getReward(player_data, request: Request):
    body = await checked_payload(request, "activityId", "rewardId")
    _, row = _claim(player_data, body, "mileStoneItemList")
    items = []
    item = row["item"]
    if item["type"] == "AP_SUPPLY":
        key = body["activityId"]
        expiry = ACTIVITIES[key]["apSupplyOutOfDateDict"][item["id"]]
        offset = expiry - side_story_basic(key)["rewardEndTime"]
        item = {**item.copy(), "ts": side_story_reward_window(key)[1] + offset}
    for grant in replicate_reward(player_data, body["activityId"], item):
        grant_mission_reward(player_data, grant, items)
    # A skin or a full furniture set can already have been claimed in record restoration.
    reward = items[0] if items else {**item.copy(), "count": 0}
    return {"reward": reward}


@router.post("/unlockStory")
@player_data_decorator
async def activity_typeAct4d0_unlockStory(player_data, request: Request):
    body = await checked_payload(request, "activityId", "rewardId")
    state, row = _claim(player_data, body, "mileStoneStoryList")
    key = row["storyKey"]
    state["story"][key] = 1
    _sync_review(player_data, body["activityId"], key, read=False)
    return {"storyId": key}


@router.post("/finishStory")
@player_data_decorator
async def activity_typeAct4d0_finishStory(player_data, request: Request):
    body = await checked_payload(request, "activityId", "storyId")
    story = _open(player_data, body["activityId"])["story"]
    key = body["storyId"]
    if key not in story or not story[key]:
        raise refused("情报未解锁")
    if story[key] == 1:
        story[key] = 2
        _sync_review(player_data, body["activityId"], key, read=True)
    return {}


ENTRY = SideStoryPlay(
    id=INTELLIGENCE_TYPE, keys=tuple(ACTIVITIES), refresh=refresh, router=router, coin_field=None,
    battle_counted=_drop_points, grant_token=grant_points,
)
