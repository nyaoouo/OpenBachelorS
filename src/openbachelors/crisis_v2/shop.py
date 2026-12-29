from ..const.filepath import BUILDING_DATA, CHARACTER_TABLE, CRISIS_V2_TABLE, ITEM_TABLE, SKIN_TABLE
from ..util.const_json_loader import const_json_loader
from ..util.helper import get_char_num_id
from .season import crisis_catalog, refresh_opening_crisis
from .missions import (
    grant_opening_crisis_reward,
    crisis_claimed_goods,
    crisis_wallet,
)
from ..user.operator_reward import award_opening_operator
from ..user.skin_reward import player_owns_skin


CRISIS_SHOP_DATA = "data/opening_crisis_shop.json"
PERMANENT_EXCHANGE = 1
SEASON_EXCHANGE = 0
NORMAL_GOOD = 1
UNLIMITED = -1
SHOP_RARITIES = ("common", "rare", "unusual")
CRISIS_GOOD_COUNTS = "opening_crisis_bought_goods"
# slotId1 of the tabs: 1 and 2 are the season skins and flags above, the rest follow them.
TOKEN_TAB, LADDER_TAB, UNLIMITED_TAB = 3, 4, 5


def _display_name(item):
    item_id = item["id"]
    if item["type"] == "CHAR_SKIN":
        return const_json_loader[SKIN_TABLE]["charSkins"][item_id]["displaySkin"]["skinName"]
    custom = const_json_loader[BUILDING_DATA]["customData"]
    return custom["furnitures"][item_id]["name"]


def _permanent_goods(timestamp):
    seasons = const_json_loader[CRISIS_V2_TABLE]["seasonInfoDataMap"]
    for ordinal, offer in const_json_loader[CRISIS_SHOP_DATA]["permanent"]:
        season_id = offer["seasonId"]
        catalog = crisis_catalog(season_id)
        if catalog is None or offer["mapId"] not in catalog["mapDetailDataMap"]:
            continue
        supply_time = seasons[season_id]["endTs"] + 1
        if timestamp < supply_time:
            continue
        detail = catalog["mapDetailDataMap"][offer["mapId"]]
        reward = detail["rewardNodeDataMap"][offer["treasureId"]]
        good_id = offer["goodId"]
        if reward["goodId"] != good_id:
            raise ValueError(f"Invalid Crisis Contract shop mapping for {good_id}")
        item = reward["reward"].copy()
        yield {
            "goodId": good_id,
            "seasonId": season_id,
            "item": item,
            "displayName": _display_name(item),
            "itemSupplyTime": supply_time,
            "goodType": NORMAL_GOOD,
            "progressGoodId": None,
            "title": "SEASON",
            "slotId1": 1 if item["type"] == "CHAR_SKIN" else 2,
            "slotId2": ordinal + 1,
            "price": offer["price"],
            "availCount": offer["limit"],
        }


def _good_owned(player_data, offer, claimed):
    if offer["goodId"] in claimed:
        return True
    item = offer["item"]
    item_id = item["id"]
    if item["type"] == "CHAR_SKIN":
        return player_owns_skin(player_data, item_id)
    furniture = player_data["building"]["furniture"]
    return item_id in furniture and furniture[item_id]["count"] > 0


def _item_name(item):
    if item["type"] == "CHAR":
        return const_json_loader[CHARACTER_TABLE][item["id"]]["name"]
    return const_json_loader[ITEM_TABLE]["items"][item["id"]]["name"]


def _owns_operator(player_data, char_id):
    return str(get_char_num_id(char_id)) in player_data["troop"]["chars"]


def _bought_counts(player_data):
    counts = player_data.extra_save.save_obj.get(CRISIS_GOOD_COUNTS, {}).copy()
    # Old profiles can carry the same purchase history in either save field.
    for entry in crisis_wallet(player_data)["info"].copy():
        good_id = entry["id"]
        counts[good_id] = max(counts.get(good_id, 0), entry["count"])
    return counts


def _sync_bought_counts(wallet, counts):
    # The client subtracts these purchase counts from the cached catalog limits.
    info = wallet["info"].copy()
    rows = {entry["id"]: entry for entry in info}
    for good_id, count in counts.items():
        rows[good_id] = {**rows.get(good_id, {"id": good_id}), "count": count}
    updated_info = list(rows.values())
    if info != updated_info:
        wallet["info"] = updated_info


def _remaining(player_data, offer):
    if offer["limit"] == UNLIMITED:
        return UNLIMITED
    return max(0, offer["limit"] - _bought_counts(player_data).get(offer["goodId"], 0))


def _ladder_steps(offer, prices):
    steps = [{"type": "CHAR", "id": offer["char"], "count": 1}]
    steps += [{"type": "MATERIAL", "id": offer["token"], "count": 1}] * (len(prices) - 1)
    return [
        {"order": order, "price": price, "item": item, "displayName": _item_name(item)}
        for order, (price, item) in enumerate(zip(prices, steps), 1)
    ]


def _extra_offers():
    """Permanent rows beyond the season skins and flags, in tab order."""
    data = const_json_loader[CRISIS_SHOP_DATA].copy()
    offers = []
    for tab, field in ((TOKEN_TAB, "tokens"), (LADDER_TAB, "ladders"), (UNLIMITED_TAB, "unlimited")):
        for position, offer in enumerate(data[field], 1):
            offer["slotId1"], offer["slotId2"] = tab, position
            if tab == LADDER_TAB:
                offer["steps"] = _ladder_steps(offer, data["ladderPrices"])
                offer["progressGoodId"] = offer["goodId"] + "_steps"
            offers.append(offer)
    return offers


def _season_offers(season_id):
    special = const_json_loader[CRISIS_SHOP_DATA].copy()["special"]
    return special[season_id] if season_id in special else []


def season_shop_items():
    special = const_json_loader[CRISIS_SHOP_DATA]["special"]
    for season_id, info in const_json_loader[CRISIS_V2_TABLE]["seasonInfoDataMap"]:
        if season_id in special and special[season_id]:
            continue
        if crisis_catalog(season_id) is not None:
            reason = f"危机合约「{info['name']}」已有地图，缺少赛季商店的兑换数据。"
            yield {"id": f"crisis-shop:{season_id}", "state": "off", "reason": reason}


def _ladder_state(player_data, offer):
    """Progress of a ladder; an owned operator is never sold, so its contract step is skipped uncharged."""
    steps = offer["steps"]
    progress = crisis_wallet(player_data)["progressInfo"]
    if offer["progressGoodId"] not in progress:
        progress[offer["progressGoodId"]] = {"order": 1, "count": 0}
    state = progress[offer["progressGoodId"]]
    item = steps[min(state["order"], len(steps)) - 1]["item"]
    if (
        not state["count"]
        and state["order"] < len(steps)
        and item["type"] == "CHAR"
        and _owns_operator(player_data, item["id"])
    ):
        state["order"] += 1
    return state


def _offered_step(player_data, offer):
    """Item, price and remaining count the offer sells now; a ladder sells its current step."""
    if "steps" not in offer:
        return offer["item"], offer["price"], _remaining(player_data, offer)
    steps = offer["steps"]
    state = _ladder_state(player_data, offer)
    step = steps[min(state["order"], len(steps)) - 1]
    return step["item"], step["price"], 0 if state["count"] or state["order"] > len(steps) else 1


def _wire_extra_good(player_data, offer):
    if "steps" in offer:
        item, price, limit = _offered_step(player_data, offer)
    else:
        item, price, limit = offer["item"], offer["price"], offer["limit"]
    return {
        "goodId": offer["goodId"],
        "seasonId": "",
        "item": item.copy(),
        "displayName": _item_name(item),
        "itemSupplyTime": 0,
        "goodType": NORMAL_GOOD,
        "progressGoodId": offer["progressGoodId"] if "steps" in offer else None,
        "title": "NONE",
        "slotId1": offer["slotId1"],
        "slotId2": offer["slotId2"],
        "price": price,
        "availCount": limit,
    }


def _shop_rarity(offer):
    value = offer.get("rarity")
    if value not in SHOP_RARITIES:
        raise ValueError(f"Invalid Crisis Contract shop rarity for {offer['goodId']}: {value!r}")
    return value


def _wire_season_good(offer, slot):
    item = offer["item"]
    return {
        "goodId": offer["goodId"],
        "item": item.copy(),
        "displayName": _item_name(item),
        "itemSupplyTime": 0,
        "goodType": NORMAL_GOOD,
        "progressGoodId": None,
        "slotId": slot,
        "rarity": _shop_rarity(offer),
        "price": offer["price"],
        "availCount": offer["limit"],
    }


def list_opening_crisis_goods(player_data, timestamp):
    result = {"permanent": [], "season": [], "progressGoodList": {}}
    catalog = refresh_opening_crisis(player_data)
    if catalog is None:
        return result
    _sync_bought_counts(crisis_wallet(player_data), _bought_counts(player_data))
    claimed = crisis_claimed_goods(player_data)
    for good in _permanent_goods(timestamp):
        if _good_owned(player_data, good, claimed):
            good["availCount"] = 0
        result["permanent"].append(good)
    for offer in _extra_offers():
        result["permanent"].append(_wire_extra_good(player_data, offer))
        if "steps" in offer:
            result["progressGoodList"][offer["progressGoodId"]] = [
                {key: step[key] for key in ("item", "displayName", "order", "price")}
                for step in offer["steps"]
            ]
    for slot, offer in enumerate(_season_offers(catalog["seasonId"]), 1):
        result["season"].append(_wire_season_good(offer, slot))
    return result


def _buy_extra_offer(player_data, offer, count, wallet, timestamp):
    if "steps" in offer and count != 1:
        return {"result": 1, "error": "invalid_crisis_good_order"}
    item, price, remaining = _offered_step(player_data, offer)
    if remaining != UNLIMITED and count > remaining:
        return {"result": 1, "error": "crisis_good_sold_out"}
    price *= count
    if wallet["coin"] < price:
        return {"result": 1, "error": "not_enough_crisis_coin"}
    wallet["coin"] -= price
    state = _ladder_state(player_data, offer) if "steps" in offer else None
    items = []
    if item["type"] == "CHAR":
        items.append({**item, "charGet": award_opening_operator(player_data, item["id"], timestamp)})
    else:
        grant_opening_crisis_reward(player_data, {**item, "count": item["count"] * count}, items)
    if state is not None:
        # Like the side-story shop, the last step keeps its order so the client can resolve its item.
        if state["order"] < len(offer["steps"]):
            state["order"] += 1
        else:
            state["count"] = 1
    else:
        counts = _bought_counts(player_data)
        counts[offer["goodId"]] = counts.get(offer["goodId"], 0) + count
        saved_counts = player_data.extra_save.save_obj.setdefault(CRISIS_GOOD_COUNTS, {})
        saved_counts[offer["goodId"]] = counts[offer["goodId"]]
        _sync_bought_counts(wallet, counts)
    return {"items": items}


def buy_opening_crisis_good(player_data, request, timestamp):
    if not isinstance(request, dict):
        return {"result": 1, "error": "invalid_crisis_good_order"}
    good_id, count, perm = request.get("goodId"), request.get("count"), request.get("perm")
    if not isinstance(good_id, str) or type(count) is not int or count <= 0:
        return {"result": 1, "error": "invalid_crisis_good_order"}
    catalog = refresh_opening_crisis(player_data)
    if catalog is None:
        return {"result": 1, "error": "crisis_not_open"}
    if type(perm) is not int or perm not in (SEASON_EXCHANGE, PERMANENT_EXCHANGE):
        return {"result": 1, "error": "unknown_crisis_good"}

    wallet = crisis_wallet(player_data)
    if perm == SEASON_EXCHANGE:
        offer = next((row for row in _season_offers(catalog["seasonId"]) if row["goodId"] == good_id), None)
        if offer is None:
            return {"result": 1, "error": "unknown_crisis_good"}
        return _buy_extra_offer(player_data, offer, count, wallet, timestamp)

    offer = next((row for row in _extra_offers() if row["goodId"] == good_id), None)
    if offer is not None:
        return _buy_extra_offer(player_data, offer, count, wallet, timestamp)
    if count != 1:
        return {"result": 1, "error": "invalid_crisis_good_order"}
    good = next((offer for offer in _permanent_goods(timestamp) if offer["goodId"] == good_id), None)
    if good is None:
        return {"result": 1, "error": "unknown_crisis_good"}
    if _good_owned(player_data, good, crisis_claimed_goods(player_data)):
        return {"result": 1, "error": "crisis_good_owned"}
    if wallet["coin"] < good["price"]:
        return {"result": 1, "error": "not_enough_crisis_coin"}
    wallet["coin"] -= good["price"]
    items = []
    grant_opening_crisis_reward(player_data, good["item"], items, good_id=good_id)
    return {"items": items}
