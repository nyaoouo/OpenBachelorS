"""rogue_4 萨卡兹的无终奇语: 兴致盎然 and its three events.

Amounts from the choice descriptions of the topic table, results from PRTS 事件一览; the odds are ours, as
`entertainment.result_weights`.
"""
from ...run_economy import economy
from ..incident import OwnEventNodes
from ..incident_events import DrawnResults, option
from ..nodes import register_season_content
from .rules import THEME


KIND = "ENTERTAINMENT"
_GOLD, _LIFE, _HOPE = "rogue_4_gold", "rogue_4_hp", "rogue_4_population"
_RELIC = ("pool_relic", 1)


def _drawn(choice_id):
    return DrawnResults(lambda: economy("entertainment.result_weights")[choice_id])


_SIMULATE, _CHANT = "choice_ro4_ent1_1", "choice_ro4_ent1_2"
_SEARCH, _GLANCE = "choice_ro4_ent2_1", "choice_ro4_ent2_2"
_REFUSE, _WITHDRAW = option("choice_ro4_ent3_5"), option("choice_ro4_ent3_10")
# Rows for the engine of 不期而遇; without floors that engine never places them itself.
ENTERTAINMENTS = {
    "scene_ro4_ent1_enter": {
        "floors": (),
        "scenes": {
            "scene_ro4_ent1_enter": (
                option(_SIMULATE, costs=((_GOLD, 2),)), option(_CHANT, costs=((_LIFE, 1),)),
                option("choice_ro4_ent1_9"),
            ),
            "scene_ro4_ent1_1": (option("choice_ro4_ent1_3", (("pool_thought_rare", 1),)),),
            "scene_ro4_ent1_2": (option("choice_ro4_ent1_4", (("pool_thought", 1),)),),
            "scene_ro4_ent1_3": (option("choice_ro4_ent1_5"),),
            "scene_ro4_ent1_4": (
                option("choice_ro4_ent1_6", costs=((_GOLD, 2),)), option("choice_ro4_ent1_7", costs=((_LIFE, 1),)),
                option("choice_ro4_ent1_8"),
            ),
        },
        "outcomes": {
            _SIMULATE: _drawn(_SIMULATE), "choice_ro4_ent1_6": _drawn(_SIMULATE),
            _CHANT: _drawn(_CHANT), "choice_ro4_ent1_7": _drawn(_CHANT),
        },
    },
    "scene_ro4_ent2_enter": {
        "floors": (),
        "scenes": {
            "scene_ro4_ent2_enter": (
                option(_SEARCH, costs=((_HOPE, 2),)), option(_GLANCE, costs=((_HOPE, 1),)),
                option("choice_ro4_ent2_11"),
            ),
            "scene_ro4_ent2_1": (option("choice_ro4_ent2_3", (_RELIC,)),),
            "scene_ro4_ent2_2": (option("choice_ro4_ent2_4", ((_GOLD, 7),)),),
            "scene_ro4_ent2_3": (option("choice_ro4_ent2_5", (("pool_thought", 1),)),),
            "scene_ro4_ent2_4": (
                option("choice_ro4_ent2_12", costs=((_HOPE, 2),)), option("choice_ro4_ent2_13", costs=((_HOPE, 1),)),
                option("choice_ro4_ent2_11"),
            ),
            "scene_ro4_ent2_5": (option("choice_ro4_ent2_6", ((_GOLD, 2),)),),
            "scene_ro4_ent2_6": (option("choice_ro4_ent2_7"),),
            "scene_ro4_ent2_7": (option("choice_ro4_ent2_8"), option("choice_ro4_ent2_9")),
            "scene_ro4_ent2_9": (option("choice_ro4_ent2_10"),),
        },
        "outcomes": {
            _SEARCH: _drawn(_SEARCH), "choice_ro4_ent2_12": _drawn(_SEARCH),
            _GLANCE: _drawn(_GLANCE), "choice_ro4_ent2_13": _drawn(_GLANCE),
        },
        "battle": {"choice_ro4_ent2_10": "ro4_t_8"},
    },
    "scene_ro4_ent3_enter": {
        "floors": (),
        "scenes": {
            "scene_ro4_ent3_enter": (option("choice_ro4_ent3_1", costs=((_GOLD, 5),)), _WITHDRAW),
            "scene_ro4_ent3_1": (option("choice_ro4_ent3_2"), _WITHDRAW),
            # 鸭爵 bids 20 or 30, or lets the run have it for 15 or 25.
            "scene_ro4_ent3_2": (option("choice_ro4_ent3_3"), _WITHDRAW),
            "scene_ro4_ent3_3": (option("choice_ro4_ent3_4", (_RELIC,), ((_GOLD, 15),)), _REFUSE),
            "scene_ro4_ent3_10": (option("choice_ro4_ent3_11", (_RELIC,), ((_GOLD, 25),)), _REFUSE),
            "scene_ro4_ent3_6": (option("choice_ro4_ent3_8"), _WITHDRAW),
            "scene_ro4_ent3_7": (option("choice_ro4_ent3_9", (_RELIC,), ((_GOLD, 35),)), _REFUSE),
            "scene_ro4_ent3_4": (option("choice_ro4_ent3_6"),),
            "scene_ro4_ent3_5": (option("choice_ro4_ent3_7"),),
        },
        "outcomes": {choice: _drawn(choice) for choice in ("choice_ro4_ent3_2", "choice_ro4_ent3_3")},
        "battle": {"choice_ro4_ent3_7": "ro4_e_t_2"},
    },
}


class EntertainmentNodes(OwnEventNodes):
    """ENTERTAINMENT content; the run says on which floors one stands."""

    kind = KIND
    bucket = "entertainmentNodes"
    events = tuple(ENTERTAINMENTS)


ENTERTAINMENT_NODES = EntertainmentNodes()
register_season_content(THEME, KIND, ENTERTAINMENT_NODES)
