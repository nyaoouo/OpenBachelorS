from . import theme_of
from .game import roguelike_theme
from .route import column_cells


# Item types counted in inventory.consumable (string -> int on the 2.7.91 client).
CONSUMABLE_TYPES = frozenset({"KEY_POINT", "DIVINATION_KIT"})


def side_route(nodes, node_index, source, target):
    """Line of the same-column edge between two positions, or None.

    The 2.7.91 client keeps the edge only when the node with the smaller y declares it.
    """
    if source["x"] != target["x"] or source["y"] == target["y"]:
        return None
    low, high = sorted((source, target), key=lambda pos: pos["y"])
    key = node_index(low["x"], low["y"])
    if key not in nodes:
        return None
    return next(
        (line for line in nodes[key]["next"].copy() if line["x"] == high["x"] and line["y"] == high["y"]), None,
    )


def move_edge(nodes, node_index, source, target):
    """Line a move from source to target travels along, or None; same-column edges work in both directions."""
    if type(target["x"]) is not int or type(target["y"]) is not int:
        return None
    if source["x"] == target["x"]:
        return side_route(nodes, node_index, source, target)
    origin = node_index(source["x"], source["y"])
    if origin not in nodes:
        return None
    return next(
        (line for line in nodes[origin]["next"].copy() if line["x"] == target["x"] and line["y"] == target["y"]),
        None,
    )


def add_side_route(zone, node_index, x, y_a, y_b, *, key=False):
    """Add a same-column edge to a floor, declared on the smaller-y node; False when it cannot or already exists."""
    low, high = sorted((y_a, y_b))
    nodes = zone["nodes"]
    start = node_index(x, low)
    if low == high or start not in nodes or node_index(x, high) not in nodes:
        return False
    if side_route(nodes, node_index, {"x": x, "y": low}, {"x": x, "y": high}) is not None:
        return False
    line = {"x": x, "y": high, **({"key": True} if key else {})}
    nodes[start]["next"] = [*nodes[start]["next"].copy(), line]
    return True


def side_steps(nodes):
    """{(x, y): the positions its side routes lead to}; both ends of a route know it."""
    steps = {}
    for node in nodes.values():
        x, y = node["pos"]["x"], node["pos"]["y"]
        for line in node["next"]:
            if line["x"] == x and line["y"] > y:
                steps.setdefault((x, y), []).append((x, line["y"]))
                steps.setdefault((x, line["y"]), []).append((x, y))
    return steps


def draw_side_routes(zone, node_index, end, rng, chance, closed):
    """Draw side routes between neighbours of the columns behind the first and before column `end`.

    closed: node types which never have one.
    """
    for column in range(1, end):
        cells = column_cells(zone["nodes"], column)
        for upper, lower in zip(cells, cells[1:]):
            if rng.random() < chance and closed.isdisjoint((upper["type"], lower["type"])):
                add_side_route(zone, node_index, column, upper["pos"]["y"], lower["pos"]["y"], key=True)


def lock_lines(nodes, node_index, end, rng, chance, spared):
    """Lock lines before column `end`; every cell keeps an open line ahead and one from the column behind it.

    spared: ids of the nodes no locked line leads to.
    """
    for column in range(end - 1):
        cells = column_cells(nodes, column)
        for node in cells:
            for number, line in enumerate(node["next"]):
                if line["x"] != column + 1 or node_index(line["x"], line["y"]) in spared:
                    continue
                target = (line["x"], line["y"])
                ahead = [other for other in node["next"] if other["x"] > column and not other.get("key")]
                ways_in = [
                    other for source in cells for other in source["next"]
                    if (other["x"], other["y"]) == target and not other.get("key")
                ]
                if len(ahead) > 1 and len(ways_in) > 1 and rng.random() < chance:
                    node["next"] = [*node["next"][:number], {**line, "key": True}, *node["next"][number + 1:]]


def route_cost_delta(game, theme_id):
    """Extra items every key edge costs on this run (the client's map.verticalCostDelta)."""
    grade = theme_of(theme_id).key_edge_grade
    if grade is not None and game["mode"] == "NORMAL" and game["modeGrade"] >= grade:
        return 1
    return 0


def route_toll(theme_id, current):
    """(item id, count) one key edge costs now: gameConst.unlockRouteItemCount plus map.verticalCostDelta."""
    const = roguelike_theme(theme_id)["gameConst"]
    delta = current["map"]["verticalCostDelta"] if "verticalCostDelta" in current["map"] else 0
    return const["unlockRouteItemId"], const["unlockRouteItemCount"] + delta


def unused_fragments(module, item_id):
    if "fragment" not in module:
        return []
    pieces = module["fragment"]["fragments"].copy()
    return [index for index, piece in pieces.items() if piece["id"] == item_id and not piece["used"]]


def route_item_count(theme_id, current, item_id):
    """How many of item_id the client counts toward a key edge."""
    items = roguelike_theme(theme_id)["items"]
    if not item_id or item_id not in items:
        return 0
    kind = items[item_id]["type"]
    module = current["module"]
    if kind in CONSUMABLE_TYPES:
        consumable = current["inventory"]["consumable"]
        held = consumable[item_id] if item_id in consumable else 0
        return held if isinstance(held, int) else held["count"]
    if kind == "VISION":
        return module["vision"]["value"] if "vision" in module else 0
    if kind == "FRAGMENT":
        return len(unused_fragments(module, item_id))
    return 0


def spend_route_item(theme_id, current, item_id, count):
    """Take count of item_id from the store route_item_count reads; the caller has checked there is enough."""
    kind = roguelike_theme(theme_id)["items"][item_id]["type"]
    module = current["module"]
    if kind in CONSUMABLE_TYPES:
        consumable = current["inventory"]["consumable"]
        held = consumable[item_id]
        if isinstance(held, int):
            consumable[item_id] = held - count
        else:
            held["count"] -= count
    elif kind == "VISION":
        module["vision"] = {"value": module["vision"]["value"] - count, "isMax": False}
    else:
        fragment = module["fragment"]
        for index in unused_fragments(module, item_id)[:count]:
            fragment["fragments"][index]["used"] = True
            fragment["totalWeight"] -= fragment["fragments"][index]["weight"]
