from random import Random

from ..run_economy import economy
from . import theme_of
from .challenge_map import REST
from .nodes import DrawnNodes, node_scene, normal_run, place_node


SAFE_CORNER = "safeCorner"
LEAVE = "choice_leave"


def place_safe_corner(zone, floor, node_index, scene):
    """Add one safe corner beside the first battle lane of a standard floor."""
    nodes = zone["nodes"]
    column = [node for node in nodes.values() if node["pos"]["x"] == 1 and "stage" in node]
    entry = nodes[node_index(0, 0)] if node_index(0, 0) in nodes else None
    lane = max((node["pos"]["y"] for node in column), default=0)
    if zone["id"] != f"zone_{floor}" or entry is None or len(column) != 2 or lane == 0:
        return None
    return place_node(zone, node_index, 1, 3 - lane, REST, scene, entry, nodes[node_index(1, lane)])


def option_number(choice_id):
    return int(choice_id.rpartition("_")[2])


def safe_corner_offer(corner, seed, floor, node_id):
    first = list(corner["first"])
    rng = Random(f"{seed}:safe-corner:{floor}:{node_id}")
    if "free" in corner:
        return sorted(rng.sample(first, corner["count"]), key=option_number)
    return sorted([first[0], *rng.sample(first[1:], corner["count"] - 1)], key=option_number)


class SafeCornerNodes(DrawnNodes):
    """REST content for the node scene engine: a first pick, optionally a second one."""

    kind = "REST"
    bucket = SAFE_CORNER

    def content(self, route):
        corner = theme_of(route.theme_id).nodes.rest
        if corner is None or not normal_run(route):
            return None
        if "second" in corner and "dice" not in route.player_data["rlv2"]["current"]["module"]:
            return None
        return {**corner, "count": economy("rest.offered")}

    def owns(self, route, scene_id):
        corner = self.content(route)
        return corner is not None and scene_id in corner["scenes"]

    def enter_scene(self, route, rng):
        corner = self.content(route)
        return corner["enter"] if corner is not None else None

    def place(self, route, zone, floor):
        corner = self.content(route)
        node = place_safe_corner(zone, floor, route.get_node_idx, corner["enter"]) if corner is not None else None
        return [node["index"]] if node is not None else []

    def choices(self, route, corner, scene_id, record):
        floor, node_id = route.node_record_key().split(":")
        if scene_id == corner["enter"]:
            return safe_corner_offer(corner, route.procedural_seed(), floor, node_id)
        if scene_id in corner.get("onward", {}):
            return list(corner["onward"][scene_id])
        if "second" not in corner:
            return [LEAVE]
        if scene_id == corner["reuse_scene"]:
            offer = safe_corner_offer(corner, route.procedural_seed(), floor, node_id)
            return [corner["second"][choice] for choice in offer if choice != record["first"]]
        if scene_id in corner["first_results"] and not ("reused" in record and record["reused"]):
            owned = {item["id"] for _, item in route.player_data["rlv2"]["current"]["inventory"]["relic"]}
            if not corner["reuse_bands"].isdisjoint(owned):
                return [corner["reuse_choice"], LEAVE]
        return [LEAVE]

    def rewards(self, route, scene_id, choice_id, record):
        corner = self.content(route)
        first = choice_id if choice_id in corner["first"] else next(
            (name for name, second in corner.get("second", {}).items() if second == choice_id), None,
        )
        if first is None:
            return list(corner.get("onward", {}).get(scene_id, {}).get(choice_id, ()))
        floor, node_id = route.node_record_key().split(":")
        item_id, count = corner["first"][first]
        return [(route.resolve_node_pool(item_id, f"{route.procedural_seed()}:rest-pool:{floor}:{node_id}"), count)]

    def costs(self, route, scene_id, choice_id, record):
        return []

    def scene(self, route, scene_id, record):
        corner = self.content(route)
        choices = self.choices(route, corner, scene_id, record)
        return node_scene(
            route.theme_id, scene_id, choices,
            {choice: self.rewards(route, scene_id, choice, record) for choice in choices},
        )

    def chosen(self, route, record, scene_id, choice_id):
        corner = self.content(route)
        if scene_id == corner["enter"]:
            record["first"] = choice_id
        if "reuse_choice" in corner and choice_id == corner["reuse_choice"]:
            record["reused"] = True


SAFE_CORNER_NODES = SafeCornerNodes()
