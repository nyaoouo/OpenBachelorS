"""rogue_6 沉沦者的黑流树海: exploration, parts and weather on the review page."""
from ....const.filepath import ROGUELIKE_TOPIC_TABLE
from ....util.const_json_loader import const_json_loader
from ..player_summary import group, review_page, top
from .employ import ZONE_GRANT_KEY
from .ending_4 import BLACKFLOW_SUN
from .grid_zone import BLACKFLOW_LAYOUTS, is_island_cell
from .residents import RESIDENT_STRONGHOLD_CLEAR, ROAMING_STAGES
from .rules import MEMORY_ZONE
from .scrap import BLACKFLOW_SCRAP, parts_gained
from .weather import BLACKFLOW_WEATHER


def _weather():
    return const_json_loader[ROGUELIKE_TOPIC_TABLE]["modules"]["rogue_6"]["weather"]["mainWeatherData"]


def _settled(totals, counts, theme, run, facts, current, ending):
    counts["explore"] = int(run.get(BLACKFLOW_SUN, {}).get("phase") == "resolved")
    counts["islandMeet"] = len({
        step["zone"] for _, step in current["player"]["trace"]
        if str(step["zone"]) in run.get(BLACKFLOW_LAYOUTS, {})
        and step["position"] and is_island_cell(run, step["zone"], step["position"])
    })
    counts["moveCostAp"] = run.get("apSpent", 0)
    counts["moveWalk"] = run.get("walks", 0)
    counts["node"] = sum(f["kind"] == "node_enter" and f["nodeType"] != "EMPTY" for f in facts)
    if "weather" in current["module"]:
        counts["weather/node"] = current["module"]["weather"]["weatherStep"]
    for kind in run.get(BLACKFLOW_SCRAP, {}).get("gainTypes", ()):
        counts["typeGain/" + kind] += 1
    weather = _weather()
    visited = {"zone_" + str(f["floor"]) for f in facts if f["kind"] == "floor_enter"} | {MEMORY_ZONE["id"]}
    for state in run.get(BLACKFLOW_WEATHER, {}).get("floors", {}).values():
        key = state["mainId"]
        if state["zoneId"] in visited and key in weather:
            counts["met/" + key] += 1
            counts["weather/positiveGain"] += int(weather[key]["isPositive"])
    for fact in facts:
        kind = fact["kind"]
        if kind == "scrap_move":
            counts["moveVehicle"] += 1
            counts["use/" + fact["itemId"]] += 1
        elif kind == "scrap_sale":
            counts["scrap/recycle"] += fact["count"]
            counts["scrap/profit"] += fact["gold"]
            counts["sale/" + fact["itemId"]] += fact["gold"]
        elif kind == "seed_identify":
            counts["scrapIdentify"] += fact["count"]
        elif kind == "weather_clear":
            key = fact["mainId"]
            if key in weather and not weather[key]["isPositive"]:
                counts["weather/negativeClear"] += 1
        elif kind == "employ_hire" and fact.get("source") != ZONE_GRANT_KEY:
            counts["mercenaryGain"] += 1
        elif kind == RESIDENT_STRONGHOLD_CLEAR:
            counts["settleSavage"] += 1
        elif kind == "battle_finish":
            if fact["won"] and fact["stageId"] in ROAMING_STAGES:
                counts["settleBandit"] += 1
            if fact.get("hunt"):
                counts["endZoneBattle/zone_" + str(fact["floor"])] += 1
    totals["scrap/gainMax"] = max(totals.get("scrap/gainMax", 0), parts_gained(run))


def _project(data, totals, theme):
    items = theme["items"]
    scrap = group(totals, "scrap")
    scrap["typeGain"] = group(totals, "typeGain")
    scrap["top3Use"] = top(group(totals, "use"), items)
    if best := top(group(totals, "sale"), items, 1):
        scrap["topProfit"] = {**best[0], "profit": best[0]["value"]}
    data["scrap"] = scrap
    data["endZoneBattle"] = group(totals, "endZoneBattle")
    weather = _weather()
    rows = top(group(totals, "met"), weather)
    data["weather"] = {
        **group(totals, "weather"),
        "top3": [{**row, "isPositive": weather[row["id"]]["isPositive"]} for row in rows],
    }


ENTRY = review_page("rogue_6", settled=_settled, project=_project, by_ending=True)
