"""rogue_5 岁的界园志异: 误入奇境, the gate nodes of a floor into 岁兽残识 and their scenes."""
from ..incident_events import option
from ..route import put_scene
from .memory import YAN_MOJI, YAN_SCOPE


GATE_NODE = 1048576  # RoguelikeEventType SPECIAL_ZONE
GATE_NAME = "SPECIAL_ZONE"  # its key of the table's nodeTypeData
TICKET_EFFECT = "sky_candle"  # 焚香点烛: the choice opens a stored ticket
GAZE_EFFECT = "sky_gaze"  # 直面祂: the choice starts 录忆
GAZE = ("all", ("relic", YAN_SCOPE), ("at_most", YAN_MOJI, 0))
BOSS = "portalboss"  # 古今交汇, the gate of 明灭顶


def _gate(number, candle_source=None):
    """The scenes of portalN as the table links them; portal1 takes no stored ticket. PRTS: any shows 凝视仪器."""
    scene, choice = f"scene_ro5_portal{number}", f"choice_ro5_portal{number}"
    candles = f"rogue_5_feature_ap_portal{candle_source or number}"
    ticket = number != 1
    enter, turn_down, back = (3, 5, 6) if ticket else (2, 3, 4)
    hope = 4 if number in (5, 6) else 1  # by the choice's text
    sit = option(f"{choice}_1", ((candles, 1),))
    leave = option(f"{choice}_{turn_down}", (("rogue_5_population", hope),))
    gaze = option(f"{choice}_{back + 1}", gate=GAZE)
    row = {"floors": (), "bespoke": True, "scenes": {
        f"{scene}_enter": (sit, option(f"{choice}_2"), gaze, leave) if ticket else (sit, gaze, leave),
        f"{scene}_1": (option(f"{choice}_{enter}"), option(f"{choice}_{back}")),
        f"{scene}_{4 if ticket else 3}": (option(f"{choice}_{back + 2}"),),
    }, "effects": {f"{choice}_{back + 2}": GAZE_EFFECT}}
    if ticket:
        row["scenes"][f"{scene}_2"] = (option(f"{choice}_4", ((f"{candles}_1", 1),)),)
        row["effects"][f"{choice}_2"] = TICKET_EFFECT
    return row


def _boss_gate():
    """古今交汇, which has no way past it (PRTS)."""
    scene, choice = f"scene_ro5_{BOSS}", f"choice_ro5_{BOSS}"
    return {"floors": (), "bespoke": True, "scenes": {
        f"{scene}_enter": (
            option(f"{choice}_1", (("rogue_5_feature_ap_res6_1", 1),)), option(f"{choice}_2"),
            option(f"{choice}_5", gate=GAZE),
        ),
        f"{scene}_1": (option(f"{choice}_3"),),
        f"{scene}_2": (option(f"{choice}_4", (("rogue_5_feature_ap_res6_2", 1),)),),
        f"{scene}_3": (option(f"{choice}_6"),),
    }, "effects": {f"{choice}_2": TICKET_EFFECT, f"{choice}_6": GAZE_EFFECT}}


# Rows of the hosted scenes; no floor draws them as 不期而遇.
GATE_SCENES = {
    **{f"scene_ro5_portal{number}_enter": _gate(number) for number in range(1, 7)},
    # The copper gate has no feature of its own. Its two choices give the same candles as portal3.
    "scene_ro5_portalcopper_enter": _gate("copper", candle_source=3),
    f"scene_ro5_{BOSS}_enter": _boss_gate(),
}


def zone_behind(choice_id):
    """The zone a TELEPORT choice leads to."""
    return "zone_sky_2" if BOSS in choice_id else "zone_sky_1"


def place_gates(zone, floor, node_index, gates):
    """Put the gates of a short floor in a new last column which its exits now lead to; returns their ids.

    A floor of drawn kinds ends with cells for them already, which only get their scene.
    gates: floor -> (number of its scenes portalN, how many gates).
    """
    nodes = zone["nodes"]
    if drawn := [node for node in nodes.values() if node["type"] == GATE_NODE and "realContent" not in node]:
        for node in drawn:
            put_scene(node, GATE_NODE, f"scene_ro5_portal{gates[floor][0]}_enter")
        return [node["index"] for node in drawn]
    exits = [node for node in nodes.values() if "zone_end" in node]
    portal, count = gates.get(floor, (0, 0))
    if not count or zone["id"] != f"zone_{floor}" or not exits:
        return []
    column = max(node["pos"]["x"] for node in nodes.values()) + 1
    placed = [node_index(column, row) for row in range(count)]
    for row, key in enumerate(placed):
        nodes[key] = {
            "index": key, "pos": {"x": column, "y": row}, "next": [], "type": GATE_NODE,
            "realContent": {"scene": f"scene_ro5_portal{portal}_enter"}, "zone_end": True,
        }
    for node in exits:
        del node["zone_end"]
        node["next"] = [*node["next"], *({"x": column, "y": row} for row in range(count))]
    return placed
