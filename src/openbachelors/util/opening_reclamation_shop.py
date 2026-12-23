from ..const.filepath import BUILDING_DATA, CHARACTER_TABLE, SANDBOX_PERM_TABLE, SKIN_TABLE
from .const_json_loader import const_json_loader
from .helper import get_char_num_id
from .opening_mission import ITEM_TABLE, grant_mission_reward
from .opening_profile_cosmetics import (
    CosmeticGrantResult,
    grant_opening_cosmetic,
    opening_cosmetic_catalog,
    opening_cosmetic_grantable,
    player_owns_opening_cosmetic,
)
from .opening_reclamation import refresh_opening_reclamation
from .opening_reclamation_shop_catalog import SHOP_CATALOG
from .opening_shop import finish_ladder_step, ladder_state, opening_good_remaining
from .operator_reward import award_opening_operator
from .skin_reward import player_owns_skin


SHOP_NAMES = {"sandbox_1": "繁荣馈赠", "sandbox_2": "罗德岛采购平台"}
LOCKED_TIER = "换取完上一层级的全部奖励后解锁"
_COSMETIC_NAMES = {"PLAYER_AVATAR": "avatarItemName", "HOME_BACKGROUND": "bgName", "NAME_CARD_SKIN": "name"}
_COSMETIC_GOOD_TYPES = tuple(_COSMETIC_NAMES)
_REWARD_COMPONENTS = {
    "UNI_COLLECTION": ("uniCollectionInfo", "uniqueItem"),
    "ITEM_PACK": ("itemPackInfos", "content"),
}


def reclamation_shop_topic(shop_id):
    basics = const_json_loader[SANDBOX_PERM_TABLE]["basicInfo"]
    return (
        shop_id in SHOP_CATALOG and shop_id in basics
        and basics[shop_id]["templateShopId"] == shop_id
    )


def reclamation_wallet(player_data, shop_id):
    """Return the shop record with the current coins; the client needs it from the login on."""
    basics = const_json_loader[SANDBOX_PERM_TABLE]["basicInfo"][shop_id]
    token = basics["priceItemId"]
    inventory = player_data["inventory"]
    balance = inventory[token] if token in inventory else 0
    if "tshop" not in player_data or player_data["tshop"] is None:
        player_data["tshop"] = {}
    shops = player_data["tshop"]
    if shop_id not in shops or shops[shop_id] is None:
        shops[shop_id] = {}
    shop = shops[shop_id]
    for key, default in (("info", []), ("progressInfo", {}), ("coinUsed", 0), ("mainRewardRecv", [])):
        if key not in shop or shop[key] is None:
            shop[key] = default
    if "coin" not in shop or shop["coin"] != balance:
        shop["coin"] = balance
    return shop, token


def _shop_state(player_data, shop_id, timestamp):
    refresh_opening_reclamation(player_data, timestamp)
    return reclamation_wallet(player_data, shop_id)


def _as_item(good):
    return {key: good[key] for key in ("id", "type", "count")}


def _catalog_groups(shop_id):
    groups = []
    for tier, rows in enumerate(SHOP_CATALOG[shop_id], start=1):
        progress_rows = [row for row in rows if "previous" in row]
        goods = []
        for slot, row in enumerate(rows, start=1):
            good_id = f"{shop_id}_{tier}_{slot}"
            if "previous" not in row:
                goods.append({
                    "goodId": good_id, "slotId": slot, "price": row["price"],
                    "availCount": row["limit"], "item": _as_item(row),
                })
            elif row is progress_rows[0]:
                goods.append({
                    "goodId": good_id, "slotId": slot, "progressGoodId": good_id + "_steps",
                    "steps": progress_rows,
                })
        groups.append(goods)
    return groups


def reclamation_shop_issuance_remaining(player_data, shop_id, balance):
    cap = sum(row["price"] * row["limit"] for group in SHOP_CATALOG[shop_id] for row in group)
    shops = player_data["tshop"] if "tshop" in player_data else None
    if shops is None or shop_id not in shops or shops[shop_id] is None:
        return max(0, cap - balance)

    shop = shops[shop_id]
    recorded = shop["coinUsed"] if "coinUsed" in shop else None
    recorded = recorded if type(recorded) is int else 0
    history = shop["info"].copy() if "info" in shop and shop["info"] is not None else []
    counts = {row["id"]: row["count"] for row in history}
    known = sum(
        good["price"] * max(0, min(good["availCount"], counts.get(good["goodId"], 0)))
        for group in _catalog_groups(shop_id)
        for good in group
        if "steps" not in good
    )
    # The spend total and the purchase rows describe overlapping charges.
    return max(0, cap - balance - max(recorded, known))


def _owns(player_data, item):
    kind, item_id = item["type"], item["id"]
    if kind == "CHAR":
        return str(get_char_num_id(item_id)) in player_data["troop"]["chars"]
    if kind == "CHAR_SKIN":
        return player_owns_skin(player_data, item_id)
    if kind in _COSMETIC_GOOD_TYPES:
        return player_owns_opening_cosmetic(player_data, kind, item_id)
    if kind == "FURN":
        furniture = player_data["building"]["furniture"]
        return item_id in furniture and furniture[item_id]["count"] > 0
    if kind == "UNI_COLLECTION":
        contents = const_json_loader[ITEM_TABLE]["uniCollectionInfo"][item_id]["uniqueItem"]
        return all(_owns(player_data, row) for _, row in contents)
    return False


def _step_state(shop, good):
    return ladder_state(shop, good["progressGoodId"], len(good["steps"]))


def _good_available(good):
    if "steps" in good:
        return True
    item_id, kind = good["item"]["id"], good["item"]["type"]
    if kind in _COSMETIC_GOOD_TYPES:
        return opening_cosmetic_grantable(kind, item_id)
    if kind in _REWARD_COMPONENTS:
        table, contents = _REWARD_COMPONENTS[kind]
        items = const_json_loader[ITEM_TABLE]
        return table in items and item_id in items[table] and contents in items[table][item_id] and bool(
            items[table][item_id][contents]
        )
    return True


def _remaining(player_data, shop, good):
    if not _good_available(good):
        return 0
    if "steps" in good:
        state = _step_state(shop, good)
        return len(good["steps"]) + 1 - state["order"] - state["count"]
    if _owns(player_data, good["item"]):
        return 0
    return opening_good_remaining(shop, good)


def _good_name(item):
    kind, item_id = item["type"], item["id"]
    if kind == "CHAR":
        return const_json_loader[CHARACTER_TABLE][item_id]["name"]
    if kind == "CHAR_SKIN":
        return const_json_loader[SKIN_TABLE]["charSkins"][item_id]["displaySkin"]["skinName"]
    if kind == "FURN":
        return const_json_loader[BUILDING_DATA]["customData"]["furnitures"][item_id]["name"]
    if kind in _COSMETIC_NAMES:
        return opening_cosmetic_catalog(kind)[item_id][_COSMETIC_NAMES[kind]]
    return const_json_loader[ITEM_TABLE]["items"][item_id]["name"]


def _display_good(player_data, shop, good, rows):
    row = {"goodId": good["goodId"], "sortId": good["slotId"]}
    if "steps" not in good:
        unsold = opening_good_remaining(shop, good)
        if unsold > 0 and _owns(player_data, good["item"]):
            # The client knows a reward owned from elsewhere only by its purchases.
            _add_bought(shop, good["goodId"], unsold)
        return {
            **row, "displayName": _good_name(good["item"]), "item": good["item"], "price": good["price"],
            "availCount": good["availCount"], "goodType": "NORMAL", "progressGoodId": None,
        }

    progress_id = good["progressGoodId"]
    steps = good["steps"]
    rows[progress_id] = [
        {
            "order": order, "price": step["price"], "item": _as_item(step),
            "displayName": _good_name(step),
        }
        for order, step in enumerate(steps, start=1)
    ]
    # The client takes the current step from player data, where older versions moved past the last one.
    _step_state(shop, good)
    first = steps[0]
    return {
        **row, "displayName": _good_name(first), "item": _as_item(first), "price": first["price"],
        "availCount": 1, "goodType": "PROGRESS", "progressGoodId": progress_id,
    }


def opening_reclamation_shop_catalog(player_data, shop_id, timestamp):
    shop, token = _shop_state(player_data, shop_id, timestamp)
    groups = {}
    previous = None
    for tier, goods in enumerate(_catalog_groups(shop_id), start=1):
        progress_goods = {}
        group_id = f"{shop_id}_stage_{tier}"
        groups[group_id] = {
            "shopGroupId": group_id, "sortId": tier, "preGroup": previous, "bkgIconId": None,
            "lockDesc": LOCKED_TIER if previous else None,
            "shopGood": {
                good["goodId"]: _display_good(player_data, shop, good, progress_goods)
                for good in goods if _good_available(good)
            },
            "progressGoods": progress_goods,
        }
        previous = group_id
    token_type = const_json_loader[ITEM_TABLE]["items"][token]["itemType"]
    return {
        "data": {
            "shopId": shop_id, "shopName": SHOP_NAMES[shop_id], "type": "SHOP_PERIOD_UNLOCK",
            "price": {"id": token, "type": token_type, "count": 1}, "shopGroup": groups,
            "iconColorCodes": None, "buttonColorCodes": None,
            "startTime": const_json_loader[SANDBOX_PERM_TABLE]["basicInfo"][shop_id]["topicStartTime"],
            "endTime": 2147483647, "groupExtraData": {"inTimeText": "", "allEndText": ""}, "accumulativePrizeGoods": {},
        },
        "nextSyncTime": -1,
    }


def _grant(player_data, item, earned, timestamp):
    kind, item_id = item["type"], item["id"]
    if kind == "CHAR":
        operator = award_opening_operator(player_data, item_id, timestamp)
        # The client shows the byproducts from charGet.
        earned.append({**item, "charGet": operator})
    elif kind in _COSMETIC_GOOD_TYPES:
        granted = grant_opening_cosmetic(player_data, kind, item_id, timestamp, source="sandbox")
        if granted is CosmeticGrantResult.GRANTED:
            earned.append(item)
    elif kind == "UNI_COLLECTION":
        contents = const_json_loader[ITEM_TABLE]["uniCollectionInfo"][item_id]["uniqueItem"]
        for _, row in contents:
            if not _owns(player_data, row):
                grant_mission_reward(player_data, row, earned)
    else:
        grant_mission_reward(player_data, item, earned)


def _add_bought(shop, good_id, count, **fields):
    history = shop["info"].copy()
    for row in history:
        if row["id"] == good_id:
            row["count"] += count
            break
    else:
        history.append({"id": good_id, "count": count, **fields})
    shop["info"] = history


def _record_purchase(shop, good, count, timestamp):
    if "steps" in good:
        finish_ladder_step(_step_state(shop, good), len(good["steps"]))
        return
    _add_bought(shop, good["goodId"], count, ts=timestamp)


def reclamation_skin_purchase_time(player_data, shop_id, skin_id):
    if shop_id not in SHOP_CATALOG or not player_owns_skin(player_data, skin_id):
        return None
    if "tshop" not in player_data or player_data["tshop"] is None or shop_id not in player_data["tshop"]:
        return None
    shop = player_data["tshop"][shop_id]
    if shop is None or "info" not in shop or shop["info"] is None:
        return None
    good_ids = {
        good["goodId"] for group in _catalog_groups(shop_id) for good in group
        if "item" in good and good["item"]["type"] == "CHAR_SKIN" and good["item"]["id"] == skin_id
    }
    return min((
        row["ts"] for _, row in shop["info"]
        if row["id"] in good_ids and row["count"] > 0
        and "ts" in row and type(row["ts"]) is int and row["ts"] > 0
    ), default=None)


def buy_opening_reclamation_good(player_data, shop_id, good_id, count, timestamp):
    if type(count) is not int or count <= 0:
        return {"result": 1, "error": "Invalid count"}

    shop, token = _shop_state(player_data, shop_id, timestamp)
    groups = _catalog_groups(shop_id)
    for tier, goods in enumerate(groups):
        good = next((item for item in goods if item["goodId"] == good_id), None)
        if good is not None:
            break
    else:
        return {"result": 1, "error": "Unknown good"}
    if any(_remaining(player_data, shop, item) for group in groups[:tier] for item in group):
        return {"result": 1, "error": "Finish the current reward tier first"}

    remaining = _remaining(player_data, shop, good)
    if not remaining or count > remaining:
        return {"result": 1, "error": "Good sold out"}
    if "steps" in good:
        if count != 1 or not _owns(player_data, goods[0]["item"]):
            return {"result": 1, "error": "Obtain the operator and buy one token at a time"}
        step = good["steps"][_step_state(shop, good)["order"] - 1]
        item, price = _as_item(step), step["price"]
    else:
        item = {**good["item"], "count": good["item"]["count"] * count}
        price = good["price"] * count
    if shop["coin"] < price:
        return {"result": 1, "error": "Not enough currency"}

    balance = shop["coin"] - price
    player_data["inventory"][token] = balance
    shop["coin"] = balance
    shop["coinUsed"] += price
    earned = []
    _grant(player_data, item, earned, timestamp)
    _record_purchase(shop, good, count, timestamp)
    if item["type"] == "CHAR_SKIN":
        from .opening_reclamation_medals import refresh_opening_reclamation_medals

        refresh_opening_reclamation_medals(player_data, timestamp, topic_id=shop_id)
    return {"shopId": shop_id, "itemList": earned}
