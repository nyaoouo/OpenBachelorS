from fastapi import APIRouter
from fastapi import Depends, HTTPException, Request
from fastapi.responses import JSONResponse

from ..const.json_const import false
from ..const.filepath import CONFIG_JSON, VERSION_JSON, ASSIST_JSON
from ..util.const_json_loader import const_json_loader
from ..util.faketime import faketime
from ..util.player_data import player_data_decorator
from ..util.helper import (
    decode_battle_replay,
    get_friend_uid_from_assist_lst_idx,
    get_assist_lst_idx_from_friend_uid,
    get_friend_uid_from_assist_lst_idx_ext,
    get_assist_lst_idx_from_friend_uid_ext,
)
from ..util.battle_log_logger import log_battle_log_if_necessary
from ..util.battle_replay_manager import EXPIRED_REPLAYS
from ..util.assist_ext import (
    squad_assist,
    profession_lst,
    profession_assist_lst_dict,
)
from ..campaign_v2.battle import campaign_replay_stage
from ..quest.battle import battle_finish, battle_start
from ..quest.mainline_record import claim_opening_chapter_records
from ..mission.missions import refresh_opening_missions
from ..char_build.equipment import (
    squad_equipment_available,
    record_opening_module_replay,
)
from ..quest.stage import (
    BATTLE_ATTEMPT_KEY,
    award_story_stage_extras,
    battle_error,
    edit_opening_stage_runes,
    finish_opening_story_stage,
    get_opening_stage,
)
from ..quest.six_star import confirm_six_star_rewards, unlock_six_star_fog
from ..activities import SIDE_STORIES
from ..side_story.events import side_story_stage_activity

from .bp_mission import require_opening_missions


router = APIRouter()


@router.post("/quest/squadFormation")
@player_data_decorator
async def quest_squadFormation(player_data, request: Request):
    request_json = await request.json()

    squad_id = request_json["squadId"]
    slots = request_json["slots"]
    if player_data.is_opening and not squad_equipment_available(player_data, slots):
        return battle_error("Squad module is unavailable")
    player_data["troop"]["squads"][squad_id]["slots"] = slots
    if player_data.is_opening:
        refresh_opening_missions(player_data)

    response = {}
    return response


@router.post("/quest/changeSquadName")
@player_data_decorator
async def quest_changeSquadName(player_data, request: Request):
    request_json = await request.json()

    squad_id = request_json["squadId"]
    player_data["troop"]["squads"][squad_id]["name"] = request_json["name"]

    response = {}
    return response


@router.post("/quest/battleStart")
@player_data_decorator
async def quest_battleStart(player_data, request: Request):
    request_json = await request.json()

    if player_data.is_opening:
        return battle_start(player_data, request_json)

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


@router.post("/quest/battleFinish")
@player_data_decorator
async def quest_battleFinish(player_data, request: Request):
    request_json = await request.json()

    if player_data.is_opening:
        return battle_finish(player_data, request_json)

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
        "extra": {
            "sixStar": {
                "groupId": "main_15",
                "before": 32,
                "after": 32,
                "stageBefore": 2,
            }
        },
    }
    return response


@router.post("/quest/battleContinue")
@player_data_decorator
async def quest_battleContinue(player_data, request: Request):
    request_json = await request.json()

    log_battle_log_if_necessary(player_data, request_json["data"])

    response = {
        "result": 1,
        "battleId": "00000000-0000-0000-0000-000000000000",
        "apFailReturn": 0,
    }
    return response


NUM_ASSIST_PER_PAGE = 9


def get_num_assist_page(assist_lst):
    # simple math
    return (len(assist_lst) + NUM_ASSIST_PER_PAGE - 1) // NUM_ASSIST_PER_PAGE


def get_assist_page_key(request_json):
    if const_json_loader[CONFIG_JSON]["assist_ext"]:
        profession = request_json["profession"]
        return f"assist_ext_paging_{profession}"

    return "assist_default_paging"


def get_assist_page_idx(player_data, request_json):
    assist_page_key = get_assist_page_key(request_json)
    return player_data.extra_save.save_obj.get(assist_page_key, 0)


def set_assist_page_idx(player_data, request_json, assist_page_idx):
    assist_page_key = get_assist_page_key(request_json)
    player_data.extra_save.save_obj[assist_page_key] = assist_page_idx


@router.post("/quest/getAssistList")
@player_data_decorator
async def quest_getAssistList(player_data, request: Request):
    request_json = await request.json()

    if const_json_loader[CONFIG_JSON]["assist_ext"]:
        profession = request_json["profession"]
        profession_idx = profession_lst.copy().index(profession)
        assist_lst = profession_assist_lst_dict[profession].copy()
        friend_uid_lst = [
            get_friend_uid_from_assist_lst_idx_ext(i, profession_idx)
            for i in range(len(assist_lst))
        ]
    else:
        assist_lst = const_json_loader[ASSIST_JSON]["assist_lst"].copy()
        friend_uid_lst = [
            get_friend_uid_from_assist_lst_idx(i) for i in range(len(assist_lst))
        ]

    num_assist_page = get_num_assist_page(assist_lst)

    assist_page_idx = get_assist_page_idx(player_data, request_json) % num_assist_page

    if request_json["askRefresh"]:
        assist_page_idx = (assist_page_idx + 1) % num_assist_page
        set_assist_page_idx(player_data, request_json, assist_page_idx)

    lower_bound = assist_page_idx * NUM_ASSIST_PER_PAGE
    upper_bound = (assist_page_idx + 1) * NUM_ASSIST_PER_PAGE
    assist_lst = assist_lst[lower_bound:upper_bound]
    friend_uid_lst = friend_uid_lst[lower_bound:upper_bound]

    response = {"allowAskTs": 1700000000, "assistList": []}

    for assist_char_id, friend_uid in zip(assist_lst, friend_uid_lst):
        response["assistList"].append(squad_assist(player_data, assist_char_id, friend_uid))

    return response


@router.post("/quest/saveBattleReplay")
@player_data_decorator
async def quest_saveBattleReplay(player_data, request: Request):
    request_json = await request.json()

    response = {}

    battle_id = request_json.get("battleId")
    campaign_stage = campaign_replay_stage(player_data, battle_id) if player_data.is_opening else None
    stage_id = campaign_stage or player_data.extra_save.save_obj.get("cur_stage_id")
    if stage_id is None:
        return response

    attempt = None
    if player_data.is_opening and not campaign_stage:
        attempt = player_data.extra_save.save_obj.get(BATTLE_ATTEMPT_KEY)
        if (
            not attempt or attempt["stageId"] != stage_id or attempt["battleId"] != battle_id
            or attempt["practice"] or attempt.get("completeState") != 3 or attempt.get("moduleReplayRecorded")
        ):
            return response

    battle_replay = request_json["battleReplay"]
    await player_data.battle_replay_manager.save_battle_replay(stage_id, battle_replay)
    player_data.extra_save.save_obj.get(EXPIRED_REPLAYS, {}).pop(stage_id, None)

    player_data["dungeon"]["stages"][stage_id]["hasBattleReplay"] = 1
    if attempt:
        record_opening_module_replay(player_data, attempt, decode_battle_replay(battle_replay))

    return response


@router.post("/quest/getBattleReplay")
@player_data_decorator
async def quest_getBattleReplay(player_data, request: Request):
    request_json = await request.json()

    stage_id = request_json["stageId"]

    battle_replay = await player_data.battle_replay_manager.load_battle_replay(stage_id)

    response = {"battleReplay": battle_replay}
    return response


@router.post("/quest/finishStoryStage")
@player_data_decorator
async def quest_finishStoryStage(player_data, request: Request):
    request_json = await request.json()

    if player_data.is_opening:
        return finish_opening_story_stage(player_data, request_json.get("stageId"))

    response = {
        "result": 0,
        "rewards": [],
        "unlockStages": [],
        "alert": [],
    }
    return response


def unlock_opening_cow_level(player_data, stage_id):
    config = get_opening_stage(player_data, stage_id) if isinstance(stage_id, str) else None
    if config is None or config["stageType"] != "SPECIAL_STORY" or not config["extraInfo"]:
        return battle_error("Special story stage is unavailable")
    key_item = config["extraInfo"][0]["keyItemId"]
    inventory = player_data["inventory"]
    if key_item and not (key_item in inventory and inventory[key_item] > 0):
        return battle_error("Key item is not held")

    rewards = []
    if not award_story_stage_extras(player_data, config, rewards, int(faketime())):
        return battle_error("Special story reward is already paid")
    return {"result": 0, "rewards": rewards}


@router.post("/quest/getCowLevelReward")
@player_data_decorator
async def quest_getCowLevelReward(player_data, request: Request):
    request_json = await request.json()

    if player_data.is_opening:
        return unlock_opening_cow_level(player_data, request_json.get("stageId"))

    return {"result": 0, "rewards": []}


@router.post("/quest/getMainlineRecordRewards", dependencies=[Depends(require_opening_missions)])
@player_data_decorator
async def quest_getMainlineRecordRewards(player_data, request: Request):
    try:
        payload = await request.json()
    except ValueError as error:
        raise HTTPException(status_code=400, detail="Invalid chapter record request") from error
    stage_ids = payload.get("stageId") if isinstance(payload, dict) else None
    if not isinstance(stage_ids, list) or not all(isinstance(stage_id, str) for stage_id in stage_ids):
        raise HTTPException(status_code=400, detail="Expected a list of chapter stage IDs")

    items = claim_opening_chapter_records(player_data, stage_ids)
    if items is None:
        return JSONResponse({"items": [], "playerDataDelta": {"modified": {}, "deleted": {}}})
    return {"items": items}


@router.post("/quest/editStageSixStarTag")
@player_data_decorator
async def quest_editStageSixStarTag(player_data, request: Request):
    request_json = await request.json()

    stage_id = request_json["stageId"]
    tag_lst = request_json["selected"]

    if player_data.is_opening:
        return edit_opening_stage_runes(player_data, stage_id, tag_lst)

    player_data["dungeon"]["sixStar"]["stages"][stage_id]["tagSelected"] = tag_lst

    response = {}
    return response


@router.post("/quest/confirmSixStarReward")
@player_data_decorator
async def quest_confirmSixStarReward(player_data, request: Request):
    request_json = await request.json()

    if not player_data.is_opening:
        return {"items": []}
    items = confirm_six_star_rewards(
        player_data, request_json.get("groupId"), request_json.get("rewardIds")
    )
    if items is None:
        return battle_error("Six-star reward is unavailable")
    return {"items": items}


@router.post("/quest/unlockStageFog")
@player_data_decorator
async def quest_unlockStageFog(player_data, request: Request):
    request_json = await request.json()

    if not player_data.is_opening:
        return {}
    stage_id = request_json.get("stageId")
    activity_id = side_story_stage_activity(stage_id)
    play = SIDE_STORIES.get(activity_id) if activity_id else None
    if play and play.unlock_stage_fog:
        error = play.unlock_stage_fog(player_data, activity_id, stage_id)
    else:
        error = unlock_six_star_fog(player_data, stage_id)
    return battle_error(error) if error else {}
