import random

from .opening_roguelike_blackflow import (
    BLACKFLOW_ALT_STAGE, BLACKFLOW_DEFAULT_STAGE, BLACKFLOW_EXPEDITION, BLACKFLOW_HARD_STAGE, BLACKFLOW_STORY,
)
from .opening_roguelike_blackflow_expedition import EXPEDITION_RELIC
from .opening_roguelike_blackflow_sun import BLACKFLOW_SUN, BLUEPRINT_RELIC, PACT_RELIC
from .opening_roguelike_blackflow_tuning import CEREMONY_SCENE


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


def blackflow_ending_floor(index, destination, node_index, *, empty_type, types, seed):
    from .opening_roguelike_map import stage_choices

    zone_id = destination["zoneId"]
    # Both destinations are logical floor VI, but have separate pairs of ordinary and emergency stages.
    pool = 6 if zone_id == "zone_6" else 7
    battles, _, _ = stage_choices("rogue_6")
    rng = random.Random(f"{seed}:{zone_id}")
    normal = rng.choice(battles[pool, "n"])
    elite = next(key for key in battles[pool, "e"] if key.replace("_e_", "_n_") != normal)
    nodes = {}

    def add(x, y, kind, *following, stage=None):
        key = node_index(x, y)
        nodes[key] = {
            "index": key, "pos": {"x": x, "y": y}, "visibility": 0, "type": kind,
            "next": [{"x": a, "y": b} for a, b in following],
        }
        if stage:
            nodes[key]["stage"] = stage

    # Local fixed routes leave a direct approach and a second, optional combat within five steps.
    if pool == 6:
        # The ceremony stands right of the start. Both ways to the boss take five orthogonal steps;
        # after an escaped pursuit on floor V only four are left, and the pursuit there leads to the same boss.
        add(0, 0, empty_type, (1, 0))
        add(1, 0, BLACKFLOW_STORY, (2, 0), (1, 1))
        nodes[node_index(1, 0)]["realContent"] = {"scene": CEREMONY_SCENE}
        add(1, 1, empty_type, (2, 1))
        add(2, 0, types["battle"], (3, 0), stage=normal)
        add(2, 1, types["elite"], (3, 1), stage=elite)
        add(3, 0, empty_type, (4, 1), (3, 1))
        add(3, 1, empty_type, (4, 1))
        add(4, 1, types["boss"], stage=destination["stageId"])
    else:
        add(0, 0, empty_type, (1, 0))
        add(1, 0, empty_type, (2, 0), (2, 1))
        add(2, 0, types["battle"], (3, 0), (3, 1), stage=normal)
        add(2, 1, types["elite"], (3, 1), stage=elite)
        # The native foot search needs an orthogonal path alongside the diagonal.
        add(3, 0, empty_type, (4, 1), (3, 1))
        add(3, 1, empty_type, (4, 1))
        add(4, 1, types["boss"], stage=destination["stageId"])
    return {"id": zone_id, "index": index, "variation": [], "nodes": nodes}
