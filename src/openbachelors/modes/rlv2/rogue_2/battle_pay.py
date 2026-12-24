"""rogue_2 水月与深蓝之树: battle rewards."""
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
    bosses=((32, 5), (36, 6), (50, 7), (50, 6)),
    # LOCAL: use the guide values observed in another theme.
    ticket_options=GUIDE_TICKET_OPTIONS,
    # base values, PRTS: whether experience talents multiply individually.
    compound_talents=False,
    boss_tickets=BOSS_TICKETS,
    relic_rows=RELIC_ROWS,
    # V079 omits pool contents and odds. Local chances follow "has" and "higher" in the squad text.
    extra_drop_chances={"deepsea_1": 0.3, "deepsea_2": 0.45},
    # base values, PRTS: stages with their own amounts on any floor. Variants share their stage's row.
    stages={
        "ro2_t_1": (3, 1), "ro2_t_2": (5, 2), "ro2_t_3": (7, 3), "ro2_t_4": (9, 4), "ro2_t_5": (15, 6),
        "ro2_ev_1": (20, 7), "ro2_ev_2": (14, 3), "ro2_ev_3": (16, 3), "ro2_ev_4": (14, 1), "ro2_ev_5": (20, 1),
    },
)
