from math import cos, radians, sin


_ZONE = "z_rift"


def rift_raid(rift_id, group, path, counts, *, kind=0, day=1):
    return {
        "enemyRushType": kind, "groupKey": group, "state": 0, "day": day, "path": path,
        "enemy": [[count, count] for count in counts], "badge": 0, "src": {"type": 0, "id": rift_id},
    }


def group_counts(detail, kind, group_id):
    """The enemy counts of one raid group."""
    groups = detail["rushEnemyData"]["rushEnemyGroupConfigs"][kind]
    group = next(row for _, row in groups if row["enemyGroupKey"] == group_id)
    return [enemy["count"] for _, enemy in group["enemy"]]


def build_rift_dungeon(map_id, rows, edges, radii, *, max_days, raids, port_node=None):
    """Lay out one rift from (node, stage, type, angle, depth) rows and the radius of every node."""
    adjacency = {node_id: [] for node_id, *_ in rows}
    for source, target in edges:
        adjacency[source].append(target)
        adjacency[target].append(source)

    nodes = {}
    stages = {}
    for node_id, stage, kind, angle, depth in rows:
        stage_id = stage if isinstance(stage, str) else f"sandbox_1_{stage:02d}"
        radius, bearing = radii[node_id], radians(angle)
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
    if port_node is not None:
        stages[port_node]["port"] = [
            {"key": "trap_447_xbmcv", "pos": [7, 11], "hpRatio": 10000, "isDead": 0},
        ]
    return {
        "game": {"mapId": map_id, "day": 1, "maxDay": max_days, "ap": 2, "maxAp": 2},
        "map": {
            "season": {"type": 0, "remain": max_days, "total": max_days},
            "zone": {_ZONE: {"state": 1, "weather": 0}},
            "node": nodes,
        },
        "stage": {"node": stages},
        "enemy": {"enemyRush": raids, "rareAnimal": {}},
        "npc": {"node": {}, "favor": {}},
        "report": {"settle": None, "daily": None},
        "event": {"node": {}, "effect": []},
    }
