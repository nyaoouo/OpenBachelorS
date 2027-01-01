import re

from ...const.filepath import SANDBOX_PERM_TABLE
from . import TOPICS
from ...util.const_json_loader import const_json_loader


# These numbers name a condition, not an amount.
_LEVEL = re.compile(r"环境压力\d+|\d+级难度|\d+%")


def _topic(data, path):
    for key in ("sandboxPerm", "template", *path):
        data = data.get(key)
        if not isinstance(data, dict):
            return {}
    return data


def _target(text):
    numbers = re.findall(r"\d+", _LEVEL.sub("", text))
    return int(numbers[-1]) if numbers else 1


def initial_collection(detail):
    # No source tells how the pieces of music are unlocked.
    music = [music for music, _ in detail["archiveMusicUnlockData"]]
    return {"pending": {"achievement": {}}, "complete": {"achievement": [], "quest": [], "music": music}}


def _changed(rows):
    return any(_changed(row) if isinstance(row, dict) else True for row in rows.values())


def project_reclamation_archive(response_data, player_data, *, full=False):
    """Complete the collection; without its music list the client cannot open the archive page."""
    details = const_json_loader[SANDBOX_PERM_TABLE]["detail"]
    for version in TOPICS:
        # A topic that is switched off has no rows in the table; its saves stay as they are.
        if version.template not in details or version.id not in details[version.template]:
            continue
        path = (version.template, version.id)
        topic = _topic(response_data, path)
        # Reading live rows leaves empty entries in a delta.
        if not isinstance(topic.get("collect"), dict) or not full and not _changed(topic["collect"]):
            continue
        saved = topic if full else _topic(player_data.copy(), path)
        complete, pending = saved["collect"].get("complete") or {}, saved["collect"].get("pending") or {}
        detail = const_json_loader[SANDBOX_PERM_TABLE]["detail"][path[0]][path[1]]
        counted = version.achievement_progress(detail, saved, player_data.extra_save.save_obj)
        done = complete.get("achievement") or []
        known = {**(pending.get("achievement") or {}), **counted}
        topic["collect"] = {
            "complete": {
                **initial_collection(detail)["complete"], "achievement": done, "quest": complete.get("quest") or [],
            },
            "pending": {"achievement": {
                key: known.get(key) or [0, _target(row["desc"])]
                for key, row in detail["achievementData"] if key not in done
            }},
        }
