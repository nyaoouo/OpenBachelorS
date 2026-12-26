"""rogue_5 岁的界园志异: 投钱, 通宝 and 伺烛客 in the course of a run."""
from ..base import CourseParts
from ..course import shop
from .sky_nodes import SKY_NODES


THROWS = ("yan_copper_draw", "yan_copper_redraw", "yan_copper_throw")


def _throws(run, facts):
    """The throws whose coins and sign were recorded."""
    return [
        {"copperId": [coin for coin in fact["coins"] if run.item(coin)], "divineEventId": fact["sign"]}
        for fact in facts if fact["kind"] in THROWS and fact.get("sign")
    ]


def _node(run, row, facts):
    lost = [fact["lostId"] for fact in facts if fact["kind"] == "copper_change" and run.item(fact.get("lostId"))]
    draws = _throws(run, facts)
    if lost or draws:
        row["module"]["copper"] = {"lost": lost, "draw": draws}
    by_candle = {
        run.char_id(fact["charInstId"]) for fact in facts
        if fact["kind"] == "expedition_depart" and fact.get("hpCost")
    }
    for sent in row["expedition"]:
        if sent["charId"] in by_candle:
            sent["type"] = "CANDLE"
    # A source with a text of its own would hide the recruits of the node.
    lit = [
        {"charId": char_id, "src": "NONE"} for fact in facts
        if fact["kind"] == "yan_candle" and (char_id := run.char_id(fact["charInstId"])) is not None
    ]
    if lit:
        row["module"]["candle"] = {"chars": lit}


def _sky(run, row, floor):
    """A zone of 岁兽残识: the client reads the kind of a node from module.sky when its type is NONE."""
    sky = run.current["module"].get("sky")
    if sky is None or str(floor.index) not in sky["zones"]:
        return
    nodes = sky["zones"][str(floor.index)]["nodes"]
    kinds = {kind.type: kind.id for kind in SKY_NODES}
    row["type"] = "SP"
    for step in row["steps"]:
        step["type"] = "NONE"
        step["module"]["sky"] = {"type": kinds[nodes[step["index"]]["type"]]}
    shops = [step for step in row["steps"] if step["module"]["sky"]["type"] == "SHOP"]
    stops = [stop for stop in floor.stops if kinds[nodes[stop.entered["nodeId"]]["type"]] == "SHOP"]
    for step, stop in zip(shops, stops, strict=True):
        step["shop"] = shop(run, stop.facts)


def _zone(run, row, floor, facts):
    row["module"]["copper"] = {"draw": _throws(run, floor.arrival)}
    _sky(run, row, floor)


COURSE = CourseParts(arrival=("yan_candle",), node=_node, zone=_zone)
