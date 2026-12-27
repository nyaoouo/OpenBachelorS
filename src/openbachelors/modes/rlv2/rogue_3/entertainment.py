"""rogue_3 探索者的银凇止境: 兴致盎然, which stands in 深埋迷境 only, and its three events.

Amounts from the choice descriptions of the topic table; the odds are ours, as `entertainment.result_weights`.
"""
from ...run_economy import economy
from ..incident import IncidentNodes
from ..incident_events import option
from ..nodes import register_season_content
from .depths import GOLD, HOPE, LIFE, VISION, Depths
from .rules import THEME


KIND = "ENTERTAINMENT"
MAX_LIFE, SHIELD, COLLAPSE = "rogue_3_hpmax", "rogue_3_shield", "rogue_3_chaos"
_RELIC = ("pool_relic", 1)
_DEPTHS = Depths("ent3", "play")
_LOST, _LOST_FIVE = "scene_ro3_ent1_5", "choice_ro3_ent1_10"
_HAS_SHIELD, _NO_SHIELD = ("at_least", SHIELD, 1), ("at_most", SHIELD, 0)


class _Results:
    """The results of one choice in the form of an event row's outcomes, with the weights of the run at each draw."""

    def __init__(self, choice_id):
        self.choice_id = choice_id

    def __iter__(self):
        weights = economy("entertainment.result_weights")[self.choice_id]
        return ((weight, {"next": scene_id}) for scene_id, weight in weights.items())


_JOIN, _DRINK = "choice_ro3_ent2_2", "choice_ro3_ent2_8"
_BET, _BET_AGAIN = "choice_ro3_ent1_1", "choice_ro3_ent1_4"
_LEAVE_THEM = option("choice_ro3_ent2_1")
# Rows for the engine of 不期而遇; without floors that engine never places them itself.
ENTERTAINMENTS = {
    "scene_ro3_ent1_enter": {
        "floors": (),
        "scenes": {
            "scene_ro3_ent1_enter": (option(_BET, costs=((GOLD, 3),)), option("choice_ro3_ent1_2")),
            "scene_ro3_ent1_1": (option("choice_ro3_ent1_5", ((GOLD, 4),)),),
            "scene_ro3_ent1_2": (option("choice_ro3_ent1_6", ((SHIELD, 1),)),),
            "scene_ro3_ent1_3": (option("choice_ro3_ent1_7", ((VISION, 1),)),),
            "scene_ro3_ent1_4": (option("choice_ro3_ent1_8", (_RELIC,)),),
            _LOST: (option("choice_ro3_ent1_9"),),
            "scene_ro3_ent1_6": (option(_BET_AGAIN, costs=((GOLD, 3),)), option("choice_ro3_ent1_3")),
            "scene_ro3_ent1_8": (option("choice_ro3_ent1_11"),),
        },
        "outcomes": {choice: _Results(_BET) for choice in (_BET, _BET_AGAIN)},
    },
    "scene_ro3_ent2_enter": {
        "floors": (),
        "scenes": {
            "scene_ro3_ent2_enter": (option(_JOIN), _LEAVE_THEM),
            "scene_ro3_ent2_2": (
                option("choice_ro3_ent2_3", costs=((COLLAPSE, 2),)),
                option("choice_ro3_ent2_4", costs=((SHIELD, 1),), gate=_HAS_SHIELD),
            ),
            "scene_ro3_ent2_3": (
                option("choice_ro3_ent2_5", costs=((MAX_LIFE, 1),), gate=_NO_SHIELD),
                option("choice_ro3_ent2_6", costs=((MAX_LIFE, 1),), gate=_HAS_SHIELD),
                option("choice_ro3_ent2_7", costs=((SHIELD, 1),), gate=_HAS_SHIELD),
            ),
            "scene_ro3_ent2_4": (option("choice_ro3_ent2_9", ((HOPE, 2),)),),
            "scene_ro3_ent2_5": (option("choice_ro3_ent2_10", (_RELIC,)),),
            "scene_ro3_ent2_6": (option("choice_ro3_ent2_11", ((HOPE, 2), _RELIC), ((COLLAPSE, 2),)),),
            "scene_ro3_ent2_7": (option(_DRINK, costs=((LIFE, 3),)), _LEAVE_THEM),
        },
        "outcomes": {choice: _Results(_JOIN) for choice in (_JOIN, _DRINK)},
    },
    "scene_ro3_ent3_enter": _DEPTHS.event,
}


class EntertainmentNodes(IncidentNodes):
    """ENTERTAINMENT content; the layouts of 深埋迷境 place it."""

    kind = KIND
    bucket = "entertainmentNodes"

    def room(self, route, floor):
        return 0

    def floor_scene(self, route, floor, rng):
        return rng.choice(tuple(ENTERTAINMENTS))

    def enter_scene(self, route, rng):
        return None

    def place(self, route, zone, floor):
        return []

    def options(self, route, scene_id, record):
        tries = record["tries"] if "tries" in record else 0
        if (drawn := _DEPTHS.options(route, scene_id, tries)) is not None:
            return drawn
        if scene_id == _LOST and "lost" in record and record["lost"] == 5:
            return (option(_LOST_FIVE, (_RELIC,)),)
        return super().options(route, scene_id, record)

    def outcome(self, route, scene_id, choice_id, record):
        tries = record["tries"] if "tries" in record else 0
        found = _DEPTHS.outcome(route, choice_id, tries)
        return super().outcome(route, scene_id, choice_id, record) if found is None else found

    def chosen(self, route, record, scene_id, choice_id):
        follow = super().chosen(route, record, scene_id, choice_id)
        if choice_id in (_BET, _BET_AGAIN):
            lost = follow is not None and follow["sceneId"] == _LOST
            record["lost"] = (record["lost"] if "lost" in record else 0) + 1 if lost else 0
        return follow


register_season_content(THEME, KIND, EntertainmentNodes())
