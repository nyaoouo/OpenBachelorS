"""rogue_6 沉沦者的黑流树海: battle rewards."""
from ..base import BattlePay


BATTLE_PAY = BattlePay(
    # base values, PRTS: whether experience talents multiply individually.
    compound_talents=True,
    # Bosses absent from the floor table which stand outside floor III.
    boss_floors={"ro6_b_5_b": 5, "ro6_b_7": 7, "ro6_b_7_b": 7},
)
