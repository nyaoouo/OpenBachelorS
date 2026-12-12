from math import cos, radians, sin


FIXED_RIFT5_ID = "fixed_dungeon_5"
FIXED_RIFT5_MAP_ID = "sandbox_1_rift_fixed_5"
FIXED_RIFT5_ORDER_NODE = "n7A2B"
FIXED_RIFT5_ORDER_STAGE = "sandbox_1_04"
FIXED_RIFT5_CENTER_NODE = "nEBAE"
FIXED_RIFT5_CENTER_STAGE = "sandbox_1_32"
FIXED_RIFT5_TARGET_NODE = "n0253"
FIXED_RIFT5_TARGET_STAGE = "sandbox_1_19"
FIXED_RIFT5_BOSS_ID = "enemy_7024_clking"
FIXED_RIFT5_BOSS_UID = 1
MAX_DAYS = 8

_ZONE = "z_rift"
_NODES = (
    ("nEBAE", 32, 14, 0),
    ("nD759", 75, 3, -30),
    ("nA136", 17, 3, 70),
    ("n0253", 19, 7, 20),
)


def build_fixed_rift5_dungeon(min_distances):
    nodes = {}
    stages = {}
    outer_nodes = [node_id for node_id, *_ in _NODES[1:]]
    for node_id, stage_number, kind, angle in _NODES:
        stage_id = f"sandbox_1_{stage_number:02d}"
        radius, bearing = min_distances[node_id], radians(angle)
        position = [round(radius * cos(bearing), 3), round(radius * sin(bearing), 3)]
        is_center = node_id == FIXED_RIFT5_CENTER_NODE
        nodes[node_id] = {
            "zone": _ZONE,
            "type": kind,
            "state": 2,
            "relate": {
                "pos": position,
                "adj": outer_nodes if is_center else [FIXED_RIFT5_CENTER_NODE],
                "depth": 0 if is_center else 1,
            },
            "stageId": stage_id,
            "weatherLv": 0,
        }
        stages[node_id] = {
            "id": stage_id, "state": 0, "view": "", "building": [], "action": [],
        }

    stages[FIXED_RIFT5_CENTER_NODE]["port"] = [
        {"key": "trap_447_xbmcv", "pos": [7, 11], "hpRatio": 10000, "isDead": 0},
    ]
    return {
        "game": {"mapId": FIXED_RIFT5_MAP_ID, "day": 1, "maxDay": 0, "ap": 2, "maxAp": 2},
        "map": {
            "season": {"type": 0, "remain": MAX_DAYS, "total": MAX_DAYS},
            "zone": {_ZONE: {"state": 1, "weather": 0}},
            "node": nodes,
        },
        "stage": {"node": stages},
        "enemy": {"enemyRush": {}, "rareAnimal": {}},
        "npc": {"node": {}, "favor": {}},
        "report": {"settle": None, "daily": None},
        "event": {"node": {}, "effect": []},
    }


def fixed_rift5_boss_outcome(rows, expected_uid, *, hunted=None):
    if not rows or isinstance(rows, dict):
        if not rows and isinstance(hunted, list) and hunted in ([str(expected_uid)], [FIXED_RIFT5_BOSS_ID]):
            return "defeated"
        return "alive"
    if not isinstance(rows, list) or len(rows) != 1:
        return None
    row = rows[0]
    if not isinstance(row, dict):
        return None
    uid = row.get("uid")
    if type(uid) is not int or uid != expected_uid or row.get("enemyId") != FIXED_RIFT5_BOSS_ID:
        return None
    outcome = row.get("outcome")
    return outcome if outcome in ("defeated", "alive") else None


def fixed_rift5_unavailable(used_days, *, day):
    return tuple(sorted(
        int(instance) for instance, last_day in used_days.items() if 0 <= day - last_day <= 1
    ))


def fixed_rift5_award(*, core_complete):
    if not core_complete:
        return [], 0
    return [
        {"id": "sandbox_1_dimensioncoin", "count": 35},
        {"id": "sandbox_1_diamond", "count": 3},
        {"id": "sandbox_1_condiment", "count": 2},
        {"id": "sandbox_1_gold", "count": 350},
    ], 2500
