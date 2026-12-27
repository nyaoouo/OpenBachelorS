from fastapi import APIRouter, Request, Response

from ..util.faketime import faketime
from ..modes.refresh import initialize_opening_roguelike, roguelike_available
from ..modes.rlv2.course import record_deposit
from ..modes.rlv2.game import RUN_PROGRESS
from ..modes.rlv2.meta import (
    transfer_roguelike_gold,
    unlock_roguelike_talent,
)
from ..modes.rlv2.month_mission import replace_roguelike_month_mission
from ..util.player_data import player_data_decorator


router = APIRouter(prefix="/rlv2")


def _initialize_meta(player_data):
    if not player_data.is_opening:
        return Response(status_code=404)
    if not roguelike_available(player_data):
        return {"result": 1, "error": "Integrated Strategies is locked"}
    initialize_opening_roguelike(player_data)
    return None


def _bank_transfer(player_data, deposit, count=1):
    blocked = _initialize_meta(player_data)
    if blocked is not None:
        return blocked
    result = transfer_roguelike_gold(player_data, deposit=deposit, count=count)
    if deposit and not result:
        record_deposit(player_data.extra_save.save_obj.setdefault(RUN_PROGRESS, {}))
    return result


@router.post("/bankPut")
@player_data_decorator
async def rlv2_bank_put(player_data, request: Request):
    return _bank_transfer(player_data, True)


@router.post("/bankWithdraw")
@player_data_decorator
async def rlv2_bank_withdraw(player_data, request: Request):
    payload = await request.json() if await request.body() else None
    return _bank_transfer(player_data, False, payload.get("count", 1) if isinstance(payload, dict) else 1)


@router.post("/normal/unlockBuff")
@player_data_decorator
async def rlv2_unlock_buff(player_data, request: Request):
    blocked = _initialize_meta(player_data)
    if blocked is not None:
        return blocked
    payload = await request.json()
    return unlock_roguelike_talent(player_data, payload.get("theme"), payload.get("buff"))


@router.post("/normal/refreshMission")
@player_data_decorator
async def rlv2_refresh_month_mission(player_data, request: Request):
    blocked = _initialize_meta(player_data)
    if blocked is not None:
        return blocked
    payload = await request.json()
    if not isinstance(payload, dict):
        return {"result": 1, "error": "Invalid Integrated Strategies mission selection"}

    return replace_roguelike_month_mission(
        player_data, payload.get("theme"), payload.get("index"), int(faketime()),
        player_data.extra_save.save_obj.get(RUN_PROGRESS, {}),
    )
