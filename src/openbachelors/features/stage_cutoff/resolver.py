import hashlib
import json
import re
from collections.abc import Mapping
from dataclasses import asdict, dataclass
from datetime import datetime, timedelta, timezone
from functools import lru_cache
from pathlib import Path
from types import MappingProxyType
from typing import Literal

from ...const.filepath import ACTIVITY_TABLE, CHARACTER_TABLE, RETRO_TABLE, STAGE_TABLE, ZONE_TABLE
from ...util.const_json_loader import const_json_loader
from ...util.opening_local_reopen import local_reopen_record
from ...util.opening_side_story import side_story_stage_activity
from ...util.resource_patch import ResourcePatchError
from ...util.stock_base import base_version

RELEASES_PATH = Path("data/opening_stage_cutoff_releases.json")
STAGES_PATH = Path("data/opening_stage_cutoff_stages.json")
UNREADABLE = "时代限制数据无法读取"
MAIN_ZONE_TYPES = ("MAINLINE", "MAINLINE_ACTIVITY")
NOT_OPERATOR = ("TOKEN", "TRAP")
ID = re.compile(r"[0-9A-Za-z_]+")
ANY_ID = re.compile(r".+", re.DOTALL)
EPOCH = datetime(1970, 1, 1)
EPOCH_UTC = datetime(1970, 1, 1, tzinfo=timezone.utc)
RULE_LINE = "<@lv.fs>时代限制：</>仅可使用 {} 前上线的干员"
NO_RETRO_LINK = "复刻表缺少对应的原活动"
NO_WINDOW = "缺少活动窗口或章节日期"
NO_ORIGINAL = "缺少原活动的结束时间"
BAD_ROW = "时间无法解析"
NOT_CANDIDATE = "关卡不在候选关卡中"
BAD_CHARACTER = "干员编号无效"


@dataclass(frozen=True)
class StageTarget:
    stage_id: str
    level_key: str
    kind: Literal["main", "permanent", "reopen"]
    cutoff: int
    source: str


@dataclass(frozen=True)
class Plan:
    stages: Mapping[str, StageTarget]
    levels: Mapping[str, int]
    excluded: Mapping[str, tuple[str, ...]]
    unresolved: Mapping[str, str]
    unknown_operators: tuple[str, ...]
    conflicts: Mapping[str, tuple[int, ...]]
    data_problems: Mapping[str, str]
    digest: str


@dataclass(frozen=True)
class _Data:
    releases: Mapping[str, int]
    chapters: Mapping[str, int]
    overrides: Mapping[str, int]
    problems: Mapping[str, str]


def level_key(level_id):
    return "gamedata/levels/" + level_id.lower()


def cutoff_text(cutoff):
    return (EPOCH + timedelta(seconds=cutoff + 1 + 8 * 3600)).strftime("%Y-%m-%d %H:%M")


def description_line(cutoff):
    return RULE_LINE.format(cutoff_text(cutoff))


def _signature(path):
    try:
        status = path.stat()
    except FileNotFoundError:
        return None
    except OSError:
        return (-1, -1)
    return (status.st_mtime_ns, status.st_size)


def _sections(path, *names):
    try:
        raw = path.read_bytes()
    except FileNotFoundError:
        return [{} for _ in names]
    except OSError as error:
        raise ResourcePatchError(UNREADABLE) from error
    try:
        data = json.loads(raw.decode("utf-8"))
    except ValueError as error:
        raise ResourcePatchError(UNREADABLE) from error
    if not isinstance(data, dict) or type(data.get("schema")) is not int or data["schema"] != 1:
        raise ResourcePatchError(UNREADABLE)
    rows = [data.get(name, {}) for name in names]
    if not all(isinstance(section, dict) for section in rows):
        raise ResourcePatchError(UNREADABLE)
    return rows


def _epoch(value):
    if type(value) is not str:
        raise ValueError(value)
    moment = datetime.fromisoformat(value)
    if moment.tzinfo is None:
        raise ValueError(value)
    return (moment - EPOCH_UTC) // timedelta(seconds=1)


def _times(section, prefix, problems, key_pattern=ID):
    times = {}
    for key, value in section.items():
        try:
            if not key or key_pattern.fullmatch(key) is None:
                raise ValueError(key)
            times[key] = _epoch(value)
        except (ValueError, OverflowError):
            problems[f"{prefix}/{key}"] = BAD_ROW
    return times


@lru_cache(maxsize=4)
def _data(releases_signature, stages_signature):
    problems = {}
    (operators,) = _sections(RELEASES_PATH, "operators")
    chapters, overrides = _sections(STAGES_PATH, "chapters", "overrides")
    return _Data(
        MappingProxyType(_times(operators, "releases", problems)),
        MappingProxyType(_times(chapters, "chapters", problems)),
        MappingProxyType(_times(overrides, "overrides", problems, ANY_ID)),
        MappingProxyType(problems),
    )


def _current_data():
    return _data(_signature(RELEASES_PATH), _signature(STAGES_PATH))


def _permits(releases, char_id, cutoff):
    if not isinstance(char_id, str) or type(cutoff) is not int:
        return True
    released = releases.get(char_id)
    return released is None or released <= cutoff


def allowed(char_id, cutoff):
    return _permits(_current_data().releases, char_id, cutoff)


def release_times():
    return _current_data().releases


def _table(path):
    if path not in const_json_loader:
        raise ResourcePatchError(f"缺少数据表 {path}")
    table = const_json_loader[path]
    if not table.loaded:
        table.load_json_obj()
    return table.json_obj


def _dict(value):
    return value if isinstance(value, dict) else {}


def table_rows(path, key):
    return _dict(_dict(_table(path)).get(key))


def _end_time(activities, activity_id, *, original):
    row = _dict(activities.get(activity_id)) if isinstance(activity_id, str) else {}
    end = row.get("endTime")
    if type(end) is not int or (original and row.get("isReplicate") is True):
        return None
    return end


def _retro_cutoff(retro_acts, zone_to_retro, activities, row):
    link = _dict(retro_acts.get(zone_to_retro.get(row.get("zoneId"))))
    linked = link.get("linkedActId")
    act = linked[0] if isinstance(linked, list) and linked else None
    end = _end_time(activities, act, original=False)
    if end is None or ID.fullmatch(act) is None:
        return None, NO_RETRO_LINK
    return (end, f"retro:{act}"), None


def _main_cutoff(stage_id, row, activities, activity_zones, chapters):
    prefix = stage_id.partition("_")[0]
    if row.get("stageType") == "ACTIVITY" and ID.fullmatch(prefix):
        if (end := _end_time(activities, prefix, original=True)) is not None:
            return (end, f"activity:{prefix}"), None
    zone_id = row.get("zoneId")
    act = activity_zones.get(zone_id)
    if (end := _end_time(activities, act, original=False)) is not None and ID.fullmatch(act):
        return (end, f"zone:{act}"), None
    if zone_id in chapters:
        return (chapters[zone_id], f"chapter:{zone_id}"), None
    return None, NO_WINDOW


def _reopen_cutoff(stage_id, reopen, activities, retro_acts):
    if (end := _end_time(activities, reopen, original=True)) is not None:
        return (end, f"reopen:{reopen}"), None
    for link in retro_acts.values():
        linked = _dict(link).get("linkedActId")
        if isinstance(linked, list) and reopen in linked:
            for act in linked:
                if (end := _end_time(activities, act, original=True)) is not None and ID.fullmatch(act):
                    return (end, f"reopen:{act}"), None
    prefix = stage_id.partition("_")[0]
    if (end := _end_time(activities, prefix, original=True)) is not None and ID.fullmatch(prefix):
        return (end, f"reopen:{prefix}"), None
    return None, NO_ORIGINAL


def _obtainable(problems):
    ids = []
    for char_id, row in _table(CHARACTER_TABLE).items():
        row = _dict(row)
        if row.get("isNotObtainable") or row.get("profession") in NOT_OPERATOR:
            continue
        if ID.fullmatch(char_id) is None:
            problems[f"characters/{char_id}"] = BAD_CHARACTER
            continue
        ids.append(char_id)
    return sorted(ids)


@lru_cache(maxsize=8)
def _build(base, releases_signature, stages_signature, reopen):
    data = _data(releases_signature, stages_signature)
    problems = dict(data.problems)
    stage_rows = table_rows(STAGE_TABLE, "stages")
    retro_rows = table_rows(RETRO_TABLE, "stageList")
    retro_acts = table_rows(RETRO_TABLE, "retroActList")
    zone_to_retro = table_rows(RETRO_TABLE, "zoneToRetro")
    activities = table_rows(ACTIVITY_TABLE, "basicInfo")
    activity_zones = table_rows(ACTIVITY_TABLE, "zoneToActivity")
    zones = table_rows(ZONE_TABLE, "zones")
    rows = {**retro_rows, **stage_rows}
    stages, unresolved, candidates = {}, {}, set()
    for stage_id in sorted(rows):
        row = _dict(rows[stage_id])
        level_id = row.get("levelId")
        if not isinstance(level_id, str) or not level_id or row.get("isStoryOnly") is not False:
            continue
        candidates.add(stage_id)
        if stage_id in retro_rows:
            kind, found = "permanent", _retro_cutoff(retro_acts, zone_to_retro, activities, _dict(retro_rows[stage_id]))
        elif _dict(zones.get(row.get("zoneId"))).get("type") in MAIN_ZONE_TYPES:
            kind, found = "main", _main_cutoff(stage_id, row, activities, activity_zones, data.chapters)
        elif reopen is not None and side_story_stage_activity(stage_id, 0) == reopen:
            kind, found = "reopen", _reopen_cutoff(stage_id, reopen, activities, retro_acts)
        else:
            continue
        derived, reason = found
        if stage_id in data.overrides:
            derived = (data.overrides[stage_id], f"override:{stage_id}")
        if derived is None:
            unresolved[stage_id] = reason
            continue
        stages[stage_id] = StageTarget(stage_id, level_key(level_id), kind, *derived)
    for stage_id in data.overrides:
        if stage_id not in candidates:
            problems[f"overrides/{stage_id}"] = NOT_CANDIDATE
    cutoffs = {}
    for target in stages.values():
        cutoffs.setdefault(target.level_key, set()).add(target.cutoff)
    levels = {key: max(values) for key, values in sorted(cutoffs.items())}
    conflicts = {key: tuple(sorted(values)) for key, values in sorted(cutoffs.items()) if len(values) > 1}
    obtainable = _obtainable(problems)
    excluded = {}
    for key, cutoff in levels.items():
        if banned := tuple(char_id for char_id in obtainable if not _permits(data.releases, char_id, cutoff)):
            excluded[key] = banned
    canonical = json.dumps(
        {"stages": {key: asdict(target) for key, target in stages.items()}, "excluded": excluded},
        sort_keys=True, separators=(",", ":"), ensure_ascii=False,
    )
    return Plan(
        MappingProxyType(stages), MappingProxyType(levels), MappingProxyType(excluded),
        MappingProxyType(unresolved), tuple(char_id for char_id in obtainable if char_id not in data.releases),
        MappingProxyType(conflicts), MappingProxyType(problems), hashlib.sha256(canonical.encode("utf-8")).hexdigest(),
    )


def build_plan(reopen_activity):
    reopen = reopen_activity if isinstance(reopen_activity, str) and local_reopen_record(reopen_activity) else None
    return _build(base_version(), _signature(RELEASES_PATH), _signature(STAGES_PATH), reopen)
