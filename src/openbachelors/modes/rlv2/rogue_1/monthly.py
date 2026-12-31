"""rogue_1 傀影与猩红孤钻: month squads and month tasks."""
from ..base import Monthly
from ..progress import roguelike_grade_available
from .chests import CHEST_KEPT


# The lowest difficulty with 幻觉.
VARIATION_GRADE = 1
# 热水壶, which 行动奖励 hands out.
KETTLE = "rogue_1_relic_r01"


def _task_open(row, progress, route_tasks):
    return row["template"] != "PassFloorDuringVariation" or (
        roguelike_grade_available(progress, "NORMAL", VARIATION_GRADE)
    )


def _task_count(row, facts, detail):
    if row["template"] != "ProtectBox":
        return None
    return sum(fact["count"] for fact in facts if fact["kind"] == CHEST_KEPT)


MONTHLY = Monthly(
    squad_relics=("m07", "r05", "q31", "r35", "q07", "q33", "r29", "n09"),
    tasks={
        "CerternItem": lambda row: row["paramList"][1] == KETTLE,
        "GainItem": lambda row: row["paramList"][1] == "CAPSULE",
        "PassFloorDuringVariation": lambda row: True,
        "PassNodeType": lambda row: row["paramList"][1] == "ENTERTAINMENT",
        "ProtectBox": lambda row: True,
    },
    task_open=_task_open,
    task_count=_task_count,
)
