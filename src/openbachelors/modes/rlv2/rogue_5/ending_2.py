_INK = "rogue_5_relic_final_3"
_TABLET = "rogue_5_relic_final_4"
_INK_PRICE = 30
_NORMAL_STAGES = frozenset(f"ro5_n_5_{index}" for index in range(1, 8))
_ELITE_STAGES = frozenset(f"ro5_e_5_{index}" for index in range(1, 8))


def yan_body_route(game, record):
    if game.get("theme") != "rogue_5" or game.get("mode") != "NORMAL" or game.get("predefined"):
        return None

    normal_endings = record.get("endingCnt", {}).get("NORMAL", {})
    if normal_endings.get("ro5_ending_1", 0) > 0:
        return {"phase": "offered"}


def yan_body_sky_ready(route, *, floor, confirmed_portal_draw, e4_committed):
    return (
        route is not None and route.get("phase") == "offered"
        and floor == 4 and confirmed_portal_draw and not e4_committed
    )


def yan_body_choice(route, *, scene_id, choice_id, gold, has_tablet, e4_committed):
    if route is None or e4_committed:
        return None
    phase = route.get("phase")
    if (
        phase == "sky_ready" and scene_id == "scene_ro5_heaven3_enter"
        and choice_id == "choice_ro5_heaven3_1" and gold >= _INK_PRICE
    ):
        return {"phase": "ink", "goldCost": _INK_PRICE, "relicId": _INK, "bossStage": None}
    if phase == "tablet" and has_tablet and scene_id == "scene_ro5_end1_enter":
        if choice_id == "choice_ro5_end1_1":
            return {"phase": "ritual", "goldCost": 0, "relicId": None, "bossStage": "ro5_b_5"}
        if choice_id == "choice_ro5_end1_2":
            return {"phase": "tablet", "goldCost": 0, "relicId": None, "bossStage": None}


def yan_body_hidden_group(route, *, floor, node_id, stage_id, has_ink):
    if route is None or route.get("phase") != "ink" or not has_ink or floor != 5:
        return None
    encounters = route.get("encounters", ())
    if len(encounters) != 2:
        return None
    normal, elite = encounters
    if (
        normal.get("stageId") not in _NORMAL_STAGES or elite.get("stageId") not in _ELITE_STAGES
        or not normal.get("nodeId") or not elite.get("nodeId") or normal["nodeId"] == elite["nodeId"]
    ):
        return None

    remaining = route.get("remaining")
    if remaining == 100:
        active = normal
    elif remaining == 74:
        active = elite
    else:
        return None
    if (active["nodeId"], active["stageId"]) == (node_id, stage_id):
        return "copper_b"


def yan_body_after_battle(route, *, floor, node_id, stage_id, accepted_battle, has_ink):
    if accepted_battle is None or accepted_battle.get("won") is not True:
        return None
    if (
        accepted_battle.get("floor"), accepted_battle.get("nodeId"), accepted_battle.get("stageId"),
    ) != (floor, node_id, stage_id):
        return None
    if yan_body_hidden_group(route, floor=floor, node_id=node_id, stage_id=stage_id, has_ink=has_ink) is None:
        return None

    # Two bound victories model enough damage to cross the strict half-health threshold.
    if route["remaining"] == 100:
        return {"phase": "ink", "remaining": 74, "removeRelic": None, "grantRelic": None}
    return {"phase": "tablet", "remaining": 48, "removeRelic": _INK, "grantRelic": _TABLET}
