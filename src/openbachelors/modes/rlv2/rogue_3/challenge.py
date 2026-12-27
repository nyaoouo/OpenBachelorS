"""rogue_3 探索者的银凇止境 investigation presets."""
from ..base import Investigation


SAMI_MERCHANT = "rogue_3_challenge_03"
SAMI_MERCHANT_GOBLET = "rogue_3_relic_legacy_158"
SAMI_MERCHANT_LANCE = "rogue_3_relic_res_1"
SAMI_GUARD = "rogue_3_challenge_06"
SAMI_GUARD_BOSS = "ro3_b_6"
SAMI_INVESTIGATION_ENDING = "ro3_ending_c"
SAMI_TRAVELER = "rogue_3_challenge_07"
SAMI_TRAVELER_RUN = "samiTravelerInvestigation"
SAMI_TRAVELER_VERSION = 1


INVESTIGATIONS = {
    "rogue_3_challenge_01": Investigation(starting_relics=("rogue_3_relic_legacy_30",)),
    SAMI_MERCHANT: Investigation(
        starting_relics=(SAMI_MERCHANT_GOBLET, SAMI_MERCHANT_LANCE),
        prerequisites=("rogue_3_challenge_01",),
        own_map=True,
        marker=("samiMerchantInvestigation", 1),
        scenes={"scene_ro3_rest1_enter": {"choice_leave": 0}},
        battle_gold_only=True,
    ),
    SAMI_GUARD: Investigation(
        starting_relics=(),
        prerequisites=("rogue_3_challenge_01",),
        own_map=True,
        scenes={
            "scene_ro3_rest1_enter": {"choice_ro3_rest1_1": 3, "choice_ro3_rest1_3": 3, "choice_leave": 0},
            "scene_ro3_rest1_1": {"choice_leave": 0},
            "scene_ro3_rest1_3": {"choice_leave": 0},
        },
    ),
    SAMI_TRAVELER: Investigation(
        starting_relics=("rogue_3_relic_legacy_75", "rogue_3_relic_legacy_78", "rogue_3_relic_legacy_81"),
        prerequisites=("rogue_3_challenge_01",),
        own_map=True,
        marker=(SAMI_TRAVELER_RUN, SAMI_TRAVELER_VERSION),
        scenes={"scene_ro3_rest1_enter": {"choice_leave": 0}},
    ),
}
