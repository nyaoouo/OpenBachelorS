import logging
from datetime import UTC, datetime, timedelta, timezone

from ..const.filepath import CHARACTER_TABLE, ITEM_TABLE, RES_EXCEL_DIRPATH
from .const_json_loader import const_json_loader
from .opening_mission import grant_mission_reward, record_opening_mission_progress
from .opening_side_story_reopen import reopened_battle_end
from .operator_reward import award_opening_operator


logger = logging.getLogger(__name__)
SHOP_MONTHS = "opening_shop_months"
SHOP_CLIENT_TABLE = RES_EXCEL_DIRPATH + "shop_client_table.json"
MONTHLY_RESET_OFFSET = 4 * 3600
CN_TIME = timezone(timedelta(hours=8))
# 推断 from PRTS 采购中心/凭证交易所 rev 451223: pair added 11/01 (12:00 per the 2026 announcement), 4★ 150 then 5★ 600, limit 6
CONTRACT_PAIRS = (
    (2019, "char_355_ethan", "char_275_breeze"),
    (2021, "char_4004_pudd", "char_449_glider"),
    (2022, "char_4063_quartz", "char_466_qanik"),
    (2023, "char_4100_caper", "char_499_kaitou"),
    (2024, "char_4165_ctrail", "char_4148_philae"),
    (2025, "char_4051_akkord", "char_394_hadiya"),
    (2026, "char_4170_hdbell", "char_4169_caledo"),
)
CONTRACT_PRICES = (150, 600)
CONTRACT_LIMIT = 6
# 推断 from the same page: 通用信物 batch 05 since 2026/05/01 04:00, 1 per purchase (empty icon count), limit 4
TOKEN_BATCH_05_START = int(datetime(2026, 5, 1, 4, tzinfo=CN_TIME).timestamp())
TOKEN_BATCH_05 = (
    ("tier4_pioneer", 45), ("tier4_guard", 45), ("tier4_supporter", 45), ("tier4_special", 45),
    ("tier5_caster", 180), ("tier5_medic", 180),
    ("tier6_sniper", 720), ("tier6_tank", 720),
)
TOKEN_LIMIT = 4
# Contract and token counts last for the stock; every other ES row resets monthly
KEPT_ES_GOOD_PREFIXES = ("ES_char_", "ES_token_")
SIDE_STORY_REOPEN_CAROUSELS = {
    ("FURNSHOP", "mfsRoom_2026"),
    ("GIFTPACKAGE", "GP_Once_524"),
    ("GIFTPACKAGE", "GP_Once_525"),
}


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
            if (command, good_id) in SIDE_STORY_REOPEN_CAROUSELS:
                end = reopened_battle_end(end)
            if timestamp is None or start <= timestamp <= end:
                return start, end
    return None


def opening_shop_month(timestamp):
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


def opening_contract_goods(timestamp):
    goods = []
    characters = const_json_loader[CHARACTER_TABLE]
    for number, (year, *char_ids) in enumerate(CONTRACT_PAIRS):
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


def opening_token_goods(timestamp):
    # PERM like 芯片助剂: the batch end date is unknown and counts are never reset
    if timestamp < TOKEN_BATCH_05_START:
        return []
    return [
        _good(
            f"ES_token_05_{item_id}", const_json_loader[ITEM_TABLE]["items"][item_id]["name"], price,
            21 + number, TOKEN_LIMIT, {"id": item_id, "count": 1, "type": "MATERIAL"}, -1, 1,
        )
        for number, (item_id, price) in enumerate(TOKEN_BATCH_05)
    ]


def opening_extra_goods(timestamp):
    start = opening_shop_month(timestamp) + MONTHLY_RESET_OFFSET
    end = opening_shop_month(start + 32 * 86400) - 1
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
            "availCount": 4,
            "item": {"id": "mod_unlock_token", "count": 1, "type": "MATERIAL"},
            "newFlagTimeStamp": -1,
            "goodEndTime": end,
            "shopType": 2,
        },
        *opening_contract_goods(timestamp),
        *opening_token_goods(timestamp),
    ]


def refresh_opening_shop(player_data, category, timestamp):
    shop = player_data["shop"]
    months = player_data.extra_save.save_obj.setdefault(SHOP_MONTHS, {})
    month = opening_shop_month(timestamp)
    if category not in shop:
        shop[category] = {"info": []}
    if months.get(category) != month:
        shop[category]["info"] = [
            entry for entry in shop[category]["info"].copy()
            if category == "ES" and entry["id"].startswith(KEPT_ES_GOOD_PREFIXES)
        ]
        months[category] = month
    return shop[category]


def opening_good_remaining(shop, good):
    limit = good["availCount"]
    if limit < 0:
        return limit
    bought = next(
        (entry["count"] for entry in shop["info"].copy() if entry["id"] == good["goodId"]),
        0,
    )
    return max(0, limit - bought)


def get_opening_low_groups(shop, catalog):
    counts = {entry["id"]: entry["count"] for entry in shop["info"].copy()}
    spent = sum(good["price"] * counts.get(good["goodId"], 0) for good in catalog["goodList"])
    return {
        group["groupId"] for group in catalog["groupsInfo"]
        if spent >= group["lggThreshold"]
    }


def buy_opening_good(player_data, category, goods, good_id, count, timestamp):
    shop = refresh_opening_shop(player_data, category, timestamp)
    good = next((row for row in goods if row["goodId"] == good_id), None)
    if good is None or count <= 0:
        return {"result": 1, "error": "Unknown shop good"}
    remaining = opening_good_remaining(shop, good)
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
    return {"result": 0, "items": items}
