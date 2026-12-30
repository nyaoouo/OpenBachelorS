from random import Random

from ....const.filepath import ROGUELIKE_TOPIC_TABLE
from ....util.const_json_loader import const_json_loader
from ...run_economy import economy
from . import chaos as collapse
from .totem_buff import supported_pool
from ..route import (
    MAX_ROWS,
    STORY,
    add_route_exit,
    column_cells,
    end_column,
    has_route_relic,
    put_route_finale,
    put_scene,
    route_scene,
    side_source,
    theme_module,
)
from ....util.run_random import choices
from ..game import roguelike_pending, roguelike_theme
from ..relics import relic_fields, sync_relic_layers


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
COLLAPSE, HOPE, SHIELD = "rogue_3_chaos", "rogue_3_population", "rogue_3_shield"
REST_SCENE, WISH_SCENE = "scene_ro3_rest1_enter", "scene_ro3_chest_enter"
VISION_UNCAPPED = "vision_limitation_up"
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
    PREMONITION: (SEARCH, "choice_ro3_story2_2"),
    "scene_ro3_story2_1": ("choice_leave",),
    "scene_ro3_story2_2": ("choice_leave",),
    WINTER: ("choice_ro3_story1_1", ALT_CHOICE),
    "scene_ro3_story1_1": ("choice_leave",),
    "scene_ro3_story1_2": ("choice_leave",),
}
REWARDS = {
    MARKET_CHOICE: tuple((item, 1) for item in SIGILS),
    SEARCH: ((HELMET, 1),),
    "choice_ro3_story2_2": (("rogue_3_hp", 3),),
    ALT_CHOICE: (("rogue_3_feature_ending_2", 1),),
}


def shape_floor(zone, floor, node_index, boss_type, available):
    if floor == 2 and available:
        put_scene(side_source(zone["nodes"], boss_type), SACRIFICE, MARKET)
    elif floor == 5:
        put_route_finale(
            zone, node_index, boss_type, WINTER, DEFAULT_STAGE, end_column(zone["nodes"], boss_type),
        )


def add_side_story(zone, node_index, boss_type, scene_id):
    """Put a story of a route beside the end of a floor; it leads into a copy of that end."""
    nodes = zone["nodes"]
    source, column = side_source(nodes, boss_type), end_column(nodes, boss_type)
    end = column_cells(nodes, column)[0]
    position = {"x": column, "y": next(y for y in range(MAX_ROWS) if node_index(column, y) not in nodes)}
    index = node_index(position["x"], position["y"])
    node = {"index": index, "pos": position, "next": []}
    put_scene(node, STORY, scene_id)
    nodes[index] = node
    add_route_exit(zone, node_index, node, end["pos"])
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


def sigils_found(current):
    """Whether 伤痕 or 空无 came into this run, spent or not."""
    module = current["module"]
    pieces = module["totem"]["totemPiece"].copy() if "totem" in module else ()
    return any(piece["id"] in SIGILS for piece in pieces)


def scene(current, scene_id):
    blocked = ALT_CHOICE if not has_route_relic(current, HELMET) else None
    choices = [choice for choice in SCENES[scene_id] if choice != MARKET_CHOICE or not sigils_found(current)]
    if scene_id == PREMONITION and (pending := roguelike_pending(current, "SCENE")):
        # Older saves offered leave instead of 拿取资源 on this page.
        saved = pending["content"]["scene"]
        if saved["id"] == scene_id and "choice_leave" in saved["choices"]:
            choices = (SEARCH, "choice_leave")
    return route_scene(
        THEME, scene_id, choices, REWARDS, blocked,
        costs={MARKET_CHOICE: ((COLLAPSE, 4),)},
    )


def initialize(current):
    module = current["module"]
    if "totem" not in module:
        module["totem"] = {"totemPiece": [], "predictTotemId": None}
    if "chaos" not in module:
        module["chaos"] = collapse.initial_chaos(collapse.rule_name(current["game"]))


def totem_definitions():
    return theme_module(THEME, "totemBuff")["totemBuffDatas"]


def squad_effects(theme, band, effect):
    relics = theme["relics"]
    if band in relics:
        for _, buff in relics[band]["buffs"]:
            if buff["key"] == effect:
                yield {field["key"]: field for _, field in buff["blackboard"]}


def max_vision():
    return theme_module(THEME, "vision")["moduleConsts"]["maxVision"]


def add_vision(current, count):
    """Change the index; it rises past its maximum only while a held relic lifts that."""
    module, theme = current["module"], roguelike_theme(THEME)
    before = module["vision"]["value"] if "vision" in module else 0
    value = before + count
    if next(relic_fields(theme, current["inventory"], VISION_UNCAPPED), None) is None:
        value = min(max(before, max_vision()), value)
    module["vision"] = {"value": value, "isMax": value >= max_vision()}
    sync_relic_layers(theme, current)


def grant_squad_start(run, theme, current, band, timestamp, hosted=True):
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
            add_sigil(run, current, item_id, timestamp)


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


def _draw_affix(run, current, index, item_id):
    game = current["game"]
    if item_id in SIGILS or game["mode"] != "NORMAL" or game["modeGrade"] < 3:
        return None
    difficulties = const_json_loader[ROGUELIKE_TOPIC_TABLE]["customizeData"][THEME]["difficulties"]
    chance = next(row["totemProb"] for _, row in difficulties
                  if row["modeDifficulty"] == game["mode"] and row["grade"] == game["modeGrade"])
    rng = Random(f"{run.procedural_seed()}:totem-affix:{index}:{item_id}")
    return rng.choice(economy("totem.affixes")) if rng.random() * 100 < chance else None


def add_sigil(run, current, item, timestamp):
    module = current["module"]["totem"]
    pieces = module["totemPiece"].copy()
    inst = f"totem_{len(pieces) + 1}"
    affix = _draw_affix(run, current, inst, item)
    pieces.append({"id": item, "index": inst, "used": False, "affix": affix, "ts": timestamp})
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
