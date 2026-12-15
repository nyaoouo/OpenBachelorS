from collections import deque
from random import Random


BLACKFLOW_RESIDENTS = "blackflowResidents"
RESIDENT_STRONGHOLD_CLEAR = "resident_stronghold_clear"
RESIDENT_MIN_GRADE = 4

# Base experience and Originium Ingots from the Blackflow special-battle table.
# https://prts.wiki/w/沉沦者的黑流树海
_STRONGHOLDS = {"ro6_t_10": (25, 5), "ro6_t_11": (30, 5)}
_ROAMING = {"ro6_t_8": (15, 3), "ro6_t_9": (18, 5)}


def initialize_blackflow_residents(run, game):
    if (
        game["theme"] == "rogue_6" and game["mode"] == "NORMAL"
        and not game.get("predefined") and game["modeGrade"] >= RESIDENT_MIN_GRADE
    ):
        run.setdefault(BLACKFLOW_RESIDENTS, {"zones": {}})


def _distances(adjacency, start, blocked=()):
    distances = {start: 0}
    queue = deque([start])
    while queue:
        origin = queue.popleft()
        for target in adjacency.get(origin, ()):
            if target not in blocked and target not in distances:
                distances[target] = distances[origin] + 1
                queue.append(target)
    return distances


def _safe_placement(adjacency, entry, exits, reserved, placement, step_budget):
    walk = _distances(adjacency, entry, placement)
    if any(walk.get(node) != steps for node, steps in reserved.items()):
        return False
    return all(
        _resident_route(adjacency, entry, exits, target, placement - {target}, step_budget)
        for target in placement
    )


def _resident_route(adjacency, entry, exits, target, blocked, step_budget):
    queue = deque([(entry, (entry,))])
    while queue:
        node, trace = queue.popleft()
        if node in exits:
            if target in trace:
                return True
        elif len(trace) <= step_budget:
            queue.extend(
                (step, (*trace, step)) for step in adjacency.get(node, ())
                if step not in trace and step not in blocked
            )
    return False


def seed_blackflow_residents(
    run, *, zone_index, floor, special_floor, recollection_entry, seed, adjacency, entry, exits, empty_nodes,
    protected_nodes, step_budget, stages,
):
    """Return markers for a new area; the caller projects them to the client grid."""
    residents = run.get(BLACKFLOW_RESIDENTS)
    if residents is None or (floor not in (2, 4, 5) and not (floor == 3 and special_floor)):
        return {}
    zones = residents["zones"]
    zone_key = str(zone_index)
    if zone_key in zones:
        return {}
    zones[zone_key] = {}
    # Local approximation: offer one stronghold in the first eligible area that has room.
    if any(zones.values()):
        return {}

    walk = _distances(adjacency, entry)
    exits = set(exits).intersection(walk)
    if not exits:
        return {}
    reserved = {node: walk[node] for node in exits.union(protected_nodes) if node in walk}
    choices = sorted(set(empty_nodes).intersection(walk) - {entry, *reserved})
    rng = Random(f"{seed}:{zone_index}:residents")
    rng.shuffle(choices)
    stronghold = next(
        (node for node in choices if _safe_placement(adjacency, entry, exits, reserved, {node}, step_budget)), None,
    )
    if stronghold is None:
        return {}

    stronghold_stages = tuple(stage for stage in _STRONGHOLDS if stage in stages)
    if not stronghold_stages:
        return {}
    roaming_stages = tuple(stage for stage in _ROAMING if stage in stages)
    limit = rng.randrange(4) if recollection_entry else 3
    nearby = _distances(adjacency, stronghold)
    placed = {stronghold: _new_resident(rng.choice(stronghold_stages))}
    for node in choices if roaming_stages else ():
        if len(placed) > limit:
            break
        if node != stronghold and nearby.get(node, 6) <= 5:
            if _safe_placement(adjacency, entry, exits, reserved, {*placed, node}, step_budget):
                placed[node] = _new_resident(rng.choice(roaming_stages))
    zones[zone_key] = placed
    return {node: {"stageId": resident["stageId"]} for node, resident in placed.items()}


def _new_resident(stage_id):
    return {"stageId": stage_id, "phase": "active"}


def _area(run, zone_index):
    return run.get(BLACKFLOW_RESIDENTS, {}).get("zones", {}).get(str(zone_index), {})


def resident_battle_rewards(run, *, zone_index, node_id, stage_id):
    resident = _area(run, zone_index).get(node_id)
    if resident is None or resident["phase"] != "active" or resident["stageId"] != stage_id:
        return None
    return _STRONGHOLDS.get(stage_id) or _ROAMING.get(stage_id)


def accept_resident_battle(run, *, zone_index, node_id, stage_id, won, report_id):
    """Keep the current marker bound through reward completion."""
    if won is not True or not report_id or resident_battle_rewards(
        run, zone_index=zone_index, node_id=node_id, stage_id=stage_id,
    ) is None:
        return None
    area = _area(run, zone_index)
    area[node_id].update(phase="reward_pending", reportId=report_id)
    remove = {}
    fact = None
    if stage_id in _STRONGHOLDS:
        for other_id, resident in area.items():
            if resident["phase"] == "active" and resident["stageId"] in _ROAMING:
                resident["phase"] = "removed"
                remove[other_id] = resident["stageId"]
        fact = {"kind": RESIDENT_STRONGHOLD_CLEAR, "zoneIndex": zone_index, "nodeId": node_id, "reportId": report_id}
    return {"remove": remove, "fact": fact}


def pending_resident_reward(run, *, zone_index, node_id, stage_id):
    resident = _area(run, zone_index).get(node_id)
    return resident is not None and resident["phase"] == "reward_pending" and resident["stageId"] == stage_id


def finish_resident_reward(run, *, zone_index, node_id, stage_id):
    if not pending_resident_reward(run, zone_index=zone_index, node_id=node_id, stage_id=stage_id):
        return False
    _area(run, zone_index)[node_id]["phase"] = "removed"
    return True
