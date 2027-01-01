from collections import Counter

from ....const.filepath import SANDBOX_PERM_TABLE
from ....util.const_json_loader import const_json_loader
from ....util.helper import decode_battle_log
from ....quest.stage import COMPLETE, FAILED, PASSED
from .manager import (
    ASSESSMENT_KEY,
    BATTLE_ATTEMPT_KEY,
    V2_GUIDE_NODE,
    V2_TOPIC,
    active_reclamation_battle,
)
from .base import (
    STARTER_PLANTER, deployment_counts, planter_count, record_deployed_facilities, record_planters,
    record_spectacle, spectacle_counts,
)
from .base_animal import (
    CAGES, HOME as HOME_NODE, capture_costs, capture_items, clear_destroyed_pens, has_wildlife, shiny_animals,
)
from .drops import add_broken_drops, pay_battle_bonus
from .economy import add_balance, can_afford, debit
from .layout import BATTLE, record_block, record_leaders, roll_layout
from .missions import finish_town_mission_battle, refresh_v2_missions
from .progress import (
    _record_v2_craft_units, record_v2_achievement, record_v2_blocks, record_v2_catches, record_v2_cave_clear,
)
from .special import (
    active_challenge, record_v2_zone_unlock, reveal_v2_neighbors,
)
from .racing import RACES, capture_racers, refresh_v2_racing
from .guides import GAME_START_GUIDE, complete_v2_guide
from .hunt_dungeon_1 import launcher_supplied
from .raid_rewards import pay_raid_rewards
from .raids import active_raids, settle_raids
from .rare_raids import FORTRESS, count_crabs, record_fortress_win, refresh_crab_quest
from .rare_animals import MESSENGER, PREY, keep_animal_health, settle_rare_animals, shiny_uni_enemy
from .rift import (
    active_rift, bind_fixed_order, bind_rift_order_visit, capture_rift_target, finish_rift_order_visit,
    prepare_fixed_rift, replay_finished_rift_battle, settle_rift, update_rift_objectives, variant_rift_runes,
)
from .rift_animals import move_prey, place_rift_animals, reveal_prey, rift_animals
from .rift_registry import RIFTS, rift_on_map, variant_rift
from .runes import refresh_v2_runes, supply_runes
from .talks import read_talks
from .town_mission import TOWNS
from .upgrades import refresh_block_upgrades
from .visitors import finish_visitor_talks, refresh_visitors, visitor_runes
from .weather import WORST_LEVEL, weather_runes
from .variant_rift_map import VARIANT_TARGET_NODE, VARIANT_TARGET_RAID_ID
from .story_progress import (
    bind_story_battle, close_story_intro, commit_story_raids, evaluate_story_raids,
    finish_story_battle, story_battle_allowed,
)
from ....util.run_random import uuid4


HOME = 1
OUTPOST = 2
_HUNTING = 6
MARKET = 13
RACER_CAPTURE = 16
UNLOCKED = 2
COMPLETED = 2
# 游猎精油 and 追猎发射台 catch animals without a cage.
_HUNTING_TOOLS = ("sandbox_1_tactical_39", "sandbox_1_tactical_43")
_LURES = {f"sandbox_1_tactical_{number}" for number in range(44, 50)}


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


def _variant_rift_raid(rift, dungeon, node_id, stage_id, raid_ids):
    rift_id = rift.get("rift")
    entry = variant_rift(rift_id)
    if (
        not entry or rift["coreComplete"]
        or node_id != rift.get("targetNode", VARIANT_TARGET_NODE) or VARIANT_TARGET_RAID_ID not in raid_ids
    ):
        return
    raid = dungeon["enemy"]["enemyRush"][VARIANT_TARGET_RAID_ID]
    target = entry.targets.get(rift.get("reservation", {}).get("mainTarget"))
    if target and stage_id != target.stage:
        return
    if raid["groupKey"] in entry.prey and raid["src"]["id"] == rift_id:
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
    raid_ids = active_raids(dungeon, node_id)
    ordinary = rift is None and not active_challenge(world)
    game = dungeon["game"]
    index = request.get("squadIdx")
    # The market starts directly with squad -1, including on a challenge map.
    market_visit = index == -1 and node["type"] == MARKET and not raid_ids
    troop = world.theme["troop"]
    squads = troop["squad"]
    if not market_visit and (type(index) is not int or not 0 <= index < len(squads)):
        return _error("Unknown Reclamation Algorithm squad")

    previous = active_reclamation_battle(world.extra)
    if (
        previous and previous["node"] == node_id and previous["squad"] == index
        and previous["day"] == game["day"] and previous.get("riftId") == (rift["id"] if rift else None)
    ):
        return dict(previous["start"])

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
    if market_visit:
        operators, tools = [], []
    else:
        squad = squads[index]
        operators = _squad_operators(manager.player_data, squad["slots"].copy())
        tools = squad["tools"].copy()
        if operators is None or not _valid_tools(world.detail, tools):
            return _error("Reclamation Algorithm squad is unavailable")
    if not visit:
        # The client lets such a squad start and counts these operators as absent.
        busy = _unavailable_operators(world.theme, troop)
        operators = [operator for operator in operators if operator not in busy]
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
    if not market_visit:
        manager.calc_extra_rune()
    if not rift and not market_visit:
        start["extraRunes"].extend(supply_runes(manager.player_data, world.theme, world.detail))
    refresh_v2_runes(world)
    refresh_block_upgrades(world, dungeon, node_id)
    roll_layout(dungeon["stage"]["node"][node_id], (BATTLE,))
    if not visit and not raid_ids:
        start["shinyAnimals"] = shiny_animals(dungeon["stage"]["node"][node_id])
        start["shinyUniEnemy"] = shiny_uni_enemy(dungeon, node_id)
    fixed = rift_on_map(game["mapId"]) if rift else None
    if fixed and fixed.map_rune:
        start["extraRunes"].append(fixed.map_rune)
    if rift and not visit:
        start["extraRunes"].extend(variant_rift_runes(rift))
    if not visit:
        game["ap"] -= ap_cost
        cook["drink"] -= drink_cost
        troop["usedChar"] = [*troop["usedChar"].copy(), *operators]
    if ordinary and node_id == V2_GUIDE_NODE:
        # This guide sends no finishStory request. Its last step starts this visit.
        complete_v2_guide(world, GAME_START_GUIDE)
    attempt = {
        "id": battle_id, "topic": V2_TOPIC, "node": node_id, "squad": index,
        "day": game["day"], "raidIds": raid_ids, "visit": visit, "spent": ap_cost, "operators": operators,
        "start": start, "mapId": game["mapId"], "stageId": node["stageId"],
    }
    carried = _carried_items(world, tools)
    if carried and not visit:
        attempt["carried"] = carried
        cages = [item for item in carried if item in (*CAGES, *_HUNTING_TOOLS)]
        if cages and not raid_ids and (node["type"] == _HUNTING or has_wildlife(node["stageId"])):
            attempt["cages"] = cages
    if rift:
        attempt["riftId"] = rift["id"]
        if launcher_supplied(rift) and not visit and not raid_ids and (
            node["stageId"] in ("sandbox_1_97", "sandbox_1_102", "sandbox_1_104")
            or not rift.get("expanded") and node["type"] == _HUNTING
        ):
            attempt["launcherSupplied"] = True
        objective = _variant_rift_raid(rift, dungeon, node_id, node["stageId"], raid_ids)
        targets = objective["enemy"][0][0] if objective is not None else len(rift_animals(dungeon, node_id))
        if targets:
            attempt["riftObjective"] = targets
            launcher = "sandbox_1_tactical_43"
            if launcher in tools and _tool_in_stock(world.theme, launcher):
                attempt["riftLauncher"] = True
        if fixed and fixed.rift_battle_started:
            fixed.rift_battle_started(rift, dungeon, attempt)
    if not visit:
        start["extraRunes"].extend(weather_runes(world.detail, dungeon, node_id))
        attempt["weatherLv"] = dungeon["map"]["node"][node_id]["weatherLv"]
    if ordinary:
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
            if standard_tool_count:
                _record_v2_craft_units(world, "toolBattles", 1)
        if ap_cost:
            close_story_intro(world)
        if not visit and not raid_ids:
            bind_fixed_order(world, attempt)
        binding, runes = bind_story_battle(world, node_id, raid_ids)
        if binding:
            attempt["story"] = binding
        if (
            not raid_ids and not visit and ap_cost > 0 and game["mapId"] == "sandbox_1_main_0"
            and node_id in TOWNS and node["stageId"] == TOWNS[node_id][0]
        ):
            attempt["townMission"] = True
        if visit:
            refresh_visitors(world.theme, world.extra, world.detail, new_day=False)
            runes += visitor_runes(world, node_id)
            order_visit = bind_rift_order_visit(world, node_id, node["stageId"])
            if order_visit:
                attempt.update(order_visit)
        for rune in runes:
            if rune not in start["extraRunes"]:
                start["extraRunes"].append(rune)
    world.leave_interrupted_battle()
    world.extra[BATTLE_ATTEMPT_KEY] = attempt
    return dict(start)


def _tool_in_stock(theme, item):
    tactical = theme["build"]["tactical"]
    return item in tactical and tactical[item] > 0


def _carried_items(world, tools):
    """Tell how many of each tool and facility in the toolbox come along."""
    build, limit = world.theme["build"], world.detail["basicConst"]["toolCntLimitInSquad"]
    stock = {**build["building"].copy(), **build["tactical"].copy()}
    return {item: min(stock[item], limit) for item in tools if stock.get(item, 0) > 0}


def _item_drops(detail, output):
    """The client counts drops in item units under the id of the tree, rock or animal."""
    drops = output.get("entityDroppedThisLevel")
    if not isinstance(drops, dict):
        return output
    # Units still lying at a tree or rock were dropped but not picked up.
    left = Counter()
    for entity in output.get("entityStatus") or ():
        if type(count := entity["value"].get("extraParam")) is int:
            left[entity["key"]["entityId"]] += count
    traps, enemies = (detail["rewardConfigData"][key] for key in ("trapRewardDict", "enemyRewardDict"))
    items = Counter()
    for entity, count in drops.items():
        if type(count) is not int:
            continue
        if entity in traps:
            items[traps[entity]["rewardItemId"]] += max(0, count - left[entity])
        else:
            items[enemies[entity]["rewardItemId"] if entity in enemies else entity] += count
    return {**output, "entityDroppedThisLevel": dict(items)}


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


def _used_items(world, attempt, output):
    """Count the carried items that were used; the client reports what is left of them."""
    left = output.get("constructItems") or {}
    used = Counter()
    for item, count in attempt.get("carried", {}).items():
        tool = world.detail["itemTrapData"][item]
        if tool["itemType"] == "TACTICAL" and tool["buffId"]:
            used[item] = 1
        elif type(left.get(item)) is int and 0 <= left[item] < count:
            used[item] = count - left[item]
    return used


def _settle_carried(world, attempt, output, stock, standing):
    """Take the used items out of the stock, except those that were paid since `stock` was read."""
    used = _used_items(world, attempt, output)
    build = world.theme["build"]
    for item, count in used.items():
        kind = "tactical" if item in build["tactical"] else "building"
        paid = standing[item] if kind == "building" else stock[item] - build[kind][item]
        if count > paid:
            build[kind][item] = max(0, build[kind][item] - count + paid)
    lures = sum(count for item, count in used.items() if item in _LURES)
    if lures:
        _record_v2_craft_units(world, "lures", lures)


def _settle_cages(world, attempt, output):
    """Take home the animals that were caught and pay for the cages; return the costs and gains."""
    cages = _attempt_cages(attempt)
    build = world.theme["build"]
    supplied = "launcherSupplied" in attempt
    captured = capture_items(world.detail, attempt["stageId"], output) if cages or supplied else {}
    amount = sum(captured.values())
    used = _used_items(world, attempt, output)
    if any(used[item] for item in _HUNTING_TOOLS):
        spent = Counter()
    elif sum(used[item] for item in CAGES) >= amount > 0:
        spent = Counter({item: used[item] for item in CAGES if used[item]})
    else:
        spent = capture_costs([item for item in cages if item in CAGES], output.get("placedItems") or [], amount)
    if spent is None and supplied:
        spent = Counter()
    if not captured or spent is None or not can_afford(build["tactical"], spent):
        return [], []
    debit(build["tactical"], spent)
    for item, count in captured.items():
        add_balance(build["animal"], item, count)
    record_v2_catches(world, V2_TOPIC, captured)
    return [[{"id": item, "count": count} for item, count in rows.items()] for rows in (spent, captured)]


def _settle_buildings(world, manager, dungeon, node_id, placed_items):
    if not placed_items:
        return Counter()
    node, stage = dungeon["map"]["node"][node_id], dungeon["stage"]["node"][node_id]
    node_type = node["type"]
    buildings = stage["building"].copy()
    previous_spectacles = spectacle_counts(world, buildings)
    previous_planters = planter_count(buildings)
    occupied = {tuple(row["pos"]): row["key"] for row in buildings}
    before = {(tuple(row["pos"]), row["key"]) for row in buildings if row["hpRatio"] > 0}
    observed = {}
    accepted = []
    rows = {}
    for row in _persistent_buildings(world.detail, placed_items):
        rows[(row["key"]["position"]["row"], row["key"]["position"]["col"]), row["key"]["itemId"]] = row
    for (point, item), row in list(rows.items()):
        old = occupied.get(point)
        # The client reports a destroyed facility with no health beside the one that was built in its place.
        if old not in (None, item) and row["value"]["hpRatio"] and (point, old) in rows and not rows[point, old]["value"]["hpRatio"]:
            accepted.append(rows.pop((point, old)))
            del occupied[point]
    for row in rows.values():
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
    recipes = world.detail["craftItemData"]
    if node_type == HOME:
        limits = world.theme["base"]["trapLimit"]
        removed = {point for point, row in observed.items() if row["value"]["hpRatio"] == 0}
        kept = occupied.keys() - removed
        remaining = [row for row in buildings if tuple(row["pos"]) in kept]
        counts = deployment_counts(world.detail, remaining)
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
        if node_type == HOME:
            trap = world.detail["itemTrapData"][item]["trapId"]
            if trap in limits and counts[trap] >= limits[trap]:
                continue
            counts[trap] += 1
        spent[item] += 1
        placed.add((point, item))
        accepted.append(row)
    if accepted:
        manager.apply_battle_buildings(node_id, accepted, retain_damage=True, stage=stage)
        if node_id == HOME_NODE:
            clear_destroyed_pens(world, stage)
    for item, count in spent.items():
        stock[item] -= count
    buildings = stage["building"].copy()
    record_spectacle(world, previous_spectacles, buildings, spent)
    record_planters(world, previous_planters, buildings, spent)
    record_deployed_facilities(world, node, before, buildings, placed)
    refresh_block_upgrades(world, dungeon, node_id)
    return spent


def _record_base_condition(stage, trap_id, statuses, field="base"):
    bases = stage[field].copy()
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
    stage[field] = bases


def _keep_leader_health(raid_map, raid_ids, reported):
    """Store how much health the leaders of a raid have left."""
    for uid in raid_ids:
        for key, status in (reported.get(uid) or {}).items():
            health, mode = status.get("hpRatio"), status.get("modeIndex")
            if type(health) is not int or type(mode) is not int or not 0 <= health <= 10000:
                continue
            raid = raid_map[uid]
            leaders = raid["boss"].copy() if "boss" in raid else {}
            raid["boss"] = {**leaders, key: {"hpRatio": health, "modeIndex": mode}}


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
    if 4 in defeated:
        record_v2_achievement(world, "achieve_3_11")
    if 1 in defeated:
        _record_v2_craft_units(world, "eliteRaids", defeated.count(1))
    world.extra[ASSESSMENT_KEY] = world.checkpoints


def _finish_variant_rift_raid(world, rift, dungeon, attempt, output, *, won, retreat, dropped):
    raid_ids = attempt["raidIds"]
    raids = dungeon["enemy"]["enemyRush"]
    before = sum(row[0] for uid in raid_ids for _, row in raids[uid]["enemy"])
    raid = _variant_rift_raid(rift, dungeon, attempt["node"], attempt["stageId"], raid_ids)
    if raid is None or raid["enemy"][0][0] != attempt.get("riftObjective"):
        return [before, before]
    cleared = RIFTS.get(rift["rift"]).target_cleared(
        world, raid, output, won=won, retreat=retreat, dropped=dropped,
    )
    if cleared is None:
        return None
    if not cleared and won:
        cleared = capture_rift_target(world, rift, attempt, output, raid["groupKey"])
    if cleared:
        raid["enemy"] = [[0, raid["enemy"][0][1]]]
        raid["state"] = 1
        _complete_target(world, rift)
        return [before, before - attempt["riftObjective"]]
    return [before, before]


def _complete_target(world, rift):
    rift["coreComplete"] = True
    game_info = world.theme["riftInfo"]["gameInfo"]
    total = game_info["mainProgress"][1]
    game_info["mainProgress"] = [total, total]
    game_info["pin"] = None


def _finish_rift_animals(world, rift, dungeon, attempt, output, *, won):
    """Take the animals which were beaten, caught or led to the exit off the block."""
    animals = rift_animals(dungeon, attempt["node"])
    waiting = dict(animals)
    for uid, animal in animals.items():
        kind = animal["rareAnimalType"]
        if kind == MESSENGER:
            if uid not in (output.get("messengerReachExitUids") or ()):
                continue
        elif kind == PREY and not won:
            continue
        elif (output.get("uniEnemyDeathDetail") or {}).get(uid) in (1, 2):
            if not capture_rift_target(world, rift, attempt, output, animal["enemyGroupKey"], uid):
                continue
        elif uid in (output.get("huntedUniEnemies") or ()):
            if kind == PREY:
                _record_v2_craft_units(world, "beastsBeaten", 1)
        else:
            continue
        del waiting[uid]
        del dungeon["enemy"]["rareAnimal"][uid]
    if not animals or len(waiting) == len(animals):
        return
    if not waiting:
        _complete_target(world, rift)
        return
    game_info = world.theme["riftInfo"]["gameInfo"]
    total = game_info["mainProgress"][1]
    game_info["mainProgress"] = [total - len(waiting), total]


def _finish_rift_battle(world, manager, rift, dungeon, attempt, output, *, won, retreat, kills, dropped, gathered):
    fixed = rift_on_map(dungeon["game"]["mapId"])
    if fixed and fixed.battle_reported:
        error = fixed.battle_reported(world, rift, attempt, output, won=won, retreat=retreat)
        if error:
            return error

    node_id = attempt["node"]
    raids = dungeon["enemy"]["enemyRush"]
    raid_ids = attempt["raidIds"]
    stock = world.theme["build"]["tactical"].copy()
    costs, gains = [], []
    counts = []
    destroyed = False
    raid_entry = variant_rift(rift["rift"]) if rift.get("partners") else fixed
    if raid_ids and raid_entry and raid_entry.raid_battle:
        outcome = raid_entry.raid_battle(world, rift, dungeon, attempt, output, won=won, retreat=retreat)
        if isinstance(outcome, dict):
            return outcome
        counts, destroyed = outcome
    elif raid_ids and variant_rift(rift.get("rift")):
        counts = _finish_variant_rift_raid(
            world, rift, dungeon, attempt, output, won=won, retreat=retreat, dropped=dropped,
        )
        if counts is None:
            return _error("Invalid Reclamation rift prey outcome")
    elif raid_ids:
        before = sum(row[0] for uid in raid_ids for _, row in raids[uid]["enemy"])
        counts = [before, before]
    elif not attempt["visit"] and (won or retreat):
        stage = dungeon["stage"]["node"][node_id]
        if output.get("exploredMap"):
            stage["view"] = output["exploredMap"]
        stage["state"] = max(stage["state"], COMPLETED if won else 1)
        record_block(stage, output)
        reveal_v2_neighbors(dungeon["map"], node_id)
        costs, gains = _settle_cages(world, attempt, output)
        _finish_rift_animals(world, rift, dungeon, attempt, output, won=won)

    if not raid_ids and not attempt["visit"]:
        record_leaders(dungeon["stage"]["node"][node_id], output, settled=won or retreat)
    if raid_ids:
        _keep_leader_health(raids, raid_ids, output.get("bossStatus") or {})
        # A battle that began against the raid of an older save leaves the animals behind.
        place_rift_animals(dungeon)
    if not attempt["visit"] and not rift.get("partners"):
        keep_animal_health(dungeon, node_id, output)
        if rift.get("movingPrey"):
            move_prey(dungeon, node_id)
            reveal_prey(dungeon)
    standing = _settle_buildings(world, manager, dungeon, node_id, output.get("placedItems") or [])
    if not attempt["visit"]:
        update_rift_objectives(
            world, rift, dungeon, output, won=won, retreat=retreat, kills=kills,
            catches=gains, gathered=gathered,
        )
    _settle_carried(world, attempt, output, stock, standing)

    if won and attempt.get("weatherLv") == WORST_LEVEL:
        record_v2_achievement(world, "achieve_3_12")
    success = won and not (raid_ids and counts[1])
    finish = {
        "success": success,
        "isEnemyRush": bool(raid_ids), "enemyRushCount": counts,
        "rewards": gains, "costItems": costs,
        "randomRewards": pay_battle_bonus(world.theme, world.detail, rift=rift) if success and not attempt["visit"] else [],
    }
    attempt["finish"] = finish
    if destroyed:
        settle_rift(world, {}, final_battle=attempt)
    return dict(finish)


def _attempt_cages(attempt):
    return attempt.get("cages", [CAGES[0]] if attempt.get("mothCage") else [])


def finish_reclamation_battle(world, manager):
    from .progress import record_opening_reclamation_v2_battle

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
    reported_drops = output
    output = _item_drops(world.detail, output)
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
    # The harvest excludes broken chests and refunds from dismantled buildings.
    gathered = output.get("entityDroppedThisLevel") or {}
    if "stageId" in attempt and not attempt["raidIds"]:
        output = add_broken_drops(world.detail, dungeon["stage"]["node"][attempt["node"]], output)

    retreat = result.get("giveUp") == 1
    won = result["completeState"] >= PASSED and not retreat
    if rift:
        finish = _finish_rift_battle(
            world, manager, rift, dungeon, attempt, output,
            won=won, retreat=retreat, kills=result.get("killCnt", 0),
            dropped=reported_drops.get("entityDroppedThisLevel"), gathered=gathered,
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
    if isinstance(reported, dict):
        # The client also lists the raids that were beaten on this block before; rare animals are settled apart.
        reported = {
            uid: rows for uid, rows in reported.items()
            if not uid.startswith("ra_") and (uid not in raid_map or any(row[0] for _, row in raid_map[uid]["enemy"]))
        }
    if raid_ids and (not isinstance(reported, dict) or set(reported).difference(raid_ids)):
        return _error("Reported enemies do not match the active Reclamation raid")
    try:
        ordinary_raids, story_results = evaluate_story_raids(world, attempt, raid_map, reported, won)
    except ValueError as error:
        return _error(str(error))
    explore = not raid_ids and not attempt["visit"] and (won or retreat)
    stock = world.theme["build"]["tactical"].copy()
    if explore:
        drops = output.get("entityDroppedThisLevel") or {}
        resources = _resource_rewards(world.theme, drops)
        record_block(stage, output)
        if (
            attempt.get("mapId") == main["game"]["mapId"]
            and attempt["stageId"] == node["stageId"] == result.get("stageId")
        ):
            costs, gains = _settle_cages(world, attempt, output)
            resources.extend(gains)
        if output.get("exploredMap"):
            stage["view"] = output["exploredMap"]
        opened_zones = reveal_v2_neighbors(main["map"], node_id)
        if not world._require_main_world():
            for zone_id in opened_zones:
                record_v2_zone_unlock(world, zone_id)
            record_v2_blocks(world)
    if not raid_ids and not attempt["visit"]:
        record_leaders(stage, output, settled=won or retreat)
        if explore:
            record_v2_cave_clear(world, V2_TOPIC, node_id, node, stage)
    if raid_ids:
        counts, defeated = settle_raids(raid_map, ordinary_raids, reported, won)
    if node_id == HOME_NODE and "trap" in stage:
        _record_base_condition(stage, STARTER_PLANTER, output.get("entityStatus") or [], "trap")
    if raid_ids and node["type"] == HOME and "base" in stage:
        _record_base_condition(stage, world.game_const["baseTrapId"], output.get("entityStatus") or [])
        if world._require_base():
            won = False
    if story_results:
        story_counts, story_defeated = commit_story_raids(world, raid_map, story_results, won)
        counts = [counts[0] + story_counts[0], counts[1] + story_counts[1]]
        defeated.extend(story_defeated)
    if raid_ids:
        # A lost battle leaves the enemies of a story raid as they were.
        fought = raid_ids if won else ordinary_raids
        _keep_leader_health(raid_map, fought, output.get("bossStatus") or {})
    resources.extend(pay_raid_rewards(world.theme, [raid_map[uid]["groupKey"] for uid in raid_ids if raid_map[uid]["state"]]))
    if won or retreat:
        resources.extend(settle_rare_animals(world.theme, node_id, output, raid=bool(raid_ids)))
    keep_animal_health(main, node_id, output)
    standing = _settle_buildings(world, manager, main, node_id, output.get("placedItems") or [])
    _settle_carried(world, attempt, output, stock, standing)

    first_clear = not raid_ids and not attempt["visit"] and won and stage["state"] < COMPLETED
    if first_clear:
        stage["state"] = COMPLETED
    elif explore and stage["state"] == 0:
        stage["state"] = 1
    if active_challenge(world):
        world.theme["challenge"]["cur"]["enemyKill"] += len(defeated)
    else:
        _record_activity(world, attempt, first_clear, defeated)
        count_crabs(world, reported_drops)
        refresh_crab_quest(world.theme)
        talks = read_talks(world.detail, output)
        finish_story_battle(
            world, attempt, won=won, retreat=retreat, entities=output.get("entityStatus") or (),
            talks=talks,
        )
        finish_rift_order_visit(world, attempt, talks, won=won, retreat=retreat)
        if won or retreat:
            finish_visitor_talks(world, talks)
        if won and attempt.get("weatherLv") == WORST_LEVEL:
            record_v2_achievement(world, "achieve_3_12")
        if won and not attempt["visit"] and node["type"] == OUTPOST:
            _record_v2_craft_units(world, "outpostBattles", 1)
        if not raid_ids and not attempt["visit"] and (won or retreat and attempt.get("fixedOrder")):
            prepare_fixed_rift(world, attempt, talks)
        if won and not raid_ids and not attempt["visit"]:
            if node["type"] == FORTRESS:
                record_fortress_win(world, node_id)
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
    success = won and not (raid_ids and counts[1])
    finish = {
        "success": success,
        "isEnemyRush": bool(raid_ids),
        "enemyRushCount": counts,
        "rewards": resources,
        "randomRewards": pay_battle_bonus(world.theme, world.detail) if success and not attempt["visit"] else [],
        "costItems": costs,
    }
    attempt["finish"] = finish
    if finish["success"]:
        record_opening_reclamation_v2_battle(world.player_data, V2_TOPIC, attempt)
    return dict(finish)
