from random import Random

from ...run_economy import economy
from ..game import RUN_PROGRESS, roguelike_theme
from ..map import available_stages, stage_choices
from ..nodes import NODE_CONTENT, NODE_HOSTS, NODE_KINDS, host_kind, register_host
from ..route import put_scene
from .copper import DIVINATION_KIT, copper_data, copper_effects
from .sky import SCENES, has_sky, in_sky
from .sky_gate import GATE_NODE


YAN_REFRESH = "yanRefresh"
YAN_REFRESH_RULE = {"base": 1, "step": 1, "limit": 3}
YAN_REFRESH_TALENT = "rogue_5_outbuff_5"
YAN_REFRESH_MODES = ("NORMAL", "EASY")
YAN_REFRESH_SURCHARGE = 1
YAN_REFRESH_SURCHARGE_GRADE = 12


def refresh_surcharge(grade):
    return YAN_REFRESH_SURCHARGE if grade >= YAN_REFRESH_SURCHARGE_GRADE else 0


def refresh_enabled(game, owned):
    """Whether the 《绸缎篇》 talent was owned when a run began: ordinary runs, and monthly squads, which always carry a preset."""
    mode = game["mode"]
    return owned and (mode == "MONTH_TEAM" or (mode in YAN_REFRESH_MODES and not game["predefined"]))


def kit_count(consumable):
    if DIVINATION_KIT not in consumable:
        return 0
    held = consumable[DIVINATION_KIT]
    return held if isinstance(held, int) else held["count"]


def spend_kit(consumable, count):
    held = consumable[DIVINATION_KIT]
    if isinstance(held, int):
        consumable[DIVINATION_KIT] = held - count
    else:
        held["count"] -= count


def refresh_coin(current):
    """The client picks the first active refresh coin by item sortId, then ordinal item id."""
    data = copper_data()
    items = roguelike_theme("rogue_5")["items"]
    return min((
        coin for _, coin in current["module"]["copper"]["bag"]
        if coin["isDrawn"] and coin["countDown"] > 0 and data[coin["id"]]["buffType"] == "REFRESH"
    ), key=lambda coin: (items[coin["id"]]["sortId"], coin["id"]), default=None)


def _kind(route, node):
    if node["type"] == route.get_node_type_int(route.theme_id, route.NodeType.SHOP):
        return "BATTLE_SHOP"
    return route.node_type_name(node)


def show_refresh_nodes(route, current):
    """Mark the ordinary cells of the floor when a throw gives a refresh."""
    if in_sky(current) or refresh_coin(current) is None:
        return
    index = current["player"]["cursor"]["zone"]
    zone = current["map"]["zones"][str(index)]
    rows = roguelike_theme(route.theme_id)["rollNodeData"]
    if zone["id"] not in rows:
        return
    groups = rows[zone["id"]]["groups"]
    # The second ending needs two battles of floor V, which may hold no more on one way.
    body = (route.route_state() or {}).get("body") or {}
    keeps_battles = zone["id"] == "zone_5" and body.get("phase") == "ink"
    passed = [step["position"] for step in current["player"]["trace"].copy() if step["zone"] == index]
    for _, node in zone["nodes"]:
        if node["pos"].copy() in passed:
            continue
        if "refresh" in node or "zone_end" in node or not len(node["next"]):
            continue
        if keeps_battles and "stage" in node:
            continue
        if "realContent" in node and route.hosted_kind(node) is None:
            continue
        if _kind(route, node) in groups:
            # LOCAL: one refresh per cell. The coin pays for it.
            node["refresh"] = {"count": 1, "cost": 1}


def _replacement(route, progress, zone, node, coin, rng):
    """Return the new type and its optional battle stage or scene; a run without the forced scene draws."""
    forced = next(copper_effects(coin["id"], "set_force_reroll_type_copper", "TAKE_OUT"), None)
    if forced is not None:
        kind = forced["node_type"]["valueStr"]
        if kind not in ("PORTAL", "EXPEDITION"):
            return kind, None
        if kind == "PORTAL" and has_sky(progress):
            return kind, "scene_ro5_portalcopper_enter"
        if kind == "EXPEDITION" and (scene := NODE_CONTENT[kind].enter_scene(route, rng)) is not None:
            return kind, scene
    floor = route.logical_floor(zone["index"])
    battles, _, _ = stage_choices(route.theme_id)
    taken = {cell["stage"] for _, cell in zone["nodes"] if "stage" in cell}
    kinds = roguelike_theme(route.theme_id)["rollNodeData"][zone["id"]]["groups"]
    pool = {}
    for kind, letter in (("BATTLE_NORMAL", "n"), ("BATTLE_ELITE", "e")):
        stages = [stage for stage in available_stages(battles, floor, letter) if stage not in taken]
        if stages:
            pool[kind] = stages
    # PRTS 藏钱木盒: the other four possible results of 初有文 and 载道远.
    for kind in ("INCIDENT", "REST", "SACRIFICE", "EXPEDITION"):
        if NODE_CONTENT[kind].room(route, floor):
            pool[kind] = None
    old = _kind(route, node)
    weights = economy("refresh.weights")
    eligible = [key for key in pool if key in kinds and key != old and weights[key] > 0]
    if not eligible:
        return None, None
    kind, = rng.choices(eligible, [weights[key] for key in eligible])
    if pool[kind]:
        return kind, rng.choice(pool[kind])
    return kind, NODE_CONTENT[kind].floor_scene(route, floor, rng)


def reroll_node(route, current, node_id):
    """Spend the coin shown by the client, keeping the node's index and all its edges."""
    player = current["player"]
    if in_sky(current) or player["state"] != "WAIT_MOVE" or len(player["pending"]):
        return False
    index = player["cursor"]["zone"]
    zone = current["map"]["zones"][str(index)]
    nodes = zone["nodes"]
    if node_id not in nodes or "refresh" not in nodes[node_id] or not nodes[node_id]["refresh"]["count"]:
        return False
    node = nodes[node_id]
    if any(step["zone"] == index and step["position"] == node["pos"].copy() for step in player["trace"].copy()):
        return False
    coin = refresh_coin(current)
    if coin is None:
        return False
    progress = route.player_data.extra_save.save_obj[RUN_PROGRESS]
    rng = Random(f"{route.procedural_seed()}:copper-refresh:{index}:{node_id}")
    old = _kind(route, node)
    kind, content = _replacement(route, progress, zone, node, coin, rng)
    if kind is None:
        return False
    if host_kind(progress, index, node_id) is not None:
        del progress[NODE_HOSTS][str(index)][node_id]
        del node["realContent"]
    if kind == "PORTAL":
        put_scene(node, GATE_NODE, content)
        register_host(progress, index, node_id, SCENES)
    elif kind in NODE_KINDS:
        put_scene(node, NODE_KINDS[kind], content)
        register_host(progress, index, node_id, kind)
    elif kind == "BATTLE_SHOP":
        node["type"] = route.get_node_type_int(route.theme_id, route.NodeType.SHOP)
        if "stage" in node:
            del node["stage"]
    else:
        battle = route.NodeType.BATTLE if kind == "BATTLE_NORMAL" else route.NodeType.ELITE_BATTLE
        node["type"] = route.get_node_type_int(route.theme_id, battle)
        node["stage"] = content
    coin["countDown"] -= 1
    node["refresh"]["count"] = 0
    route.record_node_fact("node_reroll", targetNodeId=node_id, fromType=old, toType=kind, coinId=coin["id"])
    return True
