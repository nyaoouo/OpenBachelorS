from ....util import run_random as random
from ...run_economy import economy
from .fixed_dungeon_1 import TURTLE_PREY, fixed_rift_has_target_witness
from .progress import record_v2_achievement
from .rift_registry import UPGRADE_TARGET, Rift


RANDOM_RIFT_ID = "random_dungeon_1"
RANDOM_RIFT_MAP_ID = "sandbox_1_rift_normal_1"
RANDOM_RIFT_TARGET_STAGE = "sandbox_1_23"
RANDOM_RIFT_TARGET_TYPE = 7
RANDOM_RIFT_MAX_DAYS = 3
RANDOM_RIFT_RAID_GROUP = "turtle_god"
# 对决 uses the stages with the leader in their waves, including the three _t variants.
_DUELS = {
    "boss_hunt_1": "sandbox_1_82", "boss_hunt_2": "sandbox_1_21", "boss_hunt_3": "sandbox_1_22",
    "boss_hunt_5": "sandbox_1_84", "boss_hunt_6": "sandbox_1_23", "boss_hunt_7": "sandbox_1_19",
    "boss_hunt_8": "sandbox_1_18", "boss_hunt_9": "sandbox_1_83", "boss_hunt_10": "sandbox_1_20",
}


def random_rift_reservation():
    return {
        "rift": RANDOM_RIFT_ID, "map": RANDOM_RIFT_MAP_ID,
        "mainTarget": "wild_hunt_2", "subTarget": "",
        "climate": "sandbox_1_climate_01", "terrain": "sandbox_1_landscape_01",
        "enemy": "sandbox_1_enemy_none", "effect": "",
        "difficulty": "difficulty_0", "team": "",
    }


def random_rift_target_cleared(drop_counts, *, won, retreat):
    return fixed_rift_has_target_witness(drop_counts, won=won, retreat=retreat)


def random_rift_runes(level):
    if type(level) is not int or not 0 <= level <= 7:
        return None
    # Pressure 3 changes drink extraction. Apply the flat cost before the multiplier.
    return tuple(f"sandbox_1_dungeon_difficulty_{n}" for n in (1, 2, 4, 5, 7, 6) if n <= level)


def random_rift_award(level, *, core_complete, legacy=False):
    if random_rift_runes(level) is None:
        return None
    if not core_complete:
        items = [{"id": "sandbox_1_gold", "count": economy("rift.random_failed_gold")[level]}]
        if meat := economy("rift.random_failed_meats").get(level):
            items.append({"id": "sandbox_1_" + meat[0], "count": meat[1]})
        return items, 0

    lo, hi = economy("rift.random_diamonds")[level]
    diamond = lo if legacy else random.randint(lo, hi)
    lo, hi = economy("rift.random_condiments")[level]
    condiment = lo if legacy or lo == hi else random.randint(lo, hi)
    items = [
        {"id": "sandbox_1_dimensioncoin", "count": economy("rift.random_coins")[level]},
        {"id": "sandbox_1_diamond", "count": diamond},
        {"id": "sandbox_1_condiment", "count": condiment},
    ]
    if meat := economy("rift.random_meats").get(level):
        items.append({"id": "sandbox_1_" + meat[0], "count": meat[1]})
    materials = economy("rift.random_materials").get(level)
    if materials and diamond != 5:
        item, count = materials[0] if legacy else random.choice(materials)
        items.append({"id": "sandbox_1_" + item, "count": count})
    return items, economy("rift.random_scores")[level]


def _raid_group(level):
    return RANDOM_RIFT_RAID_GROUP


def _sub_targets(map_id):
    return ("sandbox_1_subquest_02", "sandbox_1_subquest_03", UPGRADE_TARGET)


def _target_cleared(world, raid, output, *, won, retreat, dropped):
    drops = output.get("entityDroppedThisLevel")
    return isinstance(drops, dict) and random_rift_target_cleared(drops, won=won, retreat=retreat)


def _cleared(world, state):
    record_v2_achievement(world, "achieve_3_16")
    if state["difficultyLevel"] == 6:
        record_v2_achievement(world, "achieve_3_17")


def _drink_energy(state, energy):
    return energy * 7 // 10 if state["difficultyLevel"] >= 3 else energy


ENTRY = Rift(
    id=RANDOM_RIFT_ID, reservation=random_rift_reservation,
    order_answers=(("order_rift_random", ("1.1", "1.2")),),
    target_stage=RANDOM_RIFT_TARGET_STAGE, target_type=RANDOM_RIFT_TARGET_TYPE, raid_group=_raid_group,
    prey=TURTLE_PREY, duels=_DUELS, sub_targets=_sub_targets, runes=random_rift_runes,
    award=random_rift_award, sub_reward="subTargetRewardId", target_cleared=_target_cleared, cleared=_cleared,
    drink_energy=_drink_energy,
)
