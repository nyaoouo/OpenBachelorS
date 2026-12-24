from collections import Counter
from random import choices

from fastapi import APIRouter, Depends, Request
from fastapi.responses import JSONResponse

from ..util.const_json_loader import const_json_loader
from ..util.faketime import faketime
from ..depot.item_use import (
    MATERIAL_VOUCHER_CATALOG,
    ItemUseError,
    consume_opening_consumable,
    is_weighted_material_voucher,
)
from ..mission.missions import grant_mission_reward
from ..util.player_data import player_data_decorator
from .bp_mission import require_opening_missions


router = APIRouter()


def _material_voucher_definition(item_id):
    if not isinstance(item_id, str):
        return None
    catalog = const_json_loader[MATERIAL_VOUCHER_CATALOG]
    return catalog[item_id].copy() if item_id in catalog else None


@router.post("/depot/getMaterialVoucherDetail")
async def depot_getMaterialVoucherDetail(request: Request):
    payload = await request.json()
    item_id = payload.get("itemId") if isinstance(payload, dict) else None
    voucher = _material_voucher_definition(item_id)
    if voucher is None:
        return JSONResponse({"errorCode": "voucher_detail_unavailable"}, status_code=400)

    return {
        "info": {
            "voucherId": item_id,
            "pickNum": voucher["pickNum"],
            "picId": voucher["picId"],
            "startTime": -1,
            "endTime": -1,
            "pool": voucher["pool"],
        }
    }


@router.post("/depot/useMaterialVoucher", dependencies=[Depends(require_opening_missions)])
@player_data_decorator
async def depot_useMaterialVoucher(player_data, request: Request):
    if not player_data.is_opening:
        return JSONResponse({"detail": "Not Found"}, status_code=404)

    payload = await request.json()
    try:
        if not isinstance(payload, dict):
            raise ItemUseError("补给选择无效")
        item_id = payload.get("itemId")
        voucher = _material_voucher_definition(item_id)
        if voucher is None:
            raise ItemUseError("未找到该物资补给凭证")
        # The captured pools without weights provide candidates only.
        if not is_weighted_material_voucher(voucher):
            raise ItemUseError("该补给的随机规则尚未确认")
        inst_id = payload.get("instId")
        if not isinstance(inst_id, str) or not inst_id:
            raise ItemUseError("道具实例不存在")
        count = payload.get("count")
        consume_opening_consumable(player_data, item_id, inst_id, count, int(faketime()))
    except ItemUseError as error:
        return JSONResponse({"result": 1, "error": str(error)})

    pool = voucher["pool"]
    drawn = Counter(choices(range(len(pool)), [row["weight"] for row in pool], k=count))
    items = []
    for index, times in drawn.items():
        choice = pool[index]
        grant_mission_reward(
            player_data,
            {"id": choice["itemId"], "type": choice["itemType"], "count": choice["itemNum"]},
            items,
            times,
        )
    return {"itemGet": items}
