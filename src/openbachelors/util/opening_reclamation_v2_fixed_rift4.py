from math import cos, radians, sin


FIXED_RIFT4_ID = "fixed_dungeon_4"
FIXED_RIFT4_MAP_ID = "sandbox_1_rift_fixed_4"
FIXED_RIFT4_ORDER_NODE = "nCC82"
FIXED_RIFT4_ORDER_STAGE = "sandbox_1_01"
FIXED_RIFT4_CENTER_NODE = "nEBAE"
FIXED_RIFT4_CENTER_STAGE = "sandbox_1_32"
FIXED_RIFT4_TARGET_NODE = "nD759"
FIXED_RIFT4_TARGET_STAGE = "sandbox_1_65"
FIXED_RIFT4_RAID_ID = "er_1"
FIXED_RIFT4_RAID_GROUP = "messenger_group"
FIXED_RIFT4_MESSENGER_ID = "enemy_7034_xbmsn"
FIXED_RIFT4_MESSENGER_UIDS = (1, 2, 3)
MAX_DAYS = 6

_ZONE = "z_rift"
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
    adjacency = {node_id: [] for node_id, *_ in _NODES}
    for source, target in _EDGES:
        adjacency[source].append(target)
        adjacency[target].append(source)

    nodes = {}
    stages = {}
    for node_id, stage_number, kind, angle, depth in _NODES:
        stage_id = f"sandbox_1_{stage_number:02d}"
        # Scale the displayed map within the V079 camera bounds.
        radius = min_distances[node_id] * 0.9
        bearing = radians(angle)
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

    stages[FIXED_RIFT4_CENTER_NODE]["port"] = [
        {"key": "trap_447_xbmcv", "pos": [7, 11], "hpRatio": 10000, "isDead": 0},
    ]
    raid = {
        "enemyRushType": 6, "groupKey": FIXED_RIFT4_RAID_GROUP, "state": 0, "day": 1,
        "path": [FIXED_RIFT4_TARGET_NODE], "enemy": [[count, count] for count in raid_counts],
        "badge": 0, "src": {"type": 0, "id": FIXED_RIFT4_ID},
    }
    return {
        "game": {"mapId": FIXED_RIFT4_MAP_ID, "day": 1, "maxDay": 0, "ap": 2, "maxAp": 2},
        "map": {
            "season": {"type": 0, "remain": MAX_DAYS, "total": MAX_DAYS},
            "zone": {_ZONE: {"state": 1, "weather": 0}},
            "node": nodes,
        },
        "stage": {"node": stages},
        "enemy": {"enemyRush": {FIXED_RIFT4_RAID_ID: raid}, "rareAnimal": {}},
        "npc": {"node": {}, "favor": {}},
        "report": {"settle": None, "daily": None},
        "event": {"node": {}, "effect": []},
    }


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
