"""rogue_2 水月与深蓝之树 investigation presets."""
from ..base import Investigation


WATER_PERCEPTION = "rogue_2_challenge_01"
WATER_HEALING = "rogue_2_challenge_10"


INVESTIGATIONS = {
    WATER_PERCEPTION: Investigation(starting_relics=("rogue_2_relic_fight_124",)),
    "rogue_2_challenge_09": Investigation(
        starting_relics=("rogue_2_relic_fight_84", "rogue_2_relic_fight_81", "rogue_2_relic_fight_133"),
    ),
    WATER_HEALING: Investigation(
        starting_relics=("rogue_2_relic_fight_130", "rogue_2_relic_fight_104", "rogue_2_relic_fight_29"),
        prerequisites=("rogue_2_challenge_09",),
    ),
}
