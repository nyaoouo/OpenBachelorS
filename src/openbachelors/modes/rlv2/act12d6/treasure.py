"""act12d6 刻俄柏的灰蕈迷境: the nodes of 补给品."""
from ..incident import OwnEventNodes
from ..incident_events import option
from ..nodes import register_season_content
from .incidents import RELIC_POOL


TREASURES = {
    "scene_treasure_enter": {
        "floors": (), "scenes": {"scene_treasure_enter": (option("choice_treasure_1", ((RELIC_POOL, 1),)),)},
    },
}


class TreasureNodes(OwnEventNodes):
    kind = "TREASURE"
    bucket = "treasureNodes"
    events = tuple(TREASURES)


register_season_content("act12d6", "TREASURE", TreasureNodes())
