"""mainline 主线与常驻关卡, enemy_handbook 敌方图鉴: their graduation."""
from .. import content
from ..const.filepath import ENEMY_HANDBOOK_TABLE, RETRO_TABLE, STAGE_TABLE, STORY_REVIEW_META_TABLE, ZONE_TABLE
from ..graduation import Graduation, keep_unique
from ..retro.unlock import unlock_mainline_retro_blocks
from ..util.const_json_loader import const_json_loader
from .mainline_record import claimable_chapter_records
from .six_star import finish_six_star_stages
from .stage import (
    COMPLETE,
    _new_opening_stage_record,
    _record_story_extras_paid,
    _side_story_activity,
    _story_extras_paid,
    first_battle_rewards,
    unlock_opening_stages,
)


def complete_stages(player_data, stages, timestamp):
    """Give the (stage id, config) pairs three stars and their one-time rewards; a running event keeps its stages."""
    records = player_data["dungeon"]["stages"]
    for stage_id, config in stages:
        if _side_story_activity(stage_id, timestamp) is not None:
            continue
        if stage_id not in records:
            records[stage_id] = _new_opening_stage_record(stage_id)
        record = records[stage_id]
        rewards = []
        if not record["completeTimes"]:
            record["completeTimes"] = 1
            rewards += first_battle_rewards(config, "ONCE", None)
        if record["state"] < COMPLETE:
            record["state"] = COMPLETE
            rewards += first_battle_rewards(config, "COMPLETE", None)
        if config["extraInfo"] and not _story_extras_paid(player_data, stage_id):
            rewards += [reward for _, info in config["extraInfo"] for _, reward in info["rewards"] or ()]
            _record_story_extras_paid(player_data, stage_id, timestamp)
        keep_unique(player_data, rewards, timestamp)


def _mainline_stages(timestamp):
    """(stage id, config) of the released main story, supply and guide stages; ended event stages are left out."""
    zones = const_json_loader[ZONE_TABLE]
    stage_table = const_json_loader[STAGE_TABLE]
    windows = stage_table["stageValidInfo"]
    retro = const_json_loader[RETRO_TABLE]
    for stage_id, config in stage_table["stages"]:
        zone_id = config["zoneId"]
        if (
            zone_id not in zones["mainlineAdditionInfo"] and zone_id not in zones["weeklyAdditionInfo"]
            and config["stageType"] != "GUIDE"
        ):
            continue
        if stage_id in retro["stageList"]:
            # A chapter in the retro list stays playable there after its first window.
            retro_id = retro["zoneToRetro"][retro["stageList"][stage_id]["zoneId"]]
            if retro["retroActList"][retro_id]["startTime"] > timestamp:
                continue
        elif stage_id in windows:
            start, end = windows[stage_id]["startTs"], windows[stage_id]["endTs"]
            if timestamp < start or 0 <= end < timestamp:
                continue
        yield stage_id, config


def _complete_training(player_data, timestamp):
    training = const_json_loader[STORY_REVIEW_META_TABLE]["trainingCampData"]
    stages = player_data["trainingGround"]["stages"]
    for stage_id, stage in training["stageData"]:
        held = stages[stage_id].copy() if stage_id in stages else {"state": 0, "rts": -1}
        if stage["updateTs"] > timestamp or held["state"] >= COMPLETE:
            continue
        if held["rts"] <= 0:
            keep_unique(player_data, [training["consts"]["rewardItem"]], timestamp)
        stages[stage_id] = {
            "stageId": stage_id, "state": COMPLETE, "rts": held["rts"] if held["rts"] > 0 else timestamp,
        }


def _mainline(player_data, timestamp):
    stages = list(_mainline_stages(timestamp))
    claimable = claimable_chapter_records(player_data)
    complete_stages(player_data, stages, timestamp)
    finish_six_star_stages(
        player_data, [config for _, config in stages if config["difficulty"] == "SIX_STAR"], timestamp
    )
    _complete_training(player_data, timestamp)
    unlock_mainline_retro_blocks(player_data)
    for hook in content.REGISTRY.hooks("graduated"):
        hook(player_data, timestamp)
    claimed = player_data["mainline"]["record"]
    for stage_id, rewards in claimable_chapter_records(player_data).items():
        if stage_id not in claimable:
            keep_unique(player_data, [reward for _, reward in rewards], timestamp)
            claimed[stage_id] = 1
    unlock_opening_stages(player_data, advance_main_progress=False)
    # No next stage; a later chapter sets it again.
    if player_data["status"]["mainStageProgress"] is not None:
        player_data["status"]["mainStageProgress"] = None


def _enemy_handbook(player_data, timestamp):
    enemies = player_data["dexNav"]["enemy"]["enemies"]
    for enemy_id, enemy in const_json_loader[ENEMY_HANDBOOK_TABLE]["enemyData"]:
        if not enemy["hideInHandbook"] and (enemy_id not in enemies or enemies[enemy_id] <= 0):
            enemies[enemy_id] = 1


ENTRIES = (
    Graduation(
        id="mainline",
        name="主线与常驻关卡",
        note="含突袭、六星、资源和训练关卡，不含限时活动。",
        graduated=_mainline,
    ),
    Graduation(id="enemy_handbook", name="敌方图鉴", graduated=_enemy_handbook),
)
