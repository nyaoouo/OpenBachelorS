"""TYPE_ACT35SIDE 太阳甩在身后·复刻, 宝石铭刻 courses and graduation rewards."""

from collections import Counter

from fastapi import APIRouter, Depends, Request

from ..const.filepath import ACTIVITY_TABLE
from ..content.requests import json_payload, refused, require_opening_missions
from ..mission.missions import refresh_opening_missions
from ..push_message import message, push
from ..side_story.events import (
    current_side_story_battle_end, refresh_side_story_entry, side_story_can_enter, side_story_local_rewards,
    side_story_rewards_open,
)
from ..side_story.local_reopen import local_reopen_ids, local_reopen_record
from ..user.guide import STAGE_STATES
from ..util import run_random as random
from ..util.const_json_loader import const_json_loader
from ..util.faketime import faketime
from ..util.player_data import player_data_decorator
from .base import MilestonePlay, SideStoryPlay


ACTIVITY_TYPE = "TYPE_ACT35SIDE"
ACTIVITY_IDS = tuple(key for key in local_reopen_ids() if local_reopen_record(key).type == ACTIVITY_TYPE)
CARVING = "data/act35side_carving.json"
MEDAL = "Act35SideFinishCarving"
PURCHASES = "opening_act35side_purchases"
NONE, BUY, PROCESS, NEXT, SETTLE, INFO = range(6)
APPLY_CARD, RETURN_MATERIAL, ON_SETTLE_BUFF = range(3)
router = APIRouter(dependencies=[Depends(require_opening_missions)])


def _config(activity_id):
    return const_json_loader[ACTIVITY_TABLE]["activity"][ACTIVITY_TYPE][activity_id]


def _milestones(activity_id):
    return {
        row["mileStoneId"]: (row["needPointCnt"], [row["rewardItem"].copy()])
        for _, row in _config(activity_id)["mileStoneList"]
    }


def _available(player_data, config):
    stages = player_data["dungeon"]["stages"]
    stage = config["constData"]["unlockLevelId"]
    return stage in stages and stages[stage]["state"] >= STAGE_STATES["COMPLETE"]


def refresh(player_data, activity_id: str, timestamp: int) -> None:
    state = player_data["activity"][ACTIVITY_TYPE][activity_id]
    config = _config(activity_id)
    if "unlock" not in state:
        state["favorList"] = side_story_local_rewards(activity_id)["favorOperators"].copy()
        state["campaignCnt"] = 0
        state["carving"] = None
        state["milestone"] = {"point": 0, "got": []}
        state["record"] = {}
        state["unlock"] = {}
    for key, course in config["challengeDataMap"]:
        previous = course["preposedChallengeId"]
        ready = not previous or (
            previous in state["record"] and state["record"][previous] >= config["challengeDataMap"][previous]["passRound"]
        )
        if key not in state["unlock"] or not state["unlock"][key]:
            state["unlock"][key] = int(ready and timestamp >= course["openTime"])


def _story_finished(player_data, stage_id, response, timestamp):
    for activity_id in ACTIVITY_IDS:
        if stage_id == _config(activity_id)["constData"]["unlockLevelId"] and side_story_rewards_open(timestamp, activity_id):
            push(response, message("act35sideUnlockCarving", {"actId": activity_id}))


def _open(player_data, payload, *expected):
    activity_id = payload.get("activityId")
    now = int(faketime())
    end = current_side_story_battle_end(activity_id) if activity_id in ACTIVITY_IDS else None
    if end is None or now > end or not side_story_rewards_open(now, activity_id) or not side_story_can_enter(player_data):
        raise refused("宝石铭刻课程已结束")
    config = _config(activity_id)
    if not _available(player_data, config):
        raise refused("宝石铭刻尚未开放")
    refresh_side_story_entry(player_data, now)
    state = player_data["activity"][ACTIVITY_TYPE][activity_id]
    game = state["carving"].copy() if state["carving"] is not None else None
    if (game["state"] if game else NONE) not in expected:
        raise refused("课程进度已变化")
    random.bind_mode(player_data, activity_id, "carving")
    return state, game, config, const_json_loader[CARVING].copy()


def _round(game, config):
    key = config["challengeDataMap"][game["id"]]["roundIdList"][game["round"] - 1]
    return config["roundDataMap"][key]


def _prices(shop, rules, bought):
    for good in shop["good"]:
        if good:
            good["price"] = 0 if shop["freeCardCnt"] else rules["firstPrice"] + rules["premium"] * bought


def _goods(game, config, rules, fixed):
    if fixed is not None:
        return list(fixed)
    if game["id"] == rules["allMax"]:
        return []
    limit = rules["restricted"]
    candidates = {}
    for key, row in config["cardDataMap"]:
        if game["card"].get(key, 0) >= config["constData"]["cardMaxLevel"]:
            continue
        if game["id"] == limit["challenge"] and key == limit["card"] and game["slotCnt"] < limit["slots"]:
            continue
        if game["round"] == 1 and row["rank"] > 1:
            continue
        candidates[key] = rules["rankWeights"][row["rank"] - 1]
    goods = []
    while candidates and len(goods) < config["constData"]["cardRefreshNum"]:
        key = random.choices(list(candidates), weights=list(candidates.values()))[0]
        goods.append(key)
        del candidates[key]
    return goods


def _shelf(game, config, rules, fixed=None, bought=0):
    shop = game["shop"]
    shop["good"] = [{"id": key, "price": 0} for key in _goods(game, config, rules, fixed)]
    _prices(shop, rules, bought)


def _prepare(game, config, rules):
    row = _round(game, config)
    shop = rules["shop"]
    if row["isMaterialRandom"]:
        weights = shop["rawMaterials"]
        counts = Counter(random.choices(list(weights), weights=list(weights.values()), k=shop["rawCount"]))
        game["material"] = {key: counts[key] for key in weights}
    else:
        game["material"] = row["fixedMaterialList"].copy()
    for key, (start, _) in rules["tasks"].items():
        if start == game["round"] and key.startswith("task_" + game["id"].split("_")[1] + "_"):
            game["mission"] = {"id": key, "progress": [0, config["taskDataMap"][key]["materialNum"]]}
    fixed = shop["fixed"].get(row["roundId"])
    free = shop["free"].get(game["id"], [])
    slots = game["slotCnt"]
    values = config["constData"]
    game["roundCoinAdd"] = 0
    game["shop"] = {
        "coin": game["shop"]["coin"], "freeCardCnt": free[game["round"] - 1] if game["round"] <= len(free) else 0,
        "refreshPrice": -1 if game["id"] == shop["allMax"] else shop["fixedRefresh"] if fixed else shop["refreshPrice"],
        "slotPrice": -1 if slots == values["maxSlotCnt"] else shop["slotPrices"][slots - values["initSlotCnt"]],
    }
    _shelf(game, config, shop, fixed)


@router.post("/activity/act35side/create")
@player_data_decorator
async def activity_act35side_create(player_data, request: Request):
    payload = await json_payload(request)
    state, _, config, rules = _open(player_data, payload, NONE)
    key = payload["challengeId"]
    if key not in state["unlock"] or not state["unlock"][key]:
        raise refused("课程尚未解锁")
    random.restart_mode(player_data, payload["activityId"])
    player_data.extra_save.save_obj[PURCHASES] = 0
    cards = {}
    if key == rules["shop"]["allMax"]:
        cards = {card: config["constData"]["cardMaxLevel"] for card, _ in config["cardDataMap"]}
    game = {
        "id": key, "round": 1, "score": 0, "state": INFO, "shop": {"coin": 0},
        "slotCnt": config["constData"]["initSlotCnt"], "card": cards, "mission": None,
    }
    _prepare(game, config, rules)
    state["carving"] = game
    return {}


@router.post("/activity/act35side/toBuy")
@player_data_decorator
async def activity_act35side_toBuy(player_data, request: Request):
    state, _, _, _ = _open(player_data, await json_payload(request), INFO)
    state["carving"]["state"] = BUY
    return {}


@router.post("/activity/act35side/refreshShop")
@player_data_decorator
async def activity_act35side_refreshShop(player_data, request: Request):
    state, game, config, rules = _open(player_data, await json_payload(request), BUY)
    shop = game["shop"]
    if shop["refreshPrice"] < 0 or shop["coin"] < shop["refreshPrice"]:
        raise refused("当前无法刷新工艺")
    shop["coin"] -= shop["refreshPrice"]
    _shelf(game, config, rules["shop"], bought=player_data.extra_save.save_obj[PURCHASES])
    state["carving"] = game
    return {}


@router.post("/activity/act35side/buyCard")
@player_data_decorator
async def activity_act35side_buyCard(player_data, request: Request):
    payload = await json_payload(request)
    state, game, config, rules = _open(player_data, payload, BUY)
    shop, slot = game["shop"], payload["slot"]
    good = shop["good"][slot]
    if not good or shop["coin"] < good["price"]:
        raise refused("当前无法购买该工艺")
    shop["coin"] -= good["price"]
    shop["freeCardCnt"] = max(0, shop["freeCardCnt"] - 1)
    shop["good"][slot] = None
    key = good["id"]
    game["card"][key] = game["card"].get(key, 0) + 1
    player_data.extra_save.save_obj[PURCHASES] += 1
    _prices(shop, rules["shop"], player_data.extra_save.save_obj[PURCHASES])
    state["carving"] = game
    return {}


@router.post("/activity/act35side/buySlot")
@player_data_decorator
async def activity_act35side_buySlot(player_data, request: Request):
    state, game, _, _ = _open(player_data, await json_payload(request), BUY)
    shop = game["shop"]
    if shop["slotPrice"] < 0 or shop["coin"] < shop["slotPrice"]:
        raise refused("当前无法扩展操作台")
    shop["coin"] -= shop["slotPrice"]
    shop["slotPrice"] = -1
    game["slotCnt"] += 1
    state["carving"] = game
    return {}


@router.post("/activity/act35side/toProcess")
@player_data_decorator
async def activity_act35side_toProcess(player_data, request: Request):
    state, game, _, _ = _open(player_data, await json_payload(request), BUY)
    if game["shop"]["freeCardCnt"]:
        raise refused("还有免费工艺可选")
    state["carving"]["state"] = PROCESS
    return {}


def _apply(stock, recipe, key, level):
    inputs = {row["materialId"]: row["count"] for row in recipe["inputMaterialList"]}
    outputs = recipe["outputMaterialList"]
    if key.startswith("card_leaf_"):
        source, = inputs
        total = stock.pop(source, 0)
        leaf = (total * outputs[0]["count"] + inputs[source] - 1) // inputs[source]
        stock[outputs[0]["materialId"]] += leaf
        stock["material_sand"] += total - leaf
        if level == 3:
            stock["material_sand"] += leaf * (1 if key == "card_leaf_1" else 2)
        return

    balance = key in ("card_clst_1", "card_clst_3") and level >= 2 or key == "card_clst_2" and level == 3
    if balance and all(stock[item] for item in inputs):
        amount = (sum(stock.pop(item) for item in inputs) + 1) // 2
    else:
        amount = min(stock[item] // count for item, count in inputs.items())
        for item, count in inputs.items():
            stock[item] -= count * amount
    if key == "card_fire_1" and level == 3 or key == "card_fire_2" and level >= 2:
        amount *= 2
    elif key == "card_fire_3" and level >= 2:
        amount = (12 * amount + 4) // 5
    for row in outputs:
        stock[row["materialId"]] += amount * row["count"]


def _frames(game, config, cards):
    hand = game["card"]
    automatic = [key for key, level in (("card_fire_1", 2), ("card_fire_2", 3), ("card_fire_3", 3))
                 if hand.get(key, 0) >= level]
    placed = [key for key in cards if key and key not in automatic]
    if len(placed) > game["slotCnt"] or len(set(placed)) != len(placed) or not all(key in hand for key in placed):
        raise refused("工艺配置已变化")
    stock = Counter(game["material"])
    ratings = {key: row["materialRating"] for key, row in config["materialDataMap"]}
    frames = []
    bonus = 0

    def emit(kind, key):
        product = {item: count for item, count in stock.items() if count}
        score = game["score"] + bonus + sum(count * ratings[item] for item, count in product.items())
        frames.append({"type": kind, "card": key, "product": product, "score": score})

    for key in automatic + placed:
        level = hand[key]
        recipe = config["cardDataMap"][key]["levelDataList"][level - 1]
        _apply(stock, recipe.copy(), key, level)
        emit(APPLY_CARD, key)
    emit(RETURN_MATERIAL, "")
    for key in placed:
        level = hand[key]
        if key == "card_fire_4" and level >= 2:
            bonus += (game["slotCnt"] - len(placed)) * (1500 if level == 2 else 5000)
        elif key == "card_clst_1" and level == 3 or key == "card_clst_2" and level >= 2:
            for item in ratings:
                if item.startswith("material_clst_"):
                    ratings[item] += 5 if key == "card_clst_1" else 15
        elif key == "card_clst_3" and level == 3 and len(+stock) == 1:
            bonus += 100 * stock[config["constData"]["bonusMaterialId"]]
        elif key == "card_sand_3" and level == 3:
            ratings["material_sand"] += 1
        else:
            continue
        emit(ON_SETTLE_BUFF, key)
    return frames, placed


def _advance_task(game, config, product):
    task = game["mission"]
    if task is None:
        return 0
    row = config["taskDataMap"][task["id"]]
    done, target = task["progress"]
    if done >= target:
        return 0
    done += product.get(row["materialId"], 0)
    task["progress"][0] = min(done, target)
    return row["passTaskCoin"] if done >= target else 0


@router.post("/activity/act35side/process")
@player_data_decorator
async def activity_act35side_process(player_data, request: Request):
    payload = await json_payload(request)
    state, game, config, rules = _open(player_data, payload, PROCESS)
    frames, placed = _frames(game, config, payload["cards"])
    game["score"] = frames[-1]["score"]
    extra = _advance_task(game, config, frames[-1]["product"])
    row = _round(game, config)
    passed = game["score"] >= row["roundPassRating"]
    game["roundCoinAdd"] = extra + (row["passRoundCoin"] if passed else 0)
    game["shop"]["coin"] += game["roundCoinAdd"]
    last = game["round"] == len(config["challengeDataMap"][game["id"]]["roundIdList"])
    game["state"] = NEXT if passed and not last else SETTLE
    state["carving"] = game
    if game["id"] in rules["shop"]["consume"]:
        # Assigning a dictionary merges keys, so report consumed cards as deletions.
        for key in placed:
            del state["carving"]["card"][key]
    return {"score": game["score"], "isTaskFinished": bool(extra), "frames": frames}


@router.post("/activity/act35side/nextRound")
@player_data_decorator
async def activity_act35side_nextRound(player_data, request: Request):
    state, game, config, rules = _open(player_data, await json_payload(request), NEXT)
    task = game["mission"]
    if task and (task["progress"][0] >= task["progress"][1] or game["round"] >= rules["tasks"][task["id"]][1]):
        game["mission"] = None
    game["round"] += 1
    player_data.extra_save.save_obj[PURCHASES] = 0
    game["state"] = BUY
    _prepare(game, config, rules)
    state["carving"] = game
    return {}


def _medals(player_data, activity_id, state, config, now):
    from ..medals.activity import award_opening_side_story_medal, medal_activity_basic
    from ..medals.activity_battle import battle_medal_rules, publish_counter_progress

    count = sum(value >= config["challengeDataMap"][key]["passRound"] for key, value in state["record"])
    activity = medal_activity_basic(activity_id)
    for rule in battle_medal_rules(activity, {MEDAL}):
        target = int(rule["unlockParam"][1])
        if count < target:
            publish_counter_progress(player_data, activity, rule, now, count, target)
        else:
            award_opening_side_story_medal(player_data, rule, now, activity_id=activity_id)
    refresh_opening_missions(player_data)


@router.post("/activity/act35side/settle")
@player_data_decorator
async def activity_act35side_settle(player_data, request: Request):
    payload = await json_payload(request)
    state, game, config, rules = _open(player_data, payload, INFO, BUY, PROCESS, NEXT, SETTLE)
    key = game["id"]
    course = config["challengeDataMap"][key]
    passed = game["round"] - 1
    if game["state"] in (NEXT, SETTLE) and game["score"] >= _round(game, config)["roundPassRating"]:
        passed += 1
    old = state["record"][key] if key in state["record"] else 0
    best = max(old, passed)
    points = rules["roundPoints"]
    stage = course["passRoundScore"] if old < course["passRound"] <= best else 0
    gained = sum(points[min(i, len(points) - 1)] for i in range(old, best))
    before = state["milestone"]["point"]
    after = before + stage + gained
    state["milestone"]["point"] = after
    state["record"][key] = best
    state["carving"] = None
    player_data.extra_save.save_obj.pop(PURCHASES, None)
    now = int(faketime())
    refresh(player_data, payload["activityId"], now)
    _medals(player_data, payload["activityId"], state, config, now)
    return {
        "challengeId": key, "score": game["score"], "oldRound": old, "newRound": passed,
        "pointStage": stage, "pointRound": gained, "pointBefore": before, "pointAfter": after,
    }


ENTRY = SideStoryPlay(
    id=ACTIVITY_TYPE, keys=ACTIVITY_IDS, refresh=refresh, router=router, story_finished=_story_finished,
    milestones=MilestonePlay(rows=_milestones), medal_templates=frozenset({MEDAL}),
)
