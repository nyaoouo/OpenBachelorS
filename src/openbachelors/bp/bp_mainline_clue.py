from fastapi import APIRouter, Depends, HTTPException, Request

from ..util.opening_mainline_clue import claim_mainline_clue_rewards, open_mainline_clue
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


@router.post("/mainlineClue/unlockClue")
@player_data_decorator
async def mainlineClue_unlockClue(player_data, request: Request):
    payload = await _payload(request)
    try:
        open_mainline_clue(player_data, payload.get("id"))
    except ValueError as error:
        raise HTTPException(status_code=400, detail=str(error))
    return {}


@router.post("/mainlineClue/getRewards")
@player_data_decorator
async def mainlineClue_getRewards(player_data, request: Request):
    payload = await _payload(request)
    try:
        items = claim_mainline_clue_rewards(player_data, payload.get("ids"))
    except ValueError as error:
        raise HTTPException(status_code=400, detail=str(error))
    return {"items": items}
