"""One mission template of the node tasks, and what a settled run shows it."""
from collections.abc import Callable
from dataclasses import dataclass

from ..registry import Entry


def normal_band(bands, band_id):
    """The squad a variant stands for, by bandRef."""
    return bands[band_id]["normalBandId"] if band_id in bands else band_id


@dataclass(frozen=True, kw_only=True)
class Run:
    """A settled run of the operator's theme."""

    brief: dict
    record: dict
    progress: dict  # the run progress record of the extra save
    char_id: str  # the special operator of the theme
    bands: object  # bandRef of the theme

    def facts(self, kind):
        return [fact for fact in self.progress.get("facts", ()) if fact["kind"] == kind]


@dataclass(frozen=True, kw_only=True)
class NodeMission(Entry):
    """The rules of one mission template; its id is the template of nodeUnlockMissionData."""

    # a mission is written or counted: (params) -> the progress it needs
    target: Callable[[list], int]
    # a run of the operator's theme settles: (run, params) -> progress to add, or a set of squads to count once
    settled: Callable[[Run, list], object]
    # before a run is counted: (params) -> the lowest grade of a NORMAL run, not predefined; None = every run
    grade: Callable[[list], int] | None = None
    # an owner from before 特勤培训 logs in: (squads, params) -> as `settled`; squads: {squad: {ending: grade}}
    archived: Callable[[dict, list], object] | None = None
    # a battle report is read: (params) -> (stage id, named event) the battle record must keep
    watched: Callable[[list], tuple] | None = None
