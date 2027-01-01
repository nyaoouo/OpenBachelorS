"""rogue_2 水月与深蓝之树: month squads and month tasks."""
from ..base import Monthly
from ..sacrifice import sacrifice_task_open
from .battle import DICE_ITEM, KEY_ITEM
from .dice import dice_table
from .ending_2 import KNIGHT_CALL_CHOICE
from .shop import SHOP_DICE_GROUP
from .treasure import DICE_GROUP as TREASURE_DICE_GROUP


# PRTS 追忆映射: two of one group, the same one twice is possible; only month_team_8 has the ordinary two pools.
_RANGED, _MELEE = ("sniper", "caster", "support", "medic"), ("pioneer", "warrior", "tank", "special")


def _dice_rolls(facts):
    """Every spent die is a roll; the rolls of a new floor and of a wish are free."""
    paid = {SHOP_DICE_GROUP, TREASURE_DICE_GROUP, dice_table()["diceChoices"][KNIGHT_CALL_CHOICE]}
    return sum(
        fact["count"] for fact in facts if fact["kind"] == "item_cost" and fact["itemId"] == DICE_ITEM
    ) + sum(
        fact["kind"] == "dice_resolve" and fact["groupId"] not in paid and not fact.get("paid") for fact in facts
    )


def _task_count(row, facts, detail):
    if row["template"] != "UseItem":
        return None
    if row["paramList"][1] == "KEY_POINT":
        return sum(fact["count"] for fact in facts if fact["kind"] == "item_cost" and fact["itemId"] == KEY_ITEM)
    return _dice_rolls(facts)


MONTHLY = Monthly(
    squad_relics=(
        "fight_127", "fight_107", "fight_130", "fight_30", "fight_85", "fight_80", "fight_54", "fight_132",
    ),
    ticket_pools={
        "month_team_3": (_MELEE, _MELEE),
        **{f"month_team_{number}": (_RANGED, _RANGED) for number in (1, 2, 4, 5, 6, 7)},
    },
    tasks={
        "CompleteNodeMission": lambda row: True,
        "PassFloorDuringVariation": lambda row: True,
        "PassNodeType": lambda row: row["paramList"][1] in ("ENTERTAINMENT", "SACRIFICE", "MISSION"),
        "UseItem": lambda row: row["paramList"][1] in ("DICE_POINT", "KEY_POINT"),
    },
    task_open=sacrifice_task_open("rogue_2_outbuff_3"),
    task_count=_task_count,
)
