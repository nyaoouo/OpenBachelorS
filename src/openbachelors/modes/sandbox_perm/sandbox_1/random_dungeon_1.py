from ....util import run_random as random
from .fixed_dungeon_1 import fixed_rift_has_target_witness
from .progress import record_v2_achievement
from .rift_registry import UPGRADE_TARGET, Rift


RANDOM_RIFT_ID = "random_dungeon_1"
RANDOM_RIFT_MAP_ID = "sandbox_1_rift_normal_1"
RANDOM_RIFT_TARGET_STAGE = "sandbox_1_23"
RANDOM_RIFT_TARGET_TYPE = 7
RANDOM_RIFT_MAX_DAYS = 3
RANDOM_RIFT_RAID_GROUP = "turtle_god"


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
        items = [{"id": "sandbox_1_gold", "count": min(100, 40 + 10 * level)}]
        if level >= 3:
            meat = ("crab", "crab", "venison", "beef", "beef")[level - 3]
            items.append({"id": "sandbox_1_" + meat, "count": 2})
        return items, 0

    # PRTS 沙洲遗闻/陌域, revision 434001. The table previews groups but omits weights.
    lo, hi = ((1, 2), (2, 2), (2, 3), (2, 3), (3, 4), (3, 4), (4, 4), (4, 5))[level]
    diamond = lo if legacy else random.randint(lo, hi)
    condiment = (1, 2, 3, 3, 3, 3, 4, 4)[level]
    if level == 0 and not legacy:
        condiment = random.randint(1, 2)
    items = [
        {"id": "sandbox_1_dimensioncoin", "count": min(40, 16 + 4 * level)},
        {"id": "sandbox_1_diamond", "count": diamond},
        {"id": "sandbox_1_condiment", "count": condiment},
    ]
    if level >= 2:
        meat = ("crab", "venison", "venison", "beef", "supermeat", "supermeat")[level - 2]
        items.append({"id": "sandbox_1_" + meat, "count": 1 if level >= 6 else 3})
    if level and diamond != 5:
        resources = (
            (("wood", 10), ("stone", 5), ("water", 10)),
            (("wood", 12), ("water", 12)),
            (("stone", 7), ("water", 14)),
            (("iron", 4), ("stone", 8)),
            (("iron", 5), ("stone", 9)),
            (("iron", 5), ("stone", 10)),
        )[min(level, 6) - 1]
        item, count = resources[0] if legacy else random.choice(resources)
        items.append({"id": "sandbox_1_" + item, "count": count})
    return items, (960, 1200, 1440, 1680, 1920, 2160, 1920, 2400)[level]


def _raid_group(level):
    return RANDOM_RIFT_RAID_GROUP


def _sub_targets(map_id):
    return ("sandbox_1_subquest_03", UPGRADE_TARGET)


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
    prey={RANDOM_RIFT_RAID_GROUP: ("enemy_7020_xbtor", 27)}, sub_targets=_sub_targets, runes=random_rift_runes,
    award=random_rift_award, sub_reward=("subTargetRewardId", 1), target_cleared=_target_cleared, cleared=_cleared,
    drink_energy=_drink_energy,
)
