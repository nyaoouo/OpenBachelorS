from fastapi import APIRouter, Depends, HTTPException, Request

from ..features import notify_retro_progress
from ..util.faketime import faketime
from ..util.opening_siracusa_map import (
    GROUP_ID,
    avg_item_card_gain,
    avg_option_select,
    avg_task_finish,
    claim_task_ring,
    opera_comment_like,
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


@router.post("/siracusaMap/avgItemCardGain")
@player_data_decorator
async def siracusaMap_avgItemCardGain(player_data, request: Request):
    payload = await _payload(request)
    try:
        return avg_item_card_gain(player_data, payload.get("taskId"), payload.get("itemCardId"))
    except ValueError as error:
        raise _refused(error)


@router.post("/siracusaMap/avgOptionSelect")
@player_data_decorator
async def siracusaMap_avgOptionSelect(player_data, request: Request):
    payload = await _payload(request)
    try:
        return avg_option_select(player_data, payload.get("taskId"), payload.get("optionId"))
    except ValueError as error:
        raise _refused(error)


@router.post("/siracusaMap/avgTaskFinish")
@player_data_decorator
async def siracusaMap_avgTaskFinish(player_data, request: Request):
    payload = await _payload(request)
    try:
        response = avg_task_finish(player_data, payload.get("taskId"))
    except ValueError as error:
        raise _refused(error)
    notify_retro_progress(player_data, GROUP_ID, int(faketime()))
    return response


@router.post("/siracusaMap/operaCommentLike")
@player_data_decorator
async def siracusaMap_operaCommentLike(player_data, request: Request):
    payload = await _payload(request)
    try:
        response = opera_comment_like(player_data, payload.get("operaId"), payload.get("commentId"))
    except ValueError as error:
        raise _refused(error)
    notify_retro_progress(player_data, GROUP_ID, int(faketime()))
    return response


@router.post("/siracusaMap/taskRingGainReward")
@player_data_decorator
async def siracusaMap_taskRingGainReward(player_data, request: Request):
    payload = await _payload(request)
    try:
        response = claim_task_ring(player_data, payload.get("taskRingId"))
    except ValueError as error:
        raise _refused(error)
    notify_retro_progress(player_data, GROUP_ID, int(faketime()))
    return response
