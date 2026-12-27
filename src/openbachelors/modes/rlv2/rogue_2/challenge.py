"""rogue_2 水月与深蓝之树 investigation presets."""
from ..base import Investigation


WATER_HEALING = "rogue_2_challenge_10"
# 深度排异: investigation -> the one kind of 排异反应 of its runs.
DEEP_REJECTION = {
    "rogue_2_challenge_01": "rogue_2_mutation_7",
    "rogue_2_challenge_02": "rogue_2_mutation_8",
    "rogue_2_challenge_03": "rogue_2_mutation_5",
    "rogue_2_challenge_04": "rogue_2_mutation_6",
}
# 倾听呼唤: investigation -> (the 启示 its runs start with, how many random ones beside them).
LISTENING = {
    "rogue_2_challenge_05": ((), 0),
    "rogue_2_challenge_06": (("rogue_2_virtue_12",), 0),
    "rogue_2_challenge_07": (("rogue_2_virtue_13",), 1),
    "rogue_2_challenge_08": ((), 4),
}


INVESTIGATIONS = {
    "rogue_2_challenge_01": Investigation(starting_relics=("rogue_2_relic_fight_124",)),
    "rogue_2_challenge_02": Investigation(
        starting_relics=("rogue_2_relic_grace_50", "rogue_2_relic_grace_51"),
        prerequisites=("rogue_2_challenge_01",),
    ),
    "rogue_2_challenge_03": Investigation(
        starting_relics=("rogue_2_relic_fight_113", "rogue_2_relic_fight_114"),
        prerequisites=("rogue_2_challenge_02",),
    ),
    "rogue_2_challenge_04": Investigation(
        starting_relics=("rogue_2_relic_grace_59",),
        prerequisites=("rogue_2_challenge_03",),
    ),
    "rogue_2_challenge_05": Investigation(starting_relics=("rogue_2_relic_grace_61",)),
    "rogue_2_challenge_06": Investigation(
        starting_relics=("rogue_2_relic_fight_12",),
        prerequisites=("rogue_2_challenge_05",),
    ),
    "rogue_2_challenge_07": Investigation(
        starting_relics=("rogue_2_relic_fight_65", "rogue_2_relic_fight_67"),
        prerequisites=("rogue_2_challenge_06",),
    ),
    "rogue_2_challenge_08": Investigation(
        starting_relics=("rogue_2_relic_fight_122", "rogue_2_relic_fight_145", "rogue_2_relic_fight_146"),
        prerequisites=("rogue_2_challenge_07",),
    ),
    "rogue_2_challenge_09": Investigation(
        starting_relics=("rogue_2_relic_fight_84", "rogue_2_relic_fight_81", "rogue_2_relic_fight_133"),
    ),
    WATER_HEALING: Investigation(
        starting_relics=("rogue_2_relic_fight_130", "rogue_2_relic_fight_104", "rogue_2_relic_fight_29"),
        prerequisites=("rogue_2_challenge_09",),
    ),
    "rogue_2_challenge_11": Investigation(
        starting_relics=("rogue_2_relic_fight_85", "rogue_2_relic_fight_78", "rogue_2_relic_fight_80"),
        prerequisites=(WATER_HEALING,),
    ),
    "rogue_2_challenge_12": Investigation(
        starting_relics=("rogue_2_relic_fight_83", "rogue_2_relic_fight_70", "rogue_2_relic_fight_69"),
        prerequisites=("rogue_2_challenge_11",),
    ),
}
