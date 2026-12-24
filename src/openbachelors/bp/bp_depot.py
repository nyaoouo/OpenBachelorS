from fastapi import APIRouter, Request
from fastapi.responses import JSONResponse

from ..const.filepath import OPENING_SAV_DIRPATH
from ..util.admin_players import profile_view
from ..util.helper import get_username_by_token
from ..depot.item_use import depot_voucher_definition
from ..util.profile_store import (
    get_opening_profile_lock,
    get_opening_profile_path,
    load_opening_profile,
)
from ..util.player_data import PlayerData, is_opening_mode


router = APIRouter()


async def depot_voucher_expiration(request, item_id, inst_id):
    if not isinstance(inst_id, str) or not inst_id or not is_opening_mode():
        return -1

    player_id = get_username_by_token(PlayerData.get_token(request=request))
    path = get_opening_profile_path(OPENING_SAV_DIRPATH, player_id)
    async with get_opening_profile_lock(path):
        profile = await load_opening_profile(path)
    if profile is None:
        return -1

    consumable = profile_view(profile)["consumable"]
    if item_id not in consumable or inst_id not in consumable[item_id]:
        return -1
    expiration = consumable[item_id][inst_id]["ts"]
    return expiration if expiration > 0 else -1


@router.post("/depot/getVoucherDetail")
async def depot_getVoucherDetail(request: Request):
    payload = await request.json()
    item_id = payload.get("itemId")
    voucher = depot_voucher_definition(item_id)
    if voucher is None:
        return JSONResponse({"errorCode": "voucher_detail_unavailable"}, status_code=400)

    end_ts = await depot_voucher_expiration(request, item_id, payload.get("instId"))
    item_type, count = voucher["itemType"], voucher.get("itemCount", 1)
    return {
        "voucherType": voucher["voucherType"],
        "pickNum": 1,
        "voucherBgDec": voucher.get("voucherBgDec"),
        "extraDataDic": {},
        "itemList": [
            {"id": candidate, "type": item_type, "count": count}
            for candidate in voucher["itemIds"]
        ],
        "validTimeInfo": {"startTs": -1, "endTs": end_ts},
        "voucherDescDetail": None,
    }
