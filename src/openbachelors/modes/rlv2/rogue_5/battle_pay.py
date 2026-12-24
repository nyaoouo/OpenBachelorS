"""rogue_5 岁的界园志异: battle rewards."""
from ..base import BattlePay
from ..rogue_4.battle_pay import GUIDE_TICKET_OPTIONS
from ..rogue_6.battle_pay import BOSS_TICKETS, RELIC_ROWS


BATTLE_PAY = BattlePay(
    # base values, PRTS: (experience, ingots) of ordinary and emergency battles on floors I to VI.
    floors=(
        ((10, 1), (12, 2)), ((12, 2), (18, 2)), ((13, 2), (25, 3)),
        ((15, 2), (30, 3)), ((20, 2), (36, 5)), ((20, 5), (36, 5)),
    ),
    # base values, PRTS: the bosses of floor III, their variants, floor V and floor VI.
    bosses=((32, 5), (36, 5), (50, 8), (70, 8)),
    # LOCAL: use the guide values observed in another theme.
    ticket_options=GUIDE_TICKET_OPTIONS,
    # base values, PRTS: whether experience talents multiply individually.
    compound_talents=True,
    boss_tickets=BOSS_TICKETS,
    relic_rows=RELIC_ROWS,
    # base values, PRTS: stages with their own amounts on any floor. Variants share their stage's row.
    stages={
        "ro5_t_1": (10, 2), "ro5_e_t_1": (36, 5), "ro5_t_2": (12, 2), "ro5_e_t_2": (38, 6), "ro5_t_3": (13, 3),
        "ro5_e_t_3": (36, 5), "ro5_t_4": (25, 3), "ro5_e_t_4": (36, 5), "ro5_t_5": (25, 3), "ro5_e_t_5": (36, 5),
        "ro5_t_6": (20, 5), "ro5_e_t_6": (20, 5), "ro5_t_7": (20, 5), "ro5_e_t_7": (36, 5), "ro5_t_8": (20, 5),
        "ro5_e_t_8": (25, 2), "ro5_t_9": (20, 5), "ro5_e_t_9": (36, 5), "ro5_t_10": (20, 5), "ro5_e_t_10": (25, 2),
        "ro5_ev_1": (10, 2), "ro5_ev_2": (15, 5), "ro5_fs_1": (13, 3), "ro5_fs_2": (13, 3), "ro5_fs_3": (13, 3),
        "ro5_fs_4": (13, 3), "ro5_fs_5": (13, 3), "ro5_dv_5": (22, 3), "ro5_b_8": (70, 8),
        "ro5_duel_1": (13, 3), "ro5_duel_2": (16, 3), "ro5_duel_3": (13, 3), "ro5_duel_4": (16, 3),
        **dict.fromkeys((f"ro5_sv_{number}" for number in (1, 2, 3, 4, 5, 6, 7, 8, 9, 13, 14, 15)), (15, 8)),
        "ro5_sv_10": (20, 10), "ro5_sv_11": (20, 10), "ro5_sv_12": (20, 10),
    },
)
