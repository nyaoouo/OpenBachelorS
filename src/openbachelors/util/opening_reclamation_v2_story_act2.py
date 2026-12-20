from .helper import client_bool


_GIFT = ("n918E", "npc_ttuye_main2_1", "BEFORE")
_PRIEST = ("n80F5", "npc_ttuye_main2_2", "AFTER")
_TEGMAUS = ("nBAFC", "npc_tegmaus_main2_3", "BEFORE")
_RETURN = ("n918E", "npc_tzumama_main2_4", "REACT")
_NPCS = {
    "act2_gift": _GIFT,
    "act2_priest": _PRIEST,
    "act2_tegmaus": _TEGMAUS,
    "act2_return": _RETURN,
}

_COOK = ("n918E", "npc_tpriest_cook_1", "BEFORE")
_COOK_STAGE = "sandbox_1_33"

_GATE_NODE = "n2AF0"
_GATE_EVENT = "questevent_gate2"
_NOTES_EVENT = "questevent_main2"
_DEFENSE_DIALOG = "dialog_sandbox_1_main2_4_react"
_EVENTS = {
    "act2_gift": (_GATE_NODE, _GATE_EVENT, "scene_gate2_enter"),
    "act2_notes": ("n6AB0", _NOTES_EVENT, "scene_main2_enter"),
}

_BATTLES = {
    "act2_gift": (_GIFT[0], "sandbox_1_33"),
    "act2_gate_clear": (_GATE_NODE, "sandbox_1_15"),
    "act2_priest": (_PRIEST[0], "sandbox_1_18"),
    "act2_tegmaus": (_TEGMAUS[0], "sandbox_1_10"),
    "act2_chest": ("n3BA7", "sandbox_1_11"),
    "act2_return": (_RETURN[0], "sandbox_1_33"),
}
_CURSE_STEPS = {"act2_notes", "act2_tegmaus", "act2_chest"}
_PILOT = ("act2_pilot", "pilot_group", ("nBEB8", "n2D12", "nD7CE", "n6368", "nB32E"))
_STEPS = _BATTLES.keys() | _EVENTS.keys() | {_PILOT[0]}


def add_cook_pins(view, state, visible_nodes):
    # Only one story NPC per node can be bound, so the priest waits for the main story NPC to leave.
    if state.get("cook") == "angry" and _COOK[0] in visible_nodes and not any(
        row[0] == _COOK[0] for row in view.get("npc", ())
    ):
        view["npc"] = (*view.get("npc", ()), _COOK)


def cook_battle(step, action):
    if step != "angry" or not (action["won"] or action["retreat"]):
        return None
    if (action["nodeId"], action["stageId"], action["npcId"], action["phase"]) == (
        _COOK[0], _COOK_STAGE, *_COOK[1:],
    ):
        return {"cook": "rice", "craft": ("sandbox_1_craft_10",)}


def _active(step, completed):
    return step in _STEPS and "mainline1b" in completed and "mainline2b" not in completed


def act2_view(step, *, visible_nodes, completed):
    if not _active(step, completed):
        return {}

    view = {}
    npc = _NPCS.get(step)
    if npc is not None and npc[0] in visible_nodes:
        view["npc"] = (npc,)
    event = _EVENTS.get(step)
    if event is not None and event[0] in visible_nodes:
        view["events"] = (event,)
    if step in _CURSE_STEPS:
        view["zoneRunes"] = (("z_1_3", "z_1_3_buff"),)
    return view


def _entity_defeated(entities, entity_ids, *, position=None):
    for entity in entities or ():
        key = entity.get("key") or {}
        if key.get("entityId") not in entity_ids:
            continue
        point = key.get("position") or {}
        if position is not None and (point.get("row"), point.get("col")) != position:
            continue
        value = entity.get("value") or {}
        hp_ratio = value.get("hpRatio")
        if client_bool(value.get("isDead")) is True or (type(hp_ratio) is int and hp_ratio == 0):
            return True
    return False


def _battle_proposal(step, action, visible_nodes):
    battle = _BATTLES.get(step)
    if battle is None or (action["nodeId"], action["stageId"]) != battle or battle[0] not in visible_nodes:
        return None
    npc = _NPCS.get(step)
    if npc is not None and (action["npcId"], action["phase"]) != npc[1:]:
        return None

    visited = action["won"] or action["retreat"]
    won = action["won"] and not action["retreat"]
    if step == "act2_gift" and visited:
        return {"step": "act2_gate_clear", "craft": ("sandbox_1_craft_3",)}
    if step == "act2_gate_clear" and won:
        return {"step": "act2_priest", "gate": (_GATE_NODE, "cleared")}
    if step == "act2_priest" and visited and _entity_defeated(action.get("entities"), ("enemy_7022_gatgod",)):
        return {"step": "act2_notes", "craft": ("sandbox_1_craft_5",), "complete": ("mainline2a",), "cook": "angry"}
    if step == "act2_tegmaus" and visited:
        return {"step": "act2_chest"}
    if step == "act2_chest" and visited and _entity_defeated(
        action.get("entities"), ("trap_481_gtreasureb", "trap_481_gtreasureb#1"), position=(8, 9),
    ):
        return {"step": "act2_return", "craft": ("sandbox_1_craft_16",)}
    if step == "act2_return" and visited:
        return {"reactReady": True}


def _event_proposal(step, action, visible_nodes):
    event_id = action["eventId"]
    if event_id not in (_GATE_EVENT, _NOTES_EVENT):
        return None
    event = _EVENTS.get(step)
    if event is None or (action["nodeId"], event_id) != event[:2] or event[0] not in visible_nodes:
        return {"error": "This Reclamation story event is unavailable."}

    choice = action["choiceId"]
    if step == "act2_gift" and choice == "choice_gate2_leave":
        return {"finish": True}
    if step == "act2_notes":
        if choice == "choice_main2_1":
            return {"step": "act2_tegmaus", "ap": 1, "finish": True}
        if choice == "choice_main2_leave":
            return {"finish": True}
    return {"error": "This Reclamation story choice is unavailable."}


def _react_proposal(step, action, visible_nodes):
    if action["eventId"] != _DEFENSE_DIALOG:
        return None
    if step != "act2_return" or action["nodeId"] != _RETURN[0] or _RETURN[0] not in visible_nodes:
        return {"error": "This Reclamation story conversation is unavailable."}
    if action["choiceId"] == "1.1":
        return {"finish": True}
    if action["choiceId"] == "1.2":
        return {"step": "act2_pilot", "ap": 0, "raid": _PILOT, "finish": True, "reactReady": False}
    return {"error": "This Reclamation story choice is unavailable."}


def act2_proposal(step, action, *, visible_nodes, completed):
    if not _active(step, completed):
        return None

    kind = action["kind"]
    if kind == "battle":
        return _battle_proposal(step, action, visible_nodes)
    if kind == "event":
        return _event_proposal(step, action, visible_nodes)
    if kind == "react":
        return _react_proposal(step, action, visible_nodes)
    if kind == "raid" and step == _PILOT[0] and action["slot"] == _PILOT[0]:
        return {"step": "act3_join_disk", "complete": ("mainline2b",)}
