"""The two /troop routes of 特勤培训."""
from fastapi import APIRouter, Request
from fastapi.responses import JSONResponse

from ..bp.bp_charBuild import growth_error
from ..util.player_data import player_data_decorator
from . import is_special_operator
from .nodes import unlock_node


router = APIRouter()


@router.post("/troop/SpecialOperatorUnlockNode")
@player_data_decorator
async def troop_SpecialOperatorUnlockNode(player_data, request: Request):
    if not player_data.is_opening:
        return JSONResponse({"detail": "Not Found"}, status_code=404)
    payload = await request.json()
    error = unlock_node(player_data, str(payload["instId"]), payload["nodeId"])
    return growth_error(error) if error else {}


@router.post("/troop/pinSpecialOperator")
@player_data_decorator
async def troop_pinSpecialOperator(player_data, request: Request):
    inst_id = str((await request.json())["instId"])
    chars = player_data["troop"]["chars"]
    if player_data.is_opening:
        if inst_id not in chars:
            return growth_error("operator_not_owned")
        if not is_special_operator(chars[inst_id]["charId"]):
            return growth_error("not_a_special_operator")
    player_data["mission"]["pinnedSpecialOperator"] = chars[inst_id]["charId"]
    return {}
