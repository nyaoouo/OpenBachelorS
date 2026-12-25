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


def _task_count(row, facts, detail):
    if row["template"] != "LoseChaosBuff":
        return None
    return sum(fact["lost"] for fact in facts if fact["kind"] == "chaos_change")


MONTHLY = Monthly(
    squad_relics=(
        "legacy_122", "hand_3", "legacy_143", "explore_3", "legacy_157", "fight_18", "legacy_161", "fight_26",
    ),
    tasks={"LoseChaosBuff": lambda row: True},
    route_tasks={
        "UseTotem": lambda row: True,
        "PassNodeType": lambda row: row["paramList"][1] == "SACRIFICE",
    },
    route_tasks_open=_route_tasks_open,
    task_count=_task_count,
)
