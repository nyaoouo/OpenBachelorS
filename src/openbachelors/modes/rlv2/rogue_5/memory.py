YAN_SCOPE = "rogue_5_relic_final_7"
YAN_MOJI = "rogue_5_relic_final_8"
YAN_RECORDING = "ro5_b_8"

_EXPANSION_TIME = 1769241600
_NORMAL_ENDINGS = tuple(f"ro5_ending_{number}" for number in range(1, 6))
_COST_CAP = 99999


def offer_memory_route(game, ending_times):
    if game.get("theme") != "rogue_5" or game.get("mode") != "NORMAL" or game.get("predefined") is not None:
        return None

    if any(ending_times.get(ending, 0) >= _EXPANSION_TIME for ending in _NORMAL_ENDINGS):
        return {"phase": "offered"}
    return None


def _bound(state, at, floor, node_key):
    node_id = state.get(node_key)
    return bool(node_id) and (at.get("floor"), at.get("zoneId"), at.get("nodeId")) == (
        floor, f"zone_{floor}", node_id,
    )


def memory_draw(state, *, at, accepted_portal_choice, sky_entered):
    if (
        state is not None and state.get("phase") == "offered" and _bound(state, at, 3, "portalNodeId")
        and accepted_portal_choice == "choice_ro5_portal1_2" and sky_entered
    ):
        return {"phase": "sky_ready"}
    return None


def _choice(phase, next_scene=None, *, stage_id=None, relic_id=None, resources=None):
    return {
        "phase": phase, "nextSceneId": next_scene, "stageId": stage_id,
        "relicId": relic_id, "resources": resources,
    }


def _pay_scope(resources):
    hp = resources["hp"]
    population = resources["population"]
    max_hp = max(1, hp["max"] - 5)
    gold_spent = min(resources["gold"], _COST_CAP)
    hope_spent = min(population["max"] - population["cost"], _COST_CAP)
    return {
        "hp": {"current": min(hp["current"], max_hp), "max": max_hp},
        "gold": resources["gold"] - gold_spent,
        "population": {"max": population["max"] - hope_spent},
    }


def memory_choice(state, *, at, scene_id, choice_id, held_ids, resources):
    if state is None:
        return None
    action = state.get("phase"), scene_id, choice_id
    if _bound(state, at, 3, "marketNodeId") and YAN_SCOPE not in held_ids:
        if action == ("sky_ready", "scene_ro5_market_enter", "choice_ro5_market_31"):
            return _choice("market_prompt", "scene_ro5_market_19")
        if action == ("market_prompt", "scene_ro5_market_19", "choice_ro5_market_32"):
            return _choice(
                "scope_owned", "scene_ro5_market_20", relic_id=YAN_SCOPE, resources=_pay_scope(resources),
            )

    if _bound(state, at, 5, "gazeNodeId") and YAN_SCOPE in held_ids:
        if action == ("scope_owned", "scene_ro5_portal5_enter", "choice_ro5_portal5_7"):
            return _choice("gaze_prompt", "scene_ro5_portal5_4")
        if action == ("gaze_prompt", "scene_ro5_portal5_4", "choice_ro5_portal5_8"):
            return _choice("recording", stage_id=YAN_RECORDING)
    return None


def recording_bound(state, at):
    """Whether the run is where its recording is fought; a run with a Sky keeps the gate it gazed at."""
    if "gaze" in state:
        here = [at["floor"], at["zoneId"], at["nodeId"]] == state["gaze"]
    else:
        here = _bound(state, at, 5, "gazeNodeId")
    return here and at.get("stageId") == YAN_RECORDING


def memory_recording_reward(state, *, at, accepted_battle, held_ids):
    if state is None or state.get("phase") != "recording" or not recording_bound(state, at):
        return None
    if accepted_battle is None or accepted_battle.get("won") is not True:
        return None
    if (
        accepted_battle.get("kind"), accepted_battle.get("floor"),
        accepted_battle.get("nodeId"), accepted_battle.get("stageId"),
    ) != ("battle_finish", at["floor"], at["nodeId"], YAN_RECORDING):
        return None

    held = set(held_ids)
    if YAN_SCOPE in held and YAN_MOJI not in held:
        return YAN_MOJI
    return None


def memory_claim(state, *, at, accepted_claim):
    if state is None or state.get("phase") != "reward" or not recording_bound(state, at):
        return None
    if accepted_claim is None or state.get("rewardIndex") is None or state.get("rewardSub") is None:
        return None
    if (
        accepted_claim.get("index"), accepted_claim.get("sub"), accepted_claim.get("itemId"),
    ) == (state["rewardIndex"], state["rewardSub"], YAN_MOJI):
        return {"phase": "moji_claimed"}
    return None


def memory_battle_earn(*, exp, gold, held_ids):
    if YAN_SCOPE in held_ids:
        return exp // 2, gold // 2
    return exp, gold


def prepare_memory_battle_earn(game, inventory, stage_id):
    if stage_id is None or game["mode"] != "NORMAL" or ("predefined" in game and game["predefined"] is not None):
        return None
    held_ids = tuple(item["id"] for _, item in inventory["relic"])
    if YAN_SCOPE in held_ids:
        return lambda experience, gold: memory_battle_earn(exp=experience, gold=gold, held_ids=held_ids)
    return None
