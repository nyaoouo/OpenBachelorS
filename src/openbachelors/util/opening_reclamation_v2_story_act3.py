from .helper import client_bool


_JOIN_DISK = ("nBAFC", "npc_tegmaus_main3_1", "BEFORE")
_LIAISON = ("n918E", "npc_trademan_main3_2", "BEFORE")
_PERFORMER = ("n8667", "npc_ttuye_main3_3", "AFTER")
_WITNESS = ("n663B", "npc_tegmaus_main3_4", "BEFORE")
_RETURN = ("n918E", "npc_tzumama_main3_5", "REACT")
_NPCS = {
    "act3_join_disk": _JOIN_DISK,
    "act3_liaison": _LIAISON,
    "act3_performer": _PERFORMER,
    "act3_witness": _WITNESS,
    "act3_return": _RETURN,
}

_GATE_NODE = "nE038"
_GATE_EVENT = "questevent_gate3"
_CIRCUS_EVENT = "questevent_main3"
_DEFENSE_DIALOG = "dialog_sandbox_1_main3_5_react"
_GATE = (_GATE_NODE, _GATE_EVENT, "scene_gate3_enter")
_EVENTS = {
    "act3_join_disk": _GATE,
    "act3_liaison": _GATE,
    "act3_circus": (_PERFORMER[0], _CIRCUS_EVENT, "scene_main3_enter"),
}
_BATTLES = {
    "act3_join_disk": (_JOIN_DISK[0], "sandbox_1_10"),
    "act3_liaison": (_LIAISON[0], "sandbox_1_33"),
    "act3_gate_clear": (_GATE_NODE, "sandbox_1_14"),
    "act3_performer": (_PERFORMER[0], "sandbox_1_19"),
    "act3_witness": (_WITNESS[0], "sandbox_1_49"),
    "act3_return": (_RETURN[0], "sandbox_1_33"),
}
_TWIN = ("act3_twin", "event_3", ("n3E46", "n7CB1", "n6632", "n663B"))
_GHKING = ("act3_ghking", "ghking_group", ("n20CB", "n2259", "n88A8", "n8340", "nB32E"))
_STEPS = _BATTLES.keys() | _EVENTS.keys() | {"act3_twin", "act3_ghking"}
_PERFORMER_ID = "enemy_7024_clking"


def _active(step, completed, craft):
    return step in _STEPS and "mainline2b" in completed and "sandbox_1_craft_16" in craft


def act3_view(step, *, day, mode, visible_nodes, spawned_slots, completed, craft):
    if not _active(step, completed, craft):
        return {}
    view = {}
    npc = _NPCS.get(step)
    if npc is not None and npc[0] in visible_nodes:
        view["npc"] = (npc,)
    event = _EVENTS.get(step)
    if event is not None and event[0] in visible_nodes:
        view["events"] = (event,)
    return view


def _performer_defeated(entities):
    for row in entities or ():
        if not isinstance(row, dict):
            continue
        key, value = row.get("key"), row.get("value")
        if not isinstance(key, dict) or not isinstance(value, dict) or key.get("entityId") != _PERFORMER_ID:
            continue
        hp = value.get("hpRatio")
        if client_bool(value.get("isDead")) is True or (type(hp) is int and hp == 0):
            return True
    return False


def _battle_proposal(step, action, visible_nodes):
    battle = _BATTLES.get(step)
    if battle is None or (action.get("nodeId"), action.get("stageId")) != battle or battle[0] not in visible_nodes:
        return None
    npc = _NPCS.get(step)
    if npc is not None and (action.get("npcId"), action.get("phase")) != npc[1:]:
        return None
    won = action.get("won") is True
    retreat = action.get("retreat") is True
    if not (won or retreat):
        return None

    if step == "act3_join_disk":
        return {"step": "act3_liaison"}
    if step == "act3_liaison":
        return {"step": "act3_gate_clear", "craft": ("sandbox_1_craft_4",)}
    if step == "act3_gate_clear" and won and not retreat:
        return {"step": "act3_circus", "gate": (_GATE_NODE, "cleared")}
    if step == "act3_performer" and _performer_defeated(action.get("entities")):
        return {"step": "act3_witness", "complete": ("mainline3a",)}
    if step == "act3_witness":
        return {"step": "act3_twin", "raid": _TWIN}
    if step == "act3_return":
        return {"reactReady": True}
    return None


def _event_proposal(step, action, visible_nodes):
    event_id = action.get("eventId")
    if event_id not in (_GATE_EVENT, _CIRCUS_EVENT):
        return None
    event = _EVENTS.get(step)
    if event is None or (action.get("nodeId"), event_id) != event[:2] or event[0] not in visible_nodes:
        return {"error": "This Reclamation story event is unavailable."}

    choice = action.get("choiceId")
    if event_id == _GATE_EVENT and choice == "choice_gate3_leave":
        return {"finish": True}
    if event_id == _CIRCUS_EVENT:
        if choice == "choice_main3_1":
            return {"step": "act3_performer", "ap": 1, "finish": True}
        if choice == "choice_main3_leave":
            return {"finish": True}
    return {"error": "This Reclamation story choice is unavailable."}


def _react_proposal(step, action, visible_nodes):
    if action.get("eventId") != _DEFENSE_DIALOG:
        return None
    if step != "act3_return" or action.get("nodeId") != _RETURN[0] or _RETURN[0] not in visible_nodes:
        return {"error": "This Reclamation story conversation is unavailable."}
    if action.get("choiceId") == "1.1":
        return {"finish": True}
    if action.get("choiceId") == "1.2":
        return {"step": "act3_ghking", "raid": _GHKING, "finish": True, "reactReady": False}
    return {"error": "This Reclamation story choice is unavailable."}


def act3_proposal(step, action, *, day, visible_nodes, completed, craft):
    if not _active(step, completed, craft):
        return None
    kind = action.get("kind")
    if kind == "battle":
        return _battle_proposal(step, action, visible_nodes)
    if kind == "event":
        return _event_proposal(step, action, visible_nodes)
    if kind == "react":
        return _react_proposal(step, action, visible_nodes)
    if kind == "raid":
        if step == "act3_twin" and action.get("slot") == _TWIN[0]:
            return {"step": "act3_return", "complete": ("mainline3b",)}
        if step == "act3_ghking" and action.get("slot") == _GHKING[0]:
            return {"step": "finished", "complete": ("mainline3c",)}
    return None
