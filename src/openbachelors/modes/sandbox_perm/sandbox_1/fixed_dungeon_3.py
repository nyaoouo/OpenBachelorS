from functools import partial

from .raids import active_raids
from .rift_map import build_rift_dungeon, group_counts, rift_raid
from .rift_registry import Rift, fixed_reservation
from .special import special_error


FIXED_RIFT3_ID = "fixed_dungeon_3"
FIXED_RIFT3_MAP_ID = "sandbox_1_rift_fixed_3"
FIXED_RIFT3_ORDER_NODE = "n2D0A"
FIXED_RIFT3_ORDER_STAGE = "sandbox_1_53"
FIXED_RIFT3_CENTER_NODE = "nEBAE"
FIXED_RIFT3_RAID_ID = "er_1"
FIXED_RIFT3_RAID_GROUP = "thief_group1"
MAX_DAYS = 5

_NODES = (
    ("nEBAE", 32, 14, 0, 0),
    ("nD759", 75, 3, 125, 2),
    ("n0EFD", 79, 3, 150, 3),
    ("n6779", 45, 5, 95, 2),
    ("n34E2", 74, 3, 95, 3),
    ("nA136", 17, 3, 60, 1),
    ("nAA49", 57, 6, -55, 1),
    ("n53E2", 24, 2, 0, 1),
    ("n5098", 73, 3, -48, 2),
    ("n9D9A", 53, 6, 0, 2),
    ("n4C91", 67, 7, -36, 3),
    ("nBA4C", 12, 6, 40, 2),
    ("nE80A", 58, 6, -4, 4),
    ("nF860", 23, 7, 10, 3),
    ("n54BB", 50, 6, 147, 4),
    ("n4168", 61, 6, -20, 5),
)
_EDGES = (
    ("nEBAE", "nA136"),
    ("nEBAE", "nAA49"),
    ("nEBAE", "n53E2"),
    ("nA136", "nD759"),
    ("nA136", "n6779"),
    ("nA136", "nBA4C"),
    ("nA136", "n9D9A"),
    ("nD759", "n0EFD"),
    ("n0EFD", "n54BB"),
    ("n6779", "n34E2"),
    ("nAA49", "n5098"),
    ("n5098", "n4C91"),
    ("n53E2", "n9D9A"),
    ("n9D9A", "nF860"),
    ("nBA4C", "nF860"),
    ("nF860", "nE80A"),
    ("nE80A", "n4168"),
)


def build_fixed_rift3_dungeon(min_distances, raid_counts):
    raid = rift_raid(FIXED_RIFT3_ID, FIXED_RIFT3_RAID_GROUP, ["n53E2", "n9D9A", "nF860"], raid_counts, kind=5)
    return build_rift_dungeon(
        FIXED_RIFT3_MAP_ID, _NODES, _EDGES, min_distances, max_days=MAX_DAYS,
        raids={FIXED_RIFT3_RAID_ID: raid}, port_node=FIXED_RIFT3_CENTER_NODE,
    )


def fixed_rift3_raid_report(rows):
    if not isinstance(rows, list) or len(rows) != 4:
        return None
    if all(type(count) is int and count >= 0 for count in rows):
        return tuple(rows)
    counts = {}
    for row in rows:
        if not isinstance(row, dict):
            return None
        index, count = row.get("enemyIndex"), row.get("count")
        if (
            type(index) is not int or not 0 <= index < 4 or index in counts
            or type(count) is not int or count < 0
        ):
            return None
        counts[index] = count
    return tuple(counts[index] for index in range(4))


def fixed_rift3_award(*, core_complete):
    if not core_complete:
        return [], 0
    return [
        {"id": "sandbox_1_dimensioncoin", "count": 20},
        {"id": "sandbox_1_diamond", "count": 1},
        {"id": "sandbox_1_condiment", "count": 2},
        {"id": "sandbox_1_gold", "count": 200},
    ], 2000


def _build(detail, state, min_distances):
    return build_fixed_rift3_dungeon(min_distances, group_counts(detail, "THIEF", FIXED_RIFT3_RAID_GROUP))


def _raid_battle(world, rift, dungeon, attempt, output, *, won, retreat):
    raids = dungeon["enemy"]["enemyRush"]
    raid_ids = attempt["raidIds"]
    before = sum(row[0] for uid in raid_ids for _, row in raids[uid]["enemy"])
    raid_id = FIXED_RIFT3_RAID_ID
    if not won or raid_id not in raid_ids or raid_id not in active_raids(dungeon, attempt["node"]):
        return [before, before], False

    raid = raids[raid_id]
    if raid["groupKey"] != FIXED_RIFT3_RAID_GROUP or raid["src"]["id"] != FIXED_RIFT3_ID or raid["day"] != 1:
        return [before, before], False
    reported = output.get("rushEnemies")
    counts = fixed_rift3_raid_report(reported.get(raid_id)) if isinstance(reported, dict) else None
    if counts is None:
        return [before, before], False

    previous = raid["enemy"].copy()
    if any(count > row[0] for count, row in zip(counts, previous, strict=True)):
        return special_error("Reported Reclamation rift enemies exceed the remaining wave")
    remaining = sum(counts)
    raid["enemy"] = [[count, row[1]] for count, row in zip(counts, previous, strict=True)]
    if not remaining:
        raid["state"] = 1
        rift["coreComplete"] = True
        world.theme["riftInfo"]["gameInfo"]["mainProgress"] = [1, 1]
    return [before, remaining], False


def _day_ending(world, state, dungeon, day):
    raids = dungeon["enemy"]["enemyRush"]
    if FIXED_RIFT3_RAID_ID not in raids:
        return
    thief = raids[FIXED_RIFT3_RAID_ID]
    if thief["state"]:
        return
    path = thief["path"].copy()
    if len(path) > 1:
        thief["path"] = path[1:]
    else:
        del raids[FIXED_RIFT3_RAID_ID]
        world.theme["riftInfo"]["gameInfo"]["mainFail"] = True


ENTRY = Rift(
    id=FIXED_RIFT3_ID,
    reservation=partial(
        fixed_reservation, FIXED_RIFT3_ID, FIXED_RIFT3_MAP_ID, "thief_cap_1", effect="sandbox_1_special_03",
    ),
    order_answers=(("order_rift_fixed", ("2.2", "4.2")),),
    state_key="opening_reclamation_v2_fixed_rift3", order=(FIXED_RIFT3_ORDER_NODE, FIXED_RIFT3_ORDER_STAGE),
    previous="fixed_dungeon_2", map_id=FIXED_RIFT3_MAP_ID, map_rune="sandbox_1_dungeon_specialbuff_02",
    build=_build, clear_award=fixed_rift3_award, raid_battle=_raid_battle, day_ending=_day_ending,
)
