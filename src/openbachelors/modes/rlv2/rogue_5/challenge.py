"""rogue_5 岁的界园志异 investigation presets."""
from ..base import Investigation


KEPT_CANDLES = "rogue_5_challenge_09"  # 园外有天: leaving 岁兽残识 keeps the candles
# What its text changes in 是非境 [P], as arguments of build_sky.
SKY_SHAPES = {
    "rogue_5_challenge_02": {"replaced": ("SACRIFICE",)},
    "rogue_5_challenge_04": {"replaced": ("BATTLE", "BATTLE_HARD", "INCIDENT"), "outer": "none"},
    KEPT_CANDLES: {"outer": "full"},
}
SPRING = ("rogue_5_challenge_01", "rogue_5_challenge_02")
SUMMER = ("rogue_5_challenge_03", "rogue_5_challenge_04", "rogue_5_challenge_05")
AUTUMN = ("rogue_5_challenge_06", "rogue_5_challenge_07", "rogue_5_challenge_08")


def _relics(*names):
    return tuple(f"rogue_5_relic_{name}" for name in names)


def _gourd_life(change):
    """宝葫芦 and 铁葫芦 with this share more life; the client reads the row as that of 安硕鼷 for 雕伥."""
    return {"key": "char_attribute_mul", "blackboard": [
        {"key": "selector.char", "valueStr": "trap_223_dynbox|trap_224_dyrbox"},
        {"key": "selector.profession", "valueStr": "trap"},
        {"key": "max_hp", "value": change},
    ]}


# The text names no number; LOCAL: those which PRTS gives for 自闭 of rogue_4, whose text is the same.
FAST_HARD_ENEMIES = (
    {"key": "global_buff_normal", "blackboard": [
        {"key": "key", "valueStr": "enemy_def_down"}, {"key": "def", "value": 3},
    ]},
    {"key": "enemy_attribute_add", "blackboard": [{"key": "magic_resistance", "value": 30}]},
    {"key": "global_buff_normal", "blackboard": [
        {"key": "key", "valueStr": "enemy_move_speed_down"}, {"key": "move_speed", "value": 1.5},
    ]},
)

INVESTIGATIONS = {
    "rogue_5_challenge_01": Investigation(starting_relics=_relics("legacy_41"), battle_buffs=(_gourd_life(2),)),
    "rogue_5_challenge_02": Investigation(starting_relics=()),
    "rogue_5_challenge_03": Investigation(
        starting_relics=(), prerequisites=SPRING, battle_buffs=(_gourd_life(-0.5),),
    ),
    "rogue_5_challenge_04": Investigation(starting_relics=_relics("legacy_128"), prerequisites=SPRING),
    "rogue_5_challenge_05": Investigation(starting_relics=_relics("speg_3", "speg_4"), prerequisites=SPRING),
    "rogue_5_challenge_06": Investigation(
        starting_relics=_relics("speg_2", "speg_5", "speg_6"), prerequisites=SUMMER,
    ),
    "rogue_5_challenge_07": Investigation(starting_relics=(), prerequisites=SUMMER),
    "rogue_5_challenge_08": Investigation(starting_relics=(), prerequisites=SUMMER),
    KEPT_CANDLES: Investigation(starting_relics=_relics("explore_1", "explore_3"), prerequisites=AUTUMN),
    "rogue_5_challenge_10": Investigation(
        starting_relics=_relics("speg_2"), prerequisites=AUTUMN, battle_buffs=FAST_HARD_ENEMIES,
    ),
}
