import logging
from datetime import UTC, datetime, timedelta, timezone

from ..const.filepath import CHARACTER_TABLE, ITEM_TABLE, RES_EXCEL_DIRPATH
from ..util.const_json_loader import const_json_loader
from ..mission.missions import grant_mission_reward, record_opening_mission_progress
from ..push_message import message, push
from ..side_story.reopen import reopened_battle_end
from ..user.operator_reward import award_opening_operator


logger = logging.getLogger(__name__)
SHOP_MONTHS = "opening_shop_months"
SHOP_CLIENT_TABLE = RES_EXCEL_DIRPATH + "shop_client_table.json"
MONTHLY_RESET_OFFSET = 4 * 3600
VOUCHER_DATA = "data/opening_voucher_shop.json"
LOW_GOODS = "data/low_shop.json"
CN_TIME = timezone(timedelta(hours=8))
# Each contractPairs row of VOUCHER_DATA is (year, 4★, 5★), on sale from that 11/01 12:00.
CONTRACT_PRICES = (150, 600)
CONTRACT_LIMIT = 6
# Local shelf (user, 2026-12-23): every class of the tokens, whose official batches hold a few classes at a time.
TOKEN_PRICES = {"tier4": 45, "tier5": 180, "tier6": 720}
TOKEN_CLASSES = ("pioneer", "guard", "tank", "sniper", "caster", "medic", "supporter", "special")
# Sold without a limit; operators, outfits, Orundum and headhunting goods keep the official one.
UNLIMITED_ITEM_TYPES = ("MATERIAL", "CARD_EXP", "GOLD", "TKT_RECRUIT")
# Contract counts last for the stock; every other ES row resets monthly
KEPT_ES_GOOD_PREFIX = "ES_char_"


def local_limit(item, official):
    return -1 if item["type"] in UNLIMITED_ITEM_TYPES else official


def shop_carousel_window(command, good_id, timestamp=None):
    for _, carousel in const_json_loader[SHOP_CLIENT_TABLE]["carousels"] or ():
        for _, item in carousel["items"] or ():
            if "cmd" not in item or "param1" not in item or item["cmd"] != command or item["param1"] != good_id:
                continue
            if "startTime" not in item or "endTime" not in item:
                continue
            start, end = item["startTime"], item["endTime"]
            if type(start) is not int or type(end) is not int or not 0 <= start <= end:
                continue
            end = reopened_battle_end(start, end)
            if timestamp is None or start <= timestamp <= end:
                return start, end
    return None


def shop_month(timestamp):
    current = datetime.fromtimestamp(timestamp + MONTHLY_RESET_OFFSET, UTC)
    start = datetime(current.year, current.month, 1, tzinfo=UTC)
    return int(start.timestamp()) - MONTHLY_RESET_OFFSET


def _good(good_id, name, price, slot, limit, item, end, shop_type):
    return {
        "goodId": good_id,
        "displayName": name,
        "originPrice": price,
        "price": price,
        "discount": 0,
        "slotId": slot,
        "availCount": limit,
        "item": item,
        "newFlagTimeStamp": -1,
        "goodEndTime": end,
        "shopType": shop_type,
    }


def extra_contract_goods(timestamp):
    goods = []
    characters = const_json_loader[CHARACTER_TABLE]
    pairs = const_json_loader[VOUCHER_DATA]["contractPairs"].copy()
    for number, (year, *char_ids) in enumerate(pairs):
        if timestamp < int(datetime(year, 11, 1, 12, tzinfo=CN_TIME).timestamp()):
            continue
        for offset, (char_id, price) in enumerate(zip(char_ids, CONTRACT_PRICES)):
            if char_id not in characters:
                logger.warning("Skipping extra contract %s: current character definition is missing", char_id)
                continue
            goods.append(_good(
                f"ES_char_{char_id}", characters[char_id]["name"], price,
                2 * number + offset + 1, CONTRACT_LIMIT, {"id": char_id, "count": 1, "type": "CHAR"}, -1, 1,
            ))
    return goods


def token_goods():
    items = const_json_loader[ITEM_TABLE]["items"]
    tokens = [(f"{tier}_{kind}", price) for tier, price in TOKEN_PRICES.items() for kind in TOKEN_CLASSES]
    return [
        _good(
            f"ES_token_{item_id}", items[item_id]["name"], price, slot, -1,
            {"id": item_id, "count": 1, "type": "MATERIAL"}, -1, 1,
        )
        for slot, (item_id, price) in enumerate(tokens, 21)
    ]


def extra_goods(timestamp):
    return [
        {
            "goodId": "ES_xShdShopPerm1_3",
            "displayName": "芯片助剂",
            "originPrice": 90,
            "price": 90,
            "discount": 0,
            "slotId": 100,
            "availCount": -1,
            "item": {"id": "32001", "count": 1, "type": "MATERIAL"},
            "newFlagTimeStamp": -1,
            "goodEndTime": -1,
            "shopType": 1,
        },
        {
            "goodId": "ES_storyReviewCoin",
            "displayName": "事相碎片",
            "originPrice": 20,
            "price": 20,
            "discount": 0,
            "slotId": 101,
            "availCount": -1,
            "item": {"id": "STORY_REVIEW_COIN", "count": 1, "type": "MATERIAL"},
            "newFlagTimeStamp": -1,
            "goodEndTime": -1,
            "shopType": 1,
        },
        {
            "goodId": "ES_xShdShopMonth62_1",
            "displayName": "模组数据块",
            "originPrice": 120,
            "price": 120,
            "discount": 0,
            "slotId": 62,
            "availCount": -1,
            "item": {"id": "mod_unlock_token", "count": 1, "type": "MATERIAL"},
            "newFlagTimeStamp": -1,
            "goodEndTime": -1,
            "shopType": 1,
        },
        *extra_contract_goods(timestamp),
        *token_goods(),
    ]


def refresh_opening_shop(player_data, category, timestamp):
    shop = player_data["shop"]
    months = player_data.extra_save.save_obj.setdefault(SHOP_MONTHS, {})
    month = shop_month(timestamp)
    if category not in shop:
        shop[category] = {"info": []}
    if months.get(category) != month:
        shop[category]["info"] = [
            entry for entry in shop[category]["info"].copy()
            if category == "ES" and entry["id"].startswith(KEPT_ES_GOOD_PREFIX)
        ]
        months[category] = month
    if category == "LS":
        _refresh_low_progress(shop[category])
    return shop[category]


def good_remaining(shop, good):
    limit = good["availCount"]
    if limit < 0:
        return limit
    bought = next(
        (entry["count"] for entry in shop["info"].copy() if entry["id"] == good["goodId"]),
        0,
    )
    return max(0, limit - bought)


def ladder_state(shop, progress_id, step_count):
    """The state of a good sold in steps; the client finds the step by its order and reads count 1 as sold out."""
    if "progressInfo" not in shop:
        shop["progressInfo"] = {}
    progress = shop["progressInfo"]
    if progress_id not in progress:
        progress[progress_id] = {"order": 1, "count": 0}
    state = progress[progress_id]
    # Older versions counted every bought step and moved past the last one.
    order = min(state["order"], step_count)
    count = int(state["order"] > step_count or order == step_count and state["count"] == 1)
    if (state["order"], state["count"]) != (order, count):
        state["order"], state["count"] = order, count
    return state


def finish_ladder_step(state, step_count):
    if state["order"] < step_count:
        state["order"] += 1
    else:
        state["count"] = 1


def _low_progress(shop, catalog):
    counts = {entry["id"]: entry["count"] for entry in shop["info"].copy()}
    spent = sum(good["price"] * counts.get(good["goodId"], 0) for good in catalog["goodList"])
    groups = [
        group["groupId"] for group in catalog["groupsInfo"]
        if spent >= group["lggThreshold"]
    ]
    return spent, groups


def get_opening_low_groups(shop, catalog):
    _, groups = _low_progress(shop, catalog)
    return groups


def _refresh_low_progress(shop):
    # The client locks groups after curGroupId and draws progress from the monthly spend.
    spent, groups = _low_progress(shop, const_json_loader[LOW_GOODS].copy())
    if "curGroupId" not in shop or shop["curGroupId"] != groups[-1]:
        shop["curGroupId"] = groups[-1]
    if "lggCostTotal" not in shop or shop["lggCostTotal"] != spent:
        shop["lggCostTotal"] = spent
    return groups


def buy_opening_good(player_data, category, goods, good_id, count, timestamp):
    shop = refresh_opening_shop(player_data, category, timestamp)
    good = next((row for row in goods if row["goodId"] == good_id), None)
    if good is None or count <= 0:
        return {"result": 1, "error": "Unknown shop good"}
    remaining = good_remaining(shop, good)
    if remaining >= 0 and count > remaining:
        return {"result": 1, "error": "Good sold out"}
    if category == "ES":
        wallet, currency = player_data["inventory"], "4006"
    else:
        wallet, currency = player_data["status"], "lggShard"
    balance = wallet[currency] if currency in wallet else 0
    price = good["price"] * count
    if balance < price:
        return {"result": 1, "error": "Not enough currency"}
    wallet[currency] = balance - price
    items = []
    if good["item"]["type"] == "CHAR":
        for _ in range(count):
            reward = award_opening_operator(player_data, good["item"]["id"], timestamp)
            items.append({**good["item"], "charGet": reward})
    else:
        grant_mission_reward(player_data, good["item"], items, count)
    history = shop["info"].copy()
    entry = next((row for row in history if row["id"] == good_id), None)
    if entry is None:
        history.append({"id": good_id, "count": count})
    else:
        entry["count"] += count
    shop["info"] = history
    record_opening_mission_progress(player_data, "BuyShopItem", count)
    response = {"result": 0, "items": items}
    if category == "LS":
        previous = shop["curGroupId"]
        groups = _refresh_low_progress(shop)
        unlocked = groups[groups.index(previous) + 1:]
        if unlocked:
            push(response, message("unlockNewLowShopGroup", {"groups": unlocked}))
    return response
