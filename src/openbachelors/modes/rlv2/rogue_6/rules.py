from .expedition import BLACKFLOW_SCOUT, ERRAND_CHOICE, EXPEDITION_CHOICE
from .incidents import INCIDENT_SCENES, INCIDENT_TRADES, incident_price
from .surprise import QUIET_REWARDS, QUIET_SCENES
from .ending_4 import (
    BLUEPRINT_CHOICE, BLUEPRINT_RELIC, RESCUE_CHOICE, RESCUE_RELIC, SUN_SCENES,
)
from .ending_3 import GODDESS_RELIC, TUNING_SCENES, VILLAGE_CHOICE
from ..game import roguelike_theme
from ..scene import UNPICTURED_TYPES


BLACKFLOW_RULES = "blackflowRules"
BLACKFLOW_SILVER_SEAL = "rogue_6_relic_legacy_133"
BLACKFLOW_SILVER_SEAL_UNLOCKED = "silverSealUnlocked"
BLACKFLOW_EXPEDITION = "blackflowExpedition"
BLACKFLOW_SCOUT_REST = "choice_ro6_scout_2"
BLACKFLOW_SCOUT_CLOSE = "choice_ro6_scout_4"
BLACKFLOW_SCOUT_CHOICES = {
    BLACKFLOW_SCOUT: (ERRAND_CHOICE, EXPEDITION_CHOICE, BLACKFLOW_SCOUT_REST, "choice_leave"),
    "scene_ro6_scout_1": ("choice_leave",),
    "scene_ro6_scout_2": ("choice_leave",),
    "scene_ro6_scout_3": (BLACKFLOW_SCOUT_CLOSE,),
}
BLACKFLOW_STEPS = {1: 5, 2: 6, 3: 7, 4: 8, 5: 8}
# The side floor of 误入奇境 has the zone index of this base plus its entrance floor, plus 3004 on the second floor IV.
BLACKFLOW_PORTAL, PORTAL_ZONE_BASE = "blackflowPortal", 2000
# The second floor IV of 追忆.
BLACKFLOW_MEMORY, MEMORY_ZONE = "blackflowMemory", {"index": 3004, "id": "zone_4_1", "side": PORTAL_ZONE_BASE + 3004}
BLACKFLOW_LIGHT = 67108864
BLACKFLOW_DOOR = 4194304
BLACKFLOW_FINAL = 8388608
BLACKFLOW_EVACUATE = 16777216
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
    "scene_ro6_sala1_enter": ("choice_ro6_sala1_1", "choice_ro6_sala1_2"),
    "scene_ro6_sala1_1": ("choice_ro6_sala1_3",),
    "scene_ro6_sala1_2": ("choice_leave",),
    "scene_ro6_sala2_enter": ("choice_ro6_sala2_1", "choice_ro6_sala2_2"),
    "scene_ro6_sala2_1": ("choice_ro6_sala2_3",),
    "scene_ro6_sala2_2": ("choice_leave",),
    **BLACKFLOW_SCOUT_CHOICES,
    **TUNING_SCENES,
    **SUN_SCENES,
    **QUIET_SCENES,
    **INCIDENT_SCENES,
}
BLACKFLOW_CHOICES = {choice for choices in BLACKFLOW_SCENES.values() for choice in choices}


def route_unlocked(record):
    return record.get("endingCnt", {}).get("NORMAL", {}).get(BLACKFLOW_DEFAULT_ENDING, 0) > 0


def has_beta_relic(inventory):
    return any(item["id"] == BLACKFLOW_BETA for _, item in inventory["relic"])


def _node_items(zone):
    nodes = zone["nodes"]
    return nodes.items() if isinstance(nodes, dict) else nodes


def _truth_node(zone):
    for _, node in _node_items(zone):
        if node["type"] == BLACKFLOW_STORY_HIDDEN and node["realContent"]["scene"] == BLACKFLOW_SCENE:
            return node


def truth_marked(zone):
    node = _truth_node(zone)
    return node is not None and "attach" in node and BLACKFLOW_TRUTH_MARK in node["attach"].copy()


def mark_truth(zone):
    node = _truth_node(zone)
    if node is None:
        return None
    marks = node["attach"].copy() if "attach" in node else []
    if BLACKFLOW_TRUTH_MARK not in marks:
        node["attach"] = [*marks, BLACKFLOW_TRUTH_MARK]
    return node["index"]


def light_nodes(zone, *, split, visited):
    light = next((node["pos"] for _, node in _node_items(zone) if node["type"] == BLACKFLOW_LIGHT), None)
    if light is None:
        return []
    # The r-1, r-3 and r-5 diamonds include the center and 4, 12 or 24 surrounding cells.
    radius = 1 + int(split) + int(visited)
    return [
        key for key, node in _node_items(zone)
        if abs(node["pos"]["x"] - light["x"]) + abs(node["pos"]["y"] - light["y"]) <= radius
    ]


def client_choice_preview(pending):
    """Stored reward previews use the client's reward type ITEM, which its parser needs; costs keep the item-table type."""
    items = roguelike_theme("rogue_6")["items"]
    for additional in pending["content"]["scene"]["choiceAdditional"].values():
        additional["costs"] = [cost for cost in additional["costs"] if cost["type"] not in UNPICTURED_TYPES]
        additional["rewards"] = [
            {**row, "type": "ITEM"} for row in additional["rewards"]
            if items[row["id"]]["type"] not in UNPICTURED_TYPES
        ]
    return pending


def pending_choice_scene(scene_id, *, marked=False, disabled=(), hidden=(), prop=None):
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
    items = roguelike_theme("rogue_6")["items"]
    for choice in INCIDENT_TRADES.keys() & additional.keys():
        price, goods = incident_price(choice, prop), INCIDENT_TRADES[choice][1]
        if price is not None and price[1]:
            item, count = price
            if item in items:
                additional[choice]["costs"] = [{"id": item, "type": items[item]["type"], "count": count}]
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
