from fastapi import APIRouter
from fastapi import Depends, HTTPException, Request
from fastapi.responses import JSONResponse

from .. import features
from ..const.json_const import true, false, null
from ..const.filepath import CONFIG_JSON, VERSION_JSON, ASSIST_JSON
from ..util.const_json_loader import const_json_loader
from ..util.faketime import faketime
from ..util.player_data import player_data_decorator
from ..util.helper import (
    decode_battle_log,
    decode_battle_replay,
    get_friend_uid_from_assist_lst_idx,
    get_assist_lst_idx_from_friend_uid,
    get_friend_uid_from_assist_lst_idx_ext,
    get_assist_lst_idx_from_friend_uid_ext,
)
from ..util.battle_log_logger import log_battle_log_if_necessary
from ..util.assist_ext import (
    build_assist_char_obj,
    profession_lst,
    profession_assist_lst_dict,
)
from ..util.opening_activity_battle_medals import record_opening_activity_battle_medals
from ..util.opening_hunting import record_hunting_battle
from ..util.opening_base_visits import record_opening_assist_clear
from ..util.opening_chapter_records import claim_opening_chapter_records
from ..util.opening_content_progress import record_opening_content_battle
from ..util.opening_enemy_archive import record_opening_enemy_encounters
from ..util.opening_mission import (
    record_opening_battle_missions,
    refresh_opening_missions,
)
from ..util.opening_equipment import (
    award_opening_battle_trust,
    opening_squad_equipment_available,
    record_opening_module_battle,
    record_opening_module_replay,
    remember_opening_battle_squad,
)
from ..util.opening_quest import (
    BATTLE_ATTEMPT_KEY,
    FAILED,
    award_story_stage_extras,
    battle_error,
    edit_opening_stage_runes,
    finish_opening_story_stage,
    get_opening_stage,
    settle_opening_battle,
    start_opening_battle,
)
from ..util.opening_six_star import confirm_six_star_rewards, unlock_six_star_fog
from ..util.opening_special_story import record_special_story_battle
from ..util.opening_terra_meal import record_terra_meal_handbook

from .bp_mission import require_opening_missions


router = APIRouter()


@router.post("/quest/squadFormation")
@player_data_decorator
async def quest_squadFormation(player_data, request: Request):
    request_json = await request.json()

    squad_id = request_json["squadId"]
    slots = request_json["slots"]
    if player_data.is_opening and not opening_squad_equipment_available(player_data, slots):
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


def opening_battle_start(player_data, request_json):
    extra = player_data.extra_save.save_obj
    previous = extra.get(BATTLE_ATTEMPT_KEY)
    response = start_opening_battle(player_data, request_json)
    attempt = extra.get(BATTLE_ATTEMPT_KEY)
    if response["result"] == 0 and attempt is not previous:
        remember_opening_battle_squad(
            player_data, attempt, request_json.get("squad"), request_json.get("squadId"),
            request_json.get("assistFriend"),
        )
        for feature in features.FEATURES:
            if feature.battle_started is not None:
                feature.battle_started(player_data, attempt, request_json)
    return response


def opening_battle_finish(player_data, request_json):
    data = request_json.get("data")
    if not isinstance(data, str):
        return battle_error("Missing battle result")
    try:
        summary = decode_battle_log(player_data, data)
    except ValueError:
        return battle_error("Invalid battle result")
    started = player_data.extra_save.save_obj.get(BATTLE_ATTEMPT_KEY, {})
    stage_id = started.get("stageId")
    stages = player_data["dungeon"]["stages"]
    first_complete = isinstance(stage_id, str) and stage_id in stages and stages[stage_id]["state"] < 3
    response = settle_opening_battle(player_data, summary)
    if response["result"] == 0:
        attempt = player_data.extra_save.save_obj[BATTLE_ATTEMPT_KEY]
        if "battleData" not in summary and "battleData" in request_json:
            summary["battleData"] = request_json["battleData"]
        if not attempt["practice"]:
            record_opening_enemy_encounters(player_data, attempt["stageId"], summary)
        trust_changed = award_opening_battle_trust(player_data, attempt, summary)
        record_opening_module_battle(player_data, attempt, summary)
        record_hunting_battle(player_data, attempt, summary, response, first_complete=first_complete)
        record_terra_meal_handbook(player_data, attempt, summary, response)
        record_opening_battle_missions(player_data, attempt)
        record_opening_assist_clear(player_data, attempt, attempt["completeState"])
        if trust_changed and attempt["completeState"] == FAILED:
            refresh_opening_missions(player_data)
        record_opening_activity_battle_medals(player_data, attempt, summary)
        record_opening_content_battle(player_data, attempt, summary, response)
        timestamp = int(faketime())
        record_special_story_battle(player_data, attempt, summary, response, timestamp)
        for feature in features.FEATURES:
            if feature.battle_settled is not None:
                feature.battle_settled(player_data, attempt, summary, timestamp)
    return response


@router.post("/quest/battleStart")
@player_data_decorator
async def quest_battleStart(player_data, request: Request):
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


@router.post("/quest/battleFinish")
@player_data_decorator
async def quest_battleFinish(player_data, request: Request):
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
        assist_char_obj = build_assist_char_obj(player_data, assist_char_id)
        response["assistList"].append(
            {
                "uid": friend_uid,
                "aliasName": null,
                "nickName": "Undergraduate",
                "nickNumber": "1234",
                "level": 120,
                "avatarId": "0",
                "avatar": {"type": "ICON", "id": "avatar_def_01"},
                "lastOnlineTime": 1700000000,
                "assistCharList": [assist_char_obj, null, null],
                "powerScore": 0,
                "isFriend": true,
                "canRequestFriend": false,
                "assistSlotIndex": 0,
            }
        )

    return response


@router.post("/quest/saveBattleReplay")
@player_data_decorator
async def quest_saveBattleReplay(player_data, request: Request):
    request_json = await request.json()

    response = {}

    if player_data.extra_save.save_obj.get("cur_stage_id", None) is None:
        return response

    stage_id = player_data.extra_save.save_obj["cur_stage_id"]

    battle_replay = request_json["battleReplay"]
    if player_data.is_opening:
        attempt = player_data.extra_save.save_obj.get(BATTLE_ATTEMPT_KEY)
        if (
            not attempt or attempt["stageId"] != stage_id or attempt["battleId"] != request_json.get("battleId")
            or attempt["practice"] or attempt.get("completeState") != 3 or attempt.get("moduleReplayRecorded")
        ):
            return response

    await player_data.battle_replay_manager.save_battle_replay(stage_id, battle_replay)

    player_data["dungeon"]["stages"][stage_id]["hasBattleReplay"] = 1
    if player_data.is_opening:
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
    error = unlock_six_star_fog(player_data, request_json.get("stageId"))
    return battle_error(error) if error else {}
