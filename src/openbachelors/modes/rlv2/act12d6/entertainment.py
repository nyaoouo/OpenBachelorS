"""act12d6 刻俄柏的灰蕈迷境: the nodes of 闲暇娱乐 and their three scenes.

Amounts from the choice descriptions of the 2020 roguelike_table, results from PRTS 事件一览; the odds are ours,
as `entertainment.result_weights`.
"""
from ...run_economy import economy
from ..incident import OwnEventNodes
from ..incident_events import DrawnResults, option
from ..nodes import register_season_content
from .incidents import GOLD, LIFE, RELIC_POOL, TICKET_POOL


KIND = "ENTERTAINMENT"


def _drawn(choice_id):
    return DrawnResults(lambda: economy("entertainment.result_weights")[choice_id])


_RACE = (option("choice_c1_1", costs=((GOLD, 2),)), option("choice_c1_8"))
_BOXES = (option("choice_c2_1", costs=((GOLD, 5),)), option("choice_c2_4"))
_DRINKS = (
    option("choice_blackm_1", ((GOLD, 6),), ((LIFE, 2),)),
    option("choice_blackm_2", ((TICKET_POOL, 1),), ((LIFE, 3),)),
    option("choice_blackm_3", ((RELIC_POOL, 1),), ((LIFE, 6),)),
    option("choice_blackm_5"),
)
_BACK = (option("choice_blackm_4"),)
# Rows for the engine of 不期而遇; without floors that engine never places them itself.
ENTERTAINMENTS = {
    "scene_c1_enter": {
        "floors": (),
        "scenes": {
            "scene_c1_enter": _RACE, "scene_c1_1": _RACE,
            "scene_c1_2": (option("choice_c1_2", ((GOLD, 1),)),),
            "scene_c1_3": (option("choice_c1_3", ((GOLD, 3),)),),
            "scene_c1_4": (option("choice_c1_4", ((LIFE, 1),)),),
            "scene_c1_5": (option("choice_c1_5", ((RELIC_POOL, 1),)),),
            "scene_c1_6": (option("choice_c1_6"),),
            "scene_c1_7": (option("choice_c1_7", ((GOLD, 5),)),),
        },
        "outcomes": {"choice_c1_1": _drawn("choice_c1_1")},
    },
    "scene_c2_enter": {
        "floors": (),
        "scenes": {
            "scene_c2_enter": _BOXES, "scene_c2_1": _BOXES,
            "scene_c2_2": (option("choice_c2_2", ((RELIC_POOL, 1),)),),
            "scene_c2_3": (option("choice_c2_3"),),
        },
        "outcomes": {"choice_c2_1": _drawn("choice_c2_1")},
    },
    "scene_blackm_enter": {
        "floors": (),
        "scenes": {
            "scene_blackm_enter": _DRINKS,
            "scene_blackm_1": _BACK, "scene_blackm_2": _BACK, "scene_blackm_3": _BACK,
        },
    },
}


class EntertainmentNodes(OwnEventNodes):
    """ENTERTAINMENT content."""

    kind = KIND
    bucket = "entertainmentNodes"
    events = tuple(ENTERTAINMENTS)

    def chosen(self, route, record, scene_id, choice_id):
        follow = super().chosen(route, record, scene_id, choice_id)
        # Each further option of the visit draws anew.
        record["tries"] = (record["tries"] if "tries" in record else 0) + 1
        return follow


register_season_content("act12d6", KIND, EntertainmentNodes())
