from random import Random

from .opening_roguelike_blackflow import BLACKFLOW_RULES


BLACKFLOW_TREASURE = "blackflowTreasure"
BLACKFLOW_TREASURE_RELIC = "rogue_6_relic_cargo_4"
BLACKFLOW_TREASURE_PRICE = 12
BLACKFLOW_TREASURE_MARK = "rogue_6_bubble_07"
_TREASURE_REWARDS = (
    "rogue_6_scrap_G_09", "rogue_6_scrap_G_10", "rogue_6_scrap_G_11",
    "rogue_6_scrap_G_16", "rogue_6_scrap_G_18",
)


def blackflow_treasure_enabled(current, progress):
    game = current["game"]
    return (
        progress.get(BLACKFLOW_RULES, {}).get(BLACKFLOW_TREASURE) == 1
        and game["theme"] == "rogue_6" and game["mode"] == "NORMAL" and game["predefined"] is None
    )


def _reachable_treasure_nodes(nodes, node_type, steps, arrival_steps):
    positions = {(node["pos"]["x"], node["pos"]["y"]): key for key, node in nodes.items()}
    exits = {
        key for key, node in nodes.items()
        if "zone_end" in node or (not node["next"] and node_type(node) == "BATTLE_BOSS")
    }
    start = positions.get((0, 0))
    if start is None or not exits:
        return set()

    candidates = set()
    routes = [(start, (start,))]
    while routes:
        key, path = routes.pop()
        if key in exits:
            candidates.update(path[1:-1][:arrival_steps])
            continue
        if len(path) > steps:
            continue
        node = nodes[key]
        source = node["pos"]
        for destination in node["next"]:
            if destination.get("key"):
                continue
            if abs(source["x"] - destination["x"]) + abs(source["y"] - destination["y"]) != 1:
                continue
            adjacent = positions.get((destination["x"], destination["y"]))
            if adjacent is not None and adjacent not in path:
                routes.append((adjacent, (*path, adjacent)))
    return candidates


def place_blackflow_treasure(nodes, *, seed, node_type, allowed_types, steps, arrival_steps=None):
    # Keep existing event markers and hide/reveal rules intact. Use visible nodes on a walk to the exit.
    # Pursuit can reduce arrival AP after the map is installed. Keep the exit geometry and cap the walk to the mark.
    reachable = _reachable_treasure_nodes(nodes, node_type, steps, arrival_steps)
    eligible = [
        key for key in sorted(reachable)
        if not nodes[key].get("attach") and not nodes[key].get("visibility")
        and node_type(nodes[key]) in allowed_types
    ]
    if not eligible:
        return None
    random = Random(f"{seed}:treasure")
    key = random.choice(eligible)
    return {"nodeId": key, "itemId": random.choice(_TREASURE_REWARDS)}
