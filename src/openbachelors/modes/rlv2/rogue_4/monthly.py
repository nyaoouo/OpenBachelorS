"""rogue_4 萨卡兹的无终奇语: month squads and month tasks."""
from ..base import Monthly
from ..month_mission import specific_enemy_kills
from ..sacrifice import sacrifice_task_open


def _task_count(row, facts, detail):
    if row["template"] == "OpenRoad":
        return sum(fact["kind"] == "item_cost" and fact["source"] == "route" for fact in facts)
    if row["template"] != "KillBoss":
        return None
    # 在险路恶敌中: its list also names enemies of the duels.
    stages = detail["stages"]
    return specific_enemy_kills(row, facts, lambda stage_id: stage_id in stages and stages[stage_id]["isBoss"])


MONTHLY = Monthly(
    squad_relics=("fight_11", "fight_5", "fight_2", "legacy_149", "legacy_76", "fight_19", "fight_3", "fight_15"),
    tasks={
        "OpenRoad": lambda row: True,
        "UseAlchemy": lambda row: True,
        "TempUpgrade": lambda row: True,
        "PassNodeType": lambda row: row["paramList"][1] in ("SACRIFICE", "ENTERTAINMENT"),
    },
    task_open=sacrifice_task_open("rogue_4_outbuff_9"),
    task_count=_task_count,
)
