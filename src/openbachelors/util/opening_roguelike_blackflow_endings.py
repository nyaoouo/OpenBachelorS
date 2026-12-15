import random

from .opening_roguelike_blackflow import (
    BLACKFLOW_ALT_STAGE, BLACKFLOW_DEFAULT_STAGE, BLACKFLOW_EXPEDITION, BLACKFLOW_RULES,
)
from .opening_roguelike_blackflow_expedition import EXPEDITION_RELIC
from .opening_roguelike_blackflow_sun import BLACKFLOW_SUN, PACT_RELIC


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
    if floor != 5 or stage_id not in (BLACKFLOW_DEFAULT_STAGE, BLACKFLOW_ALT_STAGE):
        return None
    markers = BLACKFLOW_ENDING_DESTINATIONS.keys() & set(relic_ids)
    if len(markers) > 1:
        return BLACKFLOW_ENDING_PRIORITY_UNVERIFIED
    marker = next(iter(markers), None)
    if progress and progress.get(BLACKFLOW_RULES, {}).get("layoutVersion") == 2:
        if marker == EXPEDITION_RELIC:
            expedition = progress.get(BLACKFLOW_EXPEDITION, {})
            if expedition.get("phase") != "returned" or expedition.get("relicId") != marker:
                return None
        if marker == PACT_RELIC:
            sun = progress.get(BLACKFLOW_SUN, {})
            if sun.get("phase") != "resolved" or not sun.get("reportId") or not sun.get("pactClaimed"):
                return None
    return marker


def blackflow_ending_destination(progress):
    return BLACKFLOW_ENDING_DESTINATIONS.get(progress.get(BLACKFLOW_ENDINGS))


def blackflow_ending_floor(
    index, destination, node_index, *, empty_type, boss_type, blackflow_v2=False, seed=0, types=None,
    orthogonal_walk=False,
):
    if blackflow_v2:
        return _ending_paths(index, destination, node_index, empty_type, boss_type, types, seed, orthogonal_walk)
    origin_id = node_index(0, 0)
    boss_id = node_index(1, 0)
    boss_pos = {"x": 1, "y": 0}
    return {
        "id": destination["zoneId"], "index": index, "variation": [],
        "nodes": {
            origin_id: {
                "index": origin_id, "pos": {"x": 0, "y": 0},
                "type": empty_type, "next": [boss_pos],
            },
            boss_id: {
                "index": boss_id, "pos": boss_pos, "type": boss_type,
                "stage": destination["stageId"], "next": [],
            },
        },
    }


def _ending_paths(index, destination, node_index, empty_type, boss_type, types, seed, orthogonal_walk):
    from .opening_roguelike_map import stage_choices

    zone_id = destination["zoneId"]
    # Both destinations are logical floor VI, but have separate pairs of ordinary and emergency stages.
    pool = 6 if zone_id == "zone_6" else 7
    battles, _, _ = stage_choices("rogue_6", blackflow_v2=True)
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
        add(0, 0, empty_type, (1, 0), (1, 1))
        add(1, 0, types["battle"], (2, 0), (2, 1), stage=normal)
        add(1, 1, empty_type, (2, 1))
        add(2, 1, types["elite"], (3, 0), stage=elite)
        add(2, 0, empty_type, (3, 0))
        add(3, 0, empty_type, (4, 0))
        add(4, 0, boss_type, stage=destination["stageId"])
    else:
        add(0, 0, empty_type, (1, 0))
        add(1, 0, empty_type, (2, 0), (2, 1))
        add(2, 0, types["battle"], (3, 0), (3, 1), stage=normal)
        add(2, 1, types["elite"], (3, 1), stage=elite)
        # The native foot search needs an orthogonal path alongside the legacy diagonal.
        passage_next = [(4, 1)]
        if orthogonal_walk:
            passage_next.append((3, 1))
        add(3, 0, empty_type, *passage_next)
        add(3, 1, empty_type, (4, 1))
        add(4, 1, boss_type, stage=destination["stageId"])
    return {"id": zone_id, "index": index, "variation": [], "nodes": nodes}
