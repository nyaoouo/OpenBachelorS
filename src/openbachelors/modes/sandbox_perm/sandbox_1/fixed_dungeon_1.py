from functools import partial

from .raids import active_raids
from .rift_map import build_rift_dungeon, rift_raid
from .rift_registry import Rift, fixed_reservation


FIXED_RIFT_ID = "fixed_dungeon_1"
FIXED_RIFT_MAP_ID = "sandbox_1_rift_fixed_1"
FIXED_RIFT_ORDER_NODE = "n4121"
FIXED_RIFT_TARGET_NODE = "n6863"
FIXED_RIFT_TARGET_STAGE = "sandbox_1_23"
FIXED_RIFT_RAID_ID = "er_1"
FIXED_RIFT_RAID_GROUP = "turtle_god"
MAX_DAYS = 3

_NODES = (
    ("n4542", 32, 14, 0, 0),
    ("n6863", 23, 7, 90, 1),
    ("n6466", 79, 3, 160, 2),
    ("n2302", 74, 3, 50, 1),
    ("n87D2", 75, 3, 0, 2),
    ("n239C", 73, 3, -32, 1),
    ("n2491", 67, 7, 170, 3),
    ("n70E8", 12, 6, -17, 3),
)
_EDGES = (
    ("n4542", "n6863"),
    ("n4542", "n239C"),
    ("n4542", "n2302"),
    ("n6863", "n6466"),
    ("n6863", "n87D2"),
    ("n6863", "n2302"),
    ("n6466", "n2491"),
    ("n87D2", "n70E8"),
)


def build_fixed_rift_dungeon(min_distances):
    raid = rift_raid(FIXED_RIFT_ID, FIXED_RIFT_RAID_GROUP, [FIXED_RIFT_TARGET_NODE], (1,))
    return build_rift_dungeon(
        FIXED_RIFT_MAP_ID, _NODES, _EDGES, min_distances, max_days=MAX_DAYS, raids={FIXED_RIFT_RAID_ID: raid},
    )


def fixed_rift_has_target_witness(drop_counts, *, won, retreat):
    amount = drop_counts.get("sandbox_1_ttlmeat")
    return (won or retreat) and type(amount) is int and amount == 2


def fixed_rift_award(*, core_complete):
    if not core_complete:
        return [], 0
    return [
        {"id": "sandbox_1_dimensioncoin", "count": 10},
        {"id": "sandbox_1_condiment", "count": 1},
        {"id": "sandbox_1_gold", "count": 100},
    ], 1000


def _build(detail, state, min_distances):
    return build_fixed_rift_dungeon(min_distances)


def _raid_battle(world, rift, dungeon, attempt, output, *, won, retreat):
    raids = dungeon["enemy"]["enemyRush"]
    raid_ids = attempt["raidIds"]
    node_id = attempt["node"]
    before = sum(row[0] for uid in raid_ids for _, row in raids[uid]["enemy"])
    after = before
    drops = output.get("entityDroppedThisLevel")
    if (
        not rift["coreComplete"] and node_id == FIXED_RIFT_TARGET_NODE
        and attempt["stageId"] == FIXED_RIFT_TARGET_STAGE
        and FIXED_RIFT_RAID_ID in raid_ids
        and raids[FIXED_RIFT_RAID_ID]["groupKey"] == FIXED_RIFT_RAID_GROUP
        and FIXED_RIFT_RAID_ID in active_raids(dungeon, node_id)
        and isinstance(drops, dict) and fixed_rift_has_target_witness(drops, won=won, retreat=retreat)
    ):
        raid = raids[FIXED_RIFT_RAID_ID]
        raid["enemy"] = [[0, 1]]
        raid["state"] = 1
        rift["coreComplete"] = True
        world.theme["riftInfo"]["gameInfo"]["mainProgress"] = [1, 1]
        after -= 1
    return [before, after], False


ENTRY = Rift(
    id=FIXED_RIFT_ID,
    reservation=partial(fixed_reservation, FIXED_RIFT_ID, FIXED_RIFT_MAP_ID, "wild_hunt_2"),
    state_key="opening_reclamation_v2_fixed_rift", order=(FIXED_RIFT_ORDER_NODE, "sandbox_1_02"),
    map_id=FIXED_RIFT_MAP_ID, build=_build, clear_award=fixed_rift_award, raid_battle=_raid_battle,
)
