from collections import Counter
from datetime import UTC, datetime
from random import Random

from ..const.filepath import CHARACTER_TABLE
from ..util.const_json_loader import const_json_loader
from ..util.gacha_schedule import SHOP_CLIENT_TABLE
from ..mission.missions import (
    CREDIT_SHOP_PURCHASE,
    DAY_SECONDS,
    ITEM_TABLE,
    grant_mission_reward,
    opening_mission_day,
    refresh_opening_missions,
)
from ..util.profile_store import opening_profile_id
from .goods import opening_good_remaining


DAILY_CONTRACT = "opening_daily_credit_contract"
CONTRACT_PRICES = {
    "creditGroup1": (100, 120, 140, 160, 180, 200),
    "creditGroup2": (200, 240, 300),
}
# The 25 goods and prices equal PRTS 采购中心 "所有可能出现的物资与价格" (revid 434045).
REGULAR_CREDIT_GOODS = (
    ("4001", 1800, 100), ("4001", 3600, 200),
    ("2001", 9, 100), ("2002", 9, 200),
    ("3401", 20, 160), ("3401", 25, 200),
    ("3301", 5, 160), ("3302", 3, 200),
    ("7001", 1, 160), ("7002", 1, 160),
    ("3112", 5, 160), ("3113", 3, 200), ("3003", 6, 160),
    ("30011", 2, 80), ("30021", 2, 100), ("30031", 2, 100),
    ("30041", 2, 120), ("30051", 2, 120), ("30061", 2, 160),
    ("30012", 3, 200), ("30022", 2, 200), ("30032", 2, 200),
    ("30042", 2, 240), ("30052", 2, 240), ("30062", 1, 160),
)
# PRTS 采购中心 (revid 434045): -95% only on these goods, -99% only on these; the weights are 推断.
RARE_DISCOUNT_GOODS = {
    95: {("4001", 1800), ("2001", 9)},
    99: {("4001", 3600), ("2002", 9)},
}
DISCOUNT_TIERS = (50, 75, 95, 99)
# 推断: the page only calls -95% / -99% "低概率"; 50 and 75 keep their old equal odds.
DISCOUNT_WEIGHTS = (50, 50, 2, 2)


def refresh_opening_credit_shop(player_data, timestamp):
    day = opening_mission_day(timestamp)
    date = datetime.fromtimestamp(day * DAY_SECONDS, UTC)
    shop_id = f"SOCIAL{date:%Y%m%d}"
    shops = player_data["shop"]
    if "SOCIAL" not in shops:
        shops["SOCIAL"] = {"info": [], "costSocialPoint": 0, "charPurchase": {}}
    shop = shops["SOCIAL"]
    previous_id = shop["curShopId"] if "curShopId" in shop else None
    if (
        isinstance(previous_id, str) and previous_id.startswith("SOCIAL")
        and len(previous_id) == len(shop_id) and previous_id[6:].isdigit()
    ):
        shop_id = max(shop_id, previous_id)
    if previous_id != shop_id:
        shop["curShopId"] = shop_id
        shop["info"] = []
    elif "info" not in shop:
        shop["info"] = []
    if "costSocialPoint" not in shop:
        shop["costSocialPoint"] = 0
    if "charPurchase" not in shop:
        shop["charPurchase"] = {}
    return shop


def next_credit_contract(purchased):
    groups = const_json_loader[SHOP_CLIENT_TABLE]["creditUnlockGroup"]
    ordered = sorted(groups, key=lambda pair: int(pair[1]["index"]))
    offered_counts = Counter()
    for group_id, group in ordered:
        for record in sorted(group["charDict"].copy(), key=lambda entry: entry["sortId"]):
            char_id = record["charId"]
            offered_counts[char_id] += 1
            if offered_counts[char_id] > purchased.get(char_id, 0):
                return group_id, record
    return ordered[-1][0], None


def opening_credit_good(good_id, name, item_type, item_id, count, origin, discount, slot_id):
    return {
        "goodId": good_id,
        "displayName": name,
        "originPrice": origin,
        "price": origin * (100 - discount) // 100,
        "discount": discount / 100,
        "slotId": slot_id,
        "availCount": 1,
        "item": {"type": item_type, "id": item_id, "count": count},
    }


def daily_credit_contract(player_data, shop, group_id, record):
    extra = player_data.extra_save.save_obj
    shop_id = shop["curShopId"]
    saved = extra.get(DAILY_CONTRACT)
    if saved and saved["shopId"] == shop_id:
        return saved["good"]
    good = None
    if (
        record is not None
        and record["unlockNum"] <= shop["costSocialPoint"]
        and not any("_char_" in entry["id"] for entry in shop["info"].copy())
    ):
        char_id, number = record["charId"], record["sortId"]
        display = const_json_loader[CHARACTER_TABLE][char_id]["name"]
        price = CONTRACT_PRICES[group_id][(number - 1) // 2]
        good = opening_credit_good(
            f"{shop_id}_{group_id}_{number}_{char_id}", display, "CHAR", char_id, 1, price, 0, 1
        )
    extra[DAILY_CONTRACT] = {"shopId": shop_id, "good": good}
    return good


def discounted_offers(offers, tiers):
    """Pair offers with tiers, rare tiers on their allowed goods first; a rare tier with no such offer drops to 75."""
    rare, common = [], []
    remaining = list(offers)
    for tier in sorted(tiers, reverse=True):
        match = next(
            (offer for offer in remaining if (offer[0], offer[1]) in RARE_DISCOUNT_GOODS.get(tier, ())), None
        )
        if match is not None:
            remaining.remove(match)
            rare.append((match, tier))
        else:
            # 推断: PRTS names no outcome for a rare tier without its goods; -75% is the next tier down.
            common.append(75 if tier > 75 else tier)
    common_offers = [(offer, common[index] if index < len(common) else 0) for index, offer in enumerate(remaining)]
    return rare + common_offers


def opening_credit_goods(player_data, timestamp):
    shop = refresh_opening_credit_shop(player_data, timestamp)
    purchased = shop["charPurchase"].copy()
    group_id, record = next_credit_contract(purchased)
    contract = daily_credit_contract(player_data, shop, group_id, record)
    goods = [contract] if contract is not None else []
    shop_id = shop["curShopId"]
    profile = opening_profile_id(player_data.opening_profile_path)
    rng = Random(f"{profile}:{shop_id}")
    offers = rng.sample(REGULAR_CREDIT_GOODS, 10 - len(goods))
    tiers = rng.choices(DISCOUNT_TIERS, DISCOUNT_WEIGHTS, k=rng.randint(3, 7))
    definitions = const_json_loader[ITEM_TABLE]["items"]
    for (item_id, count, price), discount in discounted_offers(offers, tiers):
        item = definitions[item_id]
        goods.append(opening_credit_good(
            f"{shop_id}_local_{item_id}_{count}",
            item["name"], item["itemType"], item_id, count, price, discount, len(goods) + 1,
        ))
    return {
        "goodList": goods,
        "charPurchase": purchased,
        "costSocialPoint": shop["costSocialPoint"],
        "creditGroup": group_id,
    }


def buy_opening_credit_good(player_data, good_id, count, timestamp):
    catalog = opening_credit_goods(player_data, timestamp)
    good = next((row for row in catalog["goodList"] if row["goodId"] == good_id), None)
    if good is None or count <= 0:
        return {"result": 1, "error": "Unknown shop good"}
    shop = player_data["shop"]["SOCIAL"]
    if count > opening_good_remaining(shop, good):
        return {"result": 1, "error": "Good sold out"}
    wallet = player_data["status"]
    price = good["price"] * count
    if wallet["socialPoint"] < price:
        return {"result": 1, "error": "Not enough credit"}

    items = []
    grant_mission_reward(player_data, good["item"], items, count)
    wallet["socialPoint"] -= price
    shop["costSocialPoint"] += price
    info = shop["info"].copy()
    info.append({"id": good_id, "count": count})
    shop["info"] = info
    if good["item"]["type"] == "CHAR":
        char_id = good["item"]["id"]
        purchased = shop["charPurchase"]
        purchased[char_id] = catalog["charPurchase"].get(char_id, 0) + count
    refresh_opening_missions(player_data, {"BuyShopItem": count, CREDIT_SHOP_PURCHASE: count})
    return {"items": items}
