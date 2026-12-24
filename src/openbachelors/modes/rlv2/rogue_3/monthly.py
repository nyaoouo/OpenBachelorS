"""rogue_3 探索者的银凇止境: month squads and month tasks."""
from ..base import Monthly
from ..month_mission import normal_endings
from .rules import DEFAULT_ENDING, TALENT


def _route_tasks_open(detail, progress):
    endings = normal_endings(progress)
    if DEFAULT_ENDING not in endings or endings[DEFAULT_ENDING] <= 0:
        return False
    talents = progress["buff"]["unlocked"]
    return TALENT in talents and bool(talents[TALENT])


MONTHLY = Monthly(
    squad_relics=(
        "legacy_122", "hand_3", "legacy_143", "explore_3", "legacy_157", "fight_18", "legacy_161", "fight_26",
    ),
    route_tasks={
        "UseTotem": lambda row: True,
        "PassNodeType": lambda row: row["paramList"][1] == "SACRIFICE",
    },
    route_tasks_open=_route_tasks_open,
)
