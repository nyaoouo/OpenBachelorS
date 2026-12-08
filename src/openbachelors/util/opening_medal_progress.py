import orjson

from .opening_activity_medals import PROGRESS_KEY as SIDE_STORY_PROGRESS, refresh_opening_activity_medal_progress
from .opening_building_medals import BUILDING_MEDAL_PROGRESS, refresh_opening_building_medals
from .opening_medals import refresh_opening_medal_progress, set_opening_medal_progress
from .opening_reclamation_medals import MEDAL_PROGRESS as RECLAMATION_PROGRESS, refresh_opening_reclamation_medals

WRITERS = ("counter", "building", "reclamation", "activity")
BUILDING_TOTALS = ("ManufactureItem", "WorkshopSynthesis")
# Operator fields the counter rules read; Amiya's forms keep their skills under tmpl.
CHAR_FIELDS = ("charId", "favorPoint", "evolvePhase", "mainSkillLvl", "skills")


def opening_medal_progress_marker(player_data):
    """Snapshot of the recorded inputs, one entry per writer that reads them."""
    from .opening_mission import OPENING_COUNTERS

    extra = player_data.extra_save.save_obj
    totals = extra.get(OPENING_COUNTERS, {}).get("total", {})
    building = [extra.get(BUILDING_MEDAL_PROGRESS), {k: v for k, v in totals.items() if k.startswith(BUILDING_TOTALS)}]
    return {
        "counter": totals.get("NormalGacha"),
        "building": orjson.dumps(building),
        "reclamation": orjson.dumps(extra.get(RECLAMATION_PROGRESS)),
        "activity": orjson.dumps(extra.get(SIDE_STORY_PROGRESS)),
    }


def _written(node):
    """True when the pending-delta node holds a value; reads leave only empty dicts."""
    return any(_written(value) for value in node.values()) if isinstance(node, dict) else True


def _char_counters_written(char):
    forms = char.get("tmpl", {})
    form_skills = [form.get("skills", {}) for form in forms.values()] if isinstance(forms, dict) else []
    return any(_written(char.get(field, {})) for field in CHAR_FIELDS) or any(map(_written, form_skills))


def _counter_inputs_written(pending):
    stages = pending.get("dungeon", {}).get("stages", {})
    chars = pending.get("troop", {}).get("chars", {})
    return (
        _written(pending.get("status", {}).get("level", {}))
        or _written(pending.get("checkIn", {}).get("showCount", {}))
        or any(isinstance(row, dict) and _written(row.get("state", {})) for row in stages.values())
        or any(isinstance(char, dict) and _char_counters_written(char) for char in chars.values())
    )


def opening_medal_progress_changed(player_data, previous_marker):
    """Names of the writers whose inputs changed since previous_marker; empty when none did."""
    marker = opening_medal_progress_marker(player_data)
    pending = player_data.sav_pending_delta_json.modified_dict
    stale = {name for name in WRITERS if marker[name] != previous_marker[name]}
    if _counter_inputs_written(pending):
        stale.add("counter")
    if _written(pending.get("sandboxPerm", {}).get("template", {})):
        stale.add("reclamation")
    return stale


def publish_opening_medal_progress(player_data, timestamp, writers=WRITERS):
    """Write current medal counters into medal.medals[id].val; earned medals are skipped."""
    from .opening_mission import OPENING_COUNTERS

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
