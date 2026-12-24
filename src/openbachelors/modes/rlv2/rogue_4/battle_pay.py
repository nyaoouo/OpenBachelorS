"""rogue_4 萨卡兹的无终奇语: battle rewards."""
from ..base import BattlePay
from ..battle_pay import ELITE, NORMAL
from ..rogue_6.battle_pay import BOSS_TICKETS, RELIC_ROWS


# guide values, IS Central: ticket options on floors I to VI.
GUIDE_TICKET_OPTIONS = {NORMAL: (1, 1, 1, 2, 2, 2), ELITE: (1, 1, 2, 2, 3, 3)}


BATTLE_PAY = BattlePay(
    # base values, PRTS: (experience, ingots) of ordinary and emergency battles on floors I to VI.
    floors=(
        ((10, 1), (12, 2)), ((12, 2), (18, 2)), ((13, 2), (25, 3)),
        ((15, 3), (30, 3)), ((20, 3), (36, 5)), ((20, 5), (36, 5)),
    ),
    # base values, PRTS: the bosses of floor III, their variants, floor V and floor VI.
    bosses=((32, 5), (36, 5), (50, 6), (70, 5)),
    ticket_options=GUIDE_TICKET_OPTIONS,
    # base values, PRTS: whether experience talents multiply individually.
    compound_talents=True,
    boss_tickets=BOSS_TICKETS,
    relic_rows=RELIC_ROWS,
    # V079 omits pool contents and odds. Local chances follow "has" and "higher" in the squad text.
    extra_drop_chances={"idealism": 0.45},
    # base values, PRTS: stages with their own amounts on any floor. Variants share their stage's row.
    stages={
        "ro4_t_1": (5, 3), "ro4_t_2": (10, 2), "ro4_e_t_2": (25, 2), "ro4_t_3": (15, 2), "ro4_e_t_3": (25, 2),
        "ro4_t_4": (25, 5), "ro4_e_t_4": (36, 5), "ro4_t_5": (25, 2), "ro4_e_t_5": (25, 2), "ro4_t_6": (18, 2),
        "ro4_e_t_6": (25, 3), "ro4_t_7": (33, 3), "ro4_t_8": (20, 2), "ro4_e_t_8": (20, 2), "ro4_ev_1": (10, 2),
        "ro4_ev_2": (15, 2), "ro4_duel_1": (13, 3), "ro4_duel_2": (16, 3), "ro4_duel_3": (22, 3), "ro4_duel_b": (5, 1),
        "ro4_n_2_6": (16, 3), "ro4_e_2_6": (20, 5), "ro4_n_3_7": (18, 3), "ro4_e_3_7": (28, 5),
        "ro4_n_4_8": (20, 5), "ro4_e_4_8": (33, 5), "ro4_n_4_9": (20, 5), "ro4_e_4_9": (33, 5),
        "ro4_n_5_8": (25, 5), "ro4_e_5_8": (39, 6),
    },
    # guide values, IS Central: duels with two tickets.
    stage_ticket_options={"ro4_duel_2": 2, "ro4_duel_3": 2},
)
