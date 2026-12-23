from .opening_reclamation_v2_economy import pay_costs


_REAR_NODE = "n918E"
_REAR_STAGE = "sandbox_1_33"
_LINE = "sideline_cook"
_OPENING = "npc_tpriest_cook_1"
_SOUP = "craft_17"
# (step, npc, choice that closes the talk, price, gains); the first talk is over with the visit.
_STEPS = (
    ("angry", _OPENING, None, {}, {"craft": ("sandbox_1_craft_10",)}),
    ("rice", "npc_tpriest_cook_2", "1.1", {"food_1": 1}, {}),
    ("tuye", "npc_tuye_cook_3", "2.1", {}, {}),
    ("soup", "npc_tpriest_cook_4", "4.1", {"food_16": 1}, {}),
    ("trader", "npc_trademan_cook_5", "3.1", {}, {}),
    ("raw", "npc_tpriest_cook_6", "6.1", {"food_4": 1}, {}),
    ("eunectes", "npc_tzumama_cook_7", "4.1", {"food_16": 1}, {}),
    ("eunectes_soup", "npc_tzumama_cook_8", "1.1", {}, {"craft": (f"sandbox_1_{_SOUP}",)}),
    ("gift", "npc_tpriest_cook_9", "5.1", {_SOUP: 1}, {"material": {"sandbox_1_condiment": 3}, "complete": (_LINE,)}),
)
_ORDER = [step for step, *_ in _STEPS]
# After these the quest table has a hidden quest: the next person comes on the following day.
_OVERNIGHT = {"rice", "soup", "raw", "eunectes", "eunectes_soup"}
COOK_PINS = {npc: f"{_LINE}_{number}" for number, (_, npc, *_) in enumerate(_STEPS, 1)}


def _open_step(state, day):
    step = state.get("cook")
    if step in _ORDER and day > state.get("cookDay", 0):
        return _STEPS[_ORDER.index(step)]


def open_cook_line(state, completed):
    if "cook" not in state and "mainline2a" in completed:
        state["cook"] = _ORDER[0]


def cook_quests(npcs):
    """Return the quest of the person who waits at the camp's rear."""
    rows = npcs[_REAR_NODE].copy() if _REAR_NODE in npcs else []
    return [COOK_PINS[row["id"]] for row in rows if row["id"] in COOK_PINS]


def add_cook_pins(view, state, visible_nodes, day):
    # Only one story NPC per node can be bound, so this line waits for the main story NPC to leave.
    step = _open_step(state, day)
    if step and _REAR_NODE in visible_nodes and not any(row[0] == _REAR_NODE for row in view.get("npc", ())):
        phase = "BEFORE" if step[1] == _OPENING else "REACT"
        view["npc"] = (*view.get("npc", ()), (_REAR_NODE, step[1], phase))


def cook_battle(theme, state, action, talks):
    day = theme["main"]["game"]["day"]
    step = _open_step(state, day)
    if step is None or not (action["won"] or action["retreat"]):
        return None
    name, npc, closing, price, gains = step
    if (action["nodeId"], action["stageId"], action["npcId"]) != (_REAR_NODE, _REAR_STAGE, npc):
        return None
    if closing and not any(row[0] == npc and closing in row[2] for row in talks):
        return None
    if not pay_costs(theme, price):
        return None
    following = _ORDER.index(name) + 1
    proposal = {**gains, "cook": _ORDER[following] if following < len(_ORDER) else "finished"}
    if name in _OVERNIGHT:
        proposal["cookDay"] = day
    return proposal
