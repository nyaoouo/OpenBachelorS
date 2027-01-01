from random import Random

from ..base import ThemeModule
from ..relic_unlock import run_unlocked
from ..route import column_cells
from ..side_route import side_steps


PREFIX = "rogue_3_totem_"
CONTINUE, RESTORE, CYCLE, EXTEND = (f"{PREFIX}enchant_{n}" for n in range(1, 5))
# The 修辞 which each half of a 密文板 takes, by its pos.
AFFIXES = {"LOCATION": (CONTINUE, EXTEND), "EFFECT": (RESTORE, CYCLE)}
BADGE_PREFIX = "node_effect_"
PAID_MARKER = "samiTotemPaid"
BATTLE = ("BATTLE_NORMAL", "BATTLE_ELITE", "BATTLE_BOSS")
# Nodes of the shared node host.
HOSTED = ("REST", "INCIDENT", "ENTERTAINMENT", "WISH", "SACRIFICE", "EXPEDITION", "PORTAL")
NON_BATTLE = HOSTED + ("BATTLE_SHOP",)
ANY = BATTLE + NON_BATTLE
REWARD_BUFFS = {"totem_effect_reward"}
SCALE_BUFFS = {"produce_scale"}
# Tablets that act on node-host nodes or side routes; a run without them (an investigation) cannot use these.
HOST_TABLETS = frozenset({"G_L1", "G_E4", "G_E6", "B_E5", "B_E6", "B_E7", "B_L2", "B_L3"})
COMBAT_BUFFS = {"char_attribute_add", "char_attribute_mul", "level_hidden_group_enable"}


def _layout(scope, kinds, *, manual=False, extra=0, count=0, maze_kinds=None):
    return {
        "scope": scope, "kinds": kinds, "manual": manual, "extra": extra, "count": count,
        "maze_kinds": maze_kinds or kinds,
    }


LAYOUTS = {
    "R_L1": _layout("next", BATTLE),
    "R_L2": _layout("reach", BATTLE, manual=True),
    "R_L3": _layout("reach", BATTLE, manual=True, extra=1),
    "R_L4": _layout("reach", BATTLE, manual=True, extra=2),
    "R_L5": _layout("reach", BATTLE, count=3, maze_kinds=ANY),
    "R_L6": _layout("reach", BATTLE),
    "G_L1": _layout("reach", ("INCIDENT",), manual=True),
    "G_L2": _layout("reach", NON_BATTLE, manual=True),
    "G_L3": _layout("next", ANY, manual=True),
    "G_L4": _layout("reach", NON_BATTLE, manual=True, extra=2),
    "G_L5": _layout("reach", NON_BATTLE, count=3),
    "G_L6": _layout("reach", NON_BATTLE),
    "B_L1": _layout("reach", ANY, manual=True),
    "B_L2": _layout("side", ANY, manual=True),
    "B_L3": _layout("side", ANY, count=2),
    "B_L4": _layout("column", ANY),
    "B_L5": _layout("reach", ANY, manual=True, extra=2),
    "B_L6": _layout("neighbors", ANY, manual=True),
    "A_L1": _layout("reach", ANY, manual=True),
    "A_L2": _layout("reach", ANY, count=2),
}


def _effect(attach=(), synergy_attach=None, *, node=(), synergy_once=(), retype=None, collapse=(-1, -1)):
    return {
        "attach": attach, "synergy_attach": attach if synergy_attach is None else synergy_attach,
        "node": node, "synergy_once": synergy_once, "retype": retype, "collapse": collapse,
    }


# Resource tuples are (item kind, count); badge suffixes follow node_effect_<key>_<a|b>.
# A retype of "shop" or "elite" is made here; an upper-case node kind is made by the node host.
EFFECTS = {
    "R_E1": _effect(("R_E1_a",), ("R_E1_a", "R_E1_b")),
    "R_E2": _effect(("R_E2_a",), ("R_E2_a", "R_E2_b")),
    "R_E3": _effect(("R_E3_a",), synergy_once=(("HPMAX", 2),)),
    "R_E4": _effect(("R_E4_a",)),
    "R_E5": _effect(("R_E5_a",), ("R_E5_b",)),
    "R_E6": _effect(("R_E6_a",), ("R_E6_a", "R_E6_b")),
    "R_E7": _effect((), ("R_E7_a",), node=(("HP", 2),)),
    "G_E1": _effect(("G_E1_a",), ("G_E1_a", "G_E1_b")),
    "G_E2": _effect((), ("G_E2_a",), retype="shop"),
    "G_E3": _effect(("G_E3_a",), ("G_E3_b",)),
    "G_E4": _effect(retype="SACRIFICE", collapse=(-1, -2)),
    "G_E5": _effect(("G_E5_a",), ("G_E5_b",)),
    "G_E6": _effect(retype="INCIDENT"),
    "G_E7": _effect((), ("G_E7_a",), node=(("GOLD", 4),)),
    "B_E1": _effect(("B_E1_a",), collapse=(-2, -3)),
    "B_E2": _effect(("B_E2_a",), synergy_once=(("HPMAX", 2),)),
    "B_E3": _effect((), ("B_E3_a",), retype="elite"),
    "B_E4": _effect(("B_E4_a",), ("B_E4_b",)),
    "B_E5": _effect((), ("B_E5_a",), retype="EXPEDITION"),
    "B_E6": _effect(("B_E6_a",), ("B_E6_b",)),
    "B_E7": _effect(synergy_once=(("HPMAX", 2),), retype="REST"),
}


def short_id(item_id):
    return item_id[len(PREFIX):] if item_id.startswith(PREFIX) else None


def supported_pool(theme, definitions, hosted=True):
    """Tablets a run can use; `hosted` is whether the run has node-host content (HOST_TABLETS need it)."""
    pool, opened = [], run_unlocked()
    for item_id, item in theme["items"]:
        short = short_id(item_id)
        if (
            item["type"] == "TOTEM" and item_id in definitions
            and (item["unlockCondDesc"] in (None, "") or item_id in opened)
            and (short in LAYOUTS or short in EFFECTS) and (hosted or short not in HOST_TABLETS)
        ):
            pool.append(item_id)
    return pool


def has_synergy(layout, effect):
    return layout[0] == "A" or layout[0] == effect[0]


def node_kind(node, types, hosted=None):
    """Effective node type name for a map node, or None when a declaration cannot target it.

    `hosted` is the kind the node host registered for the node, if any.
    """
    if hosted is not None:
        return hosted
    if "realContent" in node and "scene" in node["realContent"]:
        return None
    names = {
        types["battle"]: "BATTLE_NORMAL", types["elite"]: "BATTLE_ELITE",
        types["boss"]: "BATTLE_BOSS", types["shop"]: "BATTLE_SHOP",
    }
    return names.get(node["type"])


def origin_node(nodes, position):
    """Current node, or a virtual one leading into the first column on a fresh floor."""
    if position is not None:
        return next(node for node in nodes.values() if node["pos"] == position)
    return {"pos": {"x": -1, "y": 0}, "next": [node["pos"] for node in column_cells(nodes, 0)]}


def _sorted(nodes, ids):
    return sorted(ids, key=lambda key: (nodes[key]["pos"]["x"], nodes[key]["pos"]["y"]))


def reachable(nodes, origin, passed):
    by_pos = {(node["pos"]["x"], node["pos"]["y"]): key for key, node in nodes.items()}
    sides = side_steps(nodes)
    seen, queue = set(), [origin]
    while queue:
        node = queue.pop(0)
        for pos in [(pos["x"], pos["y"]) for pos in node["next"]] + sides.get((node["pos"]["x"], node["pos"]["y"]), []):
            key = by_pos.get(pos)
            if key is not None and key not in seen and pos not in passed:
                seen.add(key)
                queue.append(nodes[key])
    return _sorted(nodes, seen)


def _retype(layout, effect, maze):
    if has_synergy(layout, effect):
        if effect == "G_E6":
            return "WISH"
        if effect == "B_E6" and not maze:
            return "PORTAL"
    return EFFECTS[effect]["retype"]


def candidates(layout, effect, nodes, kinds, origin, passed, maze=False):
    """Ids of the nodes a declaration may target; passed: the positions the trace holds; maze: in 深埋迷境."""
    spec = LAYOUTS[layout]
    ids = reachable(nodes, origin, passed)
    if spec["scope"] == "next":
        ids = [key for key in ids if nodes[key]["pos"] in origin["next"]]
    elif spec["scope"] == "side":
        sides = side_steps(nodes)
        ids = [key for key in ids if (nodes[key]["pos"]["x"], nodes[key]["pos"]["y"]) in sides]
    elif spec["scope"] == "column":
        ids = [key for key in ids if nodes[key]["pos"]["x"] == origin["pos"]["x"] + 1]
    allowed = set(spec["maze_kinds" if maze else "kinds"])
    if _retype(layout, effect, maze):
        allowed.discard("BATTLE_BOSS")
        ids = [key for key in ids if "zone_end" not in nodes[key]]
    return [key for key in ids if kinds[key] in allowed]


def pick_targets(layout, pool, requested, rng, nodes):
    """Targets in response order, or None when the request does not fit the layout."""
    spec = LAYOUTS[layout]
    if spec["manual"]:
        if len(requested) != 1 or requested[0] not in pool:
            return None
        if spec["scope"] == "neighbors":
            center = nodes[requested[0]]
            return requested + [
                key for key in pool if key != requested[0]
                and (nodes[key]["pos"] in center["next"] or center["pos"] in nodes[key]["next"])
            ]
        rest = [key for key in pool if key != requested[0]]
        return requested + rng.sample(rest, min(spec["extra"], len(rest)))
    if any(key not in pool for key in requested):
        return None
    if spec["count"]:
        return rng.sample(pool, min(spec["count"], len(pool)))
    return list(pool)


def extend_targets(pool, targets, count, seed, indices):
    """广阔 adds to the declaration, never to the player's manual selection."""
    rest = [key for key in pool if key not in targets]
    rng = Random(f"{seed}:totem-extend:{':'.join(sorted(indices))}")
    return targets + rng.sample(rest, min(count, len(rest)))


def spend_pair(chosen):
    for piece in chosen:
        if piece.get("affix") == CONTINUE:
            # With two 延续 boards, the same pair must be usable again without replaying the first request.
            piece["index"] += "_continued"
            piece["affix"] = None
        else:
            piece["used"] = True


def effect_plan(layout, effect, targets, maze=False):
    spec = EFFECTS[effect]
    synergy = has_synergy(layout, effect)
    attach = [BADGE_PREFIX + key for key in (spec["synergy_attach"] if synergy else spec["attach"])]
    return {
        "synergy": synergy,
        "attach": {key: attach.copy() for key in targets} if attach else {},
        "node": list(spec["node"]),
        "once": list(spec["synergy_once"]) if synergy else [],
        "retype": _retype(layout, effect, maze),
        "collapse": spec["collapse"][int(synergy)],
    }


def badge_buffs(theme, attach, keys):
    relics = theme["relics"]
    return [
        buff.copy() for item_id in attach if item_id in relics
        for _, buff in relics[item_id]["buffs"] if buff["key"] in keys
    ]


def drop_spec(theme):
    """Per node type (or EVENTS) drop chance and the boss option count from rogue_3_feature_totem_drop."""
    rates, boss_options = {}, 0
    for _, buff in theme["relics"]["rogue_3_feature_totem_drop"]["buffs"]:
        fields = {field["key"]: field for _, field in buff["blackboard"]}
        if buff["key"] == "totem_drop":
            rates[fields["node_type"]["valueStr"]] = fields["rate"]["value"]
        elif buff["key"] == "totem_drop_boss":
            boss_options = len(fields)
    return rates, boss_options


def battle_drop(theme, definitions, kind, rng, *, hosted=True):
    """Tablet ids dropped by a won battle of this node type, empty when none; a boss offers several to choose from."""
    rates, boss_options = drop_spec(theme)
    pool = supported_pool(theme, definitions, hosted)
    if kind == "BATTLE_BOSS":
        return rng.sample(pool, min(boss_options, len(pool)))
    return [rng.choice(pool)] if kind in rates and rng.random() < rates[kind] else []


def scaled_gain(theme, attach, item_id, count):
    """Count of `item_id` credited at a node whose badges are `attach`; each produce_scale badge multiplies it."""
    for buff in badge_buffs(theme, attach, SCALE_BUFFS):
        fields = {field["key"]: field for field in buff["blackboard"]}
        if fields["id"]["valueStr"] == item_id and fields["only"]["valueStr"] == "gain":
            count *= int(fields["scale"]["value"])
    return count


def event_drop(theme, definitions, rng):
    """Tablet id dropped when an event node is finished, or None."""
    rate = drop_spec(theme)[0]["EVENTS"]
    pool = supported_pool(theme, definitions)
    return rng.choice(pool) if pool and rng.random() < rate else None


ENTRY = ThemeModule(id="TOTEMBUFF")
