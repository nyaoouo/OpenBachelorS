"""rlv2 集成战略: the official review pages and what a settled run adds to them."""
from collections import Counter
from collections.abc import Callable
from dataclasses import dataclass

from ...const.filepath import ROGUELIKE_TOPIC_TABLE
from ...util.const_json_loader import const_json_loader
from ...webview import PAGES
from ...webview.base import WebPage
from ...webview.statistics import statistics_router


RECORDS = "rlv2PlayerSummary"


@dataclass(frozen=True, kw_only=True)
class ReviewPage(WebPage):
    # A started run settles, before its facts go away (totals, counts, theme, run, facts, current, ending number).
    settled: Callable | None = None


def book_summary(player_data, topic, theme, record, run, ending, *, started):
    if not started:
        return
    page = PAGES.get("/is/" + topic)
    if page is None:
        return
    totals = player_data.extra_save.save_obj.setdefault(RECORDS, {}).setdefault(topic, {})
    facts = run.get("facts", ())
    counts = Counter(node=record["cntArrivedNode"])
    for fact in facts:
        kind = fact["kind"]
        if kind == "recruit":
            counts["hope"] += fact["hopeCost"]
            counts["upgrade"] += int(fact["isUpgrade"])
        elif kind == "expedition_depart":
            counts["expedition"] += 1
        elif kind == "node_enter" and fact["nodeType"] == "SACRIFICE":
            counts["sacrifice"] += 1
        elif kind == "item_gain" and fact["itemId"] in theme["items"]:
            if theme["items"][fact["itemId"]]["type"] == "GOLD":
                counts["gold"] += fact["count"]
    if page.settled:
        number = ending.rsplit("_", 1)[-1] if ending else ""
        page.settled(totals, counts, theme, run, facts, player_data["rlv2"]["current"], number if number.isdigit() else None)
    for key, value in counts.items():
        if value:
            totals[key] = totals.get(key, 0) + value


def clear_info(theme, record, *, by_ending):
    """Story endings have numeric suffixes. A special ending need not have a slot on the page."""
    numbers = {
        key: key.rsplit("_", 1)[-1] for key, _ in theme["endings"] if key.rsplit("_", 1)[-1].isdigit()
    }
    grades = {}
    for band in record.get("bandGrade", {}).values():
        for ending, grade in band.items():
            if ending in numbers:
                number = numbers[ending]
                grades[number] = max(grades.get(number, 0), grade)
    if by_ending:
        return grades
    for mode in ("NORMAL", "EASY"):
        wins = record.get("endingCnt", {}).get(mode, {})
        endings = sorted(int(numbers[key]) for key, count in wins.items() if count and key in numbers)
        if endings:
            return {"difficulty": mode, "grade": max(grades.values(), default=0), "endings": endings}
    return None


def review_page(topic, *, settled=None, project=None, by_ending=False, notice=None, detail=None):
    path = "/is/" + topic

    def summary(player_data):
        theme = const_json_loader[ROGUELIKE_TOPIC_TABLE]["details"][topic]
        rogue = player_data["rlv2"]
        themes = rogue["outer"] if "outer" in rogue else {}
        outer = themes[topic] if topic in themes else {}
        record = outer["record"].copy() if "record" in outer else {}
        totals = player_data.extra_save.save_obj.get(RECORDS, {}).get(topic, {})
        data = {key: value for key, value in totals.items() if "/" not in key}
        data["clearInfo"] = clear_info(theme, record, by_ending=by_ending)
        if "bank" in outer and "totalPut" in outer["bank"]:
            data["invest"] = outer["bank"]["totalPut"]
        if project:
            project(data, totals, theme)
        return data

    router = statistics_router(path, summary, notice=notice, detail=detail)
    return ReviewPage(id=path, title="集成战略", router=router, settled=settled)


def group(totals, name):
    prefix = name + "/"
    return {key[len(prefix):]: value for key, value in totals.items() if key.startswith(prefix)}


def top(counts, table, limit=3):
    ordered = sorted((key for key in counts if key in table), key=counts.get, reverse=True)
    return [{"id": key, "name": table[key]["name"], "value": counts[key]} for key in ordered[:limit]]
