"""ZoneRecordMissionData 章节记录: what a clear has to do before a chapter record can be claimed."""
import re

from ..const.filepath import ZONE_TABLE
from ..content.base import Content
from ..push_message import message, push
from ..quest.stage import COMPLETE, has_cleared_opening_stage
from ..resource.stock_base import log_unsupported
from ..util.const_json_loader import const_json_loader
from .battle_facts import Battle, exits


# The one condition form the table uses: a three-star clear in which the named enemies reach an exit N times.
_EXIT_MISSION = re.compile(
    r"以3评价通关关卡[\w-]+，且reachExit事件的([a-z0-9_;]+)事件id组\(;区分\)数量发生至少(\d+)次"
)


def record_zone_record_mission(player_data, attempt: dict, summary: dict, response: dict, first_complete: bool) -> None:
    if attempt["practice"] or attempt["completeState"] != COMPLETE:
        return
    stage_id = attempt["stageId"]
    missions = const_json_loader[ZONE_TABLE]["zoneMetaData"]["ZoneRecordMissionData"]
    if stage_id not in missions:
        return
    description = missions[stage_id]["templateDesc"]
    match = _EXIT_MISSION.fullmatch(description)
    if match is None:
        log_unsupported(f"zone_record_mission:{stage_id}", f"章节记录条件无法识别，该记录不可领取：{description}")
        return
    battle, target = Battle(player_data, attempt, summary), int(match[2])
    if sum(exits(battle, enemy_id) for enemy_id in match[1].split(";")) < target:
        return
    if _complete(player_data, stage_id, target):
        # The client's push name, its own spelling.
        push(response, message("additionalMissionComplate", {"stageId": stage_id}))


def _complete(player_data, stage_id, target):
    mainline = player_data["mainline"]
    if "additionalMission" not in mainline:
        mainline["additionalMission"] = {}
    if stage_id in mainline["additionalMission"] and mainline["additionalMission"][stage_id]["state"] > 0:
        return False
    mainline["additionalMission"][stage_id] = {"state": 1, "process": {"target": target, "value": target}}
    return True


def graduate_zone_record_missions(player_data, timestamp: int) -> None:
    for stage_id, mission in const_json_loader[ZONE_TABLE]["zoneMetaData"]["ZoneRecordMissionData"]:
        match = _EXIT_MISSION.fullmatch(mission["templateDesc"])
        if match and has_cleared_opening_stage(player_data, stage_id, COMPLETE):
            _complete(player_data, stage_id, int(match[2]))


ENTRY = Content(
    id="zone_record_mission",
    battle_counted=record_zone_record_mission,
    graduated=graduate_zone_record_missions,
)
