from copy import deepcopy

from ..incident_events import option


ETERNITY_INVITATION = "rogue_3_relic_boss_4a"
ETERNITY_FLUID = "rogue_3_relic_boss_4b"
ETERNITY_CHANGE = "scene_ro3_ex1_enter"
ETERNITY_SPECIAL_STAGE = "ro3_ev_8"
ETERNITY_RECONSTRUCTION = "scene_ro3_ex2_enter"
ETERNITY_BOSS = "ro3_b_7"

_SHOW_INVITATION = "choice_ro3_ex1_1"
_DECLINE_INVITATION = "choice_ro3_ex1_2"
_START_BATTLE = "choice_ro3_ex1_3"
_LEAVE = "choice_leave"
_CHANGE_FOLLOWUPS = {
    _SHOW_INVITATION: "scene_ro3_ex1_1",
    _DECLINE_INVITATION: "scene_ro3_ex1_2",
}
_CHANGE_CHOICES = {
    ETERNITY_CHANGE: (_SHOW_INVITATION, _DECLINE_INVITATION),
    "scene_ro3_ex1_1": (_START_BATTLE,),
    "scene_ro3_ex1_2": (_LEAVE,),
}
_LOVE, _HELMET, _BOON = "rogue_3_relic_explore_6", "rogue_3_relic_boss_1", "rogue_3_relic_boss_2"
_CURSE_1, _CURSE_2, _CURSE_3 = (f"rogue_3_relic_curse_{number}" for number in range(1, 4))


def _relic_for(choice, relic_id):
    """An option which takes a held relic."""
    return option(choice, costs=((relic_id, 1),), gate=("relic", relic_id))


# Each stage takes a curse or one of the payments of its scene (PRTS 探索者的银凇止境, 重构).
_RECONSTRUCTION_STEPS = {
    ETERNITY_RECONSTRUCTION: {
        "phase": "claimed",
        "effect": {"route": {"phase": "reconstructing_1"}, "sceneId": "scene_ro3_ex2_1"},
        "options": (
            option("choice_ro3_ex2_1", ((_CURSE_1, 1),)),
            option("choice_ro3_ex2_2", costs=(("rogue_3_vision", 3),), gate=("vision>", 2)),
            _relic_for("choice_ro3_ex2_3", _LOVE),
        ),
    },
    "scene_ro3_ex2_1": {
        "phase": "reconstructing_1",
        "effect": {"route": {"phase": "reconstructing_2"}, "sceneId": "scene_ro3_ex2_2"},
        "options": (
            option("choice_ro3_ex2_4", ((_CURSE_2, 1),)),
            option("choice_ro3_ex2_5", costs=(("rogue_3_gold", 50),)),
            _relic_for("choice_ro3_ex2_6", _HELMET),
            _relic_for("choice_ro3_ex2_7", _LOVE),
        ),
    },
    "scene_ro3_ex2_2": {
        "phase": "reconstructing_2",
        "effect": {"route": {"phase": "reconstructing_3"}, "sceneId": "scene_ro3_ex2_3"},
        "options": (
            option("choice_ro3_ex2_8", ((_CURSE_3, 1),)),
            option("choice_ro3_ex2_9", costs=(("rogue_3_population", 20),)),
            _relic_for("choice_ro3_ex2_10", _BOON),
            _relic_for("choice_ro3_ex2_11", _LOVE),
        ),
    },
    "scene_ro3_ex2_3": {
        "phase": "reconstructing_3",
        "effect": {"route": {"phase": "reconstructed"}, "leaveNode": True},
        "options": (option(_LEAVE),),
    },
}
# The shared relic code leaves what these curses take to this route.
_CURSE_TOLLS = {
    _CURSE_2: {"kind": "SQUAD_CAPACITY", "count": -4},
    _CURSE_3: {"kind": "HPMAX", "count": -12},
}


def _phase(route):
    return route.get("phase") if route else None


def offer_eternity_invitation(route, *, node, relic_ids) -> dict | None:
    if (
        _phase(route) != "offered" or not node or not node.get("nodeId")
        or node.get("role") != "shop" or node.get("floor") != 1
        or node.get("zoneId") != "zone_1"
        or {ETERNITY_INVITATION, ETERNITY_FLUID}.intersection(relic_ids)
    ):
        return None
    return {
        "itemId": ETERNITY_INVITATION, "count": 1, "priceCount": 1, "origCost": 1,
        "routeOnPurchase": {"phase": "invited"},
    }


def _holds_open_invitation(held):
    return ETERNITY_INVITATION in held and ETERNITY_FLUID not in held


def _change_available(route, *, floor, zone_id, destination, held):
    if _phase(route) != "invited" or not _holds_open_invitation(held):
        return False
    return (floor, zone_id) == (2, "zone_2") or (
        (floor, zone_id) == (6, "zone_6")
        and destination == {"floor": 6, "zoneId": "zone_6", "stageId": "ro3_b_6"}
    )


def _reconstruction_floor(floor, zone_id, destination):
    return (
        floor in (6, 7) and zone_id == "zone_7"
        and destination == {"floor": floor, "zoneId": "zone_7", "stageId": ETERNITY_BOSS}
    )


def eternity_floor(route, *, floor, zone_id, destination, relic_ids) -> dict | None:
    held = set(relic_ids)
    if _change_available(route, floor=floor, zone_id=zone_id, destination=destination, held=held):
        return {"scene": ETERNITY_CHANGE}
    if _reconstruction_floor(floor, zone_id, destination) and eternity_ready(route, held):
        return {"scene": ETERNITY_RECONSTRUCTION, "stageId": ETERNITY_BOSS}
    return None


def eternity_choices(route, *, node, scene_id, destination, relic_ids) -> dict[str, bool] | None:
    if not node or not node.get("nodeId"):
        return None
    role = node.get("role")
    floor, zone_id = node.get("floor"), node.get("zoneId")
    if role == "change" and scene_id in _CHANGE_CHOICES and _change_available(
        route, floor=floor, zone_id=zone_id, destination=destination, held=set(relic_ids),
    ):
        return dict.fromkeys(_CHANGE_CHOICES[scene_id], True)
    if role == "reconstruction" and _reconstruction_floor(floor, zone_id, destination):
        step = _RECONSTRUCTION_STEPS.get(scene_id)
        if step is not None and _phase(route) == step["phase"] and ETERNITY_FLUID in relic_ids:
            return {row[0]: True for row in step["options"]}
    return None


def eternity_choice(route, *, node, scene_id, choice_id, destination, relic_ids) -> dict | None:
    choices = eternity_choices(
        route, node=node, scene_id=scene_id, destination=destination, relic_ids=relic_ids,
    )
    if choices is None or not choices.get(choice_id):
        return None
    if node["role"] == "reconstruction":
        step = _RECONSTRUCTION_STEPS[scene_id]
        _, costs, rewards, gate = next(row for row in step["options"] if row[0] == choice_id)
        effect = {**deepcopy(step["effect"]), "costs": costs, "rewards": rewards, "gate": gate}
        for item_id, _ in rewards:
            if item_id in _CURSE_TOLLS:
                effect["resourceDelta"] = dict(_CURSE_TOLLS[item_id])
        return effect
    if choice_id in _CHANGE_FOLLOWUPS:
        return {"sceneId": _CHANGE_FOLLOWUPS[choice_id]}
    if choice_id == _LEAVE:
        return {"leaveNode": True}
    return {
        "route": {
            "phase": "awaiting_battle",
            "battle": {"floor": node["floor"], "nodeId": node["nodeId"], "stageId": ETERNITY_SPECIAL_STAGE},
        },
        "stageId": ETERNITY_SPECIAL_STAGE,
    }


def _battle_binding(route, *, phase, floor, node_id, stage_id):
    if (
        _phase(route) != phase or floor not in (2, 6)
        or not node_id or stage_id != ETERNITY_SPECIAL_STAGE
    ):
        return None
    binding = {"floor": floor, "nodeId": node_id, "stageId": stage_id}
    return binding if route.get("battle") == binding else None


def eternity_after_battle(
    route, *, floor, node_id, stage_id, accepted_battle, relic_ids,
) -> dict | None:
    binding = _battle_binding(
        route, phase="awaiting_battle", floor=floor, node_id=node_id, stage_id=stage_id,
    )
    if (
        binding is None or accepted_battle is None or not _holds_open_invitation(set(relic_ids))
        or any(accepted_battle.get(key) != value for key, value in binding.items())
    ):
        return None
    won = accepted_battle.get("won")
    if won is True:
        return {"route": {"phase": "reward_pending", "battle": binding}, "rewardRelicId": ETERNITY_FLUID}
    if won is False:
        return {"route": {"phase": "spent"}, "rewardRelicId": None}
    return None


def eternity_after_claim(route, *, floor, node_id, stage_id, claimed_relic_id) -> dict | None:
    if claimed_relic_id == ETERNITY_FLUID and _battle_binding(
        route, phase="reward_pending", floor=floor, node_id=node_id, stage_id=stage_id,
    ) is not None:
        return {"phase": "claimed"}
    return None


def eternity_ready(route, relic_ids) -> bool:
    return _phase(route) == "claimed" and ETERNITY_FLUID in relic_ids
