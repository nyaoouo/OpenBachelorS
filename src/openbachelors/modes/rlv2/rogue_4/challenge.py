"""rogue_4 萨卡兹的无终奇语 investigation presets."""
from dataclasses import dataclass

from ..base import Investigation


SARKAZ_CURSES = "rogue_4_challenge_03"
SARKAZ_SACRIFICE_SCENE = "scene_ro4_sacrifice1_enter"
# The kinds of the tickets of the recruit groups which only an investigation offers.
RECRUIT_GROUPS = {
    "recruit_group_c9": ("warrior", "warrior_sp", "tank", "tank_sp"),
    "recruit_group_c10": ("support", "support_sp", "medic", "medic_sp"),
}
# Each group opens by any one investigation of the group before it.
IDEAS = ("rogue_4_challenge_01", "rogue_4_challenge_02")
KNOCKS = ("rogue_4_challenge_03", "rogue_4_challenge_04", "rogue_4_challenge_05")
TURNS = ("rogue_4_challenge_06", "rogue_4_challenge_07", "rogue_4_challenge_08")


@dataclass(frozen=True, kw_only=True)
class SarkazInvestigation(Investigation):
    """An investigation with 思绪 of its own at the start."""

    # the 思绪 in the bag at the start
    thoughts: tuple[str, ...] = ()
    # added to the 临界点 at the start
    more_limit: int = 0
    # percent of defence the enemies gain per region, beside `enemy_grade`
    defence_grade: int = 0


def relics(*names):
    return tuple(f"rogue_4_relic_{name}" for name in names)


def buff(effect, **fields):
    return {"key": effect, "blackboard": [
        {"key": name, "valueStr" if isinstance(value, str) else "value": value} for name, value in fields.items()
    ]}


def enemy_buff(key, **fields):
    return buff("global_buff_normal", key=key, **fields)


def leader_buff(key, **fields):
    return buff("global_buff_normal", key=key, **fields, **{"selector.enemy_level_type": "BOSS"})


# The amounts of the buffs, the hope and the 临界点 come from the pages of PRTS.
INVESTIGATIONS = {
    "rogue_4_challenge_01": SarkazInvestigation(
        starting_relics=relics("legacy_54", "legacy_53", "legacy_173"),
        enemy_grade=100,
        defence_grade=20,
        battle_buffs=(
            enemy_buff("enemy_max_hp_down", max_hp=0.25), enemy_buff("enemy_atk_down", atk=0.25),
            enemy_buff("enemy_def_down", **{"def": 0.5}),
        ),
    ),
    "rogue_4_challenge_02": SarkazInvestigation(
        starting_relics=relics("fight_4", "legacy_26"),
        thoughts=("rogue_4_fragment_F_08",),
        promotion_hope=12,
    ),
    SARKAZ_CURSES: SarkazInvestigation(
        starting_relics=relics("curse_1", "curse_3", "curse_4", "curse_5"),
        prerequisites=IDEAS,
        # only on the floors of a run begun before it had the ordinary ones
        scenes={SARKAZ_SACRIFICE_SCENE: {"choice_leave": 0}},
    ),
    "rogue_4_challenge_04": SarkazInvestigation(
        starting_relics=relics("fight_22"),
        thoughts=("rogue_4_fragment_D_08",) * 2,
        more_limit=77,  # 80 instead of 3
        prerequisites=IDEAS,
    ),
    "rogue_4_challenge_05": SarkazInvestigation(
        starting_relics=relics("fight_16"),
        prerequisites=IDEAS,
    ),
    "rogue_4_challenge_06": SarkazInvestigation(
        starting_relics=relics("legacy_176", "legacy_183"),
        prerequisites=KNOCKS,
    ),
    "rogue_4_challenge_07": SarkazInvestigation(
        starting_relics=relics("hand_5", "fight_19", "fight_2"),
        prerequisites=KNOCKS,
        battle_buffs=(buff("enemy_attribute_add", **{"def": 2000, "magic_resistance": 40}),),
    ),
    "rogue_4_challenge_08": SarkazInvestigation(
        starting_relics=relics("explore_7", "fight_18"),
        prerequisites=KNOCKS,
        battle_buffs=(leader_buff("enemy_max_hp_down", max_hp=5), leader_buff("enemy_atk_down", atk=5)),
    ),
    "rogue_4_challenge_09": SarkazInvestigation(
        starting_relics=relics("legacy_95", "legacy_73", "legacy_167"),
        prerequisites=TURNS,
    ),
    "rogue_4_challenge_10": SarkazInvestigation(
        starting_relics=relics("legacy_165", "legacy_87", "legacy_138"),
        prerequisites=TURNS,
    ),
    "rogue_4_challenge_11": SarkazInvestigation(
        starting_relics=relics("legacy_158", "res_6", "legacy_153"),
        prerequisites=TURNS,
        battle_buffs=(
            enemy_buff("enemy_def_down", **{"def": 3}),
            buff("enemy_attribute_add", magic_resistance=30),
            enemy_buff("enemy_move_speed_down", move_speed=1.5),
        ),
    ),
    "rogue_4_challenge_12": SarkazInvestigation(
        starting_relics=relics("explore_10", "res_16", "legacy_173"),
        prerequisites=TURNS,
    ),
}
