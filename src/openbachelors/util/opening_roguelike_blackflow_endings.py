from .opening_roguelike_blackflow import (
    BLACKFLOW_ALT_STAGE, BLACKFLOW_DEFAULT_STAGE, BLACKFLOW_EXPEDITION, BLACKFLOW_HARD_STAGE,
)
from .opening_roguelike_blackflow_expedition import EXPEDITION_RELIC
from .opening_roguelike_blackflow_sun import BLACKFLOW_SUN, BLUEPRINT_RELIC, PACT_RELIC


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


def select_blackflow_ending_marker(floor, stage_id, relic_ids, *, progress=None):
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


def blackflow_ending_destination(progress, relic_ids=()):
    destination = BLACKFLOW_ENDING_DESTINATIONS.get(progress.get(BLACKFLOW_ENDINGS))
    if destination and destination["stageId"] == "ro6_b_7" and BLUEPRINT_RELIC in relic_ids:
        return {**destination, "stageId": "ro6_b_7_b"}
    return destination
