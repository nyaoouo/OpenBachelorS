"""rogue_3 探索者的银凇止境: which runs have its ending routes, and their settlement."""
from .boss_forms import base_form


SAMI_LATE_ENDINGS = "samiLateEndings"
_NORMAL_ENDINGS = ("ro3_ending_1", "ro3_ending_2", "ro3_ending_3", "ro3_ending_4")
_FIFTH_FLOOR_BOSSES = ("ro3_b_4", "ro3_b_5")


def can_reach_endings(game):
    """Whether the run can reach endings 2 to 4: an ordinary run of any grade."""
    return game["mode"] == "NORMAL" and not game["predefined"]


def eternity_eligible(ending_times, *, enroll_time) -> bool:
    if not ending_times:
        return False
    return any(
        ending in ending_times and ending_times[ending] >= enroll_time
        for ending in _NORMAL_ENDINGS
    )


def ending_destination(
    *, floor, zone_id, node_id, stage_id, accepted_battle, abyss_ready, eternity_ready,
) -> dict | None:
    if (
        not node_id or accepted_battle is None or accepted_battle.get("won") is not True
        or accepted_battle.get("floor") != floor or accepted_battle.get("nodeId") != node_id
        or accepted_battle.get("stageId") != stage_id
    ):
        return None

    stage_id = base_form(stage_id)
    if floor == 5 and zone_id == "zone_5" and stage_id in _FIFTH_FLOOR_BOSSES:
        if eternity_ready:
            return {"floor": 6, "zoneId": "zone_7", "stageId": "ro3_b_7"}
        if abyss_ready:
            return {"floor": 6, "zoneId": "zone_6", "stageId": "ro3_b_6"}
    if floor == 6 and zone_id == "zone_6" and stage_id == "ro3_b_6" and eternity_ready:
        return {"floor": 7, "zoneId": "zone_7", "stageId": "ro3_b_7"}
    return None


def end_zone(current, progress, level, zone, ending):
    destination = progress.get(SAMI_LATE_ENDINGS, {}).get("destination")
    if destination and destination["floor"] == level:
        return level, current["map"]["zones"][str(zone)]["id"]
    return None
