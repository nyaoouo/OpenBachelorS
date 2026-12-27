"""rogue_2 水月与深蓝之树: wishes, dice and variations on the review page."""
from ..player_summary import group, review_page
from ..seed_mode import HISTORY_ROWS


def _settled(totals, counts, theme, run, facts, current, ending):
    if ending and "san" in current["module"]:
        key = "san/" + ending
        totals[key] = [*totals.get(key, []), current["module"]["san"]["sanity"]][-HISTORY_ROWS:]
    for fact in facts:
        kind = fact["kind"]
        if kind == "node_enter" and fact["nodeType"] == "WISH":
            counts["wish"] += 1
        elif kind == "floor_variation":
            counts["variation"] += 1
        elif kind in ("dice_roll", "dice_resolve"):
            counts["dice"] += 1


def _project(data, totals, theme):
    data["endingSanList"] = group(totals, "san")


ENTRY = review_page("rogue_2", settled=_settled, project=_project)
