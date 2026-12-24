"""act25side 孤星: the battle routes of its permanent side story."""
from fastapi import APIRouter, Request

from ..const.json_const import false
from ..content.base import Content
from ..quest.battle import opening_battle_finish, opening_battle_start
from ..util.battle_log_logger import log_battle_log_if_necessary
from ..util.player_data import player_data_decorator


router = APIRouter()


@router.post("/act25side/battleStart")
@player_data_decorator
async def act25side_battleStart(player_data, request: Request):
    request_json = await request.json()
    if player_data.is_opening:
        return opening_battle_start(player_data, request_json)

    stage_id = request_json["stageId"]
    player_data.extra_save.save_obj["cur_stage_id"] = stage_id

    response = {
        "result": 0,
        "battleId": "00000000-0000-0000-0000-000000000000",
        "apFailReturn": 0,
        "isApProtect": 0,
        "inApProtectPeriod": false,
        "notifyPowerScoreNotEnoughIfFailed": false,
    }
    return response


@router.post("/act25side/battleFinish")
@player_data_decorator
async def act25side_battleFinish(player_data, request: Request):
    request_json = await request.json()
    if player_data.is_opening:
        return opening_battle_finish(player_data, request_json)

    log_battle_log_if_necessary(player_data, request_json["data"])

    response = {
        "result": 0,
        "apFailReturn": 0,
        "expScale": 1.2,
        "goldScale": 1.2,
        "rewards": [],
        "firstRewards": [],
        "unlockStages": [],
        "unusualRewards": [],
        "additionalRewards": [],
        "furnitureRewards": [],
        "overrideRewards": [],
        "alert": [],
        "suggestFriend": false,
        "pryResult": [],
        "itemReturn": [],
    }
    return response


ENTRY = Content(id="act25side", router=router)
