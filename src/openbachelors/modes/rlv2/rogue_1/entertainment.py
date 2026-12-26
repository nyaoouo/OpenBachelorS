"""rogue_1 傀影与猩红孤钻: the nodes of 幕间余兴 and their four scenes.

Amounts from the choice descriptions of the topic table, results from PRTS 事件一览; place and odds are ours,
as `entertainment.*` rows.
"""
from random import Random

from ...run_economy import economy
from ..incident import LEAVE, IncidentNodes
from ..incident_events import option
from ..nodes import NODE_KINDS, place_node, register_node_content
from .incidents import RELIC_POOL, SINGLE_TICKET_POOL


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


def place_in_second_column(zone, node_index, scene):
    """Add the node in column 2 on its first free row, reached from the lower battle lane."""
    nodes = zone["nodes"]
    lanes = [node for node in nodes.values() if node["pos"]["x"] == 1 and "stage" in node]
    siblings = [node for node in nodes.values() if node["pos"]["x"] == 2 and node["next"]]
    row = next((y for y in range(1, 4) if node_index(2, y) not in nodes), None)
    if len(lanes) != 2 or not siblings or row is None:
        return None
    lower = max(lanes, key=lambda node: node["pos"]["y"])
    sibling = min(siblings, key=lambda node: node["pos"]["y"])
    return place_node(zone, node_index, 2, row, NODE_KINDS[KIND], scene, lower, sibling)


class EntertainmentNodes(IncidentNodes):
    """ENTERTAINMENT content; the held 剧目 says whether a cost is waived or given back."""

    kind = KIND
    bucket = "entertainmentNodes"

    def content(self, route):
        rows = super().content(route)
        return rows if rows is not None and "scene_ent1_enter" in rows else None

    def enter_scene(self, route, rng):
        return rng.choice(list(ENTERTAINMENTS)) if self.content(route) is not None else None

    def place(self, route, zone, floor):
        # This content is asked for every season, so the season's own rows are read after its check.
        if self.content(route) is None or zone["id"] != f"zone_{floor}" or floor not in economy("entertainment.floors"):
            return []
        rng = Random(f"{route.procedural_seed()}:entertainment:{floor}")
        if rng.random() >= economy("entertainment.chance"):
            return []
        node = place_in_second_column(zone, route.get_node_idx, self.enter_scene(route, rng))
        return [node["index"]] if node is not None else []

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
