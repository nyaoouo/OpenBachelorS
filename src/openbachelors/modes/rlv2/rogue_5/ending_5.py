MOJI = "rogue_5_relic_final_8"
FINALE_ZONE = "zone_8"
DEFAULT_STAGE = "ro5_b_10"
ENDING = "ro5_ending_5"

_PROPHECY = "scene_ro5_end4_enter"
_SHADE = "scene_ro5_end4_1"
_DEFAULT_FOLLOWUP = "scene_ro5_end4_2"
_VARIANT_FOLLOWUP = "scene_ro5_end4_3"
_HIGH_VARIANT_RELICS = ("rogue_5_relic_final_9", "rogue_5_relic_final_10")
_VARIANTS = {
    "choice_ro5_end4_4": ("ro5_b_9_a", ()),
    "choice_ro5_end4_5": ("ro5_b_9_b", ("rogue_5_relic_final_4",)),
    "choice_ro5_end4_7": ("ro5_b_9_c", ("rogue_5_relic_final_1",)),
    "choice_ro5_end4_6": ("ro5_b_9_d", ("rogue_5_relic_final_6",)),
    "choice_ro5_end4_10": ("ro5_b_9_e", _HIGH_VARIANT_RELICS),
    "choice_ro5_end4_8": ("ro5_b_10_b", _HIGH_VARIANT_RELICS),
}
_FINALE_STAGES = {DEFAULT_STAGE} | {stage_id for stage_id, _ in _VARIANTS.values()}
_PRECURSORS = {
    ("zone_6", "ro5_b_6"): "ro5_ending_3",
    ("zone_7", "ro5_b_7"): "ro5_ending_4",
}


def _won_at(at, accepted_battle):
    return (
        bool(at and at.get("nodeId")) and accepted_battle is not None
        and accepted_battle.get("kind") == "battle_finish" and accepted_battle.get("won") is True
        and accepted_battle.get("floor") == at.get("floor")
        and accepted_battle.get("nodeId") == at["nodeId"]
        and accepted_battle.get("stageId") == at.get("stageId")
    )


def yan_fifth_destination(memory, *, at, accepted_battle, held_ids, precursor_ending, existing_continuation):
    if (
        not memory or memory.get("phase") != "moji_claimed"
        or MOJI not in held_ids or not _won_at(at, accepted_battle)
    ):
        return None

    floor = at["floor"]
    zone_id, stage_id = at["zoneId"], at["stageId"]
    if (floor, zone_id) == (5, "zone_5") and stage_id in ("ro5_b_4", "ro5_b_5"):
        if existing_continuation:
            return None
        next_floor = 6
    elif floor == 6 and precursor_ending and _PRECURSORS.get((zone_id, stage_id)) == precursor_ending:
        next_floor = 7
    else:
        return None
    return {
        "phase": "prophecy", "floor": next_floor, "zoneIndex": 999 + next_floor,
        "zoneId": FINALE_ZONE, "precursorEnding": precursor_ending, "stageId": DEFAULT_STAGE,
    }


def _at_destination(state, at):
    return (
        bool(state and at) and state.get("floor") in (6, 7)
        and at.get("floor") == state["floor"]
        and at.get("zoneId") == state.get("zoneId") == FINALE_ZONE
    )


def yan_fifth_restore(state, *, at, current_away_ids, altar_added_ids, active_departure_ids):
    if (
        not _at_destination(state, at) or state["floor"] != 7 or state.get("phase") != "prophecy"
        or not state.get("prophecyNodeId") or not state.get("bossNodeId")
        or state.get("precursorEnding") not in _PRECURSORS.values()
    ):
        return None
    restored = set(altar_added_ids).difference(active_departure_ids)
    return tuple(inst_id for inst_id in current_away_ids if inst_id not in restored)


def _choice(phase, next_scene=None, boss_stage=None):
    return {"phase": phase, "nextSceneId": next_scene, "bossStage": boss_stage}


def yan_fifth_choice(state, *, at, scene_id, choice_id, connected_boss_id, held_ids):
    if (
        not _at_destination(state, at)
        or not state.get("prophecyNodeId") or state["prophecyNodeId"] != at.get("nodeId")
        or not connected_boss_id or connected_boss_id != state.get("bossNodeId")
    ):
        return None
    held = set(held_ids)
    if MOJI not in held:
        return None
    phase = state.get("phase")
    if phase == "prophecy" and scene_id == _PROPHECY:
        if choice_id == "choice_ro5_end4_2":
            return _choice("default_chosen", _DEFAULT_FOLLOWUP, DEFAULT_STAGE)
        if choice_id == "choice_ro5_end4_1":
            return _choice("shade", _SHADE)
    elif phase == "shade" and scene_id == _SHADE:
        variant = _VARIANTS.get(choice_id)
        if variant is not None:
            stage_id, required = variant
            if held.issuperset(required):
                return _choice("variant_chosen", _VARIANT_FOLLOWUP, stage_id)
    elif (phase, scene_id, choice_id) in (
        ("default_chosen", _DEFAULT_FOLLOWUP, "choice_ro5_end4_3"),
        ("variant_chosen", _VARIANT_FOLLOWUP, "choice_ro5_end4_9"),
    ):
        return _choice("battle_ready")
    return None


def _at_boss(state, at):
    return _at_destination(state, at) and bool(state.get("bossNodeId")) and at.get("nodeId") == state["bossNodeId"]


def _battle_ready(state, at, held_ids):
    stage_id = state.get("stageId")
    return (
        state.get("phase") == "battle_ready" and stage_id in _FINALE_STAGES
        and at.get("stageId") == stage_id and MOJI in held_ids
    )


def yan_fifth_squad(state, *, at, squad_ids, recruited_ids, current_away_ids, held_ids):
    if not _at_boss(state, at):
        return None
    if not _battle_ready(state, at, held_ids):
        return False
    squad = set(squad_ids)
    return bool(squad) and squad.issubset(recruited_ids) and squad.isdisjoint(current_away_ids)


def yan_fifth_finish(state, *, at, accepted_battle, held_ids, valid_final_squad):
    if (
        _at_boss(state, at) and _battle_ready(state, at, held_ids)
        and valid_final_squad and _won_at(at, accepted_battle)
    ):
        return ENDING
    return None
