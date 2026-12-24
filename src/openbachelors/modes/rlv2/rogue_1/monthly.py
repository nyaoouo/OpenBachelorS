"""rogue_1 傀影与猩红孤钻: month squads and month tasks."""
from ..base import Monthly


MONTHLY = Monthly(
    squad_relics=("m07", "r05", "q31", "r35", "q07", "q33", "r29", "n09"),
    tasks={"PassNodeType": lambda row: row["paramList"][1] == "INCIDENT"},
)
