"""rogue_3 探索者的银凇止境: 坍缩, 抗干扰 and 密文板 in the course of a run."""
from ..base import CourseParts
from ..route import theme_module
from .rules import THEME, max_vision


def _values(current):
    return {"vision": current["module"]["vision"]["value"]} if "vision" in current["module"] else {}


def _node(run, row, facts):
    changes = [fact for fact in facts if fact["kind"] == "chaos_change"]
    if changes:
        delta = sum(fact["value"] - fact["preValue"] for fact in changes)
        chaos = {"valueDelta": delta, "chaosGain": [], "chaosLost": []}
        for fact in changes:
            chaos["chaosGain" if fact["gained"] else "chaosLost"].extend(fact.get("paradigms", ()))
        row["module"]["chaos"] = chaos
    if sight := sum(gain["count"] for gain in row["got"] if gain["type"] == "VISION"):
        row["module"]["vision"] = {"valueDelta": sight, "levelDelta": 0}


def _vision(run, floor, facts):
    """抗干扰 when the floor was left, or now on the last one; None when it was not recorded."""
    zones = run.current["map"]["zones"]
    if floor.index == run.current["player"]["cursor"]["zone"]:
        value = _values(run.current).get("vision")
    else:
        zone_id = zones[str(floor.index)]["id"] if str(floor.index) in zones else None
        value = next((
            fact.get("vision") for fact in run.progress["facts"]
            if fact["kind"] == "zone_exit" and fact["zoneId"] == zone_id
        ), None)
    if value is None:
        return None
    row = theme_module(THEME, "vision")["visionDatas"][str(min(value, max_vision()))]
    return {"value": value, "level": row["level"]}


def _zone(run, row, floor, facts):
    row["module"]["totem"] = {"use": [
        {"locationTotemId": fact["totemIds"][0], "effectTotemId": fact["totemIds"][1]} for fact in facts
        if fact["kind"] == "totem_use" and all(run.item(totem_id) for totem_id in fact["totemIds"])
    ]}
    if (vision := _vision(run, floor, facts)) is not None:
        row["module"]["vision"] = vision


COURSE = CourseParts(arrival=("chaos_change",), node=_node, zone=_zone, zone_values=_values)
