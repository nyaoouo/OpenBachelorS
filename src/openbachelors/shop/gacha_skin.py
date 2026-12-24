from random import choice

from ..const.filepath import SKIN_TABLE
from ..util.const_json_loader import const_json_loader
from ..depot.item_use import ItemUseError
from ..mission.missions import ITEM_TABLE, grant_mission_consumable
from ..user.profile_cosmetics import _detached_cosmetic_view
from ..util.skin_reward import grant_opening_skin, player_owns_skin


SKIN_BLINDBOX_POOL = "data/opening_skin_blindbox.json"
SKIN_BLINDBOX_GOOD_ID = "local_skin_recollection_5"
SKIN_BLINDBOX_ITEM_ID = "RandomSkinbox_5"
RECOLLECTION_VOUCHER_ID = "voucher_skin_2"
SALE_START = 1791518400
SALE_END = 1792699200
PRICE = 2800
PURCHASE_LIMIT = 6


def _sale_open(timestamp):
    return SALE_START <= timestamp < SALE_END


def opening_skin_blindbox_goods(player_data, timestamp):
    if not player_data.is_opening or not _sale_open(timestamp):
        return []

    items = const_json_loader[ITEM_TABLE]["items"]
    skin_table = const_json_loader[SKIN_TABLE]["charSkins"]
    return [{
        "goodId": SKIN_BLINDBOX_GOOD_ID,
        "goodName": items[SKIN_BLINDBOX_ITEM_ID]["name"],
        "startDateTime": SALE_START,
        "endDateTime": SALE_END - 1,
        "subtitleName": "",
        "slotId": items[SKIN_BLINDBOX_ITEM_ID]["sortId"],
        "currencyUnit": "DIAMOND_SHD",
        "price": PRICE,
        "count": PURCHASE_LIMIT,
        "gachaItemInfo": {
            "itemId": SKIN_BLINDBOX_ITEM_ID,
            "skins": [
                {
                    "skinId": skin_id,
                    "displayType": "SHOP",
                    "displayStr": skin_table[skin_id]["displaySkin"]["obtainApproach"],
                    "sortId": slot,
                    "price": 0,  # The original per-skin display prices were not captured.
                }
                for slot, skin_id in const_json_loader[SKIN_BLINDBOX_POOL]
            ],
            "displayStr": items[SKIN_BLINDBOX_ITEM_ID]["description"],
            "chooseSkinVoucherId": RECOLLECTION_VOUCHER_ID,
        },
        # The native selection preview hides on null. Its October catalogue is unverified.
        "chooseSkinVoucherInfo": None,
        "gachaVoucherDesc": items[SKIN_BLINDBOX_ITEM_ID]["description"],
        "selectionVoucherDesc": items[RECOLLECTION_VOUCHER_ID]["description"],
        "theme": "DEFAULT",
    }]


def _purchases(shop):
    if "SKIN" in shop and "gachaGood" in shop["SKIN"]:
        gacha_good = shop["SKIN"]["gachaGood"]
        if "info" in gacha_good:
            return gacha_good["info"].copy()
    return []


def buy_opening_skin_blindbox(player_data, good_id, timestamp):
    if good_id != SKIN_BLINDBOX_GOOD_ID or not _sale_open(timestamp):
        raise ItemUseError("时装回顾展商品未开放")

    shop = player_data["shop"]
    purchases = _purchases(shop)
    purchase = next((entry for entry in purchases if entry["id"] == good_id), None)
    if purchase is not None and purchase["count"] >= PURCHASE_LIMIT:
        raise ItemUseError("时装回顾展购买次数已用完")
    status = player_data["status"]
    if status["diamondShard"] < PRICE:
        raise ItemUseError("合成玉不足")

    ownership_view = _detached_cosmetic_view(player_data, "skin")
    unowned = [
        skin_id for _, skin_id in const_json_loader[SKIN_BLINDBOX_POOL]
        if not player_owns_skin(ownership_view, skin_id)
    ]
    if unowned:
        skin_id = choice(unowned)
        grant_opening_skin(player_data, skin_id, timestamp)
        items = []
    else:
        skin_id = ""
        # V079 has no expiry entry for this voucher.
        grant_mission_consumable(player_data, RECOLLECTION_VOUCHER_ID, 1, -1)
        items = [{"id": RECOLLECTION_VOUCHER_ID, "type": "VOUCHER_SKIN_V2", "count": 1}]

    if purchase is None:
        purchases.append({"id": good_id, "count": 1})
    else:
        purchase["count"] += 1
    shop["SKIN"] = {"gachaGood": {"info": purchases}}
    status["diamondShard"] -= PRICE
    return {"skinId": skin_id, "items": items}
