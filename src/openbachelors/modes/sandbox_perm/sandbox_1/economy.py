from collections import Counter

from ....util import run_random as random
from ....const.filepath import SANDBOX_PERM_TABLE
from ....mission.missions import add_mission_totals
from ....push_message import message, push
from ....util.const_json_loader import const_json_loader
from ...run_economy import economy
from .progress import (
    RECIPE_COUNT, _record_v2_craft_units, record_v2_achievement, record_v2_economy_activity, record_v2_keepsakes,
    v2_recipe_count,
)
from .recipes import available_alchemy
from .runes import refresh_v2_runes


_COOK_NOTES = "sandbox_1_craft_10"


def economy_error(message):
    return {"result": 1, "error": message}


def notice(text, **reply):
    """A reply that also shows the player a text."""
    push(reply, message("buildingUnlockWorkshopFormula", {"alert": [{"text": text, "param": []}]}))
    return reply


def no_goods(detail, action, request):
    """The goods of a refused request: the pages read these fields without a check and would throw."""
    if action is cook_food:
        return {"instId": "", "food": {"id": "", "sub": [], "count": 0}, "newBook": False}
    if action is extract_drinks:
        return {"item": item_result(detail["basicConst"]["staminaItemId"], 0)}
    if action is craft_item:
        return {"item": item_result(request.get("itemId"), 0), "toSquad": False}
    if action is alchemy and request.get("recipeId") in detail["alchemyRecipeData"]:
        return {"item": item_result(detail["alchemyRecipeData"][request["recipeId"]]["itemId"], 0)}
    return {}


def economy_precondition(world, *, challenge=False, rift=False):
    error = world._require_day_transition(challenge=challenge, rift=rift)
    if error:
        return error
    if not world.theme["status"]["isChallenge"] and world.checkpoints.get("assessment_day") == world._game()["day"]:
        return economy_error("Continue to the next Reclamation day first")


def _balance(balance, item):
    return balance[item] if item in balance else 0


def add_balance(balance, item, amount):
    balance[item] = _balance(balance, item) + amount


def can_afford(balance, costs):
    return all(_balance(balance, item) >= count for item, count in costs.items())


def debit(balance, costs):
    for item, count in costs.items():
        add_balance(balance, item, -count)


def add_keepsake(world, item):
    bag = world.theme["bag"]
    bag["craft"] = list(dict.fromkeys([*bag["craft"].copy(), item]))
    record_v2_keepsakes(world)
    refresh_v2_runes(world)


def take_dishes(cook, item, count):
    rows = [row for _, row in cook["food"] if row["id"] == item]
    if sum(row["count"] for row in rows) < count:
        return False
    for row in rows:
        taken = min(row["count"], count)
        row["count"] -= taken
        count -= taken
    return True


def pay_costs(theme, costs):
    """Take gold, materials, dishes and keepsakes given by their short names; return False when one is missing."""
    costs = {f"sandbox_1_{name}": count for name, count in costs.items()}
    for item, count in costs.items():
        if item.startswith("sandbox_1_food_"):
            if not take_dishes(theme["cook"], item, count):
                return False
        elif item.startswith("sandbox_1_craft_"):
            owned = theme["bag"]["craft"].copy()
            if item not in owned:
                return False
            theme["bag"]["craft"] = [craft for craft in owned if craft != item]
        else:
            wallet = theme["bank"]["coin"] if item == "sandbox_1_gold" else theme["bag"]["material"]
            if not can_afford(wallet, {item: count}):
                return False
            debit(wallet, {item: count})
    return True


def item_result(item, count):
    return {"id": item, "count": count}


def _valid_count(count, limit):
    return type(count) is int and 1 <= count <= limit


def _ingredient_counts(entries):
    if isinstance(entries, dict):
        pairs = entries.items()
    elif isinstance(entries, list) and all(
        isinstance(row, dict) and "id" in row and "count" in row for row in entries
    ):
        pairs = ((row["id"], row["count"]) for row in entries)
    else:
        return None
    counted = Counter()
    for item, count in pairs:
        if not isinstance(item, str) or type(count) is not int or count < 1:
            return None
        counted[item] += count
    return counted


def extract_drinks(world, request):
    from .rift import active_rift
    from .rift_registry import RIFTS

    materials = _ingredient_counts(request.get("material", {}))
    foods = _ingredient_counts(request.get("food", {}))
    if materials is None or foods is None or not (materials or foods):
        return economy_error("Invalid energy drink ingredients")
    theme = world.theme
    bag = theme["bag"]["material"]
    cook = theme["cook"]
    stored_foods = cook["food"]
    energy_data = world.detail["drinkMatData"]
    energy = 0
    for item, count in materials.items():
        if item not in energy_data or energy_data[item]["type"] != "FOODMAT":
            return economy_error("Unknown energy drink ingredient")
        if _balance(bag, item) < count:
            return economy_error("Not enough Reclamation materials")
        energy += energy_data[item]["count"] * count
    for food, count in foods.items():
        if food not in stored_foods or stored_foods[food]["count"] < count:
            return economy_error("Not enough Reclamation food")
        item = stored_foods[food]["id"]
        if item not in energy_data or energy_data[item]["type"] != "FOOD":
            return economy_error("Unknown energy drink ingredient")
        energy += energy_data[item]["count"] * count
    if theme["status"]["mode"] != 0:
        energy *= 2
    rift = active_rift(world)
    entry = RIFTS.get(rift.get("rift")) if rift else None
    if entry and entry.drink_energy:
        energy = entry.drink_energy(rift, energy)
    basic = world.detail["basicConst"]
    bottles, rest = divmod(cook["extraDrink"] + energy, basic["drinkCostOnce"])
    if not _valid_count(bottles, basic["drinkMakeLimit"]):
        return economy_error("Energy drink batch is outside the available range")
    debit(bag, materials)
    for food, count in foods.items():
        stored_foods[food]["count"] -= count
    cook["extraDrink"] = rest
    cook["drink"] += bottles
    return {"item": item_result(basic["staminaItemId"], bottles)}


def _recipe_food(table, main):
    for item, food in table:
        recipes = food["recipes"]
        if recipes is not None and any(
            Counter(recipe["mats"].copy()) == main for _, recipe in recipes
        ):
            return item


def add_food_stack(foods, item, sub, count):
    sub = sorted(sub)
    inst_id = next(
        (key for key, record in foods.copy().items() if record["id"] == item and sorted(record["sub"]) == sub),
        None,
    )
    if inst_id is None:
        suffix = len(foods) + 1
        while f"f_{suffix}" in foods:
            suffix += 1
        inst_id = f"f_{suffix}"
    else:
        count += foods[inst_id]["count"]
    food = {"id": item, "sub": sub, "count": count}
    foods[inst_id] = food
    return inst_id, food


def add_food(cook, item, count):
    """Store food gained outside cooking, which also reveals its recipes."""
    add_food_stack(cook["food"], item, [], count)
    if item not in cook["book"]:
        cook["book"][item] = 0


def cook_food(world, request):
    main, sub, count = request.get("main"), request.get("sub"), request.get("count")
    if not isinstance(main, list) or len(main) != 3 or not isinstance(sub, list) or len(sub) > 2:
        return economy_error("Invalid recipe ingredient slots")
    if not _valid_count(count, world.detail["basicConst"]["workbenchMakeLimit"]):
        return economy_error("Invalid recipe quantity")
    config = world.detail["foodMatData"]
    for selection, kind in ((main, "MAIN"), (sub, "SUB")):
        if any(not isinstance(item, str) or item not in config or config[item]["type"] != kind
               for item in selection):
            return economy_error("Unknown recipe ingredient")
    basic = world.detail["basicConst"]
    ingredients = Counter([*main, *sub, basic["specialMatWater"]])
    costs = {item: n * count for item, n in ingredients.items()}
    bag = world.theme["bag"]["material"]
    if not can_afford(bag, costs):
        return economy_error("Not enough Reclamation materials")

    recipe = _recipe_food(world.detail["foodData"], Counter(main))
    item = recipe or basic["failedCookFood"]
    cook = world.theme["cook"]
    book = cook["book"]
    new_book = item not in book
    # 《在阿尔萨兰烹饪的一百个小诀窍》 may save all ingredients.
    if _COOK_NOTES not in world.theme["bag"]["craft"].copy() or random.random() * 100 >= economy("cook.refund_percent"):
        debit(bag, costs)
    inst_id, food = add_food_stack(cook["food"], item, sub, count)
    if new_book:
        book[item] = 0
    if recipe and not world.theme["status"]["isChallenge"]:
        if v2_recipe_count(world.detail, book) >= RECIPE_COUNT:
            record_v2_achievement(world, "achieve_2_15")
    record_v2_economy_activity(world, "food", item, count, recognized_recipe=bool(recipe), seasoned=bool(recipe and sub))
    return {"instId": inst_id, "food": food, "newBook": new_book}


def _preserved_food_operator_count(world, roster, foods):
    troop = world.theme["troop"]
    if "food" not in troop or troop["food"] is None:
        return 0
    return sum(
        instance in roster and isinstance(meal, dict) and meal.get("day") == -1
        and isinstance(food_id := meal.get("id"), str) and food_id in foods and foods[food_id]["duration"] < 0
        for instance, meal in troop["food"].copy().items()
    )


def eat_food(world, manager):
    error = economy_precondition(world, challenge=True)
    if error:
        return error
    player = manager.player_data
    request = manager.request_json
    operator, inst_id = request.get("charInstId"), request.get("foodInstId")
    roster = player["troop"]["chars"]
    if type(operator) is not int or str(operator) not in roster:
        return economy_error("Unknown Reclamation operator")
    foods = world.theme["cook"]["food"]
    if not isinstance(inst_id, str) or inst_id not in foods or foods[inst_id]["count"] <= 0:
        return economy_error("Not enough Reclamation food")
    food = foods[inst_id]
    items = world.detail["foodData"]
    if food["id"] not in items:
        return economy_error("Unknown Reclamation food")
    config = world.detail["foodMatData"]
    duration = items[food["id"]]["duration"]
    if duration >= 0:
        duration += sum(
            config[ingredient]["bonusDuration"] for _, ingredient in food["sub"] if ingredient in config
        )
        duration = min(world.detail["basicConst"]["maxFoodDuration"], duration)
    ordinary_preserved = duration < 0 and not world.theme["status"]["isChallenge"]
    previous = _preserved_food_operator_count(world, roster, items) if ordinary_preserved else 0
    manager.sandboxPerm_sandboxV2_eatFood()
    world.theme["troop"]["food"][str(operator)]["day"] = (
        world._game()["day"] + duration if duration >= 0 else -1
    )
    food["count"] -= 1
    if ordinary_preserved and previous < 6 <= _preserved_food_operator_count(world, roster, items):
        record_v2_achievement(world, "achieve_2_28")
    return {}


def craft_item(world, request):
    item, count = request.get("itemId"), request.get("count")
    recipes = world.detail["craftItemData"]
    limit = world.detail["basicConst"]["workbenchMakeLimit"]
    if not isinstance(item, str) or item not in recipes or not _valid_count(count, limit):
        return economy_error("Invalid Reclamation craft")
    theme = world.theme
    recipe = recipes[item]
    if item not in theme["build"]["book"] or recipe["materialItems"] is None:
        return economy_error("Reclamation recipe is locked")
    costs = {resource: amount * count for resource, amount in recipe["materialItems"]}
    bag = theme["bag"]["material"]
    if not can_afford(bag, costs):
        return economy_error("Not enough Reclamation materials")
    made = count * recipe["outputRatio"]
    category = "tactical" if recipe["type"] == "TACTICAL" else "building"
    debit(bag, costs)
    add_balance(theme["build"][category], item, made)
    if category == "tactical":
        record_v2_economy_activity(world, category, item, made)
    elif world._require_main_world() is None:
        from .progress import _ledger

        totals = _ledger(world).setdefault("playerSummary", {})
        totals["build"] = totals.get("build", 0) + made
        add_mission_totals(world.player_data, SandboxBuildings=made)
    return {"item": item_result(item, made), "toSquad": False}


def alchemy(world, request):
    recipe_id, count = request.get("recipeId"), request.get("count")
    recipes = world.detail["alchemyRecipeData"]
    if (
        not isinstance(recipe_id, str) or recipe_id not in recipes
        or not _valid_count(count, world.detail["basicConst"]["workbenchMakeLimit"])
    ):
        return economy_error("Invalid Reclamation alchemy")
    recipe = recipes[recipe_id]
    theme = world.theme
    if recipe_id not in available_alchemy(theme, world.detail):
        return economy_error("Deploy the required foundry first")
    costs = {row["itemId"]: row["count"] * count for _, row in recipe["materials"]}
    bag = theme["bag"]["material"]
    if not can_afford(bag, costs):
        return economy_error("Not enough Reclamation materials")
    amount = recipe["onceAlchemyRatio"] * count
    debit(bag, costs)
    add_balance(theme["bank"]["coin"], recipe["itemId"], amount)
    return {"item": item_result(recipe["itemId"], amount)}


def material_destination(theme, item):
    items = const_json_loader[SANDBOX_PERM_TABLE]["itemData"]
    if item not in items or not item.startswith("sandbox_1_"):
        return
    category = items[item]["itemType"]
    if category in ("BUILDINGMAT", "FOODMAT", "SPECIALMAT"):
        return theme["bag"]["material"]
    if category in ("BUILDING", "TACTICAL", "ANIMAL"):
        return theme["build"][category.lower()]


def buy_shop_good(world, request):
    index, count = request.get("index"), request.get("count")
    theme = world.theme
    if "shop" not in theme or theme["shop"] is None or not theme["shop"]["unlock"]:
        return economy_error("Reclamation shop is locked")
    shop = theme["shop"]
    slots = shop["slots"].copy()
    if type(index) is not int or not 0 <= index < len(slots):
        return economy_error("Unknown Reclamation shop slot")
    slot = slots[index]
    goods = world.detail["shopGoodData"]
    if slot["goodId"] not in goods or not _valid_count(count, slot["stock"]):
        return economy_error("Not enough Reclamation shop stock")
    row = goods[slot["goodId"]]
    destination = material_destination(theme, row["itemId"])
    racing_token = row["itemId"] == world.detail["racingData"]["constData"]["slugItemId"]
    food = row["itemId"] in world.detail["foodData"]
    if destination is None and not racing_token and not food:
        return economy_error("Unsupported Reclamation shop item")
    basic = world.detail["basicConst"]
    currency = basic["goldItemId"] if row["coinType"] == "GOLD" else basic["dimensioncoinItemId"]
    cost = slot.get("nowPrice", row["value"]) * count
    coins = theme["bank"]["coin"]
    if _balance(coins, currency) < cost:
        return economy_error("Not enough Reclamation shop currency")
    amount = row["count"] * count
    slot["stock"] -= count
    add_balance(coins, currency, -cost)
    if currency == basic["goldItemId"]:
        _record_v2_craft_units(world, "goldSpent", cost)
    if racing_token:
        theme["racing"]["token"] += amount
    elif food:
        add_food(theme["cook"], row["itemId"], amount)
    else:
        add_balance(destination, row["itemId"], amount)
    shop["slots"] = slots
    return {"item": item_result(row["itemId"], amount)}


def unlock_tech(world, request):
    tech_id = request.get("techId")
    table = world.detail["developmentData"]
    if not isinstance(tech_id, str) or tech_id not in table:
        return economy_error("Unknown Reclamation technology")
    theme = world.theme
    tech = theme["tech"]
    owned = tech["unlock"].copy()
    if tech_id in owned:
        return {}
    node = table[tech_id]
    parent = node["frontNodeId"]
    if theme["base"]["baseLv"] < node["limitBaseLevel"] or (parent and parent not in owned):
        return economy_error("Reclamation technology prerequisite is incomplete")
    if tech["token"] < node["tokenCost"]:
        return economy_error("Not enough Reclamation technology points")
    tech["token"] -= node["tokenCost"]
    tech["unlock"] = [*owned, tech_id]
    from .base import refresh_repair_discount

    refresh_repair_discount(theme)
    if node["techType"] == "DUNGEON" and "riftInfo" in theme and theme["riftInfo"] is not None:
        from .rift import team_level_from_tech

        info = theme["riftInfo"]
        prior = info["teamLv"] if "teamLv" in info else 1
        info["teamLv"] = max(prior, team_level_from_tech(world.detail, [*owned, tech_id]))
    refresh_v2_runes(world)
    return {}
