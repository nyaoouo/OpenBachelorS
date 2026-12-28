"""rogue_3 探索者的银凇止境: the four 科考站, each sure of the option its text in the table names (subTypeData)."""
from ..game import RUN_PROGRESS
from ..nodes import register_season_content
from ..rest import SafeCornerNodes
from .rules import THEME


STATIONS = (1, 2, 3, 4)
# Run progress of runs whose map holds more than the first 科考站.
STATIONS_OPEN = "samiStations"


class Stations(SafeCornerNodes):
    """REST content of a rogue_3 run."""

    def content(self, route):
        corner = super().content(route)
        if corner is None:
            return None
        number, sure = self.station(route)
        name = f"rest{number}"
        first = {choice.replace("rest1", name): reward for choice, reward in corner["first"].items()}
        corner = {
            **corner, "enter": f"scene_ro3_{name}_enter",
            "scenes": {scene.replace("rest1", name) for scene in corner["scenes"]},
        }
        if sure:
            # Without "free" the first option is always offered.
            corner.pop("free")
            own = f"choice_ro3_{name}_{number}"
            first = {own: first[own], **first}
        return {**corner, "first": first}

    def station(self, route):
        """(number of the 科考站 the player is on, whether one of its options is sure)."""
        progress = route.player_data.extra_save.save_obj[RUN_PROGRESS]
        if route.player_data["rlv2"]["current"]["player"]["cursor"]["position"] is None:
            return 1, False
        node = route.get_current_node()
        if STATIONS_OPEN not in progress or route.hosted_kind(node) != self.kind or "realContent" not in node:
            return 1, False
        scene = node["realContent"]["scene"]
        return next(number for number in STATIONS if f"_rest{number}_" in scene), True

    def enter_scene(self, route, rng):
        if super().content(route) is None:
            return None
        progress = route.player_data.extra_save.save_obj[RUN_PROGRESS]
        return f"scene_ro3_rest{rng.choice(STATIONS) if STATIONS_OPEN in progress else 1}_enter"


register_season_content(THEME, "REST", Stations())
