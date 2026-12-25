"""rogue_5 岁的界园志异: 投钱, 通宝 and 伺烛客 in the course of a run."""
from ..base import CourseParts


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


def _zone(run, row, floor, facts):
    row["module"]["copper"] = {"draw": _throws(run, floor.arrival)}


COURSE = CourseParts(arrival=("yan_candle",), node=_node, zone=_zone)
