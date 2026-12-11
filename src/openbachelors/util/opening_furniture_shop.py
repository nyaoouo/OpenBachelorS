import logging
from collections import Counter

from ..const.filepath import BUILDING_DATA
from .const_json_loader import const_json_loader
from .opening_drops import grant_battle_item
from .opening_furniture_supply import permanent_furniture_ids
from .opening_mission import record_opening_mission_progress
from .opening_shop import SHOP_CLIENT_TABLE, shop_carousel_window
from .opening_shop_order import by_field, load_newest_first, newest_first
from .stock_base import log_off


# Sale metadata from LocalArknights 5cd68ae, checked against the 2.7.91 client table.
FURNITURE_SHOP = "data/opening_furniture_shop.json"
THEME_CARDS = "data/opening_furniture_theme_cards.json"
logger = logging.getLogger(__name__)
LOCAL_FURNITURE_PRICES = {1: 160, 2: 315, 3: 500}
CURRENCY_FIELDS = {
    "COIN_FURN": ("inventory", ("3401",), "priceCoin"),
    "DIAMOND": ("status", ("androidDiamond", "iosDiamond"), "priceDia"),
}


def carousel_furniture_good_id(group_id, furniture_id):
    return f"{group_id}_{furniture_id}"


def local_furniture_good_id(furniture_id):
    return f"local_furni_{furniture_id}"


def carousel_furniture_catalog(data, custom, timestamp=None):
    goods, groups, issues = {}, {}, {}
    for group_id, source in data["carouselGroups"] if "carouselGroups" in data else ():
        window = shop_carousel_window("FURNSHOP", group_id, timestamp)
        theme_id = source["themeId"]
        if window is None:
            if timestamp is None or shop_carousel_window("FURNSHOP", group_id) is None:
                issues[group_id] = "Missing furniture carousel window"
            continue
        if theme_id not in custom["themes"]:
            issues[group_id] = "Missing current furniture theme"
            continue
        theme = custom["themes"][theme_id]
        furniture = custom["furnitures"]
        layout = Counter(row["furnitureId"] for _, row in theme["quickSetup"])
        sequence = {key: custom["groups"][key]["sortId"] for _, key in theme["groups"]
                    if key in custom["groups"]}
        sale, event = [], []
        decoration = sum(custom["groups"][key]["comfort"] for key in sequence)
        for _, furniture_id in theme["furnitures"]:
            if furniture_id not in furniture:
                issues[furniture_id] = "Missing current furniture definition"
                continue
            item = furniture[furniture_id]
            count = layout.get(furniture_id, 1)
            order = sequence.get(item["groupId"], 0)
            decoration += count * item["comfort"]
            approach = item["obtainApproach"]
            if approach == "活动获得":
                event.append({"furniId": furniture_id, "count": count, "sequence": order})
            elif approach == "家具商店限时购买":
                good_id = carousel_furniture_good_id(group_id, furniture_id)
                goods[good_id] = {
                    "furniId": furniture_id, "shopDisplay": 0,
                    "priceCoin": source["priceCoin"], "priceDia": 0, "end": window[1],
                    "count": count, "sequence": item["sortId"],
                }
                sale.append({"goodId": good_id, "count": count, "sequence": order})
            else:
                issues[furniture_id] = "Missing matching furniture acquisition category"
        if sale:
            groups[group_id] = {
                "themeId": theme_id, "icon": source["icon"], "sequence": source["sequence"],
                "saleBegin": window[0], "saleEnd": window[1], "decoration": decoration,
                "isPackSell": False, "goodList": sale, "eventGoodList": event,
                "imageList": source["imageList"].copy(),
            }
        else:
            issues[group_id] = "No matching current shop furniture"
    return goods, groups, issues


def local_furniture_catalog(furniture, visible, timestamp, permanent=None):
    if permanent is None:
        permanent = permanent_furniture_ids(timestamp)
    available = permanent | {row["furniId"] for row in visible.values()}
    goods, issues = {}, {}
    for furniture_id, item in furniture:
        if furniture_id in available:
            continue
        if "name" not in item or "iconId" not in item or not item["name"] or not item["iconId"]:
            issues[furniture_id] = "Missing current furniture name or icon"
            continue
        limit = item["isOnly"] if "isOnly" in item else None
        if type(limit) is not int or (limit != -1 and limit < 1) or (
            "sortId" not in item or type(item["sortId"]) is not int
        ):
            issues[furniture_id] = "Invalid current furniture limit or display order"
            continue
        coin = item["priceCoin"] if "priceCoin" in item else 0
        diamond = item["priceDia"] if "priceDia" in item else 0
        if type(coin) is not int or type(diamond) is not int or min(coin, diamond) < 0:
            issues[furniture_id] = "Invalid current furniture shop price"
            continue
        if not coin and not diamond:
            rarity = item["rarity"] if "rarity" in item else None
            coin = LOCAL_FURNITURE_PRICES.get(rarity) if type(rarity) is int else None
            if coin is None:
                issues[furniture_id] = "Unknown furniture rarity for local price"
                continue
        goods[local_furniture_good_id(furniture_id)] = {
            "furniId": furniture_id, "shopDisplay": 0, "priceCoin": coin, "priceDia": diamond,
            "end": -1, "count": limit,
            "sequence": item["sortId"],
        }
    return goods, issues


def valid_theme_card(row):
    if not isinstance(row, dict):
        return False
    images = row["imageList"] if "imageList" in row else None
    return (
        isinstance(row.get("groupId"), str) and bool(row["groupId"])
        and isinstance(row.get("icon"), str) and bool(row["icon"])
        and isinstance(images, list) and bool(images) and all(
            isinstance(image, dict) and isinstance(image.get("picId"), str) and type(image.get("index")) is int
            for image in images
        )
    )


def theme_card_data():
    """The cards and the art-less theme ids of the data file; a missing or unreadable file has none."""
    if THEME_CARDS not in const_json_loader:
        return {}, []
    try:
        data = const_json_loader[THEME_CARDS]
        cards = data["cards"].copy() if "cards" in data else {}
        no_art = data["noArt"].copy() if "noArt" in data else []
    except (OSError, ValueError, TypeError, AttributeError) as error:
        log_off("furniture-theme-card:data", f"家具套组商店数据无法读取：{error}")
        return {}, []
    if not isinstance(cards, dict) or not isinstance(no_art, list):
        log_off("furniture-theme-card:data", "家具套组商店数据的格式不对。")
        return {}, []
    return cards, no_art


def furniture_sale_starts():
    """The start of the first valid FURNSHOP carousel window per group id, as `shop_carousel_window` returns it."""
    starts = {}
    for _, carousel in const_json_loader[SHOP_CLIENT_TABLE]["carousels"] or ():
        for _, item in carousel["items"] or ():
            if "cmd" not in item or "param1" not in item or item["cmd"] != "FURNSHOP" or item["param1"] in starts:
                continue
            if "startTime" not in item or "endTime" not in item:
                continue
            start, end = item["startTime"], item["endTime"]
            if type(start) is int and type(end) is int and 0 <= start <= end:
                starts[item["param1"]] = start
    return starts


def theme_card_catalog(shop, custom, goods, permanent):
    """Store cards for the loose goods of themes that have art but no official card; never writes `goods`."""
    cards, no_art = theme_card_data()
    themes, furniture = custom["themes"], custom["furnitures"]
    entries = [group for _, group in shop["groups"]]
    if "carouselGroups" in shop:
        entries.extend(group for _, group in shop["carouselGroups"])
    official = {group["themeId"] for group in entries}
    taken = {group_id for group_id, _ in shop["groups"]}
    if "carouselGroups" in shop:
        taken.update(group_id for group_id, _ in shop["carouselGroups"])
    ceiling = max((group["sequence"] for group in entries), default=0)
    loose = {
        good["furniId"] for good_id, good in goods.items()
        if good_id == local_furniture_good_id(good["furniId"]) and good["shopDisplay"] == 0
    }
    ready = []
    for theme_id, row in cards.items():
        if theme_id not in themes or "sortId" not in themes[theme_id]:
            log_off(f"furniture-theme-card:{theme_id}", "家具套组在当前建筑数据中不存在。")
        elif theme_id in official:
            log_off(f"furniture-theme-card:{theme_id}", "家具套组已有官方商店卡片。")
        elif not valid_theme_card(row):
            log_off(f"furniture-theme-card:{theme_id}", "家具套组商店数据缺少有效的图标或图片。")
        elif row["groupId"] in taken:
            log_off(f"furniture-theme-card:{theme_id}", "家具套组商店卡片编号与现有卡片重复。")
        else:
            taken.add(row["groupId"])
            ready.append((theme_id, row))
    ready.sort(key=lambda item: (themes[item[0]]["sortId"], item[0]))
    starts = furniture_sale_starts()

    groups, themed = {}, set()
    for _, theme in themes:
        themed.update(furniture_id for _, furniture_id in theme["furnitures"])
    for theme_id in no_art:
        if not isinstance(theme_id, str) or theme_id not in themes:
            continue
        if any(furniture_id in loose for _, furniture_id in themes[theme_id]["furnitures"]):
            log_off(f"furniture-theme-card:{theme_id}", "该家具套组没有商店图片，只在宿舍装修中出售。")
    if loose - themed:
        log_off("furniture-theme-card:no-theme", "部分家具不属于任何家具套组，只在宿舍装修中出售。")
    for rank, (theme_id, row) in enumerate(ready, 1):
        theme = themes[theme_id]
        layout = Counter(item["furnitureId"] for _, item in theme["quickSetup"])
        order = {key: custom["groups"][key]["sortId"] for _, key in theme["groups"] if key in custom["groups"]}
        decoration = sum(custom["groups"][key]["comfort"] for key in order)
        sale, event = [], []
        for _, furniture_id in theme["furnitures"]:
            if furniture_id not in furniture:
                continue
            item = furniture[furniture_id]
            count = layout.get(furniture_id, 1)
            decoration += count * item["comfort"]
            sequence = order.get(item["groupId"], 0)
            if furniture_id in permanent:
                event.append({"furniId": furniture_id, "count": count, "sequence": sequence})
            elif furniture_id in loose:
                limit = goods[local_furniture_good_id(furniture_id)]["count"]
                sale.append({
                    "goodId": local_furniture_good_id(furniture_id),
                    "count": min(count, limit) if limit > 0 else count, "sequence": sequence,
                })
        if not sale:
            continue
        groups[row["groupId"]] = {
            "themeId": theme_id, "icon": row["icon"], "sequence": ceiling + rank,
            "saleBegin": starts.get(row["groupId"], 0), "saleEnd": -1, "decoration": decoration,
            "isPackSell": False, "goodList": sale, "eventGoodList": event,
            "imageList": [{"picId": image["picId"], "index": image["index"]} for image in row["imageList"]],
        }
    return groups


def opening_furniture_catalog(timestamp):
    data = const_json_loader[FURNITURE_SHOP]
    custom = const_json_loader[BUILDING_DATA]["customData"]
    furniture = custom["furnitures"]
    goods = {
        good_id: good
        for good_id, good in data["goods"]
        if good["furniId"] in furniture and (good["end"] < 0 or timestamp <= good["end"])
    }
    groups = {}
    unavailable_goods = set()
    for group_id, group in data["groups"]:
        if (
            group["saleBegin"] <= timestamp
            and (group["saleEnd"] < 0 or timestamp <= group["saleEnd"])
            and group["themeId"] in custom["themes"]
            and all(item["goodId"] in goods for _, item in group["goodList"])
            and all(item["furniId"] in furniture for _, item in group["eventGoodList"])
        ):
            groups[group_id] = group
        else:
            unavailable_goods.update(item["goodId"] for _, item in group["goodList"])
    for good_id in unavailable_goods:
        goods.pop(good_id, None)
    carousel_goods, carousel_groups, carousel_issues = carousel_furniture_catalog(data, custom, timestamp)
    goods.update(carousel_goods)
    groups.update(carousel_groups)
    permanent = permanent_furniture_ids(timestamp)
    local_goods, local_issues = local_furniture_catalog(furniture, goods, timestamp, permanent)
    goods.update(local_goods)
    groups.update(theme_card_catalog(data, custom, goods, permanent))
    for good_id, good in goods.items():
        if good["priceDia"] != 0 or good["priceCoin"] <= 0:
            continue
        item = furniture[good["furniId"]]
        diamond = item["priceDia"] if "priceDia" in item else 0
        if type(diamond) is not int or diamond <= 0:
            # Match the observed shop price bands: https://www.taptap.cn/moment/288056105492286780
            diamond = max(1, (good["priceCoin"] + 100) // 200)
        goods[good_id] = {**good.copy(), "priceDia": diamond}
    issues = {f"shop-furniture:{key}": reason for key, reason in carousel_issues.items()}
    issues.update((f"shop-local-furniture:{key}", reason) for key, reason in local_issues.items())
    return goods, groups, issues


def opening_furniture_sales(timestamp):
    goods, groups, issues = opening_furniture_catalog(timestamp)
    for key, reason in issues.items():
        logger.warning("Skipping furniture %s: %s", key, reason)
    return goods, groups


def opening_furniture_list(timestamp):
    goods, groups = opening_furniture_sales(timestamp)
    custom = const_json_loader[BUILDING_DATA]["customData"]
    furniture = custom["furnitures"]
    themes = custom["themes"]
    sets = custom["groups"]

    def set_name(furniture_id):
        group_id = furniture[furniture_id]["groupId"]
        return sets[group_id]["name"] if group_id in sets else ""

    good_list = [
        {
            **good.copy(),
            "goodId": good_id,
            "displayName": furniture[good["furniId"]]["name"],
            "originPriceCoin": good["priceCoin"],
            "originPriceDia": good["priceDia"],
            "discount": 0,
        }
        for good_id, good in goods.items()
    ]
    group_list = []
    for group_id, group in groups.items():
        row = group.copy()
        theme = themes[row.pop("themeId")]
        row.update(packageId=group_id, name=theme["name"], description=theme["desc"])
        for item in row["goodList"]:
            item["set"] = set_name(goods[item["goodId"]]["furniId"])
        for item in row["eventGoodList"]:
            furniture_id = item["furniId"]
            item.update(name=furniture[furniture_id]["name"], set=set_name(furniture_id))
        group_list.append(row)
    return {"goods": good_list, "groups": group_list}


def furniture_newest_first(response):
    """Newest sale first; the client lists the group cards by `sequence`, so it is renumbered to the new order."""
    if not load_newest_first():
        return response
    route = "/shop/getFurniGoodList"
    by_sequence = sorted(response["groups"], key=lambda group: group["sequence"])
    groups = newest_first(by_sequence, by_field("saleBegin"), route=route, renumber=("sequence",))
    if groups is by_sequence:
        groups = response["groups"]
    began = {}
    for group in response["groups"]:
        for item in group["goodList"]:
            began[item["goodId"]] = max(began.get(item["goodId"], 0), group["saleBegin"])
    goods = newest_first(response["goods"], lambda good: began.get(good["goodId"]), route=route)
    return {**response, "groups": groups, "goods": goods}


def furniture_purchase_error(message):
    return {"result": 1, "error": message, "items": []}


def furniture_purchase_count(furniture_id, history):
    data = const_json_loader[FURNITURE_SHOP]
    configured = data["goods"]
    carousel = data["carouselGroups"] if "carouselGroups" in data else ()
    good_ids = {
        carousel_furniture_good_id(group_id, furniture_id)
        for group_id, _ in carousel
    }
    good_ids.add(local_furniture_good_id(furniture_id))
    # Group orders already write one history entry per purchased good.
    return sum(
        row["count"] for row in history
        if row["id"] in good_ids
        or (row["id"] in configured and configured[row["id"]]["furniId"] == furniture_id)
    )


def buy_opening_furniture(player_data, order, cost_type, timestamp, group_id=None):
    if not order or cost_type not in CURRENCY_FIELDS:
        return furniture_purchase_error("Unknown furniture order or currency")
    goods, groups = opening_furniture_sales(timestamp)
    if group_id is not None:
        if group_id not in groups:
            return furniture_purchase_error("Furniture group is not on sale")
        group_counts = {item["goodId"]: item["count"] for item in groups[group_id]["goodList"].copy()}
    else:
        group_counts = None

    requested = {}
    for good_id, count in order:
        if good_id not in goods or not isinstance(count, int) or count <= 0:
            return furniture_purchase_error("Unknown furniture good or quantity")
        requested[good_id] = requested.get(good_id, 0) + count
    if group_counts is not None and any(
        count > group_counts.get(good_id, 0) for good_id, count in requested.items()
    ):
        return furniture_purchase_error("Furniture order does not match the group")

    shop = player_data["shop"]
    history = shop["FURNI"]["info"].copy() if "FURNI" in shop else []
    purchased = {entry["id"]: entry for entry in history}
    furniture = player_data["building"]["furniture"]
    definitions = const_json_loader[BUILDING_DATA]["customData"]["furnitures"]
    furniture_order = Counter()
    wallet_key, currencies, price_key = CURRENCY_FIELDS[cost_type]
    total = 0
    items = []
    for good_id, count in requested.items():
        good = goods[good_id]
        furniture_id = good["furniId"]
        bought = purchased[good_id]["count"] if good_id in purchased else 0
        if good["count"] >= 0 and count > good["count"] - bought:
            return furniture_purchase_error("Furniture good sold out")
        definition = definitions[furniture_id]
        limit = definition["isOnly"] if "isOnly" in definition else None
        if type(limit) is int and limit > 0:
            owned = furniture[furniture_id]["count"] if furniture_id in furniture else 0
            shared = max(owned, furniture_purchase_count(furniture_id, history))
            furniture_order[furniture_id] += count
            if shared + furniture_order[furniture_id] > limit:
                return furniture_purchase_error("Furniture good sold out")
        price = good[price_key]
        if not price:
            return furniture_purchase_error("Furniture is not sold in that currency")
        total += price * count
        items.append({"id": furniture_id, "type": "FURN", "count": count})
    wallet = player_data[wallet_key]
    if any(currency not in wallet or wallet[currency] < total for currency in currencies):
        return furniture_purchase_error("Not enough furniture currency")

    for currency in currencies:
        wallet[currency] -= total
    furniture_timestamps = player_data["building"]["solution"]["furnitureTs"]
    for item in items:
        grant_battle_item(player_data, item)
        furniture_timestamps[item["id"]] = timestamp
    if "FURNI" not in shop:
        shop["FURNI"] = {"info": [], "groupInfo": {}}
    for good_id, count in requested.items():
        if good_id in purchased:
            purchased[good_id]["count"] += count
        else:
            history.append({"id": good_id, "count": count})
    shop["FURNI"]["info"] = history

    carousel = player_data["carousel"]
    if "furnitureShop" not in carousel:
        carousel["furnitureShop"] = {"goods": {}, "groups": {}}
    marks = carousel["furnitureShop"]
    if "goods" not in marks:
        marks["goods"] = {}
    for good_id in requested:
        marks["goods"][good_id] = 1
    if group_id is not None:
        if "groups" not in marks:
            marks["groups"] = {}
        marks["groups"][group_id] = 1
    record_opening_mission_progress(player_data, "BuyShopItem", sum(requested.values()))
    return {"result": 0, "items": items}
