from .helper import client_bool


_LIAISON = ("nCA3B", "npc_trademan_main1_2a", "BEFORE")
_AMBUSH = ("nED84", "npc_ttuye_main1_3", "AFTER")
_RETURN = ("n918E", "npc_tzumama_main1_5", "REACT")
_NPCS = {
    "act1_liaison": _LIAISON,
    "act1_ambush": _AMBUSH,
    "act1_return": _RETURN,
}

_GATE_NODE = "n8375"
_GATE_EVENT = "questevent_gate1"
_MILLSTONE_NODE = "nA1C6"
_MILLSTONE_EVENT = "questevent_main1"
_DEFENSE_DIALOG = "dialog_sandbox_1_main1_5_react"
_EVENTS = {
    "act1_gate_choice": (_GATE_NODE, _GATE_EVENT, "scene_gate1_enter"),
    "act1_gate_paid_exit": (_GATE_NODE, _GATE_EVENT, "scene_gate1_1"),
    "act1_millstone": (_MILLSTONE_NODE, _MILLSTONE_EVENT, "scene_main1_enter"),
}

_BATTLES = {
    "act1_liaison": (_LIAISON[0], "sandbox_1_55"),
    "act1_ambush": (_AMBUSH[0], "sandbox_1_80"),
    "act1_logging": ("nA659", "sandbox_1_39"),
    "act1_gate_clear": (_GATE_NODE, "sandbox_1_63"),
    "act1_return": (_RETURN[0], "sandbox_1_33"),
}
_BALLOON = ("act1_balloon", "balloon_group", (_GATE_NODE,))
_WILDER = ("act1_wilder", "wilder_group", ("n97C7", "n20CB", "n2259", "n88A8", "n8340", "nB32E"))
_KODO = ("act1_kodo", "kodo_group", ("n3740", "nCFA1", "n35C1", "n3259", "nB32E"))
_STEPS = _BATTLES.keys() | _EVENTS.keys() | {"act1_gate_raid", "act1_kodo"}


MINER_NODE = "nA1AD"
MINER_EVENT = "questevent_miner"
RESCUE_NPC = "npc_tfalco1_main1_4"
MINER_NPC = "npc_tfalco1_miner_1"


def add_miner_pins(view, state, visible_nodes, day):
    step = state.get("miner")
    npc = None
    if step == "rescue" and "nA659" in visible_nodes:
        npc = ("nA659", RESCUE_NPC, "REACT")
    elif step == "event" and MINER_NODE in visible_nodes:
        event = (MINER_NODE, MINER_EVENT, "scene_miner_enter")
        view["events"] = (*view.get("events", ()), event)
    elif step == "battle" and MINER_NODE in visible_nodes:
        npc = (MINER_NODE, MINER_NPC, "AFTER")
    elif step == "finished" and day > state["minerDay"]:
        npc = ("n918E", "npc_market_tfalco", "REACT")
    if npc:
        view["npc"] = (*view.get("npc", ()), npc)


def miner_battle(step, action, npc_output):
    if not action["won"] or action["retreat"] or not isinstance(npc_output, list):
        return
    current = action["nodeId"], action["stageId"], action["npcId"]
    for row in npc_output:
        if not isinstance(row, dict) or row.get("npcId") != action["npcId"]:
            continue
        choices = row.get("choice")
        if client_bool(row.get("isFinished")) is not True or not isinstance(choices, list) or not choices:
            continue
        # The two endings of the rescue dialogue grant the same keepsake.
        if step == "rescue" and current == ("nA659", "sandbox_1_39", RESCUE_NPC):
            if row.get("dialogue") != 2 or choices[-1] not in ("4.1", "5.1"):
                continue
            for entity in action["entities"]:
                if (entity.get("key") or {}).get("entityId") != "enemy_1341_bthtms":
                    continue
                value = entity.get("value") or {}
                if client_bool(value.get("isDead")) is True or value.get("hpRatio") == 0:
                    return {"miner": "event", "craft": ("sandbox_1_craft_15",)}
        if step == "battle" and current == (MINER_NODE, "sandbox_1_78", MINER_NPC):
            if row.get("dialogue") == 3 and choices[-1] == "2.1":
                return {"miner": "finished", "craft": ("sandbox_1_craft_13",), "complete": ("sideline_miner",)}


def act1_view(step, *, day, mode, visible_nodes, spawned_slots):
    view = {}
    npc = _NPCS.get(step)
    if npc is not None and npc[0] in visible_nodes:
        view["npc"] = (npc,)
    event = _EVENTS.get(step)
    if event is not None and event[0] in visible_nodes and (step != "act1_millstone" or day >= 30):
        view["events"] = (event,)
    if step in _STEPS and day == 25 and mode == 1 and _WILDER[0] not in spawned_slots:
        view["raids"] = (_WILDER,)
    return view


def _battle_proposal(step, action, visible_nodes):
    battle = _BATTLES.get(step)
    if battle is None or (action["nodeId"], action["stageId"]) != battle or battle[0] not in visible_nodes:
        return None
    npc = _NPCS.get(step)
    if npc is not None and (action["npcId"], action["phase"]) != npc[1:]:
        return None
    visited = action["won"] or action["retreat"]
    won = action["won"] and not action["retreat"]
    if step == "act1_liaison" and visited:
        return {"step": "act1_ambush"}
    if step == "act1_ambush" and won:
        return {"step": "act1_logging", "craft": ("sandbox_1_craft_2",), "miner": "rescue"}
    if step == "act1_logging" and won:
        return {"step": "act1_gate_choice", "complete": ("mainline1a",)}
    if step == "act1_gate_clear" and won:
        return {"step": "act1_millstone", "gate": (_GATE_NODE, "cleared")}
    if step == "act1_return" and visited:
        return {"reactReady": True}


def _event_proposal(step, action, day, visible_nodes):
    event_id = action["eventId"]
    if event_id not in (_GATE_EVENT, _MILLSTONE_EVENT):
        return None
    event = _EVENTS.get(step)
    if (
        event is None or (action["nodeId"], event_id) != event[:2] or event[0] not in visible_nodes
        or (step == "act1_millstone" and day < 30)
    ):
        return {"error": "This Reclamation story event is unavailable."}

    choice = action["choiceId"]
    if step == "act1_gate_choice":
        if choice == "choice_gate1_1":
            return {
                "step": "act1_gate_paid_exit", "ap": 1,
                "materials": {"sandbox_1_wheat": 50}, "finish": False,
            }
        if choice == "choice_gate1_2":
            return {"step": "act1_gate_raid", "ap": 1, "raid": _BALLOON, "finish": True}
        if choice == "choice_gate1_leave":
            return {"finish": True}
    elif step == "act1_gate_paid_exit" and choice == "choice_gate1_leave_2":
        return {"step": "act1_gate_clear", "ap": 0, "finish": True}
    elif step == "act1_millstone":
        if choice == "choice_main1_1":
            return {"step": "act1_return", "ap": 1, "finish": True}
        if choice == "choice_main1_leave":
            return {"finish": True}
    return {"error": "This Reclamation story choice is unavailable."}


def _react_proposal(step, action, visible_nodes):
    if action["eventId"] != _DEFENSE_DIALOG:
        return None
    if step != "act1_return" or action["nodeId"] != _RETURN[0] or _RETURN[0] not in visible_nodes:
        return {"error": "This Reclamation story conversation is unavailable."}
    if action["choiceId"] == "1.1":
        return {"finish": True}
    if action["choiceId"] == "1.2":
        return {"step": "act1_kodo", "raid": _KODO, "finish": True, "reactReady": False}
    return {"error": "This Reclamation story choice is unavailable."}


def act1_proposal(step, action, *, day, visible_nodes):
    if step not in _STEPS:
        return None
    kind = action["kind"]
    if kind == "battle":
        return _battle_proposal(step, action, visible_nodes)
    if kind == "event":
        return _event_proposal(step, action, day, visible_nodes)
    if kind == "react":
        return _react_proposal(step, action, visible_nodes)
    if kind == "raid":
        if step == "act1_gate_raid" and action["slot"] == _BALLOON[0]:
            return {"step": "act1_gate_clear"}
        if step == "act1_kodo" and action["slot"] == _KODO[0]:
            return {"step": "act2_gift", "complete": ("mainline1b",)}
