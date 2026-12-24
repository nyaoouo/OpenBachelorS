"""rogue_4 萨卡兹的无终奇语: month squads and month tasks."""
from ..base import Monthly
from ..month_mission import normal_endings
from .rules import DEFAULT_ENDING


def _route_tasks_open(detail, progress):
    endings = normal_endings(progress)
    return DEFAULT_ENDING in endings and endings[DEFAULT_ENDING] > 0


MONTHLY = Monthly(
    squad_relics=("fight_11", "fight_5", "fight_2", "legacy_149", "legacy_76", "fight_19", "fight_3", "fight_15"),
    route_tasks={"UseAlchemy": lambda row: True},
    route_tasks_open=_route_tasks_open,
)
