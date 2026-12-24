PROFESSIONS = "warrior|sniper|tank|medic|support|caster|special|pioneer"
PREFIX = "rogue_4_fragment_F_"


def _buff(key, **fields):
    return {
        "key": key,
        "blackboard": [
            {"key": name, "value": 0.0, "valueStr": value} if isinstance(value, str)
            else {"key": name, "value": float(value), "valueStr": None}
            for name, value in fields.items()
        ],
    }


# Effects with a battle buff shape the V079 relic table already uses for the same wording.
BATTLE_BUFFS = {
    "02": _buff("char_attribute_add", attack_speed=35),
    "05": _buff("char_attribute_add", **{"selector.profession": PROFESSIONS, "base_force_level": 2}),
    "07": _buff("char_attribute_add", **{"selector.profession": PROFESSIONS, "base_force_level": 1}),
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
}
GOLD_BONUS = {"17": 0.5, "18": 1.0}
EXTRA_INSPIRATION = "06"
SUPPORTED = {*BATTLE_BUFFS, *GOLD_BONUS, EXTRA_INSPIRATION}


def _suffix(item_id):
    return item_id.removeprefix(PREFIX) if item_id.startswith(PREFIX) else None


def inspiration_supported(item_id):
    return _suffix(item_id) in SUPPORTED


def inspiration_buffs(item_id):
    buff = BATTLE_BUFFS.get(_suffix(item_id))
    return [buff] if buff is not None else []


def gold_bonus(item_id):
    return GOLD_BONUS.get(_suffix(item_id), 0.0)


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
