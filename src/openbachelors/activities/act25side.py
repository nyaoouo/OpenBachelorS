"""TYPE_ACT25SIDE 孤星·复刻, investigations, secret stages and technology conversion."""

from functools import cache

from fastapi import APIRouter, Depends, Request

from ..char_build.equipment import battle_stats
from ..const.filepath import ACTIVITY_TABLE, STAGE_TABLE
from ..content.requests import json_payload, refused, require_opening_missions
from ..mission.missions import grant_mission_reward, refresh_opening_missions
from ..side_story.events import (
    current_side_story_battle_end, refresh_side_story_entry, side_story_battle_activity, side_story_can_enter,
    side_story_local_rewards, side_story_rewards_open, side_story_shop_id, side_story_stage_activity,
    side_story_stage_is_open, side_story_wallet, sync_side_story_coin,
)
from ..side_story.local_reopen import local_reopen_ids, local_reopen_record
from ..user.full_open import DAY, RESET_SHIFT, game_day
from ..user.guide import STAGE_STATES
from ..util.const_json_loader import const_json_loader
from ..util.faketime import faketime
from ..util.player_data import player_data_decorator
from .base import SideStoryPlay


ACTIVITY_TYPE = "TYPE_ACT25SIDE"
ACTIVITY_IDS = tuple(key for key in local_reopen_ids() if local_reopen_record(key).type == ACTIVITY_TYPE)
RESEARCH = "data/act25side_research.json"
CALENDAR = "opening_act25side_calendar"
MEDAL = "Act25SideFinInvestigation"
STORY_MEDAL = "PassStoryStageSome"
UNFINISH, FINISHED, OBTAINED = range(3)
router = APIRouter(dependencies=[Depends(require_opening_missions)])


def _config(activity_id):
    return const_json_loader[ACTIVITY_TABLE]["activity"][ACTIVITY_TYPE][activity_id]


def _calendar(player_data, activity_id):
    return player_data.extra_save.save_obj.setdefault(CALENDAR, {}).setdefault(activity_id, {})


@cache
def _locks():
    fog = const_json_loader[STAGE_TABLE]["stageFogInfo"]
    return {
        fog[lock_id]["stageId"]: (activity_id, lock_id)
        for activity_id in ACTIVITY_IDS for lock_id, _ in _config(activity_id)["fogUnlockData"]
    }


def _stage_unlockable(player_data, stage_id):
    # An existing permanent stage is already open in the client and never asks to spend keys.
    if stage_id in _locks() and side_story_stage_activity(stage_id) == _locks()[stage_id][0]:
        return False


def _unlock_stage_fog(player_data, activity_id, stage_id):
    from ..quest.stage import _new_opening_stage_record, has_cleared_opening_stage

    lock = _locks().get(stage_id)
    table = const_json_loader[STAGE_TABLE]
    if not lock or lock[0] != activity_id or not side_story_can_enter(player_data):
        return "秘密区块未开放"
    if not side_story_stage_is_open(table["stages"][stage_id], int(faketime())):
        return "秘密区块未开放"
    stages = player_data["dungeon"]["stages"]
    if stage_id in stages:
        return None
    fog = table["stageFogInfo"][lock[1]]
    if not has_cleared_opening_stage(player_data, fog["preposedStageId"]):
        return "请先通关前置关卡"
    key, cost = fog["unlockItemId"], fog["unlockItemNum"]
    inventory = player_data["inventory"]
    if key not in inventory or inventory[key] < cost:
        return "特殊作战许可不足"
    inventory[key] -= cost
    stages[stage_id] = _new_opening_stage_record(stage_id)
    return None


def _unit_time(config, rate):
    return next(row["unitTime"] for _, row in config["farmList"] if row["transform"] == rate)


def _extend(timeline, start, config, rate, end):
    seconds = _unit_time(config, rate)
    remaining = min(config["constData"]["rewardLimit"] - len(timeline), (end - start) // seconds)
    return timeline + [start + n * seconds for n in range(1, remaining + 1)]


def _rollover(state, calendar, config, timestamp, end):
    day = game_day(min(timestamp, end))
    farm = state["incremenalGame"]
    rate = farm["preparedRate"]
    if day > calendar["day"] and rate != farm["currentRate"]:
        # A pending rate takes effect at the first reset even after several days away.
        boundary = (calendar["day"] + 1) * DAY - RESET_SHIFT
        ready = [ts for _, ts in farm["harvenessTimeline"] if ts <= boundary]
        farm["harvenessTimeline"] = _extend(ready, boundary, config, rate, end)
        farm["currentRate"] = rate
    elif end != calendar["end"] and farm["currentRate"] >= 0:
        # The client counts due timestamps itself, including during the reward-only window.
        kept = [ts for _, ts in farm["harvenessTimeline"] if ts <= end]
        start = max(timestamp, kept[-1]) if kept else timestamp
        farm["harvenessTimeline"] = _extend(kept, start, config, farm["currentRate"], end)
    if day > calendar["day"]:
        calendar["day"] = day
        state["dailyTokenRefresh"] = state["tokenRecvCnt"] < config["constData"]["costCountLimit"]
    calendar["end"] = end


def refresh(player_data, activity_id, timestamp):
    coin = side_story_wallet(player_data, side_story_shop_id(activity_id))["coin"]
    state = sync_side_story_coin(player_data, coin, activity_id)
    config = _config(activity_id)
    if "areas" not in state:
        state["favorList"] = side_story_local_rewards(activity_id)["favorOperators"].copy()
        state["investigativeToken"] = 0
        state["dailyTokenRefresh"] = False
        state["tokenRecvCnt"] = 0
        state["areas"] = {}
        state["buff"] = [key for key, _ in config["battlePerformanceData"]]
        state["incremenalGame"] = {
            "harvenessTimeline": [], "additionalHarvest": 0, "currentRate": -1,
            "preparedRate": -1, "lastHarvenessTs": 0,
        }
    stages = player_data["dungeon"]["stages"]
    stage = const_json_loader[RESEARCH]["unlock"]
    if stage not in stages or stages[stage]["state"] < STAGE_STATES["PASS"]:
        return
    end = current_side_story_battle_end(activity_id)
    calendar = _calendar(player_data, activity_id)
    if "day" not in calendar:
        if timestamp > end:
            return
        # This rerun opens all areas together, irrespective of the first edition's stage gates.
        state["areas"] = {
            key: {"missions": {}, "missionId": "", "lastFinMissionId": ""} for key, _ in config["areaInfoData"]
        }
        farm = state["incremenalGame"]
        farm["additionalHarvest"] = sum(row["reward"]["count"] for _, row in config["areaInfoData"])
        farm["preparedRate"] = 0
        state["dailyTokenRefresh"] = True
        calendar.update(day=game_day(timestamp), issued=game_day(timestamp) - 1, end=end)
    _rollover(state, calendar, config, timestamp, end)
    if timestamp > end:
        state["dailyTokenRefresh"] = False


def _open(player_data, payload, *, rewards=False):
    activity_id = payload["actId"]
    now = int(faketime())
    end = current_side_story_battle_end(activity_id) if activity_id in ACTIVITY_IDS else None
    if end is None or not side_story_rewards_open(now, activity_id) or not side_story_can_enter(player_data):
        raise refused("专项调查未开放")
    if now > end and not rewards:
        raise refused("专项调查已结束")
    refresh_side_story_entry(player_data, now)
    state = player_data["activity"][ACTIVITY_TYPE][activity_id]
    if not state["areas"]:
        raise refused("专项调查尚未解锁")
    return state, _config(activity_id), min(now, end)


@router.post("/act25side/dailyRefresh")
@player_data_decorator
async def act25side_daily_refresh(player_data, request: Request):
    payload = await json_payload(request)
    state, config, now = _open(player_data, payload)
    calendar = _calendar(player_data, payload["actId"])
    rules = config["constData"]
    added = min(
        (game_day(now) - calendar["issued"]) * rules["getDailyCount"],
        rules["costLimit"] - state["investigativeToken"],
        rules["costCountLimit"] - state["tokenRecvCnt"],
    )
    state["investigativeToken"] += added
    state["tokenRecvCnt"] += added
    calendar["issued"] = game_day(now)
    state["dailyTokenRefresh"] = False
    return {"tokenDelta": added, "reachRecvMax": state["tokenRecvCnt"] >= rules["costCountLimit"]}


@router.post("/act25side/investigate")
@player_data_decorator
async def act25side_investigate(player_data, request: Request):
    payload = await json_payload(request)
    state, config, _ = _open(player_data, payload)
    area_id = payload["areaId"]
    area = state["areas"][area_id]
    cost = config["constData"]["costCount"]
    if area["missionId"] or state["investigativeToken"] < cost:
        raise refused("无法启动调查")
    row = next((row for _, row in config["areaMissionData"] if row["areaId"] == area_id
                and (row["preposedMissionId"] or "") == area["lastFinMissionId"]), None)
    if row is None:
        raise refused("区域调查已完成")
    state["investigativeToken"] -= cost
    area["missionId"] = row["id"]
    target = const_json_loader[RESEARCH]["zoneCount"] if row["isZone"] else 1
    area["missions"][row["id"]] = {"state": UNFINISH, "progress": {"target": target, "value": 0}}
    return {}


def _credit(row, rules, attempt, summary):
    from ..medals.activity_battle import simple_token_count

    stage = attempt["stageId"]
    if row["isZone"]:
        if stage not in rules["excluded"].copy():
            return attempt.get("settledBattleTimes", 1)
        return 0
    if row["stageId"] != stage or attempt["completeState"] != STAGE_STATES["COMPLETE"]:
        return 0
    if row["id"] not in rules["conditions"]:
        return 1
    condition = rules["conditions"][row["id"]]
    counters = battle_stats(summary).get("extraBattleInfo") or {}
    value = simple_token_count(counters, condition["token"], missing=0)
    return int(value >= condition["min"] if "min" in condition else value <= condition["max"])


def _battle_counted(player_data, attempt, summary, response, first_complete):
    activity_id = side_story_battle_activity(attempt)
    if activity_id not in ACTIVITY_IDS or attempt["practice"] or attempt["completeState"] < STAGE_STATES["PASS"]:
        return
    state = player_data["activity"][ACTIVITY_TYPE][activity_id]
    rows = _config(activity_id)["areaMissionData"]
    for _, area in state["areas"]:
        key = area["missionId"]
        if not key:
            continue
        mission = area["missions"][key]
        if mission["state"] == UNFINISH:
            progress = mission["progress"]
            credit = _credit(rows[key], const_json_loader[RESEARCH], attempt, summary)
            if credit:
                progress["value"] = min(progress["target"], progress["value"] + credit)
                if progress["value"] == progress["target"]:
                    mission["state"] = FINISHED


def _story_finished(player_data, stage_id, response, timestamp):
    from ..medals.activity import award_opening_side_story_medal, medal_activity_basic
    from ..medals.activity_battle import battle_medal_rules

    activity_id = side_story_stage_activity(stage_id, timestamp)
    if activity_id not in ACTIVITY_IDS or not side_story_rewards_open(timestamp, activity_id):
        return
    for rule in battle_medal_rules(medal_activity_basic(activity_id), {STORY_MEDAL}):
        stages, count = rule["unlockParam"].copy()
        if stage_id in stages.split(";") and int(count) == 1:
            award_opening_side_story_medal(player_data, rule, timestamp, activity_id=activity_id)


def _medals(player_data, activity_id, state, config):
    from ..medals.activity import award_opening_side_story_medal, medal_activity_basic
    from ..medals.activity_battle import battle_medal_rules, publish_counter_progress

    now = int(faketime())
    total = sum(area["lastFinMissionId"] == config["areaInfoData"][key]["finalId"] for key, area in state["areas"])
    activity = medal_activity_basic(activity_id)
    for rule in battle_medal_rules(activity, {MEDAL}):
        target = int(rule["unlockParam"][0])
        if total < target:
            publish_counter_progress(player_data, activity, rule, now, total, target)
        else:
            award_opening_side_story_medal(player_data, rule, now, activity_id=activity_id)


@router.post("/act25side/finishInvestigation")
@player_data_decorator
async def act25side_finish_investigation(player_data, request: Request):
    payload = await json_payload(request)
    state, config, _ = _open(player_data, payload, rewards=True)
    area = state["areas"][payload["areaId"]]
    key = area["missionId"]
    if not key or area["missions"][key]["state"] != FINISHED:
        raise refused("调查委托未完成")
    row = config["areaMissionData"][key]
    items = []
    for _, reward in row["rewards"]:
        grant_mission_reward(player_data, reward, items)
    area["missions"][key]["state"] = OBTAINED
    area["lastFinMissionId"] = key
    area["missionId"] = ""
    state["incremenalGame"]["preparedRate"] += row["transform"]
    _medals(player_data, payload["actId"], state, config)
    refresh_opening_missions(player_data)
    return {"items": items}


@router.post("/act25side/harvest")
@player_data_decorator
async def act25side_harvest(player_data, request: Request):
    payload = await json_payload(request)
    state, config, now = _open(player_data, payload, rewards=True)
    farm = state["incremenalGame"]
    timeline = farm["harvenessTimeline"].copy()
    items, additional = [], []
    ready = sum(ts <= now for ts in timeline)
    reward = config["constData"]["harvestReward"]
    if ready:
        grant_mission_reward(player_data, reward, items, ready)
        start = max(now, timeline[-1])
        end = current_side_story_battle_end(payload["actId"])
        farm["harvenessTimeline"] = _extend(timeline[ready:], start, config, farm["currentRate"], end)
    if farm["additionalHarvest"]:
        grant_mission_reward(player_data, reward, additional, farm["additionalHarvest"])
        farm["additionalHarvest"] = 0
    if items or additional:
        farm["lastHarvenessTs"] = now
    return {"items": items, "additionalItems": additional}


ENTRY = SideStoryPlay(
    id=ACTIVITY_TYPE, keys=ACTIVITY_IDS, router=router, refresh=refresh, coin_field="actCoin",
    stage_unlockable=_stage_unlockable, unlock_stage_fog=_unlock_stage_fog, battle_counted=_battle_counted,
    story_finished=_story_finished, medal_templates=frozenset({MEDAL, STORY_MEDAL}),
)
