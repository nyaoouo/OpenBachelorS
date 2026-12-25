from collections import deque
from random import Random

from ..game import RUN_PROGRESS
from ..map import GRID_EMPTY
from .battle_pay import RELIC_RARITY
from .grid_zone import BLACKFLOW_LAYOUTS, grid_links, zone_start


BLACKFLOW_RESIDENTS = "blackflowResidents"
# The BATTLE_SAVAGE bit of the client's RoguelikeEventType. Floors built before this node keep a marked empty cell.
SAVAGE_NODE = 134217728
RESIDENT_STRONGHOLD_CLEAR = "resident_stronghold_clear"
RESIDENT_MIN_GRADE = 4
# LOCAL, for 据点 on 25, 70 and 80 % of floors II, IV and V: a quarter of floors II have no cell far enough.
RESIDENT_CHANCES = {2: 0.34, 4: 0.7, 5: 0.8}

# Base experience and Originium Ingots from the Blackflow special-battle table.
# https://prts.wiki/w/沉沦者的黑流树海
_STRONGHOLDS = {"ro6_t_10": (25, 5), "ro6_t_11": (30, 5)}
_ROAMING = {"ro6_t_8": (15, 3), "ro6_t_9": (18, 5)}
STRONGHOLD_STAGES, ROAMING_STAGES = tuple(_STRONGHOLDS), tuple(_ROAMING)
RESIDENT_STAGES = (*_STRONGHOLDS, *_ROAMING)
# observed counts, lubiao.wiki, not official weights: the ticket of a 据点 and of a roaming resident.
_STRONGHOLD_TICKETS = {
    "pioneer": 755, "warrior": 733, "tank": 711, "sniper": 709, "caster": 735, "support": 688, "medic": 719,
    "special": 728, "double_1": 239, "double_2": 252, "double_3": 254, "double_4": 247, "double_1_vip": 23,
    "double_2_vip": 27, "double_3_vip": 18, "double_4_vip": 27,
}
_ROAMING_TICKETS = {
    "pioneer": 280, "warrior": 268, "tank": 285, "sniper": 277, "caster": 292, "support": 298, "medic": 282,
    "special": 280, "double_1": 104, "double_2": 87, "double_3": 72, "double_4": 98, "double_1_vip": 11,
    "double_2_vip": 15, "double_3_vip": 14, "double_4_vip": 8,
}
# observed, lubiao.wiki: (share of the wins in percent, rarity weights, options) of their relic row.
_STRONGHOLD_RELICS = (100, {"NORMAL": 12, "RARE": 53, "SUPER_RARE": 35}, 1)
_ROAMING_RELICS = (32, RELIC_RARITY, 1)


def initialize_residents(run, game):
    if (
        game["mode"] == "NORMAL"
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


def _near_stages(links, cell, area, leaving=None):
    """Stages of the residents that share a neighbour with a cell."""
    return {
        area[other]["stageId"] for middle in links[cell] for other in links[middle]
        if other not in (cell, leaving) and other in area and area[other]["phase"] != "removed"
    }


def _place_roamers(rng, placed, cells, count, *, links, start):
    """Add up to count roamers; one way from the start stays free."""
    for cell in rng.sample(cells, len(cells)):
        if len(placed) > count:
            break
        # A battle request without a route finds its target by the stage.
        stages = [stage for stage in _ROAMING if stage not in _near_stages(links, cell, placed)]
        if stages and not set(links[start]) <= {*placed, cell}:
            placed[cell] = _new_resident(rng.choice(stages))


def draw_residents(run, *, floor, zone_index, seed, links, start, exits, empty_nodes):
    """Draw the 据点 and 流窜居民 of a floor built from a layout; returns their stages by node id.

    links is grid_links of the floor. Residents start on empty_nodes; roamers move on to other nodes later.
    """
    residents = run.get(BLACKFLOW_RESIDENTS)
    rng = Random(f"{seed}:{zone_index}:residents")
    if residents is None or floor not in RESIDENT_CHANCES or rng.random() >= RESIDENT_CHANCES[floor]:
        return {}
    distances = _distances(links, start)
    # Nothing can be walked past an exit.
    on_foot = _distances(links, start, exits)
    holds = sorted(cell for cell in empty_nodes if cell in on_foot and distances[cell] >= 4)
    if not holds:
        return {}
    hold = rng.choice(holds)
    placed = {hold: _new_resident(rng.choice(tuple(_STRONGHOLDS)))}
    nearby = _distances(links, hold)
    choices = sorted(cell for cell in empty_nodes if cell in on_foot and cell != hold and nearby[cell] <= 5)
    _place_roamers(rng, placed, choices, rng.randrange(4), links=links, start=start)
    residents["zones"][str(zone_index)] = placed
    return {cell: resident["stageId"] for cell, resident in placed.items()}


def draw_residents_around(seed, *, links, start, hold, empty_nodes, count):
    """A 据点 on a given node with this many roamers."""
    rng = Random(seed)
    placed = {hold: _new_resident(rng.choice(tuple(_STRONGHOLDS)))}
    _place_roamers(rng, placed, sorted(empty_nodes - {hold, start}), count, links=links, start=start)
    return placed


def settle_residents_around(run, zone, seed, **drawing):
    """Draw them for a floor being built and give the 据点 its node."""
    placed = draw_residents_around(seed, **drawing)
    run[BLACKFLOW_RESIDENTS]["zones"][str(zone["index"])] = placed
    _build_strongholds(zone["nodes"], {cell: resident["stageId"] for cell, resident in placed.items()})


def _build_strongholds(nodes, stages):
    for node_id, stage_id in stages.items():
        if stage_id in _STRONGHOLDS:
            nodes[node_id].update(type=SAVAGE_NODE, stage=stage_id)


def mark_roamers(run, zone_index, grid_nodes):
    """Put the marks of the drawn roamers on the grid cells of a new floor."""
    for cell, resident in _area(run, zone_index).items():
        if resident["stageId"] in _ROAMING:
            grid_nodes[cell]["content"]["savage"] = {"stageId": resident["stageId"]}


def is_stronghold(run, zone_index, node_id):
    """Whether the 据点 of a floor stands, or stood, on a node."""
    return _area(run, zone_index).get(node_id, {}).get("stageId") in _STRONGHOLDS


def residents_roam(run, zone_index):
    """Whether roamers move: on every floor built from a layout, and on floor IV of the older floors."""
    residents = run.get(BLACKFLOW_RESIDENTS)
    return residents is not None and (
        str(zone_index) in run.get(BLACKFLOW_LAYOUTS, {}) or residents.get("floorFourZone") == str(zone_index)
    )


def migrate_residents(
    run, *, zone_index, seed, move_number, adjacency, eligible, grid_nodes, traversed,
):
    if not residents_roam(run, zone_index):
        return

    area = _area(run, zone_index)
    built = str(zone_index) in run.get(BLACKFLOW_LAYOUTS, {})
    available = {
        node for node in sorted(eligible - area.keys() - traversed)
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
        if built:
            choices = [
                cell for cell in choices
                if resident["stageId"] not in _near_stages(adjacency, cell, area, leaving=origin)
            ]
        if not choices:
            continue
        target = Random(f"{seed}:{zone_index}:{move_number}:{origin}:resident").choice(choices)
        grid_nodes[target]["content"]["savage"] = content["savage"].copy()
        del content["savage"]
        area[target] = area.pop(origin)
        available.remove(target)


def _new_resident(stage_id):
    return {"stageId": stage_id, "phase": "active"}


def _area(run, zone_index):
    return run.get(BLACKFLOW_RESIDENTS, {}).get("zones", {}).get(str(zone_index), {})


def resident_battle_rewards(run, *, zone_index, node_id, stage_id):
    resident = _area(run, zone_index).get(node_id)
    if resident is None or resident["phase"] != "active" or resident["stageId"] != stage_id:
        return None
    return _STRONGHOLDS.get(stage_id) or _ROAMING.get(stage_id)


def resident_terms(stage_id):
    """The ticket kinds and the relic row of a resident, as keywords of battle_rewards."""
    if stage_id in _STRONGHOLDS:
        return {"ticket_weights": (_STRONGHOLD_TICKETS,), "relic_rule": _STRONGHOLD_RELICS}
    return {"ticket_weights": (_ROAMING_TICKETS,), "relic_rule": _ROAMING_RELICS}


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


def concede_resident_battle(run, *, zone_index, node_id, stage_id):
    """A resident who beat a run which goes on leaves too; finish_resident_reward then closes his cell."""
    if resident_battle_rewards(run, zone_index=zone_index, node_id=node_id, stage_id=stage_id) is not None:
        _area(run, zone_index)[node_id]["phase"] = "reward_pending"


def pending_resident_reward(run, *, zone_index, node_id, stage_id):
    resident = _area(run, zone_index).get(node_id)
    return resident is not None and resident["phase"] == "reward_pending" and resident["stageId"] == stage_id


def finish_resident_reward(run, *, zone_index, node_id, stage_id):
    if not pending_resident_reward(run, zone_index=zone_index, node_id=node_id, stage_id=stage_id):
        return False
    _area(run, zone_index)[node_id]["phase"] = "removed"
    return True


def standing_stronghold(run, zone_index):
    """(node id, stage) of the unbeaten 据点 of a floor, else None."""
    for node_id, resident in _area(run, zone_index).items():
        if resident["phase"] == "active" and resident["stageId"] in _STRONGHOLDS:
            return node_id, resident["stageId"]
    return None


class ResidentMixin:
    def node_type_name(self, node):
        return "BATTLE_SAVAGE" if node["type"] == SAVAGE_NODE else super().node_type_name(node)

    def settle_residents(self, zone, floor):
        """Draw the residents of a new floor and build the node of the 据点, before the floor is hidden."""
        progress = self.player_data.extra_save.save_obj[RUN_PROGRESS]
        nodes, start = zone["nodes"], zone_start(progress, zone["index"])
        cells = self.resident_landing_nodes(progress, zone["index"], nodes)
        boss = self.get_node_type_int(self.theme_id, self.NodeType.BOSS_BATTLE)
        stages = draw_residents(
            progress, floor=floor, zone_index=zone["index"], seed=self.procedural_seed(), links=grid_links(nodes),
            start=self.get_node_idx(start["x"], start["y"]),
            exits={key for key, node in nodes.items() if node.get("zone_end") or node["type"] == boss},
            empty_nodes={key for key in cells if nodes[key]["type"] == GRID_EMPTY},
        )
        _build_strongholds(nodes, stages)
