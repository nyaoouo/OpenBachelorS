from .opening_reclamation_v2_economy import can_afford, debit, economy_error
from .opening_reclamation_v2_progress import record_v2_decisions
from .opening_reclamation_v2_raids import _append_raid
from .opening_reclamation_v2_story import (
    COOK_LINE_STAMP, STORY_KEY, STORY_ORIGIN_KEY, finish_intro, intro_npc, story_raid_remaining,
)
from .opening_reclamation_v2_story_act1 import (
    MINER_EVENT, MINER_NODE, MINER_NPC, RESCUE_NPC, _STEPS as _ACT1_STEPS, act1_proposal, act1_view,
    add_miner_pins, miner_battle,
)
from .opening_reclamation_v2_story_act2 import (
    _STEPS as _ACT2_STEPS, act2_proposal, act2_view, add_cook_pins, cook_battle,
)
from .opening_reclamation_v2_story_act3 import _STEPS as _ACT3_STEPS, act3_proposal, act3_view


STARTER_HUNT_NODE = "n35C1"
_LIAISON_STEP = "act1_liaison"
_POST_INTRO_STEPS = _ACT1_STEPS | _ACT2_STEPS | _ACT3_STEPS | {"finished"}
_STORY_SOURCE = "opening-story"
_DIALOG_PHASES = {"BEFORE": "1", "REACT": "2", "AFTER": "3"}
_GATES = {
    "n8375": ("z_1_2", "act1_gate_clear"),
    "n2AF0": ("z_1_3", "act2_gate_clear"),
    "nE038": ("z_1_4", "act3_gate_clear"),
}
_BALLOON = "act1_balloon"
_BLOCKING_EVENTS = {"act2_notes": "n6AB0", "act3_circus": "n8667"}
_DEFENSE_DIALOGS = {
    "dialog_sandbox_1_main1_5_react", "dialog_sandbox_1_main2_4_react",
    "dialog_sandbox_1_main3_5_react",
}


# The three main endings and the miner's final dialogue each complete a distinct archive entry.
_STORY_COLLECTION = {
    "mainline1b": ("story_1", "achieve_1_1"),
    "mainline2b": ("story_2", "achieve_1_2"),
    "mainline3c": ("story_3", "achieve_1_3"),
    "sideline_miner": ("story_4", "achieve_1_4"),
}


def _entries(rows):
    return rows.items() if isinstance(rows, dict) else rows


def _visible_nodes(main):
    return {key for key, node in _entries(main["map"]["node"]) if node["state"] >= 2}


def _story_view(theme, state, origin):
    main = theme["main"]
    step = state["step"]
    day = main["game"]["day"]
    if step == "intro":
        npc = intro_npc(origin, day=day, step=step)
        return {"npc": (npc,)} if npc else {}
    visible = _visible_nodes(main)
    mode = theme["status"]["mode"]
    if step.startswith("act2_"):
        view = act2_view(step, visible_nodes=visible, completed=theme["quest"]["complete"].copy())
    elif step.startswith("act3_"):
        view = act3_view(
            step, day=day, mode=mode, visible_nodes=visible, spawned_slots=state["raidIds"],
            completed=theme["quest"]["complete"].copy(), craft=theme["bag"]["craft"].copy(),
        )
    else:
        view = act1_view(step, day=day, mode=mode, visible_nodes=visible, spawned_slots=state["raidIds"])
    add_cook_pins(view, state, visible)
    add_miner_pins(view, state, visible, day)
    return view


def _story_proposal(world, state, action):
    step = state["step"]
    visible = _visible_nodes(world.theme["main"])
    if action["kind"] == "event" and action["eventId"] == MINER_EVENT:
        if state.get("miner") != "event" or action["nodeId"] != MINER_NODE or MINER_NODE not in visible:
            return {"error": "The Reclamation miner event is unavailable"}
        if action["choiceId"] == "choice_miner_1":
            return {"miner": "battle", "ap": 1, "finish": True}
        return None
    if step.startswith("act2_"):
        return act2_proposal(step, action, visible_nodes=visible, completed=world.theme["quest"]["complete"].copy())
    day = world._game()["day"]
    if step.startswith("act3_"):
        return act3_proposal(
            step, action, day=day, visible_nodes=visible,
            completed=world.theme["quest"]["complete"].copy(), craft=world.theme["bag"]["craft"].copy(),
        )
    return act1_proposal(step, action, day=day, visible_nodes=visible)


def _story_pin(row):
    return (row.get("src") or {}).get("id") == _STORY_SOURCE


def sync_reclamation_pins(nodes, desired, day, *, source=_STORY_SOURCE):
    def managed(row):
        return (row.get("src") or {}).get("id") == source

    before = nodes.copy()
    after = {
        key: [row for row in rows if not managed(row)] for key, rows in before.items()
    }
    occupied_ids = {row.get("instId", 0) for rows in after.values() for row in rows}
    next_id = 1 + max((row.get("instId", 0) for rows in before.values() for row in rows), default=0)
    for key, row in desired:
        previous = next(
            (old for old in before.get(key, ()) if managed(old) and old["id"] == row["id"]),
            None,
        )
        if previous and previous["instId"] not in occupied_ids:
            instance = previous["instId"]
        else:
            instance = next_id
            next_id += 1
        occupied_ids.add(instance)
        pin = {
            **row, "src": {"type": 2, "id": source},
            "day": previous["day"] if previous else day, "instId": instance,
        }
        after.setdefault(key, []).append(pin)
    for key, rows in after.items():
        if rows and rows != before.get(key):
            nodes[key] = rows
        elif not rows and key in before and before[key]:
            del nodes[key]


def _npc_dialog(npc, phase):
    dialog = {_DIALOG_PHASES[phase]: {}}
    if npc in (RESCUE_NPC, MINER_NPC):
        dialog[_DIALOG_PHASES["BEFORE"]] = {}
    return dialog


def _project_story_pins(main, view):
    day = main["game"]["day"]
    sync_reclamation_pins(main["npc"]["node"], (
        (node, {"id": npc, "type": 1, "enable": True, "dialog": _npc_dialog(npc, phase), "badge": 0})
        for node, npc, phase in view.get("npc", ())
    ), day)
    sync_reclamation_pins(main["event"]["node"], (
        (node, {"id": event, "scene": scene}) for node, event, scene in view.get("events", ())
    ), day)


def _refresh_story_pins(world, state):
    main = world.theme["main"]
    view = _story_view(world.theme, state, world.extra[STORY_ORIGIN_KEY])
    _project_story_pins(main, view)


def _story_started(origin, state):
    return origin == "started" or (
        origin == "closed" and isinstance(state, dict)
        and isinstance(state.get("step"), str) and state["step"] in _POST_INTRO_STEPS
        and isinstance(state.get("raidIds"), dict) and isinstance(state.get("clearedGates"), list)
        and isinstance(state.get("receipts"), dict)
    )


def _active_story(world):
    state = world.extra.get(STORY_KEY)
    origin = world.extra.get(STORY_ORIGIN_KEY)
    if state and (origin == "ready" or _story_started(origin, state)) and not world._require_main_world():
        return state


def _closed_story_liaison(world):
    if world.extra.get(STORY_ORIGIN_KEY) != "closed" or STORY_KEY in world.extra or world._require_main_world():
        return
    if any(quest.startswith("mainline") for quest in world.theme["quest"]["complete"].copy()):
        return
    state = {"step": _LIAISON_STEP, "raidIds": {}, "clearedGates": [], "receipts": {}}
    if _story_view(world.theme, state, "closed").get("npc"):
        return state


def resume_closed_story(world):
    state = _closed_story_liaison(world)
    if state:
        # Keep the skip origin so an earlier checkpoint cannot reopen the intro.
        world.extra[STORY_KEY] = state
        _refresh_story_pins(world, state)


def offer_story_intro(world):
    origin = world.extra.get(STORY_ORIGIN_KEY)
    game = world._game()
    if origin not in ("ready", "started") or game["day"] != 1 or game["ap"] != game["maxAp"]:
        return
    state = world.extra.setdefault(STORY_KEY, {
        "step": "intro", "raidIds": {}, "clearedGates": [], "receipts": {},
    })
    if state["step"] == "intro":
        _project_story_pins(world.theme["main"], {"npc": (intro_npc(origin, day=1, step="intro"),)})


def _open_starter_hunt(world):
    daily = world.checkpoints.get("daily") or {}
    saved_map = daily.get("main", {}).get("map", {})
    saved_hunt = saved_map.get("node", {}).get(STARTER_HUNT_NODE, {})
    if saved_hunt.get("state") != 2:
        return
    hunt = world.theme["main"]["map"]["node"][STARTER_HUNT_NODE]
    if hunt["state"] < 2:
        hunt["state"] = 2


def close_story_intro(world):
    if world.extra.get(STORY_ORIGIN_KEY) != "ready":
        return
    world.extra[STORY_ORIGIN_KEY] = "closed"
    _open_starter_hunt(world)
    if world.extra.pop(STORY_KEY, None) is not None:
        _project_story_pins(world.theme["main"], {})


def _spawn_story_raid(main, detail, state, wave):
    slot, group_key, path = wave
    if slot not in state["raidIds"]:
        groups = detail["rushEnemyData"]["rushEnemyGroupConfigs"]["BOSS"]
        group = next(row for _, row in groups if row["enemyGroupKey"] == group_key)
        state["raidIds"][slot] = _append_raid(
            main["enemy"]["enemyRush"], group, main["game"]["day"], list(path), slot, 2,
        )


def advance_story(snapshot, detail, origin):
    state = snapshot.get(STORY_KEY)
    if not state or not _story_started(origin, state):
        return
    main = snapshot["main"]
    raids = main["enemy"]["enemyRush"]
    day = main["game"]["day"]
    for slot, uid in state["raidIds"].items():
        raid = raids.get(uid)
        if (
            raid and raid["src"]["id"] == slot and day > raid["day"] and len(raid["path"]) > 1
            and any(count for count, _ in raid["enemy"])
        ):
            raid["path"] = raid["path"][1:]
    view = _story_view(snapshot, state, origin)
    for wave in view.get("raids", ()):
        _spawn_story_raid(main, detail, state, wave)
    _project_story_pins(main, view)


def story_battle_allowed(world, node_id, raid_ids):
    state = _active_story(world) or _closed_story_liaison(world)
    if not state or not _story_started(world.extra[STORY_ORIGIN_KEY], state):
        return True
    step = state["step"]
    if state.get("miner") == "event" and node_id == MINER_NODE and not raid_ids:
        return False
    if node_id == _BLOCKING_EVENTS.get(step):
        return False
    zone = world.theme["main"]["map"]["node"][node_id]["zone"]
    for gate, (locked_zone, clear_step) in _GATES.items():
        if gate in state["clearedGates"]:
            continue
        if node_id == gate:
            return step == clear_step or (
                gate == "n8375" and step == "act1_gate_raid" and state["raidIds"].get(_BALLOON) in raid_ids
            )
        if zone == locked_zone:
            return False
    return True


def bind_story_battle(world, node_id, raid_ids):
    resume_closed_story(world)
    state = _active_story(world)
    if not state:
        return None, ()
    main = world.theme["main"]
    view = _story_view(world.theme, state, world.extra[STORY_ORIGIN_KEY])
    npc_id, phase, npc_instance = None, None, None
    npc_nodes = main["npc"]["node"]
    if not raid_ids and node_id in npc_nodes:
        pins = npc_nodes[node_id].copy()
        for node, npc, timing in view.get("npc", ()):
            if node != node_id:
                continue
            pin = next((row for row in pins if _story_pin(row) and row["id"] == npc), None)
            if pin is not None:
                npc_id, phase, npc_instance = npc, timing, pin["instId"]
                break
    raids = main["enemy"]["enemyRush"]
    binding = {
        "step": state["step"], "npcId": npc_id, "phase": phase, "npcInstId": npc_instance,
        "raidSlots": {
            uid: {"slot": slot, "groupKey": raids[uid]["groupKey"]}
            for slot, uid in state["raidIds"].items() if uid in raid_ids
        },
    }
    zone = main["map"]["node"][node_id]["zone"]
    runes = tuple(rune for target_zone, rune in view.get("zoneRunes", ()) if target_zone == zone)
    return binding, runes


def _record_story_collection(theme, quest_lines):
    for quest_line in quest_lines:
        if quest_line not in _STORY_COLLECTION:
            continue
        story, achievement = _STORY_COLLECTION[quest_line]
        complete = theme["collect"]["complete"]
        for category, item in (("quest", story), ("achievement", achievement)):
            entries = complete[category].copy() if category in complete else []
            if item not in entries:
                complete[category] = [*entries, item]


def _apply_story_proposal(world, state, proposal, *, battle_id=None):
    if "craft" in proposal:
        bag = world.theme["bag"]
        owned = bag["craft"].copy()
        bag["craft"] = list(dict.fromkeys([*owned, *proposal["craft"]]))
    if "miner" in proposal:
        state["miner"] = proposal["miner"]
        if proposal["miner"] == "finished":
            state["minerDay"] = world._game()["day"]
        if "sandbox_1_craft_15" in proposal.get("craft", ()):
            rune = world.theme["buff"]["rune"]
            runes = rune["global"].copy()
            if "sandbox_1_craft_15" not in runes and "sandbox_1_craft_15" in world.detail["runeDatas"]:
                rune["global"] = [*runes, "sandbox_1_craft_15"]
    if "cook" in proposal and COOK_LINE_STAMP in world.checkpoints:
        state["cook"] = proposal["cook"]
    if "complete" in proposal:
        quest = world.theme["quest"]
        completed = quest["complete"].copy()
        quest["complete"] = list(dict.fromkeys([*completed, *proposal["complete"]]))
        _record_story_collection(world.theme, (key for key in proposal["complete"] if key not in completed))
    if "gate" in proposal:
        node, _ = proposal["gate"]
        if node not in state["clearedGates"]:
            state["clearedGates"].append(node)
    if "step" in proposal:
        state["step"] = proposal["step"]
        state.pop("reactReady", None)
    if proposal.get("reactReady"):
        state["reactReady"] = {"step": state["step"], "battleId": battle_id}
    elif "reactReady" in proposal:
        state.pop("reactReady", None)
    if "raid" in proposal:
        _spawn_story_raid(world.theme["main"], world.detail, state, proposal["raid"])
    _refresh_story_pins(world, state)


def finish_story_battle(world, attempt, *, won, retreat, entities, npc_output=None):
    resume_closed_story(world)
    state = _active_story(world)
    binding = attempt.get("story")
    if not state or not binding or state["step"] != binding["step"] or attempt["raidIds"]:
        return
    node_id = attempt["node"]
    if binding["npcId"] is not None:
        pins = world.theme["main"]["npc"]["node"]
        if node_id not in pins or not any(
            _story_pin(row) and row["id"] == binding["npcId"]
            and row["instId"] == binding["npcInstId"] for row in pins[node_id].copy()
        ):
            return
    action = {
        "kind": "battle", "nodeId": node_id, "stageId": attempt["stageId"],
        "npcId": binding["npcId"], "phase": binding["phase"], "won": won, "retreat": retreat,
        "entities": entities,
    }
    if state["step"] == "intro":
        proposal = finish_intro(
            world.extra[STORY_ORIGIN_KEY], state["step"], action, day=attempt["day"],
        )
        if proposal:
            world.extra[STORY_ORIGIN_KEY] = "started"
            _open_starter_hunt(world)
    else:
        proposal = _story_proposal(world, state, action)
    side = miner_battle(state.get("miner"), action, npc_output) or cook_battle(state.get("cook"), action)
    if proposal:
        _apply_story_proposal(world, state, proposal, battle_id=attempt["id"])
    if side:
        _apply_story_proposal(world, state, side)
    elif not proposal and not attempt["visit"] and (won or retreat):
        _refresh_story_pins(world, state)


def evaluate_story_raids(world, attempt, raid_map, reported, won):
    state = _active_story(world)
    if not state or not _story_started(world.extra[STORY_ORIGIN_KEY], state):
        return attempt["raidIds"], []
    bound = attempt.get("story", {})
    captured = bound.get("raidSlots", {})
    declared = {uid: slot for slot, uid in state["raidIds"].items()}
    ordinary = []
    updates = []
    for uid in attempt["raidIds"]:
        raid = raid_map[uid]
        if uid not in declared:
            ordinary.append(uid)
            continue
        slot = declared[uid]
        old = raid["enemy"].copy()
        before = tuple(count for count, _ in old)
        same_raid = (
            captured.get(uid) == {"slot": slot, "groupKey": raid["groupKey"]}
            and bound["step"] == state["step"] and raid["src"]["id"] == slot
            and raid["path"][0] == attempt["node"]
        )
        rows = reported.get(uid) if isinstance(reported, dict) else None
        remaining, cleared = story_raid_remaining(before, rows, won=won and same_raid)
        updates.append((uid, slot, old, remaining, cleared))
    return ordinary, updates


def commit_story_raids(world, raid_map, updates, won):
    state = _active_story(world)
    before_total, after_total, defeated = 0, 0, []
    for uid, slot, old, remaining, cleared in updates:
        before = sum(count for count, _ in old)
        before_total += before
        after_total += sum(remaining) if won else before
        if not won:
            continue
        raid = raid_map[uid]
        if any(count != pair[0] for count, pair in zip(remaining, old)):
            raid["enemy"] = [[count, pair[1]] for count, pair in zip(remaining, old)]
        if cleared:
            raid["state"] = 1
            defeated.append(raid["enemyRushType"])
            proposal = _story_proposal(world, state, {"kind": "raid", "slot": slot})
            if proposal:
                _apply_story_proposal(world, state, proposal)
    return [before_total, after_total], defeated


def choose_story_event(world, request, listed_choice):
    state = _active_story(world)
    if not state or not _story_started(world.extra[STORY_ORIGIN_KEY], state):
        return None
    node, event, choice = request.get("nodeId"), request.get("eventId"), request.get("choiceId")
    if not all(isinstance(key, str) for key in (node, event, choice)):
        return None
    receipt_key = "/".join((node, event, choice))
    if receipt_key in state["receipts"]:
        return dict(state["receipts"][receipt_key])

    main = world.theme["main"]
    game = main["game"]
    reaction = event in _DEFENSE_DIALOGS
    proposal = _story_proposal(world, state, {
        "kind": "react" if reaction else "event", "nodeId": node, "eventId": event, "choiceId": choice,
    })
    if proposal is None:
        return None
    if "error" in proposal:
        return economy_error(proposal["error"])
    if reaction:
        if state.get("reactReady", {}).get("step") != state["step"]:
            return economy_error("Visit the current Reclamation story conversation first")
    else:
        pins = main["event"]["node"]
        if listed_choice is None or node not in pins or not any(
            _story_pin(row) and row["id"] == event for row in pins[node].copy()
        ):
            return economy_error("This Reclamation story event is unavailable")

    ap = proposal.get("ap", 0)
    costs = proposal.get("materials", {})
    bag = world.theme["bag"]["material"]
    if game["ap"] < ap:
        return economy_error("Not enough Reclamation Algorithm decisions")
    if not can_afford(bag, costs):
        return economy_error("Not enough Reclamation materials")
    if ap:
        game["ap"] -= ap
        record_v2_decisions(world, ap)
    debit(bag, costs)
    reply = {"success": True, "items": [], "finish": proposal["finish"]}
    if "step" in proposal or "miner" in proposal:
        state["receipts"][receipt_key] = reply
        _apply_story_proposal(world, state, proposal)
    return reply
