"""rogue_6 沉沦者的黑流树海: what its relic unlock texts do not say."""
from ..base import RelicUnlocks


RELIC_UNLOCKS = RelicUnlocks(
    hidden={
        # printed as ？？？; PRTS gives the endings
        "rogue_6_relic_fight_23": ("ending", "ro6_ending_1", 1),
        "rogue_6_relic_legacy_11": ("ending", "ro6_ending_2", 1),
        "rogue_6_relic_cargo_5": ("ending", "ro6_ending_2", 1),
        "rogue_6_relic_cargo_6": ("ending", "ro6_ending_2", 1),
        "rogue_6_relic_fight_10": ("ending", "ro6_ending_3", 1),
    },
    bosses={
        "汉科": ("ro6_b_1", "ro6_b_1_b", "ro6_b_1_dlc1", "ro6_b_1_b_dlc1"),
        "德莱昂": ("ro6_b_2", "ro6_b_2_b", "ro6_b_2_dlc1", "ro6_b_2_b_dlc1"),
        "埃尔伯特": ("ro6_b_3", "ro6_b_3_b", "ro6_b_3_dlc1", "ro6_b_3_b_dlc1"),
    },
)
