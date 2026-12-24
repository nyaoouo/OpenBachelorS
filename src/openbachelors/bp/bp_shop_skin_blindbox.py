from fastapi import APIRouter, Depends, Request

from ..util.faketime import faketime
from ..depot.item_use import ItemUseError
from ..shop.gacha_skin import buy_opening_skin_blindbox
from ..util.player_data import player_data_decorator
from .bp_mission import require_opening_missions
from ..shop.skin import skin_purchase_error


router = APIRouter(dependencies=[Depends(require_opening_missions)])


@router.post("/shop/buyGachaSkinGood")
@player_data_decorator
async def shop_buyGachaSkinGood(player_data, request: Request):
    payload = await request.json()
    if not isinstance(payload, dict):
        return skin_purchase_error("invalid skin blindbox purchase")
    try:
        return buy_opening_skin_blindbox(player_data, payload.get("goodId"), int(faketime()))
    except ItemUseError as error:
        return skin_purchase_error(str(error))
