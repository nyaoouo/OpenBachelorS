from fastapi import APIRouter, Depends, HTTPException, Request

from ..features import notify_retro_progress
from ..util.faketime import faketime
from ..util.opening_deep_sea import (
    GROUP_ID,
    activate_node,
    activate_tech,
    discover_place,
    open_treasure,
    read_event,
    read_story,
    select_choice,
    unlock_tech,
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


@router.post("/deepSea/choice")
@player_data_decorator
async def deepSea_choice(player_data, request: Request):
    payload = await _payload(request)
    try:
        return select_choice(player_data, payload.get("placeId"), payload.get("nodeId"), payload.get("choiceIdx"))
    except ValueError as error:
        raise _refused(error)


@router.post("/deepSea/event")
@player_data_decorator
async def deepSea_event(player_data, request: Request):
    payload = await _payload(request)
    try:
        return read_event(player_data, payload.get("placeId"), payload.get("nodeId"), payload.get("eventId"))
    except ValueError as error:
        raise _refused(error)


@router.post("/deepSea/node")
@player_data_decorator
async def deepSea_node(player_data, request: Request):
    payload = await _payload(request)
    try:
        return activate_node(player_data, payload.get("placeId"), payload.get("nodeId"))
    except ValueError as error:
        raise _refused(error)


@router.post("/deepSea/place")
@player_data_decorator
async def deepSea_place(player_data, request: Request):
    payload = await _payload(request)
    try:
        return discover_place(player_data, payload.get("placeId"))
    except ValueError as error:
        raise _refused(error)


@router.post("/deepSea/story")
@player_data_decorator
async def deepSea_story(player_data, request: Request):
    payload = await _payload(request)
    try:
        return read_story(player_data, payload.get("placeId"), payload.get("nodeId"), payload.get("storyKey"))
    except ValueError as error:
        raise _refused(error)


@router.post("/deepSea/techTreeActive")
@player_data_decorator
async def deepSea_techTreeActive(player_data, request: Request):
    payload = await _payload(request)
    try:
        response = activate_tech(player_data, payload.get("techTreeId"))
    except ValueError as error:
        raise _refused(error)
    notify_retro_progress(player_data, GROUP_ID, int(faketime()))
    return response


@router.post("/deepSea/techTreeUnlock")
@player_data_decorator
async def deepSea_techTreeUnlock(player_data, request: Request):
    payload = await _payload(request)
    try:
        return unlock_tech(player_data, payload.get("placeId"), payload.get("nodeId"), payload.get("techTreeId"))
    except ValueError as error:
        raise _refused(error)


@router.post("/deepSea/treasure")
@player_data_decorator
async def deepSea_treasure(player_data, request: Request):
    payload = await _payload(request)
    try:
        return open_treasure(player_data, payload.get("placeId"), payload.get("nodeId"), payload.get("treasureId"))
    except ValueError as error:
        raise _refused(error)
