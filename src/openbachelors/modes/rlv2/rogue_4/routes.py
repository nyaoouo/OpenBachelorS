"""rogue_4 萨卡兹的无终奇语: the routes only it answers."""
from fastapi import APIRouter, Request

from ....util.player_data import player_data_decorator
from .. import get_rlv2_manager
from ..saved_run import missing_roguelike_run


router = APIRouter()


@router.post("/rlv2/rerollNode")
@player_data_decorator
async def rlv2_rerollNode(player_data, request: Request):
    if not player_data.is_opening or missing_roguelike_run(player_data):
        return {"result": 1, "error": "Unavailable Integrated Strategies theme action"}
    manager = get_rlv2_manager(player_data, await request.json(), {})
    if not hasattr(manager, "rlv2_rerollNode"):
        return {"result": 1, "error": "Unavailable Integrated Strategies theme action"}
    replay = manager.rlv2_rerollNode()
    return replay if replay is not None else manager.movement_response()


@router.post("/rlv2/useInspiration")
@player_data_decorator
async def rlv2_useInspiration(player_data, request: Request):
    if not player_data.is_opening or missing_roguelike_run(player_data):
        return {"result": 1, "error": "Unavailable Integrated Strategies theme action"}
    manager = get_rlv2_manager(player_data, await request.json(), {})
    if manager.theme_id != "rogue_4":
        return {"result": 1, "error": "Unavailable Integrated Strategies theme action"}
    manager.rlv2_useInspiration()
    return manager.movement_response()


@router.post("/rlv2/loseFragment")
@player_data_decorator
async def rlv2_loseFragment(player_data, request: Request):
    if not player_data.is_opening or missing_roguelike_run(player_data):
        return {"result": 1, "error": "Unavailable Integrated Strategies theme action"}
    manager = get_rlv2_manager(player_data, await request.json(), {})
    if manager.theme_id != "rogue_4":
        return {"result": 1, "error": "Unavailable Integrated Strategies theme action"}
    manager.rlv2_loseFragment()
    return manager.movement_response()


@router.post("/rlv2/setTroopCarry")
@player_data_decorator
async def rlv2_setTroopCarry(player_data, request: Request):
    if not player_data.is_opening or missing_roguelike_run(player_data):
        return {"result": 1, "error": "Unavailable Integrated Strategies theme action"}
    manager = get_rlv2_manager(player_data, await request.json(), {})
    if manager.theme_id != "rogue_4":
        return {"result": 1, "error": "Unavailable Integrated Strategies theme action"}
    manager.rlv2_setTroopCarry()
    return manager.movement_response()


@router.post("/rlv2/upgradeNode")
@player_data_decorator
async def rlv2_upgradeNode(player_data, request: Request):
    if not player_data.is_opening or missing_roguelike_run(player_data):
        return {"result": 1, "error": "Unavailable Integrated Strategies theme action"}
    manager = get_rlv2_manager(player_data, await request.json(), {})
    if manager.theme_id != "rogue_4":
        return {"result": 1, "error": "Unavailable Integrated Strategies theme action"}
    manager.rlv2_upgradeNode()
    return manager.movement_response()


@router.post("/rlv2/confirmTraderReturn")
@player_data_decorator
async def rlv2_confirmTraderReturn(player_data, request: Request):
    if not player_data.is_opening or missing_roguelike_run(player_data):
        return {"result": 1, "error": "Unavailable Integrated Strategies theme action"}
    manager = get_rlv2_manager(player_data, await request.json(), {})
    if manager.theme_id != "rogue_4":
        return {"result": 1, "error": "Unavailable Integrated Strategies theme action"}
    manager.rlv2_confirmTraderReturn()
    return manager.movement_response()
