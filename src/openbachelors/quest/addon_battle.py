from uuid import uuid4

from ..const.filepath import HANDBOOK_INFO_TABLE, STORY_REVIEW_META_TABLE
from ..util import helper
from ..util.const_json_loader import const_json_loader
from ..util.faketime import faketime
from ..char_build.handbook import meets_story_requirement
from ..mission.missions import grant_mission_reward
from .stage import COMPLETE, FAILED, PASSED, battle_error, has_cleared_opening_stage


TRAINING_BATTLE = "opening_training_battle"
PARADOX_BATTLE = "opening_paradox_battle"


def start_archive_battle(player_data, attempt_key, stage_id, **context):
    battle_id = str(uuid4())
    player_data.extra_save.save_obj[attempt_key] = {
        "battleId": battle_id, "stageId": stage_id, **context,
    }
    return {
        "result": 0, "battleId": battle_id, "apFailReturn": 0,
        "isApProtect": False, "inApProtectPeriod": False,
        "notifyPowerScoreNotEnoughIfFailed": False,
    }


def archive_battle_result(player_data, attempt_key, payload):
    data = payload.get("data")
    if not isinstance(data, str):
        return None, battle_error("Missing battle result")
    try:
        result = helper.decode_battle_log(player_data, data)
    except ValueError:
        return None, battle_error("Invalid battle result")
    if not isinstance(result, dict) or result.get("completeState") not in (FAILED, PASSED, COMPLETE):
        return None, battle_error("Invalid battle result")
    attempt = player_data.extra_save.save_obj.get(attempt_key)
    if attempt is None or result.get("battleId") != attempt["battleId"]:
        return None, battle_error("Battle is no longer active")
    if result.get("stageId", attempt["stageId"]) != attempt["stageId"]:
        return None, battle_error("Invalid battle stage")
    return attempt, result


def start_opening_training(player_data, stage_id):
    training = const_json_loader[STORY_REVIEW_META_TABLE]["trainingCampData"]
    if (
        not isinstance(stage_id, str) or not training or stage_id not in training["stageData"]
        or training["stageData"][stage_id]["updateTs"] > int(faketime())
        or not has_cleared_opening_stage(player_data, training["consts"]["unlockStageId"])
    ):
        return battle_error("Training stage is unavailable")
    return start_archive_battle(player_data, TRAINING_BATTLE, stage_id)


def finish_opening_training(player_data, payload):
    attempt, result = archive_battle_result(player_data, TRAINING_BATTLE, payload)
    if attempt is None:
        return result
    stage_id = attempt["stageId"]
    stages = player_data["trainingGround"]["stages"]
    state = result["completeState"]
    old = stages[stage_id] if stage_id in stages else {"state": 0, "rts": -1}
    reward_ts = old["rts"]
    rewards = []
    if state >= PASSED and reward_ts <= 0:
        training = const_json_loader[STORY_REVIEW_META_TABLE]["trainingCampData"]
        grant_mission_reward(player_data, training["consts"]["rewardItem"], rewards)
        reward_ts = int(faketime())
    stages[stage_id] = {"stageId": stage_id, "state": max(old["state"], state), "rts": reward_ts}
    del player_data.extra_save.save_obj[TRAINING_BATTLE]
    return {"result": 0, "firstRewards": rewards}


def start_opening_paradox(player_data, char_id, stage_id):
    definitions = const_json_loader[HANDBOOK_INFO_TABLE]["handbookStageData"]
    if not isinstance(char_id, str) or char_id not in definitions:
        return battle_error("Paradox stage is unavailable")
    definition = definitions[char_id]
    if definition["stageId"] != stage_id or definition["stageGetTime"] > int(faketime()):
        return battle_error("Paradox stage is unavailable")
    inst_id = str(helper.get_char_num_id(char_id))
    chars = player_data["troop"]["chars"]
    if inst_id not in chars or not all(
        meets_story_requirement(chars[inst_id], rule) for _, rule in definition["unlockParam"]
    ):
        return battle_error("Paradox stage requirement is incomplete")
    return start_archive_battle(player_data, PARADOX_BATTLE, stage_id, charId=char_id)


def finish_opening_paradox(player_data, payload):
    attempt, result = archive_battle_result(player_data, PARADOX_BATTLE, payload)
    if attempt is None:
        return result
    rewards = []
    if result["completeState"] >= PASSED:
        char_id, stage_id = attempt["charId"], attempt["stageId"]
        addons = player_data["troop"]["addon"]
        if char_id not in addons:
            addons[char_id] = {}
        addon = addons[char_id]
        if "stage" not in addon:
            addon["stage"] = {}
        stages = addon["stage"]
        record = stages[stage_id] if stage_id in stages else {"fts": -1, "rts": -1}
        if record["rts"] <= 0:
            stage = const_json_loader[HANDBOOK_INFO_TABLE]["handbookStageData"][char_id]
            for _, reward in stage["rewardItem"]:
                grant_mission_reward(player_data, reward, rewards)
            now = int(faketime())
            stages[stage_id] = {"fts": record["fts"] if record["fts"] > 0 else now, "rts": now}
    del player_data.extra_save.save_obj[PARADOX_BATTLE]
    return {"result": 0, "firstRewards": rewards}
