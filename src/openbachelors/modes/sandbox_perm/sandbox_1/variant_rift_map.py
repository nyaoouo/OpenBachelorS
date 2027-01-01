from ....util import run_random as random
from .rift_map import build_rift_dungeon, rift_raid


VARIANT_TARGET_NODE = "nF98B"
VARIANT_TARGET_RAID_ID = "er_1"
# 风啸峡谷, 砾沙平原 and 崎岖窄路 are the encounter blocks of the main world.
_ENCOUNTER, _ENCOUNTER_STAGES = 9, ("sandbox_1_69", "sandbox_1_70", "sandbox_1_71")

_CENTER_NODE = "nBCF5"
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


def _layout(map_id, center, distances, winding):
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
        if winding and depth == 2:
            size = 6
        ring, outer = outer[:size], outer[size:]
        for index, node in enumerate(ring):
            parent = previous[index * len(previous) // size]
            if winding and depth == 3:
                # 通幽处: most second-ring paths stop here.
                parent = previous[index // 2 * 3]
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


def _encounter_block(rows, edges, target):
    """The nearest ordinary hunting block, if possible at the end of a way."""
    links = [node for edge in edges for node in edge]
    blocks = [(links.count(node) > 1, depth, node) for node, _, kind, _, depth in rows if kind == 6 and node != target]
    return min(blocks)[2]


def variant_layout(map_id, graph, *, hunt, terrain=None):
    prefix = "sandbox_1_hunt_" if hunt else "sandbox_1_rift_"
    if not map_id.startswith((prefix + "normal_", prefix + "plain_", prefix + "reach_")):
        return
    if "z_rift" not in graph["zones"] or not graph["mapConfig"]["isRift"]:
        return
    distances = {node_id: row["minDistance"] for node_id, row in graph["nodes"]}
    return _layout(map_id, graph["centerNodeId"], distances, terrain == "sandbox_1_landscape_04")


def choose_variant_map(maps, *, hunt):
    # Local split: the two three-entrance terrains share the ten normal maps.
    by_terrain = {}
    for key, graph in maps:
        if variant_layout(key, graph, hunt=hunt):
            if "_plain_" in key:
                terrain = "sandbox_1_landscape_01"
            elif "_reach_" in key:
                terrain = "sandbox_1_landscape_02"
            else:
                terrain = "sandbox_1_landscape_03" if int(key.rsplit("_", 1)[1]) <= 5 else "sandbox_1_landscape_04"
            by_terrain.setdefault(terrain, []).append(key)
    terrain = random.choice(list(by_terrain))
    return random.choice(by_terrain[terrain]), terrain


def build_variant_rift_dungeon(
    min_distances, *, map_id, rift_id, target_stage_id, target_node_type, max_days,
    raid_group_key, raid_counts, layout, bounds, resource_stages=(), encounter=False, pools=None,
):
    layout_rows, edges, target_node = layout
    meeting = _encounter_block(layout_rows, edges, target_node) if encounter else None
    resources = iter(resource_stages)
    special = {}
    if pools:
        # Keep the resource slots for pressure effects and at least one ordinary hunting block.
        available = [node for node, _, kind, *_ in layout_rows if kind == 6 and node != meeting]
        kinds = [kind for kind in pools if kind not in (5, 6)]
        special = dict(zip(random.sample(available, len(kinds)), kinds))
    radius_limit = min(bounds["x"], bounds["y"])
    farthest = max(min_distances.values())
    last_ring = max(row[4] for row in layout_rows)
    rows = []
    radii = {}
    for node_id, stage, kind, angle, depth in layout_rows:
        if node_id == target_node:
            stage, kind = target_stage_id, target_node_type
        elif node_id == meeting:
            stage, kind = random.choice(_ENCOUNTER_STAGES), _ENCOUNTER
        elif kind in (5, 6):
            forced = next(resources, None) if kind == 5 else None
            if forced is not None:
                stage = forced
            elif pools:
                kind = special.get(node_id, kind)
                stage = random.choice(pools[kind])
        rows.append((node_id, stage, kind, angle, depth))
        radii[node_id] = min_distances[node_id] * 0.9
        if layout_rows is not _NODES:
            # Blend radius and ring depth so long maps do not compress the nodes nearest camp.
            radii[node_id] = radius_limit * (min_distances[node_id] / farthest + depth / last_ring) / 2
    raids = {}
    if raid_group_key:
        raids[VARIANT_TARGET_RAID_ID] = rift_raid(rift_id, raid_group_key, [target_node], raid_counts)
    return build_rift_dungeon(
        map_id, rows, edges, radii, max_days=max_days, raids=raids, port_node=rows[0][0],
    )
