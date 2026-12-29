from collections import Counter
from copy import deepcopy

from ..const.filepath import GAMEDATA_CONST
from ..util.const_json_loader import const_json_loader
from ..mission.missions import ITEM_TABLE
from ..push_message import message, push
from ..quest.stage import refresh_player_opening_ap
from ..util.player_data import DeltaJson, OverlayJson


class ApRecoveryError(ValueError):
    pass


def add_ap(status, amount, timestamp):
    status["ap"] += amount
    if status["ap"] >= status["maxAp"]:
        status["lastApAddTime"] = max(timestamp, status["lastApAddTime"])


def consumable_read_view(player_data):
    key = "consumable"
    view = player_data.json_with_delta.const_json_like
    # Overlay reads create child deltas, so scan a detached view of the inventory.
    for delta in (player_data.sav_delta_json, player_data.sav_pending_delta_json):
        modified = {key: deepcopy(delta.modified_dict[key])} if key in delta.modified_dict else {}
        deleted = {key: deepcopy(delta.deleted_dict[key])} if key in delta.deleted_dict else {}
        view = OverlayJson(view, DeltaJson(modified, deleted))
    return view[key] if key in view else ()


def refresh_expired_ap_supplies(player_data, timestamp, response):
    supplies = const_json_loader[ITEM_TABLE]["apSupplies"]
    expired = []
    for item_id, stock in consumable_read_view(player_data):
        if item_id in supplies:
            for inst_id, entry in stock:
                if entry["count"] > 0 and 0 < entry["ts"] <= timestamp:
                    expired.append((entry["ts"], item_id, inst_id))
    if not expired:
        return

    consumables = player_data["consumable"]
    limit = const_json_loader[GAMEDATA_CONST]["apBuyThreshold"]
    for expiration, item_id, inst_id in sorted(expired):
        entry = consumables[item_id][inst_id]
        status = refresh_player_opening_ap(player_data, expiration)
        gained = min(entry["count"] * supplies[item_id]["ap"], limit - status["ap"])
        if gained > 0:
            add_ap(status, gained, expiration)
        entry["count"] = 0
    push(response, message("apSupplyAutoUse", {}))


def prepare_ap_recovery(player_data, timestamp, response):
    refresh_expired_ap_supplies(player_data, timestamp, response)
    return refresh_player_opening_ap(player_data, timestamp)


def buy_ap(player_data, timestamp, response):
    rules = const_json_loader[GAMEDATA_CONST]
    cost, amount = rules["apBuyCost"], rules["oneDiamondAp"]
    status = prepare_ap_recovery(player_data, timestamp, response)
    if min(status["androidDiamond"], status["iosDiamond"]) < cost:
        raise ApRecoveryError("剩余源石不足")
    if status["ap"] + amount > rules["apBuyThreshold"]:
        raise ApRecoveryError("回复后理智超过上限")

    status["androidDiamond"] -= cost
    status["iosDiamond"] -= cost
    add_ap(status, amount, timestamp)


def use_ap_supplies(player_data, items, timestamp, response):
    if not isinstance(items, list) or not items:
        raise ApRecoveryError("请选择要使用的理智药剂")

    supplies = const_json_loader[ITEM_TABLE]["apSupplies"]
    counts = Counter()
    for item in items:
        item_id = item.get("itemId") if isinstance(item, dict) else None
        if not isinstance(item_id, str) or item_id not in supplies:
            raise ApRecoveryError("该道具不是理智药剂")
        count = item.get("cnt")
        if type(count) is not int or count <= 0:
            raise ApRecoveryError("理智药剂使用数量无效")
        counts[item_id, str(item.get("instId"))] += count

    status = prepare_ap_recovery(player_data, timestamp, response)
    consumables = player_data["consumable"]
    amount = 0
    for (item_id, inst_id), count in counts.items():
        if item_id not in consumables or inst_id not in consumables[item_id]:
            raise ApRecoveryError("理智药剂不存在")
        entry = consumables[item_id][inst_id]
        if entry["count"] < count or 0 < entry["ts"] <= timestamp:
            raise ApRecoveryError("理智药剂已到期或数量不足")
        amount += count * supplies[item_id]["ap"]

    if status["ap"] + amount > const_json_loader[GAMEDATA_CONST]["apBuyThreshold"]:
        raise ApRecoveryError("回复后理智超过上限")

    for (item_id, inst_id), count in counts.items():
        consumables[item_id][inst_id]["count"] -= count
    add_ap(status, amount, timestamp)
