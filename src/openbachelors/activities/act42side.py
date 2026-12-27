"""TYPE_ACT42SIDE 众生行记·复刻, 制铳师之夜 orders and daily gifts."""

from fastapi import APIRouter, Depends, Request

from ..char_build.equipment import battle_counter, battle_member_definition, battle_stats
from ..const.filepath import ACTIVITY_TABLE
from ..content.requests import json_payload, refused, require_opening_missions
from ..mission.missions import grant_mission_reward, mission_day, refresh_opening_missions
from ..push_message import message, push
from ..side_story.events import (
    current_side_story_battle_end, refresh_side_story_entry, side_story_battle_activity, side_story_can_enter,
    side_story_local_rewards, side_story_rewards_open, side_story_shop_id, side_story_wallet, sync_side_story_coin,
)
from ..side_story.local_reopen import local_reopen_ids, local_reopen_record
from ..user.guide import STAGE_STATES
from ..util.const_json_loader import const_json_loader
from ..util.faketime import faketime
from ..util.player_data import player_data_decorator
from .base import SideStoryPlay


ACTIVITY_TYPE = "TYPE_ACT42SIDE"
ACTIVITY_IDS = tuple(key for key in local_reopen_ids() if local_reopen_record(key).type == ACTIVITY_TYPE)
LOCKED, UNLOCK, ACCEPTED, CAN_SUBMIT, COMPLETE = range(5)
DAILY = "opening_act42side_daily"
GUN_MEDAL = "Act42sideUnlockGunCnt"
WORKSHOP = "data/act42side_workshop.json"
router = APIRouter(dependencies=[Depends(require_opening_missions)])


def _config(activity_id):
    return const_json_loader[ACTIVITY_TABLE]["activity"][ACTIVITY_TYPE][activity_id]


def refresh(player_data, activity_id: str, timestamp: int) -> None:
    config = _config(activity_id)
    values = config["constData"]
    coin = side_story_wallet(player_data, side_story_shop_id(activity_id))["coin"]
    state = sync_side_story_coin(player_data, coin, activity_id)
    if "taskMap" not in state:
        state["favorList"] = side_story_local_rewards(activity_id)["favorOperators"].copy()
        state["outerPlayerOpen"] = False
        state["taskMap"] = {
            key: {"state": LOCKED if task["preposedTaskId"] else UNLOCK}
            for key, task in config["taskData"]
        }
        # The client shows no order at all while the guns are an empty map.
        state["gunMap"] = {key: 0 for key, _ in config["gunData"]}
        state["fileMap"] = {}
        state["trustedItem"] = {"has": 0, "got": 0, "dailyState": 0}
        state["dailyRewardState"] = 0
    stages = player_data["dungeon"]["stages"]
    stage_id = values["unlockStageId"]
    if not state["outerPlayerOpen"] and stage_id in stages and stages[stage_id]["state"] >= STAGE_STATES["PASS"]:
        state["outerPlayerOpen"] = True
    if not state["outerPlayerOpen"]:
        return

    days = player_data.extra_save.save_obj.setdefault(DAILY, {})
    day = mission_day(timestamp)
    if activity_id not in days or day > days[activity_id]["day"]:
        # The gift of a day counts the orders delivered before 04:00.
        days[activity_id] = {"day": day, "orders": sum(task["state"] == COMPLETE for _, task in state["taskMap"])}
        state["dailyRewardState"] = 1
        coffee = state["trustedItem"]
        coffee["dailyState"] = int(coffee["got"] < values["coffeeLimit"])


def _open(player_data, payload, *, battle=False):
    activity_id = payload.get("activityId")
    now = int(faketime())
    if activity_id in ACTIVITY_IDS and side_story_can_enter(player_data) and side_story_rewards_open(now, activity_id):
        end = current_side_story_battle_end(activity_id)
        if not battle or (end is not None and now <= end):
            refresh_side_story_entry(player_data, now)
            state = player_data["activity"][ACTIVITY_TYPE][activity_id]
            if state["outerPlayerOpen"]:
                return activity_id, state, now
    raise refused("制铳师之夜未开放")


@router.post("/activity/act42side/getDailyTrustedItem")
@player_data_decorator
async def activity_act42side_getDailyTrustedItem(player_data, request: Request):
    activity_id, state, _ = _open(player_data, await json_payload(request))
    coffee = state["trustedItem"]
    values = _config(activity_id)["constData"]
    count = min(values["dailyCoffee"], values["coffeeLimit"] - coffee["got"])
    if not coffee["dailyState"] or count <= 0:
        raise refused("当前没有可领取的咖啡")
    coffee["has"] += count
    coffee["got"] += count
    coffee["dailyState"] = 0
    return {}


@router.post("/activity/act42side/getDailyRewards")
@player_data_decorator
async def activity_act42side_getDailyRewards(player_data, request: Request):
    activity_id, state, _ = _open(player_data, await json_payload(request))
    if not state["dailyRewardState"]:
        raise refused("今日赠品已领取")
    completed = player_data.extra_save.save_obj[DAILY][activity_id]["orders"]
    tiers = _config(activity_id)["dailyRewardList"]
    tier = max((row for _, row in tiers if row["completedCnt"] <= completed), key=lambda row: row["completedCnt"])
    rewards = []
    grant_mission_reward(player_data, tier["reward"], rewards)
    state["dailyRewardState"] = 0
    return {"rewards": rewards}


@router.post("/activity/act42side/acceptTask")
@player_data_decorator
async def activity_act42side_acceptTask(player_data, request: Request):
    payload = await json_payload(request)
    _, state, _ = _open(player_data, payload, battle=True)
    tasks, key = state["taskMap"], payload.get("taskId")
    if key not in tasks or tasks[key]["state"] != UNLOCK:
        raise refused("该订单不可接取")
    coffee = state["trustedItem"]
    if not coffee["has"]:
        raise refused("特浓咖啡不足")
    coffee["has"] -= 1
    tasks[key]["state"] = ACCEPTED
    return {}


def _gun_medals(player_data, activity_id, count, timestamp):
    from ..medals.activity import award_opening_side_story_medal, medal_activity_basic
    from ..medals.activity_battle import battle_medal_rules, publish_counter_progress

    activity = medal_activity_basic(activity_id)
    for rule in battle_medal_rules(activity, {GUN_MEDAL}):
        target = int(rule["unlockParam"][1])
        if count < target:
            publish_counter_progress(player_data, activity, rule, timestamp, count, target)
        else:
            award_opening_side_story_medal(player_data, rule, timestamp, activity_id=activity_id)


@router.post("/activity/act42side/confirmTask")
@player_data_decorator
async def activity_act42side_confirmTask(player_data, request: Request):
    payload = await json_payload(request)
    activity_id, state, now = _open(player_data, payload)
    tasks, key = state["taskMap"], payload.get("taskId")
    if key not in tasks or tasks[key]["state"] != CAN_SUBMIT:
        raise refused("该订单不可交付")
    config = _config(activity_id)
    task = config["taskData"][key]
    rewards = []
    for _, reward in task["rewards"]:
        grant_mission_reward(player_data, reward, rewards)
    result = {"rewards": rewards}
    tasks[key]["state"] = COMPLETE
    unlocked = []
    for next_key, row in config["taskData"]:
        if row["preposedTaskId"] == key:
            tasks[next_key]["state"] = UNLOCK
            unlocked.append(next_key)
    customer = config["trustorData"][task["trustorId"]]
    if all(tasks[item]["state"] == COMPLETE for _, item in customer["taskList"]):
        gun = customer["gunId"]
        state["gunMap"][gun] = 1
        count = sum(value for _, value in state["gunMap"])
        for file_id, row in config["fileData"]:
            if min(row["sortId"], len(config["trustorData"])) <= count and file_id not in state["fileMap"]:
                state["fileMap"][file_id] = 1
                unlocked.append(file_id)
        _gun_medals(player_data, activity_id, count, now)
        refresh_opening_missions(player_data)
    if unlocked:
        push(result, message("act42sideUnlock", {"actId": activity_id, "unlockList": unlocked}))
    return result


def _condition_met(key, attempt, summary):
    from ..medals.activity_battle import simple_token_count

    conditions = const_json_loader[WORKSHOP]
    if key not in conditions:
        return True
    rule = conditions[key]
    stats = battle_stats(summary)
    if "profession" in rule:
        # Only the player's squad can satisfy a profession order, never the support unit.
        for char_id in attempt.get("moduleSquad", {}).values():
            character = battle_member_definition(char_id)
            if character and character["profession"] == rule["profession"]:
                if battle_counter(stats, "charStats", charId=char_id, counterType="SPAWN"):
                    return True
        return False
    counters = stats.get("extraBattleInfo") or {}
    if "unit" in rule:
        return counters.get(f"SIMPLE,{rule['unit']},{rule['token']}", 0) >= rule["count"]
    return simple_token_count(counters, rule["token"], missing=0) >= rule["count"]


def _battle_counted(player_data, attempt, summary, response, first_complete):
    if attempt["practice"] or attempt["completeState"] < STAGE_STATES["PASS"]:
        return
    activity_id = side_story_battle_activity(attempt)
    if activity_id not in ACTIVITY_IDS or "sideStoryBattleEnd" not in attempt:
        return
    config = _config(activity_id)
    stage = attempt["stageId"]
    if stage == config["constData"]["unlockStageId"] and attempt["firstClear"]:
        push(response, message("act42sideOuterOpen", {"actId": activity_id}))
    if attempt["completeState"] < STAGE_STATES["COMPLETE"]:
        return
    state = player_data["activity"][ACTIVITY_TYPE][activity_id]
    for key, task in state["taskMap"]:
        if task["state"] != ACCEPTED or config["taskData"][key]["stageId"] != stage:
            continue
        if _condition_met(key, attempt, summary):
            task["state"] = CAN_SUBMIT
            push(response, message("act42sideTaskComplete", {"actId": activity_id, "taskId": key}))


ENTRY = SideStoryPlay(
    id=ACTIVITY_TYPE, keys=ACTIVITY_IDS, refresh=refresh, router=router, battle_counted=_battle_counted,
    medal_templates=frozenset({GUN_MEDAL}),
)
