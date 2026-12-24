from fastapi import APIRouter, Depends, Request
from fastapi.responses import JSONResponse

from ..util.faketime import faketime
from ..shop.gp_tickets import gift_package_ticket_ids
from ..depot.item_use import consume_opening_inventory_item
from ..shop.gp import buy_opening_bundle
from ..util.player_data import player_data_decorator
from .bp_mission import require_opening_missions


router = APIRouter(dependencies=[Depends(require_opening_missions)])


def ticket_purchase_error(info):
    # 2.8.01 reads `result` 1 as "pending orders", so errors use the HTTP error shape.
    return JSONResponse(
        {"code": 5847, "msg": "invalid parameter", "info": info, "message": "server error"},
        status_code=400,
    )


@router.post("/shop/buyGPGoodWithTicket")
@player_data_decorator
async def shop_buyGPGoodWithTicket(player_data, request: Request):
    payload = await request.json()
    good_id, ticket_id = payload.get("goodId"), payload.get("ticketId")
    if not isinstance(good_id, str) or ticket_id not in gift_package_ticket_ids(good_id):
        return ticket_purchase_error("该礼包无法用所选礼包券兑换。")

    try:
        consume_opening_inventory_item(player_data, ticket_id, 1)
        _, items = buy_opening_bundle(player_data, good_id, "CASH", int(faketime()))
    except ValueError as error:
        return ticket_purchase_error(str(error))
    return {"items": items}
