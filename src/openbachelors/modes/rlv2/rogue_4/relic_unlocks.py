"""rogue_4 萨卡兹的无终奇语: what its relic unlock texts do not say."""
from ..base import RelicUnlocks


RELIC_UNLOCKS = RelicUnlocks(
    hidden={
        # Unpublished conditions; our own stand-in: any ending.
        "rogue_4_relic_legacy_149": ("ending", "", 1),
        "rogue_4_relic_fight_5": ("ending", "", 1),
        "rogue_4_relic_fight_16": ("ending", "", 1),
    },
    bosses={
        "凯尔希": ("ro4_b_3",),
        "歌利亚": ("ro4_b_2",),
        "菈玛莲": ("ro4_b_1",),
    },
)
