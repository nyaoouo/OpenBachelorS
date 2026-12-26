from ....util import run_random as random
from ...run_economy import economy
from .progress import _record_v2_craft_units, record_v2_achievement
from .rare_animals import PREY, rare_animal
from .rift_registry import REVEAL_TARGET, Rift
from .variant_rift_map import VARIANT_TARGET_RAID_ID


HUNT_RIFT_ID = "hunt_dungeon_1"
HUNT_RIFT_MAP_ID = "sandbox_1_hunt_normal_1"
HUNT_RIFT_TARGET_STAGE = "sandbox_1_104"
HUNT_RIFT_TARGET_TYPE = 6
HUNT_RIFT_TARGET_UID = 1
# The prey of each raid group: its enemy and the number of its captured item.
HUNT_PREY = {
    "xbcas_prey": ("enemy_7051_xbcas", 24),
    "xbsmi_prey": ("enemy_7054_xbsmi", 21),
    "xbrok_prey": ("enemy_7057_xbrok", 22),
}
MAX_DAYS = 5

HUNT_RIFT_FIRST_GIFT = (
    ("sandbox_1_food_52", 1),
    ("sandbox_1_tactical_43", 3),
    ("sandbox_1_tactical_35", 5),
    ("sandbox_1_tactical_36", 5),
    ("sandbox_1_stamina", 8),
)

_LOW_PRESSURE_RUNES = ("sandbox_1_hunt_difficulty_0", "sandbox_1_hunt_difficulty_0a")
_FOODS = tuple(f"food_{number}" for number in range(45, 53))
# The groups of items which `rift.hunt_groups` names.
_GROUPS = {
    "drop": ("drop",), "flower": ("flower",), "parts": ("beak", "shell", "drop"), "herbs": ("dragon", "snake", "flower"),
    "essences": ("puree", "alcohol", "mud", "wings"), "foods": _FOODS, "rare_foods": _FOODS[2:],
    "food_45": ("food_45",), "food_46": ("food_46",),
}


def hunt_rift_reservation():
    return {
        "rift": HUNT_RIFT_ID, "map": HUNT_RIFT_MAP_ID,
        "mainTarget": "prey_hunt_1", "subTarget": "",
        "climate": "sandbox_1_climate_02", "terrain": "sandbox_1_landscape_01",
        "enemy": "sandbox_1_enemy_none", "effect": "", "difficulty": "hunt_difficulty_0", "team": "",
    }


def hunt_rift_prey(level):
    prey = economy("rift.hunt_prey")[level]
    return random.choice(prey) if len(prey) > 1 else prey[0]


def place_hunt_prey(dungeon):
    """Turn the prey raid of a hunting rift into the rare animal that the client draws and reports."""
    raids = dungeon["enemy"]["enemyRush"]
    if VARIANT_TARGET_RAID_ID not in raids or raids[VARIANT_TARGET_RAID_ID]["groupKey"] not in HUNT_PREY:
        return
    raid = raids[VARIANT_TARGET_RAID_ID]
    if raid["enemy"][0][0]:
        group = raid["groupKey"]
        enemy = HUNT_PREY[group][0]
        leaders = raid["boss"] if "boss" in raid else {}
        health = {"health": leaders[enemy]["hpRatio"]} if enemy in leaders else {}
        if "rareAnimal" not in dungeon["enemy"]:
            dungeon["enemy"]["rareAnimal"] = {}
        dungeon["enemy"]["rareAnimal"][VARIANT_TARGET_RAID_ID] = rare_animal(
            PREY, enemy, group, raid["path"][0], days=dungeon["map"]["season"]["remain"], source=HUNT_RIFT_ID,
            found=True, **health,
        )
    del raids[VARIANT_TARGET_RAID_ID]


def hunt_prey(dungeon, node_id):
    """Return the prey if it waits on this block."""
    enemy = dungeon["enemy"]
    if "rareAnimal" not in enemy or VARIANT_TARGET_RAID_ID not in enemy["rareAnimal"]:
        return
    prey = enemy["rareAnimal"][VARIANT_TARGET_RAID_ID]
    if prey["src"]["id"] == HUNT_RIFT_ID and prey["path"][0] == node_id:
        return prey


def hunt_rift_target_result(rows, expected_uid, *, enemy, won, hunted=None, dropped=None):
    if not won:
        return False
    if isinstance(rows, dict) or not rows:
        # Captures are checked separately against the current launcher and active raid.
        if rows:
            return False
        # The client does not list the prey of a raid as hunted: only its drop tells that it fell.
        if isinstance(dropped, dict) and type(dropped.get(enemy)) is int and dropped[enemy] > 0:
            return True
        return isinstance(hunted, list) and hunted in ([str(expected_uid)], [enemy])
    if not isinstance(rows, list) or len(rows) != 1 or not isinstance(rows[0], dict):
        return None
    row = rows[0]
    uid = row.get("uid")
    if type(uid) is not int or uid != expected_uid or row.get("enemyId") != enemy:
        return None
    outcome = row.get("outcome")
    if outcome not in ("defeated", "alive"):
        return None
    return outcome == "defeated"


def launcher_supplied(state):
    """Whether the hunting blocks of the rift hold a 追猎发射台 of their own."""
    return state.get("rift") == HUNT_RIFT_ID and state["difficultyLevel"] <= 1


def hunt_rift_runes(level):
    if type(level) is not int or not 0 <= level <= 7:
        return None
    # n0 and n3 select mutually exclusive spawn groups. 0a adds the launcher and +40% stats.
    if level < 3:
        return _LOW_PRESSURE_RUNES[:1] if level == 2 else _LOW_PRESSURE_RUNES
    return tuple(f"sandbox_1_hunt_difficulty_{n}" for n in (1, 3, 4, 5, 6, 7) if n <= level)


def hunt_rift_award(level, *, core_complete, legacy=False):
    if hunt_rift_runes(level) is None:
        return None
    resource, count, low, high, compensation, score = economy("rift.hunt_awards")[level]
    if not core_complete:
        return [{"id": "sandbox_1_gold", "count": compensation}], 0
    items = [
        {"id": "sandbox_1_preserve", "count": low if legacy else random.randint(low, high)},
        {"id": "sandbox_1_" + resource, "count": count},
    ]
    if legacy:
        return items, score

    for group, minimum, maximum in economy("rift.hunt_groups")[level]:
        amount = random.randint(minimum, maximum)
        if amount:
            items.append({"id": "sandbox_1_" + random.choice(_GROUPS[group]), "count": amount})
    return items, score


def _sub_targets(map_id):
    if map_id == HUNT_RIFT_MAP_ID:
        return (REVEAL_TARGET, "sandbox_1_subquest_07")
    return (REVEAL_TARGET,)


def _pressed(level):
    resources = [number for pressure, number in ((2, 97), (4, 3), (6, 4)) if level >= pressure]
    return int(level == 7), resources


def _built(dungeon, detail):
    from .encounters import add_rift_encounter

    add_rift_encounter(dungeon, detail)
    place_hunt_prey(dungeon)


def _target_cleared(world, raid, output, *, won, retreat, dropped):
    death_rows = output.get("uniEnemyDeathDetail")
    cleared = hunt_rift_target_result(
        death_rows, HUNT_RIFT_TARGET_UID, enemy=HUNT_PREY[raid["groupKey"]][0],
        won=won, hunted=output.get("huntedUniEnemies"), dropped=dropped,
    )
    if cleared:
        _record_v2_craft_units(world, "beastsBeaten", 1)
    return cleared


def _cleared(world, state):
    if state["difficultyLevel"] == 7:
        record_v2_achievement(world, "achieve_3_32")
    if "capture" in state:
        _record_v2_craft_units(world, "beastsCaught", 1)


ENTRY = Rift(
    id=HUNT_RIFT_ID, reservation=hunt_rift_reservation,
    order_answers=(("order_rift_hunt", ("1.1", "1.2")), ("order_rift_hunt_temp1", ("1.1", "1.2"))),
    hunting=True, target_stage=HUNT_RIFT_TARGET_STAGE, target_type=HUNT_RIFT_TARGET_TYPE, raid_group=hunt_rift_prey,
    prey=HUNT_PREY, sub_targets=_sub_targets, runes=hunt_rift_runes, award=hunt_rift_award,
    sub_reward="preyQuestRewardId", pressed=_pressed, built=_built, target_cleared=_target_cleared,
    cleared=_cleared,
)
