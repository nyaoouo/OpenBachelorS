"""rogue_1 傀影与猩红孤钻: the nodes of 古堡馈赠 and their two scenes, from the topic table."""
from ..incident import OwnEventNodes
from ..incident_events import option
from ..nodes import register_season_content
from .incidents import RELIC_POOL
from .variation import FOOLISH


# LOCAL: the table hints that choice_treasure2_1 may give a special relic without naming one; it draws like the other.
TREASURES = {
    "scene_treasure1_enter": {
        "floors": (), "scenes": {"scene_treasure1_enter": (option("choice_treasure1_1", ((RELIC_POOL, 1),)),)},
    },
    "scene_treasure2_enter": {
        "floors": (),
        "scenes": {"scene_treasure2_enter": (
            option("choice_treasure2_1", ((RELIC_POOL, 1),)), option("choice_treasure2_2", ((RELIC_POOL, 1),)),
        )},
    },
}


class TreasureNodes(OwnEventNodes):
    kind = "TREASURE"
    bucket = "treasureNodes"
    events = tuple(TREASURES)

    def rewards(self, route, scene_id, choice_id, record):
        rewards = super().rewards(route, scene_id, choice_id, record)
        current = route.player_data["rlv2"]["current"]
        if FOOLISH not in route.current_variations(current):
            return rewards
        return [
            (route.replace_relic(current, item_id, choice_id, {item_id}), count)
            for item_id, count in rewards
        ]


register_season_content("rogue_1", "TREASURE", TreasureNodes())
