"""rogue_3 探索者的银凇止境: 路网, asked of 凛视 on a 先行一步, and the road it draws on the next floor.

https://prts.wiki/w/探索者的银凇止境#远见之构
"""
from random import Random

from ..expedition import ExpeditionNodes
from ..map import available_stages, stage_choices
from ..nodes import NODE_HOSTS, node_scene, normal_run, register_season_content
from ..route import STORY, column_cells, end_column, has_route_relic, put_scene
from .ending_3 import ASK_ROADNET, CAPTIVE, ROADNET, ROADNET_TAKEN, abyss_road_due
from .rules import THEME


# The last floor which can hold the road; it is drawn on the floor after the 路网 was taken.
LAST_ROAD_FLOOR = 5


class ScoutNodes(ExpeditionNodes):
    """先行一步 of rogue_3: while the ending is open, 凛视 can be asked for a road."""

    def _asked(self, route):
        endings = route.current_endings()
        floor = route.logical_floor(route.player_data["rlv2"]["current"]["player"]["cursor"]["zone"])
        return (
            endings is not None and endings["abyss"] is not None and endings["abyss"]["phase"] == "offered"
            and floor < LAST_ROAD_FLOOR
        )

    def owns(self, route, scene_id):
        return super().owns(route, scene_id) or (scene_id == ROADNET_TAKEN and normal_run(route))

    def scene(self, route, scene_id, record):
        pending = super().scene(route, scene_id, record)
        if scene_id == self.content(route)["enter"] and self._asked(route):
            asked = node_scene(route.theme_id, scene_id, [ASK_ROADNET], {ASK_ROADNET: [(ROADNET, 1)]})
            for key in ("choices", "choiceAdditional"):
                pending["content"]["scene"][key].update(asked["content"]["scene"][key])
        return pending

    def rewards(self, route, scene_id, choice_id, record):
        if choice_id == ASK_ROADNET:
            return [(ROADNET, 1)] if self._asked(route) else []
        return super().rewards(route, scene_id, choice_id, record)

    def chosen(self, route, record, scene_id, choice_id):
        if choice_id != ASK_ROADNET:
            return super().chosen(route, record, scene_id, choice_id)
        floor = route.logical_floor(route.player_data["rlv2"]["current"]["player"]["cursor"]["zone"])
        route.current_endings()["abyss"] = {"phase": "roadnet", "floor": floor}
        return None


register_season_content(THEME, ScoutNodes.kind, ScoutNodes())


def lay_road(run, zone, floor, progress):
    """On the floor after the 路网 was taken, draw its 紧急作战 and the 命运所指 behind it."""
    endings = run.current_endings()
    abyss = endings["abyss"] if endings is not None else None
    current = run.player_data["rlv2"]["current"]
    if (
        zone["id"] != f"zone_{floor}" or not has_route_relic(current, ROADNET)
        or not abyss_road_due(abyss, floor=floor)
    ):
        return
    nodes = zone["nodes"]
    end = end_column(nodes, run.get_node_type_int(run.theme_id, run.NodeType.BOSS_BATTLE))

    hosts = progress[NODE_HOSTS] if NODE_HOSTS in progress else {}
    hosted = hosts[str(zone["index"])] if str(zone["index"]) in hosts else {}

    def fixed(node):
        """Whether the cell holds an event which the floor always has."""
        return "realContent" in node and node["index"] not in hosted

    def open_to_change(column):
        node = column[-1]
        if "zone_end" in node or node["type"] == STORY:
            return False
        return not fixed(node) or len(column) > 1 and not fixed(column[-2])

    columns = [column_cells(nodes, x) for x in range(end)]
    pairs = [(x, x + 1) for x in range(1, end - 1) if open_to_change(columns[x]) and open_to_change(columns[x + 1])]
    # A column of one cell leaves no way past the road.
    wide = [pair for pair in pairs if all(len(columns[x]) > 1 for x in pair)]
    if not pairs:
        return
    rng = Random(f"{run.procedural_seed()}:abyss-road:{floor}")
    behind, ahead = (columns[x] for x in rng.choice(wide or pairs))
    for column in (behind, ahead):
        if fixed(column[-1]):
            _move_up(column, hosted)
    _draw_road(behind, ahead)

    battles, _, _ = stage_choices(run.theme_id)
    used = {node["stage"] for node in nodes.values() if "stage" in node}
    pool = available_stages(battles, floor, "e")
    urgent, captive = behind[-1], ahead[-1]
    urgent["type"] = run.get_node_type_int(run.theme_id, run.NodeType.ELITE_BATTLE)
    urgent.pop("realContent", None)
    urgent["stage"] = rng.choice([stage for stage in pool if stage not in used] or pool)
    put_scene(captive, STORY, CAPTIVE)
    for node in (urgent, captive):
        hosted.pop(node["index"], None)
    abyss["line"] = floor


def _move_up(column, hosted):
    """Put the event of the bottom cell, which the floor always has, in place of what the cell above it holds."""
    above, bottom = column[-2:]
    above.pop("stage", None)
    hosted.pop(above["index"], None)
    above.update(type=bottom["type"], realContent=bottom["realContent"])


def _draw_road(behind, ahead):
    """Join the bottom cells of two columns by the only way into the second, without a side route at either."""
    urgent, captive = behind[-1], ahead[-1]
    others = behind[:-1]

    def lines_to(node, cell):
        return [line for line in node["next"] if (line["x"], line["y"]) == (cell["pos"]["x"], cell["pos"]["y"])]

    def unlocked(lines):
        if lines and all(line.get("key") for line in lines):
            del lines[0]["key"]

    for column in (behind, ahead):
        for node in column[:-1]:
            node["next"] = [line for line in node["next"] if line not in lines_to(node, column[-1])]
    # With one cell on a side the road cannot be the only way, so the other lines stay.
    kept = [] if others else [
        line for line in urgent["next"] if line["x"] > urgent["pos"]["x"] and line not in lines_to(urgent, captive)
    ]
    urgent["next"] = [*kept, captive["pos"].copy()]
    if not others:
        return
    if len(ahead) > 1:
        for node in others:
            node["next"] = [line for line in node["next"] if line not in lines_to(node, captive)]
    for cell in ahead[:-1]:
        ways = [line for node in others for line in lines_to(node, cell)]
        if not ways:
            others[-1]["next"] = [*others[-1]["next"], cell["pos"].copy()]
        unlocked(ways)
    for node in others:
        forward = [line for line in node["next"] if line["x"] > node["pos"]["x"]]
        if not forward:
            node["next"] = [*node["next"], ahead[-2]["pos"].copy()]
        unlocked(forward)
