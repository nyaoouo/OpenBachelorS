"""rogue_2 水月与深蓝之树: what its relic unlock texts do not say."""
from ..base import RelicUnlocks


RELIC_UNLOCKS = RelicUnlocks(
    hidden={
        # Unpublished conditions; our own stand-in: any ending.
        "rogue_2_relic_grace_87": ("ending", "", 1),
        "rogue_2_relic_curse_7": ("ending", "", 1),
        "rogue_2_relic_fight_117": ("ending", "", 1),
        "rogue_2_relic_fight_146": ("ending", "", 1),
    },
    bosses={
        "圣徒卡门": ("ro2_b_1",),
        "圣徒伊比利亚": ("ro2_b_1_b",),
        "塑路者": ("ro2_b_3",),
        "延命塑路者": ("ro2_b_3_b",),
        "接潮主教": ("ro2_b_2", "ro2_b_2_b"),
        "接潮斥亡体": ("ro2_b_2_b",),
    },
)
