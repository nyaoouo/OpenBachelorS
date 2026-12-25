"""rogue_2 水月与深蓝之树: month squads and month tasks."""
from ..base import Monthly
from ..sacrifice import sacrifice_task_open
from .battle import DICE_ITEM
from .dice import dice_table
from .ending_2 import KNIGHT_CALL_CHOICE
from .shop import SHOP_DICE_GROUP


def _dice_rolls(facts):
    """Every spent die is a roll; the rolls of a new floor and of a wish are free."""
    paid = {SHOP_DICE_GROUP, dice_table()["diceChoices"][KNIGHT_CALL_CHOICE]}
    return sum(
        fact["count"] for fact in facts if fact["kind"] == "item_cost" and fact["itemId"] == DICE_ITEM
    ) + sum(fact["kind"] == "dice_resolve" and fact["groupId"] not in paid for fact in facts)


def _task_count(row, facts, detail):
    return _dice_rolls(facts) if row["template"] == "UseItem" else None


MONTHLY = Monthly(
    squad_relics=(
        "fight_127", "fight_107", "fight_130", "fight_30", "fight_85", "fight_80", "fight_54", "fight_132",
    ),
    tasks={
        "CompleteNodeMission": lambda row: True,
        "PassNodeType": lambda row: row["paramList"][1] in ("SACRIFICE", "MISSION"),
        "UseItem": lambda row: row["paramList"][1] == "DICE_POINT",
    },
    task_open=sacrifice_task_open("rogue_2_outbuff_3"),
    task_count=_task_count,
)
