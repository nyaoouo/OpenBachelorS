"""rogue_6 沉沦者的黑流树海: parts, 理想域, 应急助力 and 追猎 in the course of a run."""
from ..base import CourseParts
from .employ import ZONE_GRANT_KEY
from .weather import BLACKFLOW_WEATHER


def _hunted(run, stage_id, report_id):
    return any(
        fact["kind"] == "hunt_escape" and fact["reportId"] == report_id and fact["stageId"] == stage_id
        for fact in run.progress["facts"]
    )


def _scrap(run, row, facts):
    return {
        "lost": {}, "buff": {},
        "move": [
            {"id": fact["itemId"], "nodeType": row["type"]} for fact in facts
            if fact["kind"] == "scrap_move" and run.item(fact["itemId"])
        ],
        "identify": [
            {"count": fact["count"], "rewards": [{"id": item_id, "count": 1} for item_id in fact["gains"]]}
            for fact in facts if fact["kind"] == "seed_identify" and fact.get("gains")
        ],
    }


def _node(run, row, facts):
    row["module"]["scrap"] = _scrap(run, row, facts)
    if row["shop"] is not None:
        row["shop"]["recycle"] = [
            {"id": fact["itemId"], "gain": fact["gold"]} for fact in facts
            if fact["kind"] == "scrap_sale" and run.item(fact["itemId"])
        ]
    row["employ"] = [
        {"charId": fact["charId"]} for fact in facts
        if fact["kind"] == "employ_hire" and fact.get("source") != ZONE_GRANT_KEY
    ]
    cleared = next((fact for fact in facts if fact["kind"] == "weather_clear"), None)
    if cleared is not None:
        row["module"]["weather"] = {"clear": {"mainId": cleared["mainId"], "subId": cleared["subId"]}}
    fought = next((fact for fact in facts if fact["kind"] == "battle_finish"), None)
    if fought is not None and (
        fought.get("hunt") or fought.get("reportId") and _hunted(run, fought["stageId"], fought["reportId"])
    ):
        row["module"]["gridZone"] = {"settleBandit": False, "isZoneEndBattle": True}


def _zone(run, row, floor, facts):
    weather = run.progress.get(BLACKFLOW_WEATHER, {}).get("floors", {}).get(str(floor.index))
    if weather is not None:
        row["module"]["weather"] = {"gain": {"mainId": weather["mainId"], "subId": weather["subId"]}}


COURSE = CourseParts(node=_node, zone=_zone)
