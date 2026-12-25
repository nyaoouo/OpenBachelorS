"""rogue_3 探索者的银凇止境: what its relic unlock texts do not say."""
from ..base import RelicUnlocks


RELIC_UNLOCKS = RelicUnlocks(
    hidden={
        # PRTS: these four follow endings 1 to 4; which follows which is our own reading.
        "rogue_3_relic_legacy_170": ("ending", "ro3_ending_1", 1),
        "rogue_3_relic_fight_10": ("ending", "ro3_ending_2", 1),
        "rogue_3_relic_fight_11": ("ending", "ro3_ending_3", 1),
        "rogue_3_relic_fight_29": ("ending", "ro3_ending_4", 1),
        # two route relics with unpublished conditions
        "rogue_3_relic_boss_2": ("ending", "", 1),
        "rogue_3_relic_boss_2b": ("ending", "", 1),
    },
    bosses={
        "“邪魔的利刃”": ("ro3_b_1",),
        "纠缠藤蔓": ("ro3_b_3",),
        "陷落雪祀": ("ro3_b_2",),
    },
)
