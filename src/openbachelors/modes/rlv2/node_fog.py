"""A floor in fog: its map shows the kinds of the next step only, every later node is 迷雾重重."""
from ...mission.missions import copy_mission_state
from .game import RUN_PROGRESS
from .route import MAX_ROWS
from .side_route import side_route


# Torappu.RoguelikeEventType.UNKNOWN
UNKNOWN = 256
# Run progress: what the nodes still covered on the current floor are, by node id.
FOG = "floorFog"
COVERED = ("type", "stage", "realContent")


def next_steps(nodes, node_index, node_id):
    """The ids of the nodes a player on this one can step to, side routes from below included."""
    node = nodes[node_id]
    pos = node["pos"].copy()
    steps = [node_index(line["x"], line["y"]) for line in node["next"].copy()]
    above = ({"x": pos["x"], "y": y} for y in range(min(pos["y"], MAX_ROWS)))
    return steps + [
        node_index(cell["x"], cell["y"]) for cell in above if side_route(nodes, node_index, cell, pos) is not None
    ]


def cover_floor(nodes, node_index):
    """Cover the nodes of a new floor behind its first column; returns what they are, by node id."""
    seen = {node_id for node_id, node in nodes.items() if node["pos"]["x"] == 0}
    if len(seen) == 1:
        # The player can also enter such a floor right behind its only first cell.
        seen.update(next_steps(nodes, node_index, *seen))
    fog = {}
    for node_id, node in nodes.items():
        if node_id not in seen:
            fog[node_id] = {field: node.pop(field) for field in COVERED if field in node}
            node["type"] = UNKNOWN
    return fog


def uncover_next(nodes, node_index, node_id, fog):
    """Show the nodes to which this one leads."""
    for key in next_steps(nodes, node_index, node_id):
        for field, value in fog.pop(key, {}).items():
            nodes[key][field] = value


class FogRoute:
    """A run of a season some of whose floors lie in fog."""

    def floor_in_fog(self, floor):
        """While a floor is being built: whether it will lie in fog."""
        return False

    def place_floor_nodes(self, zone, floor):
        super().place_floor_nodes(zone, floor)
        progress = self.player_data.extra_save.save_obj[RUN_PROGRESS]
        progress.pop(FOG, None)
        if self.floor_in_fog(floor):
            progress[FOG] = cover_floor(zone["nodes"], self.get_node_idx)

    def move_cursor(self, position):
        moved = super().move_cursor(position)
        if moved and self.procedural_seed() is not None:
            current = self.player_data["rlv2"]["current"]
            if fog := self.player_data.extra_save.save_obj[RUN_PROGRESS].get(FOG):
                nodes = current["map"]["zones"][str(current["player"]["cursor"]["zone"])]["nodes"]
                uncover_next(nodes, self.get_node_idx, self.get_current_node()["index"], fog)
        return moved

    def replay_player_pending(self, player, position):
        super().replay_player_pending(player, position)
        if position is None or FOG not in self.player_data.extra_save.save_obj.get(RUN_PROGRESS, {}):
            return
        # The lost reply also uncovered the next step.
        current, zone = self.player_data["rlv2"]["current"], str(player["cursor"]["zone"])
        nodes = current["map"]["zones"][zone]["nodes"]
        shown = next_steps(nodes, self.get_node_idx, self.get_current_node()["index"])
        self.replay_delta["rlv2"]["current"]["map"] = {
            "zones": {zone: {"nodes": {key: copy_mission_state(nodes[key]) for key in shown}}},
        }
