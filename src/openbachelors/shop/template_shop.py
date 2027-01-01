from ..char_build.letter import letter_gap, token_letter
from ..const.filepath import BUILDING_DATA, CHARACTER_TABLE, SKIN_TABLE
from ..util.const_json_loader import const_json_loader
from ..medals.activity import award_historical_shop_medal, record_opening_side_story_medal_spend
from ..building.rooms import furniture_room
from ..mission.missions import ITEM_TABLE, grant_mission_reward, refresh_opening_mission_medals
from .goods import good_remaining
from ..side_story.events import (
    live_side_stories,
    replicate_reward,
    replicate_rows,
    side_story_can_enter,
    side_story_reward_window,
    side_story_rewards_open,
    side_story_shelves,
    side_story_shop_id,
    side_story_token_id,
    side_story_wallet,
    sync_side_story_coin,
)
from ..user.skin_reward import player_owns_skin
from ..resource.stock_base import log_off


EXTERNAL_RECEIPTS = "opening_side_story_external_receipts"
MISSING_SHELF = "当前活动商店缺少兑换数据。"


def historical_side_story_shop_issues(timestamp):
    items = const_json_loader[ITEM_TABLE]["items"]
    furniture = const_json_loader[BUILDING_DATA]["customData"]["furnitures"]
    skins = const_json_loader[SKIN_TABLE]["charSkins"]
    operators = const_json_loader[CHARACTER_TABLE]
    shelves = side_story_shelves()
    issues = {
        f"activity-shop:shop_{activity_id}:{row['id']}": "当前数据表中没有这件活动商店物品。"
        for activity_id, shop in shelves
        for _, group in shop["groups"]
        for _, row in group
        if row["id"] not in items and row["id"] not in furniture and row["id"] not in skins and row["id"] not in operators
    }
    for activity_id in live_side_stories(timestamp):
        if activity_id not in shelves and (shop_id := side_story_shop_id(activity_id)):
            issues[f"activity-shop:{shop_id}"] = MISSING_SHELF
    return issues


def _market_open(player_data, timestamp, activity_id):
    return (
        side_story_can_enter(player_data)
        and side_story_rewards_open(timestamp, activity_id)
        and bool(side_story_token_id(activity_id))
    )


def _market_unavailable(player_data, timestamp, activity_id):
    if activity_id not in side_story_shelves():
        log_off(f"activity-shop:{side_story_shop_id(activity_id)}", MISSING_SHELF)
        return True
    return not _market_open(player_data, timestamp, activity_id)


def _furniture_room(player_data, item):
    if item["type"] != "FURN":
        return None
    return furniture_room(player_data["building"]["furniture"], item["id"])


def _furniture_cap_reached(player_data, item, count):
    room = _furniture_room(player_data, item)
    return room is not None and item["count"] * count > room


def _conversion(player_data, activity_id, item, count=1):
    """The grants for a purchase with at least one conversion, else None."""
    reward = {**item, "count": item["count"] * count}
    grants = replicate_reward(player_data, activity_id, reward)
    return None if grants == [reward] else grants


def _shop_group(shop_id, tier, goods, progress_goods=None):
    group_id = f"{shop_id}_stage_{tier}"
    return {
        "shopGroupId": group_id, "sortId": tier, "preGroup": None,
        "bkgIconId": None, "lockDesc": None, "shopGood": goods,
        "progressGoods": {} if progress_goods is None else progress_goods,
    }


def _bought_count(shop, good_id):
    return next((row["count"] for row in shop["info"].copy() if row["id"] == good_id), 0)


def _sync_external_receipt(player_data, shop, good, timestamp, replicas):
    """Hide externally owned outfits unless the rerun offers vouchers for them."""
    good_id, item = good["goodId"], good["item"]
    extra = player_data.extra_save.save_obj
    external_receipts = extra.get(EXTERNAL_RECEIPTS, {})
    owned = item["id"] not in replicas and player_owns_skin(player_data, item["id"])
    # The client reads sold-out status from purchase history.
    if owned and good_remaining(shop, good) == good["availCount"]:
        _record_normal_purchase(shop, good_id, good["availCount"], timestamp)
        external_receipts[good_id] = True
        extra[EXTERNAL_RECEIPTS] = external_receipts
    elif not owned and good_id in external_receipts:
        shop["info"] = [row for row in shop["info"].copy() if row["id"] != good_id]
        del external_receipts[good_id]


def _adopt_token_goods(shop, shop_id, progress_id, step_count):
    """Count tokens saved as separate `<shop>_potential_<n>` goods as price steps already taken."""
    prefix = f"{shop_id}_potential_"
    bought = min(step_count, sum(row["count"] for row in shop["info"].copy() if row["id"].startswith(prefix)))
    order, count = _progress_state(shop, progress_id)
    if bought > order - 1 + count:
        _set_progress(shop, progress_id, bought, step_count)


def _letter_row(player_data, shop, shop_id, row, letter):
    """A letter for the price of the tokens still missing; at full potential the tokens, which still pay certificates."""
    progress_id, prices = f"{shop_id}_{row['id']}_steps", row["prices"].copy()
    _adopt_token_goods(shop, shop_id, progress_id, len(prices))
    order, count = _progress_state(shop, progress_id)
    left = prices[order - 1 + count:]
    if not _bought_count(shop, f"{shop_id}_{letter}"):
        gap, inventory = letter_gap(player_data, letter), player_data["inventory"]
        if gap == 0:
            return row
        held = inventory[row["id"]] if row["id"] in inventory else 0
        left = left[:max(0, gap - held)]
    return {"id": letter, "price": sum(left), "limit": 1} if left else None


def _historical_group(player_data, shop, shop_id, tier, rows, listing, activity_id, timestamp):
    items = const_json_loader[ITEM_TABLE]["items"]
    furniture = const_json_loader[BUILDING_DATA]["customData"]["furnitures"]
    skins = const_json_loader[SKIN_TABLE]["charSkins"]
    operators = const_json_loader[CHARACTER_TABLE]
    goods, progress_goods = {}, {}
    replicas = replicate_rows(activity_id)
    for index, row in rows:
        # A medal for buying the token itself keeps its original steps until the usual exchange at sync.
        if "prices" in row and "purchaseMedalId" not in row and (letter := token_letter(row["id"], timestamp)) is not None:
            row = _letter_row(player_data, shop, shop_id, row, letter)
            if row is None:
                continue
        item_id = row["id"]
        if item_id in items:
            entry = items[item_id]
            name, kind = entry["name"], entry["itemType"]
        elif item_id in furniture:
            name, kind = furniture[item_id]["name"], "FURN"
        elif item_id in skins:
            name, kind = skins[item_id]["displaySkin"]["skinName"], "CHAR_SKIN"
        elif item_id in operators:
            name, kind = operators[item_id]["name"], "CHAR"
        else:
            log_off(f"activity-shop:{shop_id}:{item_id}", "当前客户端数据缺少活动兑换物品。")
            continue
        item = {"id": item_id, "type": kind, "count": row["count"] if "count" in row else 1}
        good_id = f"{shop_id}_{item_id}"
        good = {"displayName": name, "item": item, "sortId": index + 1}
        if "prices" in row:
            progress_id = f"{good_id}_steps"
            prices = row["prices"]
            progress_goods[progress_id] = [
                {"order": order + 1, "price": price, "item": item, "displayName": name}
                for order, price in prices
            ]
            good.update(goodType="PROGRESS", progressGoodId=progress_id, price=prices[0], availCount=1)
            _adopt_token_goods(shop, shop_id, progress_id, len(prices))
        else:
            limit = row["limit"]
            if limit < 0:
                good_id += "_unlimited"
            else:
                # A limit lowered below the purchases reads as exactly sold out.
                limit = max(limit, _bought_count(shop, good_id))
            good.update(goodType="NORMAL", progressGoodId=None, price=row["price"], availCount=limit)
        good = {**good, "goodId": good_id}
        if not listing and "purchaseMedalId" in row:
            good["purchaseMedalId"] = row["purchaseMedalId"]
        if kind == "CHAR_SKIN":
            _sync_external_receipt(player_data, shop, good, timestamp, replicas)
        room = _furniture_room(player_data, item)
        if listing and room is not None and good["availCount"] >= 0 and item_id not in replicas:
            remaining = good_remaining(shop, good)
            bought = good["availCount"] - remaining
            good["availCount"] = bought + min(remaining, room // max(item["count"], 1))
            if good["availCount"] < 1:
                # The client reads availCount < 1 as unlimited and takes purchases from player data.
                continue
        goods[good_id] = good
    return _shop_group(shop_id, tier, goods, progress_goods)


def _market_groups(player_data, activity_id, shop_id, shop, timestamp, listing=True):
    config = side_story_shelves()[activity_id]
    groups = [
        _historical_group(player_data, shop, shop_id, index + 1, rows, listing, activity_id, timestamp)
        for index, rows in config["groups"]
    ]
    return config["name"], {group["shopGroupId"]: group for group in groups}


def side_story_market_listing(player_data, timestamp, activity_id):
    if _market_unavailable(player_data, timestamp, activity_id):
        return {"result": 1, "error": "Activity rewards are unavailable"}
    shop_id = side_story_shop_id(activity_id)
    shop = side_story_wallet(player_data, shop_id)
    shop_name, groups = _market_groups(player_data, activity_id, shop_id, shop, timestamp)
    start, end = side_story_reward_window(activity_id)
    return {
        "data": {
            "shopId": shop_id, "shopName": shop_name, "type": "SHOP_RARITY_GROUP",
            "price": {"id": side_story_token_id(activity_id), "type": "ACTIVITY_ITEM", "count": 1},
            "shopGroup": groups,
            "iconColorCodes": None, "buttonColorCodes": None,
            "startTime": start, "endTime": end, "groupExtraData": None, "accumulativePrizeGoods": {},
        },
        "nextSyncTime": -1,
    }


def _progress_state(shop, progress_id):
    progress = shop["progressInfo"] if "progressInfo" in shop else None
    if progress is not None and progress_id in progress:
        state = progress[progress_id]
        return state["order"], state["count"]
    return 1, 0


def _set_progress(shop, progress_id, bought, step_count):
    if "progressInfo" not in shop or shop["progressInfo"] is None:
        shop["progressInfo"] = {}
    # The client resolves the item by order even after the last copy sells out.
    state = {"order": bought + 1, "count": 0} if bought < step_count else {"order": step_count, "count": 1}
    shop["progressInfo"][progress_id] = state


def _record_normal_purchase(shop, good_id, count, timestamp):
    history = shop["info"].copy()
    for row in history:
        if row["id"] == good_id:
            row["count"] += count
            break
    else:
        history.append({"id": good_id, "count": count, "ts": timestamp})
    shop["info"] = history


def buy_side_story_good(player_data, good_id, count, timestamp, activity_id):
    if _market_unavailable(player_data, timestamp, activity_id):
        return {"result": 1, "error": "Activity rewards are unavailable"}
    if type(count) is not int or count <= 0:
        return {"result": 1, "error": "Invalid count"}
    if not isinstance(good_id, str):
        return {"result": 1, "error": "Unknown good"}
    shop_id = side_story_shop_id(activity_id)
    shop = side_story_wallet(player_data, shop_id)
    _, groups = _market_groups(player_data, activity_id, shop_id, shop, timestamp, listing=False)
    for group in groups.values():
        if good_id in group["shopGood"]:
            good = group["shopGood"][good_id]
            break
    else:
        return {"result": 1, "error": "Unknown good"}

    progress_id = good["progressGoodId"]
    if progress_id:
        order, bought = _progress_state(shop, progress_id)
        steps = group["progressGoods"][progress_id]
        if bought or order > len(steps):
            return {"result": 1, "error": "Good sold out"}
        if count != 1:
            return {"result": 1, "error": "Buy one token at a time"}
        purchase = steps[order - 1]
    else:
        remaining = good_remaining(shop, good)
        if (remaining >= 0 and count > remaining) or (
            _furniture_cap_reached(player_data, good["item"], count)
            and _conversion(player_data, activity_id, good["item"], count) is None
        ):
            return {"result": 1, "error": "Good sold out"}
        purchase = good
    price = purchase["price"] * count
    if shop["coin"] < price:
        return {"result": 1, "error": "Not enough currency"}

    items = []
    if (grants := _conversion(player_data, activity_id, purchase["item"], count)) is None:
        grant_mission_reward(player_data, purchase["item"], items, count)
    else:
        for grant in grants:
            grant_mission_reward(player_data, grant, items)
    if not items:
        return {"result": 1, "error": "Item unavailable"}
    shop["coin"] -= price
    shop["coinUsed"] = (shop["coinUsed"] or 0) + price
    if progress_id:
        _set_progress(shop, progress_id, order, len(steps))
    else:
        _record_normal_purchase(shop, good_id, count, timestamp)
    sync_side_story_coin(player_data, shop["coin"], activity_id)
    record_opening_side_story_medal_spend(player_data, price, timestamp, activity_id=activity_id)
    if "purchaseMedalId" in good:
        award_historical_shop_medal(player_data, activity_id, purchase["item"]["id"], timestamp, good["purchaseMedalId"])
    for item in items:
        if item["type"] == "CHAR_SKIN":
            award_historical_shop_medal(player_data, activity_id, item["id"], timestamp)
    refresh_opening_mission_medals(player_data, timestamp)
    return {"shopId": shop_id, "itemList": items}
