"""Events that lead the run to another node of its floor, or show it where that node is."""
from ..game import RUN_PROGRESS
from .seeds import apply_goods


class GuideMixin:
    def uncover_node(self, current, node):
        if "visibility" in node and node["visibility"]:
            node["visibility"] = 0
            apply_goods(current, self.player_data.extra_save.save_obj[RUN_PROGRESS], "reveal", count=1)

    def stand_on_node(self, current, node):
        """Enter a node of the floor without a move, so neither points nor weather nor residents follow it."""
        player, position = current["player"], node["pos"].copy()
        player["cursor"]["position"] = position
        # A pursuit starts only where the trace ends.
        player["trace"] = [*player["trace"].copy(), {"zone": player["cursor"]["zone"], "position": position}]
        self.record_node_fact("node_enter", nodeType=self.entered_node_type())
        self.reveal_vision(current)
        self.grant_treasure(current, self.player_data.extra_save.save_obj[RUN_PROGRESS], node["index"])
        self.refresh_relics(current)
