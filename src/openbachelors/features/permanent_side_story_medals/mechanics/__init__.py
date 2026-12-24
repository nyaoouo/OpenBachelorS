from ....registry import Registry
from .base import Mechanic


def _entries():
    # Imported at call time: the mechanics read stage modules, which import the hubs that import this feature.
    from . import act12side, act17side, act20side, act21side, act25side

    return (act17side.ENTRY, act21side.ENTRY, act25side.ENTRY, act12side.ENTRY, act20side.ENTRY)


MECHANICS: Registry[Mechanic] = Registry("story-mechanics", _entries)


def templates():
    return frozenset().union(*(entry.templates for entry in MECHANICS))


def qualifying_medals(player_data, suite):
    entry = MECHANICS.get(suite.retro_id)
    return entry.qualifying_medals(player_data, suite) if entry is not None else set()


def record_story_finish(player_data, retro_id, stage_id, timestamp):
    from ..availability import available_suite

    entry = MECHANICS.get(retro_id)
    finished = entry.retro_story_finished if entry is not None else None
    if finished is not None and available_suite(retro_id, timestamp) is not None:
        finished(player_data, retro_id, stage_id, timestamp)
