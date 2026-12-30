from fastapi import APIRouter, HTTPException
from fastapi import Request
from fastapi.responses import JSONResponse

from ..util.player_data import player_data_decorator, serialize_legacy_player_request

from ..util.faketime import faketime
from ..shop.social import buy_opening_credit_good, credit_goods
from ..shop.furni import buy_opening_furniture, furniture_newest_first, furniture_list
from ..shop.high import buy_high, high_catalog
from ..shop.cash import cash_goods, refresh_opening_cash_progress
from ..shop.goods import (
    buy_opening_good,
    get_opening_low_groups,
    extra_goods,
    refresh_opening_shop,
)
from ..shop.gp import (
    buy_opening_bundle,
    client_bundle_catalog,
    bundle_purchase_state,
    refresh_bundle_shop,
)
from ..shop.home_bundles import push_home_bundle_rewards
from ..shop.low import low_good_catalog
from ..shop.ordering import (
    by_field,
    classic_good_kind,
    high_good_kind,
    keep_in_order,
    newest_first,
    pool_goods_key,
    rank_by_added,
)
from ..shop.gacha_skin import skin_blindbox_goods
from ..shop.voucher import (
    buy_voucher_good,
    contract_goods,
    decompose_classic_tokens,
    decompose_potential_tokens,
    intelligence_goods,
    model_goods,
    buy_classic,
    classic_catalog,
    record_owned_skins,
    refresh_contract_wallet,
    voucher_exchange_response,
)
from ..shop.skin import buy_skin_good, skin_added_at, skin_good_catalog

router = APIRouter()


@router.post("/shop/getSkinGoodList")
@player_data_decorator
async def shop_getSkinGoodList(player_data, request: Request):
    # The client lists skins by slotId descending (MuMu 2026-12-09), so the newest gets the highest.
    goods = rank_by_added(
        list(skin_good_catalog()), skin_added_at(int(faketime())), route="/shop/getSkinGoodList", field="slotId",
    )
    return {
        "goodList": goods,
        "gachaGoodList": skin_blindbox_goods(player_data, int(faketime())),
    }


@router.post("/shop/buySkinGood")
@player_data_decorator
async def shop_buySkinGood(player_data, request: Request):
    payload = await request.json()
    return buy_skin_good(player_data, payload.get("goodId"))


@router.post("/shop/getFurniGoodList")
@player_data_decorator
async def shop_getFurniGoodList(player_data, request: Request):
    if player_data.is_opening:
        return furniture_newest_first(furniture_list(int(faketime())))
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
        return credit_goods(player_data, int(faketime()))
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


@router.post("/shop/getLowGoodList")
@player_data_decorator
async def shop_getLowGoodList(player_data, request: Request):
    if not player_data.is_opening:
        return low_good_catalog()
    now = int(faketime())
    keep_in_order("/shop/getLowGoodList")
    refresh_opening_shop(player_data, "LS", now)
    return low_good_catalog(now)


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
        response = high_catalog(player_data, int(faketime()))
        goods = response["goodList"]
        response["goodList"] = newest_first(
            goods, pool_goods_key(goods, high_good_kind, reference_kinds=("one-time", "recurring")),
            route="/shop/getHighGoodList",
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
    return buy_high(player_data, payload.get("goodId"), payload.get("count", 1), int(faketime()))


@router.post("/shop/getClassicGoodList")
@player_data_decorator
async def shop_getClassicGoodList(player_data, request: Request):
    if player_data.is_opening:
        response = classic_catalog(player_data, int(faketime()))
        goods = response["goodList"]
        response["goodList"] = newest_first(
            goods, pool_goods_key(goods, classic_good_kind), route="/shop/getClassicGoodList",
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
    return buy_classic(player_data, payload["goodId"], payload.get("count", 1), int(faketime()))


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
        refresh_opening_shop(player_data, "ES", now)
        return {"goodList": extra_goods(now), "newFlag": [], "lastClick": now}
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
        player_data, "ES", extra_goods(now), payload["goodId"],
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
    goods = record_owned_skins(player_data, "REP", intelligence_goods()) if player_data.is_opening else []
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
    return {"goodList": cash_goods()}


@router.post("/shop/getGPGoodList")
@player_data_decorator
async def shop_getGPGoodList(player_data, request: Request):
    if player_data.is_opening:
        now = int(faketime())
        refresh_bundle_shop(player_data, player_data.extra_save.save_obj, now)
        response = client_bundle_catalog(now, player_data)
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
    response = {"result": 0, "items": items}
    push_home_bundle_rewards(player_data, response, payload["goodId"])
    return response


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
            ("ES", extra_goods(now)),
        ):
            if category in ids:
                refresh_opening_shop(player_data, category, now)
                result.update({
                    good["goodId"]: good["availCount"]
                    for good in goods if good["goodId"] in ids[category]
                })
        if "GP" in ids:
            result.update(bundle_purchase_state(player_data, ids["GP"], now))
        if "HS" in ids:
            result.update({
                good["goodId"]: good["availCount"]
                for good in high_catalog(player_data, now)["goodList"]
                if good["goodId"] in ids["HS"]
            })
        if "CLASSIC" in ids:
            result.update({
                good["goodId"]: good["availCount"]
                for good in classic_catalog(player_data, now)["goodList"]
                if good["goodId"] in ids["CLASSIC"]
            })
        if "REP" in ids:
            result.update({
                good["goodId"]: good["availCount"]
                for good in record_owned_skins(player_data, "REP", intelligence_goods())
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
