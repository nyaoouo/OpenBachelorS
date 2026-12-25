from ..game import RUN_PROGRESS
from ..meta import _talent_config, _theme_config
from .talents import BLACKFLOW_LIFE_GAME
from .rules import (
    BLACKFLOW_ALT_STAGE, BLACKFLOW_DEFAULT_STAGE, BLACKFLOW_EXPEDITION, BLACKFLOW_HARD_STAGE, BLACKFLOW_RULES,
    MEMORY_ZONE, PORTAL_ZONE_BASE,
)
from .expedition import EXPEDITION_RELIC
from .ending_4 import BLACKFLOW_SUN, BLUEPRINT_RELIC, PACT_RELIC


BLACKFLOW_ENDINGS = "blackflowEndings"
BLACKFLOW_ENDING_FLOOR = 6
BLACKFLOW_ENDING_STEPS = 5
BLACKFLOW_ENDING_PRIORITY_UNVERIFIED = "unverified"
BLACKFLOW_ENDING_DESTINATIONS = {
    EXPEDITION_RELIC: {
        "zoneId": "zone_6", "stageId": "ro6_b_6", "endingId": "ro6_ending_3",
    },
    PACT_RELIC: {
        "zoneId": "zone_7", "stageId": "ro6_b_7", "endingId": "ro6_ending_4",
    },
}


def select_ending_marker(floor, stage_id, relic_ids, *, progress=None):
    if floor != 5 or stage_id not in (BLACKFLOW_DEFAULT_STAGE, BLACKFLOW_ALT_STAGE, BLACKFLOW_HARD_STAGE):
        return None
    markers = BLACKFLOW_ENDING_DESTINATIONS.keys() & set(relic_ids)
    if len(markers) > 1:
        return BLACKFLOW_ENDING_PRIORITY_UNVERIFIED
    marker = next(iter(markers), None)
    if progress:
        if marker == EXPEDITION_RELIC:
            expedition = progress.get(BLACKFLOW_EXPEDITION, {})
            if expedition.get("phase") != "returned" or expedition.get("relicId") != marker:
                return None
        if marker == PACT_RELIC:
            sun = progress.get(BLACKFLOW_SUN, {})
            if sun.get("phase") != "resolved" or not sun.get("reportId") or not sun.get("pactClaimed"):
                return None
    return marker


def ending_destination(progress, relic_ids=()):
    destination = BLACKFLOW_ENDING_DESTINATIONS.get(progress.get(BLACKFLOW_ENDINGS))
    if destination and destination["stageId"] == "ro6_b_7" and BLUEPRINT_RELIC in relic_ids:
        return {**destination, "stageId": "ro6_b_7_b"}
    return destination


def end_zone(current, progress, level, zone, ending):
    """A side floor counts as the floor it was entered from; floor six ends in the zone of the carried marker."""
    if zone == MEMORY_ZONE["index"]:
        return 4, MEMORY_ZONE["id"]
    if zone > PORTAL_ZONE_BASE:
        return zone - PORTAL_ZONE_BASE, current["map"]["zones"][str(zone)]["id"]
    if level == BLACKFLOW_ENDING_FLOOR and (destination := ending_destination(progress)):
        return level, destination["zoneId"]
    return None


def ending_paid(extra, progress, ending):
    """Each unlocked stomach node credits the bank; only manual investments count toward TOTAL_SUM."""
    run = extra.get(RUN_PROGRESS, {})
    if BLACKFLOW_RULES not in run:
        return
    theme = _theme_config("rogue_6")
    if ending not in theme["endings"]:
        return
    nodes = _talent_config("rogue_6")["developments"]
    count = sum(
        node in nodes and nodes[node]["buffName"] == "瘤胃"
        for node in run.get(BLACKFLOW_LIFE_GAME, ())
    )
    if not count:
        return
    bank = progress["bank"]
    limit = theme["gameConst"]["bankMaxGold"]
    if bank["current"] < limit:
        bank["current"] = min(limit, bank["current"] + 5 * count)
        bank["record"] = max(bank["record"], bank["current"])


def refresh_endbooks(theme, progress, endings):
    """Unlock endbook chapters earned by the recorded ordinary ending clears."""
    if "endings" not in theme or "ro6_ending_1" not in theme["endings"] or "NORMAL" not in endings:
        return
    counts = endings["NORMAL"]
    for _, book in theme["archiveComp"]["endbook"]["endbook"]:
        ending = book["endingId"]
        if ending not in theme["endings"] or ending not in counts:
            continue
        count = counts[ending]
        if type(count) is not int or count < 1:
            continue
        for chapter in book["clientEndbookItemDatas"].copy():
            # The other chapters name no story that would unlock them, so they come with the first clear.
            if chapter["unlockDesc"] == f'见证3次“{book["title"]}”' and count < 3:
                continue
            collect = progress["collect"]
            if "endBook" not in collect:
                collect["endBook"] = {}
            entries = collect["endBook"]
            chapter_id = chapter["endBookId"]
            if chapter_id not in entries or entries[chapter_id]["state"] < 1:
                entries[chapter_id] = {"state": 1, "progress": None}
