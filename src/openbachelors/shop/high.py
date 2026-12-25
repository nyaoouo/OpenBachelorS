import logging

from ..const.filepath import CHARACTER_TABLE, GACHA_TABLE
from ..util.const_json_loader import const_json_loader
from ..mission.missions import grant_mission_reward, record_opening_mission_progress
from .goods import finish_ladder_step, good_remaining, shop_month
from .voucher import (
    KERNEL_TICKET_RULES, fes_classic_goods, operator_ladder_state, past_operator_ladders, record_owned_skins,
    voucher_item, voucher_pool_window, voucher_shop, voucher_skins,
)
from ..user.operator_reward import award_opening_operator
from ..util.schedule_inertia import EverySeconds, anchor, occurrence_id, repeat
from ..user.skin_reward import player_owns_skin
from ..resource.stock_base import log_off


SHOP = "HS"
HIGH_DATA = "data/opening_high_voucher_shop.json"
logger = logging.getLogger(__name__)
# Standard-window operator pairs (6-star, 5-star): data file, provenance in its sidecar.
STANDARD_CONTRACTS = {
    pool_id: tuple(pair) for pool_id, pair in const_json_loader[HIGH_DATA]["standardPairs"].copy().items()
}
PAST_PRICES = (40, 3, 4, 5, 6, 7)

MONTHLY_LADDERS = (
    ("headhunting", 5, (
        ("7003", 1, 10), ("7003", 2, 18), ("7003", 5, 40), ("7004", 1, 70), ("7004", 2, 120),
    )),
    ("kernel", 6, (
        ("classic_gacha", 1, 7), ("classic_gacha", 2, 14), ("classic_gacha", 5, 35),
        ("classic_gacha_10", 1, 60), ("classic_gacha_10", 2, 100),
    )),
    ("expedited", 7, (
        ("7002", 1, 5), ("7002", 2, 9), ("7002", 6, 24), ("7002", 12, 40), ("7002", 20, 60),
    )),
)


def _good(key, item, display_name, price, slot, limit, start, end, *, progress_id=None):
    return {
        "goodId": f"HS_opening_{key}", "displayName": display_name,
        "goodType": "PROGRESS" if progress_id is not None else "NORMAL", "progressGoodId": progress_id,
        "originPrice": price, "price": price, "discount": 0, "slotId": slot, "availCount": limit,
        "item": item, "priority": 0, "number": slot, "goodStartTime": start, "goodEndTime": end,
        "disableMax": progress_id is not None,
    }


def _direct_good(key, item_id, price, slot, limit, start, end):
    name, item = voucher_item(item_id, 1)
    return _good(key, item, name, price, slot, limit, start, end)


def kernel_contracts():
    """{pool id: (6-star, 5-star)} of the CLASSIC_DOUBLE pools whose dynMeta names the pair sold in the shop."""
    contracts = {}
    for _, pool in const_json_loader[GACHA_TABLE]["gachaPoolClient"]:
        meta = pool["dynMeta"]
        if pool["gachaRuleType"] != "CLASSIC_DOUBLE" or not meta:
            continue
        if "main6RarityCharId" not in meta or "rare5CharList" not in meta or not len(meta["rare5CharList"]):
            continue
        pair = meta["main6RarityCharId"], meta["rare5CharList"][0]
        if all(type(char_id) is str for char_id in pair):
            contracts[pool["gachaPoolId"]] = pair
    return contracts


def _open_pools(timestamp, *, kernel=None):
    families = {} if kernel is None else {"DOUBLE": [], "CLASSIC_DOUBLE": []}
    for _, pool in const_json_loader[GACHA_TABLE]["gachaPoolClient"]:
        pool_id, rule = pool["gachaPoolId"], pool["gachaRuleType"]
        if rule not in ("DOUBLE", "CLASSIC_DOUBLE") and rule not in KERNEL_TICKET_RULES:
            continue
        window = voucher_pool_window(pool)
        if window is None:
            logger.warning("Skipping voucher pool %s: invalid current headhunting pool window", pool_id)
            continue
        if families:
            # The ticket windows take turns with the kernel pairs, so the repetition starts after the last of both.
            families["DOUBLE" if rule == "DOUBLE" else "CLASSIC_DOUBLE"].append((window, pool_id))
        if window[0] <= timestamp <= window[1]:
            if kernel is None:
                yield pool_id, rule, *window
            else:
                yield pool_id, rule, *window, None

    for rule, rows in families.items():
        after = anchor(window for window, _ in rows)
        if after is None:
            log_off("inertia-high-voucher-operator-periods", f"No valid {rule} window")
            continue
        if timestamp <= after:
            continue
        contracts = STANDARD_CONTRACTS if rule == "DOUBLE" else kernel
        pairs = [
            pool_id for _, pool_id in sorted(rows, key=lambda row: (row[0][0], row[1]))
            if pool_id in contracts
        ]
        if not pairs:
            log_off("inertia-high-voucher-operator-periods", f"No evidenced {rule} operator pairs")
            continue
        template, _ = max(rows, key=lambda row: (row[0][1], row[0][0], row[1]))
        cadence = EverySeconds(template[1] - template[0] + 1)
        occurrence = repeat([template], cadence, timestamp, after=after)
        if occurrence is not None:
            pool_id = pairs[(occurrence.cycle - 1) % len(pairs)]
            yield pool_id, rule, occurrence.start, occurrence.end, occurrence


def _pool_issues(pool_id, rule, kernel):
    if rule in KERNEL_TICKET_RULES:
        return {}
    if pool_id not in (STANDARD_CONTRACTS if rule == "DOUBLE" else kernel):
        return {f"shop-high-pair:{pool_id}": "没有这期寻访的高级凭证区干员资料，暂不上架干员。"}
    return {}


def high_voucher_issues(timestamp):
    """Overlay issues {id: reason} of the headhunting windows open at `timestamp`."""
    kernel = kernel_contracts()
    issues = {}
    for pool_id, rule, _, _ in _open_pools(timestamp):
        issues.update(_pool_issues(pool_id, rule, kernel))
    return issues


def _rotating_goods(timestamp):
    kernel = kernel_contracts()
    for pool_id, rule, start, end, occurrence in _open_pools(timestamp, kernel=kernel):
        standard = rule == "DOUBLE"
        for key, reason in _pool_issues(pool_id, rule, kernel).items():
            log_off(key, reason)
        if rule in KERNEL_TICKET_RULES:
            yield _direct_good(f"{pool_id}_extra", "classic_gacha_10", 60, 9, 1, start, end)
            continue
        contracts = (STANDARD_CONTRACTS if standard else kernel).get(pool_id)
        if contracts is None:
            continue
        characters = const_json_loader[CHARACTER_TABLE]
        # 6-star 180, 5-star 45, limit 1: PRTS 凭证交易所 / 卡池一览 (economy.md D2-3)
        for slot, (char_id, price) in enumerate(zip(contracts, (180, 45)), 1 if standard else 3):
            if char_id not in characters:
                logger.warning("Skipping voucher contract %s/%s: current character definition is missing", pool_id, char_id)
                continue
            key = f"{pool_id}_{char_id}"
            if occurrence is not None:
                key = occurrence_id(key, occurrence)
            yield _direct_good(key, char_id, price, slot, 1, start, end)


def _catalog(player_data, timestamp):
    month = shop_month(timestamp)
    month_end = shop_month(month + 32 * 86400) - 1
    goods = list(_rotating_goods(timestamp))
    chosen = fes_classic_goods(player_data, timestamp, (180, 45), 3,
                               lambda pool_id, char_id: f"HS_opening_{pool_id}_{char_id}")
    for good in chosen:
        goods.append({**good, "goodType": "NORMAL", "progressGoodId": None})
    # Local shelf (user, 2026-12-23): every class and T4 material of the rotating official shelf, without a limit.
    for slot, (item_id, price) in enumerate(const_json_loader[HIGH_DATA]["localShelf"].copy(), 10):
        goods.append(_direct_good(f"local_{item_id}", item_id, price, slot, -1, month, -1))
    for slot, (release, name, item) in enumerate(voucher_skins(timestamp), 100):
        goods.append(_good(f"skin_{item['id']}", item, name, 40, slot, 1, release, -1))
    ladders = {}
    for slot, (char_id, tiers) in enumerate(past_operator_ladders(PAST_PRICES), 90):
        progress_id = f"opening_high_past_{char_id}"
        goods.append(_good(progress_id, None, tiers[0]["displayName"], 0, slot, 1, -1, -1, progress_id=progress_id))
        ladders[progress_id] = tiers
    for key, slot, definitions in MONTHLY_LADDERS:
        progress_id = f"opening_high_{key}_{month}"
        tiers = []
        for order, (item_id, count, price) in enumerate(definitions, 1):
            name, item = voucher_item(item_id, count)
            tiers.append({"order": order, "price": price, "displayName": name, "item": item})
        goods.append(_good(progress_id, None, tiers[0]["displayName"], 0, slot, 1, month, month_end,
                           progress_id=progress_id))
        ladders[progress_id] = tiers
    return sorted(goods, key=lambda good: good["slotId"]), ladders


def high_catalog(player_data, timestamp):
    goods, ladders = _catalog(player_data, timestamp)
    record_owned_skins(player_data, SHOP, goods)
    for good in goods:
        if (progress_id := good["progressGoodId"]) is not None:
            state = operator_ladder_state(player_data, SHOP, progress_id, ladders[progress_id])
            good["availCount"] = 1 - state["count"]
    return {"goodList": goods, "progressGoodList": ladders, "newFlag": []}


def _record_purchase(shop, good_id, count):
    history = shop["info"].copy()
    entry = next((row for row in history if row["id"] == good_id), None)
    if entry is None:
        history.append({"id": good_id, "count": count})
    else:
        entry["count"] += count
    shop["info"] = history


def buy_high(player_data, good_id, count, timestamp):
    goods, ladders = _catalog(player_data, timestamp)
    good = next((row for row in goods if row["goodId"] == good_id), None)
    if good is None or type(count) is not int or count <= 0:
        return {"result": 1, "error": "Unknown shop good"}
    progress_id = good["progressGoodId"]
    if progress_id is not None and count != 1:
        return {"result": 1, "error": "Buy one tier at a time"}
    shop = voucher_shop(player_data, SHOP)
    if progress_id is not None:
        tiers = ladders[progress_id]
        state = operator_ladder_state(player_data, SHOP, progress_id, tiers)
        offer, remaining = tiers[state["order"] - 1], 1 - state["count"]
    elif good["item"]["type"] == "CHAR_SKIN" and player_owns_skin(player_data, good["item"]["id"]):
        offer, remaining = good, 0
    else:
        offer, remaining = good, good_remaining(shop, good)
    if remaining >= 0 and count > remaining:
        return {"result": 1, "error": "Good sold out"}
    status = player_data["status"]
    balance = status["hggShard"] if "hggShard" in status else 0
    price = offer["price"] * count
    if balance < price:
        return {"result": 1, "error": "Not enough currency"}

    status["hggShard"] = balance - price
    item = offer["item"]
    items = []
    if item["type"] == "CHAR":
        awarded = award_opening_operator(player_data, item["id"], timestamp)
        items.append({**item, "charGet": awarded})
    else:
        grant_mission_reward(player_data, item, items, count)
    if progress_id is not None:
        finish_ladder_step(state, len(tiers))
    elif good["availCount"] >= 0:
        _record_purchase(shop, good_id, count)
    record_opening_mission_progress(player_data, "BuyShopItem", count)
    return {"result": 0, "items": items}
