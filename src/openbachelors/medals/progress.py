import orjson

from . import COUNTERS
from .counters import has_write
from .activity import PROGRESS_KEY as SIDE_STORY_PROGRESS, refresh_opening_activity_medal_progress
from .building import BUILDING_MEDAL_PROGRESS, refresh_opening_building_medals
from .award import refresh_opening_medal_progress, set_opening_medal_progress
from ..modes.sandbox_perm.medals import MEDAL_PROGRESS as RECLAMATION_PROGRESS, refresh_opening_reclamation_medals

WRITERS = ("counter", "building", "reclamation", "activity")
BUILDING_TOTALS = ("ManufactureItem", "WorkshopSynthesis")


def opening_medal_progress_marker(player_data):
    """Snapshot of the recorded inputs, one entry per writer that reads them."""
    from ..mission.missions import OPENING_COUNTERS

    extra = player_data.extra_save.save_obj
    totals = extra.get(OPENING_COUNTERS, {}).get("total", {})
    building = [extra.get(BUILDING_MEDAL_PROGRESS), {k: v for k, v in totals.items() if k.startswith(BUILDING_TOTALS)}]
    return {
        "counter": [totals.get(name) for name in COUNTERS.hooks("total")],
        "building": orjson.dumps(building),
        "reclamation": orjson.dumps(extra.get(RECLAMATION_PROGRESS)),
        "activity": orjson.dumps(extra.get(SIDE_STORY_PROGRESS)),
    }


def opening_medal_progress_changed(player_data, previous_marker):
    """Names of the writers whose inputs changed since previous_marker; empty when none did."""
    marker = opening_medal_progress_marker(player_data)
    pending = player_data.sav_pending_delta_json.modified_dict
    stale = {name for name in WRITERS if marker[name] != previous_marker[name]}
    if any(written(pending) for written in COUNTERS.hooks("written")):
        stale.add("counter")
    if has_write(pending.get("sandboxPerm", {}).get("template", {})):
        stale.add("reclamation")
    return stale


def publish_opening_medal_progress(player_data, timestamp, writers=WRITERS):
    """Write current medal counters into medal.medals[id].val; earned medals are skipped."""
    from ..mission.missions import OPENING_COUNTERS

    if "counter" in writers:
        totals = player_data.extra_save.save_obj.get(OPENING_COUNTERS, {}).get("total", {})
        chars = {char["charId"]: char for _, char in player_data["troop"]["chars"]}
        refresh_opening_medal_progress(player_data, timestamp, totals, chars)
    if "building" in writers:
        refresh_opening_building_medals(player_data, timestamp, include_progress=True)
    if "reclamation" in writers:
        refresh_opening_reclamation_medals(player_data, timestamp, progress_writer=set_opening_medal_progress)
    if "activity" in writers:
        refresh_opening_activity_medal_progress(player_data, timestamp)
