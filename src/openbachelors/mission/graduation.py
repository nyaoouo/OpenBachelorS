"""Tutorials and permanent missions at graduation."""
from .missions import MISSION_TABLE, OPENING_COUNTERS, mission_progress, regular_mission_value
from ..graduation import Graduation, keep_unique
from ..user.guide import skip_opening_guides
from ..util.const_json_loader import const_json_loader


# Daily, weekly and event missions come back by themselves; the newcomer days cannot be skipped.
KINDS = ("GUIDE", "MAIN", "SUB", "RETRO")


def _reached(row):
    return row["state"] == 3 or row["state"] == 2 and all(
        step["value"] >= step["target"] for _, step in row["progress"]
    )


def _missions(player_data, timestamp):
    # Goals met before the graduation are judged as a refresh does: the save holds only the next main mission.
    counters = player_data.extra_save.save_obj.get(OPENING_COUNTERS, {}).get("total", {})
    stages = {
        stage_id: {"state": stage["state"], "completeTimes": stage["completeTimes"]}
        for stage_id, stage in player_data["dungeon"]["stages"]
    }
    skip_opening_guides(player_data["status"])
    table = const_json_loader[MISSION_TABLE]
    missions = player_data["mission"]["missions"]
    group_states = player_data["mission"]["missionGroups"]
    for group_id, group in table["missionGroups"]:
        kind = group["type"]
        if kind not in KINDS:
            continue
        if kind not in missions:
            missions[kind] = {}
        bucket = missions[kind]
        ids = [mission_id for _, mission_id in group["missionIds"]]
        if not all(mission_id in bucket and bucket[mission_id]["state"] == 3 for mission_id in ids):
            keep_unique(player_data, [reward for _, reward in group["rewards"] or ()], timestamp)
        for mission_id in ids:
            if mission_id in bucket and _reached(bucket[mission_id]):
                continue
            rule = table["missions"][mission_id]
            target, value = regular_mission_value(player_data, rule, counters, stages)
            if value >= target:
                continue
            bucket[mission_id] = mission_progress(3, target, target)
            keep_unique(player_data, [reward for _, reward in rule["rewards"] or ()], timestamp)
        if kind in ("GUIDE", "SUB"):
            group_states[group_id] = int(all(
                mission_id in bucket and bucket[mission_id]["state"] == 3 for mission_id in ids
            ))


ENTRY = Graduation(
    id="mission",
    name="教程与任务",
    note="日常、周常、签到和活动任务不变。",
    graduated=_missions,
)
