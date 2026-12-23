from collections import deque
from random import Random

from .opening_roguelike_blackflow import BLACKFLOW_RULES
from .opening_roguelike_blackflow_map import grid_links
from .opening_roguelike_blackflow_scrap import blackflow_weights
from .run_random import weighted_sample


BLACKFLOW_TREASURE = "blackflowTreasure"
BLACKFLOW_TREASURE_RELIC = "rogue_6_relic_cargo_4"
BLACKFLOW_TREASURE_PRICE = 12
BLACKFLOW_TREASURE_MARK = "rogue_6_bubble_07"


def blackflow_treasure_enabled(current, progress):
    game = current["game"]
    return (
        BLACKFLOW_RULES in progress
        and game["theme"] == "rogue_6" and game["mode"] == "NORMAL" and game["predefined"] is None
    )


def _steps(links, sources, exits):
    """Steps from the sources to each node; a walk cannot pass an exit."""
    distances = dict.fromkeys(sources, 0)
    queue = deque(distances)
    while queue:
        key = queue.popleft()
        if key in exits and distances[key]:
            continue
        for other in links[key]:
            if other not in distances:
                distances[other] = distances[key] + 1
                queue.append(other)
    return distances


def place_blackflow_treasure(
    nodes, *, seed, node_type, allowed_types, start, steps, arrival_steps=None, began=None,
):
    # Keep existing event markers and hide/reveal rules intact. Prefer a node on a walk to an exit.
    # Pursuit can reduce arrival AP after the map is installed, so cap the walk to the mark.
    links = grid_links(nodes)
    ids = {(node["pos"]["x"], node["pos"]["y"]): key for key, node in nodes.items()}
    exits = {key for key, node in nodes.items() if "zone_end" in node or node_type(node) == "BATTLE_BOSS"}
    from_start = _steps(links, [ids[start["x"], start["y"]]], exits)
    to_exit = _steps(links, sorted(exits), exits)
    reach = steps if arrival_steps is None else min(steps, arrival_steps)
    reachable = [
        key for key in sorted(nodes)
        if key not in exits and 0 < from_start.get(key, 0) <= reach
        and not nodes[key].get("attach") and not nodes[key].get("visibility")
        and node_type(nodes[key]) in allowed_types
    ]
    on_the_way = [key for key in reachable if key in to_exit and from_start[key] + to_exit[key] <= steps]
    eligible = on_the_way or reachable
    if not eligible:
        return None
    random = Random(f"{seed}:treasure")
    key = random.choice(eligible)
    # 迷藏 gives from pool_scrap_7.
    return {"nodeId": key, "itemId": weighted_sample(random, blackflow_weights("pool_scrap_7", began))[0]}
