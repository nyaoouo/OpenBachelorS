from fastapi import APIRouter, Depends, HTTPException, Request

from ..util.opening_mission_archive import claim_entry_reward, claim_node_reward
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


@router.post("/mainline/enterCharVoiceRecord")
@player_data_decorator
async def mainline_enterCharVoiceRecord(player_data, request: Request):
    items = claim_entry_reward(player_data, (await _payload(request)).get("topicId"))
    if items is None:
        raise HTTPException(status_code=400, detail="Archive entry is unavailable")
    return {"reward": items}


@router.post("/mainline/confirmCharVoiceRecordReward")
@player_data_decorator
async def mainline_confirmCharVoiceRecordReward(player_data, request: Request):
    payload = await _payload(request)
    items = claim_node_reward(player_data, payload.get("topicId"), payload.get("nodeId"))
    if items is None:
        raise HTTPException(status_code=400, detail="Archive node is unavailable")
    return {"reward": items}
