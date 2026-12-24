"""rogue_6 沉沦者的黑流树海: battle rewards."""
from ..base import BattlePay
from ..battle_pay import ELITE, NORMAL


# observed counts, lubiao.wiki, not official weights: the ticket of the boss of floor III.
BOSS_TICKETS = {
    "double_1": 825, "double_2": 782, "double_3": 793, "double_4": 829, "quad_melee": 382, "quad_ranged": 386,
    "quad_melee_discount": 431, "quad_ranged_discount": 397, "all": 189, "all_discount": 171,
}
# observed counts, lubiao.wiki, not official weights: rarity of the relic of an ordinary or emergency battle.
RELIC_RARITY = {"NORMAL": 43, "RARE": 54, "SUPER_RARE": 3}
# (share of the wins in percent, rarity weights, options). Ordinary rate observed locally.
RELIC_ROWS = {NORMAL: (9, RELIC_RARITY, 1), ELITE: (100, RELIC_RARITY, 1)}


BATTLE_PAY = BattlePay(
    # base values, PRTS: (experience, ingots) of ordinary and emergency battles on floors I to VI.
    floors=(
        ((10, 1), (12, 2)), ((12, 2), (18, 2)), ((13, 2), (25, 3)),
        ((15, 2), (30, 3)), ((20, 2), (36, 5)), ((20, 5), (36, 5)),
    ),
    # base values, PRTS: the bosses of floor III, their variants, floor V and floor VI.
    bosses=((32, 5), (32, 5), (50, 8), (70, 8)),
    # LOCAL above floor I, where one option was observed.
    ticket_options={NORMAL: (1, 1, 1, 1, 1, 1), ELITE: (1, 1, 1, 1, 1, 1)},
    # base values, PRTS: whether experience talents multiply individually.
    compound_talents=True,
    boss_tickets=BOSS_TICKETS,
    relic_rows=RELIC_ROWS,
    # base values, PRTS: stages with their own amounts on any floor. Variants share their stage's row.
    stages={
        # LOCAL: PRTS prints no ingots for 无效验尸; its experience is that of an elite battle of floor V.
        "ro6_t_12": (36, 3),
        # LOCAL: PRTS prints nothing for 灰坑; it pays as an ordinary battle of floor IV, where it can stand first.
        "ro6_s_1": (15, 2),
    },
    # Bosses absent from the floor table which stand outside floor III.
    boss_floors={"ro6_b_5_b": 5, "ro6_b_7": 7, "ro6_b_7_b": 7},
)
