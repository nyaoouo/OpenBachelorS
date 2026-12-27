"""Pin the last complete 卫戍协议 season when the installed tables drop it."""

from functools import lru_cache
from hashlib import file_digest

from ...const.filepath import ACTIVITY_TABLE, STAGE_TABLE, ZONE_TABLE
from ...resource.garrison_table import merged_rows
from ...util.const_json_loader import ConstJson, LazyLoadedConstJson, const_json_loader
from ...util.faketime import faketime
from .state import SEASON


TABLES = {"activity": ACTIVITY_TABLE, "stage": STAGE_TABLE, "zone": ZONE_TABLE}
PINS = "data/garrison_rows.json"


class _Restored(ConstJson):
    """The installed client table still needs the same repair on the next publication."""


def _superseded(current, pinned):
    active = ((current.get("activity") or {}).get("AUTOCHESS") or {}).get(SEASON) or {}
    common = current.get("autoChessData") or {}
    start = max(row["startTime"] for row in pinned["autoChessData"]["versionInfoDict"].values())
    return any(
        key in active and start < row["startTime"] <= faketime()
        for key, row in (common.get("versionInfoDict") or {}).items()
    )


def restore_tables():
    """Add missing rows once per table load and return which client tables need checking."""
    return _restore(const_json_loader[PINS], *(const_json_loader[path] for path in TABLES.values()))


@lru_cache(maxsize=1)
def _restore(pins, *tables):
    checks = const_json_loader["data/garrison_resources.json"]["tables"]
    missing = {}
    for (name, path), current in zip(TABLES.items(), tables):
        if isinstance(current, _Restored):
            missing[name] = pins[name].json_obj
            continue
        # A matching file needs no decoding. Check loaded or changed tables by row key only.
        check = checks[name]
        if isinstance(current, LazyLoadedConstJson) and not current.loaded:
            with open(current.filepath, "rb") as stream:
                if file_digest(stream, "sha256").hexdigest() == check["sha256"]:
                    continue
        if not len(current):
            continue
        keys = check["keys"].json_obj
        if name == "activity" and _superseded(current.json_obj, keys):
            return {}
        if merged_rows(current.json_obj, keys) is current.json_obj:
            continue
        rows = pins[name].json_obj
        updated = merged_rows(current.json_obj, rows)
        if updated is not current.json_obj:
            const_json_loader.const_json_dict[path] = _Restored(updated)
            missing[name] = rows
    return missing
