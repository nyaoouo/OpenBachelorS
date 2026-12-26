"""rogue_1 傀影与猩红孤钻: battle rewards."""
from ..base import BattlePay


BATTLE_PAY = BattlePay(
    # base values, PRTS: whether experience talents multiply individually.
    compound_talents=False,
    # Bosses absent from the floor table which stand outside floor III.
    boss_floors={"ro1_b_6": 5, "ro1_b_7": 5, "ro1_b_8": 6, "ro1_b_9": 6},
)
