"""rogue_4 萨卡兹的无终奇语: 思绪, 去伪存真, 年代 and 印象固化 in the course of a run."""
from ..base import CourseParts
from .disaster import changes
from .node_upgrade import table


def _alchemy(run, facts):
    """What 去伪存真 gave; a relic shows among the gains of the node."""
    return [
        {"id": fact["itemId"], "type": row["type"], "count": fact["count"]} for fact in facts
        if fact["kind"] == "item_gain" and fact["source"] == "alchemy" and (row := run.item(fact["itemId"]))
        and row["type"] != "RELIC"
    ]


def _node(run, row, facts):
    if made := _alchemy(run, facts):
        row["alchemy"] = {"reward": made}
        row["got"] = [gain for gain in row["got"] if gain not in made]
    if shown := [{"gain": fact["gain"], "disasterId": fact["disasterId"]} for fact in changes(facts)]:
        row["module"]["disaster"] = {"changeList": shown}
    pieces = run.current["module"]["fragment"]["fragments"] if "fragment" in run.current["module"] else {}
    used, lost = [], []
    for fact in facts:
        if fact["kind"] == "inspiration_use":
            used.append(fact["fragmentId"])
        elif fact["kind"] == "node_reroll":
            used.extend(pieces[index]["id"] for index in fact["fragmentIds"] if index in pieces)
        elif fact["kind"] == "fragment_drop":
            lost.append(fact["fragmentId"])
        elif fact["kind"] == "alchemy":
            lost.extend(fact["fragmentIds"])
    used, lost = ([item_id for item_id in ids if run.item(item_id)] for ids in (used, lost))
    if used or lost:
        row["module"]["fragment"] = {"endState": "NONE", "useFragment": used, "lostFragment": lost}


def _upgraded_types(facts, kind, items):
    ids = {fact["upgradeId"] for fact in facts if fact["kind"] == kind}
    return [node_type for node_type, row in table() if any(item["upgradeId"] in ids for item in items(row))]


def _zone(run, row, floor, facts):
    row["module"]["nodeUpgrade"] = {
        "permUpgradeNodeType": _upgraded_types(facts, "perm_upgrade", lambda kind: kind["permItemList"].copy()),
        "tempUpgradeNodeType": _upgraded_types(
            facts, "temp_upgrade", lambda kind: [item for _, item in kind["tempItemList"]],
        ),
    }


COURSE = CourseParts(arrival=("inspiration_use", "node_reroll", "fragment_drop"), node=_node, zone=_zone)
