"""rogue_2 水月与深蓝之树: the nodes of 兴致盎然 and their one event, 现买现印.

Amounts from the choice descriptions of the topic table; the odds are ours, as `entertainment.result_weights`.
"""
from ...run_economy import economy
from ..incident import OwnEventNodes
from ..incident_events import DrawnResults, option
from ..nodes import register_season_content
from .events import RELIC_POOL


KIND = "ENTERTAINMENT"
ENTER = "scene_ro2_ent1_enter"
_COIN, _COIN_AGAIN = "choice_ro2_ent1_1", "choice_ro2_ent1_9"
_PRICE = (("rogue_2_gold", 3),)
_AWAY = option("choice_ro2_ent1_8")


def _drawn(choice_id):
    return DrawnResults(lambda: economy("entertainment.result_weights")[choice_id])


# Rows for the engine of 不期而遇; without floors that engine never places them itself.
ENTERTAINMENTS = {
    ENTER: {
        "floors": (),
        "scenes": {
            ENTER: (option(_COIN, costs=_PRICE), _AWAY),
            "scene_ro2_ent1_1": (option(_COIN_AGAIN, costs=_PRICE), _AWAY),
            "scene_ro2_ent1_2": (option("choice_ro2_ent1_2", (("rogue_2_dice", 1),)),),
            "scene_ro2_ent1_3": (option("choice_ro2_ent1_3", (("rogue_2_key", 1),)),),
            "scene_ro2_ent1_4": (option("choice_ro2_ent1_4", (("rogue_2_shield", 1),)),),
            "scene_ro2_ent1_5": (option("choice_ro2_ent1_5", ((RELIC_POOL, 1),)),),
            "scene_ro2_ent1_6": (option("choice_ro2_ent1_6"),),
            "scene_ro2_ent1_7": (option("choice_ro2_ent1_7", (("rogue_2_gold", 7),)),),
            "scene_ro2_ent1_8": (option("choice_ro2_ent1_10", (("rogue_2_gold", 4),)),),
        },
        "outcomes": {choice: _drawn(_COIN) for choice in (_COIN, _COIN_AGAIN)},
    },
}


class EntertainmentNodes(OwnEventNodes):
    """ENTERTAINMENT content; the event comes as often as the node."""

    kind = KIND
    bucket = "entertainmentNodes"
    events = (ENTER,)


register_season_content("rogue_2", KIND, EntertainmentNodes())
