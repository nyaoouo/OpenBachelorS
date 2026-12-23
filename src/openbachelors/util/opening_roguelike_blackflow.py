import random

from .opening_roguelike_blackflow_expedition import EXPEDITION_CHOICE
from .opening_roguelike_blackflow_incidents import INCIDENT_SCENES, INCIDENT_TRADES, LIFE, incident_price
from .opening_roguelike_blackflow_quiet_corner import QUIET_REWARDS, QUIET_SCENES
from .opening_roguelike_blackflow_sun import (
    BLUEPRINT_CHOICE, BLUEPRINT_RELIC, BUTTON_SCENE, ISLAND_BUTTON, ISLAND_RING, RESCUE_CHOICE, RESCUE_RELIC, SUN_SCENES,
)
from .opening_roguelike_blackflow_tuning import GODDESS_RELIC, TUNING_SCENES, VILLAGE_CHOICE


BLACKFLOW_RULES = "blackflowRules"
BLACKFLOW_SILVER_SEAL = "rogue_6_relic_legacy_133"
BLACKFLOW_SILVER_SEAL_UNLOCKED = "silverSealUnlocked"
BLACKFLOW_EXPEDITION = "blackflowExpedition"
BLACKFLOW_SCOUT = "scene_ro6_scout_enter"
BLACKFLOW_SCOUT_REST = "choice_ro6_scout_2"
BLACKFLOW_SCOUT_CLOSE = "choice_ro6_scout_4"
BLACKFLOW_SCOUT_CHOICES = {
    BLACKFLOW_SCOUT: (BLACKFLOW_SCOUT_REST, EXPEDITION_CHOICE, "choice_leave"),
    "scene_ro6_scout_1": ("choice_leave",),
    "scene_ro6_scout_3": (BLACKFLOW_SCOUT_CLOSE,),
}
BLACKFLOW_STEPS = {1: 5, 2: 6, 3: 7, 4: 8, 5: 8}
BLACKFLOW_LIGHT = 67108864
_INCIDENT = 32
BLACKFLOW_STORY = 32768
BLACKFLOW_STORY_HIDDEN = 65536
BLACKFLOW_TRUTH_MARK = "rogue_6_bubble_03"
BLACKFLOW_ALPHA = "rogue_6_relic_final_1"
BLACKFLOW_BETA = "rogue_6_relic_final_2"
BLACKFLOW_DEFAULT_ENDING = "ro6_ending_1"
BLACKFLOW_ALT_ENDING = "ro6_ending_2"
BLACKFLOW_DEFAULT_STAGE = "ro6_b_4"
BLACKFLOW_ALT_STAGE = "ro6_b_5"
BLACKFLOW_SCENE = "scene_ro6_end2_enter"
BLACKFLOW_ALT_CHOICE = "choice_ro6_end2_3"
# With 祭日之契 the same boss is met in a harder battle.
BLACKFLOW_HARD_STAGE = "ro6_b_5_b"
BLACKFLOW_HARD_OFFER, BLACKFLOW_HARD_CHOICE = "choice_ro6_end2_5", "choice_ro6_end2_6"

SUN_FINAL_SCENES = {
    "scene_ro6_final1_enter", "scene_ro6_final1_1", "scene_ro6_final1_4", "scene_ro6_final1_6",
}
SUN_BUTTON_SCENES = {"scene_ro6_end4_enter", "scene_ro6_end4_1", "scene_ro6_end4_2"}
SUN_PRAYER_CHOICES = {"choice_ro6_final1_8", "choice_ro6_final1_10"}

BLACKFLOW_SCENES = {
    "scene_ro6_normal1_enter": ("choice_ro6_normal1_1", "choice_ro6_normal1_2", "choice_ro6_normal1_3"),
    "scene_ro6_normal1_1": ("choice_leave",),
    "scene_ro6_normal1_2": ("choice_leave",),
    "scene_ro6_normal1_3": ("choice_leave",),
    "scene_ro6_normal3_enter": ("choice_ro6_normal3_1", "choice_ro6_normal3_2", "choice_ro6_normal3_3"),
    "scene_ro6_normal3_1": ("choice_leave",),
    "scene_ro6_normal3_2": ("choice_leave",),
    "scene_ro6_normal3_3": ("choice_leave",),
    "scene_ro6_bomb1_enter": ("choice_ro6_bomb1_1", "choice_ro6_bomb1_2", "choice_ro6_bomb1_3"),
    "scene_ro6_bomb1_1": ("choice_leave",),
    "scene_ro6_bomb1_2": ("choice_leave",),
    "scene_ro6_bomb1_3": ("choice_leave",),
    "scene_ro6_end1_enter": ("choice_ro6_end1_1", "choice_ro6_end1_2", "choice_leave"),
    "scene_ro6_end1_1": ("choice_leave",),
    "scene_ro6_end1_2": ("choice_leave",),
    BLACKFLOW_SCENE: ("choice_ro6_end2_1", "choice_ro6_end2_2"),
    "scene_ro6_end2_1": ("choice_leave",),
    "scene_ro6_end2_2": (BLACKFLOW_ALT_CHOICE, BLACKFLOW_HARD_OFFER),
    "scene_ro6_end2_3": (BLACKFLOW_HARD_CHOICE,),
    **BLACKFLOW_SCOUT_CHOICES,
    **TUNING_SCENES,
    **SUN_SCENES,
    **QUIET_SCENES,
    **INCIDENT_SCENES,
}
BLACKFLOW_CHOICES = {choice for choices in BLACKFLOW_SCENES.values() for choice in choices}


def blackflow_route_unlocked(record):
    return record.get("endingCnt", {}).get("NORMAL", {}).get(BLACKFLOW_DEFAULT_ENDING, 0) > 0


def has_blackflow_beta(inventory):
    return any(item["id"] == BLACKFLOW_BETA for _, item in inventory["relic"])


def _node_items(zone):
    nodes = zone["nodes"]
    return nodes.items() if isinstance(nodes, dict) else nodes


def _truth_node(zone):
    for _, node in _node_items(zone):
        if node["type"] == BLACKFLOW_STORY_HIDDEN and node["realContent"]["scene"] == BLACKFLOW_SCENE:
            return node


def blackflow_truth_marked(zone):
    node = _truth_node(zone)
    return node is not None and "attach" in node and BLACKFLOW_TRUTH_MARK in node["attach"].copy()


def mark_blackflow_truth(zone):
    node = _truth_node(zone)
    if node is None:
        return None
    marks = node["attach"].copy() if "attach" in node else []
    if BLACKFLOW_TRUTH_MARK not in marks:
        node["attach"] = [*marks, BLACKFLOW_TRUTH_MARK]
    return node["index"]


def _place_incident(nodes, node_index, row, scene):
    pos = {"x": 1, "y": row}
    key = node_index(1, row)
    nodes[key] = {
        "index": key, "pos": pos, "next": [nodes[node_index(2, 0)]["pos"]], "type": _INCIDENT,
        "realContent": {"scene": scene},
    }
    nodes[node_index(0, 0)]["next"].append(pos)
    return nodes[key]


def add_blackflow_extras(zone, floor, node_index, *, seed, house_seen=False, weather=False, light=False):
    if floor not in (2, 3, 4, 5):
        return
    nodes = zone["nodes"]
    # Leave one free second-column row for the employ node and (1, 3) for the informant.
    if light and node_index(2, 3) not in nodes:
        key = node_index(2, 3)
        position = {"x": 2, "y": 3}
        nodes[key] = {
            "index": key, "pos": position, "next": [nodes[node_index(3, 0)]["pos"]],
            "type": BLACKFLOW_LIGHT,
        }
        nodes[node_index(1, 0)]["next"].append(position)
    if not weather:
        return
    row = next((y for y in (1, 2) if node_index(1, y) not in nodes), None)
    if row is None:
        return
    if floor == 2:
        _place_incident(nodes, node_index, row, "scene_ro6_normal1_enter")
    elif house_seen and floor == random.Random(f"{seed}:red-moss").choice((3, 4)):
        _place_incident(nodes, node_index, row, "scene_ro6_normal3_enter")


def blackflow_light_nodes(zone, *, grade, split, visited):
    light = next((node["pos"] for _, node in _node_items(zone) if node["type"] == BLACKFLOW_LIGHT), None)
    if light is None:
        return []
    # The r-1, r-3 and r-5 diamonds include the center and 4, 12 or 24 surrounding cells.
    radius = 1 + int(grade >= 3 and split) + int(visited)
    return [
        key for key, node in _node_items(zone)
        if abs(node["pos"]["x"] - light["x"]) + abs(node["pos"]["y"] - light["y"]) <= radius
    ]


def _place_sandboxes(zone, node_index, seed, *, marked):
    nodes = zone["nodes"]
    passage = nodes[node_index(3, 0)]
    boss = nodes[node_index(4, 0)]
    truth = random.Random(f"{seed}:sandboxes").choice((1, 2, 3))
    places = [{"x": 5, "y": y} for y in (1, 2, 3)]
    for pos in places:
        key = node_index(pos["x"], pos["y"])
        real = pos["y"] == truth
        nodes[key] = {
            "index": key, "pos": pos, "type": BLACKFLOW_STORY_HIDDEN if real else BLACKFLOW_STORY,
            "realContent": {"scene": BLACKFLOW_SCENE if real else "scene_ro6_end1_enter"},
            "next": [boss["pos"], *(other for other in places if pos != other)],
        }
    passage["next"].extend(places)
    if marked:
        mark_blackflow_truth(zone)


def prepare_blackflow_floor(zone, floor, has_beta, node_index, *, rules, seed=0, has_alpha=False):
    if not rules.get("betaUnlocked"):
        return
    if floor == 5 and (has_alpha or has_beta):
        _place_sandboxes(zone, node_index, seed, marked=has_alpha and has_beta)
    elif not has_alpha and floor == random.Random(f"{seed}:informant").choice((2, 3, 4)):
        informant = _place_incident(zone["nodes"], node_index, 3, "scene_ro6_bomb1_enter")
        informant["attach"] = ["rogue_6_bubble_02"]


def add_blackflow_sun_exit(zone):
    exit_node = next(node for node in zone["nodes"].values() if node.get("zone_end"))
    exit_node["type"] = BLACKFLOW_STORY
    exit_node["realContent"] = {"scene": "scene_ro6_final1_enter"}


def add_blackflow_sun_island(zone, plan, node_index, battle_type, empty_type):
    nodes = zone["nodes"]
    for place, (x, y) in enumerate(ISLAND_RING):
        around = (ISLAND_RING[place - 1], ISLAND_RING[(place + 1) % len(ISLAND_RING)])
        node = {
            "index": node_index(x, y), "pos": {"x": x, "y": y}, "next": [{"x": a, "y": b} for a, b in around],
            "type": empty_type,
        }
        if (x, y) in plan["battles"]:
            node.update(type=battle_type, stage=plan["battles"][x, y])
        elif (x, y) == ISLAND_BUTTON:
            node.update(type=BLACKFLOW_STORY, realContent={"scene": BUTTON_SCENE})
        nodes[node["index"]] = node
    if plan["bossStageId"] is not None:
        nodes[node_index(4, 0)]["stage"] = plan["bossStageId"]


def add_blackflow_scout(zone, node_index):
    nodes = zone["nodes"]
    origin = nodes[node_index(0, 0)]
    position = {"x": 0, "y": 1}
    index = node_index(position["x"], position["y"])
    nodes[index] = {
        "index": index, "pos": position, "next": origin["next"].copy(), "type": BLACKFLOW_STORY,
        "realContent": {"scene": BLACKFLOW_SCOUT},
    }
    origin["next"].append(position)


def client_choice_preview(pending):
    """Stored reward previews use the client's reward type ITEM, which its parser needs; costs keep the item-table type."""
    for additional in pending["content"]["scene"]["choiceAdditional"].values():
        additional["rewards"] = [{**row, "type": "ITEM"} for row in additional["rewards"]]
    return pending


def blackflow_choice_pending(scene_id, *, marked=False, disabled=(), hidden=(), prop=None):
    choices = [choice for choice in BLACKFLOW_SCENES[scene_id] if choice not in hidden]
    additional = {choice: {"costs": [], "rewards": []} for choice in choices}
    locked = set(disabled)
    if scene_id == "scene_ro6_normal1_enter":
        for choice, item, count, kind in (
            ("choice_ro6_normal1_1", "rogue_6_hp", 2, "HP"),
            ("choice_ro6_normal1_2", "rogue_6_gold", 8, "GOLD"),
        ):
            additional[choice]["costs"] = [{"id": item, "type": kind, "count": count}]
            additional[choice]["rewards"] = [{"id": "rogue_6_scrap_G_12", "count": 1}]
    if scene_id == "scene_ro6_normal3_enter":
        additional["choice_ro6_normal3_1"]["rewards"] = [{"id": "rogue_6_gold", "count": 30}]
        additional["choice_ro6_normal3_2"]["costs"] = [{"id": "rogue_6_scrap_G_01", "type": "SCRAP", "count": 1}]
    if "choice_ro6_bomb1_1" in additional:
        additional["choice_ro6_bomb1_1"]["rewards"] = [{"id": BLACKFLOW_ALPHA, "count": 1}]
    if "choice_ro6_end1_1" in additional:
        additional["choice_ro6_end1_1"]["costs"] = [{"id": "rogue_6_gold", "type": "GOLD", "count": 50}]
        if marked:
            locked.add("choice_ro6_end1_1")
    for choice, relic in ((RESCUE_CHOICE, RESCUE_RELIC), (BLUEPRINT_CHOICE, BLUEPRINT_RELIC)):
        if choice in additional:
            additional[choice]["rewards"] = [{"id": relic, "count": 1}]
    if VILLAGE_CHOICE in additional:
        additional[VILLAGE_CHOICE]["rewards"] = [{"id": GODDESS_RELIC, "count": 1}]
    for choice, (item, count) in QUIET_REWARDS.items():
        if choice in additional:
            additional[choice]["rewards"] = [{"id": item, "count": count}]
    for choice in INCIDENT_TRADES.keys() & additional.keys():
        price, goods = incident_price(choice, prop), INCIDENT_TRADES[choice][1]
        if price is not None and price[1]:
            item, count = price
            additional[choice]["costs"] = [{"id": item, "type": "HP" if item == LIFE else "GOLD", "count": count}]
        # The pools have no item id of their own.
        additional[choice]["rewards"] = [
            {"id": item, "count": count} for item, count in goods if item.startswith("rogue_6_")
        ]
    if BLACKFLOW_SCOUT_REST in additional:
        additional[BLACKFLOW_SCOUT_REST]["rewards"] = [{"id": "rogue_6_population", "count": 2}]
    return client_choice_preview({
        "index": "e_7",
        "type": "SCENE",
        "content": {"scene": {
            "id": scene_id,
            "choices": {choice: int(choice not in locked) for choice in choices},
            "choiceAdditional": additional,
        }},
    })
