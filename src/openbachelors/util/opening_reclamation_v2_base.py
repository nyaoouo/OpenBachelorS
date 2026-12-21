from collections import Counter

from .opening_mission import copy_mission_state
from .opening_reclamation_v2_base_animal import (
    HOME, HOME_STAGE, LARGE_PEN, PEN, PEN_KEY, _livestock, animal_rooms, livestock_products,
    place_animal, placement_available, reported_rooms_match, resolve_repeated_placements,
    save_livestock, saved_livestock,
)
from .opening_reclamation_v2_economy import add_balance, can_afford, debit, economy_error
from .opening_reclamation_v2_progress import record_v2_achievement


PLACE = 1
UPGRADE = 2
WITHDRAW = 3
REPAIR = 4
REPAIR_ALL = 5
PLACE_ANIMAL = 6
OUTPOST = 2
FORWARD_CAMP = 14
FORWARD_CAMP_STAGE = "sandbox_1_32"
HOME_TYPES = (1, OUTPOST, FORWARD_CAMP)
PLANTER = "sandbox_1_building_1"
WHEAT = "sandbox_1_wheat"
DRY = 1
BASE_LEVEL_ACHIEVEMENTS = {3: "achieve_2_1", 6: "achieve_2_2", 7: "achieve_2_20"}
CORRAL_ACHIEVEMENTS = ((PEN, 10, "achieve_2_23"), (LARGE_PEN, 4, "achieve_2_24"))
SPECTACLE = "SPECTACLE"
PLANTER_GOAL = 8
FACILITY_GOAL = 20


def _base_buildings(world):
    main = world.theme["main"]
    home = world.detail["mapData"][world._game()["mapId"]]["centerNodeId"]
    if "stage" not in main:
        return ()
    return main["stage"]["node"][home]["building"]


def _upgrade_ready(world, conditions):
    for _, condition in conditions:
        args = condition["param"]
        if condition["limitCond"] == "DayCross":
            if world._game()["day"] <= int(args[0]):
                return False
        elif condition["limitCond"] == "HomeBuildingHas":
            count = sum(
                row["key"] == args[1] and row["hpRatio"] > 0
                for _, row in _base_buildings(world)
            )
            if count < int(args[0]):
                return False
        elif condition["limitCond"] == "RacingCatch":
            from .opening_reclamation_v2_racing import racing_catches

            if racing_catches(world) < int(args[0]):
                return False
        elif condition["limitCond"] == "PassHuntRiftLevel":
            from .opening_reclamation_v2_hunt_rift import HUNT_RIFT_ID

            if "riftInfo" not in world.theme or world.theme["riftInfo"] is None:
                return False
            info = world.theme["riftInfo"]
            levels = info["completedDifficultyLevel"] if "completedDifficultyLevel" in info else {}
            if int(args[1]) != 1 or HUNT_RIFT_ID not in levels or levels[HUNT_RIFT_ID] < int(args[0]):
                return False
        else:
            return False
    return True


def _shop_slots(detail, *, racing=False):
    items = ("sandbox_1_wood", "sandbox_1_water", "sandbox_1_stone",
             "sandbox_1_crab", "sandbox_1_wheat")
    if racing:
        items += (detail["racingData"]["constData"]["slugItemId"],)
    choices = {}
    for _, row in detail["shopGoodData"]:
        item = row["itemId"]
        if item in items and row["itemPoolId"].startswith("gold_common"):
            if item not in choices or (row["value"], row["goodId"]) < (
                choices[item]["value"], choices[item]["goodId"],
            ):
                choices[item] = row
    return [
        {"goodId": row["goodId"], "stock": row["stock"], "sortId": index,
         "oriPrice": row["value"], "nowPrice": row["value"]}
        for index, item in enumerate(items) if (row := choices.get(item)) is not None
    ]


def advance_v2_base(world, detail, day, interval):
    shop = world.get("shop")
    if shop and shop["unlock"] and (day - 1) % interval == 0:
        shop["day"] = day
        racing = world.get("racing", {})
        shop["slots"] = _shop_slots(detail, racing=racing.get("unlock", False))
    troop = world["troop"]
    foods = troop.get("food", {})
    expires = [char for char, row in foods.items() if 0 <= row["day"] <= day]
    for char in expires:
        del foods[char]
        if world.get("buff"):
            world["buff"]["rune"]["char"].pop(char, None)
    main = world["main"]
    stages = main.get("stage", {}).get("node", {})
    home = detail["mapData"][main["game"]["mapId"]]["centerNodeId"]
    if home not in stages:
        return
    stage = stages[home]
    products = []
    if main["map"]["season"]["type"] != DRY:
        wheat = 2 * sum(row["key"] == PLANTER and row["hpRatio"] > 0 for row in stage["building"])
        if wheat:
            products.append({"itemId": WHEAT, "count": wheat})
    if home == HOME and world.get(PEN_KEY):
        products.extend(
            {"itemId": item, "count": count} for item, count in livestock_products(world, detail, stage).items()
        )
    for product in products:
        item = product["itemId"]
        balance = world["bank"]["coin"] if item == detail["basicConst"]["goldItemId"] else world["bag"]["material"]
        add_balance(balance, item, product["count"])
    if products:
        main["report"]["daily"]["baseProduct"] = products


def upgrade_base(world, _request):
    theme = world.theme
    base = theme["base"]
    level = base["baseLv"]
    upgrades = world.detail["baseUpdate"]
    if level >= len(upgrades):
        return economy_error("Reclamation base is already at maximum level")
    row = upgrades[level]
    if not _upgrade_ready(world, row["conditions"]):
        return economy_error("Reclamation base upgrade prerequisite is incomplete")
    bag = theme["bag"]["material"]
    costs = row["items"].copy()
    if not can_afford(bag, costs):
        return economy_error("Not enough Reclamation materials")
    debit(bag, costs)
    new_level = row["baseLevel"]
    base["baseLv"] = new_level
    achievement = BASE_LEVEL_ACHIEVEMENTS.get(new_level)
    if achievement and achievement in world.detail["achievementData"]:
        complete = theme["collect"]["complete"]
        previous = complete["achievement"].copy() if "achievement" in complete else []
        if achievement not in previous:
            complete["achievement"] = [*previous, achievement]
    if level == 1:
        base["portableUnlock"] = base["outpostUnlock"] = True
        theme["shop"] = {"unlock": True, "day": world._game()["day"],
                         "slots": _shop_slots(world.detail, racing=theme["racing"]["unlock"])}
        graph = world.detail["mapData"][world._game()["mapId"]]
        nodes = theme["main"]["map"]["node"]
        portable = graph["monthModeNodeId"]
        if portable in nodes and nodes[portable]["state"] < 2:
            nodes[portable]["state"] = 2
    return {}


def _position(operation):
    pos = operation.get("pos")
    if not isinstance(pos, dict) or type(pos.get("row")) is not int or type(pos.get("col")) is not int:
        return
    return [pos["row"], pos["col"]]


def _repair(rows, detail, coins, currency):
    damaged = [row for row in rows if row["hpRatio"] < 10000]
    recipes = detail["craftItemData"]
    if any(row["key"] not in recipes for row in damaged):
        return False
    cost = sum(recipes[row["key"]]["repairCost"] for row in damaged)
    if coins[currency] < cost:
        return False
    coins[currency] -= cost
    for row in damaged:
        row["hpRatio"] = 10000
    return True


def _apply_operation(operation, buildings, inventory, materials, coins, detail, home):
    kind = operation.get("type")
    currency = detail["basicConst"]["goldItemId"]
    if kind == REPAIR_ALL:
        return _repair(buildings, detail, coins, currency)
    point = _position(operation)
    if point is None:
        return False
    current = next((row for row in buildings if row["pos"] == point), None)
    requested = operation.get("buildingId")
    recipes = detail["craftItemData"]
    if kind == PLACE:
        if (
            current is not None or requested not in detail["buildingItemData"]
            or inventory.get(requested, 0) <= 0
            or (not home and recipes[requested]["type"] == "BASE_BUILDING")
        ):
            return False
        inventory[requested] -= 1
        direction = operation.get("dir")
        buildings.append({"key": requested, "pos": point, "hpRatio": 10000, "dir": direction})
        return True
    if current is None or (requested is not None and requested != current["key"]):
        return False
    item = current["key"]
    if item not in recipes:
        return False
    recipe = recipes[item]
    if kind == WITHDRAW:
        if recipe["materialItems"] is not None:
            for material, amount in recipe["materialItems"]:
                refund = amount * recipe["withdrawRatio"] * current["hpRatio"] // 1_000_000
                if refund:
                    add_balance(materials, material, refund)
        buildings.remove(current)
        return True
    if kind == REPAIR:
        return _repair([current], detail, coins, currency)
    if kind == UPGRADE:
        target = detail["itemTrapData"][item]["updatedItemId"]
        upgrade = recipe["upgradeItems"]
        if not target or upgrade is None or not can_afford(materials, upgrade.copy()):
            return False
        if not _repair([current], detail, coins, currency):
            return False
        debit(materials, upgrade.copy())
        current["key"] = target
        return True
    return False


def _building_runes(buildings, detail):
    traps = detail["itemTrapData"]
    return Counter(
        traps[item["key"]]["buffId"] for item in buildings
        if item["key"] in traps and traps[item["key"]]["buffId"]
    )


def _usable_corrals(buildings):
    return {
        tuple(row["pos"]): row["key"] for row in buildings
        if row["key"] in (PEN, LARGE_PEN) and row["hpRatio"] > 0
        and placement_available((), row["pos"], row["key"])
    }


def _corral_populations(corrals, occupants, animal_corrals):
    return Counter(
        corral for row in occupants
        if (corral := corrals.get(tuple(row["pos"]))) is not None and animal_corrals.get(row["item"]) == corral
    )


def _is_spectacle(traps, item):
    return item in traps and traps[item]["itemTag"] == SPECTACLE


def spectacle_counts(world, buildings):
    traps = world.detail["itemTrapData"]
    return Counter(row["key"] for row in buildings if row["hpRatio"] > 0 and _is_spectacle(traps, row["key"]))


def record_spectacle(world, previous, buildings, spent):
    current = spectacle_counts(world, buildings)
    if world._require_main_world() is None and any(current[item] > previous[item] for item in spent):
        record_v2_achievement(world, "achieve_2_5")


def planter_count(buildings):
    return sum(row["key"] == PLANTER and row["hpRatio"] > 0 for row in buildings)


def record_planters(world, previous, buildings, spent):
    if (
        world._require_main_world() is None and PLANTER in spent
        and previous < PLANTER_GOAL <= planter_count(buildings)
    ):
        record_v2_achievement(world, "achieve_2_3")


def is_forward_camp(node):
    return node["type"] == FORWARD_CAMP and node["stageId"] == FORWARD_CAMP_STAGE


def record_deployed_facilities(world, node, before, buildings, placed):
    if not placed or world._require_main_world():
        return
    if node["type"] == OUTPOST:
        achievement = "achieve_2_7"
    elif is_forward_camp(node) and node["state"] >= 2:
        base = world.theme["base"]
        if "portableUnlock" not in base or not base["portableUnlock"]:
            return
        achievement = "achieve_2_6"
    else:
        return
    catalog = world.detail["buildingItemData"]
    previous = {pos for pos, item in before if item in catalog}
    # Upgrading a facility changes its key without undoing its paid placement.
    paid_positions = {pos for pos, _ in placed}
    current = {
        tuple(row["pos"])
        for row in buildings if row["hpRatio"] > 0 and row["key"] in catalog
    }
    if len(previous) < FACILITY_GOAL <= len(current & (previous | paid_positions)):
        record_v2_achievement(world, achievement)


def save_home_buildings(world, request):
    theme = world.theme
    main = theme["main"]
    nodes = main["map"]["node"]
    node_id = request.get("nodeId")
    if not isinstance(node_id, str) or node_id not in nodes:
        return economy_error("Unknown Reclamation building node")
    node = nodes[node_id]
    node_type = node["type"]
    if node_type not in HOME_TYPES or (
        node_type != 1 and theme["base"]["baseLv"] < world.game_const["outpostConstructUnlockLevel"]
    ):
        return economy_error("This Reclamation building location is locked")
    operations = request.get("operation")
    if not isinstance(operations, list):
        return economy_error("Invalid Reclamation building operations")
    stage = main["stage"]["node"][node_id]
    buildings = stage["building"].copy()
    previous = _building_runes(buildings, world.detail)
    previous_spectacles = spectacle_counts(world, buildings)
    previous_planters = planter_count(buildings)
    inventory = copy_mission_state(theme["build"]["building"])
    materials = copy_mission_state(theme["bag"]["material"])
    coins = copy_mission_state(theme["bank"]["coin"])
    ordinary_pen = (
        not theme["status"]["isChallenge"] and node_id == HOME and nodes[node_id]["stageId"] == HOME_STAGE
    )
    stock = copy_mission_state(theme["build"]["animal"]) if ordinary_pen and "animal" in theme["build"] else {}
    previous_stock = stock.copy()
    previous_occupants = saved_livestock(world.extra) if ordinary_pen else []
    previous_corrals = _usable_corrals(buildings) if previous_occupants else {}
    occupants = previous_occupants.copy()
    previous_animals = stage["animal"].copy() if ordinary_pen and "animal" in stage else []
    placements = Counter()
    before = {(tuple(row["pos"]), row["key"]) for row in buildings if row["hpRatio"] > 0}
    placed_here = set()
    repeats = set()
    reported = request.get("catchedAnimals")
    unavailable = "Reclamation building operation is not available"
    for operation in operations:
        if not isinstance(operation, dict):
            return economy_error(unavailable)
        kind = operation.get("type")
        pos = _position(operation)
        item = operation.get("buildingId")
        if kind == PLACE_ANIMAL:
            if not ordinary_pen or pos is None or not isinstance(item, str):
                return economy_error(unavailable)
            key = (tuple(pos), item)
            placements[key] += 1
            if not place_animal(world.detail, buildings, occupants, stock, pos, item, placements[key], repeats):
                return economy_error(unavailable)
            continue
        if kind == PLACE and ordinary_pen and pos and not placement_available(buildings, pos, item):
            return economy_error(unavailable)
        if not _apply_operation(operation, buildings, inventory, materials, coins, world.detail, node_type == 1):
            return economy_error(unavailable)
        if kind == PLACE:
            placed_here.add((tuple(pos), item))
        if kind == WITHDRAW and ordinary_pen:
            for resident in occupants.copy():
                if resident["pos"] == pos:
                    add_balance(stock, resident["item"], 1)
                    key = (tuple(pos), resident["item"])
                    repeats.discard(key)
                    placements.pop(key, None)
                    occupants.remove(resident)
    if repeats and reported:
        if not resolve_repeated_placements(world.detail, buildings, occupants, stock, repeats, reported):
            return economy_error(unavailable)
    rooms = animal_rooms(world.detail, buildings, occupants) if occupants else []
    if previous_animals and not world.extra.get(PEN_KEY) and placements:
        return economy_error(unavailable)
    if not reported_rooms_match(reported, rooms):
        return economy_error("Reclamation animal rooms do not match the placed livestock")
    runes = theme["buff"]["rune"]["global"].copy()
    current = _building_runes(buildings, world.detail)
    for rune in previous - current:
        for _ in range(previous[rune] - current[rune]):
            if rune in runes:
                runes.remove(rune)
    runes.extend((current - previous).elements())
    theme["buff"]["rune"]["global"] = runes
    theme["build"]["building"] = inventory
    theme["bag"]["material"] = materials
    theme["bank"]["coin"] = coins
    stage["building"] = buildings
    deployed = {
        row["key"] for row in buildings if row["hpRatio"] > 0 and (tuple(row["pos"]), row["key"]) in placed_here
    }
    # Repaired rows do not count toward the increase; only rows that were valid before or placed here do.
    kept = [row for row in buildings if row["hpRatio"] > 0 and (tuple(row["pos"]), row["key"]) in before | placed_here]
    record_spectacle(world, previous_spectacles, kept, deployed)
    record_planters(world, previous_planters, kept, deployed)
    record_deployed_facilities(world, node, before, buildings, placed_here)
    if ordinary_pen and (placements or world.extra.get(PEN_KEY)):
        theme["build"]["animal"] = stock
        save_livestock(world.extra, stage, occupants, rooms)
        if any(stock.get(item, 0) < count for item, count in previous_stock.items()):
            record_v2_achievement(world, "achieve_2_4")
            traps = world.detail["itemTrapData"]
            corral_by_trap = {traps[corral]["trapId"]: corral for corral in (PEN, LARGE_PEN) if corral in traps}
            animal_corrals = {
                item: corral_by_trap.get(row["targetFenceId"]) for item, row in _livestock(world.detail).items()
            }
            # Withdrawals offset placements of other species that use the same corral type.
            net_placed = Counter()
            for item, corral in animal_corrals.items():
                if corral is not None:
                    net_placed[corral] += previous_stock.get(item, 0) - stock.get(item, 0)
            previous_population = _corral_populations(previous_corrals, previous_occupants, animal_corrals)
            population = _corral_populations(_usable_corrals(buildings), occupants, animal_corrals)
            for corral, threshold, achievement in CORRAL_ACHIEVEMENTS:
                if net_placed[corral] > 0 and previous_population[corral] < threshold <= population[corral]:
                    record_v2_achievement(world, achievement)
    return {}
