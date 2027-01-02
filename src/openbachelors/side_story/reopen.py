import json
import logging
import re
from collections.abc import Mapping
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
from threading import RLock

from ..const.filepath import ACTIVITY_TABLE, STAGE_TABLE
from ..resource import runtime_assets
from ..util.const_json_loader import ConstJson, const_json_loader
from ..gacha.schedule import base_version, write_atomic
from .local_reopen import (
    ACTIVITY_ID, HUNTING_ACTIVITY_TYPE, RERUN_TYPE, local_reopen_ids, local_reopen_record,
)
from .records import RECORDS
from ..resource.state import active_resources
from ..resource.stock_base import log_off, log_unsupported


ACTIVITY_TYPE = "TYPE_ACT9D0"
MINI_STORY_TYPE = "MINISTORY"
MAINLINE_TYPE = "TYPE_MAINSS"  # chapters run through the main-story code
DEFAULT_BATTLE_END = 4_102_415_999  # 2099-12-31 23:59:59 UTC+8
ACTIVITY_TYPES = {activity_id: local_reopen_record(activity_id).type for activity_id in local_reopen_ids(kind="story")}
SETTINGS_PATH = Path("admin_data/side_story_reopen.json")
HISTORY_UNAVAILABLE = "历史活动资源尚未适配当前资源基线。"
REOPEN_DISPLACED = "关卡已移交复刻活动 {}，暂停重开原活动。"
DIRECTORY_NAME = re.compile(r"[A-Za-z0-9._-]+")
_lock = RLock()
_unreadable = (None, None)
logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class ReopenWindow:
    battle_end: int
    reward_end: int
    activity_id: str = ACTIVITY_ID


def stage_ends_with_event(stage_end, battle_end):
    # Some stage rows use :00 for the event's final minute while the event uses :59.
    return stage_end // 60 == battle_end // 60


def mainline_event_stages(activity_id):
    """The early story pages add individual stage buttons to permanent chapters."""
    record = RECORDS.get(activity_id)
    return record.mainline_stages if record else ()


def side_story_basic(activity_id):
    record = local_reopen_record(activity_id)
    if record is None:
        return None
    if record.kind == "rerun":
        return rerun_basic(activity_id)
    activities = const_json_loader[ACTIVITY_TABLE]["basicInfo"]
    if activity_id in activities:
        activity = activities[activity_id]
        if activity["type"] == record.type and activity["hasStage"] == (record.kind != "page") and json_field(activity, "isReplicate") is not True:
            return activity


def json_field(node, key):
    return node[key] if isinstance(node, ConstJson) and node.is_dict and key in node else None


def rerun_basic(activity_id):
    """The basicInfo row of a SideStory the activity table alone can run, original or rerun, else None."""
    if type(activity_id) is not str:
        return None
    table = const_json_loader[ACTIVITY_TABLE]
    row = json_field(table["basicInfo"], activity_id)
    record = local_reopen_record(activity_id)
    activity_type = record.type if record is not None and record.kind == "rerun" else RERUN_TYPE
    if (
        json_field(row, "type") != activity_type
        or json_field(row, "hasStage") is not True
        or activity_id not in _stage_owners()
    ):
        return None
    start, end, reward_end = (json_field(row, key) for key in ("startTime", "endTime", "rewardEndTime"))
    if not all(type(value) is int for value in (start, end, reward_end)) or not 0 <= start <= end <= reward_end:
        return None
    config = json_field(json_field(table["activity"], activity_type), activity_id)
    if activity_type == HUNTING_ACTIVITY_TYPE:
        return row if json_field(config, "meldingDict") else None
    if activity_type != RERUN_TYPE:
        return row if config is not None else None
    token = json_field(config, "tokenItemId")
    return row if isinstance(token, str) and token else None


def official_row(activity_id):
    """The table row of an event its own official window can run: a table SideStory or a recorded event with stages."""
    if (row := rerun_basic(activity_id)) is not None:
        return row
    record = local_reopen_record(activity_id)
    if record is None or record.kind != "story" or (row := side_story_basic(activity_id)) is None:
        return None
    if activity_id in _stage_owners() or RECORDS.get(activity_id).level_tables:
        config = json_field(json_field(const_json_loader[ACTIVITY_TABLE]["activity"], record.type), activity_id)
        return row if config is not None else None


_owner_cache = (None, None, frozenset(), {})


def _stage_owners():
    """Activities that own a stage; an original whose rerun took its stages is not among them."""
    global _owner_cache
    activity, stage_table = const_json_loader[ACTIVITY_TABLE], const_json_loader[STAGE_TABLE]
    if "zoneToActivity" not in activity:
        return frozenset()
    if _owner_cache[0] is not activity.json_obj or _owner_cache[1] is not stage_table.json_obj:
        zones = dict(activity["zoneToActivity"])
        owners = {key for key in ACTIVITY_TYPES if any(stage in stage_table["stages"] for stage in mainline_event_stages(key))}
        successors = {}
        for stage_id, row in stage_table["stages"]:
            owner = zones.get(row["zoneId"])
            if owner is None:
                continue
            owners.add(owner)
            original = stage_id.partition("_")[0]
            if original in ACTIVITY_TYPES and original != owner:
                if json_field(activity["basicInfo"][owner], "isReplicate"):
                    successors[original] = owner
        _owner_cache = (activity.json_obj, stage_table.json_obj, frozenset(owners), successors)
    return _owner_cache[2]


def reopen_successor(activity_id):
    """A rerun holding the original's stage ids after the original lost its last stage."""
    if activity_id in ACTIVITY_TYPES and activity_id not in _stage_owners():
        return _owner_cache[3].get(activity_id)


def unsupported_events(timestamp):
    """Live table activities with stages that an opening save cannot play, for the overview."""
    return tuple(sorted(
        activity_id for activity_id, row in const_json_loader[ACTIVITY_TABLE]["basicInfo"]
        if json_field(row, "hasStage") is True and row["startTime"] <= timestamp <= row["rewardEndTime"]
        and row["type"] != MAINLINE_TYPE and official_row(activity_id) is None
    ))


def live_reruns(timestamp):
    """Events inside their own official window: table SideStories and recorded events with stages."""
    if type(timestamp) is not int:
        raise ValueError("The side-story timestamp must be an integer")
    return tuple(sorted(
        activity_id for activity_id, _ in const_json_loader[ACTIVITY_TABLE]["basicInfo"]
        if (row := official_row(activity_id)) is not None and row["startTime"] <= timestamp <= row["rewardEndTime"]
    ))


def build_reopen_window(battle_end, activity_id=ACTIVITY_ID):
    if successor := reopen_successor(activity_id):
        raise ValueError(REOPEN_DISPLACED.format(successor))
    basic = side_story_basic(activity_id)
    if basic is None:
        raise ValueError("当前数据缺少所选活动的活动窗口。")
    start, end, reward_end = basic["startTime"], basic["endTime"], basic["rewardEndTime"]
    if not all(type(value) is int for value in (start, end, reward_end)) or not 0 <= start <= end <= reward_end:
        raise ValueError("当前数据的活动窗口无效。")
    tail = reward_end - end
    if type(battle_end) is not int or not end < battle_end <= (1 << 63) - 1 - tail:
        raise ValueError("重开结束时间须晚于活动原结束时间。")
    return ReopenWindow(battle_end, battle_end + tail, activity_id)


@lru_cache(maxsize=2)
def _catalog_entries(path, modified, size):
    """(schema, baseline resVersion or None, activities object) of the catalog, or (None, None, {}) when unreadable."""
    try:
        catalog = json.loads(path.read_bytes())
        schema, activities = catalog["schema"], catalog["activities"]
        if not isinstance(activities, dict):
            raise TypeError("activities is not an object")
        return schema, catalog["baseline"]["resVersion"] if schema == 1 else None, activities
    except (OSError, KeyError, TypeError, ValueError) as error:
        logger.warning("Could not read the side-story resource catalog %s: %r", path, error)
        return None, None, {}


def _delta_listed(root, activity_id, activities):
    entry = activities.get(activity_id)
    if not isinstance(entry, dict):
        return False
    directory, delta = entry.get("directory"), entry.get("delta")
    return (
        isinstance(directory, str) and DIRECTORY_NAME.fullmatch(directory) is not None and directory not in (".", "..")
        and delta == f"{directory}/delta.json" and (root / directory / "delta.json").is_file()
    )


def history_available(activity_id) -> bool:
    record = local_reopen_record(activity_id)
    if record is None:
        return False
    if record.resources == "base":
        return True
    root = runtime_assets.SIDE_STORY_RESOURCES.absolute()
    path = root / "catalog.json"
    try:
        signature = path.stat()
    except OSError as error:
        logger.warning("Could not read the side-story resource catalog %s: %r", path, error)
        return False
    schema, version, activities = _catalog_entries(path, signature.st_mtime_ns, signature.st_size)
    if schema == 2:
        return _delta_listed(root, activity_id, activities)
    return schema == 1 and version == base_version() and activity_id in activities


def _read_settings():
    try:
        data = json.loads(SETTINGS_PATH.read_bytes())
    except FileNotFoundError:
        return {}
    except (UnicodeDecodeError, json.JSONDecodeError) as error:
        logger.warning("Could not read the side-story reopening setting: %s", error)
        return {}
    return data if isinstance(data, dict) else {}


def _configured_activity(data):
    if data.get("battleEndTime") is not None:
        activity_id = data.get("activityId", ACTIVITY_ID)
        if isinstance(activity_id, str):
            return activity_id


def _configured_window(data):
    activity_id = _configured_activity(data)
    if activity_id is None:
        return None
    try:
        return build_reopen_window(data["battleEndTime"], activity_id)
    except ValueError:
        return None


def effective_reopen_id(settings):
    """The saved choice can outlive the resources that let the current publication serve it."""
    choice = settings.get("sideStoryReopen") if isinstance(settings, Mapping) else None
    activity = choice.get("activityId") if isinstance(choice, Mapping) else None
    if isinstance(activity, str) and not settings.get("sideStoryReopenReason") and not reopen_successor(activity):
        return activity


def configured_reopen():
    if active := active_resources():
        if effective_reopen_id(active.settings):
            return _configured_window(active.settings["sideStoryReopen"])
        return None
    return _configured_window(_read_settings())


def _published_version(data, window):
    published = data.get("published")
    if window is None or not isinstance(published, dict):
        return None
    if (
        published.get("battleEndTime") == window.battle_end
        and published.get("rewardEndTime") == window.reward_end
        and published.get("baseResVersion") == base_version()
    ):
        version = published.get("resVersion")
        if isinstance(version, str) and version:
            from .assets import reopen_publication_ready

            if reopen_publication_ready(version, window):
                return version


def active_reopen():
    if active_resources() is not None:
        return configured_reopen()
    settings = _read_settings()
    window = _configured_window(settings)
    return window if _published_version(settings, window) is not None else None


def active_reopen_version():
    if active := active_resources():
        return active.version if configured_reopen() is not None else None
    settings = _read_settings()
    return _published_version(settings, _configured_window(settings))


def _display_name(activity_id, name):
    """The name in the table, told apart from the original event and from other editions of the same name."""
    if label := RECORDS.get(activity_id).display_name:
        return label
    if local_reopen_record(activity_id).kind == "rerun" and not name.endswith("复刻"):
        return f"{name}·复刻"
    editions = [key for key in reversed(local_reopen_ids()) if (row := side_story_basic(key)) and row["name"] == name]
    return f"{name} #{editions.index(activity_id) + 1:02}" if len(editions) > 1 else name


def _reopen_problem(activity_id, basic):
    if successor := reopen_successor(activity_id):
        return REOPEN_DISPLACED.format(successor)
    table = const_json_loader[ACTIVITY_TABLE]
    if activity_id not in table["basicInfo"]:
        return "活动表缺少基础记录。"
    record = RECORDS.get(activity_id)
    if record.reopen.kind != "page":
        if not record.level_tables and activity_id not in _stage_owners():
            return "当前没有归属此活动的关卡。"
        if json_field(json_field(table["activity"], record.reopen.type), activity_id) is None:
            return f"活动表缺少 {record.reopen.type} 的玩法配置。"
    if basic is None:
        return f"活动窗口、类型或 {record.reopen.type} 配置不完整。"
    if not history_available(activity_id):
        return "历史活动资源目录缺少本期记录或增量文件。"
    if record.reopen.kind == "page":
        from ..activities import ACTIVITIES

        entry = record.restoration.entry_activity_id if record.restoration else None
        if entry:
            home = json_field(json_field(table, "homeActConfig"), entry)
            if entry not in table["basicInfo"] or not json_field(home, "showTopBarMenu"):
                return f"合集 {entry} 缺少可用的主页入口。"
        handler = ACTIVITIES.get(record.reopen.type)
        if handler is None or not handler.supported(activity_id):
            return f"{record.reopen.type} 缺少可用的页面配置或奖励。"


def reopen_settings(*, issues=None):
    active = active_resources()
    settings = (active.settings["sideStoryReopen"] or {}) if active else _read_settings()
    blocked = active.settings.get("sideStoryReopenReason") if active else None
    window = configured_reopen() if active else _configured_window(settings)
    version = active_reopen_version() if active else _published_version(settings, window)
    reason = None
    if settings.get("battleEndTime") is not None:
        if successor := reopen_successor(_configured_activity(settings)):
            reason = REOPEN_DISPLACED.format(successor)
        elif blocked:
            reason = blocked
        elif window is None:
            reason = "当前活动数据无法使用保存的重开时间。"
        else:
            from .assets import reopen_publication_problem

            reason = reopen_publication_problem(window)
            if reason is None and version is None:
                reason = "当前资源版本没有经验证的重开发布。"
    activities = []
    for activity_id in local_reopen_ids():
        basic = side_story_basic(activity_id)
        if problem := _reopen_problem(activity_id, basic):
            item = f"activity-reopen:{activity_id}"
            log_off(item, problem)
            if activity_id == _configured_activity(settings):
                reason = blocked or problem
            elif issues is not None:
                issues.append({"id": item, "state": "off", "reason": problem})
            continue
        if blocked and activity_id == _configured_activity(settings):
            continue
        activities.append({
            "id": activity_id,
            "name": _display_name(activity_id, basic["name"]),
            "originalBattleEndTime": basic["endTime"],
            "rewardDuration": basic["rewardEndTime"] - basic["endTime"],
            "bundledBattleEndTime": None,
        })
    return {
        "activities": activities,
        "configuredActivityId": _configured_activity(settings),
        "activeActivityId": window.activity_id if version else None,
        "configuredBattleEndTime": settings.get("battleEndTime"),
        "battleEndTime": window.battle_end if version else None,
        "rewardEndTime": window.reward_end if version else None,
        "resVersion": version,
        "unavailableReason": reason,
    }


def _save_publication(window, res_version):
    state = {"battleEndTime": window.battle_end if window else None}
    if window is not None:
        if window.activity_id != ACTIVITY_ID:
            state["activityId"] = window.activity_id
        state["published"] = {
            "battleEndTime": window.battle_end, "rewardEndTime": window.reward_end,
            "baseResVersion": base_version(), "resVersion": res_version,
        }
    write_atomic(SETTINGS_PATH, json.dumps(state).encode())


def apply_reopen_setting(window, res_version):
    with _lock:
        if window is not None or SETTINGS_PATH.exists():
            _save_publication(window, res_version)


def record_reopen_publication(window, res_version):
    with _lock:
        settings = _read_settings()
        if window is not None and _configured_window(settings) == window:
            if _published_version(settings, window) != res_version:
                _save_publication(window, res_version)


def current_events():
    """The EventSet served now; an unreadable record of woken events counts as none woken."""
    global _unreadable
    # Lazy: event_set builds on this module.
    from .event_set import EventSet, active_events

    active = active_resources()
    # Reading a broken record again costs the whole list, so its stand-in is kept per publication.
    if active is not None and active.revision == _unreadable[0]:
        return _unreadable[1]
    try:
        return active_events()
    except ValueError:
        logger.exception("Could not read the events of this publication; none counts as woken")
        log_unsupported("activity-events", "已唤醒活动的记录无法读取，本次按未唤醒处理。")
        listed = tuple(active.settings.get("listedEvents", ()))
        window = configured_reopen()
        events = EventSet(listed, {window.activity_id: window} if window and window.activity_id in listed else {}, ())
        _unreadable = (active.revision, events)
        return events


def _sale_end(windows, start, end):
    for activity_id, window in windows.items():
        basic = side_story_basic(activity_id)
        if basic is not None and (start, end) == (basic["startTime"], basic["endTime"]):
            return window.battle_end
    return end


def reopened_battle_end(start, end):
    """The battle end of an open event for a sale that runs over that event's own table window, else `end`."""
    # Without the resource manager the publication check stats every published file, so it runs only for a matching row.
    if active_resources() is None:
        window = configured_reopen()
        if window is None or _sale_end({window.activity_id: window}, start, end) == end:
            return end
    return _sale_end(current_events().open, start, end)
