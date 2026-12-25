"""和平守卫者 (`task1`), the 不期而遇 that sends the run to the 据点 of its floor or shows where it stands."""
from ..game import RUN_PROGRESS, record_roguelike_visit
from .employ import EMPLOY
from .grid_zone import is_island_cell
from .incidents import BLACKFLOW_INCIDENTS, draw_incidents, incident_family
from .residents import standing_stronghold


_ENTRY = "scene_ro6_task1_enter"
_MARCH, _MARK = "choice_ro6_task1_3", "choice_ro6_task1_4"


class PeacekeeperMixin:
    def place_peacekeepers(self, zone, floor):
        """On a new floor with a 据点: let the event take the place of a drawn 不期而遇 of the mainland."""
        progress = self.player_data.extra_save.save_obj[RUN_PROGRESS]
        if standing_stronghold(progress, zone["index"]) is None:
            return
        events = [
            node["realContent"] for node in zone["nodes"].values()
            if "realContent" in node and incident_family(node["realContent"]["scene"]) is not None
            and not is_island_cell(progress, zone["index"], node["pos"])
        ]
        kinds = {"savage", *("employ" for node in zone["nodes"].values() if node["type"] == EMPLOY)}
        drawn = draw_incidents(
            floor, len(events), progress.get(BLACKFLOW_INCIDENTS, ()),
            f"{self.procedural_seed()}:{zone['index']}:peacekeepers", kinds,
        )
        if _ENTRY in drawn:
            events[drawn.index(_ENTRY)]["scene"] = _ENTRY

    def answer_peacekeepers(self, current, choice):
        """Show the 据点 or go there; True when the run went and its battle is offered."""
        if choice not in (_MARCH, _MARK):
            return False
        zone = current["map"]["zones"][str(current["player"]["cursor"]["zone"])]
        found = standing_stronghold(self.player_data.extra_save.save_obj[RUN_PROGRESS], zone["index"])
        if found is None:
            return False
        node_id, stage_id = found
        self.uncover_node(current, zone["nodes"][node_id])
        if choice == _MARCH:
            record_roguelike_visit(self.player_data)
            self.node_left(current, self.get_current_node())
            self.stand_on_node(current, zone["nodes"][node_id])
            self.offer_battle(current, stage_id)
        return choice == _MARCH
