"""rogue_3 探索者的银凇止境: month squads and month tasks."""
from ..base import Monthly
from ..month_mission import normal_endings
from .portal import TALENT as PORTAL_TALENT
from .rules import DEFAULT_ENDING, TALENT


# PRTS 探索者档案 直视: two of these, the same one twice is possible.
_MELEE = ("pioneer", "warrior", "tank", "special")


def _route_tasks_open(detail, progress):
    endings = normal_endings(progress)
    if DEFAULT_ENDING not in endings or endings[DEFAULT_ENDING] <= 0:
        return False
    talents = progress["buff"]["unlocked"]
    return TALENT in talents and bool(talents[TALENT])


def _task_open(row, progress, route_tasks):
    if row["template"] != "PassNodeType" or row["paramList"][1] not in ("PORTAL", "ENTERTAINMENT"):
        return True
    talents = progress["buff"]["unlocked"]
    return PORTAL_TALENT in talents and bool(talents[PORTAL_TALENT])


def _task_count(row, facts, detail):
    if row["template"] != "LoseChaosBuff":
        return None
    return sum(fact["lost"] for fact in facts if fact["kind"] == "chaos_change")


MONTHLY = Monthly(
    squad_relics=(
        "legacy_122", "hand_3", "legacy_143", "explore_3", "legacy_157", "fight_18", "legacy_161", "fight_26",
    ),
    ticket_pools={"month_team_2": (_MELEE, _MELEE)},
    tasks={"LoseChaosBuff": lambda row: True},
    route_tasks={
        "UseTotem": lambda row: True,
        "PassNodeType": lambda row: row["paramList"][1] in ("SACRIFICE", "PORTAL", "ENTERTAINMENT"),
    },
    route_tasks_open=_route_tasks_open,
    task_open=_task_open,
    task_count=_task_count,
)
