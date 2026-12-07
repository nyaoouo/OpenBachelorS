import logging
from datetime import datetime, timedelta, timezone

from ..const.filepath import ACTIVITY_TABLE, CHARACTER_TABLE, GACHA_DATA, GACHA_TABLE, GAMEDATA_CONST, SKIN_TABLE
from .const_json_loader import const_json_loader
from .gacha_schedule import (
    SHOP_CLIENT_TABLE, contract_shop_window, load_schedule, load_schedule_for_settlement,
    schedule_supported,
)
from .helper import get_char_num_id
from .opening_mission import (
    ITEM_TABLE, grant_mission_consumable, grant_mission_reward, record_opening_mission_progress,
)
from .opening_shop import MONTHLY_RESET_OFFSET, opening_good_remaining, opening_shop_month
from .operator_reward import award_opening_operator
from .skin_reward import player_owns_skin


VOUCHER_DATA = "data/opening_voucher_shop.json"
CLASSIC_RULES = {"CLASSIC", "CLASSIC_DOUBLE"}
VOUCHER_SKIN_IDS = ("char_151_myrtle@epoque#12", "char_492_quercu@epoque#17")
VOUCHER_SKIN_ACTIVITY = "act56side"
VOUCHER_SKIN_RECOMMENDATION = "tag_1255"
logger = logging.getLogger(__name__)
POTENTIAL_TOKEN_VALUES = {
    "TIER_1": ("4005", 1),
    "TIER_2": ("4005", 1),
    "TIER_3": ("4005", 5),
    "TIER_4": ("4004", 1),
    "TIER_5": ("4004", 5),
    "TIER_6": ("4004", 10),
}
CLASSIC_TOKEN_VALUES = {"TIER_3": 1, "TIER_4": 8, "TIER_5": 80, "TIER_6": 200}
CN_TIME = timezone(timedelta(hours=8))
CLASSIC_TICKET_TIERS = (
    ("classic_gacha", 1, 100),
    ("classic_gacha", 2, 180),
    ("classic_gacha", 5, 400),
    ("classic_gacha_10", 1, 700),
    ("classic_gacha_10", 2, 1200),
)
# 官方公告: PRTS 通用凭证区/自动化 rev 456572, 常驻往期复刻: the operator at 400, then five tokens.
CLASSIC_PAST_OPERATORS = ("char_4043_erato", "char_402_tuye", "char_336_folivo", "char_252_bibeak")
CLASSIC_PAST_PRICES = (400, 30, 40, 50, 60, 70)
CLASSIC_PAST_FIRST_SLOT = 6


def voucher_shop(player_data, category):
    shops = player_data["shop"]
    if category not in shops:
        shops[category] = {"info": []}
    shop = shops[category]
    if "info" not in shop:
        shop["info"] = []
    return shop


def voucher_item(item_id, count):
    if item_id.startswith("char_"):
        name = const_json_loader[CHARACTER_TABLE][item_id]["name"]
        item_type = "CHAR"
    else:
        item = const_json_loader[ITEM_TABLE]["items"][item_id]
        name, item_type = item["name"], item["itemType"]
    return name, {"id": item_id, "count": count, "type": item_type}


def voucher_good(good_id, item_id, count, price, slot, limit=-1, start=-1, end=-1):
    name, item = voucher_item(item_id, count)
    return {
        "goodId": good_id,
        "displayName": name,
        "originPrice": price,
        "price": price,
        "discount": 0,
        "slotId": slot,
        "availCount": limit,
        "item": item,
        "priority": 0,
        "number": slot,
        "goodStartTime": start,
        "goodEndTime": end,
        "disableMax": False,
    }


def voucher_skin_item(skin_id):
    skins = const_json_loader[SKIN_TABLE]["charSkins"]
    if skin_id in skins and "displaySkin" in skins[skin_id]:
        display = skins[skin_id]["displaySkin"]
        if display is not None and "skinName" in display and display["skinName"]:
            return display["skinName"], {"id": skin_id, "count": 1, "type": "CHAR_SKIN"}
    return None


def voucher_skin_content_present():
    return VOUCHER_SKIN_ACTIVITY in const_json_loader[ACTIVITY_TABLE]["basicInfo"]


def voucher_skin_release_time():
    activities = const_json_loader[ACTIVITY_TABLE]["basicInfo"]
    if VOUCHER_SKIN_ACTIVITY not in activities:
        return None
    activity = activities[VOUCHER_SKIN_ACTIVITY]
    if "startTime" not in activity or "endTime" not in activity:
        return None
    start, end = activity["startTime"], activity["endTime"]
    # This recommendation advertises the activity update in announcement 4913.
    for _, row in const_json_loader[SHOP_CLIENT_TABLE]["recommendList"] or ():
        if "tagId" not in row or row["tagId"] != VOUCHER_SKIN_RECOMMENDATION:
            continue
        params = row["templateParam"] if "templateParam" in row else None
        furniture = params["normalFurnParam"] if params and "normalFurnParam" in params else None
        if furniture and "actId" in furniture and furniture["actId"] == VOUCHER_SKIN_ACTIVITY:
            release = furniture["showStartTs"] if "showStartTs" in furniture else None
            if all(type(value) is int for value in (start, release, end)) and 0 <= start <= release <= end:
                return release
    return None


def voucher_skins(timestamp):
    release = voucher_skin_release_time()
    if release is None:
        if voucher_skin_content_present():
            logger.warning("Skipping voucher skins: current activity release time is missing")
        return
    if timestamp < release:
        return
    for skin_id in VOUCHER_SKIN_IDS:
        skin = voucher_skin_item(skin_id)
        if skin is None:
            logger.warning("Skipping voucher skin %s: current skin definition is missing", skin_id)
        else:
            yield release, *skin


def voucher_pool_window(pool):
    if "openTime" not in pool or "endTime" not in pool:
        return None
    start, end = pool["openTime"], pool["endTime"]
    if type(start) is int and type(end) is int and 0 <= start <= end:
        return start, end
    return None


def classic_ticket_catalog(timestamp):
    month = opening_shop_month(timestamp)
    end = opening_shop_month(month + MONTHLY_RESET_OFFSET + 32 * 86400)
    progress_id = f"opening_classic_{month}"
    tiers = []
    for order, (item_id, count, price) in enumerate(CLASSIC_TICKET_TIERS, 1):
        name, item = voucher_item(item_id, count)
        tiers.append({"order": order, "price": price, "displayName": name, "item": item})
    good = {
        "goodId": f"KS_{progress_id}",
        "displayName": "中坚寻访凭证",
        "goodType": "PROGRESS",
        "progressGoodId": progress_id,
        "originPrice": 0,
        "price": 0,
        "item": None,
        "discount": 0,
        "slotId": 3,
        "priority": 0,
        "number": 3,
        "availCount": 1,
        "goodStartTime": month,
        "goodEndTime": end,
        "disableMax": True,
    }
    return good, tiers


def classic_past_catalog():
    characters = const_json_loader[CHARACTER_TABLE]
    for slot, char_id in enumerate(CLASSIC_PAST_OPERATORS, CLASSIC_PAST_FIRST_SLOT):
        token_id = characters[char_id]["potentialItemId"] if char_id in characters else None
        if not token_id or token_id not in const_json_loader[ITEM_TABLE]["items"]:
            logger.warning("Skipping past operator %s: current operator or token definition is missing", char_id)
            continue
        progress_id = f"opening_past_{char_id}"
        tiers = []
        for order, price in enumerate(CLASSIC_PAST_PRICES, 1):
            name, item = voucher_item(char_id if order == 1 else token_id, 1)
            tiers.append({"order": order, "price": price, "displayName": name, "item": item})
        good = {
            "goodId": f"KS_{progress_id}",
            "displayName": tiers[0]["displayName"],
            "goodType": "PROGRESS",
            "progressGoodId": progress_id,
            "originPrice": 0,
            "price": 0,
            "item": None,
            "discount": 0,
            "slotId": slot,
            "priority": 0,
            "number": slot,
            "availCount": 1,
            "goodStartTime": -1,
            "goodEndTime": -1,
            "disableMax": True,
        }
        yield good, tiers


def classic_ladders(timestamp):
    return [classic_ticket_catalog(timestamp), *classic_past_catalog()]


def classic_ladder_state(player_data, good, tiers):
    state = classic_progress(player_data, good["progressGoodId"])
    item = tiers[state["order"] - 1]["item"] if state["order"] <= len(tiers) else None
    # An operator owned from any source is never sold; the ladder continues at its tokens.
    if item and item["type"] == "CHAR" and str(get_char_num_id(item["id"])) in player_data["troop"]["chars"]:
        state["order"] += 1
    return state


def classic_goods(timestamp):
    goods = []
    for _, pool in const_json_loader[GACHA_TABLE]["gachaPoolClient"]:
        if pool["gachaRuleType"] not in CLASSIC_RULES or not pool["dynMeta"]:
            continue
        window = voucher_pool_window(pool)
        if window is None:
            logger.warning("Skipping voucher pool %s: invalid current headhunting pool window", pool["gachaPoolId"])
            continue
        if not window[0] <= timestamp <= window[1]:
            continue
        meta = pool["dynMeta"]
        operators = [meta["main6RarityCharId"], meta["rare5CharList"][0]]
        goods.extend(
            voucher_good(
                f"KS_{pool['gachaPoolId']}_{char_id}", char_id, 1, price, slot, 1,
                *window,
            )
            for slot, (char_id, price) in enumerate(zip(operators, (1800, 450)), 1)
        )
    for slot, (release, name, item) in enumerate(voucher_skins(timestamp), 4):
        goods.append({
            "goodId": f"KS_skin_{item['id']}", "displayName": name,
            "originPrice": 400, "price": 400, "discount": 0,
            "slotId": slot, "availCount": 1, "item": item, "priority": 0, "number": slot,
            "goodStartTime": release, "goodEndTime": -1, "disableMax": False,
        })
    return goods


def classic_progress(player_data, progress_id):
    shop = voucher_shop(player_data, "CLASSIC")
    if "progressInfo" not in shop:
        shop["progressInfo"] = {}
    progress = shop["progressInfo"]
    if progress_id not in progress:
        progress[progress_id] = {"count": 0, "order": 1}
    return progress[progress_id]


def opening_classic_catalog(player_data, timestamp):
    goods = listed_voucher_goods(player_data, "CLASSIC", classic_goods(timestamp))
    ladders = classic_ladders(timestamp)
    for good, tiers in ladders:
        state = classic_ladder_state(player_data, good, tiers)
        good["availCount"] = int(state["order"] <= len(tiers))
    return {
        "goodList": [*goods, *(good for good, _ in ladders)],
        "progressGoodList": {good["progressGoodId"]: tiers for good, tiers in ladders},
        "newFlag": [],
    }


def opening_buy_classic(player_data, good_id, count, timestamp):
    ladder = next((row for row in classic_ladders(timestamp) if row[0]["goodId"] == good_id), None)
    if ladder is None:
        return buy_voucher_good(
            player_data, "CLASSIC", classic_goods(timestamp), good_id, count, timestamp,
        )
    ticket, tiers = ladder
    if type(count) is not int or count != 1:
        return {"result": 1, "error": "Buy one ticket tier at a time"}
    state = classic_ladder_state(player_data, ticket, tiers)
    order = state["order"]
    if order > len(tiers):
        return {"result": 1, "error": "Good sold out"}
    tier = tiers[order - 1]
    status = player_data["status"]
    if status["classicShard"] < tier["price"]:
        return {"result": 1, "error": "Not enough currency"}
    status["classicShard"] -= tier["price"]
    items = []
    if tier["item"]["type"] == "CHAR":
        reward = award_opening_operator(player_data, tier["item"]["id"], timestamp)
        items.append({**tier["item"], "charGet": reward})
    else:
        grant_mission_reward(player_data, tier["item"], items)
    state["count"] += 1
    state["order"] = order + 1
    record_opening_mission_progress(player_data, "BuyShopItem", 1)
    return {"result": 0, "items": items}


def take_excess_potential_tokens(player_data, char_inst_ids, token_field):
    characters = const_json_loader[CHARACTER_TABLE]
    owned = player_data["troop"]["chars"]
    inventory = player_data["inventory"]
    for inst_id in dict.fromkeys(map(str, char_inst_ids)):
        if inst_id not in owned or owned[inst_id]["potentialRank"] != 5:
            continue
        char = characters[owned[inst_id]["charId"]]
        item_id = char[token_field]
        if item_id and item_id in inventory and inventory[item_id] > 0:
            count = inventory[item_id]
            inventory[item_id] = 0
            yield char["rarity"], count


def decompose_potential_tokens(player_data, char_inst_ids):
    totals = {"4004": 0, "4005": 0}
    for rarity, count in take_excess_potential_tokens(
        player_data, char_inst_ids, "potentialItemId",
    ):
        currency_id, rate = POTENTIAL_TOKEN_VALUES[rarity]
        totals[currency_id] += count * rate

    items = []
    for currency_id, count in totals.items():
        if count:
            _, item = voucher_item(currency_id, count)
            grant_mission_reward(player_data, item, items)
    return {"result": 0, "items": items}


def decompose_classic_tokens(player_data, char_inst_ids):
    total = sum(
        count * CLASSIC_TOKEN_VALUES[rarity]
        for rarity, count in take_excess_potential_tokens(
            player_data, char_inst_ids, "classicPotentialItemId",
        )
    )
    if not total:
        return {"result": 0, "items": []}
    player_data["status"]["classicShard"] += total
    return {"result": 0, "items": [
        {"id": "classic_normal_ticket", "type": "CLASSIC_SHD", "count": total},
    ]}


def contract_shop_windows(*, settling=False):
    schedule = {}
    if schedule_supported():
        schedule = load_schedule_for_settlement() if settling else load_schedule()
    for _, shop in const_json_loader[SHOP_CLIENT_TABLE]["ls"]:
        pool_id = shop["gachaPoolId"]
        start, end = contract_shop_window(shop, schedule.get(pool_id))
        yield pool_id, shop["LMTGSId"], start, end


def refresh_contract_wallet(player_data, timestamp, *, draw_currency=None, draw_count=0):
    inventory = player_data["inventory"]
    consumables = player_data["consumable"]
    expired = 0
    # Managed startup resolves the effective schedule after profile migration.
    for _, currency, _, end in contract_shop_windows(settling=True):
        count = 0
        if currency in inventory:
            count = inventory[currency]
            del inventory[currency]
        if currency == draw_currency:
            count += draw_count
        stock = consumables[currency] if currency in consumables else ()
        if timestamp > end:
            expired += count
            for _, entry in stock:
                if entry["count"] > 0:
                    expired += entry["count"]
                    entry["count"] = 0
            continue
        for _, entry in stock:
            if entry["count"] > 0 and entry["ts"] != end:
                entry["ts"] = end
        if count > 0:
            grant_mission_consumable(player_data, currency, count, end)
    if not expired:
        return
    ratio = const_json_loader[GAMEDATA_CONST]["LMTGSToEPGSRatio"]
    models = inventory["EPGS_COIN"] if "EPGS_COIN" in inventory else 0
    inventory["EPGS_COIN"] = models + expired * ratio


def _spend_contracts(player_data, currency, count, timestamp):
    consumables = player_data["consumable"]
    stock = consumables[currency] if currency in consumables else ()
    entries = [entry for _, entry in stock if entry["count"] > 0 and timestamp <= entry["ts"]]
    if sum(entry["count"] for entry in entries) < count:
        return False
    for entry in entries:
        spent = min(count, entry["count"])
        entry["count"] -= spent
        count -= spent
        if not count:
            break
    return True


def limited_series(day):
    if day.month in (1, 2):
        return "festival"
    if day.month in (7, 8):
        return "summer"
    return "celebration"


def limited_prices(pool_id):
    special_prices = const_json_loader[VOUCHER_DATA]["limitedPrices"]
    if pool_id in special_prices:
        return special_prices[pool_id].copy()
    gacha = const_json_loader[GACHA_DATA]
    if pool_id not in gacha["up_char_info"]:
        return {}
    featured = gacha["up_char_info"][pool_id]
    prices = {
        char_id: price
        for rarity, price in (("TIER_6", 300), ("TIER_5", 75)) if rarity in featured
        for _, char_id in featured[rarity]["char_id_lst"]
    }
    pools = {
        pool["gachaPoolId"]: pool
        for _, pool in const_json_loader[GACHA_TABLE]["gachaPoolClient"]
        if pool["gachaRuleType"] == "LIMITED"
    }
    first_discounts = pools["LIMITED_50_0_1"]["openTime"]
    opened = pools[pool_id]["openTime"]
    date = datetime.fromtimestamp(opened, CN_TIME).date()
    series = limited_series(date)
    discount_age = 5 if series == "festival" else 4
    for pool in pools.values():
        previous = datetime.fromtimestamp(pool["openTime"], CN_TIME).date()
        if not pool["limitParam"] or previous >= date or limited_series(previous) != series:
            continue
        year = date.year - previous.year - ((date.month, date.day) < (previous.month, previous.day))
        if year >= 1:
            char_id = pool["limitParam"]["limitedCharId"]
            prices.setdefault(char_id, 200 if opened >= first_discounts and year >= discount_age else 300)
    limits = gacha["limit_info"]
    if pool_id in limits and "TIER_6" in limits[pool_id]["weight_up_char_info"]:
        for _, char_id in limits[pool_id]["weight_up_char_info"]["TIER_6"]["char_id_lst"]:
            prices.setdefault(char_id, 300)
    return prices


def contract_goods(timestamp):
    goods = []
    for pool_id, currency, start, end in contract_shop_windows():
        if not start <= timestamp <= end:
            continue
        for slot, (char_id, price) in enumerate(limited_prices(pool_id).items(), 1):
            good = voucher_good(f"LMTGS_{pool_id}_{char_id}", char_id, 1, price, slot, start=start, end=end)
            good["LMTGSId"] = currency
            goods.append(good)
    return goods


def model_goods():
    return [
        voucher_good(f"EPGS_{item_id}", item_id, count, price, slot)
        for slot, (item_id, count, price) in enumerate(
            const_json_loader[VOUCHER_DATA]["modelMaterials"].copy(), 1,
        )
    ]


def intelligence_goods():
    return [
        voucher_good(f"REP_{item_id}", item_id, count, price, slot, limit)
        for slot, (item_id, count, price, limit) in enumerate(
            const_json_loader[VOUCHER_DATA]["intelligenceGoods"].copy(), 1,
        )
    ]


def listed_voucher_goods(player_data, category, goods):
    if category in ("CLASSIC", "REP"):
        shop = voucher_shop(player_data, category)
        for good in goods:
            item = good["item"]
            good["availCount"] = (
                0 if item["type"] == "CHAR_SKIN" and player_owns_skin(player_data, item["id"])
                else opening_good_remaining(shop, good)
            )
    return goods


def voucher_exchange_response(goods):
    return {
        "goodList": [
            {
                "goodId": good["goodId"],
                "startTime": good["goodStartTime"],
                "endTime": good["goodEndTime"],
                "availCount": good["availCount"],
                "item": good["item"],
                "price": (
                    {"id": good["LMTGSId"], "type": "LMTGS_COIN", "count": good["price"]}
                    if "LMTGSId" in good else good["price"]
                ),
                "sortId": good["slotId"],
            }
            for good in goods
        ],
        "newFlag": [],
    }


def buy_voucher_good(player_data, category, goods, good_id, count, timestamp):
    good = next((row for row in goods if row["goodId"] == good_id), None)
    if good is None or type(count) is not int or count <= 0:
        return {"result": 1, "error": "Unknown shop good"}
    item = good["item"]
    if item["type"] == "CHAR_SKIN" and player_owns_skin(player_data, item["id"]):
        return {"result": 1, "error": "Good sold out"}
    if good["availCount"] >= 0:
        shop = voucher_shop(player_data, category)
        remaining = opening_good_remaining(shop, good)
        if count > remaining:
            return {"result": 1, "error": "Good sold out"}
    price = good["price"] * count
    if category == "LMTGS":
        if not _spend_contracts(player_data, good["LMTGSId"], price, timestamp):
            return {"result": 1, "error": "Not enough currency"}
    else:
        if category == "CLASSIC":
            wallet, currency = player_data["status"], "classicShard"
        else:
            wallet, currency = player_data["inventory"], {"EPGS": "EPGS_COIN", "REP": "REP_COIN"}[category]
        balance = wallet[currency] if currency in wallet else 0
        if balance < price:
            return {"result": 1, "error": "Not enough currency"}
        wallet[currency] = balance - price
    items = []
    if item["type"] == "CHAR":
        for _ in range(count):
            reward = award_opening_operator(
                player_data, item["id"], timestamp, classic=category == "CLASSIC",
            )
            items.append({**item, "charGet": reward})
    else:
        grant_mission_reward(player_data, item, items, count)
    if good["availCount"] >= 0:
        history = shop["info"].copy()
        entry = next((row for row in history if row["id"] == good_id), None)
        if entry is None:
            history.append({"id": good_id, "count": count})
        else:
            entry["count"] += count
        shop["info"] = history
    record_opening_mission_progress(player_data, "BuyShopItem", count)
    return {"result": 0, "items": items}
