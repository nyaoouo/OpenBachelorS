from math import cos, radians, sin

from .helper import client_bool


FIXED_RIFT2_ID = "fixed_dungeon_2"
FIXED_RIFT2_MAP_ID = "sandbox_1_rift_fixed_2"
FIXED_RIFT2_ORDER_NODE = "n71D1"
FIXED_RIFT2_ORDER_STAGE = "sandbox_1_57"
FIXED_RIFT2_CENTER_NODE = "nEBAE"
FIXED_RIFT2_CENTER_STAGE = "sandbox_1_32"
FIXED_RIFT2_RAID_GROUP = "normal_group1"
MAX_DAYS = 6

_ZONE = "z_rift"
_PORT = "trap_447_xbmcv"
_PORT_POSITION = (7, 11)
_NODES = (
    ("nEBAE", 32, 14, 0, 0),
    ("nD759", 75, 3, 80, 1),
    ("n6779", 45, 5, 12, 1),
    ("nAA49", 57, 6, -42, 1),
    ("nA136", 17, 5, 130, 2),
    ("n5C41", 79, 3, 110, 2),
    ("n5098", 73, 3, -45, 2),
    ("n34E2", 74, 3, 50, 2),
    ("n41EE", 12, 6, 10, 2),
    ("n4C91", 67, 7, -35, 3),
    ("n1943", 50, 6, 140, 3),
    ("n8E7E", 23, 7, 15, 3),
)
_EDGES = (
    ("nEBAE", "nD759"),
    ("nEBAE", "n6779"),
    ("nEBAE", "nAA49"),
    ("nD759", "nA136"),
    ("nD759", "n5C41"),
    ("n5C41", "n1943"),
    ("n6779", "n34E2"),
    ("n6779", "n41EE"),
    ("n6779", "nA136"),
    ("n41EE", "n8E7E"),
    ("nAA49", "n5098"),
    ("n5098", "n4C91"),
)


def build_fixed_rift2_dungeon(min_distances, raid_counts):
    adjacency = {node_id: [] for node_id, *_ in _NODES}
    for source, target in _EDGES:
        adjacency[source].append(target)
        adjacency[target].append(source)

    nodes = {}
    stages = {}
    for node_id, stage_number, kind, angle, depth in _NODES:
        stage_id = f"sandbox_1_{stage_number:02d}"
        radius = min_distances[node_id]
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

    stages[FIXED_RIFT2_CENTER_NODE]["port"] = [
        {"key": _PORT, "pos": list(_PORT_POSITION), "hpRatio": 10000, "isDead": 0},
    ]
    return {
        "game": {"mapId": FIXED_RIFT2_MAP_ID, "day": 1, "maxDay": 0, "ap": 2, "maxAp": 2},
        "map": {
            "season": {"type": 0, "remain": MAX_DAYS, "total": MAX_DAYS},
            "zone": {_ZONE: {"state": 1, "weather": 0}},
            "node": nodes,
        },
        "stage": {"node": stages},
        "enemy": {"enemyRush": fixed_rift2_wave(1, raid_counts), "rareAnimal": {}},
        "npc": {"node": {}, "favor": {}},
        "report": {"settle": None, "daily": None},
        "event": {"node": {}, "effect": []},
    }


def fixed_rift2_wave(day, raid_counts):
    if type(day) is not int or not 1 <= day < MAX_DAYS:
        return {}
    return {
        f"er_{day}": {
            "enemyRushType": 0, "groupKey": FIXED_RIFT2_RAID_GROUP, "state": 0, "day": day,
            "path": [FIXED_RIFT2_CENTER_NODE], "enemy": [[count, count] for count in raid_counts],
            "badge": 0, "src": {"type": 0, "id": FIXED_RIFT2_ID},
        },
    }


def fixed_rift2_port_observation(entity_status):
    observation = None
    for entity in entity_status or ():
        key = entity.get("key") or {}
        if key.get("entityId") not in (_PORT, f"{_PORT}#1"):
            continue
        position = key.get("position") or {}
        if (position.get("row"), position.get("col")) != _PORT_POSITION:
            continue

        value = entity.get("value") or {}
        hp_ratio, is_dead = value.get("hpRatio"), client_bool(value.get("isDead"))
        if is_dead is True or (type(hp_ratio) is int and hp_ratio == 0):
            observation = {"hpRatio": 0, "isDead": True}
        elif is_dead is False and type(hp_ratio) is int and 0 < hp_ratio <= 10000:
            observation = {"hpRatio": hp_ratio, "isDead": False}
    return observation


def fixed_rift2_award(*, core_complete):
    if not core_complete:
        return [], 0
    return [
        {"id": "sandbox_1_dimensioncoin", "count": 15},
        {"id": "sandbox_1_condiment", "count": 1},
        {"id": "sandbox_1_gold", "count": 150},
    ], 1500
