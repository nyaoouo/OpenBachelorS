from fastapi import APIRouter, Depends, Request
from fastapi.responses import JSONResponse

from ..const.filepath import OPENING_SAV_DIRPATH
from ..util.admin_players import profile_view
from ..util.faketime import faketime
from ..util.helper import get_username_by_token
from ..util.opening_item_use import ItemUseError, consume_opening_consumable
from ..util.opening_save import (
    get_opening_profile_lock,
    get_opening_profile_path,
    load_opening_profile,
)
from ..util.opening_shop_order import by_field, newest_first
from ..util.player_data import PlayerData, is_opening_mode, player_data_decorator
from ..util.skin_reward import grant_opening_skin, player_owns_skin
from .bp_mission import require_opening_missions
from .bp_shop import skin_purchase_error


router = APIRouter()
SKIN_VOUCHER_ID = "voucher_skin"

# V079 SkinGoodList sample from LocalArknights 5cd68ae, blob be9f0db2.
SKIN_VOUCHER_GOOD = {
    "goodId": "SS_char_281_popka@witch#5_r3",
    "skinName": "魔女的秋千",
    "skinId": "char_281_popka@witch#5",
    "charId": "char_281_popka",
    "currencyUnit": "DIAMOND",
    "originPrice": 18,
    "price": 18,
    "discount": 0,
    "desc1": None,
    "desc2": None,
    "startDateTime": 1792785600,
    "endDateTime": 1795204799,
    "slotId": 3467,
    "isRedeem": True,
}


def _skin_voucher_sale_open(now):
    return SKIN_VOUCHER_GOOD["startDateTime"] <= now <= SKIN_VOUCHER_GOOD["endDateTime"]


@router.post("/shop/getVoucherSkinGoodList")
async def shop_getVoucherSkinGoodList(request: Request):
    if not is_opening_mode():
        return {"goodList": []}

    now = int(faketime())
    if not _skin_voucher_sale_open(now):
        return {"goodList": []}

    player_id = get_username_by_token(PlayerData.get_token(request=request))
    path = get_opening_profile_path(OPENING_SAV_DIRPATH, player_id)
    async with get_opening_profile_lock(path):
        profile = await load_opening_profile(path)
    if profile is None:
        return {"goodList": []}

    player = profile_view(profile)
    consumable = player["consumable"]
    if SKIN_VOUCHER_ID not in consumable or player_owns_skin(player, SKIN_VOUCHER_GOOD["skinId"]):
        return {"goodList": []}
    if any(
        entry["count"] > 0 and (entry["ts"] <= 0 or now < entry["ts"])
        for _, entry in consumable[SKIN_VOUCHER_ID]
    ):
        goods = [SKIN_VOUCHER_GOOD.copy()]
        return {"goodList": newest_first(goods, by_field("startDateTime"), route="/shop/getVoucherSkinGoodList")}
    return {"goodList": []}


@router.post("/shop/useVoucherSkin", dependencies=[Depends(require_opening_missions)])
@player_data_decorator
async def shop_useVoucherSkin(player_data, request: Request):
    if not player_data.is_opening:
        return JSONResponse({"detail": "Not Found"}, status_code=404)

    payload = await request.json()
    good = SKIN_VOUCHER_GOOD
    if (
        not isinstance(payload, dict)
        or payload.get("goodId") != good["goodId"]
        or payload.get("skinId") != good["skinId"]
        or payload.get("itemId") != SKIN_VOUCHER_ID
        or type(payload.get("instId")) is not int
    ):
        return skin_purchase_error("invalid skin voucher selection")

    now = int(faketime())
    if not _skin_voucher_sale_open(now):
        return skin_purchase_error("skin voucher good unavailable")
    if player_owns_skin(player_data, good["skinId"]):
        return skin_purchase_error("skin already owned")

    try:
        consume_opening_consumable(player_data, SKIN_VOUCHER_ID, payload["instId"], 1, now)
    except ItemUseError as error:
        return skin_purchase_error(str(error))

    grant_opening_skin(player_data, good["skinId"], now)
    return {}
