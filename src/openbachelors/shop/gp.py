import logging
from functools import cache
from math import inf
from typing import NamedTuple

from ..resource import stock_base
from ..util.const_json_loader import const_json_loader
from ..building.rooms import add_opening_furniture, ensure_opening_furniture_stock
from .gp_tickets import gift_package_ticket_ids
from .home_bundles import (
    HOME_BUNDLE_PREFIX,
    current_permanent_bundle_tab,
    grant_emoticon_theme,
    home_bundle_goods,
    home_bundle_tabs,
    missing_home_bundle_items,
)
from ..depot.item_use import NEWCOMER_VOUCHER_DATA
from ..gacha.cost import EXCLUSIVE_TICKETS, exclusive_tickets
from ..gacha.pools import get_opening_pool
from ..gacha.schedule import pool_live_window
from ..util.faketime import faketime
from ..mission.missions import (
    CONSUMABLE_REWARDS,
    DAY_SECONDS,
    ITEM_TABLE,
    STATUS_REWARDS,
    grant_mission_consumable,
    grant_mission_reward,
    mission_day,
    record_opening_mission_progress,
)
from .monthly_subscription import (
    MONTHLY_CARD_GOOD_ID,
    MONTHLY_SUBSCRIPTION_END,
    MONTHLY_SUBSCRIPTION_START,
    NEWCOMER_MONTHLY_CARD_GOOD_ID,
    activate_opening_monthly_card,
    can_buy_opening_monthly_card,
    claim_opening_monthly_card_reward,
    monthly_card_daily_group,
)
from .goods import (
    MONTHLY_RESET_OFFSET, SHOP_CLIENT_TABLE, good_remaining, shop_month, shop_carousel_window,
)
from ..user.checkin import newbie_package_status, open_newbie_package
from ..util.schedule_inertia import EveryMonths, occurrence_id, repeat


BUNDLE_TABLE = "data/opening_shop_bundles.json"
BUNDLE_MONTH = "opening_bundle_month"
PERIODIC_BUNDLE_TABLE = "data/opening_periodic_packs.json"
PERIODIC_BUNDLE_SALES = "opening_periodic_bundle_sales"
PERIODIC_BUNDLE_COUNTS = "opening_periodic_bundle_counts"
logger = logging.getLogger(__name__)


class CashBundle(NamedTuple):
    good_id: str
    store_id: int
    price: int
    name: str


@cache
def bundle_catalog():
    # LocalArknights 5cd68ae's 2.7.91 GPGoodList and Android AllProductList entries.
    return const_json_loader[BUNDLE_TABLE].copy()


@cache
def bundle_goods():
    catalog = bundle_catalog()
    return {
        good["goodId"]: (group, good)
        for group, goods in (
            ("monthly", catalog["monthlyGroup"]["packages"].values()),
            ("level", catalog["levelGP"]),
            ("oneTime", catalog["oneTimeGP"]),
        )
        for good in goods
    }


@cache
def cond_trig_goods():
    return {good["goodId"]: good for good in bundle_catalog()["condtionTriggerGroup"]}


def _cond_trig_offer(player_data, timestamp):
    """(client card, owned) of the newbie package the profile can buy or still holds, else None."""
    status = newbie_package_status(player_data, timestamp) if player_data is not None else None
    if status is None:
        return None
    row, owned, stop_sale = status
    good = cond_trig_goods().get(row["bindGPGoodId"])
    if good is None:
        stock_base.log_off("newbie-package", f"{row['bindGPGoodId']} has no local good")
        return None
    return {**client_bundle(good), "type": "NEW_PROGRESS", "endDateTime": stop_sale}, owned


@cache
def choose_options():
    """{option goodId: (pack row, option)} of the choose packs."""
    catalog = bundle_catalog()
    return {
        option["goodId"]: (row, option)
        for row in (*catalog["chooseGroup"], *catalog["conditionChooseGroup"]) for option in row["options"]
    }


def choose_pack_issue(row):
    """Why the current tables cannot serve a dated choose pack, else None."""
    relations = const_json_loader[SHOP_CLIENT_TABLE]["chooseShopRelations"]
    listed = next((relation["optionList"].copy() for _, relation in relations if relation["goodId"] == row["goodId"]), None)
    if listed is None:
        return "当前商店表没有此自选组合包的选项。"
    if listed != [option["goodId"] for option in row["options"]]:
        return "自选组合包的选项与当前商店表不符。"
    items = const_json_loader[ITEM_TABLE]["items"]
    rosters = const_json_loader[NEWCOMER_VOUCHER_DATA]["sixStarGroups"]
    names = bundle_catalog()["chooseRules"][row["goodId"]]["voucherNames"]
    for option, name in zip(row["options"], names, strict=True):
        item = option["item"]
        if item["id"] not in items or items[item["id"]]["itemType"] != item["type"] or item["id"] not in rosters:
            return "自选组合包的凭证不在当前物品表，或没有本地可选名单。"
        # A voucher under another name would draw another option's roster.
        if items[item["id"]]["name"] != name:
            return "自选组合包的凭证名称与当前物品表不符。"
    return None


def _dated_choose_packs(timestamp):
    """The choose packs every profile can buy inside their sale window."""
    packs = []
    for row in bundle_catalog()["chooseGroup"]:
        if row["startDateTime"] <= timestamp <= row["endDateTime"]:
            if issue := choose_pack_issue(row):
                stock_base.log_off(f"shop-bundle:{row['goodId']}", issue)
            else:
                packs.append(row)
    return packs


def _register_end(row):
    """LOCAL: the newest CHOOSE_NEWBIE pack serves later registrations until a newer one's registration starts."""
    rules = bundle_catalog()["chooseRules"]
    rule = rules[row["goodId"]]
    if row["type"] != "CHOOSE_NEWBIE":
        return rule["registerEnd"]
    later = [
        start for other in bundle_catalog()["conditionChooseGroup"]
        if other["type"] == row["type"] and (start := rules[other["goodId"]]["registerStart"]) > rule["registerStart"]
    ]
    return max(rule["registerEnd"], min(later) - 1) if later else inf


def _choose_offers(player_data, timestamp):
    """[(pack row, stopSale)] of the choose packs the profile registered for and can still see at `timestamp`."""
    register = player_data["status"]["registerTs"]
    offers = []
    for row in bundle_catalog()["conditionChooseGroup"]:
        rule = bundle_catalog()["chooseRules"][row["goodId"]]
        if not rule["registerStart"] <= register <= _register_end(row):
            continue
        stop_sale = mission_day(register) * DAY_SECONDS - 4 * 3600 + rule["saleDays"] * DAY_SECONDS
        if timestamp < stop_sale:
            offers.append((row, stop_sale))
    return offers


def _choose_bought(gp, row, group="conditionChoose"):
    ids = {row["goodId"], *(option["goodId"] for option in row["options"])}
    info = gp[group]["info"].copy() if group in gp else []
    return sum(entry["count"] for entry in info if entry["id"] in ids)


def repair_newbie_choose_packs(player_data, timestamp):
    """Set the client's offer markers (newbieChooseGP, conditionChoose.valid) for the choose packs on offer."""
    offers = _choose_offers(player_data, timestamp)
    ids = {row["giftPackageId"] for row in bundle_catalog()["conditionChooseGroup"]}
    checkin = player_data["checkIn"]
    current = checkin["newbieChooseGP"].copy() if "newbieChooseGP" in checkin else {}
    marked = {row["giftPackageId"]: {"stopSale": stop_sale} for row, stop_sale in offers}
    changed = False
    # The overlay merges dictionaries, so a withdrawn pack is deleted by key.
    for key in ids & current.keys() - marked.keys():
        del checkin["newbieChooseGP"][key]
        changed = True
    for key, value in marked.items():
        if current.get(key) != value:
            checkin["newbieChooseGP"] = {key: value}
            changed = True

    shop = player_data["shop"]
    if "GP" not in shop and not offers:
        return changed
    gp = _ensure_gp(shop) if offers else shop["GP"]
    progress = gp["conditionChoose"].copy() if "conditionChoose" in gp else None
    if progress is None and not offers:
        return changed
    progress = progress or {"info": [], "valid": []}
    valid = [key for key in progress["valid"] if key not in ids] + [row["giftPackageId"] for row, _ in offers]
    if "choose" not in gp and offers:
        gp["choose"] = {"info": [], "valid": []}
        changed = True
    if progress["valid"] != valid or "conditionChoose" not in gp:
        gp["conditionChoose"] = {"info": progress["info"], "valid": valid}
        changed = True
    return changed


def _buy_choose_option(player_data, good_id, currency, timestamp):
    row, option = choose_options()[good_id]
    if currency != row["currencyUnit"]:
        raise ValueError("未找到该礼包的购买方式。")
    dated = "type" not in row
    group = "choose" if dated else "conditionChoose"
    if dated:
        if not any(pack is row for pack in _dated_choose_packs(timestamp)):
            raise ValueError("该礼包不在售卖期。")
        gp = _ensure_gp(player_data["shop"])
        if group not in gp:
            gp[group] = {"info": [], "valid": []}
    else:
        if not any(offer is row for offer, _ in _choose_offers(player_data, timestamp)):
            raise ValueError("该礼包不在当前账号的购买条件内。")
        repair_newbie_choose_packs(player_data, timestamp)
        gp = player_data["shop"]["GP"]
    if _choose_bought(gp, row, group) >= row["availCount"]:
        raise ValueError("该礼包已达到限购次数。")

    # The client sums the bought counts over the option goodIds, so a purchase is recorded under the option.
    info = gp[group]["info"].copy()
    purchase = next((entry for entry in info if entry["id"] == good_id), None)
    if purchase is None:
        info.append({"id": good_id, "count": 1})
    else:
        purchase["count"] += 1
    gp[group] = {"info": info, "valid": gp[group]["valid"].copy()}

    item = option["item"].copy()
    rule = bundle_catalog()["chooseRules"][row["goodId"]]
    expiration = rule["voucherEnd"] if dated else timestamp + rule["voucherDays"] * DAY_SECONDS
    grant_mission_consumable(player_data, item["id"], item["count"], expiration)
    record_opening_mission_progress(player_data, "BuyShopItem", 1)
    return group, [item]


def _choose_client_row(row, end):
    options = [{key: value for key, value in option.items() if key != "storeId"} for option in row["options"]]
    return {**row.copy(), "options": options, "endDateTime": end}


def level_pack_heads(shop):
    """goodIds of the lowest unbought pack of each level series (a pack unlocks after the lower one is bought)."""
    heads = {}
    for good in sorted(bundle_catalog()["levelGP"], key=lambda good: good["playerLevel"]):
        series = good["goodId"].rsplit("_", 1)[0]
        if series not in heads and good_remaining(shop, good):
            heads[series] = good["goodId"]
    return set(heads.values())


def _monthly_card_good():
    return next(good for good in bundle_catalog()["monthlySub"] if good["goodId"] == MONTHLY_CARD_GOOD_ID)


def cash_bundle_products():
    timestamp = int(faketime())
    goods = [good for _, good in bundle_goods().values()]
    goods.extend(bundle_catalog()["monthlySub"])
    goods.extend(cond_trig_goods().values())
    products = {
        good["goodId"]: CashBundle(good["goodId"], good["storeId"], good["price"], good["displayName"])
        for good in goods if good["currencyUnit"] == "CASH"
        and (not good.get("carouselWindow") or carousel_bundle_issue(good) is None)
        and ("poolWindow" not in good or bundle_on_sale(good, timestamp))
    }
    for row, option in choose_options().values():
        products[option["goodId"]] = CashBundle(option["goodId"], option["storeId"], row["price"], row["displayName"])
    return products


def carousel_bundle_issue(good):
    table = const_json_loader[SHOP_CLIENT_TABLE]
    good_id = good["goodId"]
    shop_defs = table["shopGPDataDict"]
    if good_id not in shop_defs or shop_defs[good_id]["giftPackageId"] != good["giftPackageId"]:
        return "当前商店表没有此组合包，或礼包编号不符。"
    items = const_json_loader[ITEM_TABLE]["items"]
    if any(item["id"] not in items or items[item["id"]]["itemType"] != item["type"]
           for item in good["items"]):
        return "组合包含有当前物品表没有或类型不符的物品。"
    for _, recommendation in table["recommendList"] or ():
        if "templateType" not in recommendation or recommendation["templateType"] != "NORGIFT":
            continue
        params = recommendation["templateParam"] if "templateParam" in recommendation else None
        offer = params["normalGiftParam"] if params is not None and "normalGiftParam" in params else None
        if offer is not None and "goodId" in offer and offer["goodId"] == good_id:
            if (
                "price" in offer and "availCount" in offer
                and (offer["price"], offer["availCount"]) == (good["price"], good["availCount"])
            ):
                break
    else:
        return "当前商店表没有与本地价格和限购一致的推荐项。"
    if shop_carousel_window("GIFTPACKAGE", good_id) is None:
        return "当前商店表没有此组合包的轮换时段。"
    return None


@cache
def _periodic_bundle_templates():
    goods = bundle_catalog()["oneTimeGP"]
    by_id = {good["goodId"]: good for good in goods}
    family_ends = {}
    for good in goods:
        end = good.get("endDateTime")
        if type(end) is int and end >= 0:
            name = good["displayName"]
            family_ends[name] = max(family_ends.get(name, end), end)

    templates = {}
    for family in const_json_loader[PERIODIC_BUNDLE_TABLE].copy():
        for good_id in family["goodIds"]:
            good = by_id.get(good_id)
            if good is None:
                stock_base.log_off("inertia-cash-packs", f"{good_id} has no catalog row")
                continue
            start, end = good.get("startDateTime"), good.get("endDateTime")
            if good.get("carouselWindow") or type(start) is not int or type(end) is not int or not 0 <= start <= end:
                stock_base.log_off("inertia-cash-packs", f"{good_id} has no fixed catalog window")
                continue
            templates[good_id] = (((start, end),), EveryMonths(family["months"]), family_ends[good["displayName"]])
    return templates


def _periodic_bundle_occurrence(good_id, timestamp):
    if timestamp is None or (rule := _periodic_bundle_templates().get(good_id)) is None:
        return None
    template, cadence, after = rule
    if timestamp <= after:
        return None
    return repeat(template, cadence, timestamp, after=after)


def _pool_bundle_window(good, timestamp):
    pool_id = good["poolWindow"]
    pool = get_opening_pool(pool_id)
    if pool is None or pool["gachaRuleType"] != "SINGLE":
        stock_base.log_off(f"shop-bundle:{good['goodId']}", "当前寻访表缺少对应的专属券卡池。")
        return None
    tickets = exclusive_tickets(pool_id)
    items = const_json_loader[ITEM_TABLE]["items"]
    for reward in good["items"]:
        item_id = reward["id"]
        if (
            item_id not in tickets or item_id not in items or items[item_id]["itemType"] != reward["type"]
            or tickets[item_id] != EXCLUSIVE_TICKETS.get(reward["type"])
        ):
            stock_base.log_off(f"shop-bundle:{good['goodId']}", "专属寻访凭证缺失或与当前卡池不符。")
            return None
    return pool_live_window(pool, timestamp) if timestamp is not None else (pool["openTime"], pool["endTime"])


def bundle_sale_window(good, timestamp=None):
    if "poolWindow" in good:
        return _pool_bundle_window(good, timestamp)
    if good.get("carouselWindow"):
        return shop_carousel_window("GIFTPACKAGE", good["goodId"], timestamp)
    start, end = good.get("startDateTime", -1), good.get("endDateTime", -1)
    if timestamp is None or ((start < 0 or start <= timestamp) and (end < 0 or timestamp <= end)):
        return start, end
    if occurrence := _periodic_bundle_occurrence(good["goodId"], timestamp):
        return occurrence.start, occurrence.end
    return None


def bundle_on_sale(good, timestamp):
    if good.get("carouselWindow") and (issue := carousel_bundle_issue(good)):
        logger.warning("Skipping bundle %s: %s", good["goodId"], issue)
        return False
    return bundle_sale_window(good, timestamp) is not None


@cache
def _tab_windows():
    tabs = const_json_loader[SHOP_CLIENT_TABLE]["tabDisplayData"]
    return {key: (tab["tabStartTime"], tab["tabEndTime"]) for key, tab in tabs}


def _tab_open(tab, timestamp):
    """The client's ShopGPViewModel._IsTabTimeValid; a tab outside its table is never listed."""
    windows = _tab_windows()
    if tab not in windows:
        return False
    start, end = windows[tab]
    return start <= timestamp and (end == -1 or timestamp <= end)


def _normalize_bundle_tabs(row, timestamp):
    """The row under the newest permanent tab for older ones, and for a row none of whose tabs is open."""
    if timestamp is None or not row.get("tab"):
        return row
    current = current_permanent_bundle_tab(timestamp)
    if current is None:
        return row
    permanent_tabs = home_bundle_tabs()
    tabs = [current if tab in permanent_tabs else tab for tab in row["tab"]]
    if not any(_tab_open(tab, timestamp) for tab in tabs):
        tabs = [current]
    return {**row, "tab": list(dict.fromkeys(tabs))}


def client_bundle(good, timestamp=None):
    occurrence = _periodic_bundle_occurrence(good["goodId"], timestamp)
    row = good
    if occurrence is not None:
        row = {**good, "startDateTime": occurrence.start, "endDateTime": occurrence.end}
    if good["currencyUnit"] == "CASH":
        row = row.copy()
        row.pop("storeId")
        if row.pop("carouselWindow", False) or row.pop("poolWindow", None):
            row["startDateTime"], row["endDateTime"] = bundle_sale_window(good, timestamp)
        row["gpTicketIdList"] = gift_package_ticket_ids(good["goodId"])
    return _normalize_bundle_tabs(row, timestamp)


def client_bundle_catalog(timestamp, player_data=None):
    catalog = bundle_catalog()
    if player_data is not None:
        repair_newbie_choose_packs(player_data, timestamp)
    level_heads = level_pack_heads(player_data["shop"]["GP"]["level"] if player_data is not None else {"info": []})
    start = shop_month(timestamp)
    daily = monthly_card_daily_group(timestamp)
    return {
        "weeklyGroup": {},
        "monthlyGroup": {
            **catalog["monthlyGroup"],
            "startDateTime": start,
            "endDateTime": shop_month(start + MONTHLY_RESET_OFFSET + 32 * 86400) - 1,
            "packages": {
                good_id: client_bundle(good, timestamp)
                for good_id, good in catalog["monthlyGroup"]["packages"].items()
            },
        },
        "monthlySub": [
            _normalize_bundle_tabs({
                **{key: value for key, value in good.items() if key != "storeId"},
                "dailyBonus": daily["items"].copy(),
                "imgId": daily["imgId"],
                "backId": daily["backId"],
            }, timestamp)
            for good in catalog["monthlySub"]
        ],
        "levelGP": [
            _normalize_bundle_tabs(good, timestamp)
            for good in catalog["levelGP"]
            if good["goodId"] in level_heads
        ],
        "oneTimeGP": [
            client_bundle(good, timestamp)
            for good in catalog["oneTimeGP"]
            if bundle_on_sale(good, timestamp)
        ] + (
            [_normalize_bundle_tabs(good, timestamp) for good in _available_home_bundles(player_data, timestamp)]
            if player_data is not None else []
        ),
        "chooseGroup": [
            _normalize_bundle_tabs(_choose_client_row(row, row["endDateTime"]), timestamp)
            for row in _dated_choose_packs(timestamp)
        ],
        "conditionChooseGroup": [
            _choose_client_row(row, stop_sale) for row, stop_sale in _choose_offers(player_data, timestamp)
        ] if player_data is not None else [],
        "condtionTriggerGroup": [offer[0] for offer in [_cond_trig_offer(player_data, timestamp)] if offer],
    }


def _ensure_gp(shop):
    if "GP" not in shop:
        shop["GP"] = {}
    gp = shop["GP"]
    for group in ("oneTime", "monthly", "level"):
        if group not in gp:
            gp[group] = {"info": []}
    return gp


def _refresh_periodic_bundle_counts(one_time, extra, timestamp):
    active = extra.get(PERIODIC_BUNDLE_SALES, {})
    info = None
    for good_id in dict.fromkeys((*_periodic_bundle_templates(), *active)):
        occurrence = _periodic_bundle_occurrence(good_id, timestamp)
        marker = occurrence_id(good_id, occurrence) if occurrence is not None else None
        saved = active.get(good_id)
        if marker == (saved["occurrenceId"] if saved is not None else None):
            continue

        if info is None:
            info = one_time["info"].copy()
        index = next((i for i, row in enumerate(info) if row["id"] == good_id), len(info))
        current_count = info[index]["count"] if index < len(info) else None
        official_count = saved["officialCount"] if saved is not None else current_count
        if saved is not None:
            counts = extra.setdefault(PERIODIC_BUNDLE_COUNTS, {})
            counts[saved["occurrenceId"]] = current_count
        if marker is None:
            del active[good_id]
            count = official_count
        else:
            active[good_id] = {"occurrenceId": marker, "officialCount": official_count}
            count = extra.get(PERIODIC_BUNDLE_COUNTS, {}).get(marker, 0)
        info[index:index + 1] = [] if count is None else [{"id": good_id, "count": count}]

    if info is not None:
        one_time["info"] = info
        if active:
            extra[PERIODIC_BUNDLE_SALES] = active
        else:
            extra.pop(PERIODIC_BUNDLE_SALES, None)


def refresh_bundle_shop(profile, extra, timestamp):
    shop = profile["shop"]
    gp = _ensure_gp(shop)

    month = shop_month(timestamp)
    monthly = gp["monthly"]
    if extra.get(BUNDLE_MONTH) != month:
        monthly["info"] = []
        monthly["curGroupId"] = bundle_catalog()["monthlyGroup"]["groupId"]
        extra[BUNDLE_MONTH] = month
    _refresh_periodic_bundle_counts(gp["oneTime"], extra, timestamp)
    return gp


def _available_home_bundles(player_data, timestamp):
    shop = player_data["shop"]["GP"]["oneTime"]
    available = []
    for good in home_bundle_goods().values():
        if not bundle_on_sale(good, timestamp):
            continue
        if good_remaining(shop, good) and (items := missing_home_bundle_items(player_data, good)):
            available.append({**good, "items": items})
    return available


def bundle_purchase_state(player_data, wanted, timestamp):
    shop = refresh_bundle_shop(player_data, player_data.extra_save.save_obj, timestamp)
    remaining = {}
    for good_id, (group, good) in bundle_goods().items():
        if good_id in wanted and bundle_on_sale(good, timestamp):
            available = good_remaining(shop[group], good)
            if group == "level" and good_id not in level_pack_heads(shop[group]):
                available = 0
            # The GP purchase-state contract omits exhausted products.
            if available:
                remaining[good_id] = good["availCount"]
    if MONTHLY_CARD_GOOD_ID in wanted and can_buy_opening_monthly_card(player_data, timestamp):
        remaining[MONTHLY_CARD_GOOD_ID] = 1
    offer = _cond_trig_offer(player_data, timestamp)
    if offer and not offer[1] and offer[0]["goodId"] in wanted:
        remaining[offer[0]["goodId"]] = 1
    repair_newbie_choose_packs(player_data, timestamp)
    choose_packs = [(row, "conditionChoose") for row, _ in _choose_offers(player_data, timestamp)]
    choose_packs += [(row, "choose") for row in _dated_choose_packs(timestamp)]
    for row, group in choose_packs:
        if _choose_bought(shop, row, group) < row["availCount"]:
            # The tile subtracts the bought count itself (economy-v.md Q5), so the value is the limit, not the remainder.
            remaining.update({
                good_id: row["availCount"] for good_id in (row["goodId"], *(o["goodId"] for o in row["options"]))
                if good_id in wanted
            })
    for good in _available_home_bundles(player_data, timestamp):
        if good["goodId"] in wanted:
            remaining[good["goodId"]] = 1
    return remaining


def bundle_receipt_items(items):
    return [
        {"type": "CHAR", "id": item["charId"], "count": 1, "charGet": item}
        if "charId" in item else item
        for item in items
    ]


# The pack's description promises every event-only piece; its table lists ceilingLamp_01 but omits ceilingLight_01.
COLLECTION_EXTRAS = {
    "uni_set_tailorShop": ({"id": "furni_tailorShop_ceilingLight_01", "count": 2, "type": "FURN"},),
}


def bundle_furniture_items(reward):
    if reward["type"] == "FURN":
        return (reward,)
    contents = const_json_loader[ITEM_TABLE]["uniCollectionInfo"][reward["id"]]["uniqueItem"]
    return (*(item for _, item in contents), *COLLECTION_EXTRAS.get(reward["id"], ()))


def grant_furniture_reward(player_data, reward, timestamp):
    """Add a FURN reward up to its isOnly cap; raise each piece of a UNI_COLLECTION to its pack count."""
    building = player_data["building"]
    for item in bundle_furniture_items(reward):
        item_id = item["id"]
        if reward["type"] == "FURN":
            granted = add_opening_furniture(building["furniture"], item_id, item["count"])
        else:
            granted = ensure_opening_furniture_stock(building["furniture"], item_id, item["count"])
        if granted:
            building["solution"]["furnitureTs"][item_id] = timestamp


def _refresh_consumable(player_data, item_id):
    # A second purchase can add to an existing instance. Include its expiry even if only the count changed.
    consumable = player_data["consumable"]
    if item_id in consumable:
        consumable[item_id] = consumable[item_id].copy()


def buy_opening_bundle(player_data, good_id, currency, timestamp):
    is_home_bundle = isinstance(good_id, str) and good_id.startswith(HOME_BUNDLE_PREFIX)
    if isinstance(good_id, str) and good_id in choose_options():
        return _buy_choose_option(player_data, good_id, currency, timestamp)
    if is_home_bundle:
        good = home_bundle_goods().get(good_id)
        entry = ("oneTime", good) if good is not None else None
    else:
        entry = ("monthlySub", _monthly_card_good()) if good_id == MONTHLY_CARD_GOOD_ID else bundle_goods().get(good_id)
        if entry is None and good_id in cond_trig_goods():
            entry = ("condTrig", cond_trig_goods()[good_id])
    if entry is None or entry[1]["currencyUnit"] != currency:
        raise ValueError("未找到该礼包的购买方式。")
    group, good = entry
    if not bundle_on_sale(good, timestamp):
        raise ValueError("该礼包不在售卖期。")

    status = player_data["status"]
    if status["level"] < good.get("playerLevel", 1):
        raise ValueError("博士等级尚未达到礼包购买条件。")
    rewards = missing_home_bundle_items(player_data, good) if is_home_bundle else good["items"]
    if is_home_bundle and not rewards:
        raise ValueError("已拥有该礼包的全部装扮。")
    if group == "monthlySub":
        if not can_buy_opening_monthly_card(player_data, timestamp):
            raise ValueError("月卡剩余有效期已达到续期限制。")
    elif group == "condTrig":
        package_items = open_newbie_package(player_data, good_id, timestamp)
    else:
        shop = refresh_bundle_shop(player_data, player_data.extra_save.save_obj, timestamp)
        if good_remaining(shop[group], good) == 0:
            raise ValueError("该礼包已达到限购次数。")
        if group == "level" and good_id not in level_pack_heads(shop[group]):
            raise ValueError("需先购买低等级强化包。")
    if currency == "DIAMOND" and good["price"]:
        price = good["price"]
        if status["androidDiamond"] < price or status["iosDiamond"] < price:
            raise ValueError("至纯源石不足。")
        status["androidDiamond"] -= price
        status["iosDiamond"] -= price

    if group not in ("monthlySub", "condTrig"):
        history = shop[group]["info"].copy()
        purchase = next((row for row in history if row["id"] == good_id), None)
        if purchase is None:
            history.append({"id": good_id, "count": 1})
        else:
            purchase["count"] += 1
        shop[group]["info"] = history

    items = package_items if group == "condTrig" else []
    for reward in rewards:
        if good_id == NEWCOMER_MONTHLY_CARD_GOOD_ID and reward["type"] == "MCARD_VOUCHER":
            for upfront in _monthly_card_good()["items"]:
                grant_mission_reward(player_data, upfront, items)
        elif reward["type"] in EXCLUSIVE_TICKETS:
            grant_mission_consumable(player_data, reward["id"], reward["count"], bundle_sale_window(good, timestamp)[1])
            _refresh_consumable(player_data, reward["id"])
            items.append(reward)
        elif reward["type"] in ("UNI_COLLECTION", "FURN"):
            grant_furniture_reward(player_data, reward, timestamp)
            items.append(reward)
        elif reward["type"] == "EMOTICON_SET":
            grant_emoticon_theme(player_data, reward["id"])
            items.append(reward)
        else:
            grant_mission_reward(player_data, reward, items)
    if group == "monthlySub" or good_id == NEWCOMER_MONTHLY_CARD_GOOD_ID:
        activate_opening_monthly_card(player_data, timestamp)
        items.extend(claim_opening_monthly_card_reward(player_data, timestamp))
    record_opening_mission_progress(player_data, "BuyShopItem", 1)
    return group, bundle_receipt_items(items)


def refresh_bundle_receipt(player_data, order, timestamp):
    group = order["bundleGroup"]
    if group == "condTrig":
        checkin = player_data["checkIn"]
        checkin["newbiePackage"] = checkin["newbiePackage"].copy()
    elif group != "monthlySub":
        shop = refresh_bundle_shop(player_data, player_data.extra_save.save_obj, timestamp)
        shop[group]["info"] = shop[group]["info"].copy()
        if group == "monthly":
            shop[group]["curGroupId"] = shop[group]["curGroupId"]
    if group == "monthlySub" or order["goodId"] == NEWCOMER_MONTHLY_CARD_GOOD_ID:
        status = player_data["status"]
        for field in (MONTHLY_SUBSCRIPTION_START, MONTHLY_SUBSCRIPTION_END):
            status[field] = status[field]
    items = bundle_receipt_items(order["items"])
    for item in items:
        kind, item_id = item["type"], item["id"]
        if kind == "CHAR":
            for key in ("status", "inventory", "troop", "building", "dexNav"):
                player_data[key] = player_data[key].copy()
        elif kind == "DIAMOND":
            status = player_data["status"]
            status["androidDiamond"] = status["androidDiamond"]
            status["iosDiamond"] = status["iosDiamond"]
        elif kind in STATUS_REWARDS:
            status = player_data["status"]
            field = STATUS_REWARDS[kind]
            status[field] = status[field]
        elif kind == "EMOTICON_SET":
            emoticon = player_data["emoticon"]
            emoticon["unlockTheme"] = emoticon["unlockTheme"].copy()
        elif kind == "NAME_CARD_SKIN":
            states = player_data["nameCardStyle"]["skin"]["state"]
            if item_id in states:
                states[item_id] = states[item_id].copy()
        elif kind in CONSUMABLE_REWARDS or kind in EXCLUSIVE_TICKETS or kind == "VOUCHER_CGACHA":
            _refresh_consumable(player_data, item_id)
        elif kind in ("UNI_COLLECTION", "FURN"):
            building = player_data["building"]
            furniture = building["furniture"]
            furniture_timestamps = building["solution"]["furnitureTs"]
            for reward in bundle_furniture_items(item):
                furniture_id = reward["id"]
                if furniture_id in furniture:
                    furniture[furniture_id] = furniture[furniture_id].copy()
                if furniture_id in furniture_timestamps:
                    furniture_timestamps[furniture_id] = furniture_timestamps[furniture_id]
        else:
            inventory = player_data["inventory"]
            if item_id in inventory:
                inventory[item_id] = inventory[item_id]
    return items
