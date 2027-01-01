from fastapi import APIRouter
from fastapi import Request, Response
from fastapi.responses import JSONResponse

from ..const.json_const import false
from ..activities import refresh_activity_missions
from ..util.faketime import faketime
from ..util.player_data import player_data_decorator
from ..modes.refresh import initialize_opening_roguelike, roguelike_available
from ..modes.rlv2.game import (
    RUN_PROGRESS,
    begin_roguelike_progress,
    claim_roguelike_rewards,
    roguelike_theme,
    settle_roguelike,
)
from ..modes.rlv2.challenge import (
    challenge_init,
    challenge_is_unlocked,
)
from ..modes.rlv2.node_scenes import NodeSceneRoute
from ..modes.rlv2.month_team import MONTH_TEAM, month_team_init
from ..modes.rlv2.month_mission import (
    start_roguelike_month_missions,
)
from ..modes.rlv2.progress import (
    roguelike_grade_available,
    roguelike_init,
)
from ..modes.rlv2.seed_mode import FUNCTION_CLOSE, can_start, set_seed
from ..util.battle_log_logger import log_battle_log_if_necessary
from ..modes.rlv2 import THEMES, get_rlv2_manager, theme_of
from ..modes.rlv2.retained import published
from ..modes.rlv2.saved_run import leave_unpublished, missing_roguelike_run

router = APIRouter()

# A route only one theme answers lives in that theme's router; mounting it here keeps the route list in order.
_theme_routes = {route.path: route for theme in THEMES if theme.router for route in theme.router.routes}


def _mount(*paths):
    router.routes.extend(_theme_routes.pop(path) for path in paths)


@router.post("/rlv2/createGame")
@player_data_decorator
async def rlv2_createGame(player_data, request: Request):
    request_json = await request.json()
    response = {}
    if player_data.is_opening:
        if not roguelike_available(player_data):
            return {"result": 1, "error": "Integrated Strategies is locked"}
        initialize_opening_roguelike(player_data)
        leave_unpublished(player_data)
        if not published(theme_of(request_json["theme"])):
            return {"result": 1, "error": "该集成战略主题当前未开放"}
        game = player_data["rlv2"]["current"]["game"]
        if game is not None and game["theme"]:
            return {"result": 1, "error": "Settle the active Integrated Strategies run first"}

    mode = request_json["mode"]
    if mode in (MONTH_TEAM, "CHALLENGE") and not player_data.is_opening:
        return Response(status_code=404)

    theme_id = request_json["theme"]
    if player_data.is_opening:
        theme = roguelike_theme(theme_id)
        grade = request_json["modeGrade"]
        predefined_id = request_json.get("predefinedId")
        if mode == "CHALLENGE":
            if theme is None or challenge_init(theme, grade, predefined_id) is None:
                return {"result": 1, "error": "Unknown or unsupported Integrated Strategies investigation"}
        else:
            if theme is None:
                return {"result": 1, "error": "Unknown Integrated Strategies theme or difficulty"}
            init = (
                month_team_init(theme, predefined_id, grade)
                if mode == MONTH_TEAM else roguelike_init(theme, mode, grade)
            )
            if init is None:
                return {"result": 1, "error": "Unknown Integrated Strategies theme or difficulty"}
        progress = player_data["rlv2"]["outer"][theme_id]
        if not roguelike_grade_available(progress, mode, grade):
            return {"result": 1, "error": "Integrated Strategies difficulty is locked"}
        if mode == "CHALLENGE" and not challenge_is_unlocked(progress, predefined_id):
            return {"result": 1, "error": "Integrated Strategies investigation prerequisite is locked"}
        if mode == MONTH_TEAM:
            if predefined_id not in progress["monthTeam"]["valid"].copy():
                return {"result": 1, "error": "Integrated Strategies monthly team is not open"}
        activity_id = request_json.get("activityId")
        if activity_id and not can_start(player_data, theme_id, activity_id, mode, predefined_id):
            return {"result": 1, "error": "No seed is set for this Integrated Strategies run"}
        refused = theme_of(theme_id).start_refused
        if refused is not None and (reason := refused(player_data, int(faketime()))):
            return {"result": 1, "error": reason}
        begin_roguelike_progress(player_data)
    player_data["rlv2"]["current"]["game"] = {"theme": theme_id}

    rlv2_manager = get_rlv2_manager(player_data, request_json, response)

    rlv2_manager.rlv2_createGame()
    if player_data.is_opening:
        start_roguelike_month_missions(
            player_data,
            player_data["rlv2"]["current"]["game"],
            player_data.extra_save.save_obj[RUN_PROGRESS],
        )
        if activity_id:
            refresh_activity_missions(player_data, int(faketime()))

    return response


@router.post("/rlv2/setSeed")
@player_data_decorator
async def rlv2_setSeed(player_data, request: Request):
    if not player_data.is_opening:
        return Response(status_code=404)
    if not roguelike_available(player_data):
        return {"result": FUNCTION_CLOSE}
    initialize_opening_roguelike(player_data)
    payload = await request.json()
    return {"result": set_seed(player_data, payload["theme"], payload["activityId"], payload["seed"])}


@router.post("/rlv2/giveUpGame")
@player_data_decorator
async def rlv2_giveUpGame(player_data, request: Request):
    request_json = await request.json()
    if player_data.is_opening:
        rogue = player_data["rlv2"]
        if "current" not in rogue or not rogue["current"]["game"] or not rogue["current"]["game"]["theme"]:
            return {"result": "ok"}
    response = {"result": "ok"}

    rlv2_manager = get_rlv2_manager(player_data, request_json, response)

    rlv2_manager.rlv2_giveUpGame()

    return response


@router.post("/rlv2/gameSettle")
@player_data_decorator
async def rlv2_gameSettle(player_data, request: Request):
    if not player_data.is_opening:
        return Response(status_code=404)
    if not roguelike_available(player_data):
        return {"result": 1, "error": "Integrated Strategies is locked"}
    initialize_opening_roguelike(player_data)
    extra = player_data.extra_save.save_obj
    run = extra.get(RUN_PROGRESS)
    response = settle_roguelike(player_data)
    if run is not None and RUN_PROGRESS not in extra:
        settled = response["game"]["brief"], run.get("facts", [])
        refresh_activity_missions(player_data, int(faketime()), settled_run=settled)
    return response


@router.post("/rlv2/battlePass/getReward")
@player_data_decorator
async def rlv2_battlePass_getReward(player_data, request: Request):
    if not player_data.is_opening:
        return Response(status_code=404)
    if not roguelike_available(player_data):
        return {"items": []}
    initialize_opening_roguelike(player_data)
    payload = await request.json()
    return claim_roguelike_rewards(player_data, payload["theme"], payload.get("rewards", ()))


@router.post("/rlv2/battlePass/buyReward")
@player_data_decorator
async def rlv2_battlePass_buyReward(player_data, request: Request):
    if not player_data.is_opening:
        return Response(status_code=404)
    if not roguelike_available(player_data):
        return {"items": []}
    initialize_opening_roguelike(player_data)
    payload = await request.json()
    return claim_roguelike_rewards(
        player_data, payload["theme"], [payload["reward"]], payload["cost"]
    )


@router.post("/rlv2/chooseInitialRelic")
@player_data_decorator
async def rlv2_chooseInitialRelic(player_data, request: Request):
    request_json = await request.json()
    response = {}

    rlv2_manager = get_rlv2_manager(player_data, request_json, response)

    rlv2_manager.rlv2_chooseInitialRelic()
    rlv2_manager.show_init_support()

    return response


@router.post("/rlv2/chooseInitialRecruitSet")
@player_data_decorator
async def rlv2_chooseInitialRecruitSet(player_data, request: Request):
    request_json = await request.json()
    response = {}

    rlv2_manager = get_rlv2_manager(player_data, request_json, response)

    rlv2_manager.rlv2_chooseInitialRecruitSet()
    rlv2_manager.list_support_tickets()

    return response


@router.post("/rlv2/finishEvent")
@player_data_decorator
async def rlv2_finishEvent(player_data, request: Request):
    request_json = await request.json()
    response = {}

    rlv2_manager = get_rlv2_manager(player_data, request_json, response)

    rlv2_manager.rlv2_finishEvent()

    return response


@router.post("/rlv2/moveTo")
@player_data_decorator
async def rlv2_moveTo(player_data, request: Request):
    request_json = await request.json()
    response = {}

    rlv2_manager = get_rlv2_manager(player_data, request_json, response)

    rlv2_manager.rlv2_moveTo()

    return rlv2_manager.movement_response()


@router.post("/rlv2/shopAction")
@player_data_decorator
async def rlv2_shopAction(player_data, request: Request):
    request_json = await request.json()
    response = {}
    recycle = request_json.get("recycle")
    if recycle not in (None, []):
        if player_data.is_opening and not missing_roguelike_run(player_data):
            manager = get_rlv2_manager(player_data, request_json, response)
            sale = manager.sell_scrap(recycle)
            if sale is not None:
                return sale
        return {"result": 1, "error": "Unavailable Blackflow scrap sale"}

    rlv2_manager = get_rlv2_manager(player_data, request_json, response)
    rlv2_manager.rlv2_shopAction()
    if rlv2_manager.replay_delta:
        return rlv2_manager.movement_response()

    return response


@router.post("/rlv2/shopBattleStart")
@player_data_decorator
async def rlv2_shopBattleStart(player_data, request: Request):
    if not player_data.is_opening or missing_roguelike_run(player_data):
        return {"result": 1, "error": "Unavailable shop battle"}
    response = {}
    manager = get_rlv2_manager(player_data, {}, response)
    manager.rlv2_shopBattleStart()
    return manager.movement_response()


@router.post("/rlv2/refreshShop")
@player_data_decorator
async def rlv2_refreshShop(player_data, request: Request):
    if not player_data.is_opening or missing_roguelike_run(player_data):
        return {"result": 1, "error": "Unavailable shop refresh"}
    response = {}
    manager = get_rlv2_manager(player_data, {}, response)
    manager.rlv2_refreshShop()
    return manager.movement_response()


_mount(
    "/rlv2/scrap/identify",
    "/rlv2/scrap/changeVehicle",
    "/rlv2/scrap/loseScrap",
)


@router.post("/rlv2/moveAndBattleStart")
@player_data_decorator
async def rlv2_moveAndBattleStart(player_data, request: Request):
    request_json = await request.json()
    response = {}

    rlv2_manager = get_rlv2_manager(player_data, request_json, response)

    rlv2_manager.rlv2_moveAndBattleStart()

    return rlv2_manager.movement_response()


@router.post("/rlv2/battleFinish")
@player_data_decorator
async def rlv2_battleFinish(player_data, request: Request):
    if missing_roguelike_run(player_data):
        return {}
    request_json = await request.json()
    response = {}

    if "data" in request_json:
        log_battle_log_if_necessary(player_data, request_json["data"])

    rlv2_manager = get_rlv2_manager(player_data, request_json, response)

    rlv2_manager.rlv2_battleFinish()
    rlv2_manager.close_last_battle()

    return rlv2_manager.movement_response()


@router.post("/rlv2/finishBattleReward")
@player_data_decorator
async def rlv2_finishBattleReward(player_data, request: Request):
    if missing_roguelike_run(player_data):
        return {}
    request_json = await request.json()
    response = {}

    rlv2_manager = get_rlv2_manager(player_data, request_json, response)

    replay = rlv2_manager.rlv2_finishBattleReward()

    return replay if isinstance(replay, JSONResponse) else rlv2_manager.movement_response()


@router.post("/rlv2/chooseBattleReward")
@player_data_decorator
async def rlv2_chooseBattleReward(player_data, request: Request):
    if not player_data.is_opening or not roguelike_available(player_data):
        return {"result": 1, "error": "Integrated Strategies is locked"}
    game = player_data["rlv2"]["current"]["game"]
    if game is None or not game["theme"]:
        return {}
    response = {}
    manager = get_rlv2_manager(player_data, await request.json(), response)
    known = manager.recruit_slots()
    manager.rlv2_chooseBattleReward()
    manager.surface_new_tickets(known, "BATTLE_REWARD")
    return response


@router.post("/rlv2/activeRecruitTicket")
@player_data_decorator
async def rlv2_activeRecruitTicket(player_data, request: Request):
    if not player_data.is_opening or not roguelike_available(player_data):
        return {"result": 1, "error": "Integrated Strategies is locked"}
    game = player_data["rlv2"]["current"]["game"]
    if game is None or not game["theme"]:
        return {}
    response = {}
    get_rlv2_manager(player_data, await request.json(), response).rlv2_activeRecruitTicket()
    return response


@router.post("/rlv2/getTicketAssistList")
@router.post("/rlv2/recruitAssistChar")
@player_data_decorator
async def rlv2_initialSupport(player_data, request: Request):
    if not player_data.is_opening or missing_roguelike_run(player_data):
        return {"result": 1, "error": "Unavailable initial support recruitment"}
    manager = get_rlv2_manager(player_data, await request.json(), {})
    return manager.initial_support(recruit=request.url.path == "/rlv2/recruitAssistChar")


@router.post("/rlv2/recruitChar")
@player_data_decorator
async def rlv2_recruitChar(player_data, request: Request):
    request_json = await request.json()
    response = {}

    rlv2_manager = get_rlv2_manager(player_data, request_json, response)

    rlv2_manager.rlv2_recruitChar()

    return response


@router.post("/rlv2/closeRecruitTicket")
@player_data_decorator
async def rlv2_closeRecruitTicket(player_data, request: Request):
    request_json = await request.json()
    response = {}

    rlv2_manager = get_rlv2_manager(player_data, request_json, response)

    rlv2_manager.rlv2_closeRecruitTicket()

    return response


@router.post("/rlv2/selectChoice")
@player_data_decorator
async def rlv2_selectChoice(player_data, request: Request):
    if missing_roguelike_run(player_data):
        return {}
    request_json = await request.json()
    response = {}

    rlv2_manager = get_rlv2_manager(player_data, request_json, response)
    if rlv2_manager.choose_init_support():
        return response
    known = rlv2_manager.recruit_slots()

    # A hosted node keeps its scenes even where a theme route reuses the scene id.
    if isinstance(rlv2_manager, NodeSceneRoute) and rlv2_manager.select_hosted_choice():
        rlv2_manager.surface_new_tickets(known, "SCENE")
        return response
    choice_response = rlv2_manager.rlv2_selectChoice()
    if choice_response is not None:
        return choice_response
    rlv2_manager.surface_new_tickets(known, "SCENE")
    return response


_mount("/rlv2/diceChoice")


_mount(
    "/rlv2/rerollNode",
    "/rlv2/useInspiration",
    "/rlv2/loseFragment",
    "/rlv2/setTroopCarry",
)


@router.post("/rlv2/useTotem")
@player_data_decorator
async def rlv2_useTotem(player_data, request: Request):
    if not player_data.is_opening or missing_roguelike_run(player_data):
        return {"result": 1, "error": "Unavailable Integrated Strategies theme action"}
    manager = get_rlv2_manager(player_data, await request.json(), {})
    replay = manager.rlv2_useTotem()
    return replay if replay is not None else manager.movement_response()


@router.post("/rlv2/confirmPredict")
@player_data_decorator
async def rlv2_confirmPredict(player_data, request: Request):
    if not player_data.is_opening or missing_roguelike_run(player_data):
        return {"result": 1, "error": "Unavailable Integrated Strategies theme action"}
    manager = get_rlv2_manager(player_data, await request.json(), {})
    manager.rlv2_confirmPredict()
    return manager.movement_response()


@router.post("/rlv2/confirmZoneReward")
@player_data_decorator
async def rlv2_confirmZoneReward(player_data, request: Request):
    if not player_data.is_opening or missing_roguelike_run(player_data):
        return {"result": 1, "error": "Unavailable Integrated Strategies theme action"}
    response = {}
    get_rlv2_manager(player_data, await request.json(), response).rlv2_confirmZoneReward()
    return response


@router.post("/rlv2/alchemy")
@player_data_decorator
async def rlv2_alchemy(player_data, request: Request):
    if not player_data.is_opening or missing_roguelike_run(player_data):
        return {"result": 1, "error": "Unavailable Integrated Strategies theme action"}
    response = {}
    get_rlv2_manager(player_data, await request.json(), response).rlv2_alchemy()
    return response


@router.post("/rlv2/alchemyReward")
@player_data_decorator
async def rlv2_alchemyReward(player_data, request: Request):
    if not player_data.is_opening or missing_roguelike_run(player_data):
        return {"result": 1, "error": "Unavailable Integrated Strategies theme action"}
    response = {}
    get_rlv2_manager(player_data, await request.json(), response).rlv2_alchemyReward()
    return response


@router.post("/rlv2/sacrificeChoice")
@player_data_decorator
async def rlv2_sacrificeChoice(player_data, request: Request):
    if not player_data.is_opening or missing_roguelike_run(player_data):
        return {"result": 1, "error": "No Integrated Strategies run"}
    response = {}
    manager = get_rlv2_manager(player_data, await request.json(), response)
    replay = manager.rlv2_sacrificeChoice()
    return response if replay is None else replay


@router.post("/rlv2/expeditionChoice")
@player_data_decorator
async def rlv2_expeditionChoice(player_data, request: Request):
    if not player_data.is_opening or missing_roguelike_run(player_data):
        return {"result": 1, "error": "No Integrated Strategies run"}
    request_json = await request.json()
    response = {}
    manager = get_rlv2_manager(player_data, request_json, response)
    expedition_response = manager.expedition_choice()
    return response if expedition_response is None else expedition_response


@router.post("/rlv2/game/confirmExpeditonReturn")
@player_data_decorator
async def rlv2_confirmExpeditonReturn(player_data, request: Request):
    if not player_data.is_opening or missing_roguelike_run(player_data):
        return {"result": 1, "error": "Unavailable Integrated Strategies expedition"}
    request_json = await request.json()
    response = {}
    manager = get_rlv2_manager(player_data, request_json, response)
    if request_json != {}:
        return {"result": 1, "error": "Unavailable Integrated Strategies expedition"}
    replay = manager.confirm_expedition_return()
    return response if replay is None else replay


_mount(
    "/rlv2/nodeMission/confirm",
    "/rlv2/nodeMission/closeTip",
    "/rlv2/nodeMission/giveUp",
)


_mount(
    "/rlv2/copper/confirmDraw",
    "/rlv2/copper/change",
    "/rlv2/copper/gild",
    "/rlv2/copper/redraw",
)


@router.post("/rlv2/stashRecruitTicket")
@player_data_decorator
async def rlv2_stashRecruitTicket(player_data, request: Request):
    if not player_data.is_opening or missing_roguelike_run(player_data):
        return {"result": 1, "error": "No Integrated Strategies run"}
    response = {}
    manager = get_rlv2_manager(player_data, await request.json(), response)
    manager.rlv2_stashRecruitTicket()
    return response


@router.post("/rlv2/useStashedTicket")
@player_data_decorator
async def rlv2_useStashedTicket(player_data, request: Request):
    if not player_data.is_opening or missing_roguelike_run(player_data):
        return {"result": 1, "error": "No Integrated Strategies run"}
    response = {}
    manager = get_rlv2_manager(player_data, await request.json(), response)
    manager.rlv2_useStashedTicket()
    return response


@router.post("/rlv2/readEndingChange")
@player_data_decorator
async def rlv2_readEndingChange(player_data, request: Request):
    if not player_data.is_opening:
        return Response(status_code=404)
    if not missing_roguelike_run(player_data):
        player = player_data["rlv2"]["current"]["player"]
        if player["chgEnding"]:
            player["chgEnding"] = false
    return {}


@router.post("/rlv2/setPinned")
@player_data_decorator
async def rlv2_setPinned(player_data, request: Request):
    request_json = await request.json()

    theme_id = request_json["id"]

    player_data["rlv2"]["pinned"] = theme_id

    response = {}
    return response


@router.post("/rlv2/gridZone/moveAndBattleStart")
@player_data_decorator
async def rlv2_gridZone_moveAndBattleStart(player_data, request: Request):
    request_json = await request.json()
    response = {}

    rlv2_manager = get_rlv2_manager(player_data, request_json, response)

    rlv2_manager.rlv2_gridZone_moveAndBattleStart()

    return rlv2_manager.movement_response()


_mount(
    "/rlv2/gridZone/readStepZero",
    "/rlv2/gridZone/emptyStep",
)


@router.post("/rlv2/gridZone/moveTo")
@player_data_decorator
async def rlv2_gridZone_moveTo(player_data, request: Request):
    request_json = await request.json()
    response = {}

    rlv2_manager = get_rlv2_manager(player_data, request_json, response)

    rlv2_manager.rlv2_gridZone_moveTo()

    return rlv2_manager.movement_response()


# a theme route with no place above
router.routes.extend(_theme_routes.values())
