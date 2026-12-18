import json
from dataclasses import dataclass

from ..const.filepath import ACTIVITY_TABLE
from .const_json_loader import ConstJson, const_json_loader
from .stock_base import log_off


ACTIVITY_ID = "act56side"
RERUN_TYPE = "TYPE_ACT9D0"
HUNTING_ACTIVITY_TYPE = "TYPE_ACT24SIDE"
LOCAL_REOPEN_PATH = "data/opening_local_reopen.json"
KINDS = ("story", "rerun")
RESOURCES = ("base", "delta")
MEDALS = ("table", "hidden")
RECORD_KEYS = {"kind", "type", "resources", "medals"}
INVALID_RECORD = "本地复刻记录无效。"


@dataclass(frozen=True)
class LocalReopen:
    activity_id: str
    kind: str
    type: str
    resources: str
    medals: str


def _unique_keys(pairs):
    keys = [key for key, _ in pairs]
    if len(set(keys)) != len(keys):
        raise ValueError("repeated key")
    return dict(pairs)


def _is_replicate(activity_id):
    basic = const_json_loader[ACTIVITY_TABLE]["basicInfo"]
    row = basic[activity_id] if activity_id in basic else None
    if not isinstance(row, ConstJson) or not row.is_dict:
        return None
    return "isReplicate" in row and row["isReplicate"] is True


def _record(activity_id, raw):
    if not isinstance(raw, dict) or raw.keys() != RECORD_KEYS:
        return None
    kind, resources, medals, type_ = raw["kind"], raw["resources"], raw["medals"], raw["type"]
    if kind not in KINDS or resources not in RESOURCES or medals not in MEDALS:
        return None
    if not isinstance(type_, str) or not type_ or (kind == "rerun" and type_ not in (RERUN_TYPE, HUNTING_ACTIVITY_TYPE)):
        return None
    if medals == "table" and not (kind == "rerun" or activity_id == ACTIVITY_ID):
        return None
    if medals == "hidden" and (activity_id == ACTIVITY_ID or (kind == "rerun" and type_ != HUNTING_ACTIVITY_TYPE)):
        return None
    replicate = _is_replicate(activity_id)
    if replicate is not None and replicate != (kind == "rerun"):
        return None
    return LocalReopen(activity_id, kind, type_, resources, medals)


def _read_registry():
    """Valid records and dropped ids in file order; a structural defect raises RuntimeError."""
    path = getattr(const_json_loader.const_json_dict.get(LOCAL_REOPEN_PATH), "filepath", None)
    try:
        if path is None:
            raise FileNotFoundError(LOCAL_REOPEN_PATH)
        with open(path, "rb") as file:
            data = json.loads(file.read().decode("utf-8"), object_pairs_hook=_unique_keys)
    except (OSError, ValueError) as error:
        raise RuntimeError(f"Cannot read {LOCAL_REOPEN_PATH}: {error}") from error
    if not isinstance(data, dict) or type(data.get("schema")) is not int or data["schema"] != 1:
        raise RuntimeError(f"{LOCAL_REOPEN_PATH} must be an object with schema 1")
    activities = data.get("activities")
    if not isinstance(activities, dict) or not activities:
        raise RuntimeError(f"{LOCAL_REOPEN_PATH} needs a non-empty activities object")
    records, dropped = {}, []
    for activity_id, raw in activities.items():
        if (record := _record(activity_id, raw)) is not None:
            records[activity_id] = record
        else:
            dropped.append(activity_id)
    default = records.get(ACTIVITY_ID)
    if default is None or (default.kind, default.resources, default.medals) != ("story", "base", "table"):
        raise RuntimeError(f"{LOCAL_REOPEN_PATH} needs a valid {ACTIVITY_ID} record")
    return records, tuple(dropped)


_RECORDS, _DROPPED = _read_registry()


def report_dropped_records():
    for activity_id in _DROPPED:
        log_off(f"local-reopen:{activity_id}", INVALID_RECORD)


def local_reopen_record(activity_id):
    """The valid record for an id, else None; a dropped record is reported."""
    if not isinstance(activity_id, str):
        return None
    if activity_id in _DROPPED:
        log_off(f"local-reopen:{activity_id}", INVALID_RECORD)
    return _RECORDS.get(activity_id)


def local_reopen_ids(*, kind=None, resources=None, medals=None):
    """Valid record ids in file order, filtered by each field given; a value outside its enumeration gives ()."""
    wanted = {"kind": (kind, KINDS), "resources": (resources, RESOURCES), "medals": (medals, MEDALS)}
    if any(value is not None and value not in allowed for value, allowed in wanted.values()):
        return ()
    return tuple(
        activity_id for activity_id, record in _RECORDS.items()
        if all(value is None or getattr(record, field) == value for field, (value, _) in wanted.items())
    )
