"""Routes of act3autochess 卫戍协议:规程, under /autoChessPerm/."""
from functools import wraps

from fastapi import APIRouter, Depends, HTTPException, Request

from ...content.requests import json_payload, refused, require_opening_mode
from ...quest.stage import finish_response
from ...util.faketime import faketime
from ...util.player_data import player_data_decorator as with_player
from . import scene, server, shops, team
from .settle import settle
from .squad import assist_list, refresh_season, remove_slot, set_assist, set_deploy, set_diy
from .state import bind, saved, served
from .training import finish_guide_battle, new_battle, start_guide_battle

# ActAutoChessGameStatus, AutoChessServiceCommonResultType, QueryMatchResultType
IN_GAMING, TO_SETTLE = 1, 2
SERVER_OVERLOAD, TEAM_NOT_EXIST, NO_SCENE_INFO = 3, 4, 6
MATCH_CANCELLED = 1

router = APIRouter(prefix="/autoChessPerm", dependencies=[Depends(require_opening_mode)])


def player_data_decorator(route):
    @with_player
    @wraps(route)
    async def bound(player_data, request):
        bind(player_data)
        return await route(player_data, request)

    return bound


@router.post("/syncInfo")
@player_data_decorator
async def autoChessPerm_syncInfo(player_data, request: Request):
    changed, diy_changed = refresh_season(player_data, sync=True)
    return {"changed": changed, "diyChanged": diy_changed, "battleInfo": scene.battle_info(player_data) if served() else None}


@router.post("/startGuideBattle")
@player_data_decorator
async def autoChessPerm_startGuideBattle(player_data, request: Request):
    return start_guide_battle(player_data)


@router.post("/finishGuideBattle")
@player_data_decorator
async def autoChessPerm_finishGuideBattle(player_data, request: Request):
    return finish_guide_battle(player_data, await json_payload(request))


@router.post("/createTeam")
@player_data_decorator
async def autoChessPerm_createTeam(player_data, request: Request):
    payload = await json_payload(request)
    if not server.listening():
        return {"result": SERVER_OVERLOAD, "team": None}
    return team.create_team(player_data, payload["modeId"], request.url.hostname)


@router.post("/getSceneInfo")
@player_data_decorator
async def autoChessPerm_getSceneInfo(player_data, request: Request):
    payload = await json_payload(request)
    return scene.scene_info(player_data, payload["gameId"], request.url.hostname)


@router.post("/multiBattleStart")
@player_data_decorator
async def autoChessPerm_multiBattleStart(player_data, request: Request):
    return new_battle()


@router.post("/multiBattleFinish")
@player_data_decorator
async def autoChessPerm_multiBattleFinish(player_data, request: Request):
    # The fight's result comes over the scene connection; this only closes the client's battle scene.
    return finish_response()


@router.post("/quitGame")
@player_data_decorator
async def autoChessPerm_quitGame(player_data, request: Request):
    payload = await json_payload(request)
    info = scene.battle_info(player_data)
    if info is None or info["gameId"] != payload["gameId"]:
        return {"result": NO_SCENE_INFO, "battleInfo": None}
    if info["status"] == IN_GAMING:
        scene.quit_game(player_data)
        info = scene.battle_info(player_data)
    return {"result": 0, "battleInfo": info}


@router.post("/settleGame")
@player_data_decorator
async def autoChessPerm_settleGame(player_data, request: Request):
    info = scene.battle_info(player_data)
    store = saved(player_data)
    if info is not None and info["status"] == TO_SETTLE:
        reply = settle(player_data, store["run"], int(faketime()))
        store["settled"] = reply["gameSettleData"]
        del store["run"]
        return {"result": 0, **reply}
    if info is not None or "settled" not in store:
        return {"result": 1, "gameSettleData": None}
    return {"result": 0, "gameSettleData": store["settled"]}


def _deploy_change(change, player_data, value):
    try:
        change(player_data, value)
    except ValueError as error:
        raise refused(error)
    return {}


@router.post("/setChessPoolDeploy")
@player_data_decorator
async def autoChessPerm_setChessPoolDeploy(player_data, request: Request):
    payload = await json_payload(request)
    return _deploy_change(set_deploy, player_data, payload["chessPool"])


@router.post("/setChessPoolDiyChar")
@player_data_decorator
async def autoChessPerm_setChessPoolDiyChar(player_data, request: Request):
    payload = await json_payload(request)
    return _deploy_change(set_diy, player_data, payload["diyChessPool"])


@router.post("/removeChessPoolChar")
@player_data_decorator
async def autoChessPerm_removeChessPoolChar(player_data, request: Request):
    payload = await json_payload(request)
    return _deploy_change(remove_slot, player_data, payload["chessId"])


def _shop_call(call, player_data, *values):
    try:
        return call(player_data, *values)
    except ValueError as error:
        raise refused(error)


@router.post("/getGoodList")
@player_data_decorator
async def autoChessPerm_getGoodList(player_data, request: Request):
    payload = await json_payload(request)
    return _shop_call(shops.good_list, player_data, payload["shopId"])


@router.post("/buyGood")
@player_data_decorator
async def autoChessPerm_buyGood(player_data, request: Request):
    payload = await json_payload(request)
    return _shop_call(shops.buy_good, player_data, payload["shopId"], payload["goodId"], payload["count"])


@router.post("/recvAccumulativePrize")
@player_data_decorator
async def autoChessPerm_recvAccumulativePrize(player_data, request: Request):
    payload = await json_payload(request)
    return _shop_call(shops.receive_prizes, player_data, payload["shopId"])


def _owned_skin(player_data, skin_id):
    skins = player_data["autochessPerm"]["skins"]
    if not isinstance(skin_id, str) or skin_id not in skins:
        raise HTTPException(status_code=400, detail="Skin is not owned")
    return skins[skin_id]


@router.post("/chooseSkin")
@player_data_decorator
async def autoChessPerm_chooseSkin(player_data, request: Request):
    payload = await json_payload(request)
    _owned_skin(player_data, payload["skinId"])
    player_data["autochessPerm"]["skinSelect"] = payload["skinId"]
    return {}


@router.post("/chooseSkinVoice")
@player_data_decorator
async def autoChessPerm_chooseSkinVoice(player_data, request: Request):
    payload = await json_payload(request)
    _owned_skin(player_data, payload["skinId"])["voiceLan"] = payload["voiceLan"]
    return {}


@router.post("/getFriendCharAssistList")
@player_data_decorator
async def autoChessPerm_getFriendCharAssistList(player_data, request: Request):
    return {"assistList": assist_list(player_data, await json_payload(request))}


@router.post("/setChessPoolAssist")
@player_data_decorator
async def autoChessPerm_setChessPoolAssist(player_data, request: Request):
    return _deploy_change(set_assist, player_data, await json_payload(request))


# Multiplayer is not served: every way into it answers harmlessly.
@router.post("/startMatch")
@player_data_decorator
async def autoChessPerm_startMatch(player_data, request: Request):
    return {"result": SERVER_OVERLOAD}


@router.post("/queryMatch")
@player_data_decorator
async def autoChessPerm_queryMatch(player_data, request: Request):
    return {"result": MATCH_CANCELLED, "team": None}


@router.post("/joinTeam")
@player_data_decorator
async def autoChessPerm_joinTeam(player_data, request: Request):
    return {"result": TEAM_NOT_EXIST, "team": None}


@router.post("/settleLike")
@player_data_decorator
async def autoChessPerm_settleLike(player_data, request: Request):
    return {}


@router.post("/report")
@player_data_decorator
async def autoChessPerm_report(player_data, request: Request):
    return {}
