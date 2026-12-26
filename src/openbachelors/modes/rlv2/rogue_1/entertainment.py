"""rogue_1 傀影与猩红孤钻: the nodes of 幕间余兴 and their four scenes.

Amounts from the choice descriptions of the topic table, results from PRTS 事件一览; the odds are ours,
as `entertainment.result_weights`.
"""
from ...run_economy import economy
from ..incident import LEAVE
from ..incident_events import option
from ..nodes import register_node_content
from .incidents import RELIC_POOL, SINGLE_TICKET_POOL
from .own_events import OwnEventNodes


KIND = "ENTERTAINMENT"
GOLD, LIFE, HOPE = "rogue_1_gold", "rogue_1_hp", "rogue_1_population"


class _Results:
    """The results of one choice in the form of an event row's outcomes, with the weights of the run at each draw."""

    def __init__(self, choice_id):
        self.choice_id = choice_id

    def __iter__(self):
        weights = economy("entertainment.result_weights")[self.choice_id]
        return ((weight, {"next": scene_id}) for scene_id, weight in weights.items())


def _scenes(name, enter, **scenes):
    rows = {f"scene_{name}_{number[1:]}": options for number, options in scenes.items()}
    return {f"scene_{name}_enter": enter, **rows}


_COIN = (option("choice_ent1_1", costs=((GOLD, 2),)), option("choice_ent1_8"))
_STORY = (option("choice_ent2_1", costs=((GOLD, 5),)), option("choice_ent2_4"))
_MORE_WINE = (option("choice_ent3_4"), option("choice_ent3_5"))
_DIG = (
    option("choice_ent4_1", costs=((HOPE, 2),)), option("choice_ent4_2", costs=((HOPE, 1),)),
    option("choice_ent4_9"),
)
# Rows for the engine of 不期而遇; without floors that engine never places them itself.
ENTERTAINMENTS = {
    "scene_ent1_enter": {
        "floors": (),
        "scenes": _scenes(
            "ent1", _COIN, _1=_COIN,
            _2=(option("choice_ent1_2", ((GOLD, 1),)),), _3=(option("choice_ent1_3", ((GOLD, 3),)),),
            _4=(option("choice_ent1_4", ((LIFE, 1),)),), _5=(option("choice_ent1_5", ((RELIC_POOL, 1),)),),
            _6=(option("choice_ent1_6"),), _7=(option("choice_ent1_7", ((GOLD, 5),)),),
        ),
        "outcomes": {"choice_ent1_1": _Results("choice_ent1_1")},
    },
    "scene_ent2_enter": {
        "floors": (),
        "scenes": _scenes(
            "ent2", _STORY, _1=_STORY,
            _2=(option("choice_ent2_2", ((RELIC_POOL, 1),)),), _3=(option("choice_ent2_3"),),
        ),
        "outcomes": {"choice_ent2_1": _Results("choice_ent2_1")},
    },
    "scene_ent3_enter": {
        "floors": (),
        "scenes": _scenes(
            "ent3", (
                option("choice_ent3_1", ((GOLD, 6),), ((LIFE, 2),)),
                option("choice_ent3_2", ((SINGLE_TICKET_POOL, 1),), ((LIFE, 3),)),
                option("choice_ent3_3", ((RELIC_POOL, 1),), ((LIFE, 6),)),
                option("choice_ent3_5"),
            ),
            _1=_MORE_WINE, _2=_MORE_WINE, _3=_MORE_WINE,
        ),
    },
    "scene_ent4_enter": {
        "floors": (),
        "scenes": _scenes(
            "ent4", _DIG, _1=_DIG,
            _2=(option("choice_ent4_3", ((RELIC_POOL, 1),)),), _3=(option("choice_ent4_4", ((LIFE, 4),)),),
            _4=(option("choice_ent4_5", ((GOLD, 7),)),), _5=(option("choice_ent4_6", ((LIFE, 2),)),),
            _6=(option("choice_ent4_7", ((GOLD, 2),)),), _7=(option("choice_ent4_8"),),
        ),
        "outcomes": {"choice_ent4_1": _Results("choice_ent4_1"), "choice_ent4_2": _Results("choice_ent4_2")},
    },
}
# last scene -> the option which gives back what the node took
REFUNDS = {
    "scene_ent1_8": "choice_ent1_9", "scene_ent2_4": "choice_ent2_5",
    "scene_ent3_4": "choice_ent3_6", "scene_ent4_8": "choice_ent4_10",
}


class EntertainmentNodes(OwnEventNodes):
    """ENTERTAINMENT content; the held 剧目 says whether a cost is waived or given back."""

    kind = KIND
    bucket = "entertainmentNodes"
    events = tuple(ENTERTAINMENTS)

    def options(self, route, scene_id, record):
        if scene_id not in REFUNDS:
            return super().options(route, scene_id, record)
        leave = (option(LEAVE),)
        if "spent" not in record or not route.refunds_entertainment():
            return leave
        return (option(REFUNDS[scene_id], tuple(record["spent"].copy().items())), *leave)

    def available(self, route, scene_id, record):
        entries = super().available(route, scene_id, record)
        if not route.waives_entertainment_cost():
            return entries
        return [option(choice, rewards, gate=gate) for choice, _, rewards, gate in entries]

    def chosen(self, route, record, scene_id, choice_id):
        paid = self.costs(route, scene_id, choice_id, record)
        priced = any(choice == choice_id and costs for choice, costs, _, _ in self.options(route, scene_id, record))
        follow = super().chosen(route, record, scene_id, choice_id)
        # Each further option of the visit draws anew.
        record["tries"] = (record["tries"] if "tries" in record else 0) + 1
        if paid:
            spent = record["spent"].copy() if "spent" in record else {}
            for item_id, count in paid:
                spent[item_id] = spent.get(item_id, 0) + count
            record["spent"] = spent
        elif priced:
            route.use_entertainment_waiver()
        return follow


register_node_content(KIND, EntertainmentNodes())
