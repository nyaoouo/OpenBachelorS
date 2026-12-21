from collections import Counter
from uuid import uuid4

import orjson
from fastapi import Response

from ..const.filepath import SANDBOX_PERM_TABLE
from .const_json_loader import const_json_loader
from .helper import decode_battle_log
from .opening_action_receipts import ACTION_RECEIPTS, opening_action
from .opening_quest import COMPLETE, FAILED, PASSED
from .opening_reclamation_v2 import (
    ASSESSMENT_KEY,
    BATTLE_ATTEMPT_KEY,
    V2_GUIDE_NODE,
    V2_TEMPLATE,
    V2_TOPIC,
    active_reclamation_battle,
)
from .opening_reclamation_v2_base import (
    planter_count, record_deployed_facilities, record_planters, record_spectacle, spectacle_counts,
)
from .opening_reclamation_v2_base_animal import (
    CAGES, HOME as HOME_NODE, capture_costs, capture_items, clear_destroyed_pens,
)
from .opening_reclamation_v2_economy import add_balance
from .opening_reclamation_v2_missions import finish_town_mission_battle, refresh_v2_missions
from .opening_reclamation_v2_progress import record_v2_achievement
from .opening_reclamation_v2_special import (
    active_challenge, active_side_battle, record_v2_zone_unlock, reveal_v2_neighbors,
)
from .opening_reclamation_v2_racing import RACES, capture_racers, refresh_v2_racing
from .opening_reclamation_v2_fixed_rift import (
    FIXED_RIFT_RAID_GROUP,
    FIXED_RIFT_RAID_ID,
    FIXED_RIFT_TARGET_NODE,
    FIXED_RIFT_TARGET_STAGE,
    fixed_rift_has_target_witness,
)
from .opening_reclamation_v2_fixed_rift2 import (
    FIXED_RIFT2_CENTER_NODE,
    FIXED_RIFT2_CENTER_STAGE,
    FIXED_RIFT2_ID,
    FIXED_RIFT2_MAP_ID,
    FIXED_RIFT2_RAID_GROUP,
    fixed_rift2_port_observation,
)
from .opening_reclamation_v2_fixed_rift3 import (
    FIXED_RIFT3_ID,
    FIXED_RIFT3_MAP_ID,
    FIXED_RIFT3_RAID_GROUP,
    FIXED_RIFT3_RAID_ID,
    fixed_rift3_raid_report,
)
from .opening_reclamation_v2_fixed_rift4 import (
    FIXED_RIFT4_ID,
    FIXED_RIFT4_MAP_ID,
    FIXED_RIFT4_MESSENGER_UIDS,
    FIXED_RIFT4_RAID_GROUP,
    FIXED_RIFT4_RAID_ID,
    FIXED_RIFT4_TARGET_NODE,
    FIXED_RIFT4_TARGET_STAGE,
    fixed_rift4_arrivals,
)
from .opening_reclamation_v2_fixed_rift5 import (
    FIXED_RIFT5_BOSS_UID,
    FIXED_RIFT5_MAP_ID,
    FIXED_RIFT5_TARGET_NODE,
    FIXED_RIFT5_TARGET_STAGE,
    fixed_rift5_boss_outcome,
)
from .opening_reclamation_v2_hunt_rift import (
    HUNT_RIFT_ID, HUNT_RIFT_TARGET_GROUP, HUNT_RIFT_TARGET_STAGE, HUNT_RIFT_TARGET_UID,
    hunt_rift_target_result,
)
from .opening_reclamation_v2_random_rift import (
    RANDOM_RIFT_ID, RANDOM_RIFT_RAID_GROUP, RANDOM_RIFT_TARGET_STAGE, random_rift_target_cleared,
)
from .opening_reclamation_v2_rift import (
    active_rift, bind_rift_order_visit, capture_rift_target, finish_rift_order_visit, prepare_fixed_rift,
    replay_finished_rift_battle, settle_rift, update_rift_objectives, variant_rift_runes,
)
from .opening_reclamation_v2_town_mission import TOWNS
from .opening_reclamation_v2_variant_rift_map import VARIANT_TARGET_NODE, VARIANT_TARGET_RAID_ID
from .opening_reclamation_v2_story_progress import (
    bind_story_battle, close_story_intro, commit_story_raids, evaluate_story_raids,
    finish_story_battle, story_battle_allowed,
)


HOME = 1
MARKET = 13
RACER_CAPTURE = 16
UNLOCKED = 2
COMPLETED = 2
_CAPTURE_RECEIPT = "ra_v2_capture_finish"
_RIFT_RUNES = {
    FIXED_RIFT2_MAP_ID: "sandbox_1_dungeon_specialbuff_01",
    FIXED_RIFT3_MAP_ID: "sandbox_1_dungeon_specialbuff_02",
    FIXED_RIFT4_MAP_ID: "sandbox_1_dungeon_specialbuff_03",
}


def _error(message):
    return {"result": 1, "error": message}


def _squad_operators(player, slots):
    roster = player["troop"]["chars"]
    operators = []
    for slot in slots:
        if slot is None:
            continue
        char = slot.get("charInstId")
        if char in (-1, 0):
            continue
        if type(char) is not int or str(char) not in roster or char in operators:
            return None
        operators.append(char)
    return operators


def _valid_tools(detail, tools):
    basic = detail["basicConst"]
    if any(not isinstance(item, str) or item not in detail["itemTrapData"] for item in tools):
        return False
    counts = Counter(tools)
    return len(counts) <= basic["toolboxCapacity"] and all(
        n <= basic["toolCntLimitInSquad"] for n in counts.values()
    )


def set_reclamation_squad(world, manager):
    error = None if active_rift(world) else world._require_playable_world()
    if error:
        return error
    request = manager.request_json
    index = request.get("index")
    squads = world.theme["troop"]["squad"]
    if type(index) is not int or not 0 <= index < len(squads):
        return _error("Unknown Reclamation Algorithm squad")
    slots = request.get("slots")
    tools = request.get("tools")
    if not isinstance(slots, list) or len(slots) > world.detail["basicConst"]["squadCharCapacity"]:
        return _error("Invalid Reclamation Algorithm squad slots")
    if any(slot is not None and not isinstance(slot, dict) for slot in slots):
        return _error("Invalid Reclamation Algorithm squad slots")
    if _squad_operators(manager.player_data, slots) is None:
        return _error("Invalid Reclamation Algorithm operators")
    if not isinstance(tools, list) or not _valid_tools(world.detail, tools):
        return _error("Invalid Reclamation Algorithm tools")
    manager.sandboxPerm_sandboxV2_setSquad()
    return {}


def _active_raids(main, node_id):
    raids = main["enemy"]["enemyRush"]
    found = []
    for uid, raid in raids:
        route = raid["path"]
        if len(route) and route[0] == node_id and any(row[0] > 0 for _, row in raid["enemy"]):
            found.append(uid)
    return found


def _is_fixed_rift4_escort(dungeon, node_id, stage_id, active_raids):
    if (
        (node_id, stage_id) != (FIXED_RIFT4_TARGET_NODE, FIXED_RIFT4_TARGET_STAGE)
        or FIXED_RIFT4_RAID_ID not in active_raids
    ):
        return False
    raid = dungeon["enemy"]["enemyRush"][FIXED_RIFT4_RAID_ID]
    return (
        raid["groupKey"] == FIXED_RIFT4_RAID_GROUP
        and raid["src"]["id"] == FIXED_RIFT4_ID and raid["day"] == 1
    )


def _variant_rift_raid(rift, dungeon, node_id, stage_id, raid_ids):
    rift_id = rift.get("rift")
    if (
        rift_id not in (RANDOM_RIFT_ID, HUNT_RIFT_ID) or rift["coreComplete"]
        or node_id != rift.get("targetNode", VARIANT_TARGET_NODE) or VARIANT_TARGET_RAID_ID not in raid_ids
    ):
        return
    if rift_id == RANDOM_RIFT_ID:
        target_stage, group = RANDOM_RIFT_TARGET_STAGE, RANDOM_RIFT_RAID_GROUP
    else:
        target_stage, group = HUNT_RIFT_TARGET_STAGE, HUNT_RIFT_TARGET_GROUP
    raid = dungeon["enemy"]["enemyRush"][VARIANT_TARGET_RAID_ID]
    if stage_id == target_stage and raid["groupKey"] == group and raid["src"]["id"] == rift_id:
        return raid


def _unavailable_operators(theme, troop):
    unavailable = set(troop["usedChar"].copy())
    if "supply" in theme and theme["supply"] is not None:
        unavailable.update(theme["supply"]["char"].copy())
    if "mission" in theme and theme["mission"] is not None:
        for _, squad in theme["mission"]["squad"]:
            if "charList" in squad:
                unavailable.update(squad["charList"].copy())
    return unavailable


def _drink_cost(basic, operator_count):
    if operator_count == 0:
        return basic["emptySquadDrinkCost"]
    if operator_count <= basic["miniSquadCharCapacity"]:
        return basic["miniSquadDrinkCost"]
    return basic["normalSquadDrinkCost"]


def start_reclamation_battle(world, manager):
    rift = active_rift(world)
    error = None if rift else world._require_playable_world()
    if error:
        return error
    if active_side_battle(world.extra):
        return _error("Reclamation side battle is still active")
    error = world._require_base()
    if error:
        return error
    request = manager.request_json
    dungeon = world.theme["rift"] if rift else world.theme["main"]
    nodes = dungeon["map"]["node"]
    node_id = request.get("nodeId")
    if not isinstance(node_id, str) or node_id not in nodes or nodes[node_id]["state"] < UNLOCKED:
        return _error("Reclamation Algorithm node is unavailable")
    node = nodes[node_id]
    raid_ids = _active_raids(dungeon, node_id)
    ordinary = rift is None and not active_challenge(world)
    game = dungeon["game"]
    index = request.get("squadIdx")
    # The client sends -1 for the free guide visit without selecting a squad.
    guide_visit = (
        type(index) is int and index == -1 and ordinary
        and node_id == V2_GUIDE_NODE and node["type"] == MARKET and not raid_ids
    )
    troop = world.theme["troop"]
    squads = troop["squad"]
    if not guide_visit and (type(index) is not int or not 0 <= index < len(squads)):
        return _error("Unknown Reclamation Algorithm squad")

    previous = active_reclamation_battle(world.extra)
    if previous:
        if (
            previous["node"] == node_id and previous["squad"] == index
            and previous["day"] == game["day"]
            and previous.get("riftId") == (rift["id"] if rift else None)
        ):
            return dict(previous["start"])
        return _error("Reclamation Algorithm battle is still active")

    if node_id in RACES:
        return _error("This Reclamation node requires the race entry")
    stage = world.detail["stageData"][node["stageId"]]
    if ordinary and not story_battle_allowed(world, node_id, raid_ids):
        return _error("This Reclamation story gate is not open")
    rift_home = rift is not None and node_id == world.detail["mapData"][game["mapId"]]["centerNodeId"]
    visit = not raid_ids and (node["type"] in (HOME, MARKET) or rift_home)
    ap_cost = 0 if visit else stage["actionCostEnemyRush" if raid_ids else "actionCost"]
    if game["ap"] < ap_cost:
        return _error("Not enough Reclamation Algorithm decisions")
    if guide_visit:
        operators, tools = [], []
    else:
        squad = squads[index]
        operators = _squad_operators(manager.player_data, squad["slots"].copy())
        tools = squad["tools"].copy()
        if operators is None or not _valid_tools(world.detail, tools):
            return _error("Reclamation Algorithm squad is unavailable")
    if not visit and _unavailable_operators(world.theme, troop).intersection(operators):
        return _error("Reclamation Algorithm operator is unavailable")
    drink_cost = 0 if visit else _drink_cost(world.detail["basicConst"], len(operators))
    cook = world.theme["cook"]
    if cook["drink"] < drink_cost:
        return _error("Not enough Reclamation Algorithm energy drinks")

    battle_id = str(uuid4())
    start = {
        "battleId": battle_id,
        "isEnemyRush": bool(raid_ids),
        "shinyAnimals": {},
        "shinyUniEnemy": [],
        "lureInsect": [],
        "extraRunes": [],
    }
    manager.response = start
    if not guide_visit:
        manager.calc_extra_rune()
    if rift and game["mapId"] in _RIFT_RUNES:
        start["extraRunes"].append(_RIFT_RUNES[game["mapId"]])
    if rift and not visit:
        start["extraRunes"].extend(variant_rift_runes(rift))
    if not visit:
        game["ap"] -= ap_cost
        cook["drink"] -= drink_cost
        troop["usedChar"] = [*troop["usedChar"].copy(), *operators]
    attempt = {
        "id": battle_id, "topic": V2_TOPIC, "node": node_id, "squad": index,
        "day": game["day"], "raidIds": raid_ids, "visit": visit, "spent": ap_cost, "operators": operators,
        "start": start, "mapId": game["mapId"], "stageId": node["stageId"],
    }
    if rift:
        attempt["riftId"] = rift["id"]
        objective = _variant_rift_raid(rift, dungeon, node_id, node["stageId"], raid_ids)
        if objective is not None:
            attempt["riftObjective"] = objective["enemy"][0][0]
            launcher = "sandbox_1_tactical_43"
            if launcher in tools and _tool_in_stock(world.theme, launcher):
                attempt["riftLauncher"] = True
        if game["mapId"] == FIXED_RIFT4_MAP_ID and _is_fixed_rift4_escort(
            dungeon, node_id, node["stageId"], raid_ids,
        ):
            attempt["messengerUids"] = list(FIXED_RIFT4_MESSENGER_UIDS)
        if game["mapId"] == FIXED_RIFT5_MAP_ID and not visit:
            rift["usedDays"].update({str(operator): game["day"] for operator in operators})
            if (
                (node_id, node["stageId"]) == (FIXED_RIFT5_TARGET_NODE, FIXED_RIFT5_TARGET_STAGE)
                and not raid_ids and not rift["coreComplete"]
            ):
                attempt["performerUid"] = FIXED_RIFT5_BOSS_UID
    elif ordinary:
        if not visit:
            stock = world.theme["build"]["tactical"]
            emitted_runes = Counter(start["extraRunes"])
            standard_tool_count = 0
            for item, equipped in Counter(tools).items():
                tool = world.detail["itemTrapData"][item]
                if tool["itemType"] == "TACTICAL" and "buffId" in tool and tool["buffId"] and item in stock:
                    standard_tool_count += min(equipped, stock[item], emitted_runes[tool["buffId"]])
            if standard_tool_count >= 6:
                record_v2_achievement(world, "achieve_2_21")
        if ap_cost:
            close_story_intro(world)
        binding, runes = bind_story_battle(world, node_id, raid_ids)
        if binding:
            attempt["story"] = binding
        if (
            not raid_ids and not visit and ap_cost > 0 and game["mapId"] == "sandbox_1_main_0"
            and node_id in TOWNS and node["stageId"] == TOWNS[node_id][0]
        ):
            attempt["townMission"] = True
        if not raid_ids and not visit and ap_cost > 0 and node["type"] == 6:
            cages = [item for item in tools if item in CAGES and _tool_in_stock(world.theme, item)]
            if cages:
                attempt["cages"] = cages
        if visit:
            order_visit = bind_rift_order_visit(world, node_id, node["stageId"])
            if order_visit:
                attempt.update(order_visit)
        for rune in runes:
            if rune not in start["extraRunes"]:
                start["extraRunes"].append(rune)
    world.extra[BATTLE_ATTEMPT_KEY] = attempt
    return dict(start)


def _tool_in_stock(theme, item):
    tactical = theme["build"]["tactical"]
    return item in tactical and tactical[item] > 0


def _resource_rewards(theme, reported):
    table = const_json_loader[SANDBOX_PERM_TABLE]["itemData"]
    rewards = []
    for item_id, count in reported.items():
        if type(count) is not int or count <= 0:
            continue
        if not item_id.startswith(V2_TOPIC + "_") or item_id not in table:
            continue
        kind = table[item_id]["itemType"]
        if kind in ("BUILDINGMAT", "FOODMAT", "SPECIALMAT"):
            balance = theme["bag"]["material"]
        elif kind == "COIN" and item_id in theme["bank"]["coin"]:
            balance = theme["bank"]["coin"]
        else:
            continue
        balance[item_id] = (balance[item_id] if item_id in balance else 0) + count
        rewards.append({"id": item_id, "count": count})
    return rewards


def _persistent_buildings(detail, placed_items):
    for row in placed_items:
        if row["key"]["itemId"] not in detail["buildingItemData"]:
            continue
        value = row["value"]
        if type(value["hpRatio"]) is int:
            if 0 <= value["hpRatio"] <= 10000:
                yield row


def _settle_buildings(world, manager, node_id, node, stage, placed_items):
    if not placed_items:
        return
    node_type = node["type"]
    buildings = stage["building"].copy()
    previous_spectacles = spectacle_counts(world, buildings)
    previous_planters = planter_count(buildings)
    occupied = {tuple(row["pos"]): row["key"] for row in buildings}
    before = {(tuple(row["pos"]), row["key"]) for row in buildings if row["hpRatio"] > 0}
    observed = {}
    for row in _persistent_buildings(world.detail, placed_items):
        key = row["key"]
        pos = key["position"]
        point = (pos["row"], pos["col"])
        previous = observed.get(point)
        expected = occupied.get(point)
        if expected is None and previous:
            expected = previous["key"]["itemId"]
        if expected is None or expected == key["itemId"]:
            observed[point] = row

    build = world.theme["build"] if "build" in world.theme else None
    stock = build["building"] if build is not None and "building" in build else {}
    spent = Counter()
    placed = set()
    accepted = []
    recipes = world.detail["craftItemData"]
    for point, row in observed.items():
        if point in occupied:
            accepted.append(row)
            continue
        item = row["key"]["itemId"]
        if (
            row["value"]["hpRatio"] == 0 or item not in stock or stock[item] <= spent[item]
            or (node_type != HOME and recipes[item]["type"] == "BASE_BUILDING")
        ):
            continue
        spent[item] += 1
        placed.add((point, item))
        accepted.append(row)
    if accepted:
        manager.apply_battle_buildings(node_id, accepted, retain_damage=True)
        if node_id == HOME_NODE:
            clear_destroyed_pens(world, stage)
    for item, count in spent.items():
        stock[item] -= count
    buildings = stage["building"].copy()
    record_spectacle(world, previous_spectacles, buildings, spent)
    record_planters(world, previous_planters, buildings, spent)
    record_deployed_facilities(world, node, before, buildings, placed)


def _record_base_condition(stage, trap_id, statuses):
    bases = stage["base"].copy()
    for entity in statuses:
        key, value = entity["key"], entity["value"]
        if key["entityId"] != trap_id:
            continue
        if type(value["hpRatio"]) is not int or not 0 <= value["hpRatio"] <= 10000:
            continue
        pos = key["position"]
        for base in bases:
            if base["key"] == trap_id and base["pos"] == [pos["row"], pos["col"]]:
                base["hpRatio"] = value["hpRatio"]
                base["isDead"] = int(value["isDead"])
    stage["base"] = bases


def _remaining_raid(original, supplied):
    if not isinstance(supplied, list):
        return original
    updates = {}
    for offset, unit in enumerate(supplied):
        if type(unit) is int and len(supplied) == len(original):
            index, count = offset, unit
        elif isinstance(unit, dict):
            index, count = unit.get("enemyIndex"), unit.get("count")
        else:
            return original
        if (
            type(index) is not int or not 0 <= index < len(original) or index in updates
            or type(count) is not int or not 0 <= count <= original[index][0]
        ):
            return original
        updates[index] = count
    for index, count in updates.items():
        original[index][0] = count
    return original


def _settle_raids(raid_map, raid_ids, reported, won):
    before, after, defeated = 0, 0, []
    for uid in raid_ids:
        raid = raid_map[uid]
        old = raid["enemy"].copy()
        before += sum(pair[0] for pair in old)
        new = ([[0, total] for _, total in old] if won and not reported
               else _remaining_raid(old, reported.get(uid)))
        survivors = sum(pair[0] for pair in new)
        after += survivors
        if survivors:
            raid["enemy"] = new
        else:
            defeated.append(raid["enemyRushType"])
            raid["enemy"] = new
            raid["state"] = 1
    return [before, after], defeated


def _record_activity(world, attempt, first_clear, defeated):
    if attempt["visit"]:
        return
    days = world.checkpoints.setdefault("battle_days", {})
    report = days.setdefault(str(attempt["day"]), {"decisions": 0, "firstNodes": [], "raids": {}})
    report["decisions"] += attempt["spent"]
    if first_clear:
        report["firstNodes"].append(attempt["node"])
    for kind in defeated:
        key = str(kind)
        report["raids"][key] = report["raids"].get(key, 0) + 1
    if 3 in defeated:
        record_v2_achievement(world, "achieve_3_10")
    world.extra[ASSESSMENT_KEY] = world.checkpoints


def _finish_fixed_rift2_defense(world, rift, dungeon, attempt, output, won):
    raids = dungeon["enemy"]["enemyRush"]
    raid_ids = attempt["raidIds"]
    before = sum(row[0] for uid in raid_ids for _, row in raids[uid]["enemy"])
    active = [
        uid for uid in _active_raids(dungeon, FIXED_RIFT2_CENTER_NODE)
        if uid in raid_ids and raids[uid]["groupKey"] == FIXED_RIFT2_RAID_GROUP
        and raids[uid]["day"] == attempt["day"] and raids[uid]["src"]["id"] == FIXED_RIFT2_ID
    ]
    if (
        attempt["node"] != FIXED_RIFT2_CENTER_NODE
        or attempt["stageId"] != FIXED_RIFT2_CENTER_STAGE or len(active) != 1
    ):
        return [before, before], False

    port = fixed_rift2_port_observation(output.get("entityStatus"))
    if port is None:
        return [before, before], False
    stage = dungeon["stage"]["node"][FIXED_RIFT2_CENTER_NODE]
    row = stage["port"][0].copy()
    stage["port"] = [{**row, "hpRatio": port["hpRatio"], "isDead": int(port["isDead"])}]
    rift["portHp"] = port["hpRatio"]
    if not won or port["isDead"]:
        return [before, before], port["isDead"]

    counts, _ = _settle_raids(raids, active, output.get("rushEnemies") or {}, won)
    if not counts[1]:
        rift["defendedDay"] = attempt["day"]
    return counts, False


def _finish_fixed_rift3_pursuit(world, rift, dungeon, attempt, output, won):
    raids = dungeon["enemy"]["enemyRush"]
    raid_ids = attempt["raidIds"]
    before = sum(row[0] for uid in raid_ids for _, row in raids[uid]["enemy"])
    raid_id = FIXED_RIFT3_RAID_ID
    if not won or raid_id not in raid_ids or raid_id not in _active_raids(dungeon, attempt["node"]):
        return [before, before]

    raid = raids[raid_id]
    if raid["groupKey"] != FIXED_RIFT3_RAID_GROUP or raid["src"]["id"] != FIXED_RIFT3_ID or raid["day"] != 1:
        return [before, before]
    reported = output.get("rushEnemies")
    counts = fixed_rift3_raid_report(reported.get(raid_id)) if isinstance(reported, dict) else None
    if counts is None:
        return [before, before]

    previous = raid["enemy"].copy()
    if any(count > row[0] for count, row in zip(counts, previous, strict=True)):
        return None
    remaining = sum(counts)
    raid["enemy"] = [[count, row[1]] for count, row in zip(counts, previous, strict=True)]
    if not remaining:
        raid["state"] = 1
        rift["coreComplete"] = True
        world.theme["riftInfo"]["gameInfo"]["mainProgress"] = [1, 1]
    return [before, remaining]


def _finish_fixed_rift4_escort(world, rift, dungeon, attempt, output, won):
    expected = attempt.get("messengerUids")
    node_id = attempt["node"]
    if not expected or not _is_fixed_rift4_escort(
        dungeon, node_id, attempt["stageId"], _active_raids(dungeon, node_id),
    ):
        return None
    escort = dungeon["enemy"]["enemyRush"][FIXED_RIFT4_RAID_ID]
    previous = escort["enemy"].copy()
    before = sum(remaining for remaining, _ in previous)
    if not won and "messengerReachExitUids" not in output:
        return [before, before]

    arrivals = fixed_rift4_arrivals(output.get("messengerReachExitUids"), expected)
    if arrivals is None:
        return None
    if won and len(arrivals) == len(expected):
        escort["enemy"] = [[0, total] for _, total in previous]
        escort["state"] = 1
        rift["coreComplete"] = True
        world.theme["riftInfo"]["gameInfo"]["mainProgress"] = [len(arrivals), len(expected)]
        return [before, 0]
    return [before, before]


def _finish_variant_rift_raid(world, rift, dungeon, attempt, output, *, won, retreat):
    raid_ids = attempt["raidIds"]
    raids = dungeon["enemy"]["enemyRush"]
    before = sum(row[0] for uid in raid_ids for _, row in raids[uid]["enemy"])
    raid = _variant_rift_raid(rift, dungeon, attempt["node"], attempt["stageId"], raid_ids)
    if raid is None or raid["enemy"][0][0] != attempt.get("riftObjective"):
        return [before, before]
    if rift["rift"] == RANDOM_RIFT_ID:
        drops = output.get("entityDroppedThisLevel")
        cleared = isinstance(drops, dict) and random_rift_target_cleared(drops, won=won, retreat=retreat)
    else:
        death_rows = output.get("uniEnemyDeathDetail")
        cleared = hunt_rift_target_result(
            death_rows, HUNT_RIFT_TARGET_UID,
            won=won, hunted=output.get("huntedUniEnemies"),
        )
        if cleared and isinstance(death_rows, list) and death_rows and death_rows[0]["outcome"] == "defeated":
            record_v2_achievement(world, "achieve_3_28")
    if cleared is None:
        return None
    if not cleared and won:
        cleared = capture_rift_target(world, rift, attempt, output)
    if cleared:
        raid["enemy"] = [[0, raid["enemy"][0][1]]]
        raid["state"] = 1
        rift["coreComplete"] = True
        game_info = world.theme["riftInfo"]["gameInfo"]
        game_info["mainProgress"] = [1, 1]
        game_info["pin"] = None
        return [before, before - attempt["riftObjective"]]
    return [before, before]


def _finish_rift_battle(world, rift, dungeon, attempt, output, *, won, retreat, kills=0):
    rows = output.get("uniEnemyDeathDetail")
    hunted = output.get("huntedUniEnemies")
    if won and "performerUid" in attempt and (rows or hunted):
        outcome = fixed_rift5_boss_outcome(rows, attempt["performerUid"], hunted=hunted)
        if outcome is None:
            return _error("Invalid Reclamation rift performer outcome")
        if outcome == "defeated":
            rift["coreComplete"] = True
            world.theme["riftInfo"]["gameInfo"]["mainProgress"] = [1, 1]

    node_id = attempt["node"]
    raids = dungeon["enemy"]["enemyRush"]
    raid_ids = attempt["raidIds"]
    counts = []
    destroyed = False
    if raid_ids and attempt["mapId"] == FIXED_RIFT2_MAP_ID:
        counts, destroyed = _finish_fixed_rift2_defense(world, rift, dungeon, attempt, output, won)
    elif raid_ids and attempt["mapId"] == FIXED_RIFT3_MAP_ID:
        counts = _finish_fixed_rift3_pursuit(world, rift, dungeon, attempt, output, won)
        if counts is None:
            return _error("Reported Reclamation rift enemies exceed the remaining wave")
    elif raid_ids and attempt["mapId"] == FIXED_RIFT4_MAP_ID:
        counts = _finish_fixed_rift4_escort(world, rift, dungeon, attempt, output, won)
        if counts is None:
            return _error("Invalid Reclamation rift escort arrivals")
    elif raid_ids and rift.get("rift") in (RANDOM_RIFT_ID, HUNT_RIFT_ID):
        counts = _finish_variant_rift_raid(world, rift, dungeon, attempt, output, won=won, retreat=retreat)
        if counts is None:
            return _error("Invalid Reclamation rift prey outcome")
    elif raid_ids:
        before = sum(row[0] for uid in raid_ids for _, row in raids[uid]["enemy"])
        after = before
        drops = output.get("entityDroppedThisLevel")
        if (
            not rift["coreComplete"] and node_id == FIXED_RIFT_TARGET_NODE
            and attempt["stageId"] == FIXED_RIFT_TARGET_STAGE
            and FIXED_RIFT_RAID_ID in raid_ids
            and raids[FIXED_RIFT_RAID_ID]["groupKey"] == FIXED_RIFT_RAID_GROUP
            and FIXED_RIFT_RAID_ID in _active_raids(dungeon, node_id)
            and isinstance(drops, dict) and fixed_rift_has_target_witness(drops, won=won, retreat=retreat)
        ):
            raid = raids[FIXED_RIFT_RAID_ID]
            raid["enemy"] = [[0, 1]]
            raid["state"] = 1
            rift["coreComplete"] = True
            world.theme["riftInfo"]["gameInfo"]["mainProgress"] = [1, 1]
            after -= 1
        counts = [before, after]
    elif not attempt["visit"] and (won or retreat):
        stage = dungeon["stage"]["node"][node_id]
        if output.get("exploredMap"):
            stage["view"] = output["exploredMap"]
        stage["state"] = max(stage["state"], COMPLETED if won else 1)
        reveal_v2_neighbors(dungeon["map"], node_id)

    if not attempt["visit"]:
        update_rift_objectives(world, rift, dungeon, output, won=won, retreat=retreat, kills=kills)

    finish = {
        "success": won and not (raid_ids and counts[1]),
        "isEnemyRush": bool(raid_ids), "enemyRushCount": counts,
        "rewards": [], "randomRewards": [], "costItems": [],
    }
    attempt["finish"] = finish
    if destroyed:
        settle_rift(world, {}, final_battle=attempt)
    return dict(finish)


def _attempt_cages(attempt):
    return attempt.get("cages", [CAGES[0]] if attempt.get("mothCage") else [])


def _capture_receipt_delta(world, attempt, modified):
    finish = attempt.get("finish", {})
    if finish.get("success") is not True:
        return
    topic = modified.get("sandboxPerm", {}).get("template", {}).get(V2_TEMPLATE, {}).get(V2_TOPIC, {})
    build = topic.get("build", {})
    cage_costs = {row["id"]: row["count"] for row in finish["costItems"] if row["id"] in CAGES}
    animal_changes = build.get("animal", {})
    animal_rewards = {row["id"]: row["count"] for row in finish["rewards"] if row["id"] in animal_changes}
    if not cage_costs or sum(cage_costs.values()) != sum(animal_rewards.values()):
        return
    replay_build = {}
    stock = world.theme["build"]
    for bucket, items in (("tactical", cage_costs), ("animal", animal_rewards)):
        values = {item: build.get(bucket, {}).get(item) for item in items}
        current = stock[bucket] if bucket in stock else {}
        if any(type(value) is not int or item not in current or value != current[item] for item, value in values.items()):
            return
        replay_build[bucket] = values

    replay_topic = {"build": replay_build}
    node = attempt["node"]
    stage = topic.get("main", {}).get("stage", {}).get("node", {}).get(node, {})
    if "state" in stage:
        value = stage["state"]
        stages = world.theme["main"]["stage"]["node"]
        if type(value) is not int or node not in stages or "state" not in stages[node] or value != stages[node]["state"]:
            return
        replay_topic["main"] = {"stage": {"node": {node: {"state": value}}}}
    return {"modified": {"sandboxPerm": {"template": {V2_TEMPLATE: {V2_TOPIC: replay_topic}}}}, "deleted": {}}


def finish_reclamation_battle_action(world, manager, *, request):
    def finish():
        return finish_reclamation_battle(world, manager)

    attempt = world.extra.get(BATTLE_ATTEMPT_KEY)
    if (
        not request.headers.get("seqnum") or not attempt or not _attempt_cages(attempt)
        or attempt.get("riftId") or attempt.get("raidIds") or attempt.get("visit")
        or world._require_main_world() or active_side_battle(world.extra)
    ):
        return finish()
    game = world.theme["main"]["game"]
    nodes = world.theme["main"]["map"]["node"]
    node = attempt.get("node")
    if (
        attempt.get("topic") != manager.request_json.get("topicId") or attempt.get("day") != game["day"]
        or attempt.get("mapId") != game["mapId"] or node not in nodes
        or attempt.get("stageId") != nodes[node]["stageId"]
    ):
        return finish()

    identity = [attempt[key] for key in ("id", "topic", "day", "mapId", "node", "stageId")]
    payload = {"attempt": identity, "request": manager.request_json}
    player_data = manager.player_data
    if "finish" not in attempt:
        def captured():
            modified = player_data.sav_pending_delta_json.modified_dict
            return _capture_receipt_delta(world, attempt, modified) is not None

        return opening_action(player_data, request, _CAPTURE_RECEIPT, payload, finish, record_if=captured)

    previous = world.extra.get(ACTION_RECEIPTS, {}).get(_CAPTURE_RECEIPT, {})
    modified = previous.get("reply", {}).get("playerDataDelta", {}).get("modified", {})
    delta = _capture_receipt_delta(world, attempt, modified)
    if delta is None:
        return finish()
    reply = opening_action(player_data, request, _CAPTURE_RECEIPT, payload, finish, record_if=lambda: False)
    if not isinstance(reply, Response):
        return reply
    # Other parts of the original reply may describe changes that have since moved on.
    body = {**attempt["finish"], "playerDataDelta": delta}
    return Response(content=orjson.dumps(body), media_type="application/json")


def finish_reclamation_battle(world, manager):
    from .opening_reclamation_medals import record_opening_reclamation_v2_battle

    rift = active_rift(world)
    error = None if rift else world._require_playable_world()
    if error:
        return error
    request = manager.request_json
    raw = request.get("data")
    output = request.get("sandboxV2Data")
    if not isinstance(raw, str) or not isinstance(output, dict):
        return _error("Invalid Reclamation Algorithm battle result")
    try:
        result = decode_battle_log(manager.player_data, raw)
    except ValueError:
        return _error("Invalid Reclamation Algorithm battle result")
    if not isinstance(result, dict) or result.get("completeState") not in (FAILED, PASSED, COMPLETE):
        return _error("Invalid Reclamation Algorithm battle result")
    if not rift and BATTLE_ATTEMPT_KEY not in world.extra:
        replay = replay_finished_rift_battle(world, result)
        if replay is not None:
            return replay
    dungeon = world.theme["rift"] if rift else world.theme["main"]
    attempt = world.extra.get(BATTLE_ATTEMPT_KEY)
    if (
        not attempt or attempt["topic"] != request["topicId"]
        or result.get("battleId") != attempt["id"] or dungeon["game"]["day"] != attempt["day"]
        or attempt.get("riftId") != (rift["id"] if rift else None)
    ):
        return _error("Reclamation Algorithm battle is no longer active")
    if "stageId" in attempt and (
        attempt["mapId"] != dungeon["game"]["mapId"]
        or attempt["node"] not in dungeon["map"]["node"]
        or attempt["stageId"] != dungeon["map"]["node"][attempt["node"]]["stageId"]
        or result.get("stageId") not in (None, "", attempt["stageId"])
    ):
        return _error("Reclamation Algorithm battle is no longer active")
    if "finish" in attempt:
        return dict(attempt["finish"])

    retreat = result.get("giveUp") == 1
    won = result["completeState"] >= PASSED and not retreat
    if rift:
        finish = _finish_rift_battle(
            world, rift, dungeon, attempt, output, won=won, retreat=retreat, kills=result.get("killCnt", 0),
        )
        if finish.get("success") is True:
            record_opening_reclamation_v2_battle(world.player_data, V2_TOPIC, attempt)
        return finish
    main = dungeon
    node_id = attempt["node"]
    node = main["map"]["node"][node_id]
    stage = main["stage"]["node"][node_id]
    raid_ids = attempt["raidIds"]
    defeated = []
    counts = []
    resources = []
    costs = []
    raid_map = main["enemy"]["enemyRush"]
    reported = output.get("rushEnemies") or {}
    if raid_ids and (not isinstance(reported, dict) or set(reported).difference(raid_ids)):
        return _error("Reported enemies do not match the active Reclamation raid")
    try:
        ordinary_raids, story_results = evaluate_story_raids(world, attempt, raid_map, reported, won)
    except ValueError as error:
        return _error(str(error))
    explore = not raid_ids and not attempt["visit"] and (won or retreat)
    if explore:
        drops = output.get("entityDroppedThisLevel") or {}
        resources = _resource_rewards(world.theme, drops)
        cages = _attempt_cages(attempt)
        if (
            cages and attempt["mapId"] == main["game"]["mapId"]
            and attempt["stageId"] == node["stageId"] == result.get("stageId")
        ):
            build = world.theme["build"]
            captured = capture_items(world.detail, node["stageId"], output)
            spent = capture_costs(cages, output.get("placedItems") or [], sum(captured.values()))
            if spent and all(
                key in build["tactical"] and build["tactical"][key] >= n for key, n in spent.items()
            ):
                for item, count in spent.items():
                    add_balance(build["tactical"], item, -count)
                    costs.append({"id": item, "count": count})
                for item, count in captured.items():
                    add_balance(build["animal"], item, count)
                    resources.append({"id": item, "count": count})
        if output.get("exploredMap"):
            stage["view"] = output["exploredMap"]
        opened_zones = reveal_v2_neighbors(main["map"], node_id)
        if not world._require_main_world():
            for zone_id in opened_zones:
                record_v2_zone_unlock(world, zone_id)
    if raid_ids:
        counts, defeated = _settle_raids(raid_map, ordinary_raids, reported, won)
    if raid_ids and node["type"] == HOME and "base" in stage:
        _record_base_condition(stage, world.game_const["baseTrapId"], output.get("entityStatus") or [])
        if world._require_base():
            won = False
    if story_results:
        story_counts, story_defeated = commit_story_raids(world, raid_map, story_results, won)
        counts = [counts[0] + story_counts[0], counts[1] + story_counts[1]]
        defeated.extend(story_defeated)
    _settle_buildings(world, manager, node_id, node, stage, output.get("placedItems") or [])

    first_clear = not raid_ids and not attempt["visit"] and won and stage["state"] < COMPLETED
    if first_clear:
        stage["state"] = COMPLETED
    elif explore and stage["state"] == 0:
        stage["state"] = 1
    if active_challenge(world):
        world.theme["challenge"]["cur"]["enemyKill"] += len(defeated)
    else:
        _record_activity(world, attempt, first_clear, defeated)
        finish_story_battle(
            world, attempt, won=won, retreat=retreat, entities=output.get("entityStatus") or (),
            npc_output=output.get("npcOutput"),
        )
        finish_rift_order_visit(world, attempt, won=won, retreat=retreat)
        if won and not raid_ids and not attempt["visit"]:
            prepare_fixed_rift(world, node_id, node["stageId"])
            if (
                (attempt.get("townMission") or attempt.get("stoneMission"))
                and attempt["mapId"] == main["game"]["mapId"]
                and attempt["stageId"] == node["stageId"]
                and result.get("stageId") in (None, "", attempt["stageId"])
            ):
                finish_town_mission_battle(world, node_id, output.get("entityStatus"))
        if raid_ids or (explore and node_id not in TOWNS):
            refresh_v2_missions(world.theme, world.extra, world.detail)
        refresh_v2_racing(world.theme)
        if explore and node["type"] == RACER_CAPTURE:
            capture_racers(world, output.get("caughtRacers"))
    finish = {
        "success": won and not (raid_ids and counts[1]),
        "isEnemyRush": bool(raid_ids),
        "enemyRushCount": counts,
        "rewards": resources,
        "randomRewards": [],
        "costItems": costs,
    }
    attempt["finish"] = finish
    if finish["success"]:
        record_opening_reclamation_v2_battle(world.player_data, V2_TOPIC, attempt)
    return dict(finish)
