"""rogue_3 探索者的银凇止境: battle rewards."""
from ..base import BattlePay
from ..rogue_4.battle_pay import GUIDE_TICKET_OPTIONS
from ..rogue_6.battle_pay import BOSS_TICKETS, RELIC_ROWS


BATTLE_PAY = BattlePay(
    # base values, PRTS: (experience, ingots) of ordinary and emergency battles on floors I to VI.
    floors=(
        ((10, 2), (12, 3)), ((12, 2), (18, 3)), ((14, 2), (24, 4)),
        ((16, 3), (30, 4)), ((20, 3), (36, 5)), ((20, 3), (36, 5)),
    ),
    # base values, PRTS: the bosses of floor III, their variants, floor V and floor VI.
    bosses=((32, 5), (36, 6), (50, 7), (70, 8)),
    # LOCAL: use the guide values observed in another theme.
    ticket_options=GUIDE_TICKET_OPTIONS,
    # base values, PRTS: whether experience talents multiply individually.
    compound_talents=True,
    boss_tickets=BOSS_TICKETS,
    relic_rows=RELIC_ROWS,
    # base values, PRTS: stages with their own amounts on any floor. Variants share their stage's row.
    stages={
        "ro3_t_1": (10, 1), "ro3_t_2": (15, 2), "ro3_t_3": (20, 3), "ro3_t_4": (30, 5), "ro3_ev_1": (24, 1),
        "ro3_ev_2": (16, 4), "ro3_ev_3": (18, 3), "ro3_ev_4": (24, 1), "ro3_ev_5": (16, 3), "ro3_ev_6": (12, 5),
        "ro3_ev_7": (20, 5), "ro3_ev_8": (16, 4), "ro3_ev_9": (24, 1),
    },
)
