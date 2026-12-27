"""rogue_3 探索者的银凇止境: the routes only it answers."""
from fastapi import APIRouter, Request

from ....util.player_data import player_data_decorator
from .. import get_rlv2_manager
from ..saved_run import missing_roguelike_run


router = APIRouter()


@router.post("/rlv2/chooseInitialExploreTool")
@player_data_decorator
async def rlv2_chooseInitialExploreTool(player_data, request: Request):
    if not player_data.is_opening or missing_roguelike_run(player_data):
        return {"result": 1, "error": "Unavailable Integrated Strategies theme action"}
    manager = get_rlv2_manager(player_data, await request.json(), {})
    if manager.theme_id != "rogue_3":
        return {"result": 1, "error": "Unavailable Integrated Strategies theme action"}
    manager.rlv2_chooseInitialExploreTool()
    return manager.movement_response()
