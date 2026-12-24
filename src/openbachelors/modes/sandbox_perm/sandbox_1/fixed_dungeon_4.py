from functools import partial

from .raids import active_raids
from .rift_map import build_rift_dungeon, group_counts, rift_raid
from .rift_registry import Rift, fixed_reservation
from .special import special_error


FIXED_RIFT4_ID = "fixed_dungeon_4"
FIXED_RIFT4_MAP_ID = "sandbox_1_rift_fixed_4"
FIXED_RIFT4_ORDER_NODE = "nCC82"
FIXED_RIFT4_ORDER_STAGE = "sandbox_1_01"
FIXED_RIFT4_CENTER_NODE = "nEBAE"
FIXED_RIFT4_TARGET_NODE = "nD759"
FIXED_RIFT4_TARGET_STAGE = "sandbox_1_65"
FIXED_RIFT4_RAID_ID = "er_1"
FIXED_RIFT4_RAID_GROUP = "messenger_group"
FIXED_RIFT4_MESSENGER_UIDS = (1, 2, 3)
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


def fixed_rift4_arrivals(reached_uids, expected_uids):
    if not isinstance(reached_uids, list):
        return None
    arrivals = set()
    for uid in reached_uids:
        if isinstance(uid, str) and uid in {str(value) for value in expected_uids}:
            uid = int(uid)
        if type(uid) is not int or uid not in expected_uids or uid in arrivals:
            return None
        arrivals.add(uid)
    return tuple(sorted(arrivals))


def fixed_rift4_award(*, core_complete):
    if not core_complete:
        return [], 0
    return [
        {"id": "sandbox_1_dimensioncoin", "count": 25},
        {"id": "sandbox_1_diamond", "count": 2},
        {"id": "sandbox_1_condiment", "count": 2},
        {"id": "sandbox_1_gold", "count": 250},
    ], 2000


def _build(detail, state, min_distances):
    return build_fixed_rift4_dungeon(min_distances, group_counts(detail, "MESSENGER", FIXED_RIFT4_RAID_GROUP))


def _is_fixed_rift4_escort(dungeon, node_id, stage_id, raid_ids):
    if (
        (node_id, stage_id) != (FIXED_RIFT4_TARGET_NODE, FIXED_RIFT4_TARGET_STAGE)
        or FIXED_RIFT4_RAID_ID not in raid_ids
    ):
        return False
    raid = dungeon["enemy"]["enemyRush"][FIXED_RIFT4_RAID_ID]
    return (
        raid["groupKey"] == FIXED_RIFT4_RAID_GROUP
        and raid["src"]["id"] == FIXED_RIFT4_ID and raid["day"] == 1
    )


def _battle_started(rift, dungeon, attempt):
    if _is_fixed_rift4_escort(dungeon, attempt["node"], attempt["stageId"], attempt["raidIds"]):
        attempt["messengerUids"] = list(FIXED_RIFT4_MESSENGER_UIDS)


def _raid_battle(world, rift, dungeon, attempt, output, *, won, retreat):
    expected = attempt.get("messengerUids")
    node_id = attempt["node"]
    if not expected or not _is_fixed_rift4_escort(
        dungeon, node_id, attempt["stageId"], active_raids(dungeon, node_id),
    ):
        return special_error("Invalid Reclamation rift escort arrivals")
    escort = dungeon["enemy"]["enemyRush"][FIXED_RIFT4_RAID_ID]
    previous = escort["enemy"].copy()
    before = sum(remaining for remaining, _ in previous)
    if not won and "messengerReachExitUids" not in output:
        return [before, before], False

    arrivals = fixed_rift4_arrivals(output.get("messengerReachExitUids"), expected)
    if arrivals is None:
        return special_error("Invalid Reclamation rift escort arrivals")
    if won and len(arrivals) == len(expected):
        escort["enemy"] = [[0, total] for _, total in previous]
        escort["state"] = 1
        rift["coreComplete"] = True
        world.theme["riftInfo"]["gameInfo"]["mainProgress"] = [len(arrivals), len(expected)]
        return [before, 0], False
    return [before, before], False


ENTRY = Rift(
    id=FIXED_RIFT4_ID,
    reservation=partial(
        fixed_reservation, FIXED_RIFT4_ID, FIXED_RIFT4_MAP_ID, "miner_convoy_1",
        climate="sandbox_1_climate_02", effect="sandbox_1_special_04",
    ),
    order_answers=(("order_rift_fixed", ("3.1", "5.1")),),
    state_key="opening_reclamation_v2_fixed_rift4", order=(FIXED_RIFT4_ORDER_NODE, FIXED_RIFT4_ORDER_STAGE),
    previous="fixed_dungeon_3", map_id=FIXED_RIFT4_MAP_ID, target_count=len(FIXED_RIFT4_MESSENGER_UIDS),
    map_rune="sandbox_1_dungeon_specialbuff_03", build=_build, clear_award=fixed_rift4_award,
    rift_battle_started=_battle_started, raid_battle=_raid_battle,
)
