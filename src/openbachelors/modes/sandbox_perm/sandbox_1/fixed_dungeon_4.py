from functools import partial

from .rift_map import build_rift_dungeon, group_counts, rift_raid
from .rift_registry import Rift, fixed_award, fixed_reservation


FIXED_RIFT4_ID = "fixed_dungeon_4"
FIXED_RIFT4_MAP_ID = "sandbox_1_rift_fixed_4"
FIXED_RIFT4_ORDER_NODE = "nCC82"
FIXED_RIFT4_ORDER_STAGE = "sandbox_1_01"
FIXED_RIFT4_CENTER_NODE = "nEBAE"
FIXED_RIFT4_TARGET_NODE = "nD759"
FIXED_RIFT4_RAID_ID = "er_1"
FIXED_RIFT4_RAID_GROUP = "messenger_group"
FIXED_RIFT4_MESSENGERS = 3
MAX_DAYS = 6

_NODES = (
    ("nEBAE", 32, 14, 0, 0),
    ("nD759", 65, 4, 20, 1),
    ("n0EFD", 79, 3, -55, 1),
    ("n6779", 45, 5, 80, 1),
    ("nA136", 17, 3, 40, 2),
    ("n53E2", 24, 2, 37, 3),
    ("n0567", 1, 5, -38, 2),
    ("nBA4C", 67, 7, -146, 2),
)
_EDGES = (
    ("nEBAE", "nD759"),
    ("nEBAE", "n0EFD"),
    ("nEBAE", "n6779"),
    ("nD759", "nA136"),
    ("nD759", "n0EFD"),
    ("n6779", "nA136"),
    ("nA136", "n53E2"),
    ("n0EFD", "n0567"),
    ("n0EFD", "nBA4C"),
)


def build_fixed_rift4_dungeon(min_distances, raid_counts):
    raid = rift_raid(FIXED_RIFT4_ID, FIXED_RIFT4_RAID_GROUP, [FIXED_RIFT4_TARGET_NODE], raid_counts, kind=6)
    # Scale the displayed map within the V079 camera bounds.
    radii = {node_id: distance * 0.9 for node_id, distance in min_distances.items()}
    return build_rift_dungeon(
        FIXED_RIFT4_MAP_ID, _NODES, _EDGES, radii, max_days=MAX_DAYS,
        raids={FIXED_RIFT4_RAID_ID: raid}, port_node=FIXED_RIFT4_CENTER_NODE,
    )


fixed_rift4_award = partial(fixed_award, FIXED_RIFT4_ID)


def _build(detail, state, min_distances):
    return build_fixed_rift4_dungeon(min_distances, group_counts(detail, "MESSENGER", FIXED_RIFT4_RAID_GROUP))


ENTRY = Rift(
    id=FIXED_RIFT4_ID,
    reservation=partial(
        fixed_reservation, FIXED_RIFT4_ID, FIXED_RIFT4_MAP_ID, "miner_convoy_1",
        climate="sandbox_1_climate_02", effect="sandbox_1_special_04",
    ),
    order_answers=(("order_rift_fixed", ("3.1", "5.1")),),
    state_key="opening_reclamation_v2_fixed_rift4", order=(FIXED_RIFT4_ORDER_NODE, FIXED_RIFT4_ORDER_STAGE),
    previous="fixed_dungeon_3", map_id=FIXED_RIFT4_MAP_ID, target_count=FIXED_RIFT4_MESSENGERS,
    map_rune="sandbox_1_dungeon_specialbuff_03", build=_build, clear_award=fixed_rift4_award,
)
