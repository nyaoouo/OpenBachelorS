from fastapi import APIRouter, Request
from fastapi.responses import JSONResponse

from ..const.filepath import CHARACTER_TABLE
from ..util.const_json_loader import const_json_loader
from ..util.faketime import faketime
from ..util.helper import get_char_num_id
from ..depot.item_use import ItemUseError, consume_opening_inventory_item
from ..mission.missions import ITEM_TABLE
from ..util.player_data import player_data_decorator
from .bp_charBuild import get_owned_operator


router = APIRouter()


@router.post("/depot/useFullPotentialItem")
@player_data_decorator
async def depot_useFullPotentialItem(player_data, request: Request):
    if not player_data.is_opening:
        return JSONResponse({"detail": "Not Found"}, status_code=404)

    payload = await request.json()
    item_id = payload.get("itemId") if isinstance(payload, dict) else None
    vouchers = const_json_loader[ITEM_TABLE]["fullPotentialCharacters"]
    match = next(
        ((char_id, voucher) for char_id, voucher in vouchers if voucher["itemId"] == item_id),
        None,
    )
    try:
        if match is None:
            raise ItemUseError("无法使用该满潜信件")
        char_id, voucher = match
        if not 0 < voucher["ts"] <= int(faketime()):
            raise ItemUseError("该满潜信件尚未开放")
        char = get_owned_operator(player_data, get_char_num_id(char_id))
        if char is None or char["charId"] != char_id:
            raise ItemUseError("未拥有该信件对应的干员")
        definition = const_json_loader[CHARACTER_TABLE][char_id]
        max_rank = definition["maxPotentialLevel"]
        if char["potentialRank"] >= max_rank:
            raise ItemUseError("该干员已达潜能上限")
        consume_opening_inventory_item(player_data, item_id, 1)
    except ItemUseError as error:
        return JSONResponse({"result": 1, "error": str(error)})

    # Only manual use surrenders all of this operator's tokens (retro_table, 私人信件).
    token = definition["potentialItemId"]
    if token in player_data["inventory"]:
        player_data["inventory"][token] = 0
    char["potentialRank"] = max_rank
    return {}
