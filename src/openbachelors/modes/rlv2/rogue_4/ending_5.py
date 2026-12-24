IMPECCABLE_ENROLL_TS = 1736409600
PROPHECY = "rogue_4_relic_final_7"
DESPAIR = "rogue_4_fragment_D_20"
FINAL_KEY = "rogue_4_relic_final_11"
FRAMEWORK = "rogue_4_relic_final_8"
SHADOW_ENEMY = "enemy_2093_skzams"
FINALE_STAGE = "ro4_b_8"
ENDING = "ro4_ending_5"

_DONOR_BATTLES = {(4, "zone_4", "ro4_n_4_10"), (5, "zone_5", "ro4_e_5_9")}
_SHADOW_FULL_HP = 10000
_FIFTH_BOSSES = ("ro4_b_4", "ro4_b_5")
_PREDECESSORS = {
    "angel": (_FIFTH_BOSSES, "zone_6", "ro4_b_6"),
    "lotus": (("ro4_b_4_c", "ro4_b_5_c"), "zone_7", "ro4_b_7"),
}
_INTERMEDIATE_BOSSES = {destination[1:] for destination in _PREDECESSORS.values()}


def sarkaz_impeccable_route(game, *, successful_ending_ts):
    if (
        game["theme"] != "rogue_4" or game["mode"] != "NORMAL" or game["modeGrade"] != 0
        or game["predefined"] is not None
        or successful_ending_ts is None or successful_ending_ts < IMPECCABLE_ENROLL_TS
    ):
        return None
    return {"phase": "offered"}


def sarkaz_impeccable_omen(route, *, floor, zone_id, scene_id, choice_id):
    if (
        not route or route.get("phase") != "offered"
        or (floor, zone_id, scene_id) != (3, "zone_3", "scene_ro4_fin3_enter")
    ):
        return None
    if choice_id == "choice_ro4_fin3_1":
        return {
            "state": {"phase": "prophecy", "shadowHpBp": _SHADOW_FULL_HP},
            "sceneId": "scene_ro4_fin3_1", "relicId": PROPHECY, "randomRelic": False,
        }
    if choice_id == "choice_ro4_fin3_2":
        return {
            "state": {"phase": "declined"}, "sceneId": "scene_ro4_fin3_2",
            "relicId": None, "randomRelic": True,
        }
    return None


def sarkaz_impeccable_shadow_start(route, *, floor, zone_id, node_id, stage_id, relics):
    if (
        not route or route.get("phase") != "prophecy" or not node_id
        or (floor, zone_id, stage_id) not in _DONOR_BATTLES
    ):
        return None
    inst_id = route.get("prophecyInstId")
    hp = route.get("shadowHpBp")
    if not inst_id or relics.get(inst_id, {}).get("id") != PROPHECY:
        return None
    if type(hp) is not int or not 1 <= hp <= _SHADOW_FULL_HP:
        return None
    return {
        "group": "shadow",
        "binding": {
            "floor": floor, "zoneId": zone_id, "nodeId": node_id, "stageId": stage_id,
            "prophecyInstId": inst_id, "shadowHpBp": hp,
        },
    }


def sarkaz_impeccable_shadow_result(route, *, binding, won, observation, relics):
    # The caller verifies the current battle seed and stage before normalizing the observation.
    if not binding or observation is None or observation.get("enemyId") != SHADOW_ENEMY:
        return None
    start = sarkaz_impeccable_shadow_start(
        route, floor=binding.get("floor"), zone_id=binding.get("zoneId"),
        node_id=binding.get("nodeId"), stage_id=binding.get("stageId"), relics=relics,
    )
    if start is None or start["binding"] != binding:
        return None

    outcome = observation.get("outcome")
    remaining = observation.get("remainingHpBp")
    if type(remaining) is not int:
        return None
    if outcome == "escaped":
        if not 1 <= remaining <= binding["shadowHpBp"]:
            return None
    elif outcome != "defeated" or remaining != 0:
        return None

    if not won:
        return {"kind": "no_effect"}
    inst_id = binding["prophecyInstId"]
    if outcome == "escaped":
        return {
            "kind": "escaped",
            "state": {"phase": "prophecy", "prophecyInstId": inst_id, "shadowHpBp": remaining},
        }
    return {
        "kind": "defeated",
        "state": {
            "phase": "reward_pending",
            "battle": {key: binding[key] for key in ("floor", "zoneId", "nodeId", "stageId")},
        },
        "removeRelicInstId": inst_id,
        "rewardItemId": DESPAIR,
    }


def sarkaz_impeccable_claim(route, *, battle, fragment):
    if (
        not route or route.get("phase") != "reward_pending" or not battle or route.get("battle") != battle
        or not fragment or fragment.get("id") != DESPAIR
        or fragment.get("used") is not False or not fragment.get("index")
    ):
        return None
    return {"phase": "despair", "despairInstId": fragment["index"]}


def sarkaz_impeccable_forge(route, *, floor, zone_id, scene_id, choice_id, fragments):
    if (
        not route or route.get("phase") != "despair"
        or (floor, zone_id, scene_id) != (5, "zone_5", "scene_ro4_fin4_enter")
        or choice_id not in ("choice_ro4_fin4_1", "choice_ro4_fin4_2")
    ):
        return None
    inst_id = route.get("despairInstId")
    fragment = fragments.get(inst_id)
    if not fragment or fragment["id"] != DESPAIR or fragment["used"]:
        return None
    if choice_id == "choice_ro4_fin4_1":
        return {
            "state": {"phase": "forged"}, "usedIds": [inst_id], "spentWeight": fragment["weight"],
            "sceneId": "scene_ro4_fin4_1", "relicIds": [FINAL_KEY, FRAMEWORK], "randomRelic": False,
        }
    return {
        "state": {"phase": "declined"}, "usedIds": [inst_id], "spentWeight": fragment["weight"],
        "sceneId": "scene_ro4_fin4_2", "relicIds": [], "randomRelic": True,
    }


def _finale(floor):
    return {
        "kind": "advance", "state": {"phase": "finale", "floor": floor}, "floor": floor,
        "zoneIndex": 999 + floor, "zoneId": "zone_8", "stageId": FINALE_STAGE,
    }


def sarkaz_impeccable_boss_advance(
    route, *, floor, zone_id, node_id, stage_id, accepted_battle, reward_confirmed, has_final_key, predecessor=None,
):
    if not route:
        return None
    phase = route.get("phase")
    confirmed_win = (
        reward_confirmed and bool(node_id) and accepted_battle is not None
        and accepted_battle.get("kind") == "battle_finish" and accepted_battle.get("won") is True
        and accepted_battle.get("floor") == floor and accepted_battle.get("nodeId") == node_id
        and accepted_battle.get("stageId") == stage_id
    )
    if phase == "finale" and stage_id == FINALE_STAGE:
        if confirmed_win and has_final_key and zone_id == "zone_8" and floor in (6, 7) and route.get("floor") == floor:
            return {"kind": "settle", "endingId": ENDING}
        return {"kind": "blocked"}

    if not confirmed_win or not has_final_key:
        return None
    if phase == "intermediate" and floor == 6:
        if (zone_id, stage_id) != (route.get("zoneId"), route.get("stageId")):
            return None
        if (zone_id, stage_id) in _INTERMEDIATE_BOSSES:
            return _finale(7)
        return None
    if phase != "forged" or (floor, zone_id) != (5, "zone_5"):
        return None
    if predecessor is None:
        return _finale(6) if stage_id in _FIFTH_BOSSES else None

    preceding_route = predecessor.get("route")
    destination = _PREDECESSORS.get(preceding_route)
    if destination is None or predecessor.get("stageId") != stage_id:
        return None
    stages, next_zone, next_stage = destination
    if stage_id not in stages:
        return None
    return {
        "kind": "intermediate", "predecessor": preceding_route,
        "state": {"phase": "intermediate", "zoneId": next_zone, "stageId": next_stage},
        "floor": 6, "zoneIndex": 1005, "zoneId": next_zone, "stageId": next_stage,
    }
