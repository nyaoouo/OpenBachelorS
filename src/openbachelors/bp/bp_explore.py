from fastapi import APIRouter, Depends, HTTPException, Request

from ..util.opening_explore import (
    claim_mission,
    claim_missions,
    confirm_pass_target,
    give_up_game,
    select_event_choice,
    select_init_group,
    select_target_choice,
    settle_game,
)
from ..util.player_data import player_data_decorator
from .bp_social import require_opening_mode


router = APIRouter(dependencies=[Depends(require_opening_mode)])


async def _payload(request):
    try:
        payload = await request.json()
    except ValueError:
        payload = None
    if not isinstance(payload, dict):
        raise HTTPException(status_code=400, detail="Invalid request")
    return payload


def _refused(error):
    return HTTPException(status_code=400, detail=str(error))


@router.post("/explore/selectInitGroup")
@player_data_decorator
async def explore_selectInitGroup(player_data, request: Request):
    payload = await _payload(request)
    try:
        select_init_group(player_data, payload.get("groupId"), payload.get("heritage"))
    except ValueError as error:
        raise _refused(error)
    return {}


@router.post("/explore/selectEventChoice")
@player_data_decorator
async def explore_selectEventChoice(player_data, request: Request):
    payload = await _payload(request)
    try:
        return select_event_choice(player_data, payload.get("index"))
    except ValueError as error:
        raise _refused(error)


@router.post("/explore/selectTargetChoice")
@player_data_decorator
async def explore_selectTargetChoice(player_data, request: Request):
    payload = await _payload(request)
    try:
        select_target_choice(player_data, payload.get("index"))
    except ValueError as error:
        raise _refused(error)
    return {}


@router.post("/explore/confirmPassTarget")
@player_data_decorator
async def explore_confirmPassTarget(player_data, request: Request):
    await _payload(request)
    try:
        confirm_pass_target(player_data)
    except ValueError as error:
        raise _refused(error)
    return {}


@router.post("/explore/settleGame")
@player_data_decorator
async def explore_settleGame(player_data, request: Request):
    await _payload(request)
    try:
        settle_game(player_data)
    except ValueError as error:
        raise _refused(error)
    return {}


@router.post("/explore/giveUpGame")
@player_data_decorator
async def explore_giveUpGame(player_data, request: Request):
    await _payload(request)
    try:
        give_up_game(player_data)
    except ValueError as error:
        raise _refused(error)
    return {}


@router.post("/explore/confirmMission")
@player_data_decorator
async def explore_confirmMission(player_data, request: Request):
    payload = await _payload(request)
    try:
        return {"reward": claim_mission(player_data, payload.get("id"))}
    except ValueError as error:
        raise _refused(error)


@router.post("/explore/confirmMissionList")
@player_data_decorator
async def explore_confirmMissionList(player_data, request: Request):
    payload = await _payload(request)
    try:
        return {"reward": claim_missions(player_data, payload.get("idList"))}
    except ValueError as error:
        raise _refused(error)
