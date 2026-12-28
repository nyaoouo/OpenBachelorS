"""TYPE_ACT27SIDE 火山旅梦·复刻, 汐斯塔风情街 trading days and rewards."""

from fastapi import APIRouter, Depends, Request

from ..const.filepath import ACTIVITY_TABLE
from ..content.requests import json_payload, refused, require_opening_missions
from ..mission.missions import grant_mission_reward
from ..push_message import message, push
from ..side_story.events import (
    current_side_story_battle_end, refresh_side_story_entry, side_story_battle_activity, side_story_can_enter,
    side_story_local_rewards, side_story_rewards_open, side_story_shop_id, side_story_wallet, sync_side_story_coin,
)
from ..side_story.local_reopen import local_reopen_ids, local_reopen_record
from ..user.full_open import game_day
from ..user.guide import STAGE_STATES
from ..util import run_random as random
from ..util.const_json_loader import const_json_loader
from ..util.faketime import faketime
from ..util.player_data import player_data_decorator
from .base import MilestonePlay, MissionPlay, SideStoryPlay
from .common import condition_stats
from .milestones import POINT_MEDAL, point_medal


ACTIVITY_TYPE = "TYPE_ACT27SIDE"
ACTIVITY_IDS = tuple(key for key in local_reopen_ids() if local_reopen_record(key).type == ACTIVITY_TYPE)
GROCERY = "data/act27side_grocery.json"
PROGRESS = "opening_act27side"
BEFORE_SALE, PURCHASE, SELL, BEFORE_SETTLE, AFTER_SETTLE = range(5)
GOODS = ("drinkId", "foodId", "souvenirId")
router = APIRouter(dependencies=[Depends(require_opening_missions)])


def _config(activity_id):
    return const_json_loader[ACTIVITY_TABLE]["activity"][ACTIVITY_TYPE][activity_id]


def _progress(player_data, activity_id):
    return player_data.extra_save.save_obj.setdefault(PROGRESS, {}).setdefault(activity_id, {})


def _milestones(activity_id):
    return {
        row["mileStoneId"]: (row["needPointCnt"], [row["rewardItem"].copy()])
        for _, row in _config(activity_id)["mileStoneList"]
    }


def _passed(player_data, stage):
    stages = player_data["dungeon"]["stages"]
    return not stage or stage in stages and stages[stage]["state"] >= STAGE_STATES["PASS"]


def _empty_sale():
    return {
        "stateSell": 0, "inquire": {"cur": 0, "max": 0}, "groupId": "", "buyers": {},
        "purchasesTmp": {}, "purchases": {}, "sellsTmp": {}, "sells": {},
    }


def _save_sale(state, sale):
    # Player dictionaries merge on assignment. Publish removals for yesterday's goods and expired previews.
    if "sale" in state:
        previous = state["sale"]
        for field in ("buyers", "purchasesTmp", "purchases", "sellsTmp", "sells"):
            for key in previous[field].copy().keys() - sale[field].keys():
                del previous[field][key]
    state["sale"] = sale


def refresh(player_data, activity_id, timestamp):
    coin = side_story_wallet(player_data, side_story_shop_id(activity_id))["coin"]
    state = sync_side_story_coin(player_data, coin, activity_id)
    if "signedIn" not in state:
        rules = const_json_loader[GROCERY]
        state["favorList"] = side_story_local_rewards(activity_id)["favorOperators"].copy()
        state["campaignCnt"] = 0
        state["milestone"] = {"point": rules["initialPoint"], "got": []}
        state["day"] = 0
        state["stock"] = {}
        state["reward"] = rules["reward"].copy()
        _save_sale(state, _empty_sale())
        state["state"] = BEFORE_SALE
        state["signedIn"] = False
    if not state["signedIn"]:
        return
    progress = _progress(player_data, activity_id)
    today = game_day(timestamp)
    if progress["date"] == today:
        return
    progress["date"] = today
    if state["state"] == AFTER_SETTLE:
        state["state"] = BEFORE_SALE
        state["signedIn"] = False
        _save_sale(state, _empty_sale())
    elif state["state"] in (PURCHASE, SELL):
        inquiry = state["sale"]["inquire"]
        inquiry["cur"] = inquiry["max"]


def _story_finished(player_data, stage_id, response, timestamp):
    for key in ACTIVITY_IDS:
        if stage_id == _config(key)["constData"]["stageId"] and side_story_rewards_open(timestamp, key):
            push(response, message("act27sideUnlockSale", {"activityId": key}))


def _battle_counted(player_data, attempt, summary, response, first_complete):
    key = side_story_battle_activity(attempt)
    if key not in ACTIVITY_IDS or attempt["practice"]:
        return
    stage = attempt["stageId"]
    if stage == const_json_loader[GROCERY]["campaignStage"] and type(summary.get("killCnt")) is int:
        state = player_data["activity"][ACTIVITY_TYPE][key]
        state["campaignCnt"] = max(state["campaignCnt"], summary["killCnt"])
    clear = attempt["completeState"]
    if clear < STAGE_STATES["PASS"]:
        return
    if first_complete and clear == STAGE_STATES["COMPLETE"]:
        for _, row in _config(key)["goodLaunchDataList"]:
            if row["stageId"] == stage and row["startTime"] <= faketime():
                push(response, message("act27sideUnlockLaunch", {"activityId": key, "groupId": row["groupId"]}))
    counts = condition_stats(summary)
    best = _progress(player_data, key).setdefault("missions", {})
    for _, rule in const_json_loader[ACTIVITY_TABLE]["missionData"]:
        if rule["missionGroup"] == key and rule["template"] == "CompleteStageCondition":
            _, rank, target, unit, stat, _ = rule["param"].copy()
            if stage == target and clear >= int(rank):
                best[rule["id"]] = max(best.get(rule["id"], 0), counts[unit, stat])


def _mission_progress(player_data, rule, activity_id, stages):
    if rule["template"] == "CompleteStageCondition":
        best = _progress(player_data, activity_id).get("missions", {})
        return int(rule["param"][5]), best.get(rule["id"], 0)


def _open(player_data, payload, expected):
    activity_id = payload["activityId"]
    now = int(faketime())
    end = current_side_story_battle_end(activity_id) if activity_id in ACTIVITY_IDS else None
    if end is None or now > end or not side_story_rewards_open(now, activity_id) or not side_story_can_enter(player_data):
        raise refused("汐斯塔风情街已打烊")
    config = _config(activity_id)
    if not _passed(player_data, config["constData"]["stageId"]):
        raise refused("汐斯塔风情街尚未解锁")
    refresh_side_story_entry(player_data, now)
    state = player_data["activity"][ACTIVITY_TYPE][activity_id]
    if state["state"] != expected:
        raise refused("营业进度已变化")
    return state, _progress(player_data, activity_id), config


def _goods(group):
    return [group[field] for field in GOODS]


def _current(sale, config):
    group = next(row for _, row in config["goodLaunchDataList"] if row["groupId"] == sale["groupId"])
    return _goods(group)[sale["stateSell"] - 1]


def _orders(bids, customers, constants):
    ranks = {shop: 1 + sum(other > bid for other in bids.values()) for shop, bid in bids.items()}
    pattern = "".join(map(str, sorted(ranks.values()))) + ("None" if len(bids) == 2 else "")
    gain = constants["gain" + pattern]
    return {shop: round(customers * gain[rank - 1] / len(bids)) for shop, rank in ranks.items()}


def _sales(offers, customers, prices, stock):
    weights = {shop: 15 - prices.index(price) for shop, price in offers.items()}
    total = max(sum(weights.values()), len(offers) * 10)
    return {shop: min(stock[shop], customers * weight // total) for shop, weight in weights.items()}


def _forecast(options, mine, rivals, revealed, field, calculate):
    # The two extreme rival offers bound each visible shop's quantity.
    rows = []
    for option in options:
        edges = []
        for limit in (options[0], options[-1]):
            submitted = {s: value if s in revealed else limit for s, value in rivals.items()}
            edges.append(calculate({**submitted, mine: option}))
        shops = {}
        for shop in edges[0]:
            if (shop != mine and shop not in revealed) or (field == "price" and not revealed):
                shops[shop] = []
            elif len(revealed) == len(rivals):
                shops[shop] = [edges[0][shop]]
            else:
                shops[shop] = sorted(edge[shop] for edge in edges)
        rows.append({field: option, "shops": shops})
    return rows


def _order_preview(sale, progress, config, key):
    constants = config["constData"]
    options = range(len(config["goodDataMap"][key]["purchasePrice"]))
    sale["purchasesTmp"][key] = _forecast(
        options, constants["playerShopId"], progress["bids"][key], sale["purchases"][key], "strategy",
        lambda bids: _orders(bids, sale["buyers"][key], constants),
    )


def _stock(progress, sale, key):
    carry = progress.get("carry", {}).get(key, {})
    return {shop: order["count"] + carry.get(shop, 0)
            for shop, order in sale["purchases"][key].items()}


def _sale_preview(sale, progress, config):
    key = _current(sale, config)
    prices = config["goodDataMap"][key]["sellingPriceList"].copy()
    stock = _stock(progress, sale, key)
    sale["sellsTmp"][key] = _forecast(
        prices, config["constData"]["playerShopId"], progress["prices"][key], sale["sells"][key], "price",
        lambda offers: _sales(offers, sale["buyers"][key], prices, stock),
    )


@router.post("/activity/act27side/nextDay")
@player_data_decorator
async def activity_act27side_next_day(player_data, request: Request):
    state, progress, _ = _open(player_data, await json_payload(request), BEFORE_SALE)
    if not state["signedIn"]:
        state["signedIn"] = True
        state["day"] += 1
        progress["date"] = game_day(int(faketime()))
    return {}


@router.post("/activity/act27side/saleStart")
@player_data_decorator
async def activity_act27side_sale_start(player_data, request: Request):
    payload = await json_payload(request)
    state, progress, config = _open(player_data, payload, BEFORE_SALE)
    if not state["signedIn"]:
        raise refused("请先进入营业日")
    random.bind_mode(player_data, payload["activityId"], "grocery")
    group = max((row for _, row in config["goodLaunchDataList"]
                 if row["startTime"] <= faketime() and _passed(player_data, row["stageId"])),
                key=lambda row: row["startTime"])
    rules = const_json_loader[GROCERY]
    points = state["milestone"]["point"]
    limit = rules["firstInquire"] if state["day"] == 1 else max(
        row["inquireCount"] for _, row in config["inquireDataList"] if row["mileStonePt"] <= points
    )
    traffic = rules["traffic"]
    goods = _goods(group)
    sale = _empty_sale()
    sale["inquire"] = {"cur": limit, "max": limit}
    sale["groupId"] = group["groupId"]
    sale["buyers"] = dict(zip(goods, traffic[min(state["day"], len(traffic)) - 1].copy()))
    progress["bids"], progress["prices"] = {}, {}
    for key in goods:
        row = config["goodDataMap"][key]
        rivals = [s for _, s in row["sellShopList"] if s != config["constData"]["playerShopId"]]
        progress["bids"][key] = {s: random.randrange(len(row["purchasePrice"])) for s in rivals}
        progress["prices"][key] = {s: random.choice(row["sellingPriceList"].copy()) for s in rivals}
        sale["purchases"][key] = {}
        sale["sells"][key] = {}
        _order_preview(sale, progress, config, key)
    _save_sale(state, sale)
    state["state"] = PURCHASE
    return {}


def _inquire(sale):
    if not sale["inquire"]["cur"]:
        raise refused("今日打探次数已用完")
    sale["inquire"]["cur"] -= 1


@router.post("/activity/act27side/inquirePurchase")
@player_data_decorator
async def activity_act27side_inquire_purchase(player_data, request: Request):
    payload = await json_payload(request)
    state, progress, config = _open(player_data, payload, PURCHASE)
    key, shop = payload["goodId"], payload["shopId"]
    sale = state["sale"].copy()
    if shop in sale["purchases"][key]:
        return {}
    _inquire(sale)
    sale["purchases"][key][shop] = {"strategy": progress["bids"][key][shop], "count": 0}
    _order_preview(sale, progress, config, key)
    _save_sale(state, sale)
    return {}


@router.post("/activity/act27side/purchase")
@player_data_decorator
async def activity_act27side_purchase(player_data, request: Request):
    payload = await json_payload(request)
    state, progress, config = _open(player_data, payload, PURCHASE)
    sale = state["sale"].copy()
    constants = config["constData"]
    group = next(row for _, row in config["goodLaunchDataList"] if row["groupId"] == sale["groupId"])
    for key, strategy in zip(_goods(group), payload["strategyIds"], strict=True):
        bids = {**progress["bids"][key], constants["playerShopId"]: strategy}
        counts = _orders(bids, sale["buyers"][key], constants)
        sale["purchases"][key] = {s: {"strategy": bid, "count": counts[s]} for s, bid in bids.items()}
    sale["purchasesTmp"] = {}
    sale["stateSell"] = 1
    _sale_preview(sale, progress, config)
    _save_sale(state, sale)
    state["state"] = SELL
    return {}


@router.post("/activity/act27side/inquireSell")
@player_data_decorator
async def activity_act27side_inquire_sell(player_data, request: Request):
    state, progress, config = _open(player_data, await json_payload(request), SELL)
    sale = state["sale"].copy()
    key = _current(sale, config)
    prices = progress["prices"][key]
    revealed = sale["sells"][key]
    if len(prices) == len(revealed):
        return {}
    _inquire(sale)
    shop = max((s for s in prices if s not in revealed), key=prices.get)
    revealed[shop] = {"price": prices[shop], "count": 0, "bonus": 0}
    _sale_preview(sale, progress, config)
    _save_sale(state, sale)
    return {}


@router.post("/activity/act27side/sell")
@player_data_decorator
async def activity_act27side_sell(player_data, request: Request):
    payload = await json_payload(request)
    state, progress, config = _open(player_data, payload, SELL)
    sale = state["sale"].copy()
    key = _current(sale, config)
    prices = config["goodDataMap"][key]["sellingPriceList"].copy()
    if payload["price"] not in prices:
        raise refused("当前商品已变化")
    offers = {**progress["prices"][key], config["constData"]["playerShopId"]: payload["price"]}
    counts = _sales(offers, sale["buyers"][key], prices, _stock(progress, sale, key))
    revenue = {shop: price * counts[shop] for shop, price in offers.items()}
    bonus = const_json_loader[GROCERY]["bonus"]
    for shop, gross in revenue.items():
        rank = sum(value > gross for value in revenue.values())
        sale["sells"][key][shop] = {"price": offers[shop], "count": counts[shop], "bonus": bonus[rank]}
    sale["sellsTmp"] = {}
    if sale["stateSell"] == len(GOODS):
        state["state"] = BEFORE_SETTLE
    else:
        sale["stateSell"] += 1
        _sale_preview(sale, progress, config)
    _save_sale(state, sale)
    return {}


@router.post("/activity/act27side/saleSettle")
@player_data_decorator
async def activity_act27side_sale_settle(player_data, request: Request):
    payload = await json_payload(request)
    state, progress, config = _open(player_data, payload, BEFORE_SETTLE)
    sale = state["sale"].copy()
    mine = config["constData"]["playerShopId"]
    before = state["milestone"]["point"]
    balance = before
    carry = {}
    for key, orders in sale["purchases"].items():
        good = config["goodDataMap"][key]
        sales = sale["sells"][key]
        sold = sales[mine]
        balance += sold["count"] * sold["price"] + sold["bonus"]
        balance -= orders[mine]["count"] * good["purchasePrice"][orders[mine]["strategy"]]
        if good["isPermanent"]:
            stock = _stock(progress, sale, key)
            carry[key] = {s: stock[s] - row["count"] for s, row in sales.items()}
    progress["carry"] = carry
    state["stock"] = {key: amounts[mine] for key, amounts in carry.items()}
    state["milestone"]["point"] = balance
    state["state"] = AFTER_SETTLE
    rewards = []
    grant_mission_reward(player_data, state["reward"].copy(), rewards)
    point_medal(player_data, payload["activityId"], balance)
    return {"pointPrev": before, "rewards": rewards}


ENTRY = SideStoryPlay(
    id=ACTIVITY_TYPE, keys=ACTIVITY_IDS, refresh=refresh, router=router, story_finished=_story_finished,
    battle_counted=_battle_counted, missions=MissionPlay(progress=_mission_progress),
    milestones=MilestonePlay(rows=_milestones), medal_templates=frozenset({POINT_MEDAL}),
)
