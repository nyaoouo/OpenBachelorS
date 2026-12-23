from . import opening_roguelike_sami_collapse as collapse
from .opening_roguelike_sami_totem import supported_pool
from .opening_roguelike_route import (
    STORY,
    add_route_exit,
    has_route_relic,
    put_route_finale,
    put_scene,
    route_scene,
    theme_module,
)
from .run_random import choices


THEME = "rogue_3"
DEFAULT_ENDING = "ro3_ending_1"
ALTERNATE_ENDING = "ro3_ending_2"
DEFAULT_STAGE = "ro3_b_4"
ALTERNATE_STAGE = "ro3_b_5"
TALENT = "rogue_3_outbuff_5"

SACRIFICE = 1024
MARKET = "scene_ro3_sacrifice1_enter"
MARKET_CHOICE = "choice_ro3_sacrifice1_14"
PREMONITION = "scene_ro3_story2_enter"
SEARCH = "choice_ro3_story2_1"
HELMET = "rogue_3_relic_boss_1"
WINTER = "scene_ro3_story1_enter"
ALT_CHOICE = "choice_ro3_story1_2"
SIGILS = ("rogue_3_totem_boss2_a", "rogue_3_totem_boss2_b")
COLLAPSE = "rogue_3_chaos"
ABYSS_TALENT = "rogue_3_outbuff_7"
ABYSS_ROADNET = "rogue_3_relic_boss_2b"
ABYSS_FLOWER = "rogue_3_relic_boss_2"
ABYSS_CAPTIVE = "scene_ro3_story3_enter"
ETERNITY_SCENES = {
    "scene_ro3_ex1_enter", "scene_ro3_ex1_1", "scene_ro3_ex1_2",
    "scene_ro3_ex2_enter", "scene_ro3_ex2_1", "scene_ro3_ex2_2", "scene_ro3_ex2_3",
}

SCENES = {
    MARKET: (MARKET_CHOICE, "choice_ro3_sacrifice1_5"),
    "scene_ro3_sacrifice1_5": ("choice_leave",),
    "scene_ro3_sacrifice1_6": ("choice_leave",),
    PREMONITION: (SEARCH, "choice_leave"),
    "scene_ro3_story2_1": ("choice_leave",),
    WINTER: ("choice_ro3_story1_1", ALT_CHOICE),
    "scene_ro3_story1_1": ("choice_leave",),
    "scene_ro3_story1_2": ("choice_leave",),
}
REWARDS = {
    MARKET_CHOICE: tuple((item, 1) for item in SIGILS),
    SEARCH: ((HELMET, 1),),
    ALT_CHOICE: (("rogue_3_feature_ending_2", 1),),
}


def shape_floor(zone, floor, node_index, boss_type, available):
    if floor == 2 and available:
        put_scene(zone["nodes"][node_index(2, 0)], SACRIFICE, MARKET)
    elif floor == 5:
        put_route_finale(zone, node_index, boss_type, WINTER, DEFAULT_STAGE)


def add_abyss_scout(zone, node_index, scene_id):
    nodes = zone["nodes"]
    source = nodes[node_index(2, 0)]
    position = {"x": 3, "y": 1}
    index = node_index(3, 1)
    scout = {"index": index, "pos": position, "next": []}
    put_scene(scout, STORY, scene_id)
    nodes[index] = scout
    add_route_exit(zone, node_index, scout, source["next"][0])
    source["next"].append(position)


def add_eternity_change(zone, node_index, plan):
    nodes = zone["nodes"]
    source = nodes[node_index(2, 0)]
    position = plan["pos"]
    index = node_index(position["x"], position["y"])
    node = {"index": index, "pos": position, "next": []}
    put_scene(node, STORY, plan["scene"])
    nodes[index] = node
    add_route_exit(zone, node_index, node, plan["next"][0])
    source["next"].append(position)


def abyss_scene(scene_id, choices):
    rewards = {
        "choice_ro3_scout_3": ((ABYSS_ROADNET, 1),),
        "choice_ro3_story3_1": ((ABYSS_FLOWER, 1),),
    }
    return route_scene(
        THEME, scene_id, choices, rewards,
        blocked=next((choice for choice, allowed in choices.items() if not allowed), None),
        costs={"choice_ro3_story3_1": ((COLLAPSE, 3),)},
    )


def scene(current, scene_id):
    blocked = ALT_CHOICE if not has_route_relic(current, HELMET) else None
    return route_scene(
        THEME, scene_id, SCENES[scene_id], REWARDS, blocked,
        costs={MARKET_CHOICE: ((COLLAPSE, 4),)},
    )


def initialize(current):
    module = current["module"]
    if "totem" not in module:
        module["totem"] = {"totemPiece": [], "predictTotemId": None}
    if "chaos" not in module:
        module["chaos"] = collapse.initial_chaos()


def totem_definitions():
    return theme_module(THEME, "totemBuff")["totemBuffDatas"]


def squad_effects(theme, band, effect):
    relics = theme["relics"]
    if band in relics:
        for _, buff in relics[band]["buffs"]:
            if buff["key"] == effect:
                yield {field["key"]: field for _, field in buff["blackboard"]}


def add_vision(current, count):
    module = current["module"]
    maximum = theme_module(THEME, "vision")["moduleConsts"]["maxVision"]
    current_value = module["vision"]["value"] if "vision" in module else 0
    value = min(maximum, current_value + count)
    module["vision"] = {"value": value, "isMax": value == maximum}


def grant_squad_start(theme, current, band, timestamp, hosted=True):
    initialize(current)
    add_vision(current, 0)
    totem_count = 0
    for fields in squad_effects(theme, band, "immediate_reward"):
        resource = fields["id"]["valueStr"]
        count = int(fields["count"]["value"])
        if resource == "rogue_3_vision":
            add_vision(current, count)
        elif resource == "pool_all_totem":
            totem_count += count
    if totem_count:
        pool = supported_pool(theme, totem_definitions(), hosted)
        for item_id in choices(pool, k=totem_count):
            add_sigil(current, item_id, timestamp)


def grant_squad_floor(theme, current, band, zone_id):
    for fields in squad_effects(theme, band, "zone_into_reward"):
        if fields["id"]["valueStr"] == "rogue_3_vision" and fields["zone"]["valueStr"] == zone_id:
            add_vision(current, int(fields["count"]["value"]))


def squad_collapse_delta(theme, band, perfect):
    effect, sign = ("gain_on_perfect", -1) if perfect else ("cost_on_imperfect", 1)
    return sum(
        sign * int(fields["count"]["value"])
        for fields in squad_effects(theme, band, effect)
        if fields["id"]["valueStr"] == "rogue_3_chaos_purify"
    )


def add_collapse(current, count):
    chaos = current["module"]["chaos"]
    result = collapse.change_collapse(collapse.read_chaos(chaos), count, rule=collapse.rule_name(current["game"]))
    collapse.store_collapse(chaos, result)
    return result["deltaChaos"]["dValue"]


def add_sigil(current, item, timestamp):
    module = current["module"]["totem"]
    pieces = module["totemPiece"].copy()
    inst = f"totem_{len(pieces) + 1}"
    pieces.append({"id": item, "index": inst, "used": False, "affix": None, "ts": timestamp})
    module["totemPiece"] = pieces
    return inst


def valid_target(source, target, node_type):
    location = theme_module(THEME, "totemBuff")["totemBuffDatas"][SIGILS[0]]
    distance = target["pos"]["x"] - source["pos"]["x"]
    return (
        target["pos"].copy() in source["next"].copy()
        and location["distanceMin"] <= distance <= location["distanceMax"]
        and node_type in location["linkedNodeTypeData"]["effectiveNodeTypes"].copy()
    )
