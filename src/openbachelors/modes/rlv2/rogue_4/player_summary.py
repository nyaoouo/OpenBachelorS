"""rogue_4 萨卡兹的无终奇语: thoughts and alchemy on the review page."""
from ..player_summary import group, review_page
from ..route import theme_module


THEME = "rogue_4"


def _settled(totals, counts, theme, run, facts, current, ending):
    fragments = theme_module(THEME, "fragment")["fragmentData"]
    for fact in facts:
        if fact["kind"] != "item_gain":
            continue
        item = fact["itemId"]
        if item in fragments:
            counts["fragment/" + fragments[item]["type"].lower()] += fact["count"]
        if fact["source"] == "alchemy" and item in theme["items"]:
            kind = theme["items"][item]["type"]
            if kind in ("RELIC", "SHIELD", "POPULATION"):
                counts["alchemy/" + kind.lower()] += fact["count"]


def _project(data, totals, theme):
    data["fragment"] = group(totals, "fragment")
    data["alchemy"] = group(totals, "alchemy")


ENTRY = review_page(THEME, settled=_settled, project=_project)
