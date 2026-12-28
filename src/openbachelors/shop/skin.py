"""Skin shop 时装商店: prices, catalog and purchase."""
from fastapi.responses import JSONResponse

from ..const.json_const import false, null
from ..const.filepath import SKIN_TABLE
from ..util.const_json_loader import const_json_loader
from ..util.faketime import faketime
from ..mission.missions import record_opening_mission_progress
from ..user.profile_cosmetics import CosmeticGrantResult, grant_opening_cosmetic
from ..user.skin_reward import grant_opening_skin, player_owns_skin
from .goods import SHOP_CLIENT_TABLE


SKIN_PRICE_OVERRIDES = "data/opening_skin_prices.json"
SKIN_PURCHASE_BONUS = "data/opening_skin_purchase_bonus.json"


def skin_price(skin_id):
    """Official 源石 tier of a skin: its override, else the tier its skin_table row implies."""
    overrides = const_json_loader[SKIN_PRICE_OVERRIDES]
    if skin_id in overrides:
        return overrides[skin_id]
    skin = const_json_loader[SKIN_TABLE]["charSkins"][skin_id]
    # Tiers: user ruling 2026-12-07, evidence skin-prices.md rule A.
    if not skin["dynIllustId"]:
        return 18
    if skin["dynEntranceId"]:
        if skin["spDynIllustId"]:
            return 27
        if skin["voiceType"] == "ALL":
            return 24
    return 21


def skin_good_catalog():
    for skin_id, skin in const_json_loader[SKIN_TABLE]["charSkins"]:
        if "@" not in skin_id:
            continue
        display = skin["displaySkin"]
        if not display["skinName"]:
            continue
        price = skin_price(skin_id)
        yield {
            "goodId": f"SS_{skin_id}",
            "charId": skin["charId"],
            "skinId": skin_id,
            "slotId": display["sortId"],
            "skinName": display["skinName"],
            "currencyUnit": "DIAMOND",
            "originPrice": price,
            "price": price,
            "discount": 0,
            "desc1": null,
            "desc2": null,
            "startDateTime": -1,
            "endDateTime": -1,
            "isRedeem": false,
        }


def _skin_window_starts(now):
    """{skin id: latest start among its SKINSHOP carousel windows open at `now`}."""
    starts = {}
    for _, carousel in const_json_loader[SHOP_CLIENT_TABLE]["carousels"] or ():
        for _, item in carousel["items"] or ():
            if "cmd" not in item or item["cmd"] != "SKINSHOP" or "skinId" not in item:
                continue
            if "startTime" not in item or "endTime" not in item:
                continue
            start, end = item["startTime"], item["endTime"]
            if type(start) is int and type(end) is int and 0 <= start <= now <= end:
                starts[item["skinId"]] = max(start, starts.get(item["skinId"], 0))
    return starts


def skin_added_at(now):
    """Key of a skin: its getTime, or the start of the re-release window open now when that is later."""
    window_starts = _skin_window_starts(now)

    def added_at(good):
        display = const_json_loader[SKIN_TABLE]["charSkins"][good["skinId"]]["displaySkin"]
        times = [display["getTime"]] if "getTime" in display else []
        if good["skinId"] in window_starts:
            times.append(window_starts[good["skinId"]])
        return max(times, default=None)

    return added_at


def _grant_skin_bonus(player_data, skin_id, timestamp):
    granted = False
    for _, row in const_json_loader[SKIN_PURCHASE_BONUS]:
        if row["skinId"] == skin_id:
            result = grant_opening_cosmetic(
                player_data, "PLAYER_AVATAR", row["avatarId"], timestamp, source="shop"
            )
            granted |= result is CosmeticGrantResult.GRANTED
    return granted


def repair_skin_purchase_bonus(player_data, timestamp):
    """Grants the first-purchase avatar of every mapped skin the profile already owns."""
    repaired = False
    for _, row in const_json_loader[SKIN_PURCHASE_BONUS]:
        if player_owns_skin(player_data, row["skinId"]):
            repaired |= _grant_skin_bonus(player_data, row["skinId"], timestamp)
    return repaired


def skin_purchase_error(info):
    return JSONResponse(
        {"code": 5847, "msg": "invalid parameter", "info": info, "message": "server error"},
        status_code=400,
    )


def buy_skin_good(player_data, good_id):
    good = next((entry for entry in skin_good_catalog() if entry["goodId"] == good_id), None)
    if good is None:
        return skin_purchase_error("unknown skin good")

    skin_id = good["skinId"]
    if player_owns_skin(player_data, skin_id):
        if player_data.is_opening:
            return {"result": 0}
        return skin_purchase_error("skin already owned")

    status = player_data["status"]
    price = good["price"]
    if status["androidDiamond"] < price or status["iosDiamond"] < price:
        return skin_purchase_error("not enough diamond")

    status["androidDiamond"] -= price
    status["iosDiamond"] -= price
    grant_opening_skin(player_data, skin_id)
    if player_data.is_opening:
        _grant_skin_bonus(player_data, skin_id, int(faketime()))
        record_opening_mission_progress(player_data, "BuyShopItem", 1)
    return {"result": 0}
