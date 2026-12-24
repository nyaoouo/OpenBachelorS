"""rogue_2 水月与深蓝之树: the routes only it answers."""
from fastapi import APIRouter, Request, Response

from ....util.player_data import player_data_decorator
from .. import get_rlv2_manager
from ..saved_run import missing_opening_roguelike_run
from .node_mission import MissionRoute


router = APIRouter()


@router.post("/rlv2/diceChoice")
@player_data_decorator
async def rlv2_diceChoice(player_data, request: Request):
    if not player_data.is_opening:
        return Response(status_code=404)
    if missing_opening_roguelike_run(player_data):
        return {}
    response = {}
    manager = get_rlv2_manager(player_data, await request.json(), response)
    if manager.theme_id == "rogue_2":
        known = manager.recruit_slots()
        manager.rlv2_diceChoice()
        manager.surface_new_tickets(known, "SCENE")
    return response


async def node_mission_action(player_data, request, name):
    if not player_data.is_opening or missing_opening_roguelike_run(player_data):
        return {"result": 1, "error": "No Integrated Strategies run"}
    try:
        request_json = await request.json()
    except ValueError:
        request_json = {}
    response = {}
    manager = get_rlv2_manager(player_data, request_json, response)
    if not isinstance(manager, MissionRoute) or request_json != {}:
        return {"result": 1, "error": "Unavailable Integrated Strategies mission"}
    getattr(manager, name)()
    return response


@router.post("/rlv2/nodeMission/confirm")
@player_data_decorator
async def rlv2_nodeMissionConfirm(player_data, request: Request):
    return await node_mission_action(player_data, request, "rlv2_nodeMissionConfirm")


@router.post("/rlv2/nodeMission/closeTip")
@player_data_decorator
async def rlv2_nodeMissionCloseTip(player_data, request: Request):
    return await node_mission_action(player_data, request, "rlv2_nodeMissionCloseTip")


@router.post("/rlv2/nodeMission/giveUp")
@player_data_decorator
async def rlv2_nodeMissionGiveUp(player_data, request: Request):
    return await node_mission_action(player_data, request, "rlv2_nodeMissionGiveUp")
