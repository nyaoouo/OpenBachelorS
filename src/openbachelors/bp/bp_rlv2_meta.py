import json

from fastapi import APIRouter, Request, Response

from ..util.faketime import faketime
from ..util.opening_action_receipts import opening_action
from ..util.opening_modes import initialize_opening_roguelike, opening_roguelike_available
from ..util.opening_roguelike import RUN_PROGRESS
from ..util.opening_roguelike_meta import (
    transfer_opening_roguelike_gold,
    unlock_opening_roguelike_talent,
)
from ..util.opening_roguelike_month_mission import replace_opening_roguelike_month_mission
from ..util.player_data import player_data_decorator


router = APIRouter(prefix="/rlv2")
BLACKFLOW = "rogue_6"


def _initialize_meta(player_data):
    if not player_data.is_opening:
        return Response(status_code=404)
    if not opening_roguelike_available(player_data):
        return {"result": 1, "error": "Integrated Strategies is locked"}
    initialize_opening_roguelike(player_data)
    return None


async def _bank_transfer(player_data, request, operation, deposit):
    blocked = _initialize_meta(player_data)
    if blocked is not None:
        return blocked

    def execute():
        return transfer_opening_roguelike_gold(player_data, deposit=deposit)

    game = player_data["rlv2"]["current"]["game"]
    if game is None or game["theme"] != BLACKFLOW:
        return execute()
    encoded_body = "{}"
    try:
        body = await request.json()
        if isinstance(body, dict):
            encoded_body = json.dumps(body, sort_keys=True, separators=(",", ":"))
    except (ValueError, RecursionError):
        # The bank ignores request parameters, even if they cannot be parsed or encoded.
        pass
    # The run seed keeps one run's reply out of the next.
    payload = {
        "body": encoded_body,
        "run": player_data.extra_save.save_obj.get(RUN_PROGRESS, {}).get("map_seed"),
    }
    return opening_action(player_data, request, operation, payload, execute)


@router.post("/bankPut")
@player_data_decorator
async def rlv2_bank_put(player_data, request: Request):
    return await _bank_transfer(player_data, request, "rlv2_bank_put", True)


@router.post("/bankWithdraw")
@player_data_decorator
async def rlv2_bank_withdraw(player_data, request: Request):
    return await _bank_transfer(player_data, request, "rlv2_bank_withdraw", False)


@router.post("/normal/unlockBuff")
@player_data_decorator
async def rlv2_unlock_buff(player_data, request: Request):
    blocked = _initialize_meta(player_data)
    if blocked is not None:
        return blocked
    payload = await request.json()
    return unlock_opening_roguelike_talent(player_data, payload.get("theme"), payload.get("buff"))


@router.post("/normal/refreshMission")
@player_data_decorator
async def rlv2_refresh_month_mission(player_data, request: Request):
    blocked = _initialize_meta(player_data)
    if blocked is not None:
        return blocked
    payload = await request.json()
    if not isinstance(payload, dict):
        return {"result": 1, "error": "Invalid Integrated Strategies mission selection"}

    def execute():
        return replace_opening_roguelike_month_mission(
            player_data, payload.get("theme"), payload.get("index"), int(faketime()),
            player_data.extra_save.save_obj.get(RUN_PROGRESS, {}),
        )

    if payload.get("theme") != BLACKFLOW:
        return execute()
    # A retry can cross a monthly rollover before the next sync.
    return opening_action(player_data, request, "rlv2_month_refresh", payload, execute)
