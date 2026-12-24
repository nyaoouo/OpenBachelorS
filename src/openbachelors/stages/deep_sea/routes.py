"""Routes of the deepSea (act17side 愚人号) map; /deepSea/branch answers in every mode."""
from fastapi import APIRouter, Depends, HTTPException, Request

from ...content.requests import json_payload, refused, require_opening_mode
from ...features import notify_retro_progress
from ...util.faketime import faketime
from ...util.player_data import player_data_decorator
from . import (
    GROUP_ID,
    activate_node,
    activate_tech,
    change_deep_sea_branches,
    discover_place,
    open_treasure,
    read_event,
    read_story,
    select_choice,
    unlock_tech,
)


router = APIRouter()
opening_router = APIRouter(dependencies=[Depends(require_opening_mode)])


@router.post("/deepSea/branch")
@player_data_decorator
async def deepSea_branch(player_data, request: Request):
    request_json = await request.json()

    if player_data.is_opening:
        try:
            return change_deep_sea_branches(
                player_data, request_json.get("branches") if isinstance(request_json, dict) else None
            )
        except ValueError as error:
            raise HTTPException(status_code=400, detail=str(error))

    for branch in request_json["branches"]:
        tech_tree_id = branch["techTreeId"]
        branch_id = branch["branchId"]

        player_data["deepSea"]["techTrees"][tech_tree_id]["branch"] = branch_id

    response = {}
    return response


@opening_router.post("/deepSea/choice")
@player_data_decorator
async def deepSea_choice(player_data, request: Request):
    payload = await json_payload(request)
    try:
        return select_choice(player_data, payload.get("placeId"), payload.get("nodeId"), payload.get("choiceIdx"))
    except ValueError as error:
        raise refused(error)


@opening_router.post("/deepSea/event")
@player_data_decorator
async def deepSea_event(player_data, request: Request):
    payload = await json_payload(request)
    try:
        return read_event(player_data, payload.get("placeId"), payload.get("nodeId"), payload.get("eventId"))
    except ValueError as error:
        raise refused(error)


@opening_router.post("/deepSea/node")
@player_data_decorator
async def deepSea_node(player_data, request: Request):
    payload = await json_payload(request)
    try:
        return activate_node(player_data, payload.get("placeId"), payload.get("nodeId"))
    except ValueError as error:
        raise refused(error)


@opening_router.post("/deepSea/place")
@player_data_decorator
async def deepSea_place(player_data, request: Request):
    payload = await json_payload(request)
    try:
        return discover_place(player_data, payload.get("placeId"))
    except ValueError as error:
        raise refused(error)


@opening_router.post("/deepSea/story")
@player_data_decorator
async def deepSea_story(player_data, request: Request):
    payload = await json_payload(request)
    try:
        return read_story(player_data, payload.get("placeId"), payload.get("nodeId"), payload.get("storyKey"))
    except ValueError as error:
        raise refused(error)


@opening_router.post("/deepSea/techTreeActive")
@player_data_decorator
async def deepSea_techTreeActive(player_data, request: Request):
    payload = await json_payload(request)
    try:
        response = activate_tech(player_data, payload.get("techTreeId"))
    except ValueError as error:
        raise refused(error)
    notify_retro_progress(player_data, GROUP_ID, int(faketime()))
    return response


@opening_router.post("/deepSea/techTreeUnlock")
@player_data_decorator
async def deepSea_techTreeUnlock(player_data, request: Request):
    payload = await json_payload(request)
    try:
        return unlock_tech(player_data, payload.get("placeId"), payload.get("nodeId"), payload.get("techTreeId"))
    except ValueError as error:
        raise refused(error)


@opening_router.post("/deepSea/treasure")
@player_data_decorator
async def deepSea_treasure(player_data, request: Request):
    payload = await json_payload(request)
    try:
        return open_treasure(player_data, payload.get("placeId"), payload.get("nodeId"), payload.get("treasureId"))
    except ValueError as error:
        raise refused(error)


router.include_router(opening_router)
