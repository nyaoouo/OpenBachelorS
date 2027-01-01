from .economy import add_balance, add_keepsake, can_afford, debit, economy_error
from .progress import record_v2_decisions
from .raids import _append_raid
from .story import (
    STORY_KEY, STORY_ORIGIN_KEY, finish_intro, intro_npc, story_raid_remaining,
)
from .story_act1 import (
    MINER_EVENT, MINER_NODE, MINER_NPC, RESCUE_NPC, _STEPS as _ACT1_STEPS, act1_proposal, act1_view,
    add_miner_pins, miner_battle,
)
from .story_act2 import (
    _STEPS as _ACT2_STEPS, act2_proposal, act2_view,
)
from .story_act3 import _STEPS as _ACT3_STEPS, act3_proposal, act3_view
from .story_cook import add_cook_pins, cook_battle, open_cook_line
from .story_quests import is_quest_pin, quest_mark, refresh_story_quests
from .story_side import HIDDEN_STATUE, STATUE_NPC, add_side_pins, open_lines, side_battle, side_event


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


# The three main endings and the side stories each complete a distinct archive entry.
_STORY_COLLECTION = {
    "mainline1b": ("story_1", "achieve_1_1"),
    "mainline2b": ("story_2", "achieve_1_2"),
    "mainline3c": ("story_3", "achieve_1_3"),
    "sideline_miner": ("story_4", "achieve_1_4"),
    "sideline_xbele": ("story_5", "achieve_1_5"),
    "sideline_clking": ("story_6", "achieve_1_6"),
    "sideline_cook": ("story_7", "achieve_1_7"),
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
    if step.startswith("act2_"):
        view = act2_view(step, visible_nodes=visible, completed=theme["quest"]["complete"].copy())
    elif step.startswith("act3_"):
        view = act3_view(
            step, visible_nodes=visible,
            completed=theme["quest"]["complete"].copy(), craft=theme["bag"]["craft"].copy(),
        )
    else:
        view = act1_view(step, day=day, visible_nodes=visible)
    add_cook_pins(view, state, visible, day)
    add_miner_pins(view, state, visible, day)
    add_side_pins(view, state, visible, theme["quest"]["complete"].copy())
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
    if action["kind"] == "event":
        side = side_event(state, action, visible, world.theme["quest"]["complete"].copy())
        if side:
            return side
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
    return (row.get("src") or {}).get("id") == _STORY_SOURCE or is_quest_pin(row)


def sync_reclamation_pins(nodes, desired, day, *, source=_STORY_SOURCE):
    def managed(row):
        return _story_pin(row) if source == _STORY_SOURCE else (row.get("src") or {}).get("id") == source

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
            "src": {"type": 2, "id": source}, **row,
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
    if npc in (RESCUE_NPC, MINER_NPC, STATUE_NPC):
        dialog[_DIALOG_PHASES["BEFORE"]] = {}
    return dialog


def _project_story_pins(main, step, view):
    day = main["game"]["day"]
    sync_reclamation_pins(main["npc"]["node"], (
        (node, {"id": npc, "type": 1, "enable": True, "dialog": _npc_dialog(npc, phase), "badge": 0,
                **quest_mark(step, npc)})
        for node, npc, phase in view.get("npc", ())
    ), day)
    sync_reclamation_pins(main["event"]["node"], (
        (node, {"id": event, "scene": scene, **quest_mark(step, event)}) for node, event, scene in view.get("events", ())
    ), day)


def _refresh_story_pins(world, state):
    main = world.theme["main"]
    view = _story_view(world.theme, state, world.extra[STORY_ORIGIN_KEY])
    _project_story_pins(main, state["step"], view)
    refresh_story_quests(world.theme, state, open_lines(world.theme["quest"]["complete"].copy()))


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


def finish_story(world, rows, extra):
    """Bring a story in progress to its end; `rows` and `extra` are the standard world, live or suspended."""
    if world.extra.get(STORY_ORIGIN_KEY) == "ready":
        world.extra[STORY_ORIGIN_KEY] = "closed"
    state = extra.get(STORY_KEY)
    if not state or all(state.get(key) == "finished" for key in ("step", "miner", "cook")):
        return
    state.update(step="finished", miner="finished", cook="finished")
    state.setdefault("minerDay", rows["main"]["game"]["day"])
    state["clearedGates"] += [gate for gate in _GATES if gate not in state["clearedGates"]]
    view = _story_view(rows, state, world.extra[STORY_ORIGIN_KEY])
    _project_story_pins(rows["main"], state["step"], view)
    refresh_story_quests(rows, state, ())


def offer_story_intro(world):
    origin = world.extra.get(STORY_ORIGIN_KEY)
    game = world._game()
    if origin not in ("ready", "started") or game["day"] != 1 or game["ap"] != game["maxAp"]:
        return
    state = world.extra.setdefault(STORY_KEY, {
        "step": "intro", "raidIds": {}, "clearedGates": [], "receipts": {},
    })
    if state["step"] == "intro":
        _project_story_pins(world.theme["main"], "intro", {"npc": (intro_npc(origin, day=1, step="intro"),)})
        refresh_story_quests(world.theme, state, ())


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
        _project_story_pins(world.theme["main"], None, {})
        refresh_story_quests(world.theme, {"step": _LIAISON_STEP}, ())


def _spawn_story_raid(main, detail, state, wave):
    slot, group_key, path = wave
    if slot not in state["raidIds"]:
        groups = detail["rushEnemyData"]["rushEnemyGroupConfigs"]["BOSS"]
        group = next(row for _, row in groups if row["enemyGroupKey"] == group_key)
        state["raidIds"][slot] = _append_raid(
            main["enemy"]["enemyRush"], group, main["game"]["day"], list(path), slot, 2,
        )
        raid = main["enemy"]["enemyRush"][state["raidIds"][slot]]
        for key, value in quest_mark(state["step"]).items():
            raid[key] = value


def advance_story(snapshot, detail, origin):
    state = snapshot.get(STORY_KEY)
    if not state and origin == "closed" and not any(key.startswith("mainline") for key in snapshot["quest"]["complete"]):
        refresh_story_quests(snapshot, {"step": _LIAISON_STEP}, ())
    if not state or not _story_started(origin, state):
        return
    main = snapshot["main"]
    open_cook_line(state, snapshot["quest"]["complete"])
    raids = main["enemy"]["enemyRush"]
    day = main["game"]["day"]
    for uid in state["raidIds"].values():
        raid = raids.get(uid)
        if (
            raid and day > raid["day"] and len(raid["path"]) > 1
            and any(count for count, _ in raid["enemy"])
        ):
            raid["path"] = raid["path"][1:]
    view = _story_view(snapshot, state, origin)
    _project_story_pins(main, state["step"], view)
    refresh_story_quests(snapshot, state, open_lines(snapshot["quest"]["complete"]))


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
    return _gate_allows_battle(state, node_id, zone, raid_ids)


def _gate_allows_battle(state, node_id, zone, raid_ids):
    step = state["step"]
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


def project_story_gates(theme, main, extra):
    """Keep discovered gates in the save so a later quest can put an event on them."""
    state = extra.get(STORY_KEY)
    if not state or not _story_started(extra.get(STORY_ORIGIN_KEY), state) or theme["status"]["isChallenge"]:
        return
    saved = theme["main"]
    for key in _GATES:
        node = saved["map"]["node"].get(key)
        if not node or node["state"] != 2:
            continue
        pins = saved["event"]["node"].get(key, ())
        raids = [
            uid for uid, row in saved["enemy"]["enemyRush"].items()
            if row["path"][:1] == [key] and any(count for count, _ in row["enemy"])
        ]
        # A gate choice opens the event instead of a battle. Send state again when only the quest changed.
        opened = any(not row.get("state") for row in pins) or _gate_allows_battle(state, key, node["zone"], raids)
        main.setdefault("map", {}).setdefault("node", {}).setdefault(key, {})["state"] = 2 if opened else 0


def bind_story_battle(world, node_id, raid_ids):
    resume_closed_story(world)
    state = _active_story(world)
    if not state:
        return None, ()
    main = world.theme["main"]
    view = _story_view(world.theme, state, world.extra[STORY_ORIGIN_KEY])
    npc_id, phase, npc_instance = None, None, None
    if state["step"] == "act1_gate_clear" and not raid_ids:
        _project_story_pins(main, state["step"], view)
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
    if npc_id == HIDDEN_STATUE[0]:
        runes += HIDDEN_STATUE[1:]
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


def _apply_story_proposal(world, state, proposal):
    if "craft" in proposal:
        for craft in proposal["craft"]:
            add_keepsake(world, craft)
    if "miner" in proposal:
        state["miner"] = proposal["miner"]
        if proposal["miner"] == "finished":
            state["minerDay"] = world._game()["day"]
    if "side" in proposal:
        line, index = proposal["side"]
        state.setdefault("side", {})[line] = index
    if "cook" in proposal:
        state["cook"] = proposal["cook"]
        if "cookDay" in proposal:
            state["cookDay"] = proposal["cookDay"]
    for item, count in proposal.get("material", {}).items():
        add_balance(world.theme["bag"]["material"], item, count)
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
    if "raid" in proposal:
        _spawn_story_raid(world.theme["main"], world.detail, state, proposal["raid"])
    _refresh_story_pins(world, state)


def finish_story_battle(world, attempt, *, won, retreat, entities, talks=()):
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
        "answer": next((choices[-1] for npc, phase, choices, _ in reversed(talks)
                        if choices and (npc, phase) == (binding["npcId"], binding["phase"])), None),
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
    side = (
        miner_battle(state.get("miner"), action, talks) or cook_battle(world.theme, state, action, talks)
        or side_battle(state, action, talks, _visible_nodes(world.theme["main"]), world.theme["quest"]["complete"].copy())
    )
    if proposal:
        _apply_story_proposal(world, state, proposal)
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
            and bound["step"] == state["step"]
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
    proposal = _story_proposal(world, state, {
        "kind": "event", "nodeId": node, "eventId": event, "choiceId": choice,
    })
    if proposal is None:
        return None
    if "error" in proposal:
        return economy_error(proposal["error"])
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
    if any(key in proposal for key in ("step", "miner", "side")):
        state["receipts"][receipt_key] = reply
        _apply_story_proposal(world, state, proposal)
    return reply
