import json
import logging
import re
from collections import defaultdict
from dataclasses import dataclass
from datetime import date
from functools import cache
from pathlib import Path

from ..const.filepath import ACTIVITY_TABLE, CHARACTER_TABLE, RETRO_TABLE, STAGE_TABLE, STORY_REVIEW_TABLE, ZONE_TABLE
from ..features.stage_cutoff.resolver import release_times, table_rows
from ..util.const_json_loader import const_json_loader
from ..util.faketime import faketime
from .professions import PROGRESSION, RATE_POINTS, is_collaboration_operator
from ..util.helper import get_char_num_id
from ..user.guide import STAGE_STATES
from ..side_story.local_reopen import local_reopen_ids
from ..side_story.records import RECORDS
from ..retro.unlock import MAINLINE_RETRO_TYPE
from ..side_story.reopen import history_available, live_reruns, mainline_event_stages, rerun_basic, side_story_basic


EPOCH_DAY = date(1970, 1, 1).toordinal()
RELEASE_DATA = "data/opening_stage_cutoff_releases.json"
STORY_ID = re.compile(r"(?:1stact|act\d+(?:side|mini|d\d+))")
PROGRESSION_SETTINGS_PATH = Path("admin_data/gacha_progression.json")
logger = logging.getLogger(__name__)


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
    # Chapters whose activity row does not give the day they opened.
    early = const_json_loader[RELEASE_DATA]["chapterReleases"]
    result = []
    for zone_id in order:
        bound = zones[zone_id]["bindMainlineZoneId"] or zone_id
        zone = additions[bound]
        activity = activities.get(activity_zones.get(bound), {})
        starts_at = activity.get("startTime")
        if bound in early:
            day = date.fromisoformat(early[bound]).toordinal()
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
    debuts = const_json_loader[RELEASE_DATA]["rerunDebuts"]
    return dict(by_day), {char_id: retro_ids[act] for char_id, act in debuts if act in retro_ids}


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
    for activity in available:
        if jumps := mainline_event_stages(activity):
            first_stages[activity] = jumps[0]
    reruns = set(local_reopen_ids(kind="rerun"))
    activities = table_rows(ACTIVITY_TABLE, "basicInfo")
    result = {}
    for activity, stage_id in first_stages.items():
        if activity in reruns:
            # An archived stage prefix can differ from both the original and the rerun activity ID.
            restoration = RECORDS.get(activity).restoration
            original = (restoration and restoration.stage_activity_id) or stage_id.partition("_")[0]
            if original in activities and not activities[original]["isReplicate"]:
                activity = original
        result[activity] = stage_id
    return result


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
    # Activities whose table row does not carry their real start.
    local_days = const_json_loader[RELEASE_DATA]["activityReleases"]
    for activity_id, stage_id in first_stages:
        day = date.fromisoformat(local_days[activity_id]).toordinal() if activity_id in local_days else None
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


def _operator_gates(stages):
    """(rank, char_id, kind, key) of every operator of the pool; kind "stage", "story" or "main" (key: release day)."""
    releases = release_times()
    activities, reruns = activity_debuts()
    first_stages = first_activity_stages()
    first_local_stages = first_local_activity_stages(stages)
    collaboration_stages = _local_collaboration_stages(tuple(first_local_stages.items()))
    mini_groups = mini_story_groups()
    for rank, tier in enumerate(PROGRESSION.roster(allowed_collaborations=collaboration_stages)):
        for char_id in tier:
            if char_id in collaboration_stages:
                yield rank, char_id, "stage", collaboration_stages[char_id]
                continue
            released = releases.get(char_id)
            day = _day(released) if released is not None else None
            events = activities.get(day, ())
            if len(events) > 1 and char_id not in reruns:
                continue
            activity_id, activity_retro = events[0] if events else (None, None)
            retro_id = reruns.get(char_id, activity_retro)
            if retro_id is not None:
                yield rank, char_id, "stage", first_stages.get(retro_id)
            elif activity_id in mini_groups:
                yield rank, char_id, "story", activity_id
            elif activity_id in first_local_stages:
                yield rank, char_id, "stage", first_local_stages[activity_id]
            else:
                yield rank, char_id, "main", day


def load_progression_off_rate() -> bool:
    """Whether the operators without rate-up of the other pools come from the list of 循迹寻访."""
    try:
        settings = json.loads(PROGRESSION_SETTINGS_PATH.read_bytes())
    except FileNotFoundError:
        return False
    except (OSError, ValueError) as error:
        logger.warning("Could not load the progression pool settings: %s", error)
        return False
    if isinstance(settings, dict) and isinstance(settings.get("enabled"), bool):
        return settings["enabled"]
    logger.warning("Progression pool settings must include a boolean enabled field")
    return False


def _before_cutoff(mainline, day):
    completed, cutoff = mainline
    return completed or (day is not None and cutoff is not None and day < cutoff)


def _opened(player, mainline, kind, key):
    if kind == "stage":
        return _passed(player["dungeon"]["stages"], key)
    if kind == "story":
        return _story_unlocked(_review_groups(player), key)
    return _before_cutoff(mainline, key)


def eligible_tiers(player):
    stages = player["dungeon"]["stages"]
    mainline = _mainline_gate(stages)
    result = [[] for _ in RATE_POINTS]
    for rank, char_id, kind, key in _operator_gates(stages):
        if _opened(player, mainline, kind, key):
            result[rank].append(char_id)
    return result


def _stage_titles(stages):
    """First stage id -> "code event name" of the permanent, reopenable, live and played events."""
    retros, retro_stages = table_rows(RETRO_TABLE, "retroActList"), table_rows(RETRO_TABLE, "stageList")
    titles = {
        stage_id: f'{retro_stages[stage_id]["code"]} {retros[retro_id]["name"]}'
        for retro_id, stage_id in first_activity_stages().items()
    }
    activities, stage_rows = table_rows(ACTIVITY_TABLE, "basicInfo"), table_rows(STAGE_TABLE, "stages")
    for activity_id, stage_id in first_local_activity_stages(stages).items():
        titles[stage_id] = f'{stage_rows[stage_id]["code"]} {activities[activity_id]["name"]}'
    return titles


def event_unlocks(player):
    """(kind, title, char_ids, opened) of each event and story set of the pool, oldest operators first."""
    stages = player["dungeon"]["stages"]
    mainline = _mainline_gate(stages)
    groups = defaultdict(list)
    for rank, char_id, kind, key in _operator_gates(stages):
        if kind != "main" and key is not None:
            groups[kind, key].append((rank, char_id))
    releases = release_times()
    story_groups = const_json_loader[STORY_REVIEW_TABLE]
    titles = _stage_titles(stages)
    ordered = sorted(groups.items(), key=lambda item: min(releases.get(char_id, 0) for _, char_id in item[1]))
    return [
        (
            kind, titles[key] if kind == "stage" else story_groups[key]["name"],
            [char_id for _, char_id in sorted(chars, key=lambda row: -row[0])], _opened(player, mainline, kind, key),
        )
        for (kind, key), chars in ordered
    ]


def next_chapter_unlock(player):
    """(locked main-story operators, stage code, those it adds) for the first chapter clear that adds any."""
    stages = player["dungeon"]["stages"]
    mainline = _mainline_gate(stages)
    locked = [
        (rank, char_id, day) for rank, char_id, kind, day in _operator_gates(stages)
        if kind == "main" and not _before_cutoff(mainline, day)
    ]
    passed = {
        stage_id: {"state": STAGE_STATES["PASS"]}
        for chapter in chapters() for stage_id in chapter.first_stages if _passed(stages, stage_id)
    }
    for chapter in chapters():
        stage_id = chapter.first_stages[0]
        after = _mainline_gate({**passed, stage_id: {"state": STAGE_STATES["PASS"]}})
        added = [(rank, char_id) for rank, char_id, day in locked if _before_cutoff(after, day)]
        if added:
            code = table_rows(STAGE_TABLE, "stages")[stage_id]["code"]
            return len(locked), code, [char_id for _, char_id in sorted(added, key=lambda row: -row[0])]
    return len(locked), None, []


@cache
def _unlock_stage_ids():
    main = (stage for chapter in chapters() for stage in chapter.first_stages)
    return frozenset(main).union(
        first_activity_stages().values(), _reopenable_first_stages().values(), _table_original_first_stages().values(),
    )


def _notice_snapshot(player, timestamp):
    from .schedule import is_schedulable, pool_live_window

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
    from ..mail.system_mail import append_opening_notice_mail

    definitions = const_json_loader[CHARACTER_TABLE]
    tiers = eligible_tiers(player)
    lines = []
    for rank in reversed(range(len(tiers))):
        names = [definitions[char_id]["name"] for char_id in tiers[rank] if char_id not in before]
        if names:
            lines.append(f"{rank + 1}★ " + "、".join(names))
    if lines:
        body = (
            "博士，您走过的地方，有人记住了罗德岛的名字。\n人事部刚刚送来新的名单，现在可以在「循迹寻访」里遇到这些干员了：\n\n"
            + "\n".join(lines) + "\n\n说不定，下一位来敲办公室门的就是其中哪一位呢。\n\n阿米娅"
        )
        append_opening_notice_mail(player, f"{PROGRESSION.title}｜新的同伴", body, timestamp)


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
