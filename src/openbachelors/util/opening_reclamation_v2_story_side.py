from .opening_reclamation_v2_story_act2 import _entity_defeated


# This talk comes from a statue that the level spawns only with its rune.
HIDDEN_STATUE = ("npc_tpasngr_xbele_1", "sandbox_1_quest_enableboss")
STATUE_NPC = "npc_tpasngr_xbele_2"
# Every line opens with a main quest line. Steps are (node, event, scene, choice, decisions)
# or (node, stage, npc, phase, enemies to defeat, else the talk has to end).
_LINES = {
    "sideline_xbele": ("mainline2a", "sandbox_1_craft_6", (
        ("n6B1D", "questevent_xbele", "scene_xbele_enter", "choice_xbele_1", 1),
        ("n6B1D", "questevent_xbele", "scene_xbele_1", "choice_xbele_2", 0),
        ("n6B1D", "questevent_xbele", "scene_xbele_2", "choice_xbele_3", 0),
        ("n4A25", "sandbox_1_79", HIDDEN_STATUE[0], "AFTER", ()),
        ("n9FD9", "sandbox_1_21", STATUE_NPC, "AFTER", ("enemy_7026_xbele",)),
    )),
    "sideline_clking": ("mainline3a", "sandbox_1_craft_9", (
        ("n4CDF", "sandbox_1_77", "npc_trsrhuntr_clking_1", "REACT", ()),
        ("n12CF", "questevent_clking", "scene_clking_enter", "choice_clking_1", 1),
        ("n12CF", "sandbox_1_20", "npc_trsrhuntr_clking_2", "AFTER", ("enemy_7027_xbbtl", "enemy_7028_xbscp")),
    )),
}


def _is_event(step):
    return step[1].startswith("questevent_")


def open_lines(completed):
    return [line for line, (after, *_) in _LINES.items() if after in completed and line not in completed]


def _open_steps(state, visible_nodes, completed):
    for line in open_lines(completed):
        index = state.get("side", {}).get(line, 0)
        step = _LINES[line][2][index]
        if step[0] in visible_nodes:
            yield line, index, step


def _advance(line, index):
    _, craft, steps = _LINES[line]
    if index + 1 < len(steps):
        return {"side": (line, index + 1)}
    return {"craft": (craft,), "complete": (line,)}


def add_side_pins(view, state, visible_nodes, completed):
    for _, _, step in _open_steps(state, visible_nodes, completed):
        if _is_event(step):
            view["events"] = (*view.get("events", ()), step[:3])
        else:
            view["npc"] = (*view.get("npc", ()), (step[0], *step[2:4]))


def side_event(state, action, visible_nodes, completed):
    for line, index, step in _open_steps(state, visible_nodes, completed):
        if _is_event(step) and (action["nodeId"], action["eventId"], action["choiceId"]) == (*step[:2], step[3]):
            following = _LINES[line][2][index + 1]
            return {**_advance(line, index), "ap": step[4], "finish": following[1] != step[1]}


def side_battle(state, action, talks, visible_nodes, completed):
    if not (action["won"] or action["retreat"]):
        return
    current = action["nodeId"], action["stageId"], action["npcId"], action["phase"]
    for line, index, step in _open_steps(state, visible_nodes, completed):
        if _is_event(step) or current != step[:4]:
            continue
        if step[4]:
            done = all(_entity_defeated(action["entities"], (enemy,)) for enemy in step[4])
        else:
            done = any(finished and (npc, phase) == step[2:4] for npc, phase, _, finished in talks)
        if done:
            return _advance(line, index)
