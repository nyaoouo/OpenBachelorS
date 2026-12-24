from collections import defaultdict
from dataclasses import dataclass
from functools import cache

from ...const.filepath import ACTIVITY_TABLE, MEDAL_TABLE, RETRO_TABLE
from ...util.const_json_loader import ConstJson, const_json_loader


PERMANENT_TYPES = frozenset({"SIDESTORY", "BRANCHLINE"})


@dataclass(frozen=True)
class MedalSuite:
    group_id: str
    # None for the suite of an event without a permanent version
    retro_id: str | None
    activity_ids: frozenset[str]
    stage_ids: frozenset[str]
    medals: tuple[ConstJson, ...]
    totals_key: str


def group_medals(group, medals):
    """The rules of one medal group, each with its plating."""
    rules = []
    for _, medal_id in group["medalId"]:
        if medal_id not in medals:
            continue
        medal = medals[medal_id]
        rules.append(medal)
        advanced = medal["advancedMedal"]
        if advanced in medals and medals[advanced]["originMedal"] == medal_id:
            rules.append(medals[advanced])
    return tuple(rules)


def build_catalog(medal_table, retro_table, activity_table):
    activity_retro = defaultdict(set)
    for retro_id, retro in retro_table["retroActList"]:
        if retro["type"] not in PERMANENT_TYPES or retro["customActType"] == "TYPE_MAINSS":
            continue
        for _, activity_id in retro["linkedActId"] or ():
            activity_retro[activity_id].add(retro_id)

    group_activities = defaultdict(set)
    for activity_id, activity in activity_table["basicInfo"]:
        if activity["medalGroupId"]:
            group_activities[activity["medalGroupId"]].add(activity_id)

    retro_stages = defaultdict(set)
    for stage_id, stage in retro_table["stageList"]:
        zone_id = stage["zoneId"]
        if zone_id in retro_table["zoneToRetro"]:
            retro_stages[retro_table["zoneToRetro"][zone_id]].add(stage_id)

    medals = {row["medalId"]: row for _, row in medal_table["medalList"]}
    groups = medal_table["medalTypeData"]["activityMedal"]["groupData"]
    candidates = defaultdict(list)
    for _, group in groups:
        if group["groupType"] != "EPISODES_GROUP":
            continue
        group_id = group["groupId"]
        activity_ids = group_activities[group_id] | {value for _, value in group["linkedActIds"] or ()}
        retro_ids = {retro_id for activity_id in activity_ids for retro_id in activity_retro.get(activity_id, ())}
        if len(retro_ids) != 1:
            continue
        retro_id, = retro_ids
        candidates[retro_id].append(MedalSuite(
            group_id, retro_id, frozenset(activity_ids), frozenset(retro_stages[retro_id]), group_medals(group, medals),
            retro_id,
        ))

    # An ambiguous activity-to-chronicle mapping must never grant either suite's medals.
    return {retro_id: entries[0] for retro_id, entries in candidates.items() if len(entries) == 1}


@cache
def permanent_medal_catalog():
    return build_catalog(
        const_json_loader[MEDAL_TABLE], const_json_loader[RETRO_TABLE], const_json_loader[ACTIVITY_TABLE],
    )
