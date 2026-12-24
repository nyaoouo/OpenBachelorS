from collections import Counter
from pathlib import Path
from typing import NamedTuple
from uuid import uuid4

from ..const.filepath import OPENING_SAV_DIRPATH
from ..util.helper import get_username_by_token
from ..util.profile_store import (
    get_opening_profile_lock,
    get_opening_profile_path,
    load_opening_profile,
)
from .gp import cash_bundle_products


class CashProduct(NamedTuple):
    store_id: int
    slot: int
    price: int
    diamonds: int
    first_total: int
    bonus: int
    name: str

    @property
    def good_id(self):
        return f"CS_{self.slot}_r7"


CASH_PRODUCTS = {
    product.good_id: product
    for product in (
        CashProduct(6936, 1, 6, 1, 3, 0, "开采源石"),
        CashProduct(6937, 2, 30, 6, 12, 1, "开采一组源石"),
        CashProduct(6938, 3, 98, 20, 40, 4, "开采一堆源石"),
        CashProduct(6939, 4, 198, 40, 80, 10, "开采一袋源石"),
        CashProduct(6940, 5, 328, 66, 132, 24, "开采一盒源石"),
        CashProduct(6941, 6, 648, 130, 260, 55, "开采一箱源石"),
    )
}
ORDERS_KEY = "opening_cash_orders"
LOCAL_PAYMENT_APP = "obs-local"


def opening_cash_orders(player_data):
    return player_data.extra_save.save_obj.get(ORDERS_KEY, {})


def refresh_opening_cash_progress(player_data):
    # The recharge UI reads CASH.info to select the first-purchase amount.
    counts = Counter(order["goodId"] for order in opening_cash_orders(player_data).values())
    player_data["shop"]["CASH"] = {
        "info": [
            {"id": good_id, "count": counts[good_id]}
            for good_id in CASH_PRODUCTS
            if counts[good_id]
        ],
    }


def opening_cash_goods():
    return [
        {
            "goodId": good_id,
            "slotId": product.slot,
            "price": product.price,
            "diamondNum": product.diamonds,
            "doubleCount": product.first_total,
            "plusNum": product.bonus,
            "desc": product.name,
        }
        for good_id, product in CASH_PRODUCTS.items()
    ]


def opening_cash_products():
    return [
        {
            "store_id": product.store_id,
            "app_id": 1,
            "channel_id": 1,
            "world_id": 0,
            "product_id": product.good_id,
            "desc": product.name,
            "name": product.name,
            "price": product.price * 100,
            "extra_data": "",
            "type": 0,
            "status": 1,
            "appstore_id": product.good_id,
            "platform": 2,
            "channel_product_code": None,
            "channel_product_id": product.good_id,
        }
        for product in (*CASH_PRODUCTS.values(), *cash_bundle_products().values())
    ]


def opening_pay_product(good_id):
    return CASH_PRODUCTS.get(good_id) or cash_bundle_products().get(good_id)


def opening_paid_amount_and_name(order):
    if "bundleGroup" in order:
        return order["amount"], order["productName"]
    product = CASH_PRODUCTS[order["goodId"]]
    return product.price * 100, product.name


def record_paid_opening_order(player_data, product, timestamp, **receipt):
    order_id = f"local-{uuid4().hex}"
    order = {"goodId": product.good_id, "createTime": timestamp, "confirmed": False, **receipt}
    player_data.extra_save.save_obj.setdefault(ORDERS_KEY, {})[order_id] = order
    return order_id, order


def recharge_opening_profile(player_data, product, timestamp):
    orders = opening_cash_orders(player_data)
    first = not any(order["goodId"] == product.good_id for order in orders.values())
    amount = product.first_total if first else product.diamonds + product.bonus
    status = player_data["status"]
    status["androidDiamond"] += amount
    status["iosDiamond"] += amount
    receipt = record_paid_opening_order(player_data, product, timestamp, diamonds=amount)
    refresh_opening_cash_progress(player_data)
    return receipt


async def find_opening_cash_checkout(token, order_id=None):
    if not isinstance(token, str) or not token:
        return None
    if order_id is not None and not isinstance(order_id, str):
        return None
    path = get_opening_profile_path(OPENING_SAV_DIRPATH, get_username_by_token(token))
    async with get_opening_profile_lock(path):
        profile = await load_opening_profile(path)
    if profile is None:
        return None

    orders = profile["extra"].get(ORDERS_KEY, {})
    if order_id is not None:
        order = orders.get(order_id)
        return (order_id, order) if order is not None else None
    return next(
        ((key, order) for key, order in reversed(orders.items()) if not order["confirmed"]),
        None,
    )


async def find_opening_cash_order(order_id):
    if not isinstance(order_id, str) or not order_id.startswith("local-"):
        return None
    # The local SDK can poll by order ID without the player's game header.
    for path in Path(OPENING_SAV_DIRPATH).glob("*/profile.json"):
        async with get_opening_profile_lock(path):
            profile = await load_opening_profile(path)
        if profile is not None:
            order = profile["extra"].get(ORDERS_KEY, {}).get(order_id)
            if order is not None:
                return order
    return None
