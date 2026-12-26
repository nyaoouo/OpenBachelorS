"""rogue_3 探索者的银凇止境: which runs have its ending routes, and their settlement."""
from ..challenge import challenge_variant
from ..game import RUN_PROGRESS
from ..route import THEME_ROUTE, end_column, put_route_finale
from .boss_forms import base_form
from .challenge import SAMI_GUARD, SAMI_MERCHANT, SAMI_TRAVELER
from .rules import DEFAULT_STAGE


SAMI_LATE_ENDINGS = "samiLateEndings"
# A run without ending routes: its fifth floor holds one finale.
SAMI_ONE_FINALE = "samiOneFinale"
# Investigations which lay out their floors themselves.
_OWN_FLOORS = (SAMI_GUARD, SAMI_MERCHANT, SAMI_TRAVELER)
_NORMAL_ENDINGS = ("ro3_ending_1", "ro3_ending_2", "ro3_ending_3", "ro3_ending_4")
_FIFTH_FLOOR_BOSSES = ("ro3_b_4", "ro3_b_5")


def can_reach_endings(game):
    """Whether the run can reach endings 2 to 4: an ordinary run of any grade."""
    return game["mode"] == "NORMAL" and not game["predefined"]


def open_ending_routes(run, rlv2_obj, progress):
    """At the start of a run: give it the side route or a single finale."""
    game = rlv2_obj["game"]
    if not can_reach_endings(game):
        progress[SAMI_ONE_FINALE] = True
    elif game["modeGrade"]:
        # The base run opens the route on grade 0 only.
        progress[THEME_ROUTE] = run.theme_route_open(run.player_data["rlv2"]["outer"][run.theme_id])
        run.theme_route.initialize(rlv2_obj)


def shape_single_finale(run, zone, floor, types):
    """Leave one boss on the fifth floor of a run without ending routes."""
    current = run.player_data["rlv2"]["current"]
    progress = run.player_data.extra_save.save_obj[RUN_PROGRESS]
    if (
        floor == 5 and progress.get(SAMI_ONE_FINALE)
        and challenge_variant(current["game"], progress) not in _OWN_FLOORS
    ):
        put_route_finale(
            zone, run.get_node_idx, types["boss"], None, DEFAULT_STAGE, end_column(zone["nodes"], types["boss"]),
        )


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
