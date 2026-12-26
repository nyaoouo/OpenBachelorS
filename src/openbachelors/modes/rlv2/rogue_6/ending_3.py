from ...run_economy import economy
from .expedition import EXPEDITION_RELIC


BLACKFLOW_TUNING = "blackflowTuning"
TUNING_FLOORS = (3, 4, 5)
TUNING_BOSS_STAGE = "ro6_b_6"
CEREMONY_SCENE = "scene_ro6_end3_enter"

GODDESS_RELIC = "rogue_6_relic_final_4"
LIGHT_RELIC = "rogue_6_relic_final_5"
CULTURE_RELIC = "rogue_6_relic_final_6"
MASTER_KEY = "rogue_6_relic_cargo_13"
VILLAGE_SCENE, VILLAGE_MARK = "scene_ro6_chimera2_enter", "rogue_6_bubble_05"
VILLAGE_CHOICE = "choice_ro6_chimera2_1"
AUTOPSY_STAGE, AUTOPSY_MARK = "ro6_t_12", "rogue_6_bubble_04"
CULTURE_SCENE, CULTURE_MARK = "scene_ro6_sacrifice2_enter", "rogue_6_bubble_06"

# Choice of the ceremony: (relic handed over, effect on the boss).
CEREMONY_OFFERS = {
    "choice_ro6_end3_3": (GODDESS_RELIC, "rogue_6_chimera_weaken_1"),
    "choice_ro6_end3_4": (MASTER_KEY, "rogue_6_chimera_weaken_1"),
    "choice_ro6_end3_6": (CULTURE_RELIC, "rogue_6_chimera_weaken_3"),
    "choice_ro6_end3_7": (MASTER_KEY, "rogue_6_chimera_weaken_3"),
    "choice_ro6_end3_9": (LIGHT_RELIC, "rogue_6_chimera_weaken_2"),
    "choice_ro6_end3_10": (MASTER_KEY, "rogue_6_chimera_weaken_2"),
}
TUNING_SCENES = {
    VILLAGE_SCENE: (VILLAGE_CHOICE, "choice_ro6_chimera2_2"),
    "scene_ro6_chimera2_1": ("choice_leave",),
    "scene_ro6_chimera2_2": ("choice_leave",),
    CEREMONY_SCENE: ("choice_ro6_end3_1", "choice_ro6_end3_2"),
    "scene_ro6_end3_1": ("choice_ro6_end3_3", "choice_ro6_end3_4", "choice_ro6_end3_5"),
    "scene_ro6_end3_2": ("choice_leave",),
    "scene_ro6_end3_3": ("choice_ro6_end3_6", "choice_ro6_end3_7", "choice_ro6_end3_8"),
    "scene_ro6_end3_4": ("choice_ro6_end3_9", "choice_ro6_end3_10", "choice_ro6_end3_11"),
    "scene_ro6_end3_5": ("choice_leave",),
}


def autopsy_relic_rule():
    """(share of the wins in percent, rarity weights, options) of the relic row of the autopsy."""
    return economy("autopsy.relic_percent"), economy("autopsy.relic_rarity"), economy("autopsy.relic_options")


def missing_tuning_relics(expedition, relic_ids, *, floor):
    """The relics whose sources are marked on a new floor, once the beacon is found or on its way."""
    held = set(relic_ids)
    phase = (expedition or {}).get("phase")
    if floor not in TUNING_FLOORS or not (phase == "away" or phase == "returned" and EXPEDITION_RELIC in held):
        return set()
    return {GODDESS_RELIC, LIGHT_RELIC, CULTURE_RELIC} - held
