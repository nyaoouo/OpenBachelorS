import random
from decimal import Decimal

from ..const.filepath import SANDBOX_PERM_TABLE
from .const_json_loader import const_json_loader
from .opening_reclamation_v3 import (
    ReclamationExpeditionError,
    _current,
    _preparing,
    _require_no_pending_dispatch,
    bag_item_group,
)
from .opening_reclamation_v3_base import coin_item, debit, property_count
from .opening_reclamation_v3_settlement import value_of


_BUNDLE_SHOP = "shop_rest_random_04"
_TOOLKIT = "sandbox_2_guarantee_1"
_RANDOM_RELIC = "sandbox_2_randrelic_1"
_BUNDLE_ITEMS = (_TOOLKIT, _RANDOM_RELIC)
_OLD_RANDOM_RELICS = {"sandbox_2_relic_2", "sandbox_2_relic_7"}


def _bundle_items(shop_id, run):
    if run.get("legacy"):
        return ()
    if shop_id == _BUNDLE_SHOP:
        return _BUNDLE_ITEMS
    # Earlier saves omitted the money bag from the other shelves.
    return (_TOOLKIT,) if run.get("expandedRest") else ()


def _rest_slots(config, shop_id, bag, run):
    slots = []
    pools = config["shopGoodPoolData"]
    goods = config["shopGoodData"]
    bundles = _bundle_items(shop_id, run)
    supported = {
        good_id: good["itemId"] for good_id, good in goods
        if good["stock"] != 0 and (good["itemId"] in bundles or bag_item_group(good["itemId"]) is not None)
    }
    unavailable = set(bag["relic"].copy()) | set(bag["recipe"].copy())
    slot_data = config["shopDetailData"][shop_id]["slotDataList"]
    for _, slot in sorted(slot_data, key=lambda row: row[1]["sortId"]):
        pool = pools[slot["itemPoolId"]]
        candidates = [
            item for _, item in pool["normalItemList"]
            if item["weight"] > 0 and item["goodId"] in supported
            and supported[item["goodId"]] not in unavailable
        ]
        if not candidates:
            candidates = [
                item for _, item in pool["guaranteeItemList"]
                if item["goodId"] in supported and supported[item["goodId"]] not in unavailable
            ]
        if not candidates:
            continue
        weighted = [max(1, item["weight"]) for item in candidates]
        good_id = random.choices([item["goodId"] for item in candidates], weights=weighted)[0]
        good = goods[good_id]
        price = int(Decimal(str(slot["priceModifier"])) * good["value"])
        slots.append({"goodId": good_id, "count": good["stock"], "price": price})
        item_id = good["itemId"]
        if bag_item_group(item_id) in ("relic", "recipe"):
            unavailable.add(item_id)
    return slots


def _refresh_recruit_offer(config, current, purchases):
    constants = config["gameConst"]
    troop = current["troop"]
    open_slot = troop["canRecruit"] < troop["maxRecruit"] - len(troop["slots"])
    visible = (
        current["game"]["day"] > 1 and open_slot and purchases < constants["recruitBuyTime"]
    )
    price = int(Decimal(str(constants["recruitPriceMultiply"])) ** purchases * constants["recruitStartPrice"])
    current["shop"]["recruit"] = {"show": visible, "price": price if visible else 0}


def _has_rest_shop(config, current, run):
    return bool(current["shop"]["shopId"]) and (
        not run.get("expandedRest") or current["nodeId"] not in config["gameConst"]["hideShopEntryNodeIds"].copy()
    )


def open_rest_shop(config, current, run):
    shop = current["shop"]
    day = current["game"]["day"]
    if not _has_rest_shop(config, current, run) or run.get("restShopDay") == day:
        return
    run["restShopDay"] = day
    shop["slots"] = _rest_slots(config, shop["shopId"], current["bag"], run)
    shop["refreshPrice"] = config["gameConst"]["refreshPrice"]
    run["restRecruitPurchases"] = 0
    _refresh_recruit_offer(config, current, 0)


def _rest_shop(theme, config, metadata):
    current = _current(theme)
    daily = current["game"]["day"] > 1
    _preparing(theme, daily=daily)
    run = metadata["run"]
    if run.get("expandedRest"):
        _require_no_pending_dispatch(run)
    if not _has_rest_shop(config, current, run):
        raise ReclamationExpeditionError("No shop on this expedition")
    return current, run


def _add_to_bag(bag, item_id, count):
    group = bag_item_group(item_id)
    if group is None:
        raise ReclamationExpeditionError("Unsupported expedition shop item")
    items = bag[group]
    if group in ("relic", "recipe"):
        if item_id in items:
            raise ReclamationExpeditionError("This expedition item is already owned")
        items.append(item_id)
    else:
        items[item_id] = value_of(items, item_id) + count


def _has_relic_effect(config, item_id):
    items = config["itemExtraData"]
    if item_id not in items or items[item_id]["itemType"] != "RELIC":
        return False
    relic_id = items[item_id]["relicCfgId"]
    return relic_id in config["relicData"] and bool(config["relicData"][relic_id]["parts"])


def _bundle_reward(config, item_id, held_relics, rng, *, expanded=True):
    if item_id == _RANDOM_RELIC:
        pool_id = config["randomItemData"][item_id]["poolId"]
        pool = config["itemRandomPoolData"][pool_id]
        candidates = [
            row for _, row in pool["normalItemList"]
            if row["weight"] > 0 and row["count"] == 1 and row["itemId"] not in held_relics
            and (expanded or row["itemId"] in _OLD_RANDOM_RELICS)
            and _has_relic_effect(config, row["itemId"])
        ]
        if candidates:
            selected = rng.choices(candidates, weights=[row["weight"] for row in candidates])[0]
            return {"id": selected["itemId"], "count": selected["count"]}
        guarantee = pool["guaranteeItemList"]
        if not guarantee or guarantee[0]["itemId"] not in config["toolkitContentData"]:
            raise ReclamationExpeditionError("No expedition bundle reward available")
        item_id = guarantee[0]["itemId"]

    contents = config["toolkitContentData"][item_id]
    return {
        "id": contents["contentItemId"],
        "count": rng.randint(contents["contentCntMin"], contents["contentCntMax"]),
    }


def _record_shop_spending(config, run, currency, amount):
    if run.get("expandedRest") and currency == config["gameConst"]["dayPassRecruitRefreshItemId"]:
        run["goldSpent"] = run.get("goldSpent", 0) + amount


def shop_buy(player, request, theme, summary, config, metadata):
    current, run = _rest_shop(theme, config, metadata)
    index = request.get("index")
    count = property_count(request.get("count"))
    shop = current["shop"]
    slots = shop["slots"].copy()
    if type(index) is not int or not 0 <= index < len(slots):
        raise ReclamationExpeditionError("Unknown expedition shop slot")
    slot = slots[index]
    if slot["count"] >= 0 and slot["count"] < count:
        raise ReclamationExpeditionError("Expedition shop slot is sold out")
    item = config["shopGoodData"][slot["goodId"]]
    bag = current["bag"].copy()
    currency = coin_item(config, item["coinType"])
    amount = slot["price"] * count
    debit(bag["coin"], currency, amount)
    item_id = item["itemId"]
    if item_id in _bundle_items(shop["shopId"], run):
        reward = _bundle_reward(
            config, item_id, bag["relic"], random, expanded=run.get("expandedRest", False),
        )
    else:
        reward = {"id": item_id, "count": item["count"] * count}
    _add_to_bag(bag, reward["id"], reward["count"])
    if slot["count"] >= 0:
        slot["count"] -= count
    current["bag"], shop["slots"] = bag, slots
    _record_shop_spending(config, run, currency, amount)
    return {"items": [reward]}


def _rest_sell_price(config, current, item_id):
    price = config["shopSellData"][item_id]["sellVal"]
    band = current["band"]
    if band["id"] == "band_merchant" and band["level"] >= 3:
        items = const_json_loader[SANDBOX_PERM_TABLE]["itemData"]
        if items[item_id]["itemType"] == "BUILDINGMAT":
            price += 3
    return price


def merchant_sell_prices(config, current):
    prices = {}
    for item_id, row in config["shopSellData"]:
        price = _rest_sell_price(config, current, item_id)
        if price != row["sellVal"]:
            prices[item_id] = price
    return prices


def shop_sell(player, request, theme, summary, config, metadata):
    current, _ = _rest_shop(theme, config, metadata)
    item_id = request.get("itemId")
    count = property_count(request.get("count"))
    catalog = config["shopSellData"]
    if not isinstance(item_id, str) or item_id not in catalog:
        raise ReclamationExpeditionError("Expedition item is not for sale")
    info = catalog[item_id]
    bag = current["bag"].copy()
    group = "trap" if item_id in bag.get("trap", {}) else "material"
    debit(bag[group], item_id, count * info["countInUnit"])
    coin = coin_item(config, info["sellCoinType"])
    amount = count * _rest_sell_price(config, current, item_id)
    bag["coin"][coin] = value_of(bag["coin"], coin) + amount
    current["bag"] = bag
    return {"items": [{"id": coin, "count": amount}]}


def shop_refresh(player, request, theme, summary, config, metadata):
    current, run = _rest_shop(theme, config, metadata)
    shop = current["shop"]
    constants = config["gameConst"]
    price = shop["refreshPrice"]
    slots = _rest_slots(config, shop["shopId"], current["bag"], run)
    coins = current["bag"]["coin"]
    currency = coin_item(config, constants["refreshCoinType"])
    debit(coins, currency, price)
    shop["slots"] = slots
    shop["refreshPrice"] = min(
        int(Decimal(str(constants["multiplyFactor"])) * price), constants["maxRefreshPrice"]
    )
    _record_shop_spending(config, run, currency, price)
    return {}


def shop_buy_recruit(player, request, theme, summary, config, metadata):
    current, run = _rest_shop(theme, config, metadata)
    purchases = run.get("restRecruitPurchases", 0)
    troop = current["troop"]
    remaining = troop["maxRecruit"] - len(troop["slots"])
    constants = config["gameConst"]
    if (
        current["game"]["day"] <= 1 or purchases >= constants["recruitBuyTime"]
        or troop["canRecruit"] >= remaining
    ):
        raise ReclamationExpeditionError("No expedition recruit slot available")
    price = int(Decimal(str(constants["recruitPriceMultiply"])) ** purchases * constants["recruitStartPrice"])
    currency = coin_item(config, constants["recruitCoinType"])
    debit(current["bag"]["coin"], currency, price)
    troop["canRecruit"] += 1
    run["restRecruitPurchases"] = purchases + 1
    _refresh_recruit_offer(config, current, purchases + 1)
    _record_shop_spending(config, run, currency, price)
    return {}
