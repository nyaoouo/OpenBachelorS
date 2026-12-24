from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import JSONResponse

from ..util.faketime import faketime
from ..depot.item_use import (
    ItemUseError,
    consume_opening_consumable,
    depot_voucher_definition,
)
from ..user.operator_reward import award_opening_operator
from ..util.player_data import player_data_decorator


router = APIRouter()


@router.post("/depot/voucherGacha")
@player_data_decorator
async def depot_voucherGacha(player_data, request: Request):
    if not player_data.is_opening:
        raise HTTPException(status_code=404)

    payload = await request.json()
    item_id, inst_id, char_id = (
        payload.get("itemId"), payload.get("instId"), payload.get("charId"),
    )
    voucher = depot_voucher_definition(item_id)
    now = int(faketime())
    try:
        if (
            voucher is None or voucher["voucherType"] != "CHAR_VOUCHER" or voucher["itemType"] != "CHAR"
        ):
            raise ItemUseError("无法使用该干员自选券")
        if char_id not in voucher["itemIds"]:
            raise ItemUseError("该自选券不能兑换此干员")
        if not isinstance(inst_id, str):
            raise ItemUseError("道具实例不存在")
        consume_opening_consumable(player_data, item_id, inst_id, 1, now)
    except ItemUseError as error:
        return JSONResponse({"result": 1, "error": str(error)})

    reward = award_opening_operator(player_data, char_id, now)
    return {"items": [{"id": char_id, "type": "CHAR", "count": 1, "charGet": reward}]}
