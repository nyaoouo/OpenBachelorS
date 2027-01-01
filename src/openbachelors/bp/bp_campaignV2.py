from fastapi import APIRouter
from fastapi import HTTPException, Request
from fastapi.responses import JSONResponse

from ..const.json_const import true, false, null
from ..const.filepath import CONFIG_JSON, VERSION_JSON
from ..util.const_json_loader import const_json_loader
from ..util.player_data import player_data_decorator
from ..util.battle_log_logger import log_battle_log_if_necessary
from ..util.faketime import faketime
from ..util.helper import decode_battle_log
from ..building.visit import record_opening_assist_clear
from ..activities import refresh_activity_missions
from ..campaign_v2.battle import (
    CAMPAIGN_ATTEMPT,
    claim_opening_campaign_break,
    claim_opening_campaign_mission,
    campaign_error,
    campaign_start,
    refresh_opening_campaign,
    settle_opening_campaign,
)
from ..mission.missions import grant_mission_reward, refresh_opening_missions
from ..campaign_v2.sweep import sweep_opening_campaign

router = APIRouter()


@router.post("/campaignV2/battleSweep")
@player_data_decorator
async def campaignV2_battleSweep(player_data, request: Request):
    if not player_data.is_opening:
        return JSONResponse({"detail": "Not Found"}, status_code=404)
    payload = await request.json()
    refresh_opening_campaign(player_data, int(faketime()))
    response = sweep_opening_campaign(player_data, payload)
    if not response["result"]:
        refresh_activity_missions(player_data, int(faketime()))
    return JSONResponse(response) if response["result"] else response


@router.post("/campaignV2/battleStart")
@player_data_decorator
async def campaignV2_battleStart(player_data, request: Request):
    request_json = await request.json()
    if player_data.is_opening:
        response = campaign_start(player_data, request_json, int(faketime()))
        return JSONResponse(response) if response["result"] else response

    stage_id = request_json["stageId"]
    player_data.extra_save.save_obj["cur_stage_id"] = stage_id

    response = {
        "result": 0,
        "battleId": "00000000-0000-0000-0000-000000000000",
    }
    return response


@router.post("/campaignV2/battleFinish")
@player_data_decorator
async def campaignV2_battleFinish(player_data, request: Request):
    request_json = await request.json()
    if player_data.is_opening:
        try:
            decoded = decode_battle_log(player_data, request_json["data"])
        except ValueError:
            return JSONResponse(campaign_error("Invalid campaign battle result"))
        if isinstance(decoded, dict) and "battleData" not in decoded and "battleData" in request_json:
            decoded["battleData"] = request_json["battleData"]
        response = settle_opening_campaign(player_data, decoded, int(faketime()))
        if response["result"]:
            return JSONResponse(response)
        record_opening_assist_clear(
            player_data, player_data.extra_save.save_obj[CAMPAIGN_ATTEMPT], decoded["completeState"]
        )
        events = {"EnemyKillInAnyStage": decoded.get("killCnt", 0)}
        if decoded["completeState"] >= 2:
            events["CompleteStageAnyType:2"] = 1
        if decoded["completeState"] == 3:
            events["CompleteStageAnyType:3"] = 1
        refresh_opening_missions(player_data, events)
        return response

    log_battle_log_if_necessary(player_data, request_json["data"])

    response = {
        "result": 0,
        "apFailReturn": 0,
        "rewards": [],
        "unusualRewards": [],
        "additionalRewards": [],
        "diamondMaterialRewards": [],
        "furnitureRewards": [],
        "currentFeeBefore": 1800,
        "currentFeeAfter": 1800,
        "unlockStages": [],
    }
    return response


@router.post("/campaignV2/getBreakReward")
@player_data_decorator
async def campaignV2_getBreakReward(player_data, request: Request):
    if not player_data.is_opening:
        raise HTTPException(status_code=404)
    payload = await request.json()
    response = claim_opening_campaign_break(player_data, payload, int(faketime()))
    items = []
    for reward in response["items"]:
        grant_mission_reward(player_data, reward, items)
    response["items"] = items
    if items:
        refresh_opening_missions(player_data)
    return response


@router.post("/campaignV2/getExMissionReward")
@player_data_decorator
async def campaignV2_getExMissionReward(player_data, request: Request):
    if not player_data.is_opening:
        raise HTTPException(status_code=404)
    payload = await request.json()
    response = claim_opening_campaign_mission(player_data, payload, int(faketime()))
    return JSONResponse(response) if response.get("result") else response
