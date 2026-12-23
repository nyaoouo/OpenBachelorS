from .opening_reclamation_v2_story_cook import COOK_PINS, cook_quests


# The quest that the client tracks during every story step.
_STEP_QUESTS = {
    "intro": "mainline1_1",
    "act1_liaison": "mainline1_2_a",
    "act1_ambush": "mainline1_3",
    "act1_logging": "mainline1_4",
    **dict.fromkeys((
        "act1_gate_choice", "act1_gate_paid_exit", "act1_gate_raid", "act1_gate_clear", "act1_millstone",
    ), "mainline1_5"),
    "act1_return": "mainline1_6",
    "act1_kodo": "mainline1_7",
    "act2_gift": "mainline2_1",
    "act2_gate_clear": "mainline2_2",
    "act2_priest": "mainline2_2",
    "act2_notes": "mainline2_3",
    "act2_tegmaus": "mainline2_4",
    "act2_chest": "mainline2_5",
    "act2_return": "mainline2_6",
    "act2_pilot": "mainline2_7",
    "act3_join_disk": "mainline3_1",
    "act3_liaison": "mainline3_2",
    "act3_gate_clear": "mainline3_3",
    "act3_circus": "mainline3_4",
    "act3_performer": "mainline3_4",
    "act3_witness": "mainline3_5",
    "act3_twin": "mainline3_6",
    "act3_return": "mainline3_7",
    "act3_ghking": "mainline3_8",
}
_MINER_QUESTS = {"event": "sideline_miner_1", "battle": "sideline_miner_2"}
_SIDE_QUESTS = {
    "sideline_xbele": (*("sideline_xbele_1",) * 3, "sideline_xbele_2", "sideline_xbele_3"),
    "sideline_clking": ("sideline_clking_1", "sideline_clking_2", "sideline_clking_3"),
}
_STORY_QUESTS = {
    *_STEP_QUESTS.values(), *_MINER_QUESTS.values(), *(quest for quests in _SIDE_QUESTS.values() for quest in quests),
    *COOK_PINS.values(),
}
_PINS = {
    "npc_tfalco1_main1_4": "mainline1_4",
    "questevent_miner": "sideline_miner_1", "npc_tfalco1_miner_1": "sideline_miner_2",
    "questevent_xbele": "sideline_xbele_1", "npc_tpasngr_xbele_1": "sideline_xbele_2",
    "npc_tpasngr_xbele_2": "sideline_xbele_3", "npc_trsrhuntr_clking_1": "sideline_clking_1",
    "questevent_clking": "sideline_clking_2", "npc_trsrhuntr_clking_2": "sideline_clking_3",
    **COOK_PINS,
}
_SOURCE_QUEST = 1
_MAIN_BADGE, _SIDE_BADGE = 3, 1


def quest_mark(step, pin=None):
    """Link a pin, or the raid of a step, to its quest; the map then shows the quest badge."""
    current = _STEP_QUESTS.get(step)
    quest = _PINS.get(pin)
    if pin is None or "_main" in pin or "_gate1" in pin:
        quest = quest or current
    if not quest:
        return {}
    # A talk that outlives its main quest leads only to a side story.
    badge = _MAIN_BADGE if quest.startswith("mainline") and quest == current else _SIDE_BADGE
    return {"badge": badge, "src": {"type": _SOURCE_QUEST, "id": quest}}


def is_quest_pin(row):
    return (row.get("src") or {}).get("id") in _STORY_QUESTS


def hide_story_quests(snapshot):
    """Take the story out of a world that cannot continue it."""
    quest = snapshot["quest"]
    quest["pending"] = [
        row for row in quest["pending"] if row["id"] not in _STORY_QUESTS and not row["id"].startswith(("bonus_", "gacha_"))
    ]
    for group in ("npc", "event"):
        nodes = snapshot["main"][group]["node"]
        for node, rows in nodes.items():
            nodes[node] = [row for row in rows if not is_quest_pin(row)]


def refresh_story_quests(theme, state, open_lines):
    """List the current quest of every open story line for the client's tracker."""
    wanted = [_STEP_QUESTS.get(state["step"]), _MINER_QUESTS.get(state.get("miner"))]
    wanted += [_SIDE_QUESTS[line][state.get("side", {}).get(line, 0)] for line in open_lines]
    wanted += cook_quests(theme["main"]["npc"]["node"])
    quest = theme["quest"]
    pending = quest["pending"].copy()
    # The chest of 岛中蟹穴 is the only target with a counter.
    current = [row for row in pending if row["id"] not in _STORY_QUESTS] + [
        {"id": key, "state": False, "progress": [["0", "1"]] if key == "mainline2_5" else []} for key in wanted if key
    ]
    if current != pending:
        quest["pending"] = current
