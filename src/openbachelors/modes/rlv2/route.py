from copy import deepcopy

from ...const.filepath import ROGUELIKE_TOPIC_TABLE
from ...util.const_json_loader import const_json_loader
from . import theme_of
from .game import roguelike_theme


THEME_ROUTE = "themeRoute"
THEME_ROUTES = "themeRoutes"
STORY = 32768
MAX_ROWS = 4


def theme_module(theme, key):
    return const_json_loader[ROGUELIKE_TOPIC_TABLE]["modules"][theme][key]


def has_route_relic(current, item_id):
    return any(relic["id"] == item_id for _, relic in current["inventory"]["relic"])


def theme_floor_route(current, progress, floor, finale):
    if THEME_ROUTES not in progress:
        return None
    floor_route = theme_of(current["game"]["theme"]).floor_route
    if floor_route is None:
        return {"stages": None, "scene": None, "extra_floor": False}
    return floor_route(current, progress, floor, finale)


def route_scene(theme_id, scene_id, choice_ids, rewards, blocked=None, costs=None):
    theme = roguelike_theme(theme_id)

    def items(spec):
        return [
            {"id": item, "count": count, "type": theme["items"][item]["type"]}
            for item, count in spec
        ]

    return {
        "index": "e_7",
        "type": "SCENE",
        "content": {"scene": {
            "id": scene_id,
            "choices": {choice: int(choice != blocked) for choice in choice_ids},
            "choiceAdditional": {
                choice: {
                    "costs": items((costs or {}).get(choice, ())),
                    "rewards": items(rewards.get(choice, ())),
                }
                for choice in choice_ids
            },
        }},
    }


def put_scene(node, node_type, scene):
    node["type"] = node_type
    node["realContent"] = {"scene": scene}
    if "stage" in node:
        del node["stage"]


def end_column(nodes, boss_type):
    """Number of the column which ends a floor: that of its boss or its first exit."""
    return min(node["pos"]["x"] for node in nodes.values() if "zone_end" in node or node["type"] == boss_type)


def column_cells(nodes, column):
    return sorted((node for node in nodes.values() if node["pos"]["x"] == column), key=lambda node: node["pos"]["y"])


def foot_cell(nodes, node_index, column):
    """A cell at the foot of a random column, joined to the feet beside it; a full column gives up its last cell."""
    cells = column_cells(nodes, column)
    if len(cells) == MAX_ROWS:
        return cells[-1]
    before, after = column_cells(nodes, column - 1)[-1], column_cells(nodes, column + 1)[-1]
    position = {"x": column, "y": cells[-1]["pos"]["y"] + 1}
    node = {"index": node_index(position["x"], position["y"]), "pos": position, "next": [after["pos"].copy()]}
    before["next"].append(position.copy())
    nodes[node["index"]] = node
    return node


def insert_cell(nodes, node_index, column):
    """Open a column of one cell before the cells of this one; every line between the two sides runs through it."""
    position, laid, behind = {"x": column, "y": 0}, {}, {}

    def moved(place):
        return {**place, "x": place["x"] + (place["x"] >= column)}

    for node in nodes.values():
        lines = [moved(line) for line in node["next"]]
        crossing = {line["y"]: line for line in lines if node["pos"]["x"] < column < line["x"]}
        if crossing:
            behind.update(crossing)
            lines = [line for line in lines if line["x"] < column] + [position.copy()]
        pos = moved(node["pos"])
        index = node_index(pos["x"], pos["y"])
        laid[index] = {**node, "index": index, "pos": pos, "next": lines}
    index = node_index(column, 0)
    laid[index] = {"index": index, "pos": position, "next": [behind[row] for row in sorted(behind)]}
    nodes.clear()
    nodes.update(laid)
    return nodes[index]


def side_source(nodes, boss_type):
    """The cell before the end column for a side route: the last one without a battle, else the last one."""
    cells = column_cells(nodes, end_column(nodes, boss_type) - 1)
    return next((node for node in reversed(cells) if "stage" not in node), cells[-1])


def put_route_finale(zone, node_index, boss_type, story, stage, terminal_column=3):
    nodes = zone["nodes"]
    boss_column = terminal_column + (story is not None)
    boss = {
        "index": node_index(boss_column, 0), "pos": {"x": boss_column, "y": 0}, "next": [],
        "type": boss_type, "stage": stage,
    }
    for index, node in list(nodes.items()):
        if node["pos"]["x"] == terminal_column:
            del nodes[index]
    nodes[boss["index"]] = boss

    pos = {"x": terminal_column, "y": 0}
    for node in nodes.values():
        if node["pos"]["x"] == terminal_column - 1:
            node["next"] = [pos]
    if story is not None:
        index = node_index(terminal_column, 0)
        nodes[index] = {"index": index, "pos": pos, "next": [boss["pos"]]}
        put_scene(nodes[index], STORY, story)


def add_route_exit(zone, node_index, node, anchor_pos, row=None):
    """Lead node into a copy of the chain starting at anchor_pos, laid one column to its right."""
    nodes = zone["nodes"]
    node = nodes[node_index(node["pos"]["x"], node["pos"]["y"])]
    row = node["pos"]["y"] if row is None else row
    if not 0 <= row < MAX_ROWS:
        raise ValueError(f"Row {row} is outside the floor")
    chain = [nodes[node_index(anchor_pos["x"], anchor_pos["y"])]]
    while "zone_end" not in chain[-1] and len(chain[-1]["next"]) > 0:
        if len(chain[-1]["next"]) != 1:
            raise ValueError(f"Node {chain[-1]['index']} branches")
        step = chain[-1]["next"][0]
        if step["x"] != chain[-1]["pos"]["x"] + 1:
            raise ValueError(f"Node {chain[-1]['index']} does not lead to the next column")
        chain.append(nodes[node_index(step["x"], step["y"])])
    cells = [{"x": node["pos"]["x"] + 1 + offset, "y": row} for offset in range(len(chain))]
    if any(node_index(cell["x"], cell["y"]) in nodes for cell in cells):
        raise ValueError(f"A cell of the exit chain at row {row} is taken")
    lines = node["next"].copy()
    for offset, (original, cell) in enumerate(zip(chain, cells)):
        copy = {
            "index": node_index(cell["x"], cell["y"]), "pos": cell.copy(),
            "next": [cells[offset + 1].copy()] if offset + 1 < len(cells) else [],
            "type": original["type"],
        }
        for field in ("stage", "realContent", "zone_end"):
            if field in original:
                copy[field] = deepcopy(original[field])
        nodes[copy["index"]] = copy
    first = cells[0]
    if not any(line["x"] == first["x"] and line["y"] == first["y"] for line in lines):
        node["next"] = [*lines, first.copy()]
    return first.copy()
