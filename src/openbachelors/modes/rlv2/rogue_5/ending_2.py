from ..progress import ordinary_map


_INK = "rogue_5_relic_final_3"
_TABLET = "rogue_5_relic_final_4"
_INK_PRICE = 30
_STAGES = frozenset(f"ro5_{kind}_5_{index}" for kind in "ne" for index in range(1, 8))


def offer_body_route(game, record):
    if game.get("theme") != "rogue_5" or not ordinary_map(game):
        return None

    normal_endings = record.get("endingCnt", {}).get("NORMAL", {})
    if normal_endings.get("ro5_ending_1", 0) > 0:
        return {"phase": "offered"}


def body_sky_ready(route, *, floor, confirmed_portal_draw, e4_committed):
    return (
        route is not None and route.get("phase") == "offered"
        and floor == 4 and confirmed_portal_draw and not e4_committed
    )


def body_choice(route, *, scene_id, choice_id, gold, has_tablet, other_committed):
    if route is None or other_committed:
        return None
    phase = route.get("phase")
    if (
        phase == "sky_ready" and scene_id == "scene_ro5_heaven3_enter"
        and choice_id == "choice_ro5_heaven3_1" and gold >= _INK_PRICE
    ):
        return {"phase": "ink", "goldCost": _INK_PRICE, "relicId": _INK, "bossStage": None}
    if phase == "tablet" and has_tablet and scene_id == "scene_ro5_end1_enter":
        # end1_3 and end1_4 stand in for 1 and 2 once 无墨长卷 has altered the boss.
        if choice_id in ("choice_ro5_end1_1", "choice_ro5_end1_3"):
            stage = "ro5_b_5" if choice_id == "choice_ro5_end1_1" else "ro5_b_5_b"
            return {"phase": "ritual", "goldCost": 0, "relicId": None, "bossStage": stage}
        if choice_id in ("choice_ro5_end1_2", "choice_ro5_end1_4"):
            return {"phase": "tablet", "goldCost": 0, "relicId": None, "bossStage": None}


def body_hidden_group(route, *, floor, node_id, stage_id, has_ink):
    if route is None or route.get("phase") != "ink" or not has_ink or floor != 5:
        return None
    # Any two battles of the floor count, as the client does not show which ones would.
    if node_id and stage_id in _STAGES and route.get("remaining") in (100, 74):
        return "copper_b"


def body_after_battle(route, *, floor, node_id, stage_id, accepted_battle, has_ink):
    if accepted_battle is None or accepted_battle.get("won") is not True:
        return None
    if (
        accepted_battle.get("floor"), accepted_battle.get("nodeId"), accepted_battle.get("stageId"),
    ) != (floor, node_id, stage_id):
        return None
    if body_hidden_group(route, floor=floor, node_id=node_id, stage_id=stage_id, has_ink=has_ink) is None:
        return None

    # Two bound victories model enough damage to cross the strict half-health threshold.
    if route["remaining"] == 100:
        return {"phase": "ink", "remaining": 74, "removeRelic": None, "grantRelic": None}
    return {"phase": "tablet", "remaining": 48, "removeRelic": _INK, "grantRelic": _TABLET}
