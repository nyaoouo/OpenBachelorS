from fastapi import APIRouter, Request
from fastapi.responses import JSONResponse

from ..util.const_json_loader import const_json_loader
from ..util.faketime import faketime
from ..depot.item_use import (
    ItemUseError,
    consume_opening_consumable,
    depot_voucher_definition,
)
from ..mission.missions import ITEM_TABLE, grant_mission_reward
from ..util.player_data import player_data_decorator


router = APIRouter()


def _choice_counts(choices, candidates):
    if not isinstance(choices, list) or not choices:
        raise ItemUseError("请选择要兑换的道具")

    counts = {}
    for choice in choices:
        if not isinstance(choice, dict):
            raise ItemUseError("兑换选项无效")
        item_id, count = choice.get("id"), choice.get("count")
        if not isinstance(item_id, str) or item_id not in candidates:
            raise ItemUseError("该凭证无法兑换所选道具")
        if type(count) is not int or count <= 0:
            raise ItemUseError("兑换选项的数量无效")
        counts[item_id] = counts.get(item_id, 0) + count
    return counts


@router.post("/depot/useOptionVoucher")
@player_data_decorator
async def depot_useOptionVoucher(player_data, request: Request):
    if not player_data.is_opening:
        return JSONResponse({"detail": "Not Found"}, status_code=404)

    payload = await request.json()
    try:
        if not isinstance(payload, dict):
            raise ItemUseError("兑换选项无效")
        item_id = payload.get("itemId")
        voucher = depot_voucher_definition(item_id)
        if voucher is None or voucher["voucherType"] != "MATERIAL_VOUCHER":
            raise ItemUseError("未找到该材料自选凭证")
        inst_id = payload.get("instId")
        if not isinstance(inst_id, str) or not inst_id:
            raise ItemUseError("道具实例不存在")
        voucher_count = payload.get("voucherCount", 0)
        if type(voucher_count) is not int or voucher_count < 0:
            raise ItemUseError("道具使用数量无效")

        counts = _choice_counts(payload.get("choices"), voucher["itemIds"])
        per_choice = voucher.get("itemCount", 1)
        if voucher_count == 0:
            item_type = const_json_loader[ITEM_TABLE]["items"][item_id]["itemType"]
            # The chip picker sends final item quantities for one voucher.
            if (
                item_type != "OPTIONAL_VOUCHER_PICK"
                or len(counts) != 1
                or next(iter(counts.values())) != per_choice
            ):
                raise ItemUseError("兑换选项数量与凭证使用数量不符")
            voucher_count, per_choice = 1, 1
        elif sum(counts.values()) != voucher_count:
            raise ItemUseError("兑换选项数量与凭证使用数量不符")

        consume_opening_consumable(
            player_data, item_id, inst_id, voucher_count, int(faketime())
        )
    except ItemUseError as error:
        return JSONResponse({"result": 1, "error": str(error)})

    items = []
    for reward_id, count in counts.items():
        grant_mission_reward(
            player_data,
            {"id": reward_id, "type": voucher["itemType"], "count": per_choice},
            items,
            count,
        )
    return {"itemGet": items}
