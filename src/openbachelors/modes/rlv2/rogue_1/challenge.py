"""rogue_1 傀影与猩红孤钻 investigation presets."""
from ..base import Investigation


PHANTOM_ENCOUNTERS = "rogue_1_challenge_07"


INVESTIGATIONS = {
    "rogue_1_challenge_02": Investigation(starting_relics=("rogue_1_relic_sp01", "rogue_1_relic_q35")),
    "rogue_1_challenge_03": Investigation(starting_relics=("rogue_1_relic_m07", "rogue_1_relic_r32")),
    PHANTOM_ENCOUNTERS: Investigation(
        starting_relics=("rogue_1_relic_r30", "rogue_1_relic_r31", "rogue_1_relic_m03"),
        scenes={
            "scene_rest_enter": {"choice_rest_1": 5, "choice_rest_3": 3, "choice_leave": 0},
            "scene_rest_1": {"choice_leave": 0},
            "scene_rest_3": {"choice_leave": 0},
        },
    ),
    "rogue_1_challenge_10": Investigation(
        starting_relics=("rogue_1_relic_q28", "rogue_1_relic_r32", "rogue_1_relic_r31"),
    ),
}
