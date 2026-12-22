import re
from collections import defaultdict
from dataclasses import dataclass
from datetime import date
from functools import cache

from ..const.filepath import ACTIVITY_TABLE, CHARACTER_TABLE, RETRO_TABLE, STAGE_TABLE, STORY_REVIEW_TABLE, ZONE_TABLE
from ..features.stage_cutoff.resolver import release_times, table_rows
from .const_json_loader import const_json_loader
from .faketime import faketime
from .gacha_professions import PROGRESSION, RATE_POINTS, is_collaboration_operator
from .helper import get_char_num_id
from .opening_guide import STAGE_STATES
from .opening_local_reopen import local_reopen_ids
from .opening_retro import MAINLINE_RETRO_TYPE
from .opening_side_story_reopen import history_available, live_reruns, rerun_basic, side_story_basic


EPOCH_DAY = date(1970, 1, 1).toordinal()
# Chapter release days from the notices cited in opening_stage_cutoff_stages provenance.
EARLY_RELEASES = dict(zip(
    (f"main_{i}" for i in range(14)),
    ("2019-04-30",) * 5 + (
        "2019-07-09", "2019-12-24", "2020-05-01", "2020-11-01", "2021-09-17",
        "2022-04-14", "2022-10-11", "2023-04-06", "2023-10-08",
    ),
))
STORY_ID = re.compile(r"(?:1stact|act\d+(?:side|mini|d\d+))")
RERUN_DEBUTS = dict.fromkeys(("char_218_cuttle", "char_272_strong", "char_293_thorns"), "act11d7")
# The original Originium Dust row has a placeholder start date in the current activity table.
LOCAL_COLLABORATION_RELEASE_DAYS = {"act17d0": date(2021, 3, 9).toordinal()}


@dataclass(frozen=True)
class Chapter:
    first_stages: tuple[str, ...]
    release_day: int | None


def _day(timestamp):
    return (timestamp + 8 * 3600) // 86400 + EPOCH_DAY


def _passed(stages, stage_id):
    return stage_id is not None and stage_id in stages and stages[stage_id]["state"] >= STAGE_STATES["PASS"]


@cache
def chapters():
    zones = table_rows(ZONE_TABLE, "zones")
    additions = table_rows(ZONE_TABLE, "mainlineAdditionInfo")
    activities = table_rows(ACTIVITY_TABLE, "basicInfo")
    activity_zones = table_rows(ACTIVITY_TABLE, "zoneToActivity")
    stages = table_rows(STAGE_TABLE, "stages")
    order = const_json_loader[ZONE_TABLE]["mainlineZoneIdList"].copy()
    result = []
    for zone_id in order:
        bound = zones[zone_id]["bindMainlineZoneId"] or zone_id
        zone = additions[bound]
        activity = activities.get(activity_zones.get(bound), {})
        starts_at = activity.get("startTime")
        if bound in EARLY_RELEASES:
            day = date.fromisoformat(EARLY_RELEASES[bound]).toordinal()
        else:
            day = _day(starts_at) if starts_at is not None else None
        first = stages[zone["startStageId"]]["code"]
        if first.startswith("TR-"):
            first = next(row["code"] for row in stages.values()
                         if row["zoneId"] == bound and re.fullmatch(r"\d+-1", row["code"]))
        stage_ids = tuple(stage_id for stage_id, row in stages.items()
                          if row["zoneId"] == bound and row["code"] == first and row["stageType"] == "MAIN")
        result.append(Chapter(stage_ids, day))
    return tuple(result)


@cache
def mini_story_groups():
    return frozenset(group_id for group_id, group in const_json_loader[STORY_REVIEW_TABLE]
                     if group["entryType"] == "MINI_ACTIVITY" and group["actType"] == "MINI_STORY")


def _review_groups(player):
    return player["storyreview"]["groups"] if "storyreview" in player else {}


def _story_unlocked(groups, group_id):
    return group_id in groups and any(story["uts"] > 0 for story in groups[group_id]["stories"].copy())


@cache
def activity_debuts():
    acts = table_rows(ACTIVITY_TABLE, "basicInfo")
    retro_ids = {
        activity: retro_id
        for retro_id, row in table_rows(RETRO_TABLE, "retroActList").items()
        if row["customActType"] != MAINLINE_RETRO_TYPE
        for activity in row["linkedActId"] or ()
    }
    by_day = defaultdict(list)
    for activity, row in acts.items():
        if row["isReplicate"]:
            continue
        if activity in retro_ids or activity in mini_story_groups() or (
            row["hasStage"] and STORY_ID.fullmatch(activity) and row["type"] != "DEFAULT"
            and (activity.endswith("side") or row["displayType"] in ("SIDESTORY", "BRANCHLINE", "MINISTORY"))
        ):
            by_day[_day(row["startTime"])].append((activity, retro_ids.get(activity)))
    return dict(by_day), {char_id: retro_ids[act] for char_id, act in RERUN_DEBUTS.items() if act in retro_ids}


def _first_battle_stages(stages, zone_activities):
    zones = table_rows(ZONE_TABLE, "zones")
    first_stages = {}
    for stage_id, row in stages.items():
        zone = row["zoneId"]
        if (
            zone in zone_activities and zone in zones and zones[zone]["zoneIndex"] == 0 and row["stageType"] == "ACTIVITY"
            and row["difficulty"] == "NORMAL" and not row["isStoryOnly"] and "-TR-" not in row["code"]
        ):
            first_stages.setdefault(zone_activities[zone], stage_id)
    return first_stages


@cache
def first_activity_stages():
    return _first_battle_stages(table_rows(RETRO_TABLE, "stageList"), table_rows(RETRO_TABLE, "zoneToRetro"))


@cache
def _reopenable_first_stages():
    available = {
        activity_id
        for activity_id in local_reopen_ids()
        if side_story_basic(activity_id) is not None and history_available(activity_id)
    }
    zone_activities = {
        zone: activity for zone, activity in table_rows(ACTIVITY_TABLE, "zoneToActivity").items()
        if activity in available
    }
    first_stages = _first_battle_stages(table_rows(STAGE_TABLE, "stages"), zone_activities)
    reruns = set(local_reopen_ids(kind="rerun"))
    # Rerun zones can have new activity IDs while their stage IDs retain the original event prefix.
    return {
        (stage_id.partition("_")[0] if activity in reruns else activity): stage_id
        for activity, stage_id in first_stages.items()
    }


@cache
def _table_original_first_stages():
    activities = table_rows(ACTIVITY_TABLE, "basicInfo")
    originals = {
        zone: activity for zone, activity in table_rows(ACTIVITY_TABLE, "zoneToActivity").items()
        if rerun_basic(activity) is not None and not activities[activity].get("isReplicate")
    }
    return _first_battle_stages(table_rows(STAGE_TABLE, "stages"), originals)


def first_local_activity_stages(stages):
    """Reopenable events, live table originals, and originals whose first stage `stages` already passed."""
    live = frozenset(live_reruns(int(faketime())))
    played = {
        activity_id: stage_id for activity_id, stage_id in _table_original_first_stages().items()
        if activity_id in live or _passed(stages, stage_id)
    }
    return {**played, **_reopenable_first_stages()}


@cache
def _local_collaboration_stages(first_stages):
    activities = table_rows(ACTIVITY_TABLE, "basicInfo")
    stages_by_day = defaultdict(list)
    for activity_id, stage_id in first_stages:
        day = LOCAL_COLLABORATION_RELEASE_DAYS.get(activity_id)
        if day is None and activity_id in activities:
            day = _day(activities[activity_id]["startTime"])
        if day is not None:
            stages_by_day[day].append(stage_id)
    releases = release_times()
    result = {}
    for char_id, row in const_json_loader[CHARACTER_TABLE]:
        if char_id in releases and is_collaboration_operator(row):
            stages = stages_by_day.get(_day(releases[char_id]), ())
            if len(stages) == 1:
                result[char_id] = stages[0]
    return result


def _mainline_gate(stages):
    milestones = chapters()
    if not milestones:
        return False, None
    latest = max((i for i, chapter in enumerate(milestones)
                  if any(_passed(stages, stage_id) for stage_id in chapter.first_stages)), default=0)
    if latest == len(milestones) - 1:
        return True, None
    current_day = milestones[latest].release_day
    for chapter in milestones[latest + 1:]:
        if chapter.release_day != current_day or chapter.release_day is None:
            return False, chapter.release_day
    return False, None


def eligible_tiers(player):
    stages = player["dungeon"]["stages"]
    completed, cutoff = _mainline_gate(stages)
    releases = release_times()
    activities, reruns = activity_debuts()
    first_stages = first_activity_stages()
    first_local_stages = first_local_activity_stages(stages)
    collaboration_stages = _local_collaboration_stages(tuple(first_local_stages.items()))
    mini_groups = mini_story_groups()
    review = _review_groups(player)
    unlocked_stories = {group_id for group_id in mini_groups if _story_unlocked(review, group_id)}
    result = [[] for _ in RATE_POINTS]
    for rank, tier in enumerate(PROGRESSION.roster(allowed_collaborations=collaboration_stages)):
        for char_id in tier:
            if char_id in collaboration_stages:
                if _passed(stages, collaboration_stages[char_id]):
                    result[rank].append(char_id)
                continue
            released = releases.get(char_id)
            day = _day(released) if released is not None else None
            events = activities.get(day, ())
            if len(events) > 1 and char_id not in reruns:
                continue
            activity_id, activity_retro = events[0] if events else (None, None)
            retro_id = reruns.get(char_id, activity_retro)
            if retro_id is not None:
                if _passed(stages, first_stages.get(retro_id)):
                    result[rank].append(char_id)
            elif activity_id in mini_groups:
                if activity_id in unlocked_stories:
                    result[rank].append(char_id)
            elif activity_id in first_local_stages:
                if _passed(stages, first_local_stages[activity_id]):
                    result[rank].append(char_id)
            elif completed or (day is not None and cutoff is not None and day < cutoff):
                result[rank].append(char_id)
    return result


@cache
def _unlock_stage_ids():
    main = (stage for chapter in chapters() for stage in chapter.first_stages)
    return frozenset(main).union(
        first_activity_stages().values(), _reopenable_first_stages().values(), _table_original_first_stages().values(),
    )


def _notice_snapshot(player, timestamp):
    from .gacha_schedule import is_schedulable, pool_live_window

    if not is_schedulable(PROGRESSION.id) or pool_live_window(PROGRESSION.schedule_row(), timestamp) is None:
        return None
    return frozenset(char_id for tier in eligible_tiers(player) for char_id in tier)


def snapshot_before_clear(player, timestamp, *stage_ids):
    stages = player["dungeon"]["stages"]
    if any(stage_id in _unlock_stage_ids() and not _passed(stages, stage_id) for stage_id in stage_ids):
        return _notice_snapshot(player, timestamp)


def snapshot_before_story_unlock(player, timestamp, group_id):
    if group_id in mini_story_groups() and not _story_unlocked(_review_groups(player), group_id):
        return _notice_snapshot(player, timestamp)


def notify_newly_eligible(player, before, timestamp):
    if before is None:
        return
    from .opening_system_mail import append_opening_notice_mail

    definitions = const_json_loader[CHARACTER_TABLE]
    tiers = eligible_tiers(player)
    lines = []
    for rank in reversed(range(len(tiers))):
        names = [definitions[char_id]["name"] for char_id in tiers[rank] if char_id not in before]
        if names:
            lines.append(f"{rank + 1}★ " + "、".join(names))
    if lines:
        body = "以下干员现已加入「循迹寻访」。\n\n" + "\n".join(lines)
        append_opening_notice_mail(player, f"{PROGRESSION.title}｜新干员已入池", body, timestamp)


def priority_candidates(player, candidates):
    chars, inventory = player["troop"]["chars"], player["inventory"]
    definitions = const_json_loader[CHARACTER_TABLE]
    unowned, needs_potential = [], []
    for char_id in candidates:
        inst = str(get_char_num_id(char_id))
        if inst not in chars:
            unowned.append(char_id)
            continue
        row = definitions[char_id]
        tokens = {row["potentialItemId"], row["classicPotentialItemId"]} - {None, ""}
        held = sum(inventory[token] for token in tokens if token in inventory)
        # Draws award tokens without applying them. Count them towards completion during a ten-pull.
        if chars[inst]["potentialRank"] + held < row["maxPotentialLevel"] and row["potentialItemId"]:
            needs_potential.append(char_id)
    return unowned or needs_potential or candidates
