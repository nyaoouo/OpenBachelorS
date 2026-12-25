"""rogue_6 沉沦者的黑流树海: the routes only it answers."""
from fastapi import APIRouter, Request
from fastapi.responses import JSONResponse

from ....util.player_data import player_data_decorator
from .. import get_rlv2_manager
from ..game import RUN_PROGRESS
from ..saved_run import missing_roguelike_run
from .run import Rlv2Theme6BasicManager
from .scrap import change_vehicle
from .shop import identify_at_scrap_shop


router = APIRouter()


@router.post("/rlv2/shopBattleStart")
@player_data_decorator
async def rlv2_shopBattleStart(player_data, request: Request):
    if not player_data.is_opening or missing_roguelike_run(player_data):
        return {"result": 1, "error": "Unavailable shop battle"}
    if player_data["rlv2"]["current"]["game"]["theme"] != "rogue_6":
        return {"result": 1, "error": "Unavailable shop battle"}
    response = {}
    manager = get_rlv2_manager(player_data, {}, response)
    manager.rlv2_shopBattleStart()
    return manager.movement_response()


@router.post("/rlv2/scrap/identify")
@player_data_decorator
async def rlv2_scrap_identify(player_data, request: Request):
    if not player_data.is_opening or missing_roguelike_run(player_data):
        return {"result": 1, "error": "Unavailable Blackflow seed shop"}
    current = player_data["rlv2"]["current"]
    if current["game"]["theme"] != "rogue_6" or current["player"]["cursor"]["position"] is None:
        return {"result": 1, "error": "Unavailable Blackflow seed shop"}
    payload = await request.json()
    manager = Rlv2Theme6BasicManager(player_data, "rogue_6", payload, {})
    run = player_data.extra_save.save_obj[RUN_PROGRESS]
    record = player_data["rlv2"]["outer"]["rogue_6"]["record"]
    result = identify_at_scrap_shop(
        current, run, payload.get("count"), node_id=manager.get_current_node()["index"],
        record=record,
    )
    if result is None:
        return {"result": 1, "error": "Unavailable Blackflow seed request"}
    gains = [item["id"] for kind in ("scrap", "legacy") for item in result["response"][kind]]
    manager.record_node_fact("seed_identify", count=len(result["spent"]), gains=gains)
    manager.refresh_trade_recycle_goods(current, current["module"]["scrap"])
    return result["response"]


@router.post("/rlv2/scrap/changeVehicle")
@player_data_decorator
async def rlv2_changeScrapVehicle(player_data, request: Request):
    return change_vehicle(player_data, await request.json())


@router.post("/rlv2/scrap/loseScrap")
@player_data_decorator
async def rlv2_loseScrap(player_data, request: Request):
    payload = await request.json()
    manager = Rlv2Theme6BasicManager(player_data, "rogue_6", payload, {})
    return manager.discard_scrap(payload)


@router.post("/rlv2/getTicketAssistList")
@router.post("/rlv2/recruitAssistChar")
@player_data_decorator
async def rlv2_initialSupport(player_data, request: Request):
    if not player_data.is_opening or missing_roguelike_run(player_data):
        return {"result": 1, "error": "Unavailable initial support recruitment"}
    manager = get_rlv2_manager(player_data, await request.json(), {})
    if not isinstance(manager, Rlv2Theme6BasicManager):
        return {"result": 1, "error": "Unavailable initial support recruitment"}
    return manager.initial_support(recruit=request.url.path == "/rlv2/recruitAssistChar")


@router.post("/rlv2/gridZone/readStepZero")
@player_data_decorator
async def rlv2_gridZone_readStepZero(player_data, request: Request):
    game = player_data["rlv2"]["current"]["game"]
    if game is not None and game["theme"] == "rogue_6":
        manager = Rlv2Theme6BasicManager(player_data, "rogue_6", {}, {})
        manager.rlv2_gridZone_readStepZero()
        return manager.movement_response()
    return {}


@router.post("/rlv2/gridZone/emptyStep")
@player_data_decorator
async def rlv2_gridZone_emptyStep(player_data, request: Request):
    game = player_data["rlv2"]["current"]["game"]
    if game is not None and game["theme"] == "rogue_6":
        manager = Rlv2Theme6BasicManager(player_data, "rogue_6", {}, {})
        manager.rlv2_gridZone_emptyStep()
        return manager.movement_response()
    return JSONResponse({
        "result": 1, "error": "Unavailable Blackflow pursuit",
        "playerDataDelta": {"modified": {}, "deleted": {}},
    })
