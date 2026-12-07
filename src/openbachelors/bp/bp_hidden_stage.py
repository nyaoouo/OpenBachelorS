from fastapi import APIRouter, Depends, HTTPException, Request

from ..util.opening_hidden_stages import unlock_hidden_stage
from ..util.player_data import player_data_decorator
from .bp_social import require_opening_mode


router = APIRouter(dependencies=[Depends(require_opening_mode)])


@router.post("/quest/unlockHideStage")
@player_data_decorator
async def quest_unlockHideStage(player_data, request: Request):
    try:
        payload = await request.json()
    except ValueError:
        payload = None
    stage_id = payload.get("stageId") if isinstance(payload, dict) else None
    if not unlock_hidden_stage(player_data, stage_id):
        raise HTTPException(status_code=400, detail="Hidden stage cannot be unlocked")
    return {}
