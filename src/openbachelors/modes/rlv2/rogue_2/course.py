"""rogue_2 水月与深蓝之树: the ending page, which shows 灯火, 启示, 排异反应 and the dice in place of the course.

Form: `RL02EndingFrameViewModel` of the client. Its `special` part stays out: the exploits it tells are not recorded.
"""
from ..base import CourseParts
from ..course import walk
from ..game import roguelike_theme
from .dice import dice_table
from .mutation import EVOLUTION


# rows of 灯火 the page has room for
LAMP_FLOORS = 7


def _lamp(current):
    return {"san": current["module"]["san"]["sanity"]} if "san" in current["module"] else {}


def _lamp_floors(detail, current, facts):
    rows = [
        {"zoneId": fact["zoneId"], "san": fact["san"]} for fact in facts
        if fact["kind"] == "zone_exit" and "san" in fact
    ]
    _, floors = walk(facts, current)
    zones, zone = current["map"]["zones"], str(current["player"]["cursor"]["zone"])
    if floors and zone in zones:
        rows.append({"zoneId": zones[zone]["id"], **_lamp(current)})
    return [row for row in rows if row["zoneId"] in detail["zones"]][-LAMP_FLOORS:]


def _mutation(current):
    affected = {
        inst_id: buff for inst_id, char in current["troop"]["chars"].items() for buff in char.get("charBuff", ())
        if "_mutation_" in buff and buff != EVOLUTION
    }
    return {"id": next(iter(affected.values())), "chars": list(affected)} if affected else None


def _page(page, current, progress):
    detail, facts = roguelike_theme("rogue_2"), progress.get("facts", ())
    events = dice_table()["diceEvents"]
    page["zones"] = []
    if "san" in current["module"] and (floors := _lamp_floors(detail, current, facts)):
        page["san"] = {"end": current["module"]["san"]["sanity"], "zone": floors}
    held = (row if isinstance(row, str) else row["buffId"] for row in current["buff"]["squadBuff"])
    page["virtue"] = [virtue_id for virtue_id in held if virtue_id in detail["squadBuffData"]]
    if (mutation := _mutation(current)) is not None:
        page["mutation"] = mutation
    page["dice"] = [
        {"id": fact["eventId"], "result": fact["roll"]} for fact in facts
        if fact["kind"] == "dice_resolve" and fact["eventId"] in events
    ]


COURSE = CourseParts(zone_values=_lamp, page=_page)
