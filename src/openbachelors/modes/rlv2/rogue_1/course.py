"""rogue_1 傀影与猩红孤钻: 剧目 in the course of a run."""
from ..base import CourseParts


def _node(run, row, facts):
    gained = [fact["itemId"] for fact in facts if fact["kind"] == "capsule_gain" and run.item(fact["itemId"])]
    if gained and row["battle"] is not None:
        row["battle"]["newCapsule"] = gained[-1]


COURSE = CourseParts(node=_node)
