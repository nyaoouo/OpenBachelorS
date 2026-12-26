"""rogue_1 傀影与猩红孤钻: node kinds with events of their own, which the engine of 不期而遇 plays."""
from ..incident import IncidentNodes
from ..nodes import DrawnNodes


class OwnEventNodes(IncidentNodes):
    """A kind which draws from its own `events`, each as often as it comes."""

    events = ()
    room = DrawnNodes.room
    floor_scene = DrawnNodes.floor_scene

    def content(self, route):
        # This content is asked for every season.
        return super().content(route) if route.theme_id == "rogue_1" else None

    def enter_scene(self, route, rng):
        return rng.choice(self.events) if self.content(route) is not None else None

    def place(self, route, zone, floor):
        return []
