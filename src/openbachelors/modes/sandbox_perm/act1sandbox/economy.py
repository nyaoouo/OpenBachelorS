"""act1sandbox 沙中之火: kitchen, drinks, workshop, tools and facilities, building on the blocks and the base."""
import re
from collections import Counter

from ....const.filepath import SANDBOX_PERM_TABLE
from ....push_message import toast
from ....util import run_random as random
from ....util.const_json_loader import const_json_loader
from ...run_economy import economy
from ..sandbox_1.base import PLACE, _apply_operation
from ..sandbox_1.battle import _carried_items, _persistent_buildings, _settle_carried
from ..sandbox_1.economy import _ingredient_counts, add_balance, add_food_stack, can_afford, debit
from ..sandbox_1.routes import SandboxBasicManager
from . import raids, tech, visitors
from .goods import PREFIX, gain
from .parts import Part
from .stamina import restore, show
from .table import rules, topic_data
from .world import error


# The dishes found stay found in later runs.
STORE = "opening_act1sandbox_dishes"
_SHRUB = "trap_414_vegetation"
_PLANTER = PREFIX + "building_1"
_FOUNDRY = PREFIX + "building_2"


def _home():
    return topic_data()["local"]["homeNode"]


def _home_buildings(world):
    return world.main["stage"]["node"][_home()]["building"].copy()


def _over_limit(world, buildings, item):
    """Tell whether the base holds as many facilities of this kind as it may."""
    traps, limits = world.detail["itemTrapData"], world.theme["base"]["trapLimit"]
    trap = traps[item]["trapId"]
    return trap in limits and sum(traps[row["key"]]["trapId"] == trap for row in buildings) >= limits[trap]


def refresh(world):
    """Open the workshop recipes and the gold making that the run has earned."""
    names = const_json_loader[SANDBOX_PERM_TABLE]["itemData"]
    made = {names[item]["itemName"] for item, count in world.theme["build"]["book"].copy().items() if count}
    # A requirement that names nothing of this edition is met by the item given for it.
    made |= {name for name, item in economy("craft.stand_in").items() if names[PREFIX + item]["itemName"] in made}
    lit = tech.lit_names(world)
    book = world.theme["build"]["book"]
    for item, recipe in world.detail["craftItemData"]:
        rule = recipe["buildingUnlockDesc"]
        need = re.findall("【(.*?)】", rule)
        if item not in book and need and need[-1] in (made if rule.startswith("需要生产") else lit):
            book[item] = 0
    group = world.detail["craftGroupData"][_FOUNDRY]["items"].copy()
    level = max(
        (group.index(row["key"]) + 1 for row in _home_buildings(world) if row["hpRatio"] > 0 and row["key"] in group),
        default=0,
    )
    alchemy = [key for key, row in world.detail["alchemyRecipeData"] if row["recipeLevel"] <= level]
    if world.theme["bank"]["book"].copy() != alchemy:
        world.theme["bank"]["book"] = alchemy


def _tally(world, name, items):
    """Count the materials that went into dishes (cook) or into tools and facilities (craft)."""
    tally = world.run.setdefault("used", {}).setdefault(name, {})
    for item, count in items.items():
        tally[item] = tally.get(item, 0) + count


def _no_item(item, text):
    # The drink and workbench pages read item even on a refusal.
    return toast(text, item={"id": item, "count": 0})


def cook(world, request):
    main, sub, count = request["main"], request["sub"], request["count"]
    water = world.detail["basicConst"]["specialMatWater"]
    costs = {item: n * count for item, n in Counter([*main, *sub, water]).items()}
    bag = world.theme["bag"]["material"]
    refused = world.refused()
    if refused or not can_afford(bag, costs):
        # Both cooking pages stop before showing a dish if its instance is absent.
        reason = "本局演算已结束，无法烹饪。" if refused else "烹饪材料不足。"
        return toast(reason, instId="", food={"id": "", "sub": [], "count": 0}, newBook=False)
    # Every choice of three main materials is a dish of this edition.
    item = next(
        key for key, row in world.detail["foodData"]
        if Counter(row["recipes"][0]["mats"].copy()) == Counter(main)
    )
    debit(bag, costs)
    kitchen = world.theme["cook"]
    inst_id, food = add_food_stack(kitchen["food"], item, sub, count)
    # The book counts what was made in this run.
    new_book = item not in kitchen["book"]
    kitchen["book"][item] = count if new_book else kitchen["book"][item] + count
    if new_book:
        world.run["economy"]["found"].append(item)
        world.player_data.extra_save.save_obj.setdefault(STORE, []).append(item)
    used = {material: n * count for material, n in Counter(main).items()}
    _tally(world, "cook", used)
    raids.consumed(world, used)
    return {"instId": inst_id, "food": food, "newBook": new_book}


def extract(world, request):
    """Turn materials and dishes into 能量饮料; the client divides the stored energy into bottles."""
    basic = world.detail["basicConst"]
    if world.refused():
        return _no_item(basic["staminaItemId"], "本局演算已结束，无法制作能量饮料。")
    materials = _ingredient_counts(request["material"])
    dishes = _ingredient_counts(request["food"])
    bag, kitchen = world.theme["bag"]["material"], world.theme["cook"]
    stored, table = kitchen["food"], world.detail["drinkMatData"]
    if not can_afford(bag, materials) or any(
        key not in stored or stored[key]["count"] < count for key, count in dishes.items()
    ):
        return _no_item(basic["staminaItemId"], "制作能量饮料的材料不足。")
    energy = sum(table[item]["count"] * count for item, count in materials.items())
    energy += sum(table[stored[key]["id"]]["count"] * count for key, count in dishes.items())
    before = kitchen["drink"]
    if before + energy > rules()["staminaPotMax"]:
        return _no_item(basic["staminaItemId"], "能量饮料储量将超过上限，请减少用料或先消耗一些饮料。")
    debit(bag, materials)
    raids.consumed(world, materials)
    for key, count in dishes.items():
        stored[key]["count"] -= count
    kitchen["drink"] = before + energy
    show(world)
    bottles = (before + energy) // basic["drinkCostOnce"] - before // basic["drinkCostOnce"]
    return {"item": {"id": basic["staminaItemId"], "count": bottles}}


def _season_rune(world, item):
    """The rune of a seasoning: the one with the effect text of its row."""
    text = world.detail["foodMatData"][item]["buffDesc"]
    return next(
        key for key, row in world.detail["runeDatas"] if key.startswith("battle_sub_") and row["description"] == text
    )


def eat_food(world, request):
    if refused := world.refused():
        return refused
    inst_id, key = str(request["charInstId"]), request["foodInstId"]
    stored = world.theme["cook"]["food"]
    if key not in stored or stored[key]["count"] <= 0:
        return error("Not enough food")
    dish, seasonings = stored[key]["id"], stored[key]["sub"].copy()
    # A meal lasts for the run, until the next one of this operator replaces it.
    world.theme["troop"]["food"][inst_id] = {"id": dish, "sub": seasonings, "day": -1}
    world.theme["buff"]["rune"]["char"][inst_id] = [dish, *(_season_rune(world, item) for item in seasonings)]
    stored[key]["count"] -= 1
    energy = rules()["foodStamina"]
    if dish in energy:
        restore(world, inst_id, energy[dish])
    show(world)
    return {}


def craft(world, request):
    item, count = request["itemId"], request["count"]
    if world.refused():
        return _no_item(item, "本局演算已结束，无法制作。")
    if item not in world.theme["build"]["book"]:
        return _no_item(item, "尚未解锁该配方。")
    recipe = world.detail["craftItemData"][item]
    costs = {material: amount * count for material, amount in recipe["materialItems"]}
    bag = world.theme["bag"]["material"]
    if not can_afford(bag, costs):
        return _no_item(item, "制作材料不足。")
    made = count * recipe["outputRatio"]
    category = "tactical" if recipe["type"] == "TACTICAL" else "building"
    debit(bag, costs)
    add_balance(world.theme["build"][category], item, made)
    world.theme["build"]["book"][item] += made
    _tally(world, "craft", costs)
    if category == "building":
        tech.note_built(world, made)
    refresh(world)
    return {"item": {"id": item, "count": made}, "toSquad": False}


def alchemy(world, request):
    gold = world.detail["basicConst"]["goldItemId"]
    if world.refused():
        return _no_item(gold, "本局演算已结束，无法冶铸。")
    recipe_id, count = request["recipeId"], request["count"]
    if recipe_id not in world.theme["bank"]["book"].copy():
        return _no_item(gold, "驻扎地内没有可用的冶铸台。")
    recipe = world.detail["alchemyRecipeData"][recipe_id]
    costs = {row["itemId"]: row["count"] * count for _, row in recipe["materials"]}
    bag = world.theme["bag"]["material"]
    if not can_afford(bag, costs):
        return _no_item(gold, "冶铸材料不足。")
    amount = recipe["onceAlchemyRatio"] * count
    debit(bag, costs)
    gain(world, {recipe["itemId"]: amount})
    return {"item": {"id": recipe["itemId"], "count": amount}}


def home_build_save(world, request):
    if refused := world.refused():
        return refused
    node_id = request["nodeId"]
    if node_id != _home():
        return error("Facilities are only built from the base")
    stage = world.main["stage"]["node"][node_id]
    buildings, bases = stage["building"].copy(), stage["base"].copy()
    inventory = world.theme["build"]["building"].copy()
    materials, coins = world.theme["bag"]["material"].copy(), world.theme["bank"]["coin"].copy()
    for operation in request["operation"]:
        if operation["type"] == PLACE and _over_limit(world, buildings, operation["buildingId"]):
            return error("The base holds no more facilities of this kind")
        if not _apply_operation(
            operation, buildings, bases, inventory, materials, coins, world.detail, True, 0,
        ):
            return error("This building operation is not available")
    stage["building"], stage["base"] = buildings, bases
    world.theme["build"]["building"] = inventory
    world.theme["bag"]["material"], world.theme["bank"]["coin"] = materials, coins
    refresh(world)
    return {}


def _place_reported(world, node_id, placed):
    """Keep the facilities a battle reports; returns those of the stock it has dealt with, {item: count}."""
    stage = world.main["stage"]["node"][node_id]
    buildings, stock = stage["building"].copy(), world.theme["build"]["building"]
    recipes, base = world.detail["craftItemData"], node_id == _home()
    rows = list(_persistent_buildings(world.detail, placed))
    dealt = Counter()
    # A destroyed facility is reported beside the one that was built in its place.
    for row in sorted(rows, key=lambda entry: entry["value"]["hpRatio"] > 0):
        item, pos = row["key"]["itemId"], [row["key"]["position"]["row"], row["key"]["position"]["col"]]
        health, direction = row["value"]["hpRatio"], row["value"]["direction"]
        old = next((kept for kept in buildings if kept["pos"] == pos), None)
        if old:
            if old["key"] != item:
                continue
            if not health:
                buildings.remove(old)
            else:
                old.update(hpRatio=health, dir=direction)
            continue
        if not health or item not in stock or stock[item] <= 0:
            continue
        # One the base cannot hold stays in the stock, whatever the battle says was used.
        if (base and _over_limit(world, buildings, item)) or (not base and recipes[item]["type"] == "BASE_BUILDING"):
            dealt[item] += 1
            continue
        stock[item] -= 1
        dealt[item] += 1
        SandboxBasicManager.execute_building_op(
            SandboxBasicManager.BuildingOp.CONSTRUCT, buildings, pos[0], pos[1], direction, item, hp_ratio=health,
        )
    stage["building"] = buildings
    return dealt


def _shrub(world, stage_id):
    stages = world.detail["rewardConfigData"]["stageRewardDict"]
    seasonings = [
        row["rewardItem"] for _, row in stages[stage_id]["rewardList"] if row["rewardType"] == "FOODMAT"
    ] if stage_id in stages else []
    if not seasonings or random.random() < economy("craft.shrub_water_chance"):
        return world.detail["basicConst"]["specialMatWater"]
    return random.choice(seasonings)


def _loot(world, attempt, output):
    """What the shrubs and chests give that were broken for the first time."""
    gone = {tuple(row) for row in attempt["broken"]}
    chests = economy("craft.chests")
    drops = Counter()
    for row in output.get("entityStatus") or ():
        entity, pos = row["key"]["entityId"], row["key"].get("position")
        if not row["value"].get("isDead") or not pos or (entity, pos["row"], pos["col"]) in gone:
            continue
        if entity == _SHRUB:
            drops[_shrub(world, world.main["map"]["node"][attempt["node"]]["stageId"])] += 1
        elif entity in chests:
            chest = chests[entity]
            drops[world.detail["basicConst"]["goldItemId"]] += random.randint(*chest["gold"])
            (item, count, _), = random.choices(chest["goods"], [weight for _, _, weight in chest["goods"]])
            drops[PREFIX + item] += count
    return drops


def _keepsake_finds(world):
    """What the keepsakes add to a won battle, and the fossil that turns up now and then."""
    held = world.theme["bag"]["craft"].copy()
    found = Counter()
    for keepsake, row in economy("craft.keepsake_finds").items():
        if PREFIX + keepsake in held and random.random() * 100 < row["percent"]:
            item, count = random.choice(row["goods"])
            found[PREFIX + item] += count
    if PREFIX + "craft_5" not in held and random.random() * 100 < economy("craft.fossil_percent"):
        found[PREFIX + "craft_5"] += 1
    return found


def _battle_started(world, attempt, response):
    stage = world.main["stage"]["node"][attempt["node"]]
    attempt["broken"] = [[row["key"], *row["pos"]] for row in stage["trap"].copy()] if "trap" in stage else []
    if not attempt["visit"] and attempt["squad"] >= 0:
        attempt["carried"] = _carried_items(world, world.theme["troop"]["squad"][attempt["squad"]]["tools"].copy())


def _battle_finished(world, attempt, output, outcome):
    if not (attempt["raids"] or attempt["visit"]) and (outcome["won"] or outcome["retreat"]):
        outcome["rewards"].extend(gain(world, _loot(world, attempt, output), gathered=True))
    # A free battle pays once, on clearing the raid or on the first win in training.
    repeat = attempt["free"] and (outcome["counts"][1] if attempt["raids"] else attempt["completed"])
    if outcome["won"] and not attempt["visit"] and not repeat:
        outcome["randomRewards"].extend(gain(world, _keepsake_finds(world), gathered=True))
        visitors.appraiser(world)
    stock = world.theme["build"]["tactical"].copy()
    dealt = _place_reported(world, attempt["node"], output.get("placedItems") or [])
    _settle_carried(world, attempt, output, stock, dealt)
    tech.note_block(world, attempt["node"])
    refresh(world)


def _created(world):
    world.run["economy"] = {"found": []}
    store = world.player_data.extra_save.save_obj
    world.theme["cook"]["book"] = dict.fromkeys(store[STORE], 0) if STORE in store else {}
    refresh(world)


def _day_started(world):
    planters = sum(row["key"] == _PLANTER and row["hpRatio"] > 0 for row in _home_buildings(world))
    if not planters:
        return
    chance, output = tech.farm_chance(world), economy("craft.farm_output")
    wheat = sum(output * (2 if random.random() * 100 < chance else 1) for _ in range(planters))
    world.main["report"]["daily"]["baseProduct"] = [
        {"itemId": row["id"], "count": row["count"]} for row in gain(world, {PREFIX + "wheat": wheat})
    ]


def _score(world):
    foods, recipes = world.detail["foodData"], world.detail["craftItemData"]
    # Dishes and facilities that were found count like the ones made; the score is taken once, when the run ends.
    for item, count in world.run["gathered"].items():
        if item in foods:
            _tally(world, "cook", {m: n * count for m, n in Counter(foods[item]["recipes"][0]["mats"].copy()).items()})
        elif item in recipes:
            _tally(world, "craft", {material: amount * count for material, amount in recipes[item]["materialItems"]})
    return {"recipes": len(world.run["economy"]["found"]) * economy("craft.score_recipe")}


ENTRY = Part(
    id="economy",
    created=_created,
    day_started=_day_started,
    battle_started=_battle_started,
    battle_finished=_battle_finished,
    score=_score,
    actions={
        "cook": cook, "extract": extract, "eatFood": eat_food, "build": craft, "alchemy": alchemy,
        "homeBuildSave": home_build_save,
    },
)
