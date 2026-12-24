import json

from fastapi import APIRouter
from fastapi import Request
from fastapi.responses import JSONResponse

from ..util.faketime import faketime
from ..util.migrations import PAID_RENAME_CARD_GOOD_ID, recover_paid_opening_rename_card
from ..shop.cash import (
    LOCAL_PAYMENT_APP,
    CashProduct,
    find_opening_cash_order,
    opening_cash_orders,
    opening_paid_amount_and_name,
    opening_pay_product,
    record_paid_opening_order,
    recharge_opening_profile,
    refresh_opening_cash_progress,
)
from ..shop.gp import buy_opening_bundle, refresh_bundle_receipt
from ..util.player_data import is_opening_mode, player_data_decorator

router = APIRouter()

UNREDEEMED_ORDER = 0
CASH_SHOP_TYPE, GP_SHOP_TYPE = 0, 2


def create_order_error(message: str):
    return JSONResponse({"result": 1, "error": message, "errMsg": message})


@router.post("/pay/createOrder")
@player_data_decorator
async def pay_createOrder(player_data, request: Request):
    if not player_data.is_opening:
        return JSONResponse({"detail": "Not Found"}, status_code=404)
    payload = await request.json()
    product = opening_pay_product(payload.get("goodId"))
    if product is None or str(payload.get("storeId")) != str(product.store_id):
        return create_order_error("未找到该充值档位")

    now = int(faketime())
    if isinstance(product, CashProduct):
        order_id, order = recharge_opening_profile(player_data, product, now)
    else:
        try:
            group, items = buy_opening_bundle(player_data, product.good_id, "CASH", now)
        except ValueError as error:
            return create_order_error(str(error))
        order_id, order = record_paid_opening_order(
            player_data, product, now, bundleGroup=group, items=items,
            amount=product.price * 100, productName=product.name,
        )
    extension = {
        "appCode": LOCAL_PAYMENT_APP,
        "amount": product.price * 100,
        "productName": product.name,
        "outOrderId": order_id,
        "ts": order["createTime"],
        "extension": {"appStoreProductId": product.good_id, "platform": 2},
    }
    return {
        "result": 0,
        "alertMinor": 0,
        "orderId": order_id,
        "extension": json.dumps(extension, ensure_ascii=False),
    }


@router.post("/pay/getUnconfirmedOrderIdList")
@player_data_decorator
async def pay_getUnconfirmedOrderIdList(player_data, request: Request):
    orders = opening_cash_orders(player_data) if player_data.is_opening else {}
    return {
        "orderIdList": [
            order_id for order_id, order in orders.items() if not order["confirmed"]
        ]
    }


@player_data_decorator
async def poll_opening_unconfirmed_orders(player_data, request: Request):
    return {
        "orderList": [
            {"id": order_id, "type": UNREDEEMED_ORDER}
            for order_id, order in opening_cash_orders(player_data).items()
            if not order["confirmed"]
        ]
    }


@router.post("/pay/pollUnconfirmedOrders")
async def pay_pollUnconfirmedOrders(request: Request):
    if not is_opening_mode():
        # The 20 s poll must not touch the legacy save files.
        return {"orderList": [], "playerDataDelta": {"modified": {}, "deleted": {}}}
    return await poll_opening_unconfirmed_orders(request=request)


@router.post("/pay/confirmOrder")
@player_data_decorator
async def pay_confirmOrder(player_data, request: Request):
    if not player_data.is_opening:
        return JSONResponse({"detail": "Not Found"}, status_code=404)
    payload = await request.json()
    order_id = payload.get("orderId")
    order = opening_cash_orders(player_data).get(order_id)
    if order is None:
        return JSONResponse({"result": 1, "error": "未找到该本地订单"})
    order["confirmed"] = True
    if "bundleGroup" in order:
        if order["goodId"] == PAID_RENAME_CARD_GOOD_ID:
            recover_paid_opening_rename_card(player_data)
        items = refresh_bundle_receipt(player_data, order, int(faketime()))
    else:
        # The client refreshes its wallet from the confirmation response.
        status = player_data["status"]
        player_data["status"] = {
            "androidDiamond": status["androidDiamond"],
            "iosDiamond": status["iosDiamond"],
        }
        refresh_opening_cash_progress(player_data)
        items = [{"id": "4002", "type": "DIAMOND", "count": order["diamonds"]}]
    return {
        "result": 0,
        "goodId": order["goodId"],
        "orderIdList": [order_id],
        "quantity": 1,
        "displayName": opening_paid_amount_and_name(order)[1],
        "shopType": GP_SHOP_TYPE if "bundleGroup" in order else CASH_SHOP_TYPE,
        "receiveItems": {"items": items},
        "specialGroup": [],
    }


@router.get("/pay/order/v1/state")
async def pay_order_state(orderId: str):
    if not is_opening_mode():
        return JSONResponse({"detail": "Not Found"}, status_code=404)
    order = await find_opening_cash_order(orderId)
    if order is None:
        return {"status": 101, "msg": "未找到该本地订单", "data": None, "type": "A"}
    amount, name = opening_paid_amount_and_name(order)
    return {
        "status": 0,
        "msg": "本地订单已发货",
        "type": "A",
        "data": {
            "productName": name,
            "amount": amount,
            "createTime": order["createTime"],
            "productType": 2,
            "appCode": LOCAL_PAYMENT_APP,
            "orderId": orderId,
            "orderType": 0,
            "pc": 1,
        },
    }
