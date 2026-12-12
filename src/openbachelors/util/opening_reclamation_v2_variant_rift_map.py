from math import cos, radians, sin
import random


VARIANT_TARGET_NODE = "nF98B"
VARIANT_TARGET_RAID_ID = "er_1"

_CENTER_NODE = "nBCF5"
_ZONE = "z_rift"
_NODES = (
    (_CENTER_NODE, 32, 14, 0, 0),
    ("nC336", 9, 6, -15, 1),
    (VARIANT_TARGET_NODE, None, None, 8, 2),
    ("nF177", 12, 6, 20, 3),
    ("n6F44", 38, 5, 28, 4),
    ("nCCAF", 9, 6, 33, 5),
    ("nFB7A", 56, 6, 40, 6),
    ("n1EE5", 12, 6, -33, 2),
    ("n6723", 56, 6, 120, 1),
    ("nAEDF", 38, 5, 130, 2),
    ("n03A8", 9, 6, 138, 3),
    ("n4A53", 38, 5, 151, 4),
    ("nC832", 12, 6, -125, 1),
    ("nA470", 56, 6, -135, 2),
    ("nFA52", 12, 6, -150, 3),
    ("n5E59", 9, 6, -116, 3),
    ("n3779", 38, 5, -128, 4),
)
_EDGES = (
    (_CENTER_NODE, "nC336"),
    (_CENTER_NODE, "n6723"),
    (_CENTER_NODE, "nC832"),
    ("nC336", VARIANT_TARGET_NODE),
    (VARIANT_TARGET_NODE, "nF177"),
    ("nF177", "n6F44"),
    ("n6F44", "nCCAF"),
    ("nCCAF", "nFB7A"),
    ("n6723", "nAEDF"),
    ("nAEDF", "n03A8"),
    ("n03A8", "n4A53"),
    ("nC832", "nA470"),
    ("nA470", "nFA52"),
    ("nC336", "n1EE5"),
    ("nA470", "n5E59"),
    ("n5E59", "n3779"),
)


def _layout(map_id, center, distances):
    # mapData only supplies the center and radii. Keep the first local projection intact.
    if map_id.endswith("_normal_1"):
        if center == _CENTER_NODE and set(distances) == {row[0] for row in _NODES}:
            return _NODES, _EDGES, VARIANT_TARGET_NODE
        return
    if center not in distances or distances[center] != 0 or len(distances) < 9:
        return
    outer = sorted((node for node in distances if node != center), key=distances.get)
    if distances[outer[0]] <= 0:
        return
    # Local layout: concentric rings, a narrow entrance for reach and interlinked plains.
    narrow = "_reach_" in map_id
    plain = "_plain_" in map_id
    width = 4 if narrow or plain else 3
    entrance = 2 if narrow else width
    target = outer[entrance]
    nodes = [(center, 32, 14, 0, 0)]
    edges = []
    previous = [center]
    ordinary = ((9, 6), (38, 5), (12, 6), (56, 6), (38, 5))
    depth = 1
    while outer:
        size = entrance if depth == 1 else width
        ring, outer = outer[:size], outer[size:]
        for index, node in enumerate(ring):
            parent = previous[index * len(previous) // size]
            angle = (index + 0.5) * 360 / size + (depth % 2) * 16
            stage, kind = ordinary[(len(nodes) - 1) % len(ordinary)]
            if node == target:
                stage, kind = None, None
            nodes.append((node, stage, kind, angle, depth))
            edges.append((parent, node))
            if plain and index:
                edges.append((ring[index - 1], node))
        previous = ring
        depth += 1
    return nodes, edges, target


def variant_layout(map_id, graph, *, hunt):
    prefix = "sandbox_1_hunt_" if hunt else "sandbox_1_rift_"
    if not map_id.startswith((prefix + "normal_", prefix + "plain_", prefix + "reach_")):
        return
    if "z_rift" not in graph["zones"] or not graph["mapConfig"]["isRift"]:
        return
    distances = {node_id: row["minDistance"] for node_id, row in graph["nodes"]}
    return _layout(map_id, graph["centerNodeId"], distances)


def choose_variant_map(maps, *, hunt):
    candidates = [key for key, graph in maps if variant_layout(key, graph, hunt=hunt)]
    return random.choice(candidates) if candidates else None


def build_variant_rift_dungeon(
    min_distances, *, map_id, rift_id, target_stage_id, target_node_type, max_days,
    raid_group_key, raid_counts, layout, bounds, resource_stages=(),
):
    rows, edges, target_node = layout
    center = rows[0][0]
    adjacency = {node_id: [] for node_id, *_ in rows}
    for source, target in edges:
        adjacency[source].append(target)
        adjacency[target].append(source)

    nodes = {}
    stages = {}
    resources = iter(resource_stages)
    radius_limit = min(bounds["x"], bounds["y"])
    farthest = max(min_distances.values())
    last_ring = max(row[4] for row in rows)
    for node_id, stage_number, kind, angle, depth in rows:
        if node_id == target_node:
            stage_id = target_stage_id
            kind = target_node_type
        else:
            if kind == 5:
                stage_number = next(resources, stage_number)
            stage_id = f"sandbox_1_{stage_number:02d}"
        radius = min_distances[node_id] * 0.9
        if rows is not _NODES:
            # Blend radius and ring depth so long maps do not compress the nodes nearest camp.
            radius = radius_limit * (min_distances[node_id] / farthest + depth / last_ring) / 2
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

    stages[center]["port"] = [
        {"key": "trap_447_xbmcv", "pos": [7, 11], "hpRatio": 10000, "isDead": 0},
    ]
    raid = {
        "enemyRushType": 0, "groupKey": raid_group_key, "state": 0, "day": 1,
        "path": [target_node], "enemy": [[count, count] for count in raid_counts],
        "badge": 0, "src": {"type": 0, "id": rift_id},
    }
    return {
        "game": {"mapId": map_id, "day": 1, "maxDay": 0, "ap": 2, "maxAp": 2},
        "map": {
            "season": {"type": 0, "remain": max_days, "total": max_days},
            "zone": {_ZONE: {"state": 1, "weather": 0}},
            "node": nodes,
        },
        "stage": {"node": stages},
        "enemy": {"enemyRush": {VARIANT_TARGET_RAID_ID: raid}, "rareAnimal": {}},
        "npc": {"node": {}, "favor": {}},
        "report": {"settle": None, "daily": None},
        "event": {"node": {}, "effect": []},
    }
