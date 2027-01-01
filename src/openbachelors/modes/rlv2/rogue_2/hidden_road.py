"""rogue_2 水月与深蓝之树: the hidden road of a floor, a cell off the main way which a dim 灯火 opens."""
from random import Random

from ...run_economy import economy
from ..game import RUN_PROGRESS
from ..nodes import node_contents, register_host
from ..route import MAX_ROWS, column_cells, end_column, put_scene


# Torappu.RoguelikeNodeLine.HiddenType, sent by name: the client draws no HIDE line and a hollow arrow for APPEAR.
HIDE, APPEAR = "HIDE", "APPEAR"


def _way_in(current):
    return APPEAR if current["module"]["san"]["sanity"] <= economy("lamp.road_walk") else HIDE


def show_hidden_roads(current):
    """Draw or take away the ways into the hidden roads of the map, by the lamp as it stands."""
    state = _way_in(current)
    for _, zone in current["map"]["zones"]:
        nodes = zone["nodes"].copy()
        # A way in is a hidden line to a cell whose own lines are hidden ones too; the ways out never close.
        roads = {
            (node["pos"]["x"], node["pos"]["y"])
            for node in nodes.values() if any("hidden" in line for line in node["next"])
        }
        for node_id, node in nodes.items():
            lines = [
                {**line, "hidden": state} if "hidden" in line and (line["x"], line["y"]) in roads else line
                for line in node["next"]
            ]
            if lines != node["next"]:
                zone["nodes"][node_id]["next"] = lines


def place_hidden_road(route, current, zone, floor):
    """Sometimes add one cell below a column, joined to the cells before and behind it by hidden lines."""
    rng = Random(f"{route.procedural_seed()}:hidden-road:{floor}")
    bright, dim = economy("floor.hidden_road_chance")
    if rng.random() >= (bright if current["module"]["san"]["sanity"] >= 100 else dim):
        return
    nodes = zone["nodes"]
    boss = route.get_node_type_int(route.theme_id, route.NodeType.BOSS_BATTLE)
    places = []
    for column in range(1, end_column(nodes, boss)):
        before, beside = column_cells(nodes, column - 1)[-1], column_cells(nodes, column)[-1]
        onward = [line for line in beside["next"] if line["x"] > column]
        if beside["pos"]["y"] + 1 < MAX_ROWS and onward:
            # Below the lowest cells and on to their last target, so that no lines cross.
            places.append((before, {"x": column, "y": beside["pos"]["y"] + 1}, onward[-1]))
    hosted = route.hosted_kinds(floor)
    weights = {
        kind: weight for kind, weight in economy("floor.hidden_road_weights").items()
        if weight > 0 and (kind == "shop" or kind in hosted)
    }
    if not places or not weights:
        return
    before, position, onward = rng.choice(places)
    kind = rng.choices(list(weights), list(weights.values()))[0]
    key = route.get_node_idx(position["x"], position["y"])
    node = nodes[key] = {
        "index": key, "pos": position, "next": [{"x": onward["x"], "y": onward["y"], "hidden": APPEAR}],
        "type": route.get_node_type_int(route.theme_id, route.NodeType.SHOP),
    }
    if kind in hosted:
        content = node_contents(route.theme_id)[kind.upper()]
        put_scene(node, hosted[kind][0], content.floor_scene(route, floor, rng))
        register_host(route.player_data.extra_save.save_obj[RUN_PROGRESS], zone["index"], key, kind.upper())
    before["next"] = [*before["next"], {**position, "hidden": _way_in(current)}]


class HiddenRoadRoute:
    """What a run of rogue_2 does for hidden roads."""

    def place_floor_nodes(self, zone, floor):
        super().place_floor_nodes(zone, floor)
        current = self.player_data["rlv2"]["current"]
        if self.draws_kinds(floor) and zone["id"] == f"zone_{floor}" and "san" in current["module"]:
            place_hidden_road(self, current, zone, floor)

    def move_line(self, current, position):
        line = super().move_line(current, position)
        return None if line is not None and line.get("hidden") == HIDE else line
