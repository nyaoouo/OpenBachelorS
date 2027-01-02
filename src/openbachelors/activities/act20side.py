"""TYPE_ACT20SIDE 理想城, the workshop, entertainment races and resident exhibition."""

from collections import Counter
from functools import cache

from fastapi import APIRouter, Depends, Request

from ..char_build.equipment import battle_stats
from ..const.filepath import ACTIVITY_TABLE
from ..content.requests import json_payload, refused, require_opening_missions
from ..limit_reset import set_back
from ..mission.missions import grant_mission_reward, refresh_opening_missions
from ..push_message import message, push
from ..quest.addon_battle import archive_battle_result, start_archive_battle
from ..quest.stage import has_cleared_opening_stage
from ..side_story.events import (
    current_side_story_battle_end, failed_events, grant_side_story_token, live_side_stories, refresh_side_story_entry,
    side_story_can_enter, side_story_local_rewards, side_story_rewards_open, side_story_shop_id,
    side_story_token_id, side_story_wallet, sync_side_story_coin,
)
from ..side_story.local_reopen import local_reopen_ids, local_reopen_record
from ..user.full_open import game_day
from ..user.guide import STAGE_STATES
from ..util import run_random as random
from ..util.const_json_loader import const_json_loader
from ..util.faketime import faketime
from ..util.helper import decode_battle_log
from ..util.player_data import player_data_decorator
from .base import MissionPlay, SideStoryPlay
from .common import condition_stats, update_medal_counter


ACTIVITY_TYPE = "TYPE_ACT20SIDE"
ACTIVITY_IDS = tuple(key for key in local_reopen_ids() if local_reopen_record(key).type == ACTIVITY_TYPE)
RULES = "data/act20side.json"
PROGRESS = "opening_act20side"
RACE = "opening_act20side_race"
RETRO_RACE = "retro_act20side_race"
PART = "ACT_CART_COMPONENT"
MEDALS = frozenset({"GainCarAccessories"})
router = APIRouter()
event = APIRouter(prefix="/activity/typeAct20side", dependencies=[Depends(require_opening_missions)])


def _state(player_data, key):
    return player_data["activity"][ACTIVITY_TYPE][key]


def _progress(player_data, key):
    return player_data.extra_save.save_obj[PROGRESS][key]


def _constants():
    return const_json_loader[ACTIVITY_TABLE]["carData"]["constData"]


@cache
def _parts():
    return const_json_loader[ACTIVITY_TABLE]["carData"]["carDict"].copy()


@cache
def _pool():
    return [item for item, row in _parts().items() if row["obtainInRandom"]]


def _active(player_data):
    now = int(faketime())
    key = next((key for key in live_side_stories(now) if key in ACTIVITY_IDS and key not in failed_events(player_data)), None)
    if key and side_story_rewards_open(now, key) and side_story_can_enter(player_data):
        return key


def _balance(wallet):
    return wallet["coin"], wallet["coin"] + wallet["coinUsed"]


def _project(player_data, response, deleted):
    if PROGRESS not in player_data.extra_save.save_obj or not (key := _active(player_data)):
        return
    first_car = getattr(player_data, "first_event_car", False)
    if deleted is None or first_car or getattr(player_data, "car_changed", False):
        response["car"] = _progress(player_data, key)["car"]
    if deleted is not None and first_car:
        # A first entry on 1-10 replaces the permanent collection without a full sync.
        deleted["car"] = {"accessories": [item for item, _ in player_data["car"]["accessories"]]}
    shop = side_story_shop_id(key)
    if deleted is not None and shop in response.get("tshop", {}):
        coin, point = _balance(side_story_wallet(player_data, shop))
        base = _state(player_data, key)["actBase"].copy()
        base["actCoin"] = coin
        base["milestone"]["point"] = point
        response.setdefault("activity", {}).setdefault(ACTIVITY_TYPE, {}).setdefault(key, {})["actBase"] = base


def refresh(player_data, key, timestamp):
    wallet = side_story_wallet(player_data, side_story_shop_id(key))
    state = sync_side_story_coin(player_data, wallet["coin"], key)
    if "actBase" not in state:
        slots = {pos: None for row in _parts().values() for pos in row["posList"]}
        player_data.extra_save.save_obj.setdefault(PROGRESS, {})[key] = {
            "car": {"battleCar": slots, "exhibitionCar": slots.copy(), "accessories": {}},
            "missions": {}, "votes": 0,
        }
        player_data.first_event_car = True
        state["favorList"] = side_story_local_rewards(key)["favorOperators"].copy()
        state["actBase"] = {"actCoin": 0, "milestone": {"point": 0, "got": 0}}
        state["campaignCnt"] = 0
        state["entertainmentCompetition"] = {}
        state["hasJoinedExhibition"] = False
        state["hotValue"] = {"hotVal": 0, "dailyHotVal": 0}
        grant_side_story_token(player_data, side_story_token_id(key), const_json_loader[RULES]["welcomeTokens"], key)
    base = state["actBase"]
    coin, point = _balance(wallet)
    if base["actCoin"] != coin or base["milestone"]["point"] != point:
        base["actCoin"] = coin
        base["milestone"]["point"] = point
    progress = _progress(player_data, key)
    day = game_day(min(timestamp, current_side_story_battle_end(key)))
    if day > progress.get("day", -1):
        progress["day"] = day
        progress.pop("pairs", None)
        progress.pop("pick", None)
        progress["current"] = 0
        state["dailyJudgeTimes"] = const_json_loader[RULES]["judging"]["rounds"]


def reset_day(player_data, activity_id, timestamp):
    set_back(player_data.extra_save.save_obj.get(PROGRESS, {}).get(activity_id, {}), "day", game_day(timestamp))


def _open(player_data, payload, *, rewards=False):
    key = _active(player_data)
    now = int(faketime())
    if not key or payload["activityId"] != key or (not rewards and now > current_side_story_battle_end(key)):
        raise refused("后院工坊未开放")
    if not has_cleared_opening_stage(player_data, _constants()["carItemUnlockStageId"]):
        raise refused("后院工坊尚未解锁")
    refresh_side_story_entry(player_data, now)
    return key


def _medals(player_data, key):
    from ..medals.activity import medal_activity_basic
    from ..medals.activity_battle import battle_medal_rules

    activity = medal_activity_basic(key)
    bag = _progress(player_data, key)["car"]["accessories"]
    now = int(faketime())
    for rule in battle_medal_rules(activity, MEDALS):
        allowed, limit = rule["unlockParam"].copy()
        count = len(bag.keys() & set(allowed.split(";")))
        update_medal_counter(player_data, activity, rule, count, int(limit), now)


def _give(player_data, key, item, count):
    bag = _progress(player_data, key)["car"]["accessories"]
    bag.setdefault(item, {"id": item, "num": 0})["num"] += count
    player_data.car_changed = True
    return {"id": item, "type": PART, "count": count}


def _gold(player_data, count):
    items = []
    if count:
        grant_mission_reward(player_data, {"type": "GOLD", "id": "4001", "count": count}, items)
    return items


@event.post("/quickGetMilestoneAward")
@player_data_decorator
async def quick_get_milestone_award(player_data, request: Request):
    key = _open(player_data, await json_payload(request), rewards=True)
    track = _state(player_data, key)["actBase"]["milestone"]
    earned = track["point"] // _constants()["mileStoneBaseInterval"]
    items = []
    if earned > track["got"]:
        random.bind_mode(player_data, key, "workshop")
        drawn = Counter(random.choice(_pool()) for _ in range(earned - track["got"]))
        items = [_give(player_data, key, item, count) for item, count in drawn.items()]
        track["got"] = earned
        _medals(player_data, key)
        refresh_opening_missions(player_data)
    return {"items": items}


@event.post("/quickRecycle")
@player_data_decorator
async def quick_recycle(player_data, request: Request):
    key = _open(player_data, await json_payload(request), rewards=True)
    coins = 0
    for item, stock in _progress(player_data, key)["car"]["accessories"].items():
        row = _parts()[item]
        keep = len(row["posList"])
        if stock["num"] > keep:
            coins += (stock["num"] - keep) * row["price"]
            stock["num"] = keep
            player_data.car_changed = True
    return {"items": _gold(player_data, coins)}


def _car(player_data, key, payload):
    car = payload["car"]
    bag = _progress(player_data, key)["car"]["accessories"]
    for slot, item in car.items():
        if item and (item not in bag or slot not in _parts()[item]["posList"]):
            raise refused("无法装配该装备")
    if any(n > bag[item]["num"] for item, n in Counter(car.values()).items() if item):
        raise refused("装备数量不足")
    return car


@router.post("/car/confirmBattleCar")
@player_data_decorator
async def car_confirmBattleCar(player_data, request: Request):
    payload = await request.json()
    if player_data.is_opening and (key := _active(player_data)):
        refresh_side_story_entry(player_data, int(faketime()))
        _progress(player_data, key)["car"]["battleCar"] = _car(player_data, key, payload)
        player_data.car_changed = True
    else:
        player_data["car"]["battleCar"] = payload["car"]
    return {}


@cache
def _missions(key):
    return [(row["id"], row["template"], row["param"].copy())
            for _, row in const_json_loader[ACTIVITY_TABLE]["missionData"] if row["missionGroup"] == key]


def _record_car(player_data, key, car, stage=None):
    missions = _progress(player_data, key)["missions"]
    for mid, template, params in _missions(key):
        if stage is None and template == "Act20sideConfirmExhiCar":
            allowed, required = params[1:3]
        elif stage and template == "Act20sidePassStageWithCar" and stage == params[2]:
            allowed, required = params[3:5]
        else:
            continue
        parts = set(allowed.rstrip(";").split(";"))
        if sum(item in parts for item in car.values()) >= int(required):
            missions[mid] = 1
    refresh_opening_missions(player_data)


@event.post("/confirmExhiCar")
@player_data_decorator
async def confirm_exhi_car(player_data, request: Request):
    payload = await json_payload(request)
    key = _open(player_data, payload)
    car = _car(player_data, key, payload)
    _progress(player_data, key)["car"]["exhibitionCar"] = car
    player_data.car_changed = True
    _state(player_data, key)["hasJoinedExhibition"] = True
    _record_car(player_data, key, car)
    return {}


def _pairs(key, day):
    residents = const_json_loader[ACTIVITY_TABLE]["activity"][ACTIVITY_TYPE][key]["residentCartDatas"]
    names = [name for name, _ in residents]
    rounds = const_json_loader[RULES]["judging"]["rounds"]
    slots = {}
    for item in _pool():
        for slot in _parts()[item]["posList"]:
            slots.setdefault(slot, []).append(item)
    pairs = []
    for index in range(rounds):
        pair = []
        for side in range(2):
            number = (day * rounds + index) * 2 + side
            resident = number % len(names)
            car = {slot: pool[(number + offset) % len(pool)] for offset, (slot, pool) in enumerate(slots.items())}
            pair.append({
                "isNpc": True, "npcId": names[resident], "npcName": f"际崖城居民{resident + 1:02d}",
                "businessCard": None, "car": car,
            })
        pairs.append(pair)
    return pairs


@event.post("/judge")
@player_data_decorator
async def judge(player_data, request: Request):
    key = _open(player_data, await json_payload(request))
    progress = _progress(player_data, key)
    progress.pop("pick", None)  # a restarted client counts its requests from the start again
    if "pairs" not in progress:
        progress["pairs"] = _pairs(key, progress["day"])
    return {"versus": {"versusInfo": progress["pairs"], "current": progress["current"]}}


@event.post("/pick")
@player_data_decorator
async def pick(player_data, request: Request):
    payload = await json_payload(request)
    key = _open(player_data, payload)
    state, progress = _state(player_data, key), _progress(player_data, key)
    picked, seq = payload["picked"], request.headers.get("seqnum")
    receipt = progress.get("pick")
    if seq and receipt and (seq, picked) == (receipt["seq"], receipt["picked"]):
        return {"items": receipt["items"]}
    current = progress["current"]
    pairs = progress.get("pairs", [])
    if current >= len(pairs):
        return {"items": []}
    car = pairs[current][picked]["car"]
    config = const_json_loader[RULES]["judging"]
    items = _gold(player_data, config["gold"])
    random.bind_mode(player_data, key, "exhibition")
    if current == 0 or random.random() < config["extraPartChance"]:
        options = list(car.values())
        if current == 0:
            options = [item for item in options if item not in progress["car"]["accessories"]] or options
        items.append(_give(player_data, key, random.choice(options), 1))
        _medals(player_data, key)
    progress["current"] += 1
    state["dailyJudgeTimes"] -= 1
    progress["votes"] += 1
    progress["pick"] = {"seq": seq, "picked": picked, "items": items}
    refresh_opening_missions(player_data)
    return {"items": items}


def _score(stage, car, summary, battle_data=None):
    """Local scoring for the two solo courses, pending calibration from native finishes."""
    if battle_data is not None:
        summary.setdefault("battleData", battle_data)
    rules = const_json_loader[RULES]
    course, scale = rules["race"][stage], rules["score"]
    stats = battle_stats(summary)
    blocked = condition_stats(summary)["enemy_1265_durcar", "blocked"]
    damage = int(float(stats.get("totalDamage") or 0) / course["damageStep"])
    performance = max(0, min(scale["damageCap"], damage) - blocked * scale["blockedPenalty"])
    expression = sum(_parts()[item]["showScores"] for item in car.values() if item)
    operation = 0
    if elapsed := int(stats.get("fixedPlayTime") or 0):
        remaining = max(0, course["seconds"] - elapsed / scale["ticksPerSecond"])
        operation = int(scale["timeCap"] * remaining / course["seconds"])
    total = performance + expression + operation
    level = 1 + sum(total >= threshold for _, threshold in course["grades"])
    return {"performance": performance, "expression": expression, "operation": operation, "level": level}, total


@router.post("/retro/typeAct20side/competitionStart")
@player_data_decorator
async def retro_competition_start(player_data, request: Request):
    payload = await json_payload(request)
    return start_archive_battle(player_data, RETRO_RACE, payload["stageId"], car=payload["car"])


@router.post("/retro/typeAct20side/competitionFinish")
@player_data_decorator
async def retro_competition_finish(player_data, request: Request):
    payload = await json_payload(request)
    attempt, summary = archive_battle_result(player_data, RETRO_RACE, payload)
    if attempt is None:
        return summary
    result, total = _score(attempt["stageId"], attempt["car"], summary, payload.get("battleData"))
    del player_data.extra_save.save_obj[RETRO_RACE]
    return {**result, "total": total, "isNew": False}


@event.post("/competitionStart")
@player_data_decorator
async def competition_start(player_data, request: Request):
    payload = await json_payload(request)
    key = _open(player_data, payload)
    stage = payload["stageId"]
    bag = _progress(player_data, key)["car"]["accessories"]
    if stage not in _constants()["spStageIds"].copy() or len(bag) < _constants()["spLevelUnlockItemCnt"]:
        raise refused("自走车专用赛道尚未解锁")
    return start_archive_battle(player_data, RACE, stage, activityId=key, car=_car(player_data, key, payload))


@event.post("/competitionFinish")
@player_data_decorator
async def competition_finish(player_data, request: Request):
    payload = await json_payload(request)
    attempt = player_data.extra_save.save_obj.get(RACE)
    summary = decode_battle_log(player_data, payload["data"])
    if not attempt or attempt["activityId"] != payload["activityId"] or attempt["battleId"] != summary.get("battleId"):
        raise refused("未找到这场比赛")
    if "response" in attempt:
        return attempt["response"]
    key, stage, car = attempt["activityId"], attempt["stageId"], attempt["car"]
    result, total = _score(stage, car, summary, payload.get("battleData"))
    records = _state(player_data, key)["entertainmentCompetition"]
    better = stage not in records or total > sum(records[stage][field] for field in ("performance", "expression", "operation"))
    if better:
        records[stage] = result
    _record_car(player_data, key, car, stage)
    attempt["response"] = {**result, "total": total, "isNew": better}
    return attempt["response"]


def _battle_counted(player_data, attempt, summary, response, first_complete):
    key = attempt.get("sideStoryActivityId")
    if key not in ACTIVITY_IDS or attempt["practice"]:
        return
    stage, rank = attempt["stageId"], attempt["completeState"]
    if stage == _constants()["carItemUnlockStageId"] and attempt.get("firstClear"):
        push(response, message("unlockCarFactory", {}))
    missions = _progress(player_data, key)["missions"]
    for mid, template, params in _missions(key):
        if template == "StageWithEnemyKill" and stage == params[1]:
            state = _state(player_data, key)
            state["campaignCnt"] = max(state["campaignCnt"], summary.get("killCnt") or 0)
        elif template == "CompleteStageAct" and stage in params[1].split("^"):
            required = int(params[3]) if len(params) > 3 else STAGE_STATES["PASS"]
            if rank >= required:
                missions[mid] = missions.get(mid, 0) + attempt.get("settledBattleTimes", 1)
        elif template in ("CompleteStageSimpleAtLeastId", "CompleteStageSimpleAtMostId") and stage == params[2]:
            if rank < int(params[1]):
                continue
            value = condition_stats(summary)[params[3], params[4]]
            if template == "CompleteStageSimpleAtLeastId":
                met = value >= int(params[5])
            else:
                met = isinstance(battle_stats(summary).get("extraBattleInfo"), dict) and value <= int(params[5])
            if met:
                missions[mid] = 1


def _mission_progress(player_data, rule, key, stages):
    progress = _progress(player_data, key)
    params, template = rule["param"], rule["template"]
    if template == "StageWithEnemyKill":
        return int(params[2]), _state(player_data, key)["campaignCnt"]
    if template == "Act20sideApprovalCar":
        return int(params[1]), progress["votes"]
    if template == "Act20sideSeekAccessories":
        return int(params[1]), _state(player_data, key)["actBase"]["milestone"]["got"]
    if template == "Act20sideGainAccessories":
        return int(params[2]), len(progress["car"]["accessories"].keys() & set(params[1].split(";")))
    if template in ("Act20sidePassStageWithCar", "Act20sideConfirmExhiCar", "CompleteStageAct",
                    "CompleteStageSimpleAtLeastId", "CompleteStageSimpleAtMostId"):
        target = int(params[2]) if template == "CompleteStageAct" else 1
        return target, progress["missions"].get(rule["id"], 0)


def _allowed(key, reward):
    if reward["type"] == PART:
        return reward["id"] in _parts()
    return reward["id"] == side_story_token_id(key)


def _grant(player_data, key, reward):
    if reward["type"] == PART:
        _give(player_data, key, reward["id"], reward["count"])
        _medals(player_data, key)
    else:
        grant_side_story_token(player_data, reward["id"], reward["count"], key)


def _claimed(player_data, key):
    if getattr(player_data, "car_changed", False):
        refresh_opening_missions(player_data)


router.include_router(event)
ENTRY = SideStoryPlay(
    id=ACTIVITY_TYPE, keys=ACTIVITY_IDS, router=router, refresh=refresh, project=_project, coin_field=None,
    battle_counted=_battle_counted, medal_templates=MEDALS, limits_reset=reset_day,
    missions=MissionPlay(progress=_mission_progress, counts_stage_clears=True, extra_item_types=frozenset({PART}),
                         item_allowed=_allowed, grant_item=_grant, claimed=_claimed),
)
