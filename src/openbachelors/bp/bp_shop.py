from fastapi import APIRouter, HTTPException
from fastapi import Request
from fastapi.responses import JSONResponse

from ..const.json_const import true, false, null
from ..const.filepath import CONFIG_JSON, SKIN_TABLE, VERSION_JSON
from ..util.const_json_loader import const_json_loader
from ..util.player_data import player_data_decorator, serialize_legacy_player_request

from ..util.faketime import faketime
from ..util.opening_credit_shop import buy_opening_credit_good, opening_credit_goods
from ..util.opening_furniture_shop import buy_opening_furniture, furniture_newest_first, opening_furniture_list
from ..util.opening_high_voucher_shop import opening_buy_high, opening_high_catalog
from ..util.opening_mission import record_opening_mission_progress
from ..util.opening_profile_cosmetics import CosmeticGrantResult, grant_opening_cosmetic
from ..util.opening_recharge import opening_cash_goods, refresh_opening_cash_progress
from ..util.opening_shop import (
    buy_opening_good,
    get_opening_low_groups,
    opening_extra_goods,
    opening_good_remaining,
    refresh_opening_shop,
    SHOP_CLIENT_TABLE,
)
from ..util.opening_shop_bundles import (
    buy_opening_bundle,
    opening_bundle_catalog,
    opening_bundle_purchase_state,
    refresh_bundle_shop,
)
from ..util.opening_shop_order import by_field, current_pool_key, keep_in_order, newest_first, rank_by_added
from ..util.opening_skin_blindbox import opening_skin_blindbox_goods
from ..util.opening_voucher_shop import (
    buy_voucher_good,
    contract_goods,
    decompose_classic_tokens,
    decompose_potential_tokens,
    intelligence_goods,
    listed_voucher_goods,
    model_goods,
    opening_buy_classic,
    opening_classic_catalog,
    refresh_contract_wallet,
    voucher_exchange_response,
)
from ..util.skin_reward import grant_opening_skin, player_owns_skin

router = APIRouter()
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
        display = skin["displaySkin"]
        if "@" not in skin_id or not display["skinName"]:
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


def _skin_added_at(now):
    """Key of a skin: its getTime, or the start of the re-release window open now when that is later."""
    window_starts = _skin_window_starts(now)

    def added_at(good):
        display = const_json_loader[SKIN_TABLE]["charSkins"][good["skinId"]]["displaySkin"]
        times = [display["getTime"]] if "getTime" in display else []
        if good["skinId"] in window_starts:
            times.append(window_starts[good["skinId"]])
        return max(times, default=None)

    return added_at


def _high_good_kind(good):
    """'one-time' for a voucher skin, 'recurring' for a month's ladder or module, else the open pool's."""
    good_id = good["goodId"]
    if good_id.startswith(("HS_opening_skin_", "HS_opening_meteor_")):
        return "one-time"
    if good["progressGoodId"] is not None or good_id.startswith("HS_opening_module_"):
        return "recurring"
    return "pool"


def _classic_good_kind(good):
    if good["goodId"].startswith("KS_skin_"):
        return "one-time"
    return "recurring" if "progressGoodId" in good and good["progressGoodId"] is not None else "pool"


def _pool_goods_key(goods, kind):
    return current_pool_key(
        goods, pool=lambda good: kind(good) == "pool", one_time=lambda good: kind(good) == "one-time",
    )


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


@router.post("/shop/getSkinGoodList")
@player_data_decorator
async def shop_getSkinGoodList(player_data, request: Request):
    # The client lists skins by slotId descending (MuMu 2026-12-09), so the newest gets the highest.
    goods = rank_by_added(
        list(skin_good_catalog()), _skin_added_at(int(faketime())), route="/shop/getSkinGoodList", field="slotId",
    )
    return {
        "goodList": goods,
        "gachaGoodList": opening_skin_blindbox_goods(player_data, int(faketime())),
    }


@router.post("/shop/buySkinGood")
@player_data_decorator
async def shop_buySkinGood(player_data, request: Request):
    payload = await request.json()
    good_id = payload.get("goodId")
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


@router.post("/shop/getFurniGoodList")
@player_data_decorator
async def shop_getFurniGoodList(player_data, request: Request):
    if player_data.is_opening:
        return furniture_newest_first(opening_furniture_list(int(faketime())))
    return {"goods": [], "groups": []}


@router.post("/shop/buyFurniGood")
@player_data_decorator
async def shop_buyFurniGood(player_data, request: Request):
    if not player_data.is_opening:
        raise HTTPException(status_code=404)
    payload = await request.json()
    order = [(payload["goodId"], payload["buyCount"])]
    return buy_opening_furniture(player_data, order, payload["costType"], int(faketime()))


@router.post("/shop/buyFurniGroup")
@player_data_decorator
async def shop_buyFurniGroup(player_data, request: Request):
    if not player_data.is_opening:
        raise HTTPException(status_code=404)
    payload = await request.json()
    order = [(item["id"], item["count"]) for item in payload["goods"]]
    return buy_opening_furniture(
        player_data, order, payload["costType"], int(faketime()), group_id=payload["groupId"],
    )


@router.post("/shop/getSocialGoodList")
@player_data_decorator
async def shop_getSocialGoodList(player_data, request: Request):
    if player_data.is_opening:
        keep_in_order("/shop/getSocialGoodList")
        return opening_credit_goods(player_data, int(faketime()))
    request_json = await request.json()
    response = {
        "goodList": [],
        "charPurchase": {
            "char_198_blackd": 6,
            "char_187_ccheal": 6,
            "char_260_durnar": 6,
        },
        "costSocialPoint": 99999999,
        "creditGroup": "creditGroup2",
    }
    return response


@router.post("/shop/buySocialGood")
@player_data_decorator
async def shop_buySocialGood(player_data, request: Request):
    if not player_data.is_opening:
        raise HTTPException(status_code=404)
    payload = await request.json()
    return buy_opening_credit_good(
        player_data, payload["goodId"], payload["count"], int(faketime())
    )


def low_good_catalog():
    # Stage-2 rows and limits: PRTS 采购中心/凭证交易所 rev 451223; four T3 unlimited since 2026-11-01 (感谢庆典2026).
    response = {
        "groups": [
            "lggShdShopnumber84_Group_1",
            "lggShdShopnumber84_Group_2",
            "lggShdShopnumber84_Group_3",
        ],
        "goodList": [
            {
                "goodId": "LS_lggShdShopnumber84_1",
                "groupId": "lggShdShopnumber84_Group_1",
                "displayName": "寻访凭证",
                "originPrice": 240,
                "price": 240,
                "discount": 0,
                "slotId": 1,
                "availCount": 2,
                "item": {"id": "7003", "count": 1, "type": "TKT_GACHA"},
                "disableMax": false,
            },
            {
                "goodId": "LS_lggShdShopnumber84_2",
                "groupId": "lggShdShopnumber84_Group_1",
                "displayName": "招聘许可",
                "originPrice": 8,
                "price": 8,
                "discount": 0,
                "slotId": 2,
                "availCount": 15,
                "item": {"id": "7001", "count": 1, "type": "TKT_RECRUIT"},
                "disableMax": false,
            },
            {
                "goodId": "LS_lggShdShopnumber84_3",
                "groupId": "lggShdShopnumber84_Group_1",
                "displayName": "合成玉",
                "originPrice": 40,
                "price": 40,
                "discount": 0,
                "slotId": 3,
                "availCount": 6,
                "item": {"id": "4003", "count": 100, "type": "DIAMOND_SHD"},
                "disableMax": false,
            },
            {
                "goodId": "LS_lggShdShopnumber84_4",
                "groupId": "lggShdShopnumber84_Group_1",
                "displayName": "中级作战记录",
                "originPrice": 10,
                "price": 10,
                "discount": 0,
                "slotId": 4,
                "availCount": 15,
                "item": {"id": "2003", "count": 4, "type": "CARD_EXP"},
                "disableMax": false,
            },
            {
                "goodId": "LS_lggShdShopnumber84_5",
                "groupId": "lggShdShopnumber84_Group_1",
                "displayName": "龙门币",
                "originPrice": 10,
                "price": 10,
                "discount": 0,
                "slotId": 5,
                "availCount": 15,
                "item": {"id": "4001", "count": 4000, "type": "GOLD"},
                "disableMax": false,
            },
            {
                "goodId": "LS_lggShdShopnumber84_6",
                "groupId": "lggShdShopnumber84_Group_1",
                "displayName": "赤金",
                "originPrice": 10,
                "price": 10,
                "discount": 0,
                "slotId": 6,
                "availCount": 15,
                "item": {"id": "3003", "count": 8, "type": "MATERIAL"},
                "disableMax": false,
            },
            {
                "goodId": "LS_lggShdShopnumber84_7",
                "groupId": "lggShdShopnumber84_Group_1",
                "displayName": "家具零件",
                "originPrice": 40,
                "price": 40,
                "discount": 0,
                "slotId": 7,
                "availCount": 5,
                "item": {"id": "3401", "count": 100, "type": "MATERIAL"},
                "disableMax": false,
            },
            {
                "goodId": "LS_lggShdShopnumber84_8",
                "groupId": "lggShdShopnumber84_Group_2",
                "displayName": "公开招募★3兑换券·I",
                "originPrice": 200,
                "price": 200,
                "discount": 0,
                "slotId": 1,
                "availCount": 1,
                "item": {
                    "id": "voucher_recruitR3_1",
                    "count": 1,
                    "type": "VOUCHER_PICK",
                },
                "disableMax": false,
            },
            {
                "goodId": "LS_lggShdShopnumber84_9",
                "groupId": "lggShdShopnumber84_Group_2",
                "displayName": "公开招募★4兑换券·I",
                "originPrice": 750,
                "price": 750,
                "discount": 0,
                "slotId": 2,
                "availCount": 1,
                "item": {
                    "id": "voucher_recruitR4_1",
                    "count": 1,
                    "type": "VOUCHER_PICK",
                },
                "disableMax": false,
            },
            {
                "goodId": "LS_lggShdShopnumber84_10",
                "groupId": "lggShdShopnumber84_Group_2",
                "displayName": "寻访凭证",
                "originPrice": 450,
                "price": 450,
                "discount": 0,
                "slotId": 3,
                "availCount": 2,
                "item": {"id": "7003", "count": 1, "type": "TKT_GACHA"},
                "disableMax": false,
            },
            {
                "goodId": "LS_lggShdShopnumber84_11",
                "groupId": "lggShdShopnumber84_Group_2",
                "displayName": "招聘许可",
                "originPrice": 15,
                "price": 15,
                "discount": 0,
                "slotId": 4,
                "availCount": 20,
                "item": {"id": "7001", "count": 1, "type": "TKT_RECRUIT"},
                "disableMax": false,
            },
            {
                "goodId": "LS_lggShdShopnumber84_12",
                "groupId": "lggShdShopnumber84_Group_2",
                "displayName": "固源岩组",
                "originPrice": 25,
                "price": 25,
                "discount": 0,
                "slotId": 5,
                "availCount": 15,
                "item": {"id": "30013", "count": 1, "type": "MATERIAL"},
                "disableMax": false,
            },
            {
                "goodId": "LS_lggShdShopnumber84_13",
                "groupId": "lggShdShopnumber84_Group_2",
                "displayName": "糖组",
                "originPrice": 30,
                "price": 30,
                "discount": 0,
                "slotId": 6,
                "availCount": 15,
                "item": {"id": "30023", "count": 1, "type": "MATERIAL"},
                "disableMax": false,
            },
            {
                "goodId": "LS_lggShdShopnumber84_14",
                "groupId": "lggShdShopnumber84_Group_2",
                "displayName": "聚酸酯组",
                "originPrice": 30,
                "price": 30,
                "discount": 0,
                "slotId": 7,
                "availCount": 15,
                "item": {"id": "30033", "count": 1, "type": "MATERIAL"},
                "disableMax": false,
            },
            {
                "goodId": "LS_lggShdShopnumber84_15",
                "groupId": "lggShdShopnumber84_Group_2",
                "displayName": "异铁组",
                "originPrice": 35,
                "price": 35,
                "discount": 0,
                "slotId": 8,
                "availCount": 15,
                "item": {"id": "30043", "count": 1, "type": "MATERIAL"},
                "disableMax": false,
            },
            {
                "goodId": "LS_lggShdShopnumber84_16",
                "groupId": "lggShdShopnumber84_Group_2",
                "displayName": "酮凝集组",
                "originPrice": 35,
                "price": 35,
                "discount": 0,
                "slotId": 9,
                "availCount": 15,
                "item": {"id": "30053", "count": 1, "type": "MATERIAL"},
                "disableMax": false,
            },
            {
                "goodId": "LS_lggShdShopnumber84_17",
                "groupId": "lggShdShopnumber84_Group_2",
                "displayName": "全新装置",
                "originPrice": 45,
                "price": 45,
                "discount": 0,
                "slotId": 10,
                "availCount": 10,
                "item": {"id": "30063", "count": 1, "type": "MATERIAL"},
                "disableMax": false,
            },
            {
                "goodId": "LS_lggShdShopnumber84_18",
                "groupId": "lggShdShopnumber84_Group_2",
                "displayName": "扭转醇",
                "originPrice": 30,
                "price": 30,
                "discount": 0,
                "slotId": 11,
                "availCount": -1,
                "item": {"id": "30073", "count": 1, "type": "MATERIAL"},
                "disableMax": false,
            },
            {
                "goodId": "LS_lggShdShopnumber84_19",
                "groupId": "lggShdShopnumber84_Group_2",
                "displayName": "轻锰矿",
                "originPrice": 35,
                "price": 35,
                "discount": 0,
                "slotId": 12,
                "availCount": -1,
                "item": {"id": "30083", "count": 1, "type": "MATERIAL"},
                "disableMax": false,
            },
            {
                "goodId": "LS_lggShdShopnumber84_20",
                "groupId": "lggShdShopnumber84_Group_2",
                "displayName": "研磨石",
                "originPrice": 40,
                "price": 40,
                "discount": 0,
                "slotId": 13,
                "availCount": -1,
                "item": {"id": "30093", "count": 1, "type": "MATERIAL"},
                "disableMax": false,
            },
            {
                "goodId": "LS_lggShdShopnumber84_21",
                "groupId": "lggShdShopnumber84_Group_2",
                "displayName": "RMA70-12",
                "originPrice": 45,
                "price": 45,
                "discount": 0,
                "slotId": 14,
                "availCount": -1,
                "item": {"id": "30103", "count": 1, "type": "MATERIAL"},
                "disableMax": false,
            },
            {
                "goodId": "LS_lggShdShopnumber84_22",
                "groupId": "lggShdShopnumber84_Group_2",
                "displayName": "凝胶",
                "originPrice": 40,
                "price": 40,
                "discount": 0,
                "slotId": 15,
                "availCount": 10,
                "item": {"id": "31013", "count": 1, "type": "MATERIAL"},
                "disableMax": false,
            },
            {
                "goodId": "LS_lggShdShopnumber84_23",
                "groupId": "lggShdShopnumber84_Group_2",
                "displayName": "炽合金",
                "originPrice": 35,
                "price": 35,
                "discount": 0,
                "slotId": 16,
                "availCount": 10,
                "item": {"id": "31023", "count": 1, "type": "MATERIAL"},
                "disableMax": false,
            },
            {
                "goodId": "LS_lggShdShopnumber84_24",
                "groupId": "lggShdShopnumber84_Group_2",
                "displayName": "晶体元件",
                "originPrice": 30,
                "price": 30,
                "discount": 0,
                "slotId": 17,
                "availCount": 10,
                "item": {"id": "31033", "count": 1, "type": "MATERIAL"},
                "disableMax": false,
            },
            {
                "goodId": "LS_lggShdShopnumber84_25",
                "groupId": "lggShdShopnumber84_Group_2",
                "displayName": "半自然溶剂",
                "originPrice": 40,
                "price": 40,
                "discount": 0,
                "slotId": 18,
                "availCount": 10,
                "item": {"id": "31043", "count": 1, "type": "MATERIAL"},
                "disableMax": false,
            },
            {
                "goodId": "LS_lggShdShopnumber84_26",
                "groupId": "lggShdShopnumber84_Group_2",
                "displayName": "化合切削液",
                "originPrice": 40,
                "price": 40,
                "discount": 0,
                "slotId": 19,
                "availCount": 10,
                "item": {"id": "31053", "count": 1, "type": "MATERIAL"},
                "disableMax": false,
            },
            {
                "goodId": "LS_lggShdShopnumber84_27",
                "groupId": "lggShdShopnumber84_Group_2",
                "displayName": "转质盐组",
                "originPrice": 45,
                "price": 45,
                "discount": 0,
                "slotId": 20,
                "availCount": 10,
                "item": {"id": "31063", "count": 1, "type": "MATERIAL"},
                "disableMax": false,
            },
            {
                "goodId": "LS_lggShdShopnumber84_28",
                "groupId": "lggShdShopnumber84_Group_2",
                "displayName": "褐素纤维",
                "originPrice": 40,
                "price": 40,
                "discount": 0,
                "slotId": 21,
                "availCount": 10,
                "item": {"id": "31073", "count": 1, "type": "MATERIAL"},
                "disableMax": false,
            },
            {
                "goodId": "LS_lggShdShopnumber84_29",
                "groupId": "lggShdShopnumber84_Group_2",
                "displayName": "环烃聚质",
                "originPrice": 45,
                "price": 45,
                "discount": 0,
                "slotId": 22,
                "availCount": 10,
                "item": {"id": "31083", "count": 1, "type": "MATERIAL"},
                "disableMax": false,
            },
            {
                "goodId": "LS_lggShdShopnumber84_30",
                "groupId": "lggShdShopnumber84_Group_2",
                "displayName": "类凝结核",
                "originPrice": 40,
                "price": 40,
                "discount": 0,
                "slotId": 23,
                "availCount": 10,
                "item": {"id": "31093", "count": 1, "type": "MATERIAL"},
                "disableMax": false,
            },
            {
                "goodId": "LS_lggShdShopnumber84_33",
                "groupId": "lggShdShopnumber84_Group_2",
                "displayName": "液化高能气体",
                "originPrice": 45,
                "price": 45,
                "discount": 0,
                "slotId": 24,
                "availCount": 10,
                "item": {"id": "31103", "count": 1, "type": "MATERIAL"},
                "disableMax": false,
            },
            {
                "goodId": "LS_lggShdShopnumber84_34",
                "groupId": "lggShdShopnumber84_Group_2",
                "displayName": "电极单元",
                "originPrice": 40,
                "price": 40,
                "discount": 0,
                "slotId": 25,
                "availCount": 10,
                "item": {"id": "31113", "count": 1, "type": "MATERIAL"},
                "disableMax": false,
            },
            {
                "goodId": "LS_lggShdShopnumber84_35",
                "groupId": "lggShdShopnumber84_Group_2",
                "displayName": "龙门币",
                "originPrice": 25,
                "price": 25,
                "discount": 0,
                "slotId": 26,
                "availCount": 15,
                "item": {"id": "4001", "count": 4000, "type": "GOLD"},
                "disableMax": false,
            },
            {
                "goodId": "LS_lggShdShopnumber84_36",
                "groupId": "lggShdShopnumber84_Group_2",
                "displayName": "高级作战记录",
                "originPrice": 25,
                "price": 25,
                "discount": 0,
                "slotId": 27,
                "availCount": 15,
                "item": {"id": "2004", "count": 2, "type": "CARD_EXP"},
                "disableMax": false,
            },
            {
                "goodId": "LS_lggShdShopnumber84_37",
                "groupId": "lggShdShopnumber84_Group_2",
                "displayName": "技巧概要·卷2",
                "originPrice": 20,
                "price": 20,
                "discount": 0,
                "slotId": 28,
                "availCount": 15,
                "item": {"id": "3302", "count": 3, "type": "MATERIAL"},
                "disableMax": false,
            },
            {
                "goodId": "LS_lggShdShopnumber84_31",
                "groupId": "lggShdShopnumber84_Group_3",
                "displayName": "龙门币",
                "originPrice": 100,
                "price": 100,
                "discount": 0,
                "slotId": 1,
                "availCount": 15,
                "item": {"id": "4001", "count": 10000, "type": "GOLD"},
                "disableMax": false,
            },
            {
                "goodId": "LS_lggShdShopnumber84_32",
                "groupId": "lggShdShopnumber84_Group_3",
                "displayName": "合成玉",
                "originPrice": 50,
                "price": 50,
                "discount": 0,
                "slotId": 2,
                "availCount": -1,
                "item": {"id": "4003", "count": 30, "type": "DIAMOND_SHD"},
                "disableMax": false,
            },
        ],
        "shopEndTime": 2147483647,
        "newFlag": [],
        "groupsInfo": [
            {"groupId": "lggShdShopnumber84_Group_1", "lggThreshold": 0},
            {"groupId": "lggShdShopnumber84_Group_2", "lggThreshold": 1490},
            # 1490 + 10500 (same PRTS rev); limited stage-2 rows total 10375, so the unlock needs unlimited buys.
            {"groupId": "lggShdShopnumber84_Group_3", "lggThreshold": 11990},
        ],
        "type": 0,
    }
    return response


@router.post("/shop/getLowGoodList")
@player_data_decorator
async def shop_getLowGoodList(player_data, request: Request):
    response = low_good_catalog()
    if player_data.is_opening:
        keep_in_order("/shop/getLowGoodList")
        shop = refresh_opening_shop(player_data, "LS", int(faketime()))
        for good in response["goodList"]:
            good["availCount"] = opening_good_remaining(shop, good)
    return response


@router.post("/shop/buyLowGood")
@player_data_decorator
async def shop_buyLowGood(player_data, request: Request):
    if not player_data.is_opening:
        raise HTTPException(status_code=404)
    payload = await request.json()
    now = int(faketime())
    catalog = low_good_catalog()
    shop = refresh_opening_shop(player_data, "LS", now)
    groups = get_opening_low_groups(shop, catalog)
    goods = [good for good in catalog["goodList"] if good["groupId"] in groups]
    return buy_opening_good(
        player_data, "LS", goods, payload["goodId"], payload.get("count", 1), now
    )


@router.post("/shop/getHighGoodList")
@player_data_decorator
async def shop_getHighGoodList(player_data, request: Request):
    if player_data.is_opening:
        response = opening_high_catalog(player_data, int(faketime()))
        goods = response["goodList"]
        response["goodList"] = newest_first(
            goods, _pool_goods_key(goods, _high_good_kind), route="/shop/getHighGoodList",
            renumber=("slotId", "number"),
        )
        return response
    return {"goodList": [], "progressGoodList": {}, "newFlag": []}


@router.post("/shop/buyHighGood")
@player_data_decorator
async def shop_buyHighGood(player_data, request: Request):
    if not player_data.is_opening:
        raise HTTPException(status_code=404)
    payload = await request.json()
    return opening_buy_high(player_data, payload.get("goodId"), payload.get("count", 1), int(faketime()))


@router.post("/shop/getClassicGoodList")
@player_data_decorator
async def shop_getClassicGoodList(player_data, request: Request):
    if player_data.is_opening:
        response = opening_classic_catalog(player_data, int(faketime()))
        goods = response["goodList"]
        response["goodList"] = newest_first(
            goods, _pool_goods_key(goods, _classic_good_kind), route="/shop/getClassicGoodList",
            renumber=("slotId", "number"),
        )
        return response
    response = {
        "goodList": [],
        "progressGoodList": {},
        "newFlag": [],
    }
    return response


@router.post("/shop/buyClassicGood")
@player_data_decorator
async def shop_buyClassicGood(player_data, request: Request):
    if not player_data.is_opening:
        raise HTTPException(status_code=404)
    payload = await request.json()
    return opening_buy_classic(player_data, payload["goodId"], payload.get("count", 1), int(faketime()))


@router.post("/shop/decomposePotentialItem")
@serialize_legacy_player_request
@player_data_decorator
async def shop_decomposePotentialItem(player_data, request: Request):
    payload = await request.json()
    return decompose_potential_tokens(player_data, payload["charInstIdList"])


@router.post("/shop/decomposeClassicPotentialItem")
@player_data_decorator
async def shop_decomposeClassicPotentialItem(player_data, request: Request):
    if not player_data.is_opening:
        raise HTTPException(status_code=404)
    payload = await request.json()
    return decompose_classic_tokens(player_data, payload["charInstIdList"])


@router.post("/shop/getExtraGoodList")
@player_data_decorator
async def shop_getExtraGoodList(player_data, request: Request):
    request_json = await request.json()
    if player_data.is_opening:
        now = int(faketime())
        keep_in_order("/shop/getExtraGoodList")
        shop = refresh_opening_shop(player_data, "ES", now)
        goods = opening_extra_goods(now)
        for good in goods:
            good["availCount"] = opening_good_remaining(shop, good)
        return {"goodList": goods, "newFlag": [], "lastClick": now}
    response = {
        "goodList": [],
        "newFlag": [],
        "lastClick": 1700000000,
    }
    return response


@router.post("/shop/buyExtraGood")
@player_data_decorator
async def shop_buyExtraGood(player_data, request: Request):
    if not player_data.is_opening:
        raise HTTPException(status_code=404)
    payload = await request.json()
    now = int(faketime())
    return buy_opening_good(
        player_data, "ES", opening_extra_goods(now), payload["goodId"],
        payload.get("count", 1), now
    )


def _newest_exchange_goods(response, route):
    response["goodList"] = newest_first(
        response["goodList"], by_field("startTime"), route=route,
    )
    return response


@router.post("/shop/getEPGSGoodList")
@player_data_decorator
async def shop_getEPGSGoodList(player_data, request: Request):
    if not player_data.is_opening:
        return {"goodList": []}
    refresh_contract_wallet(player_data, int(faketime()))
    return _newest_exchange_goods(voucher_exchange_response(model_goods()), "/shop/getEPGSGoodList")


@router.post("/shop/buyEPGSGood")
@player_data_decorator
async def shop_buyEPGSGood(player_data, request: Request):
    if not player_data.is_opening:
        raise HTTPException(status_code=404)
    payload = await request.json()
    now = int(faketime())
    refresh_contract_wallet(player_data, now)
    return buy_voucher_good(
        player_data, "EPGS", model_goods(), payload["goodId"], payload.get("count", 1), now,
    )


@router.post("/shop/getRepGoodList")
@player_data_decorator
async def shop_getRepGoodList(player_data, request: Request):
    goods = listed_voucher_goods(player_data, "REP", intelligence_goods()) if player_data.is_opening else []
    return _newest_exchange_goods(voucher_exchange_response(goods), "/shop/getRepGoodList")


@router.post("/shop/buyRepGood")
@player_data_decorator
async def shop_buyRepGood(player_data, request: Request):
    if not player_data.is_opening:
        raise HTTPException(status_code=404)
    payload = await request.json()
    return buy_voucher_good(
        player_data, "REP", intelligence_goods(), payload["goodId"], payload.get("count", 1), int(faketime()),
    )


@router.post("/shop/getCashGoodList")
@player_data_decorator
async def shop_getCashGoodList(player_data, request: Request):
    if not player_data.is_opening:
        return {"goodList": []}
    refresh_opening_cash_progress(player_data)
    keep_in_order("/shop/getCashGoodList")
    return {"goodList": opening_cash_goods()}


@router.post("/shop/getGPGoodList")
@player_data_decorator
async def shop_getGPGoodList(player_data, request: Request):
    if player_data.is_opening:
        now = int(faketime())
        refresh_bundle_shop(player_data, player_data.extra_save.save_obj, now)
        response = opening_bundle_catalog(now, player_data)
        response["oneTimeGP"] = newest_first(
            response["oneTimeGP"], by_field("startDateTime"), route="/shop/getGPGoodList",
        )
        return response
    response = {
        "weeklyGroup": {},
        "monthlyGroup": {},
        "monthlySub": [],
        "levelGP": [],
        "oneTimeGP": [],
        "chooseGroup": [],
        "condtionTriggerGroup": [],
    }
    return response


@router.post("/shop/buyGPGood")
@player_data_decorator
async def shop_buyGPGood(player_data, request: Request):
    if not player_data.is_opening:
        return JSONResponse({"detail": "Not Found"}, status_code=404)
    payload = await request.json()
    try:
        _, items = buy_opening_bundle(player_data, payload.get("goodId"), "DIAMOND", int(faketime()))
    except ValueError as error:
        return JSONResponse({"result": 1, "error": str(error)})
    return {"result": 0, "items": items}


@router.post("/shop/getGoodPurchaseState")
@player_data_decorator
async def shop_getGoodPurchaseState(player_data, request: Request):
    request_json = await request.json()
    if player_data.is_opening:
        now = int(faketime())
        ids = request_json.get("goodIdMap", {})
        result = {}
        for category, goods in (
            ("LS", low_good_catalog()["goodList"]),
            ("ES", opening_extra_goods(now)),
        ):
            if category in ids:
                shop = refresh_opening_shop(player_data, category, now)
                result.update({
                    good["goodId"]: opening_good_remaining(shop, good)
                    for good in goods if good["goodId"] in ids[category]
                })
        if "GP" in ids:
            result.update(opening_bundle_purchase_state(player_data, ids["GP"], now))
        if "HS" in ids:
            result.update({
                good["goodId"]: good["availCount"]
                for good in opening_high_catalog(player_data, now)["goodList"]
                if good["goodId"] in ids["HS"]
            })
        if "CLASSIC" in ids:
            result.update({
                good["goodId"]: good["availCount"]
                for good in opening_classic_catalog(player_data, now)["goodList"]
                if good["goodId"] in ids["CLASSIC"]
            })
        if "REP" in ids:
            result.update({
                good["goodId"]: good["availCount"]
                for good in listed_voucher_goods(player_data, "REP", intelligence_goods())
                if good["goodId"] in ids["REP"]
            })
        return {"result": result}
    response = {
        "result": {},
    }
    return response


@router.post("/shop/getLMTGSGoodList")
@player_data_decorator
async def shop_getLMTGSGoodList(player_data, request: Request):
    if not player_data.is_opening:
        return {"goodList": []}
    now = int(faketime())
    refresh_contract_wallet(player_data, now)
    return _newest_exchange_goods(voucher_exchange_response(contract_goods(now)), "/shop/getLMTGSGoodList")


@router.post("/shop/buyLMTGSGood")
@player_data_decorator
async def shop_buyLMTGSGood(player_data, request: Request):
    if not player_data.is_opening:
        raise HTTPException(status_code=404)
    payload = await request.json()
    now = int(faketime())
    refresh_contract_wallet(player_data, now)
    return buy_voucher_good(
        player_data, "LMTGS", contract_goods(now), payload["goodId"], payload.get("count", 1), now,
    )
