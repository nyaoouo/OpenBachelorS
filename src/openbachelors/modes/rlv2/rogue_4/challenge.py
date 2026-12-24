"""rogue_4 萨卡兹的无终奇语 investigation presets."""
from ..base import Investigation


SARKAZ_CURSES = "rogue_4_challenge_03"
SARKAZ_SACRIFICE_SCENE = "scene_ro4_sacrifice1_enter"


INVESTIGATIONS = {
    "rogue_4_challenge_01": Investigation(
        starting_relics=("rogue_4_relic_legacy_54", "rogue_4_relic_legacy_53", "rogue_4_relic_legacy_173"),
    ),
    SARKAZ_CURSES: Investigation(
        starting_relics=(
            "rogue_4_relic_curse_1", "rogue_4_relic_curse_3",
            "rogue_4_relic_curse_4", "rogue_4_relic_curse_5",
        ),
        prerequisites=("rogue_4_challenge_01", "rogue_4_challenge_02"),
        scenes={SARKAZ_SACRIFICE_SCENE: {"choice_leave": 0}},
    ),
}
