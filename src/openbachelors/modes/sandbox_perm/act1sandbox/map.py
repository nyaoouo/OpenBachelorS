"""act1sandbox 沙中之火: the node map of a run.

The client's table fixes the node ids of each map and their distance from the base; the state holds the rest.
"""
from itertools import cycle

from ....util import run_random as random
from ...run_economy import economy
from ..sandbox_1.raids import active_raids
from .table import map_data


LOCKED, OPEN = 0, 2
HOME, BATTLE, NEST, COLLECT, HUNT, CAVE, ENCOUNTER, EXPEDITION, MARKET = 1, 3, 4, 5, 6, 7, 9, 10, 13
_KINDS = {
    "HOME": HOME, "BATTLE": BATTLE, "NEST": NEST, "COLLECT": COLLECT, "HUNT": HUNT, "CAVE": CAVE,
    "ENCOUNTER": ENCOUNTER, "EXPEDITION": EXPEDITION, "MARKET": MARKET,
}
# Blocks whose stage is a bare path once their event or dispatch is gone
_SMALL = ("ENCOUNTER", "EXPEDITION")


def _neighbours(links):
    found = {}
    for a, b in links:
        found.setdefault(a, []).append(b)
        found.setdefault(b, []).append(a)
    return found


def _ways(adj, start):
    """{node: [node, ..., start]}, a shortest way to start for every node, nearest first."""
    ways = {start: [start]}
    todo = [start]
    for node in todo:
        for other in adj[node]:
            if other not in ways:
                ways[other] = [other, *ways[node]]
                todo.append(other)
    return ways


def _draw_kinds(rings, near, ring_of):
    """Kinds by ring; small paths only where every block farther out keeps another way in."""
    kinds, small = {}, set()
    for ring, quota in enumerate(economy("map.kinds"), 1):
        wanted = [kind for kind, count in quota.items() for _ in range(count)]
        paths = [kind for kind in wanted if kind in _SMALL]
        random.shuffle(paths)
        chosen = []
        while len(chosen) < len(paths):
            chosen = []
            for node in random.sample(rings[ring], len(rings[ring])):
                if len(chosen) < len(paths) and all(
                    any(ring_of[other] == ring and other != node and other not in chosen for other in near[child])
                    for child in near[node] if ring_of[child] == ring + 1
                ):
                    chosen.append(node)
        small.update(chosen)
        rest = random.sample([kind for kind in wanted if kind not in _SMALL], len(wanted) - len(paths))
        kinds.update(zip(chosen, paths))
        kinds.update(zip([node for node in rings[ring] if node not in small], rest))
    return kinds, small


def _draw_stages(data, kinds, ring_of):
    """Stages without repeats as long as a kind has enough; the richer ones tend to lie farther out."""
    stages = dict(zip([node for node, kind in kinds.items() if kind in _SMALL], cycle(
        random.sample(data["smallPaths"], len(data["smallPaths"])),
    )))
    for kind, pool in data["stages"].items():
        nodes = [node for node in kinds if kinds[node] == kind]
        nodes.sort(key=lambda node: (ring_of[node], random.random()))
        if kind in data["training"]:
            first = next(node for node in nodes if ring_of[node] == 1)
            stages[first] = data["training"][kind]
            nodes.remove(first)
        spread = economy("map.richness_spread")
        order = sorted(range(len(pool)), key=lambda index: index + random.random() * spread)
        stages.update(zip(nodes, cycle([pool[index] for index in order])))
    return stages


def draw():
    """The map of a new run: (mapId, {node: {stageId, type, zone, pos, adj, depth, state}})."""
    data = map_data()
    map_id = random.choice(sorted(data["maps"]))
    graph, home, market = data["maps"][map_id], data["homeNode"], data["marketNode"]
    ring_of = {node: row["ring"] for node, row in graph["nodes"].items()}
    rings = {}
    for node, ring in ring_of.items():
        rings.setdefault(ring, []).append(node)
    near = _neighbours(graph["links"])
    kinds, small = _draw_kinds(rings, near, ring_of)
    kinds.update({home: "HOME", market: "MARKET"})
    # One link of every block leads towards the base over a block that can be fought on; some others are added.
    tree = {
        frozenset((node, random.choice([
            other for other in near[node] if ring_of[other] == ring - 1 and other not in small
        ])))
        for node, ring in ring_of.items() if ring
    }
    chance = economy("map.extra_links")
    adj = _neighbours([
        (a, b) for a, b in graph["links"]
        if frozenset((a, b)) in tree or market not in (a, b) and random.random() < chance
    ])
    ways = _ways(adj, home)
    stages = _draw_stages(data, kinds, ring_of)
    return map_id, {
        node: {
            "stageId": stages[node], "type": _KINDS[kinds[node]], "zone": row["zone"], "pos": row["pos"],
            "adj": adj[node], "depth": len(ways[node]) - 1,
            # The market can be visited from the first day.
            "state": OPEN if row["ring"] <= 1 or node == market else LOCKED,
        }
        for node, row in graph["nodes"].items()
    }


def _nodes(world):
    return world.main["map"]["node"].copy()


def _links(nodes):
    return {key: node["relate"]["adj"] for key, node in nodes.items()}


def nodes_of(world, *types):
    return [key for key, node in _nodes(world).items() if node["type"] in types]


def home_node(world):
    return nodes_of(world, HOME)[0]


def market_node(world):
    return nodes_of(world, MARKET)[0]


def base_attacked(world):
    """A raid stands at the base; the client holds the next day back until it is fought."""
    return bool(active_raids(world.main, home_node(world)))


def way_home(world, node_id):
    """A shortest way [node_id, ..., base] over the links."""
    return _ways(_links(_nodes(world)), home_node(world))[node_id]


def close_blocks(world):
    """Keep open only what a battle or an event can start on: the client logs out when a battle is refused."""
    over, purge = "result" in world.run, world.day >= economy("run.last_day")
    region, pins, shut = world.main["map"]["node"], world.main["event"]["node"], world.run.get("shut", [])
    closed = []
    for key, node in _nodes(world).items():
        if node["type"] == HOME or node["state"] == LOCKED and key not in shut:
            continue
        path = node["type"] in (ENCOUNTER, EXPEDITION) and not (key in pins and pins[key].copy())
        state = OPEN
        if over or (purge or path) and not active_raids(world.main, key):
            state = LOCKED
            closed.append(key)
        if state != node["state"]:
            region[key]["state"] = state
    # The client knows a closed block only as an unknown one.
    world.run["shut"] = closed


def raid_starts(world):
    """Battle blocks far enough out for a raid to start at, farthest first."""
    nodes, least = _nodes(world), economy("map.raid_steps")
    found = [
        key for key, node in nodes.items()
        if node["type"] in (BATTLE, NEST, COLLECT, HUNT, CAVE) and node["relate"]["depth"] >= least
    ]
    return sorted(found, key=lambda key: -nodes[key]["relate"]["depth"])


def around(world, node_id, steps):
    """The blocks within that many steps of this one, without itself."""
    ways = _ways(_links(_nodes(world)), node_id)
    return [key for key, way in ways.items() if 1 < len(way) <= steps + 1]


def unveil(world, node_ids):
    """Make these blocks and their zones known."""
    region = world.main["map"]
    for key in node_ids:
        node = region["node"][key]
        if node["state"] != OPEN:
            node["state"] = OPEN
        region["zone"][node["zone"]]["state"] = 1


def reveal(world, node_id):
    """Open the neighbours of a block that was explored, and their zones."""
    unveil(world, world.main["map"]["node"][node_id]["relate"]["adj"].copy())


def scout(world, count, *, valuable=False):
    """Unveil up to `count` unknown blocks, the farthest ones first if `valuable`, and return them."""
    nodes = _nodes(world)
    hidden = [key for key, node in nodes.items() if node["state"] == LOCKED and key not in world.run.get("shut", [])]
    found = random.sample(hidden, len(hidden))
    if valuable:
        found.sort(key=lambda key: -nodes[key]["relate"]["depth"])
    unveil(world, found[:count])
    return found[:count]
