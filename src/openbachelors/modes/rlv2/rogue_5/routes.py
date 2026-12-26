"""rogue_5 岁的界园志异: the routes only it answers."""
from fastapi import APIRouter, Request

from ....util.player_data import player_data_decorator
from .. import get_rlv2_manager
from ..saved_run import missing_roguelike_run
from .rules import RulesRoute
from .sky import SkyRoute


router = APIRouter()


@router.post("/rlv2/copper/confirmDraw")
@player_data_decorator
async def rlv2_confirmCopperDraw(player_data, request: Request):
    if not player_data.is_opening or missing_roguelike_run(player_data):
        return {"result": 1, "error": "No Integrated Strategies run"}
    response = {}
    manager = get_rlv2_manager(player_data, {}, response)
    if not isinstance(manager, RulesRoute):
        return {"result": 1, "error": "Unavailable Integrated Strategies copper draw"}
    manager.rlv2_confirmYanSkyDraw()
    return response if manager.replay_delta is None else manager.movement_response()


@router.post("/rlv2/copper/change")
@player_data_decorator
async def rlv2_changeCopper(player_data, request: Request):
    if not player_data.is_opening or missing_roguelike_run(player_data):
        return {"result": 1, "error": "No Integrated Strategies run"}
    response = {}
    manager = get_rlv2_manager(player_data, await request.json(), response)
    if not isinstance(manager, RulesRoute):
        return {"result": 1, "error": "Unavailable Integrated Strategies copper change"}
    replay = manager.rlv2_changeYanCopper()
    if replay is not None:
        return replay
    return response if manager.replay_delta is None else manager.movement_response()


@router.post("/rlv2/copper/gild")
@player_data_decorator
async def rlv2_gildCopper(player_data, request: Request):
    if not player_data.is_opening or missing_roguelike_run(player_data):
        return {"result": 1, "error": "No Integrated Strategies run"}
    response = {}
    manager = get_rlv2_manager(player_data, await request.json(), response)
    if not isinstance(manager, RulesRoute):
        return {"result": 1, "error": "Unavailable Integrated Strategies copper gild"}
    manager.rlv2_gildYanCopper()
    return response if manager.replay_delta is None else manager.movement_response()


@router.post("/rlv2/copper/redraw")
@player_data_decorator
async def rlv2_redrawCopper(player_data, request: Request):
    if not player_data.is_opening or missing_roguelike_run(player_data):
        return {"result": 1, "error": "No Integrated Strategies run"}
    response = {}
    manager = get_rlv2_manager(player_data, await request.json(), response)
    if not isinstance(manager, RulesRoute):
        return {"result": 1, "error": "Unavailable Integrated Strategies copper redraw"}
    manager.rlv2_redrawYanCopper()
    return response if manager.replay_delta is None else manager.movement_response()


@router.post("/rlv2/specialZone/leave")
@player_data_decorator
async def rlv2_leaveSpecialZone(player_data, request: Request):
    if not player_data.is_opening or missing_roguelike_run(player_data):
        return {"result": 1, "error": "No Integrated Strategies run"}
    response = {}
    manager = get_rlv2_manager(player_data, {}, response)
    if not isinstance(manager, SkyRoute):
        return {"result": 1, "error": "Unavailable way out of the zone"}
    manager.rlv2_leaveSkyZone()
    return response if manager.replay_delta is None else manager.movement_response()
