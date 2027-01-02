"""act3autochess 卫戍协议:规程: the wallet of 卫戍认证, both 功勋兑换处 and the prizes for what was spent."""
from ...mission.missions import grant_mission_reward, mission_day, refresh_opening_mission_medals
from ...shop.goods import good_remaining
from ...user.profile_cosmetics import player_owns_opening_cosmetic
from ...user.skin_reward import player_owns_skin
from ...util.faketime import faketime
from .state import activity_rewards, common_table, rules, saved, season_state, season_table

# Kept by us: everything spent in both shops, for the medal that counts it.
SPENT = "coinSpent"


def _set_wallet(player_data, balance):
    shops = player_data["autochessPerm"]["shop"]
    shops["permShop"]["coin"] = balance
    for _, shop in shops["seasonShop"]:
        shop["coin"] = balance


def season_wallet(player_data):
    return player_data["autochessPerm"]["shop"]["seasonShop"][season_table()["seasonShop"]["shopId"]]


def _pay_certificates(player_data, track, count, from_game, timestamp):
    state = season_state(player_data)
    if from_game:
        daily = saved(player_data).setdefault("dailyGoal", {})
        day = mission_day(timestamp)
        if daily.get("day") != day:
            daily.update(day=day, earned=0)
        before = daily["earned"]
        daily["earned"] += count
        if before < track["dailyTarget"] <= daily["earned"]:
            count += track["dailyBonus"]
        state["farmCoin"] += count
    # The season wallet is parked on a switch. The permanent one stays on the account.
    season_wallet(player_data)["coin"] += count
    return count


def pay_coins(player_data, count, *, from_game, timestamp=None):
    """Credit the active track or the shared shop wallet and return what was added."""
    if track := activity_rewards():
        return _pay_certificates(player_data, track, count, from_game, timestamp)
    if from_game:
        state = season_state(player_data)
        count = min(count, max(rules()["farmCoinLimit"] - state["farmCoin"], 0))
        state["farmCoin"] += count
    _set_wallet(player_data, player_data["autochessPerm"]["shop"]["permShop"]["coin"] + count)
    return count


def _shop_data(shop_id):
    """One shop as the client's template shop reads it; ValueError for an unknown one."""
    season = season_table()["seasonShop"].copy()
    if shop_id == season["shopId"]:
        return season
    if shop_id != common_table()["permShopId"]:
        raise ValueError("Unknown shop")
    # No table holds the permanent shop.
    local = rules()["permShop"].copy()
    goods = {
        row["goodId"]: {"displayName": None, "sortId": index, "goodType": "NORMAL", "progressGoodId": None, **row}
        for index, row in enumerate(local["goods"], 1)
    }
    group_id = f"{shop_id}_tag_1"
    group = {
        "shopGroupId": group_id, "sortId": 1, "preGroup": None, "bkgIconId": None, "lockDesc": None,
        "shopGood": goods, "progressGoods": {},
    }
    return season | {
        "shopId": shop_id, "shopName": local["shopName"], "type": local["type"],
        "shopGroup": {group_id: group}, "accumulativePrizeGoods": {},
    }


def _goods(data):
    return {good_id: good for group in data["shopGroup"].values() for good_id, good in group["shopGood"].items()}


def _shop_state(player_data, shop_id):
    shops = player_data["autochessPerm"]["shop"]
    return shops["permShop"] if shop_id == common_table()["permShopId"] else shops["seasonShop"][shop_id]


def _record_purchase(shop, good_id, count):
    history = shop["info"].copy()
    for row in history:
        if row["id"] == good_id:
            row["count"] += count
            break
    else:
        history.append({"id": good_id, "count": count})
    shop["info"] = history


def _owns(player_data, item):
    """Whether a cosmetic good is owned already, however it was got."""
    kind, item_id = item["type"], item["id"]
    if kind == "CHAR_SKIN":
        return player_owns_skin(player_data, item_id)
    if kind == "EMOTICON_SET":
        return item_id in player_data["emoticon"]["unlockTheme"].copy()
    return kind == "PLAYER_AVATAR" and player_owns_opening_cosmetic(player_data, kind, item_id)


def _update_sold_out(player_data):
    """soldOut makes the client open the permanent shop first."""
    season = season_table()["seasonShop"].copy()
    shop = _shop_state(player_data, season["shopId"])
    sold_out = all(good_remaining(shop, good) == 0 for good in _goods(season).values())
    state = season_state(player_data)
    if state["soldOut"] != sold_out:
        state["soldOut"] = sold_out


def _open_shop(player_data, data):
    """The player's side of a shop; the client reads owned only from purchases, so record it as one."""
    shop = _shop_state(player_data, data["shopId"])
    for good_id, good in _goods(data).items():
        if _owns(player_data, good["item"]) and (left := good_remaining(shop, good)) > 0:
            _record_purchase(shop, good_id, left)
    _update_sold_out(player_data)
    return shop


def _grant(player_data, item, count, items):
    """Give `count` of an item and add what arrived to items."""
    kind, item_id = item["type"], item["id"]
    if kind == "AUTOCHESS_SKIN":
        skins = player_data["autochessPerm"]["skins"]
        if item_id in skins:
            return
        skins[item_id] = {"unlockTs": int(faketime()), "voiceLan": "NONE"}
    elif kind == "EMOTICON_SET":
        themes = player_data["emoticon"]["unlockTheme"].copy()
        if item_id in themes:
            return
        player_data["emoticon"]["unlockTheme"] = [*themes, item_id]
    else:
        grant_mission_reward(player_data, item, items, count)
        return
    items.append({"type": kind, "id": item_id, "count": 1})


def _refused(reason):
    return {"result": 1, "error": reason, "itemList": []}


def good_list(player_data, shop_id):
    """The reply of getGoodList."""
    data = _shop_data(shop_id)
    if activity_rewards():
        for group in data["shopGroup"].values():
            group.update(shopGood={}, progressGoods={})
        data["accumulativePrizeGoods"] = {}
    else:
        _open_shop(player_data, data)
    return {"data": data, "nextSyncTime": -1}


def buy_good(player_data, shop_id, good_id, count):
    """The reply of buyGood; nothing is taken unless the good was given."""
    if activity_rewards():
        return _refused("本赛季不开放兑换。")
    data = _shop_data(shop_id)
    shop = _open_shop(player_data, data)
    goods = _goods(data)
    if type(count) is not int or count <= 0 or good_id not in goods:
        return _refused("Unknown good or count")
    good = goods[good_id]
    remaining = good_remaining(shop, good)
    if 0 <= remaining < count:
        return _refused("Good sold out")
    price = good["price"] * count
    if shop["coin"] < price:
        return _refused("Not enough currency")
    items = []
    _grant(player_data, good["item"], count, items)
    if not items:
        return _refused("Item unavailable")
    _set_wallet(player_data, shop["coin"] - price)
    _record_purchase(shop, good_id, count)
    store = saved(player_data)
    store[SPENT] = store.get(SPENT, 0) + price
    # Only the season shop's spending leads to prizes.
    if data["shopId"] != common_table()["permShopId"]:
        shop["coinUsed"] += price
        _update_sold_out(player_data)
    refresh_opening_mission_medals(player_data, int(faketime()))
    return {"itemList": items}


def receive_prizes(player_data, shop_id):
    """Give every prize the spent total has reached and that was not given; the request names none."""
    if activity_rewards():
        return _refused("本赛季不开放兑换。")
    data = _shop_data(shop_id)
    shop = _open_shop(player_data, data)
    prizes = sorted(data["accumulativePrizeGoods"].values(), key=lambda prize: prize["sortId"])
    items = []
    for prize in prizes:
        received = shop["mainRewardRecv"].copy()
        if prize["prizeId"] in received or shop["coinUsed"] < prize["costTotal"]:
            continue
        item = {"id": prize["itemId"], "type": prize["itemType"], "count": prize["count"]}
        _grant(player_data, item, 1, items)
        shop["mainRewardRecv"] = [*received, prize["prizeId"]]
    return {"itemList": items}
