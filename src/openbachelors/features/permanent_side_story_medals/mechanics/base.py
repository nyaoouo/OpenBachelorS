from collections.abc import Callable
from dataclasses import dataclass

from ....registry import Entry


@dataclass(frozen=True, kw_only=True)
class Mechanic(Entry):
    """Medals of a permanent story resting on its map or system; the id is its first run, the key its retro id."""

    # the medal templates it judges, whose medals are shown with their real conditions
    templates: frozenset[str]
    # at battle settlement, medal sync and story progress: (player_data, suite) -> ids of the suite's medals met
    qualifying_medals: Callable[[object, object], set[str]]
    # after a story stage of the retro is finished, while its suite is permanent, before its medals are judged:
    # (player_data, retro_id, stage_id, timestamp)
    retro_story_finished: Callable[[object, str, str, int], None] | None = None
