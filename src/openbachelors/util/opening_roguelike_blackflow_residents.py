from collections import deque
from itertools import combinations
from random import Random


BLACKFLOW_RESIDENTS = "blackflowResidents"
RESIDENT_STRONGHOLD_CLEAR = "resident_stronghold_clear"
RESIDENT_MIN_GRADE = 4

# Base experience and Originium Ingots from the Blackflow special-battle table.
# https://prts.wiki/w/沉沦者的黑流树海
_STRONGHOLDS = {"ro6_t_10": (25, 5), "ro6_t_11": (30, 5)}
_ROAMING = {"ro6_t_8": (15, 3), "ro6_t_9": (18, 5)}


def initialize_blackflow_residents(run, game, *, entry_version=None, floor_four_version=None):
    if (
        game["theme"] == "rogue_6" and game["mode"] == "NORMAL"
        and not game.get("predefined") and game["modeGrade"] >= RESIDENT_MIN_GRADE
    ):
        residents = run.setdefault(BLACKFLOW_RESIDENTS, {"zones": {}})
        if entry_version is not None:
            residents["entryVersion"] = entry_version
        if floor_four_version is not None:
            residents["floorFourVersion"] = floor_four_version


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
    independent_zones = {residents.get("entryZone"), residents.get("floorFourZone")}
    if any(area for key, area in zones.items() if key not in independent_zones):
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


def _entry_routes(adjacency, entry, exits, step_budget, step_gains):
    queue = deque([((entry,), step_budget)])
    while queue:
        path, steps = queue.popleft()
        node = path[-1]
        if node in exits:
            yield path
        elif steps > 0:
            queue.extend(
                ((*path, target), steps - 1 + step_gains.get(target, 0))
                for target in adjacency.get(node, ()) if target not in path
            )


def seed_blackflow_resident_entry(
    run, *, zone_index, seed, adjacency, entry, exits, empty_nodes, repeatable_nodes, step_budget, step_gains, stages,
):
    """Place a floor-II encounter only if either resident battle leads to a legal exit."""
    residents = run.get(BLACKFLOW_RESIDENTS, {})
    zone_key = str(zone_index)
    if residents.get("entryVersion") != 1 or zone_key in residents["zones"]:
        return {}

    holds = tuple(stage for stage in _STRONGHOLDS if stage in stages)
    roamers = tuple(stage for stage in _ROAMING if stage in stages)
    if not holds or not roamers:
        return {}
    choices = sorted(set(empty_nodes) - {entry, *exits})
    paths = tuple(_entry_routes(adjacency, entry, exits, step_budget, step_gains))
    rng = Random(f"{seed}:{zone_index}:residents")
    rng.shuffle(choices)

    best_hold, best_roamers = None, []
    for hold in choices:
        before_hold = [path[:path.index(hold)] if hold in path else path for path in paths]
        reachable = {node for path in before_hold for node in path}
        nearby = _distances(adjacency, hold)
        blocked = {*exits, *repeatable_nodes, hold}
        # Until nonempty occupation is wired, only place roamers with no legal next cell.
        roaming = [
            node for node in choices
            if node in reachable and nearby.get(node, 6) <= 5
            and all(target in blocked for target in adjacency.get(node, ()))
        ]
        for path, prefix in zip(paths, before_hold):
            if hold not in path:
                continue
            candidates = [node for node in roaming if node not in prefix][:3]
            if len(candidates) > len(best_roamers):
                best_hold, best_roamers = hold, candidates
    if best_hold is None:
        return {}

    placed = {best_hold: _new_resident(rng.choice(holds))}
    placed.update({node: _new_resident(rng.choice(roamers)) for node in best_roamers})
    residents["zones"][zone_key] = placed
    residents["entryZone"] = zone_key
    return {node: {"stageId": resident["stageId"]} for node, resident in placed.items()}


def _floor_four_placement(adjacency, entry, exits, choices, landing_nodes, step_budget, step_gains):
    # Check the bypass for every cell the roamers could occupy as the player moves.
    paths = tuple(_entry_routes(adjacency, entry, exits, step_budget, step_gains))
    excluded = set(adjacency) - landing_nodes
    layouts = []
    for hold in choices:
        hold_paths = [path[:path.index(hold)] for path in paths if hold in path]
        if not hold_paths:
            continue
        bypass = {node for path in paths if hold not in path for node in path}
        nearby = _distances(adjacency, hold)
        ranges = {
            node: _distances(adjacency, node, excluded | {hold}).keys()
            for node in choices if node != hold and nearby.get(node, 6) <= 5
        }
        roamers = [node for node, reach in ranges.items() if reach <= bypass]
        for count in range(1, min(3, len(roamers)) + 1):
            for group in combinations(roamers, count):
                reachable = set().union(*(ranges[node] for node in group))
                if not any(reachable.isdisjoint(path) for path in hold_paths):
                    continue
                occupied = {hold, *group}
                if any(landing_nodes.intersection(adjacency.get(node, ())) - occupied for node in group):
                    layouts.append((hold, group))
    return max(layouts, key=lambda layout: len(layout[1]), default=(None, ()))


def seed_blackflow_resident_floor_four(
    run, *, zone_index, seed, adjacency, entry, exits, empty_nodes, landing_nodes, step_budget, step_gains, stages,
):
    residents = run.get(BLACKFLOW_RESIDENTS, {})
    zone_key = str(zone_index)
    if residents.get("floorFourVersion") != 1 or zone_key in residents["zones"]:
        return {}

    holds = tuple(stage for stage in _STRONGHOLDS if stage in stages)
    roamers = tuple(stage for stage in _ROAMING if stage in stages)
    if not holds or not roamers:
        return {}
    choices = sorted(set(empty_nodes) - {entry, *exits})
    rng = Random(f"{seed}:{zone_index}:residents")
    rng.shuffle(choices)
    hold, roaming = _floor_four_placement(adjacency, entry, exits, choices, landing_nodes, step_budget, step_gains)
    if hold is None:
        return {}

    placed = {hold: _new_resident(rng.choice(holds))}
    placed.update({node: _new_resident(rng.choice(roamers)) for node in roaming})
    residents["zones"][zone_key] = placed
    residents["floorFourZone"] = zone_key
    return {node: {"stageId": resident["stageId"]} for node, resident in placed.items()}


def migrate_blackflow_residents(
    run, *, zone_index, seed, move_number, adjacency, eligible, grid_nodes, traversed,
):
    residents = run.get(BLACKFLOW_RESIDENTS, {})
    if residents.get("floorFourVersion") != 1 or residents.get("floorFourZone") != str(zone_index):
        return

    area = _area(run, zone_index)
    available = {
        node for node in eligible - area.keys() - traversed
        if grid_nodes[node]["show"] and grid_nodes[node]["state"] == 0 and "savage" not in grid_nodes[node]["content"]
    }
    # A cell occupied at the start stays unavailable throughout this move.
    for origin, resident in sorted(area.items()):
        if origin in traversed or resident["phase"] != "active" or resident["stageId"] not in _ROAMING:
            continue
        content = grid_nodes[origin]["content"]
        if "savage" not in content or content["savage"]["stageId"] != resident["stageId"]:
            continue
        choices = sorted(available.intersection(adjacency.get(origin, ())))
        if not choices:
            continue
        target = Random(f"{seed}:{zone_index}:{move_number}:{origin}:resident").choice(choices)
        grid_nodes[target]["content"]["savage"] = content["savage"].copy()
        del content["savage"]
        area[target] = area.pop(origin)
        available.remove(target)


def blackflow_resident_replay_sources(run, *, zone_index, adjacency, eligible, grid_nodes):
    roaming = {
        node for node, resident in _area(run, zone_index).items()
        if resident["phase"] == "active" and resident["stageId"] in _ROAMING
        and "savage" in grid_nodes[node]["content"]
        and grid_nodes[node]["content"]["savage"]["stageId"] == resident["stageId"]
    }
    # A lost response can leave the old marker on a predecessor of a roaming resident.
    return {
        node for node in eligible
        if "savage" not in grid_nodes[node]["content"] and roaming.intersection(adjacency.get(node, ()))
    }


def _new_resident(stage_id):
    return {"stageId": stage_id, "phase": "active"}


def _area(run, zone_index):
    return run.get(BLACKFLOW_RESIDENTS, {}).get("zones", {}).get(str(zone_index), {})


def resident_battle_rewards(run, *, zone_index, node_id, stage_id):
    resident = _area(run, zone_index).get(node_id)
    if resident is None or resident["phase"] != "active" or resident["stageId"] != stage_id:
        return None
    return _STRONGHOLDS.get(stage_id) or _ROAMING.get(stage_id)


def is_roaming_resident(stage_id):
    return stage_id in _ROAMING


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
