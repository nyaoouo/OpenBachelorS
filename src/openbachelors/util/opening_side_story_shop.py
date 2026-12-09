from ..const.filepath import ACTIVITY_TABLE, BUILDING_DATA, CHARACTER_TABLE, SKIN_TABLE
from .const_json_loader import const_json_loader
from .opening_activity_medals import record_opening_side_story_medal_spend
from .opening_building import opening_furniture_room
from .opening_mission import ITEM_TABLE, grant_mission_reward, refresh_opening_mission_medals
from .opening_shop import opening_good_remaining
from .opening_side_story import (
    ACTIVITY_ID,
    replicate_reward,
    replicate_rows,
    side_story_can_enter,
    side_story_local_rewards,
    side_story_reward_window,
    side_story_rewards_open,
    side_story_shop_id,
    side_story_token_id,
    side_story_wallet,
    sync_side_story_coin,
)
from .skin_reward import player_owns_skin
from .stock_base import log_off


HISTORICAL_SHOPS = "data/opening_historical_side_story_shops.json"
EXTERNAL_RECEIPTS = "opening_side_story_external_receipts"


def historical_side_story_shop_issues():
    items = const_json_loader[ITEM_TABLE]["items"]
    furniture = const_json_loader[BUILDING_DATA]["customData"]["furnitures"]
    return {
        f"activity-shop:shop_{activity_id}:{row['id']}": "Missing current activity shop item definition"
        for activity_id, shop in const_json_loader[HISTORICAL_SHOPS]
        for _, group in shop["groups"]
        for _, row in group
        if row["id"] not in items and row["id"] not in furniture
    }


def _market_open(player_data, timestamp, activity_id=ACTIVITY_ID):
    return (
        side_story_can_enter(player_data)
        and side_story_rewards_open(timestamp, activity_id)
        and bool(side_story_token_id(activity_id))
    )


def _market_unavailable(player_data, timestamp, activity_id):
    if activity_id != ACTIVITY_ID and activity_id not in const_json_loader[HISTORICAL_SHOPS]:
        log_off(f"activity-shop:{side_story_shop_id(activity_id)}", "当前活动商店缺少兑换数据。")
        return True
    return not _market_open(player_data, timestamp, activity_id)


def _side_story_goods():
    config = side_story_local_rewards()
    shop_id = side_story_shop_id()
    if config is None or not shop_id:
        return
    item_table = const_json_loader[ITEM_TABLE]["items"]
    values = []
    operator_id = config["potentialOperator"]
    characters = const_json_loader[CHARACTER_TABLE]
    if operator_id in characters:
        character = characters[operator_id]
        potential_id = character["potentialItemId"]
        if potential_id in item_table:
            name = item_table[potential_id]["name"]
            values.extend(
                (f"potential_{index + 1}", name, potential_id, "MATERIAL", price, 1, 1)
                for index, price in config["potentialPrices"]
                if index < character["maxPotentialLevel"]
            )
        else:
            log_off(f"activity-shop:{operator_id}", "当前物品表缺少活动干员信物。")
    else:
        log_off(f"activity-shop:{operator_id}", "当前干员表缺少活动干员。")

    skin = config["skin"]
    skins = const_json_loader[SKIN_TABLE]["charSkins"]
    skin_id = skin["id"]
    if skin_id in skins:
        name = skins[skin_id]["displaySkin"]["skinName"]
        values.append((skin_id, name, skin_id, "CHAR_SKIN", skin["price"], 1, 1))
    else:
        log_off(f"activity-shop:{skin['id']}", "当前时装表缺少活动兑换时装。")

    furniture = const_json_loader[BUILDING_DATA]["customData"]["furnitures"]
    mission_furniture = {
        reward["id"]
        for _, mission in const_json_loader[ACTIVITY_TABLE]["missionData"]
        if mission["missionGroup"] == ACTIVITY_ID
        for _, reward in mission["rewards"]
        if reward["type"] == "FURN"
    }
    values.extend(
        (item_id, row["name"], item_id, "FURN", config["furniturePrice"], 1, 1)
        for item_id, row in furniture
        if row["themeId"] == config["furnitureTheme"] and row["obtainApproach"] == "活动获得"
        and item_id not in mission_furniture
    )

    for _, good in config["goods"]:
        item_id = good["id"]
        if item_id not in item_table:
            log_off(f"activity-shop:{item_id}", "当前物品表缺少活动兑换物品。")
            continue
        item = item_table[item_id]
        values.append((item_id, item["name"], item_id, item["itemType"], good["price"], good["limit"], good["count"]))

    for sort_id, (key, name, item_id, kind, price, limit, item_count) in enumerate(values, start=1):
        yield {
            "goodId": f"{shop_id}_{key}", "displayName": name, "sortId": sort_id,
            "price": price, "availCount": limit,
            "item": {"id": item_id, "type": kind, "count": item_count},
            "goodType": "NORMAL", "progressGoodId": None,
        }


def _owns_exclusive_item(player_data, item):
    if item["type"] == "CHAR_SKIN":
        return player_owns_skin(player_data, item["id"])
    if item["type"] == "FURN":
        furniture = player_data["building"]["furniture"]
        return item["id"] in furniture and furniture[item["id"]]["count"] > 0
    return False


def _furniture_room(player_data, item):
    if item["type"] != "FURN":
        return None
    return opening_furniture_room(player_data["building"]["furniture"], item["id"])


def _furniture_cap_reached(player_data, item, count):
    room = _furniture_room(player_data, item)
    return room is not None and item["count"] * count > room


def _conversion(player_data, activity_id, item, count=1):
    """The grants that `count` copies of the good convert to (furniture that fits, REP_COIN), else None."""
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


def _stars_group(player_data, shop_id, shop, timestamp):
    extra = player_data.extra_save.save_obj
    external_receipts = extra.get(EXTERNAL_RECEIPTS, {})
    goods = {}
    for good in _side_story_goods():
        good_id = good["goodId"]
        owned = _owns_exclusive_item(player_data, good["item"])
        # The client reads sold-out status from purchase history.
        if owned and opening_good_remaining(shop, good) == good["availCount"]:
            _record_normal_purchase(shop, good_id, good["availCount"], timestamp)
            external_receipts[good_id] = True
            extra[EXTERNAL_RECEIPTS] = external_receipts
        elif not owned and good_id in external_receipts:
            shop["info"] = [row for row in shop["info"].copy() if row["id"] != good_id]
            del external_receipts[good_id]
        goods[good_id] = good
    return _shop_group(shop_id, 1, goods)


def _historical_group(player_data, shop, shop_id, tier, rows, listing, activity_id):
    items = const_json_loader[ITEM_TABLE]["items"]
    furniture = const_json_loader[BUILDING_DATA]["customData"]["furnitures"]
    goods, progress_goods = {}, {}
    replicas = replicate_rows(activity_id)
    for index, row in rows:
        item_id = row["id"]
        if item_id in items:
            entry = items[item_id]
            name, kind = entry["name"], entry["itemType"]
        elif item_id in furniture:
            name, kind = furniture[item_id]["name"], "FURN"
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
        else:
            limit = row["limit"]
            if limit < 0:
                good_id += "_unlimited"
            good.update(goodType="NORMAL", progressGoodId=None, price=row["price"], availCount=limit)
        good = {**good, "goodId": good_id}
        room = _furniture_room(player_data, item)
        if listing and room is not None and good["availCount"] >= 0 and item_id not in replicas:
            remaining = opening_good_remaining(shop, good)
            bought = good["availCount"] - remaining
            good["availCount"] = bought + min(remaining, room // max(item["count"], 1))
            if good["availCount"] < 1:
                # The client reads availCount < 1 as unlimited and takes purchases from player data.
                continue
        goods[good_id] = good
    return _shop_group(shop_id, tier, goods, progress_goods)


def _market_groups(player_data, activity_id, shop_id, shop, timestamp, listing=True):
    if activity_id == ACTIVITY_ID:
        groups = [_stars_group(player_data, shop_id, shop, timestamp)]
        name = "星光集市"
    else:
        config = const_json_loader[HISTORICAL_SHOPS][activity_id]
        groups = [
            _historical_group(player_data, shop, shop_id, index + 1, rows, listing, activity_id)
            for index, rows in config["groups"]
        ]
        name = config["name"]
    return name, {group["shopGroupId"]: group for group in groups}


def side_story_market_listing(player_data, timestamp, activity_id=ACTIVITY_ID):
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


def _record_normal_purchase(shop, good_id, count, timestamp):
    history = shop["info"].copy()
    for row in history:
        if row["id"] == good_id:
            row["count"] += count
            break
    else:
        history.append({"id": good_id, "count": count, "ts": timestamp})
    shop["info"] = history


def buy_side_story_good(player_data, good_id, count, timestamp, activity_id=ACTIVITY_ID):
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
        remaining = opening_good_remaining(shop, good)
        if (remaining >= 0 and count > remaining) or (
            _owns_exclusive_item(player_data, good["item"]) if activity_id == ACTIVITY_ID
            else (
                _furniture_cap_reached(player_data, good["item"], count)
                and _conversion(player_data, activity_id, good["item"], count) is None
            )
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
        if "progressInfo" not in shop or shop["progressInfo"] is None:
            shop["progressInfo"] = {}
        # The client resolves the item by order even after the last copy sells out.
        state = {"order": order + 1, "count": 0} if order < len(steps) else {"order": order, "count": 1}
        shop["progressInfo"][progress_id] = state
    else:
        _record_normal_purchase(shop, good_id, count, timestamp)
    sync_side_story_coin(player_data, shop["coin"], activity_id)
    record_opening_side_story_medal_spend(player_data, price, timestamp, activity_id=activity_id)
    refresh_opening_mission_medals(player_data, timestamp)
    return {"shopId": shop_id, "itemList": items}
