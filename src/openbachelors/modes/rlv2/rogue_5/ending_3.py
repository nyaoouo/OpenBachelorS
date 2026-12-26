_BOARD = "rogue_5_relic_final_2"
_CLOUD_AND_PAINT = "rogue_5_relic_final_1"
_SCROLL = "rogue_5_relic_final_6"
_SEVENTH_FLOOR_RELIC = "rogue_5_relic_final_8"

_CLARITY_STAGE = "ro5_dv_5"
_FINALE_STAGE = "ro5_b_6"


def offer_clarity_route(game, record):
    if game.get("theme") != "rogue_5" or game.get("mode") != "NORMAL" or game.get("predefined") is not None:
        return None
    normal_endings = record.get("endingCnt", {}).get("NORMAL", {})
    if normal_endings.get("ro5_ending_2", 0) > 0:
        return {"phase": "offered"}
    return None


def clarity_sky(route, *, floor, node_id, accepted_portal_choice, sky_entered, other_committed):
    if (
        route and route.get("phase") == "offered" and [floor, node_id] == route.get("portal", [4, "302"])
        and accepted_portal_choice == "choice_ro5_portal1_2" and sky_entered and not other_committed
    ):
        return {"phase": "sky_ready"}
    return None


def _camp(route):
    """[floor, node id] of 分明; a run with a Sky names its own."""
    return route.get("camp", [4, "503"])


def _choice(phase, next_scene=None, relic_id=None, stage_id=None):
    return {"phase": phase, "nextSceneId": next_scene, "relicId": relic_id, "stageId": stage_id}


def clarity_choice(
    route, *, floor, node_id, scene_id, choice_id, sky_entered, candle_count, relic_ids, other_committed,
):
    if not route or other_committed:
        return None
    held = set(relic_ids)
    if _SCROLL in held:
        return None
    phase = route.get("phase")
    if [floor, node_id] == route.get("board", [4, "403"]) and sky_entered and candle_count >= 5:
        if (phase, scene_id, choice_id) == ("sky_ready", "scene_ro5_bosslokk_enter", "choice_ro5_bosslokk_1"):
            return _choice("board_open", "scene_ro5_bosslokk_1")
        if (phase, scene_id, choice_id) == ("board_open", "scene_ro5_bosslokk_1", "choice_ro5_bosslokk_2"):
            return _choice("board_taken", "scene_ro5_bosslokk_2", relic_id=_BOARD)

    if (
        phase == "board_taken" and [floor, node_id] == _camp(route) and _BOARD in held
        and (scene_id, choice_id) == ("scene_ro5_camp2_enter", "choice_ro5_camp2_5")
    ):
        return _choice("clarity_battle", stage_id=_CLARITY_STAGE)

    if (
        (phase, floor, node_id) == ("finale", 6, "300") and _CLOUD_AND_PAINT in held
        and (scene_id, choice_id) == ("scene_ro5_end2_enter", "choice_ro5_end2_1")
    ):
        return _choice("ritual", "scene_ro5_end2_1")
    return None


def _accepted_win(accepted_battle, *, floor, node_id, stage_id):
    return (
        bool(node_id) and accepted_battle is not None
        and accepted_battle.get("kind") == "battle_finish" and accepted_battle.get("won") is True
        and accepted_battle.get("floor") == floor and accepted_battle.get("nodeId") == node_id
        and accepted_battle.get("stageId") == stage_id
    )


def clarity_reward(route, *, floor, node_id, stage_id, accepted_battle, relic_ids, other_committed):
    if (
        not route or route.get("phase") != "clarity_battle" or other_committed
        or [floor, node_id] != _camp(route) or stage_id != _CLARITY_STAGE
    ):
        return None
    held = set(relic_ids)
    if _BOARD in held and _SCROLL not in held and _accepted_win(
        accepted_battle, floor=floor, node_id=node_id, stage_id=stage_id,
    ):
        return _CLOUD_AND_PAINT
    return None


def clarity_claim(route, *, floor, node_id, stage_id, item_id):
    if (
        route and route.get("phase") == "reward"
        and [floor, node_id] == _camp(route) and (stage_id, item_id) == (_CLARITY_STAGE, _CLOUD_AND_PAINT)
    ):
        return {"phase": "claimed"}
    return None


def clarity_squad(char_inst_ids, available_candle_ids):
    chars = set(char_inst_ids)
    return bool(chars) and chars.issubset(available_candle_ids)


def clarity_finish(
    route, *, floor, zone_id, node_id, stage_id, accepted_battle, relic_ids, other_committed,
    valid_final_squad=False,
):
    if not route or other_committed:
        return None
    held = set(relic_ids)
    if _CLOUD_AND_PAINT not in held or _SCROLL in held or not _accepted_win(
        accepted_battle, floor=floor, node_id=node_id, stage_id=stage_id,
    ):
        return None
    phase = route.get("phase")
    if (phase, floor, zone_id, stage_id) == ("claimed", 5, "zone_5", "ro5_b_4"):
        return {
            "kind": "advance", "state": {"phase": "finale"}, "floor": 6,
            "zoneId": "zone_6", "stageId": _FINALE_STAGE,
        }
    if (
        (phase, floor, zone_id, node_id, stage_id) == ("ritual", 6, "zone_6", "400", _FINALE_STAGE)
        and valid_final_squad and _SEVENTH_FLOOR_RELIC not in held
    ):
        return {"kind": "settle", "endingId": "ro5_ending_3"}
    return None
