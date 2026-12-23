from . import run_random as random
from .opening_roguelike_route import (
    STORY,
    add_route_exit,
    has_route_relic,
    put_route_finale,
    put_scene,
    route_scene,
    theme_module,
)


THEME = "rogue_4"
DEFAULT_ENDING = "ro4_ending_1"
ALTERNATE_ENDING = "ro4_ending_2"
DEFAULT_STAGE = "ro4_b_4"
ALTERNATE_STAGE = "ro4_b_5"

IDEA = "rogue_4_fragment_I_1"
REMIX_BAND = "rogue_4_band_22"
REMIX_POOL = "pool_remix_band"
SACRIFICE_POOLS = {"pool_sacrifice_n": "NORMAL", "pool_sacrifice_r": "RARE"}
ALCHEMY = 131072
INITIAL_LIMIT = 3
CARRY_WEIGHTS = {
    "TIER_1": (2, 2), "TIER_2": (2, 2), "TIER_3": (2, 2), "TIER_4": (2, 4), "TIER_5": (3, 5), "TIER_6": (4, 6),
}
TIN_MAN = "char_4151_tinman"
TIN_MAN_EXTRA = {1: (3, 4), 2: (9, 10)}
CARRY_TALENT_45 = "rogue_4_outbuff_52"
CARRY_TALENT_456 = "rogue_4_difficulty_3"
LIMIT_MODEL = "sarkazLimitModel"
DROPPED = "sarkazDropped"
CROWNING = "scene_ro4_fin1_enter"
CROWN_CHOICE = "choice_ro4_fin1_1"
EPILOGUE = "scene_ro4_end1_enter"
ALT_CHOICE = "choice_ro4_end1_1"
ANGEL_TALENT = "rogue_4_outbuff_9"
ANGEL_FINAL_KEY = "rogue_4_relic_final_11"
ANGEL_INPUT_SCENES = ("scene_ro4_res5_enter", "scene_ro4_sacrifice1_enter")
SACRIFICE_COMMIT = "sarkazSacrifice"
LOTUS_DUEL_SCENE = "scene_ro4_sala1_enter"
IMPECCABLE_OMEN = "scene_ro4_fin3_enter"
IMPECCABLE_FORGE = "scene_ro4_fin4_enter"
IMPECCABLE_SCENES = {
    IMPECCABLE_OMEN, "scene_ro4_fin3_1", "scene_ro4_fin3_2",
    IMPECCABLE_FORGE, "scene_ro4_fin4_1", "scene_ro4_fin4_2",
}
IMPECCABLE_DONORS = {
    4: ("ro4_n_4_10", {"x": 3, "y": 1}, "battle"),
    5: ("ro4_e_5_9", {"x": 2, "y": 3}, "elite"),
}
BOSS_POS = {"x": 3, "y": 0}
SHADOW_ESCAPE_RELIC = "rogue_4_relic_legacy_75"
LOTUS_SCENES = {
    "scene_ro4_sacrifice1_14": ("choice_ro4_sacrifice1_12", "choice_leave"),
    "scene_ro4_sacrifice1_15": ("choice_leave",),
    "scene_ro4_sala1_3": ("choice_ro4_sala1_5", "choice_leave"),
    "scene_ro4_end1_5": ("choice_leave",),
    "scene_ro4_end1_6": ("choice_leave",),
}
LOTUS_CHOICE_FOLLOWUP = {
    "choice_ro4_sacrifice1_11": "scene_ro4_sacrifice1_14",
    "choice_ro4_sacrifice1_12": "scene_ro4_sacrifice1_15",
    "choice_ro4_sala1_4": "scene_ro4_sala1_3",
    "choice_ro4_end1_5": "scene_ro4_end1_5",
    "choice_ro4_end1_6": "scene_ro4_end1_6",
}

SCENES = {
    CROWNING: (CROWN_CHOICE, "choice_ro4_fin1_2"),
    "scene_ro4_fin1_1": ("choice_leave",),
    "scene_ro4_fin1_2": ("choice_leave",),
    EPILOGUE: (ALT_CHOICE, "choice_ro4_end1_2"),
    "scene_ro4_end1_1": ("choice_leave",),
    "scene_ro4_end1_2": ("choice_leave",),
}


def band_rewards(theme, band_id, buff_key, zone_id=None):
    if band_id not in theme["bandRef"]:
        return
    for _, buff in theme["relics"][band_id]["buffs"]:
        if buff["key"] != buff_key:
            continue
        fields = {field["key"]: field for _, field in buff["blackboard"]}
        if zone_id is None or fields["zone"]["valueStr"] == zone_id:
            yield fields["id"]["valueStr"], int(fields["count"]["value"])


def inspiration_items():
    # The table exposes the reward pool ID and the inspiration catalog, but omits pool weights.
    fragments = theme_module(THEME, "fragment")["fragmentData"]
    return tuple(item_id for item_id, item in fragments if item["type"] == "INSPIRATION")


def squad_pool_pick(pool_id, rng, *, relics=()):
    """Local reading of the reward pools, which the table names but does not define."""
    if pool_id == "pool_fragment_3":
        return rng.choice(inspiration_items())
    if pool_id == "pool_fragment_5":
        return IDEA
    if pool_id in SACRIFICE_POOLS:
        pool = [item_id for item_id, rarity in relics if rarity == SACRIFICE_POOLS[pool_id]]
        pool = pool or [item_id for item_id, _ in relics]
        return rng.choice(pool) if pool else None
    return None


def held_fields(theme, inventory, key):
    relics = theme["relics"]
    for _, item in inventory["relic"]:
        if item["id"] not in relics:
            continue
        for _, buff in relics[item["id"]]["buffs"]:
            if buff["key"] == key:
                yield {field["key"]: field for _, field in buff["blackboard"]}


def node_into_rewards(theme, inventory, node_kind):
    for fields in held_fields(theme, inventory, "node_into_reward"):
        if fields["node"]["valueStr"] == node_kind:
            yield fields["id"]["valueStr"], int(fields["count"]["value"])


def weight_node_rewards(theme, inventory, total_weight):
    for fields in held_fields(theme, inventory, "condition_node_into_reward"):
        if (
            fields["node"]["valueStr"] == "NOBAT" and fields["condition"]["valueStr"] == "LOWER"
            and total_weight >= fields["condition_count"]["value"]
        ):
            yield fields["id"]["valueStr"], int(fields["count"]["value"])


def is_remix_band(theme, band_id):
    return any(item_id == REMIX_POOL for item_id, _ in band_rewards(theme, band_id, "immediate_reward"))


def remix_band(theme, rng):
    # The table lists 25 prebuilt variants without weights, so they are drawn equally.
    return rng.choice([
        band_id for band_id, band in theme["bandRef"]
        if band["normalBandId"] == REMIX_BAND and band_id != REMIX_BAND
    ])


def formula():
    return theme_module(THEME, "fragment")["alchemyFormulaData"]["alchemyfomula1"]


def shape_floor(zone, floor, node_index, boss_type, available):
    if floor == 2 and available:
        put_scene(zone["nodes"][node_index(2, 0)], STORY, CROWNING)
    elif floor == 4 and available:
        zone["nodes"][node_index(2, 0)]["type"] = ALCHEMY
    elif floor == 5:
        put_route_finale(zone, node_index, boss_type, EPILOGUE if available else None, DEFAULT_STAGE)


def add_angel_sources(zone, node_index):
    nodes = zone["nodes"]
    source = nodes[node_index(2, 0)]
    resource_pos, sacrifice_pos = {"x": 3, "y": 1}, {"x": 4, "y": 1}
    for scene, pos, following in zip(
        ANGEL_INPUT_SCENES, (resource_pos, sacrifice_pos), ([sacrifice_pos.copy()], []),
    ):
        index = node_index(pos["x"], pos["y"])
        node = {"index": index, "pos": pos, "next": following}
        put_scene(node, STORY, scene)
        nodes[index] = node
    add_route_exit(zone, node_index, nodes[node_index(4, 1)], BOSS_POS)
    source["next"].append(resource_pos.copy())


def add_lotus_duel(zone, node_index):
    nodes = zone["nodes"]
    source = nodes[node_index(2, 0)]
    position = {"x": 3, "y": 1}
    index = node_index(3, 1)
    duel = {"index": index, "pos": position, "next": []}
    put_scene(duel, STORY, LOTUS_DUEL_SCENE)
    nodes[index] = duel
    add_route_exit(zone, node_index, duel, BOSS_POS)
    source["next"].append(position.copy())


def add_column_two_node(zone, node_index, node):
    """Place node at the free cell of column two, reached from column one and leading where (2,0) does."""
    nodes = zone["nodes"]
    node["next"] = [line.copy() for line in nodes[node_index(2, 0)]["next"]]
    nodes[node["index"]] = node
    for other in nodes.values():
        if other["pos"]["x"] == 1:
            other["next"].append(node["pos"].copy())


def add_impeccable_omen(zone, node_index):
    position = {"x": 2, "y": 3}
    omen = {"index": node_index(2, 3), "pos": position}
    put_scene(omen, STORY, IMPECCABLE_OMEN)
    add_column_two_node(zone, node_index, omen)


def add_impeccable_donor(zone, floor, node_index, types, stages):
    stage_id, position, kind = IMPECCABLE_DONORS[floor]
    nodes = zone["nodes"]
    occupied = {node["stage"] for node in nodes.values() if "stage" in node}
    prefix = stage_id.rsplit("_", 1)[0] + "_"
    # Reserve the donor for the downstream branch even if the ordinary map rolled it.
    for node in nodes.values():
        if node.get("stage") == stage_id:
            replacement = next(name for name, _ in stages if name.startswith(prefix) and name not in occupied)
            node["stage"] = replacement
            occupied.add(replacement)
    donor = {
        "index": node_index(position["x"], position["y"]), "pos": position.copy(), "type": types[kind],
        "stage": stage_id,
    }
    if position["x"] == 2:
        add_column_two_node(zone, node_index, donor)
        return
    donor["next"] = []
    nodes[donor["index"]] = donor
    for node in nodes.values():
        if node["pos"]["x"] == 2:
            node["next"].append(position.copy())
    add_route_exit(zone, node_index, donor, BOSS_POS)


def add_impeccable_forge(zone, node_index):
    nodes = zone["nodes"]
    position = {"x": 3, "y": 3}
    index = node_index(3, 3)
    forge = {"index": index, "pos": position, "next": []}
    put_scene(forge, STORY, IMPECCABLE_FORGE)
    nodes[index] = forge
    add_route_exit(zone, node_index, forge, BOSS_POS)
    for node in nodes.values():
        if node["pos"]["x"] == 2:
            node["next"].append(position.copy())
    for node in list(nodes.values()):
        if node.get("realContent", {}).get("scene") == LOTUS_DUEL_SCENE:
            add_route_exit(zone, node_index, node, position, row=2)


def scene(current, scene_id):
    recipe = formula()
    blocked = ALT_CHOICE if not has_route_relic(current, recipe["rewardId"]) else None
    rewards = {
        CROWN_CHOICE: tuple((item, 1) for item in recipe["fragmentIds"].copy()),
        ALT_CHOICE: (("rogue_4_feature_ending_2", 1),),
    }
    return route_scene(THEME, scene_id, SCENES[scene_id], rewards, blocked)


def over_weight(limit):
    """阻滞点: 1.5 times the 临界点, rounded down."""
    return limit * 3 // 2


def bag_status(fragment):
    """清晰 / 混乱 / 阻滞 from the current load against the two thresholds."""
    if fragment["totalWeight"] <= fragment["limitWeight"]:
        return "SAFE"
    return "LIMIT" if fragment["totalWeight"] <= fragment["overWeight"] else "OVERWEIGHT"


def level_weight_up(start_level, end_level):
    """临界点 raised by the command levels above start_level up to end_level."""
    table = theme_module(THEME, "fragment")["fragmentLevelData"]
    return sum(
        table[str(level)]["weightUp"] for level in range(start_level + 1, end_level + 1) if str(level) in table
    )


def initial_limit(level, bonus=0):
    return INITIAL_LIMIT + bonus + level_weight_up(1, level)


def initialize(current, limit=None):
    if limit is None:
        limit = initial_limit(current["player"]["property"]["level"])
    current["module"]["fragment"] = {
        "totalWeight": 0, "limitWeight": limit, "overWeight": over_weight(limit),
        "fragments": {}, "troopWeights": {}, "troopCarry": [], "sellCount": 0, "currInspiration": None,
    }


def sync_over(fragment):
    """Set overWeight from limitWeight; True when it changed."""
    expected = over_weight(fragment["limitWeight"])
    if fragment["overWeight"] == expected:
        return False
    fragment["overWeight"] = expected
    return True


def carry_weight(char, rarity, *, bonus_45=0, bonus_456=0):
    """临界点 an operator adds as a 负荷干员."""
    phase = char["evolvePhase"]
    weight = CARRY_WEIGHTS[rarity][int(phase >= 2)]
    if rarity in ("TIER_4", "TIER_5"):
        weight += bonus_45
    if rarity in ("TIER_4", "TIER_5", "TIER_6"):
        weight += bonus_456
    if char["charId"] == TIN_MAN and phase in TIN_MAN_EXTRA:
        weight += TIN_MAN_EXTRA[phase][int(char["potentialRank"] >= 2)]
    return weight


def troop_weights(chars, rarity_of, *, bonus_45=0, bonus_456=0):
    """instId -> carry weight for every troop operator with a known rarity."""
    weights = {}
    for inst_id, char in chars:
        rarity = rarity_of(char["charId"])
        if rarity in CARRY_WEIGHTS:
            weights[str(inst_id)] = carry_weight(char, rarity, bonus_45=bonus_45, bonus_456=bonus_456)
    return weights


def carry_sum(fragment):
    weights = fragment["troopWeights"].copy()
    return sum(weights.get(str(inst_id), 0) for inst_id in fragment["troopCarry"].copy())


def drop_order(fragments, index):
    """Spend order for dropping an unused known piece, else None."""
    if index not in fragments:
        return None
    piece = fragments[index]
    if piece["used"] or piece["id"] not in theme_module(THEME, "fragment")["fragmentData"]:
        return None
    return {"usedIds": [index], "spentWeight": piece["weight"]}


def carry_slots():
    return theme_module(THEME, "fragment")["moduleConsts"]["charWeightSlot"]


def carry_order(weights, requested, slots):
    """The requested carrier ids as ints in request order, or None when the selection is invalid."""
    if not isinstance(requested, list) or len(requested) > slots:
        return None
    order = []
    for entry in requested:
        if type(entry) is int:
            inst_id = entry
        elif isinstance(entry, str) and entry.isascii() and entry.isdecimal():
            inst_id = int(entry)
        else:
            return None
        if inst_id in order or str(inst_id) not in weights:
            return None
        order.append(inst_id)
    return order


def add_fragment(current, item, timestamp):
    data = theme_module(THEME, "fragment")["fragmentData"][item]
    fragment = current["module"]["fragment"]
    fragments = fragment["fragments"]
    inst = f"f_{len(fragments) + 1}"
    fragments[inst] = {
        "index": inst, "id": item, "value": data["value"], "weight": data["weight"],
        "price": 0, "used": False, "ts": timestamp,
    }
    fragment["totalWeight"] += data["weight"]
    return inst


def ingredients(current, indices):
    if len(indices) != 2 or indices[0] == indices[1]:
        return None
    fragments = current["module"]["fragment"]["fragments"]
    if any(index not in fragments or fragments[index]["used"] for index in indices):
        return None
    selected = [fragments[index] for index in indices]
    if sorted(piece["id"] for piece in selected) != sorted(formula()["fragmentIds"].copy()):
        return None
    return selected


def alchemy_pending(current):
    fragments = current["module"]["fragment"]["fragments"]
    available = {piece["id"] for _, piece in fragments if not piece["used"]}
    return {
        "index": "e_24", "type": "ALCHEMY",
        "content": {"alchemy": {"canAlchemy": set(formula()["fragmentIds"].copy()) <= available}},
    }


def alchemy_reward():
    recipe = formula()
    return {
        "index": "e_25", "type": "ALCHEMY_REWARD",
        "content": {"alchemyReward": {
            "items": [{"id": recipe["rewardId"], "count": recipe["rewardCount"]}],
            "isSSR": True, "isFail": False,
        }},
    }
