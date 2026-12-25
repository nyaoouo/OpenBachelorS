PROFESSIONS = "warrior|sniper|tank|medic|support|caster|special|pioneer"
PREFIX = "rogue_4_fragment_F_"


def _buff(effect, /, **fields):
    return {
        "key": effect,
        "blackboard": [
            {"key": name, "value": 0.0, "valueStr": value} if isinstance(value, str)
            else {"key": name, "value": float(value), "valueStr": None}
            for name, value in fields.items()
        ],
    }


def _global(key, **fields):
    return _buff("global_buff_normal", key=key, **fields)


# Buff keys and templates of the official tables; the amounts are those of the item texts.
BATTLE_BUFFS = {
    "01": _global("damage_block[stack]"),
    "02": _buff("char_attribute_add", attack_speed=35),
    "03": _global("rogue_2_camouflage", **{"selector.buildable": "ranged"}),
    "04": _global(
        "rogue_3_atk_speed_boost[when_take_dmg]", attack_speed=50, duration=5,
        **{"selector.buildable": "melee", "selector.profession": PROFESSIONS},
    ),
    "05": _buff("char_attribute_add", **{"selector.profession": PROFESSIONS, "base_force_level": 2}),
    "07": _buff("char_attribute_add", **{"selector.profession": PROFESSIONS, "base_force_level": 1}),
    "08": _buff("level_hidden_group_enable", key="hidden_door"),
    "09": _buff("level_char_limit_add", value=1),
    "10": _buff("char_attribute_mul", max_hp=0.15),
    "11": _buff("char_attribute_mul", max_hp=0.3),
    "12": _buff("char_attribute_mul", atk=0.1),
    "13": _buff("char_attribute_mul", atk=0.2),
    "14": _buff("char_attribute_mul", atk=0.3, max_hp=0.5),
    "19": _buff("char_attribute_add", attack_speed=15),
    "20": _buff("char_attribute_mul", **{"selector.profession": PROFESSIONS, "respawn_time": -0.2}),
    "21": _buff("char_attribute_add", cost=-2),
    "22": _buff("char_attribute_add", cost=-3),
    # The form of rogue_5_relic_custog_3, without its melee and profession selectors.
    "23": _global("character_trigger_heal_limit_time", duration=20, hp_ratio=0.02),
    "24": _global("character_trigger_heal_limit_time", duration=20, hp_ratio=0.05),
    "25": _buff(
        "char_attribute_mul", max_hp=-0.5,
        **{"selector.profession": "trap", "selector.char": "trap_760_skztzs"},
    ),
    "26": _buff(
        "char_random_target_attribute", cnt=3,
        **{
            "multiplier@def": 0.5, "addition@attack_speed": 100, "addition@magic_resistance": 25,
            "selector.profession": PROFESSIONS,
        },
    ),
    "27": _buff("level_hidden_group_enable", key="box_1"),
    "28": _buff("level_hidden_group_enable", key="box_3"),
    "29": _buff("level_hidden_group_enable", key="hidden_window"),
    "30": _global("rogue_4_addon_element_dmg", ep_damage_ratio=0.05),
    "31": _global("rogue_4_dmg_during_abnormal_states", ep_damage=200, interval=1),
}
# Paid by the server with the battle reward.
GOLD_BONUS = {"17": 0.5, "18": 1.0}
EXPERIENCE_BONUS = {"15": 0.25, "16": 0.5}
EXTRA_INSPIRATION = "06"
SUPPORTED = {*BATTLE_BUFFS, *GOLD_BONUS, *EXPERIENCE_BONUS, EXTRA_INSPIRATION}


def _suffix(item_id):
    return item_id.removeprefix(PREFIX) if item_id and item_id.startswith(PREFIX) else None


def inspiration_supported(item_id):
    return _suffix(item_id) in SUPPORTED


def inspiration_buffs(item_id):
    buff = BATTLE_BUFFS.get(_suffix(item_id))
    return [buff] if buff is not None else []


def gold_bonus(item_id):
    return GOLD_BONUS.get(_suffix(item_id), 0.0)


def experience_bonus(item_id):
    return EXPERIENCE_BONUS.get(_suffix(item_id), 0.0)


def prepare_battle_earn(item_id):
    """The battle pay rule of an experience inspiration, or None."""
    bonus = experience_bonus(item_id)
    if not bonus:
        return None

    def prepare_earn(game, inventory, stage_id):
        return lambda experience, gold: (experience + int(experience * bonus), gold)

    return prepare_earn


def gives_extra_inspiration(item_id):
    return _suffix(item_id) == EXTRA_INSPIRATION


def sarkaz_use_inspiration(fragments, index):
    """Only a supported unused inspiration can be used; it replaces any active one."""
    if index not in fragments:
        return None
    piece = fragments[index]
    if piece["used"] or not inspiration_supported(piece["id"]):
        return None
    return {"usedIds": [index], "spentWeight": piece["weight"], "inspiration": {"instId": index, "id": piece["id"]}}
