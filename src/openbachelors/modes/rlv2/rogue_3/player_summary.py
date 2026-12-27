"""rogue_3 探索者的银凇止境: collapse, foresight and totems on the review page."""
from ..player_summary import group, review_page
from ..route import theme_module
from .rules import THEME, max_vision


def _settled(totals, counts, theme, run, facts, current, ending):
    if ending and "vision" in current["module"]:
        value = min(current["module"]["vision"]["value"], max_vision())
        level = theme_module(THEME, "vision")["visionDatas"][str(value)]["level"]
        counts[f"vision{level}/{ending}"] += 1
    totems = theme_module(THEME, "totemBuff")["totemBuffDatas"]
    for fact in facts:
        kind = fact["kind"]
        if kind == "chaos_change":
            counts["chaosGain"] += fact["gained"]
            counts["chaosLost"] += fact["lost"]
        elif kind == "sami_predict":
            counts["predict/" + fact["predicted"]] += 1
        elif kind == "totem_use":
            counts["totemUse"] += 1
            counts["enchant"] += int(fact["synergy"])
        elif kind == "item_gain" and fact["itemId"] in totems:
            totem = totems[fact["itemId"]]
            counts["totem"] += fact["count"]
            if totem["pos"] == "LOCATION":
                counts["color/" + totem["color"].lower()] += fact["count"]


def _project(data, totals, theme):
    data["predict"] = group(totals, "predict")
    data["color"] = group(totals, "color")
    data["vision"] = [group(totals, f"vision{index}") for index in range(1, 6)]


ENTRY = review_page(THEME, settled=_settled, project=_project)
