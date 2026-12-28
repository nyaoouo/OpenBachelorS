from random import Random

from ...run_economy import economy
from ..game import RUN_PROGRESS
from ..nodes import NODE_CONTENT, NODE_HOSTS, host_kind, node_unlocked, register_host
from ..side_route import side_steps
from .rules import held_fields
from .ending_3 import _spend_ideas
from .portal import TRAVEL_ZONE


NODE_TYPES = {"BATTLE_NORMAL": 1, "BATTLE_ELITE": 2, "BATTLE_SHOP": 4096}
KIND_BY_TYPE = {node_type: kind for kind, node_type in NODE_TYPES.items()}
SHOP_KIND = "BATTLE_SHOP"
BATTLE_KINDS = ("BATTLE_NORMAL", "BATTLE_ELITE")
# Hosted node kinds a refresh may produce, and the talent a kind needs before it shows up.
HOSTED_KINDS = ("INCIDENT", "REST", "WISH", "SACRIFICE", "EXPEDITION")
# Hosted node kinds a refresh may change; no refresh makes a 狭路相逢 or a 兴致盎然.
REFRESHED_KINDS = (*HOSTED_KINDS, "DUEL", "ENTERTAINMENT")
KIND_TALENTS = {"SACRIFICE": "rogue_4_outbuff_9", "EXPEDITION": "rogue_4_outbuff_8"}
# A refresh makes no 先行一步 from this floor on.
EXPEDITION_END_FLOOR = 5
REFRESH_BUFFS = {
    "add_node_refresh_count", "set_node_refresh_cost", "zone_node_refresh", "set_node_refresh_weight",
    "set_force_reroll_type",
}
LEDGER = "nodeRefresh"
ZONE_FREE = "nodeRefreshZoneFree"


def changes_refresh(theme, item_id):
    relics = theme["relics"]
    return item_id in relics and any(buff["key"] in REFRESH_BUFFS for _, buff in relics[item_id]["buffs"])


def refresh_capacity(theme, inventory):
    more = held_fields(theme, inventory, "add_node_refresh_count")
    return economy("refresh.count") + sum(int(fields["count"]["value"]) for fields in more)


def refresh_cost(theme, inventory, used):
    for fields in held_fields(theme, inventory, "set_node_refresh_cost"):
        costs = [int(part) for part in fields["cost"]["valueStr"].split(",")]
        return costs[min(used, len(costs) - 1)]
    return 1


def zone_refresh_cost(theme, inventory):
    for fields in held_fields(theme, inventory, "zone_node_refresh"):
        if fields["node_type"]["valueStr"] == SHOP_KIND:
            return int(fields["cost"]["value"])
    return None


def force_reroll_type(theme, inventory):
    for fields in held_fields(theme, inventory, "set_force_reroll_type"):
        return fields["node_type"]["valueStr"]
    return None


def refresh_candidates(theme, zone_id, from_kind, inventory, offered=()):
    rows = theme["rollNodeData"]
    groups = rows[zone_id]["groups"] if zone_id in rows else {}
    base = economy("refresh.weights")
    weights = {kind: base[kind] for kind in (*BATTLE_KINDS, *offered)}
    for fields in held_fields(theme, inventory, "set_node_refresh_weight"):
        kind = fields["node_type"]["valueStr"]
        if kind in weights:
            weights[kind] = fields["weight"]["value"]
    return [
        (kind, weights[kind]) for kind in weights
        if kind in groups and kind != from_kind and weights[kind] > 0
    ]


def entry_cell(nodes):
    """Id of the one cell a floor begins with, None on a floor whose first column is a choice."""
    first = [node["index"] for node in nodes if node["pos"]["x"] == 0]
    return first[0] if len(first) == 1 else None


def refreshable(node, entry, hosted=()):
    """hosted maps node IDs to the kind registered for them; only those cells may carry a scene."""
    if "zone_end" in node or node["index"] == entry or not node["next"]:
        return False
    if "realContent" in node:
        return node["index"] in hosted
    return node["type"] in KIND_BY_TYPE


def node_kind(node, hosted=()):
    return hosted[node["index"]] if node["index"] in hosted else KIND_BY_TYPE[node["type"]]


def refresh_targets(nodes, origin, visited, *, blocked_stages=(), hosted=()):
    """Plain node dict in, IDs out: forward-reachable, unvisited cells a refresh may change."""
    by_pos = {(node["pos"]["x"], node["pos"]["y"]): node for node in nodes.values()}
    entry = entry_cell(nodes.values())
    here = (origin["x"], origin["y"]) if origin is not None else None
    seen = {here} if here is not None else {position for position in by_pos if position[0] == 0}
    pending, sides = list(seen), side_steps(nodes)
    while pending:
        place = pending.pop()
        source = by_pos.get(place)
        if source is None:
            continue
        for position in [(edge["x"], edge["y"]) for edge in source["next"]] + sides.get(place, []):
            if position not in seen and position in by_pos and position not in visited:
                seen.add(position)
                pending.append(position)
    return {
        node["index"] for position, node in by_pos.items()
        if position in seen and position != here and position not in visited
        and refreshable(node, entry, hosted) and ("stage" not in node or node["stage"] not in blocked_stages)
    }


def stamp_refresh(
    theme, inventory, nodes, *, used=None, zone_used=False, blocked_stages=(), refused=False, kinds=None,
    zone_override=True, hosted=(),
):
    """Write each refreshable cell's remaining count and next cost; drop the field from the rest."""
    capacity = refresh_capacity(theme, inventory)
    override = zone_refresh_cost(theme, inventory) if zone_override else None
    entry = entry_cell(nodes)
    for node in nodes:
        if (
            refused or not refreshable(node, entry, hosted) or ("stage" in node and node["stage"] in blocked_stages)
            or (kinds is not None and node_kind(node, hosted) not in kinds)
        ):
            if "refresh" in node:
                del node["refresh"]
            continue
        spent = used.get(node["index"], 0) if used else 0
        if override is not None and not zone_used and node_kind(node, hosted) != SHOP_KIND:
            cost = override
        else:
            cost = refresh_cost(theme, inventory, spent)
        node["refresh"] = {"count": max(0, capacity - spent), "cost": cost}


def plan_node_refresh(
    theme, inventory, *, zone_id, from_kind, used, zone_used, fragments, stage_pools, seed, offered=(),
):
    if used >= refresh_capacity(theme, inventory):
        return None
    rng = Random(f"{seed}:{used}")
    override = zone_refresh_cost(theme, inventory)
    if override is not None and not zone_used and from_kind != SHOP_KIND:
        to_kind, cost, free = SHOP_KIND, override, "zone"
    else:
        candidates = refresh_candidates(theme, zone_id, from_kind, inventory, offered)
        if not candidates:
            return None
        to_kind, = rng.choices([kind for kind, _ in candidates], [weight for _, weight in candidates])
        cost = refresh_cost(theme, inventory, used)
        free = "band" if cost == 0 else None
    stage_id = None
    if to_kind in BATTLE_KINDS:
        if not stage_pools[to_kind]:
            return None
        stage_id = rng.choice(stage_pools[to_kind])
    payment = _spend_ideas(fragments, cost)
    if payment is None:
        return None
    return {"fromKind": from_kind, "toKind": to_kind, "stageId": stage_id, "cost": cost, "free": free, **payment}


def refresh_hosts(route, zone_index):
    """Node IDs of a zone mapped to their hosted kind, for the kinds a refresh may change."""
    hosts = route.player_data.extra_save.save_obj.get(RUN_PROGRESS, {}).get(NODE_HOSTS, {})
    zone = hosts[str(zone_index)] if str(zone_index) in hosts else {}
    return {node_id: kind for node_id, kind in zone.items() if kind in REFRESHED_KINDS}


def hostable_kinds(route, theme, zone_index, zone_id, node_id):
    """Hosted kinds this cell can turn into: content registered, talent held, and a scene to show."""
    seed = route.procedural_seed()
    if seed is None or zone_id != TRAVEL_ZONE and zone_id in theme["gameConst"]["portalZones"].copy():
        return ()
    floor = route.logical_floor(zone_index)
    return tuple(
        kind for kind in HOSTED_KINDS
        if kind in NODE_CONTENT and (kind not in KIND_TALENTS or node_unlocked(route, KIND_TALENTS[kind]))
        and NODE_CONTENT[kind].enter_scene(route, Random(f"{seed}:retype:{zone_index}:{node_id}")) is not None
        and (kind != "INCIDENT" or NODE_CONTENT[kind].candidates(route, floor))
        and (kind != "EXPEDITION" or floor < EXPEDITION_END_FLOOR)
    )


def release_host(route, zone_index, node):
    """Strip the scene and the registry entry of a hosted cell; returns (kind, scene content) or None."""
    progress = route.player_data.extra_save.save_obj[RUN_PROGRESS]
    kind = host_kind(progress, zone_index, node["index"])
    if kind is None:
        return None
    content = node["realContent"]
    del node["realContent"]
    del progress[NODE_HOSTS][str(zone_index)][node["index"]]
    return kind, content


def host_rerolled_node(route, zone_index, node, kind):
    """Turn a refreshed cell into a hosted node of `kind` the way a placed one is; False leaves it untouched."""
    released = release_host(route, zone_index, node)
    if route.retype_node(zone_index, node["index"], kind):
        if kind == "INCIDENT":
            # The events of a floor are the ones its PRTS listing names; the generic pick ignores the floor.
            pool = NODE_CONTENT[kind].candidates(route, route.logical_floor(zone_index))
            rng = Random(f"{route.procedural_seed()}:retype:{zone_index}:{node['index']}")
            node["realContent"]["scene"] = rng.choice(pool)
            NODE_CONTENT[kind].mark_used(route, node["realContent"]["scene"])
        return True
    if released is not None:
        node["realContent"] = released[1]
        register_host(route.player_data.extra_save.save_obj[RUN_PROGRESS], zone_index, node["index"], released[0])
    return False
