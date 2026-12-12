BLACKFLOW_SUN = "blackflowSun"
PRAYER_RELIC = "rogue_6_relic_final_7"
PACT_RELIC = "rogue_6_relic_final_8"
PRAYER_COST = 10

ISLAND_BATTLE_STAGE = "ro6_n_4_1_dlc1"
ASH_PIT_STAGE = "ro6_s_1"
BUTTON_SCENE = "scene_ro6_end4_enter"
ISLAND_EXPLORER = "trap_344_shadvr"
ASH_PIT_EXPLORER = "trap_345_shadvt"
EXCAVATION_SKILL = "sktok_shadvt"
RESCUE_RELIC = "rogue_6_relic_final_9"
EXPLORERS = {
    ISLAND_BATTLE_STAGE: ((ISLAND_EXPLORER, None), ("trap_348_shadvr2", None)),
    ASH_PIT_STAGE: ((ASH_PIT_EXPLORER, EXCAVATION_SKILL), ("trap_349_shadvt2", "sktok_shadvt2")),
}

_PRAYER_OFFERS = {
    "scene_ro6_final1_enter": ("choice_ro6_final1_8", "scene_ro6_final1_4"),
    "scene_ro6_final1_1": ("choice_ro6_final1_10", "scene_ro6_final1_6"),
}
_PRAYER_FOLLOWUPS = {scene for _, scene in _PRAYER_OFFERS.values()}
_BUTTON_BRANCHES = {
    "choice_ro6_end4_1": "scene_ro6_end4_1",
    "choice_ro6_end4_2": "scene_ro6_end4_2",
}
_ENDINGS = {f"ro6_ending_{number}" for number in range(1, 5)}
_MIDDLE_BOSSES = {f"ro6_b_{number}": f"ro6_b_{number}_dlc1" for number in range(1, 4)}


def blackflow_sun_route(game, ending_times, *, enroll_time):
    if (
        game["theme"] != "rogue_6" or game["mode"] != "NORMAL"
        or "modeGrade" not in game or game["modeGrade"] != 0
        or ("predefined" in game and game["predefined"] is not None) or not ending_times
    ):
        return None
    if any(
        ending in _ENDINGS and type(timestamp) is int and timestamp >= enroll_time
        for ending, timestamp in ending_times.items()
    ):
        return {"phase": "offered"}
    return None


def _has_open_prayer(held):
    return PRAYER_RELIC in held and PACT_RELIC not in held


def blackflow_sun_floor(route, *, floor, relic_ids, middle_stage_id):
    if floor != 3 or not route or route["phase"] != "prayer" or not _has_open_prayer(set(relic_ids)):
        return None
    return {
        "islandBattle": {
            "pos": {"x": 2, "y": -2}, "stageId": ISLAND_BATTLE_STAGE, "next": [{"x": 3, "y": -2}],
        },
        "button": {"pos": {"x": 3, "y": -2}, "sceneId": BUTTON_SCENE},
        "bossStageId": _MIDDLE_BOSSES.get(middle_stage_id),
        "spareWheelShop": {"x": 2, "y": 0},
    }


def blackflow_sun_choices(route, *, node, scene_id, gold, relic_ids, expedition_committed):
    if not route or not node or not node.get("nodeId"):
        return None
    phase = route["phase"]
    floor = node["floor"]
    held = set(relic_ids)
    if node["role"] == "final" and floor in (1, 2) and node["zoneId"] == f"zone_{floor}":
        if phase == "offered" and scene_id in _PRAYER_OFFERS:
            if expedition_committed or PRAYER_RELIC in held or PACT_RELIC in held:
                return {"choice_leave": True}
            choice_id, _ = _PRAYER_OFFERS[scene_id]
            return {choice_id: gold >= PRAYER_COST, "choice_leave": True}
        if phase == "prayer" and PRAYER_RELIC in held and scene_id in _PRAYER_FOLLOWUPS:
            return {"choice_leave": True}

    if (
        node["role"] == "button" and floor == 3 and node["zoneId"] == "zone_3"
        and phase == "prayer" and _has_open_prayer(held)
    ):
        alive = route["explorer"] == "alive"
        if scene_id == BUTTON_SCENE:
            return {"choice_ro6_end4_1": alive, "choice_ro6_end4_2": True}
        if scene_id == "scene_ro6_end4_1":
            return {"choice_ro6_end4_3": alive}
        if scene_id == "scene_ro6_end4_2":
            return {"choice_leave": True}
    return None


def blackflow_sun_choice(route, *, node, scene_id, choice_id, gold, relic_ids, expedition_committed):
    choices = blackflow_sun_choices(
        route, node=node, scene_id=scene_id, gold=gold,
        relic_ids=relic_ids, expedition_committed=expedition_committed,
    )
    if not choices or not choices.get(choice_id):
        return None
    if choice_id == "choice_leave":
        if scene_id == "scene_ro6_end4_2":
            return {"route": {"phase": "resolved", "explorer": route["explorer"]}, "leaveNode": True}
        return {"leaveNode": True}
    if scene_id in _PRAYER_OFFERS:
        _, next_scene = _PRAYER_OFFERS[scene_id]
        return {
            "route": {"phase": "prayer", "explorer": "alive"}, "sceneId": next_scene,
            "goldCost": PRAYER_COST, "relicId": PRAYER_RELIC,
        }
    if choice_id in _BUTTON_BRANCHES:
        return {"sceneId": _BUTTON_BRANCHES[choice_id]}
    return {
        "route": {"phase": "ashPit", "explorer": "alive", "ashNodeId": node["nodeId"]},
        "stageId": ASH_PIT_STAGE,
    }


def _explorer_state(observation, actor_id, *, skill_id=None):
    if (
        not observation or observation.get("actorId") != actor_id
        or type(observation.get("alive")) is not bool or "skillId" not in observation
    ):
        return "unknown"
    observed_skill = observation["skillId"]
    alive = observation["alive"]
    if observed_skill is not None and (not alive or observed_skill != skill_id):
        return "unknown"
    return "alive" if alive else "dead"


def blackflow_sun_after_battle(route, *, binding, accepted_battle, relic_ids):
    held = set(relic_ids)
    if (
        not route or not binding or not accepted_battle
        or binding["floor"] != 3 or not binding["nodeId"]
        or accepted_battle.get("won") is not True or not accepted_battle.get("reportId")
        or any(accepted_battle.get(field) != binding[field] for field in ("floor", "nodeId", "stageId"))
        or not _has_open_prayer(held)
    ):
        return None

    observation = accepted_battle.get("observation")
    variant = 1 if RESCUE_RELIC in held else 0
    if (
        binding["role"] == "islandBattle" and binding["stageId"] == ISLAND_BATTLE_STAGE
        and route["phase"] == "prayer"
    ):
        actor_id, _ = EXPLORERS[ISLAND_BATTLE_STAGE][variant]
        explorer = _explorer_state(observation, actor_id)
        return {"route": {**route, "explorer": explorer}, "rewardRelicId": None}
    if (
        binding["role"] == "ashPit" and binding["stageId"] == ASH_PIT_STAGE
        and route["phase"] == "ashPit" and route["ashNodeId"] == binding["nodeId"]
    ):
        actor_id, skill_id = EXPLORERS[ASH_PIT_STAGE][variant]
        explorer = _explorer_state(observation, actor_id, skill_id=skill_id)
        excavated = explorer == "alive" and observation["skillId"] == skill_id
        return {
            "route": {"phase": "resolved", "explorer": explorer, "reportId": accepted_battle["reportId"]},
            "rewardRelicId": PACT_RELIC if excavated else None,
        }
    return None
