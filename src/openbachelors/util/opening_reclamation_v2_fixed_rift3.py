from math import cos, radians, sin


FIXED_RIFT3_ID = "fixed_dungeon_3"
FIXED_RIFT3_MAP_ID = "sandbox_1_rift_fixed_3"
FIXED_RIFT3_ORDER_NODE = "n2D0A"
FIXED_RIFT3_ORDER_STAGE = "sandbox_1_53"
FIXED_RIFT3_CENTER_NODE = "nEBAE"
FIXED_RIFT3_CENTER_STAGE = "sandbox_1_32"
FIXED_RIFT3_RAID_ID = "er_1"
FIXED_RIFT3_RAID_GROUP = "thief_group1"
MAX_DAYS = 5

_ZONE = "z_rift"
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
    adjacency = {node_id: [] for node_id, *_ in _NODES}
    for source, target in _EDGES:
        adjacency[source].append(target)
        adjacency[target].append(source)

    nodes = {}
    stages = {}
    for node_id, stage_number, kind, angle, depth in _NODES:
        stage_id = f"sandbox_1_{stage_number:02d}"
        radius, bearing = min_distances[node_id], radians(angle)
        position = [round(radius * cos(bearing), 3), round(radius * sin(bearing), 3)]
        nodes[node_id] = {
            "zone": _ZONE,
            "type": kind,
            "state": 2 if depth <= 1 else 1,
            "relate": {"pos": position, "adj": adjacency[node_id], "depth": depth},
            "stageId": stage_id,
            "weatherLv": 0,
        }
        stages[node_id] = {
            "id": stage_id, "state": 0, "view": "", "building": [], "action": [],
        }

    stages[FIXED_RIFT3_CENTER_NODE]["port"] = [
        {"key": "trap_447_xbmcv", "pos": [7, 11], "hpRatio": 10000, "isDead": 0},
    ]
    raid = {
        "enemyRushType": 5, "groupKey": FIXED_RIFT3_RAID_GROUP, "state": 0, "day": 1,
        "path": ["n53E2", "n9D9A", "nF860"], "enemy": [[count, count] for count in raid_counts],
        "badge": 0, "src": {"type": 0, "id": FIXED_RIFT3_ID},
    }
    return {
        "game": {"mapId": FIXED_RIFT3_MAP_ID, "day": 1, "maxDay": 0, "ap": 2, "maxAp": 2},
        "map": {
            "season": {"type": 0, "remain": MAX_DAYS, "total": MAX_DAYS},
            "zone": {_ZONE: {"state": 1, "weather": 0}},
            "node": nodes,
        },
        "stage": {"node": stages},
        "enemy": {"enemyRush": {FIXED_RIFT3_RAID_ID: raid}, "rareAnimal": {}},
        "npc": {"node": {}, "favor": {}},
        "report": {"settle": None, "daily": None},
        "event": {"node": {}, "effect": []},
    }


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
