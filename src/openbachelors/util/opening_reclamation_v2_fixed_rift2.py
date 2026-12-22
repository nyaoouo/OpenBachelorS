from .helper import client_bool
from .opening_reclamation_v2_rift_map import build_rift_dungeon, rift_raid


FIXED_RIFT2_ID = "fixed_dungeon_2"
FIXED_RIFT2_MAP_ID = "sandbox_1_rift_fixed_2"
FIXED_RIFT2_ORDER_NODE = "n71D1"
FIXED_RIFT2_ORDER_STAGE = "sandbox_1_57"
FIXED_RIFT2_CENTER_NODE = "nEBAE"
FIXED_RIFT2_CENTER_STAGE = "sandbox_1_32"
FIXED_RIFT2_RAID_GROUP = "normal_group1"
MAX_DAYS = 6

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
    return build_rift_dungeon(
        FIXED_RIFT2_MAP_ID, _NODES, _EDGES, min_distances, max_days=MAX_DAYS,
        raids=fixed_rift2_wave(1, raid_counts), port_node=FIXED_RIFT2_CENTER_NODE,
    )


def fixed_rift2_wave(day, raid_counts):
    if type(day) is not int or not 1 <= day < MAX_DAYS:
        return {}
    return {
        f"er_{day}": rift_raid(
            FIXED_RIFT2_ID, FIXED_RIFT2_RAID_GROUP, [FIXED_RIFT2_CENTER_NODE], raid_counts, day=day,
        ),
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
