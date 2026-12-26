"""rogue_5 岁的界园志异, module SKY: the kinds of node of 岁兽残识."""
from collections.abc import Callable, Mapping
from dataclasses import dataclass, field

from ....registry import Entry, Registry


@dataclass(frozen=True, kw_only=True)
class SkyNode(Entry):
    """One kind of node of 岁兽残识; its id is the key of sky.nodeData."""

    # the client's flag of the kind (RoguelikeSkyZoneNodeType), kept in module.sky
    type: int
    # the run stepped on the node, its candle paid: (route, current, node_id, record); puts the pending event
    opened: Callable
    # a zone is built: (rng, zone_id, grade, taken) -> (module fields, saved record); taken = scenes and stages in use
    drawn: Callable | None = None
    # False: the candle is taken when the node is passed, not by the step
    pays_step: bool = True
    # hosted scenes the kind opens: enter scene -> row as in incident_events, with floors ()
    scenes: Mapping = field(default_factory=dict)
    # effects its options name: name -> (route, key) -> event to put before the next scene, or None
    effects: Mapping = field(default_factory=dict)


def pass_node(route, current, node_id, record):
    """The handler of a kind without content: the node is passed at once."""
    route.pass_sky_node()


def _nodes():
    from . import sky_battle, sky_events, sky_games, sky_market, sky_shop, sky_swap, sky_trials

    parts = (sky_battle, sky_trials, sky_events, sky_shop, sky_swap, sky_games, sky_market)
    return (SkyNode(id="ORIGIN", type=1, opened=pass_node), *(node for part in parts for node in part.NODES))


SKY_NODES = Registry("rogue_5 sky node", _nodes)
