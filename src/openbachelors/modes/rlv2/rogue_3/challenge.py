"""rogue_3 探索者的银凇止境 investigation presets."""
from ..base import Investigation


BEGINNING = ("rogue_3_challenge_01",)
FATES = tuple(f"rogue_3_challenge_{number:02}" for number in range(2, 8))
TWISTS = ("rogue_3_challenge_08", "rogue_3_challenge_09", "rogue_3_challenge_10")


SAMI_MERCHANT = "rogue_3_challenge_03"
SAMI_SCOUT = "rogue_3_challenge_04"
SAMI_GUARD = "rogue_3_challenge_06"
SAMI_GUARD_BOSS = "ro3_b_6"
SAMI_INVESTIGATION_ENDING = "ro3_ending_c"
SAMI_TRAVELER = "rogue_3_challenge_07"
SAMI_TRAVELER_START_GROUP = "ro3_recruit_group_c1"
SAMI_TRAVELER_TICKET = "rogue_3_recruit_ticket_all"


def _relics(*names):
    return tuple(f"rogue_3_relic_{name}" for name in names)


def _buff(effect, **fields):
    return {"key": effect, "blackboard": [
        {"key": name, "valueStr" if isinstance(value, str) else "value": value} for name, value in fields.items()
    ]}


def _enemies(key, level, **fields):
    return _buff("global_buff_normal", key=key, **fields, **{"selector.enemy_level_type": level})


def _strong_leaders(factor):
    return (
        _enemies("enemy_max_hp_down", "BOSS", max_hp=factor), _enemies("enemy_atk_down", "BOSS", atk=factor),
        _enemies("enemy_def_down", "BOSS", **{"def": factor}),
    )


# The amounts of the buffs come from the page of PRTS.
INVESTIGATIONS = {
    "rogue_3_challenge_01": Investigation(starting_relics=_relics("legacy_30")),
    "rogue_3_challenge_02": Investigation(
        starting_relics=_relics("fight_19", "fight_20"), prerequisites=BEGINNING,
    ),
    SAMI_MERCHANT: Investigation(
        starting_relics=_relics("legacy_158", "res_1"), prerequisites=BEGINNING,
    ),
    SAMI_SCOUT: Investigation(
        starting_relics=_relics("res_11", "res_12"), prerequisites=BEGINNING,
    ),
    "rogue_3_challenge_05": Investigation(
        starting_relics=_relics("explore_6", "res_9"), prerequisites=BEGINNING,
    ),
    SAMI_GUARD: Investigation(
        starting_relics=(),
        prerequisites=BEGINNING,
        own_map=True,
        scenes={
            "scene_ro3_rest1_enter": {"choice_ro3_rest1_1": 3, "choice_ro3_rest1_3": 3, "choice_leave": 0},
            "scene_ro3_rest1_1": {"choice_leave": 0},
            "scene_ro3_rest1_3": {"choice_leave": 0},
        },
    ),
    SAMI_TRAVELER: Investigation(
        starting_relics=_relics("legacy_75", "legacy_78", "legacy_81"), prerequisites=BEGINNING,
    ),
    "rogue_3_challenge_08": Investigation(
        starting_relics=_relics("legacy_166", "legacy_167", "fight_25"),
        prerequisites=FATES, prerequisite_count=3,
        enemy_grade=3, battle_buffs=_strong_leaders(1.1),
    ),
    "rogue_3_challenge_09": Investigation(
        starting_relics=_relics("fight_10", "legacy_146"),
        prerequisites=FATES, prerequisite_count=3,
        enemy_grade=3,
        battle_buffs=(
            *_strong_leaders(1.1), _buff("char_attribute_add", attack_speed=50),
            _enemies("enemy_attack_speed_down", "NORMAL", attack_speed=50),
            _enemies("enemy_attack_speed_down", "ELITE", attack_speed=50),
        ),
    ),
    "rogue_3_challenge_10": Investigation(
        starting_relics=_relics("legacy_97", "legacy_99"),
        prerequisites=FATES, prerequisite_count=3,
        enemy_grade=3,
        battle_buffs=(
            *_strong_leaders(1.1),
            # one point in so many times the usual seconds is none
            _buff("level_cost_increase_time_mul", scale=1000000),
            _buff("global_buff_normal", key="rogue_5_enemy_killed_recover_cost", cost=5),
        ),
    ),
    "rogue_3_challenge_11": Investigation(
        starting_relics=_relics("res_10", "explore_1", "explore_2"),
        prerequisites=TWISTS, enemy_grade=6, battle_buffs=_strong_leaders(1.2),
    ),
    "rogue_3_challenge_12": Investigation(
        starting_relics=(), prerequisites=TWISTS, enemy_grade=6, battle_buffs=_strong_leaders(1.2),
    ),
    "rogue_3_challenge_13": Investigation(
        starting_relics=_relics("fight_22", "legacy_62", "explore_5"),
        prerequisites=TWISTS, enemy_grade=6, battle_buffs=_strong_leaders(1.2),
    ),
}
