"""rogue_5 岁的界园志异: candles, sky battles and copper on the review page."""
from ....const.filepath import ROGUELIKE_TOPIC_TABLE
from ....util.const_json_loader import const_json_loader
from ..player_summary import group, review_page, top
from .copper import THEME
from .course import THROWS
from .sky_nodes import SKY_NODES
from .talents import BANK_SHARE


def _settled(totals, counts, theme, run, facts, current, ending):
    # This page only shows ingots credited through 坎诺特印记.
    counts["gold"] = run.get(BANK_SHARE, 0)
    signs = const_json_loader[ROGUELIKE_TOPIC_TABLE]["modules"][THEME]["copper"]["copperDivineData"]
    for fact in facts:
        kind = fact["kind"]
        if kind == "yan_candle":
            counts["candle"] += 1
            counts["candleByBattle"] += int(fact["source"] == "battle")
        elif kind == "yan_enroll":
            counts["expeditionGuide"] += 1
        elif kind == "battle_finish" and SKY_NODES.get(fact.get("nodeType")):
            counts["skyBattle"] += 1
        elif kind in THROWS and fact.get("sign") in signs:
            counts["copperDraw/" + signs[fact["sign"]]["resultType"]] += 1
        elif kind == "copper_change":
            counts["copperGain/" + fact["coinId"]] += 1
        elif kind == "item_gain" and fact["itemId"] in theme["items"]:
            if theme["items"][fact["itemId"]]["type"] == "COPPER":
                counts["copperGain/" + fact["itemId"]] += fact["count"]


def _project(data, totals, theme):
    data["copperDraw"] = group(totals, "copperDraw")
    coins = group(totals, "copperGain")
    data["copperGain"] = coins
    if most := top(coins, theme["items"], 1):
        data["maxCopperGain"] = most[0]


ENTRY = review_page(THEME, settled=_settled, project=_project, by_ending=True)
