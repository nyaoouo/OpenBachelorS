from itertools import islice


LOTUS_ENROLL_TS = 1729670400
IDEA = "rogue_4_fragment_I_1"
PETAL = "rogue_4_relic_final_5"
LOTUS = "rogue_4_relic_final_6"
DUEL_STAGE = "ro4_duel_b"
DUEL_ENEMY = "enemy_2090_skzjbc"
EPILOGUE = "scene_ro4_end1_enter"
FINALE_STAGE = "ro4_b_7"
ENDING = "ro4_ending_4"

DEFAULT_HARD_CHOICE = "choice_ro4_end1_6"
TWINS_HARD_CHOICE = "choice_ro4_end1_5"
HARD_TAIL = {
    DEFAULT_HARD_CHOICE: ("ro4_b_4_c", "scene_ro4_end1_6", "rogue_4_feature_ending_1_hard"),
    TWINS_HARD_CHOICE: ("ro4_b_5_c", "scene_ro4_end1_5", "rogue_4_feature_ending_2_hard"),
}


def sarkaz_lotus_route(game, *, successful_ending_ts, has_reality):
    if (
        game["theme"] != "rogue_4" or game["mode"] != "NORMAL" or game["modeGrade"] != 0
        or game["predefined"] is not None or not has_reality
        or successful_ending_ts is None or successful_ending_ts < LOTUS_ENROLL_TS
    ):
        return None
    return {"phase": "offered"}


def sarkaz_lotus_petal(route, *, floor, scene_id, choice, committed, gold):
    if not route or floor != 3:
        return None
    phase = route.get("phase")
    if (
        phase == "offered" and committed is None
        and scene_id == "scene_ro4_sacrifice1_enter" and choice == "choice_ro4_sacrifice1_11"
    ):
        return {
            "state": {"phase": "chosen"}, "sceneId": "scene_ro4_sacrifice1_14",
            "goldCost": 0, "relicId": None,
        }
    if (
        phase == "chosen" and committed == "lotus"
        and scene_id == "scene_ro4_sacrifice1_14" and choice == "choice_ro4_sacrifice1_12"
    ):
        return {
            "state": {"phase": "petal"}, "sceneId": "scene_ro4_sacrifice1_15",
            "goldCost": gold, "relicId": PETAL,
        }
    return None


def sarkaz_lotus_battle_rewards(*, has_petal, experience, gold):
    if has_petal:
        return experience // 2, gold // 2
    return experience, gold


def prepare_lotus_battle_earn(game, inventory, stage_id):
    return lambda experience, gold: sarkaz_lotus_battle_rewards(has_petal=True, experience=experience, gold=gold)


def sarkaz_lotus_pay_duel(route, *, floor, scene_id, node_id, choice, has_petal, fragments):
    if (
        not route or route.get("phase") != "petal" or floor != 5 or not node_id or not has_petal
        or scene_id != "scene_ro4_sala1_enter" or choice != "choice_ro4_sala1_4"
    ):
        return None
    available = (
        index for index, fragment in fragments.items()
        if fragment["id"] == IDEA and not fragment["used"]
    )
    selected = list(islice(available, 2))
    if len(selected) != 2:
        return None
    return {
        "state": {"phase": "paid", "nodeId": node_id},
        "usedIds": selected,
        "spentWeight": sum(fragments[index]["weight"] for index in selected),
        "sceneId": "scene_ro4_sala1_3",
    }


def sarkaz_lotus_open_duel(route, *, floor, scene_id, node_id, choice, has_petal):
    if (
        not route or route.get("phase") != "paid" or floor != 5 or not has_petal
        or route["nodeId"] != node_id
        or scene_id != "scene_ro4_sala1_3" or choice != "choice_ro4_sala1_5"
    ):
        return None
    return {"state": {"phase": "duel", "nodeId": node_id}, "stageId": DUEL_STAGE}


def sarkaz_lotus_duel_result(route, *, floor, node_id, has_petal, won, observation):
    # The caller validates the report and binds any witness to the active battle.
    if (
        not route or route.get("phase") != "duel" or floor != 5 or route["nodeId"] != node_id
        or not has_petal
    ):
        return None
    if won and observation is not None:
        targets = observation["targets"]
        if (
            observation["selection"] == "right" and len(targets) == 2
            and {target["previewCol"] for target in targets} == {7, 8}
            and all(target["enemyId"] == DUEL_ENEMY and target["outcome"] == "defeated" for target in targets)
        ):
            return {
                "kind": "reward", "state": {"phase": "duel_reward", "nodeId": node_id},
                "relicId": LOTUS,
            }
    return {
        "kind": "continue", "state": {"phase": "duel_done", "nodeId": node_id}, "relicId": None,
    }


def sarkaz_lotus_claim_duel(route, *, floor, node_id, reward_id):
    if (
        not route or route.get("phase") != "duel_reward" or floor != 5
        or route["nodeId"] != node_id or reward_id != LOTUS
    ):
        return None
    return {"phase": "awarded", "nodeId": node_id}


def sarkaz_lotus_tail_choices(route, *, floor, scene_id, has_lotus, oath_confirmed, has_oath):
    if (
        not route or route.get("phase") != "awarded" or floor != 5
        or scene_id != EPILOGUE or not has_lotus
    ):
        return ()
    if oath_confirmed and has_oath:
        return DEFAULT_HARD_CHOICE, TWINS_HARD_CHOICE
    return (DEFAULT_HARD_CHOICE,)


def sarkaz_lotus_choose_tail(
    route, *, floor, scene_id, choice, boss_stage_id, has_lotus, oath_confirmed, has_oath,
):
    choices = sarkaz_lotus_tail_choices(
        route, floor=floor, scene_id=scene_id, has_lotus=has_lotus,
        oath_confirmed=oath_confirmed, has_oath=has_oath,
    )
    if boss_stage_id != "ro4_b_4" or choice not in choices:
        return None
    stage_id, next_scene, feature_id = HARD_TAIL[choice]
    return {
        "state": {"phase": "hard_tail", "stageId": stage_id}, "stageId": stage_id,
        "sceneId": next_scene, "featureId": feature_id,
    }


def sarkaz_lotus_boss_advance(
    route, *, floor, zone_id, stage_id, accepted_win, reward_confirmed, has_lotus, has_final_key,
):
    if not route or not accepted_win or not reward_confirmed:
        return None
    phase = route.get("phase")
    if phase == "finale" and stage_id == FINALE_STAGE:
        if floor == 6 and zone_id == "zone_7" and has_lotus and not has_final_key:
            return {"kind": "settle", "endingId": ENDING}
        # A marked local finale must keep its pending reward rather than fall through to common b7.
        return {"kind": "blocked"}
    if (
        phase == "hard_tail" and floor == 5 and zone_id == "zone_5"
        and stage_id == route["stageId"] and stage_id in ("ro4_b_4_c", "ro4_b_5_c")
        and has_lotus and not has_final_key
    ):
        return {
            "kind": "advance", "state": {"phase": "finale"}, "floor": 6, "zoneIndex": 1005,
            "zoneId": "zone_7", "stageId": FINALE_STAGE, "endingId": ENDING,
        }
    return None
