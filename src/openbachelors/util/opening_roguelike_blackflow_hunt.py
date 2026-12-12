import random


_LOCATION_KEYS = ("floor", "zoneIndex", "zoneId", "originNodeId")
_HUNT_STAGES = {
    (1, 1000, "zone_1"): "ro6_c_1_c",
    (2, 1001, "zone_2"): "ro6_c_2",
}
_HUNT_POOLS = {
    1: ("ro6_c_1", "ro6_c_1_b", "ro6_c_1_c"),
    2: ("ro6_c_2", "ro6_c_3", "ro6_c_4", "ro6_c_8"),
    4: ("ro6_c_5", "ro6_c_6", "ro6_c_7", "ro6_c_9"),
}
# Keep the selected ending and DLC island. A suffix alone does not identify a pursuit variant.
_BOSS_HUNTS = {
    "zone_3": {
        f"ro6_b_{number}{suffix}": f"ro6_b_{number}_b{suffix}"
        for number in (1, 2, 3) for suffix in ("", "_dlc1")
    },
    "zone_5": {"ro6_b_4": "ro6_b_4_b", "ro6_b_5": "ro6_b_5", "ro6_b_5_b": "ro6_b_5_b"},
    "zone_6": {"ro6_b_6": "ro6_b_6"},
    "zone_7": {"ro6_b_7": "ro6_b_7", "ro6_b_7_b": "ro6_b_7_b"},
}


def _same_location(hunt, location):
    return location is not None and all(hunt[key] == location.get(key) for key in _LOCATION_KEYS)


def _pursuit(location, grid, zone, stages, seed):
    floor, zone_id = location["floor"], location["zoneId"]
    origin = location["originNodeId"]
    if not zone or not stages or zone["index"] != location["zoneIndex"] or zone["id"] != zone_id:
        return None
    nodes = zone["nodes"]
    if floor not in range(1, 7) or zone["index"] != 999 + floor:
        return None
    if origin not in nodes or "zone_end" in nodes[origin]:
        return None
    if zone_id != f"zone_{floor}" and (floor, zone_id) not in ((4, "zone_4_1"), (6, "zone_7")):
        return None

    boss = None
    if floor in _HUNT_POOLS:
        if not any(node.get("zone_end") and "stage" not in node for node in nodes.values()):
            return None
        pool = [
            key for key in _HUNT_POOLS[floor]
            if key in stages and stages[key]["levelId"] and not stages[key]["isBoss"]
        ]
        if not pool:
            return None
        stage_id = random.Random(f"{seed}:{zone_id}:hunt").choice(pool)
    else:
        variants = _BOSS_HUNTS.get(zone_id, {})
        targets = [(key, node["stage"]) for key, node in nodes.items() if node.get("stage") in variants]
        if len(targets) != 1:
            return None
        node_id, boss = targets[0]
        # The middle boss can already be defeated before the player reaches the exit shop.
        if node_id == origin or "zones" not in grid or zone_id not in grid["zones"]:
            return None
        grid_nodes = grid["zones"][zone_id]["nodes"]
        if node_id not in grid_nodes or grid_nodes[node_id]["state"] == 2:
            return None
        stage_id = variants[boss]
        if (
            boss not in stages or stage_id not in stages or not stages[stage_id]["levelId"]
            or not stages[stage_id]["isBoss"] or stages[stage_id]["specialNodeId"] != stages[boss]["specialNodeId"]
        ):
            return None
    return {**location, "version": 2, "stageId": stage_id, "bossStageId": boss, "phase": "offered"}


def blackflow_hunt_offer(
    hunt, *, location, grid, eligible, idle, version=1, zone=None, stages=None, seed=None, empty_step=False,
):
    if not eligible or not idle or not location or not location["originNodeId"] or grid["needConfirmStepZero"]:
        return None
    floor = location["floor"]
    if hunt and (hunt["phase"] != "escaped" or hunt["floor"] >= floor):
        return None
    if version == 2:
        if grid["stepRemain"] < 0 or (grid["stepRemain"] > 0 and not empty_step):
            return None
        return _pursuit(location, grid, zone, stages, seed)

    if version != 1 or grid["stepRemain"] != 0 or empty_step:
        return None
    stage_id = _HUNT_STAGES.get((floor, location["zoneIndex"], location["zoneId"]))
    if stage_id is None:
        return None
    return {**location, "stageId": stage_id, "phase": "offered"}


def blackflow_hunt_start(hunt, *, location, stage_id=None):
    if not hunt or hunt["phase"] != "offered" or not _same_location(hunt, location):
        return None
    if stage_id not in (None, "", hunt["stageId"]):
        return None
    return {**hunt, "phase": "active"}


def blackflow_hunt_after_battle(hunt, *, result):
    if not hunt or hunt["phase"] != "active" or not _same_location(hunt, result):
        return None
    report_id = result.get("reportId")
    won = result.get("won")
    if result.get("stageId") != hunt["stageId"] or not report_id or type(won) is not bool:
        return None
    return {
        "hunt": {**hunt, "phase": "reward_pending" if won else "lost", "reportId": report_id},
        "ticketId": "rogue_6_recruit_ticket_pioneer" if won and not hunt.get("bossStageId") else None,
    }


def blackflow_hunt_after_reward(hunt, *, location, next_base_steps):
    if not hunt or hunt["phase"] != "reward_pending" or not _same_location(hunt, location):
        return None
    if next_base_steps is None:
        if hunt["floor"] not in (5, 6):
            return None
    elif next_base_steps < 1 or hunt["floor"] >= 6:
        return None
    fact = {key: hunt[key] for key in (*_LOCATION_KEYS, "stageId", "reportId")}
    return {
        "hunt": {**hunt, "phase": "escaped"},
        "relicId": "rogue_6_relic_fight_30",
        "nextFloor": hunt["floor"] + 1 if next_base_steps is not None else None,
        "stepRemain": next_base_steps - 1 if next_base_steps is not None else None,
        "fact": {**fact, "count": 1},
    }
