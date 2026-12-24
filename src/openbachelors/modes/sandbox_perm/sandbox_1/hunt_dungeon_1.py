from ....util import run_random as random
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
# Runes strengthen 游砂兽 from pressure 4 and 香草翼兽 from 6; the rest follows player reports, as no table says
# which prey a pressure brings.
_PREY_BY_LEVEL = (
    ("xbcas_prey",), ("xbcas_prey",), ("xbcas_prey", "xbrok_prey"),
    *(("xbrok_prey", "xbsmi_prey"),) * 5,
)
MAX_DAYS = 5

HUNT_RIFT_FIRST_GIFT = (
    ("sandbox_1_food_52", 1),
    ("sandbox_1_tactical_43", 3),
    ("sandbox_1_tactical_35", 5),
    ("sandbox_1_tactical_36", 5),
    ("sandbox_1_stamina", 8),
)

_LOW_PRESSURE_RUNES = ("sandbox_1_hunt_difficulty_0", "sandbox_1_hunt_difficulty_0a")
_LEVEL_AWARDS = (
    ("wood", 10, 1, 1, 25, 960),
    ("wood", 16, 1, 2, 40, 1200),
    ("stone", 10, 1, 2, 50, 1440),
    ("stone", 12, 2, 3, 60, 1680),
    ("stone", 14, 2, 3, 70, 1920),
    ("iron", 8, 3, 4, 80, 2160),
    ("iron", 9, 3, 4, 90, 1920),
    ("iron", 10, 4, 4, 100, 2400),
)


def hunt_rift_reservation():
    return {
        "rift": HUNT_RIFT_ID, "map": HUNT_RIFT_MAP_ID,
        "mainTarget": "prey_hunt_1", "subTarget": "",
        "climate": "sandbox_1_climate_02", "terrain": "sandbox_1_landscape_01",
        "enemy": "sandbox_1_enemy_none", "effect": "", "difficulty": "hunt_difficulty_0", "team": "",
    }


def hunt_rift_prey(level):
    prey = _PREY_BY_LEVEL[level]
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
    if type(level) is not int or not 0 <= level < len(_LEVEL_AWARDS):
        return None
    # n0 and n3 select mutually exclusive spawn groups. 0a adds the launcher and +40% stats.
    if level < 3:
        return _LOW_PRESSURE_RUNES[:1] if level == 2 else _LOW_PRESSURE_RUNES
    return tuple(f"sandbox_1_hunt_difficulty_{n}" for n in (1, 3, 4, 5, 6, 7) if n <= level)


def hunt_rift_award(level, *, core_complete, legacy=False):
    if hunt_rift_runes(level) is None:
        return None
    resource, count, low, high, compensation, score = _LEVEL_AWARDS[level]
    if not core_complete:
        return [{"id": "sandbox_1_gold", "count": compensation}], 0
    items = [
        {"id": "sandbox_1_preserve", "count": low if legacy else random.randint(low, high)},
        {"id": "sandbox_1_" + resource, "count": count},
    ]
    if legacy:
        return items, score

    # PRTS 沙洲遗闻/陌域, revision 434001. Sample each group once, with local uniform weights.
    def add(pool, minimum, maximum):
        amount = random.randint(minimum, maximum)
        if amount:
            items.append({"id": "sandbox_1_" + random.choice(pool), "count": amount})

    if not level:
        add(("drop",), 0, 1)
        add(("flower",), 0, 1)
    else:
        minimum = 2 if level == 7 else int(level >= 2)
        add(("beak", "shell", "drop"), minimum, 2 if level >= 3 else 1)
        add(("dragon", "snake", "flower"), minimum, 2 if level >= 4 else 1)
    if level >= 3:
        add(("puree", "alcohol", "mud", "wings"), int(level >= 6), 1)
        foods = tuple(f"food_{n}" for n in range(45, 53))
        if level == 7:
            add(foods[2:], 1, 1)
            add(("food_45",), 0, 1)
            add(("food_46",), 0, 1)
        else:
            add(foods, 0, 1)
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
    sub_reward=("preyQuestRewardId", 10), pressed=_pressed, built=_built, target_cleared=_target_cleared,
    cleared=_cleared,
)
