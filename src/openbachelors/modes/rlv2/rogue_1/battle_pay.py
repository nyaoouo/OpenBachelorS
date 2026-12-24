"""rogue_1 傀影与猩红孤钻: battle rewards."""
from ..base import BattlePay
from ..rogue_4.battle_pay import GUIDE_TICKET_OPTIONS
from ..rogue_6.battle_pay import BOSS_TICKETS, RELIC_ROWS


BATTLE_PAY = BattlePay(
    # base values, PRTS: (experience, ingots) of ordinary and emergency battles on floors I to VI.
    floors=(
        ((10, 3), (12, 4)), ((12, 3), (18, 4)), ((16, 3), (24, 5)),
        ((20, 4), (30, 5)), ((25, 4), (38, 6)), ((25, 4), (45, 6)),
    ),
    # base values, PRTS: the bosses of floor III, their variants, floor V and floor VI.
    bosses=((32, 6), (32, 6), (50, 7), (50, 7)),
    # LOCAL: use the guide values observed in another theme.
    ticket_options=GUIDE_TICKET_OPTIONS,
    # base values, PRTS: whether experience talents multiply individually.
    compound_talents=False,
    boss_tickets=BOSS_TICKETS,
    relic_rows=RELIC_ROWS,
    # base values, PRTS: stages with their own amounts on any floor. Variants share their stage's row.
    stages={
        "ro1_t_1": (3, 1), "ro1_t_2": (6, 2), "ro1_t_3": (7, 3), "ro1_t_4": (9, 5), "ro1_ev_1": (40, 10),
        "ro1_ev_2": (24, 5), "ro1_ev_3": (32, 7), "ro1_ev_4": (24, 5), "ro1_ev_5": (32, 7),
    },
    # Bosses absent from the floor table which stand outside floor III.
    boss_floors={"ro1_b_6": 5, "ro1_b_7": 5, "ro1_b_8": 6, "ro1_b_9": 6},
)
