"""rogue_1 傀影与猩红孤钻 investigation presets."""
from ..base import Investigation
from .relics import CURSES


# Tickets of the recruit groups of 火力覆盖 and 地面推进; two of the four have a temporary operator of 4 stars.
START_TICKETS = {
    "recruit_group_c4": ("sniper", "sniper_sp", "caster", "caster_sp"),
    "recruit_group_c5": ("warrior", "warrior_sp", "tank", "tank_sp"),
}

INVESTIGATIONS = {
    "rogue_1_challenge_01": Investigation(
        starting_relics=(),
        operators=("char_508_aguard", "char_509_acast", "char_510_amedic", "char_511_asnipe"),
    ),
    "rogue_1_challenge_02": Investigation(starting_relics=("rogue_1_relic_sp01", "rogue_1_relic_q35")),
    "rogue_1_challenge_03": Investigation(starting_relics=("rogue_1_relic_m07", "rogue_1_relic_r32")),
    "rogue_1_challenge_04": Investigation(
        starting_relics=("rogue_1_relic_a17", "rogue_1_relic_q17", "rogue_1_relic_q21", "rogue_1_relic_m12"),
    ),
    "rogue_1_challenge_05": Investigation(
        starting_relics=("rogue_1_relic_a14", "rogue_1_relic_q33", "rogue_1_relic_q34", "rogue_1_relic_m12"),
    ),
    "rogue_1_challenge_06": Investigation(
        starting_relics=("rogue_1_relic_m10", "rogue_1_relic_m11", "rogue_1_relic_m12"), random_relics=CURSES,
    ),
    "rogue_1_challenge_07": Investigation(
        starting_relics=("rogue_1_relic_r30", "rogue_1_relic_r31", "rogue_1_relic_m03"),
    ),
    "rogue_1_challenge_08": Investigation(
        starting_relics=("rogue_1_relic_q35", "rogue_1_relic_sp06", "rogue_1_relic_sp07"),
    ),
    "rogue_1_challenge_09": Investigation(starting_relics=("rogue_1_relic_r36", "rogue_1_relic_r29")),
    "rogue_1_challenge_10": Investigation(
        starting_relics=("rogue_1_relic_q28", "rogue_1_relic_r32", "rogue_1_relic_r31"),
    ),
    "rogue_1_challenge_11": Investigation(starting_relics=("rogue_1_relic_r33", "rogue_1_relic_r34")),
    "rogue_1_challenge_12": Investigation(
        starting_relics=("rogue_1_relic_r05", "rogue_1_relic_r10", "rogue_1_relic_r13"),
    ),
}
