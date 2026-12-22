from .opening_reclamation_v2_rift_map import build_rift_dungeon


FIXED_RIFT5_ID = "fixed_dungeon_5"
FIXED_RIFT5_MAP_ID = "sandbox_1_rift_fixed_5"
FIXED_RIFT5_ORDER_NODE = "n7A2B"
FIXED_RIFT5_ORDER_STAGE = "sandbox_1_04"
FIXED_RIFT5_CENTER_NODE = "nEBAE"
FIXED_RIFT5_TARGET_NODE = "n0253"
FIXED_RIFT5_TARGET_STAGE = "sandbox_1_19"
FIXED_RIFT5_BOSS_ID = "enemy_7024_clking"
FIXED_RIFT5_BOSS_UID = 1
MAX_DAYS = 8

_NODES = (
    ("nEBAE", 32, 14, 0, 0),
    ("nD759", 75, 3, -30, 1),
    ("nA136", 17, 3, 70, 1),
    ("n0253", 19, 7, 20, 1),
)
_EDGES = (
    ("nEBAE", "nD759"),
    ("nEBAE", "nA136"),
    ("nEBAE", "n0253"),
)


def build_fixed_rift5_dungeon(min_distances):
    return build_rift_dungeon(
        FIXED_RIFT5_MAP_ID, _NODES, _EDGES, min_distances, max_days=MAX_DAYS, raids={},
        port_node=FIXED_RIFT5_CENTER_NODE,
    )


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
