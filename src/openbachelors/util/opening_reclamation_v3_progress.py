import re

from ..const.filepath import CHARACTER_TABLE, SANDBOX_PERM_TABLE
from .const_json_loader import const_json_loader
from .opening_reclamation_v3 import DEFAULT_BAND, ReclamationExpeditionError, _dispatched_ids
from .opening_reclamation_v3_achievements import project_achievements
from .opening_reclamation_v3_settlement import node_cleared


BAND_TECHS = {
    "band_farmer": (None, 2, 9),
    "band_merchant": (None, 11, 14),
    "band_nomadic": (None, 10, 18),
    "band_tailor": (None, 5, 8),
    "band_slaveholder": (6, 13, 15),
    "band_urbanplanner": (7, 17, 19),
}
BAND_ITEMS = {
    "band_farmer": ((3, "sandbox_2_relic_13", 1),),
    "band_nomadic": ((2, "sandbox_2_tactical_11", 2), (3, "sandbox_2_building_producer_12", 1)),
    "band_tailor": ((1, "sandbox_2_recipe_process_3", 1), (3, "sandbox_2_relic_15", 1)),
    "band_slaveholder": ((2, "sandbox_2_diamond", 1), (3, "sandbox_2_diamond", 1)),
    "band_urbanplanner": ((2, "sandbox_2_recipe_aesthetics_2", 1),),
}
CHAPTER_LOGS = {
    "wonder_1": "story_1",
    "wonder_2": "story_2",
    "wonder_3": "story_3",
    "wonder_4": "story_4",
}
_WOOD_TRAPS = ("trap_515_xb2wdo", "trap_516_xb2wod")
_FARMER_FOODS = (
    "sandbox_2_crab", "sandbox_2_wheat", "sandbox_2_venison", "sandbox_2_beef", "sandbox_2_poultry",
)
_FARMER_CROPS = ("sandbox_2_wheat", "sandbox_2_flax")
# The table gives neither the share of the returned material nor the added discount rate.
_TAILOR_RETURN = ("sandbox_2_recipe_producer_5", 50)
_MERCHANT_DISCOUNT_RATE = 20
NOMADIC_HUNT_TARGET = 100
TAILOR_FLAX_TARGET = 100
# Counter and goal shown while the band is locked.
_BAND_GOALS = {
    "band_nomadic": ("bandAnimals", NOMADIC_HUNT_TARGET), "band_tailor": ("bandFlax", TAILOR_FLAX_TARGET),
}


def switch_mode(player, request, theme, summary, config, metadata):
    mode_id = request.get("modeId")
    if not isinstance(mode_id, str) or mode_id not in config["modeDatas"]:
        raise ReclamationExpeditionError("Unknown expedition mode")
    theme["game"]["modeId"] = mode_id
    return {}



def _upgrade_wonder(config, front):
    for _, upgrade in config["basementUpdateDatas"]:
        if not upgrade["wonderId"]:
            continue
        if any(
            rule["limitCond"] == "FinishNode" and rule["param"][0] == front
            for _, rule in upgrade["conditions"]
        ):
            return upgrade["baseLevel"]
    return 0


def node_available(theme, config, node):
    front = node["frontNodeId"]
    if not front:
        return True
    if not node_cleared(theme, front):
        return False
    # Previously published nodes stay playable even on older, lower-level bases.
    if node["nodeId"] in theme["map"]["node"] or node["nodeType"] != "STORY":
        return True
    if config["mainMapData"]["nodes"][front]["zoneId"] == node["zoneId"]:
        return True
    return theme["base"]["level"] >= _upgrade_wonder(config, front)


def region_open(theme, config, zone_id):
    nodes = config["mainMapData"]["nodes"]
    for node_id, node in nodes:
        if node["zoneId"] != zone_id or node["nodeType"] != "STORY":
            continue
        if node_cleared(theme, node_id):
            return True
        front = node["frontNodeId"]
        if not front:
            return True
        if nodes[front]["zoneId"] != zone_id and node_cleared(theme, front):
            return theme["base"]["level"] >= _upgrade_wonder(config, front)
    return False


def change_defend(player, request, theme, summary, config, metadata):
    zone_id = request.get("zoneId")
    operation = request.get("operate")
    chars = request.get("chars")
    max_count = config["gameConst"]["maxDefendCount"]
    if (
        type(operation) is not int or operation not in (0, 1) or not isinstance(chars, list)
        or len(chars) > (1 if operation == 0 else max_count)
        or any(type(instance) is not int for instance in chars) or len(set(chars)) != len(chars)
    ):
        raise ReclamationExpeditionError("Invalid garrison assignment")
    if (
        not isinstance(zone_id, str) or zone_id not in config["zoneDefendDatas"]
        or theme["base"]["level"] < config["gameConst"]["defendUnlockLevel"]
        or not region_open(theme, config, zone_id)
    ):
        raise ReclamationExpeditionError("Garrison region is locked")
    owned = player["troop"]["chars"]
    if any(str(instance) not in owned for instance in chars):
        raise ReclamationExpeditionError("Garrison assignment requires owned operators")

    # Only account IDs occupy garrison posts. A reserve's local slot can share an ID.
    run = metadata.get("run", {})
    assigned = set(run.get("recruited", ())) | set(_dispatched_ids(run))
    if any(str(instance) in assigned for instance in chars):
        raise ReclamationExpeditionError("Operator is already on an expedition")

    zones = theme["map"]["zone"]
    selected = set(chars)
    for _, zone in zones:
        defend = zone["defend"]
        if defend["main"] in selected:
            defend["main"] = -1
        previous = defend["sub"].copy()
        remaining = [instance for instance in previous if instance not in selected]
        if remaining != previous:
            defend["sub"] = remaining
    if zone_id not in zones:
        zones[zone_id] = {"defend": {"main": -1, "sub": []}}
    defend = zones[zone_id]["defend"]
    if operation == 0:
        defend["main"] = chars[0] if chars else -1
    else:
        defend["sub"] = chars
    support = sum(
        _garrison_score(player, config, entry["defend"]["sub"].copy())
        for key, entry in zones if key in config["zoneDefendDatas"]
    )
    project_achievements(theme, config, support=support)
    return {}


def _garrison_score(player, config, instances):
    chars = player["troop"]["chars"]
    table = const_json_loader[CHARACTER_TABLE]
    score = 0
    for instance in instances:
        if str(instance) not in chars:
            continue
        char = chars[str(instance)]
        rarity = int(table[char["charId"]]["rarity"].removeprefix("TIER_"))
        score += max(
            grade["grade"] for _, grade in config["defendScoreData"]
            if grade["rarity"] == rarity and (
                char["evolvePhase"], char["level"]
            ) >= (grade["evolvePhase"], grade["level"])
        )
    return score


def expedition_garrison(player, theme, config, node):
    available, blocked, supplies = [], [], []
    if theme["base"]["level"] < config["gameConst"]["defendUnlockLevel"]:
        return {"mainIds": available, "otherIds": blocked}, supplies
    for zone_id, zone in theme["map"]["zone"]:
        if zone_id not in config["zoneDefendDatas"] or not region_open(theme, config, zone_id):
            continue
        defend = zone["defend"]
        main, sub = defend["main"], defend["sub"].copy()
        local = node["zoneId"] == zone_id
        if main > 0:
            leaders = available if local or node["nodeType"] == "EXPLORE" else blocked
            leaders.append(main)
        blocked.extend(sub)
        if local:
            score = _garrison_score(player, config, sub)
            for _, tier in reversed(list(config["zoneDefendDatas"][zone_id]["rewardDataList"])):
                if score >= tier["grade"]:
                    supplies = [{"itemId": item_id, "cnt": count} for item_id, count in tier["rewards"]]
                    break
    return {"mainIds": list(dict.fromkeys(available)), "otherIds": list(dict.fromkeys(blocked))}, supplies


def project_difficulties(theme, config, metadata):
    if "dungeon" not in theme:
        theme["dungeon"] = {"difficulty": {}}
    elif "difficulty" not in theme["dungeon"]:
        theme["dungeon"]["difficulty"] = {}
    difficulty = theme["dungeon"]["difficulty"]
    levels = {info["difficultyLevel"]: key for key, info in config["exploreStageDifficultyData"]}
    wins = metadata.get("difficultyWins", [])
    zones = {zone["name"]: key for key, zone in config["mainMapData"]["zones"]}
    for difficulty_id, info in config["exploreStageDifficultyData"]:
        level = info["difficultyLevel"]
        required = info["unlockCondDescList"]
        conditions = []
        for _, desc in required or ():
            if desc.startswith("解锁区域-"):
                zone_id = zones.get(desc.removeprefix("解锁区域-"))
                conditions.append(zone_id is not None and region_open(theme, config, zone_id))
            else:
                conditions.append(desc == f"通过建设难度Lv.{level - 1}" and levels.get(level - 1) in wins)
        unlocked = level == 0 or bool(conditions) and all(conditions)
        state = 2 if difficulty_id in wins else int(unlocked)
        if difficulty_id not in difficulty:
            difficulty[difficulty_id] = {"state": state, "cond": conditions}
        else:
            saved = difficulty[difficulty_id]
            if state > saved["state"]:
                saved["state"] = state
            if "cond" not in saved or saved["cond"].copy() != conditions:
                saved["cond"] = conditions


def project_bands(theme, config, metadata):
    if "band" not in theme:
        theme["band"] = {}
    bands = theme["band"]
    tech = set(theme["tech"]["unlock"].copy())
    earned = {DEFAULT_BAND, *metadata.get("earnedBands", [])}
    for band_id, requirements in BAND_TECHS.items():
        if band_id not in config["bandDataMap"]:
            continue
        saved_level = bands[band_id]["level"] if band_id in bands else 0
        level = saved_level
        for requirement in requirements[saved_level:]:
            if requirement is None:
                if band_id not in earned:
                    break
            elif f"sandbox_2_tech_initial_{requirement}" not in tech:
                break
            level += 1
        if band_id not in bands:
            bands[band_id] = {"level": level, "cond": [], "badge": bool(level)}
        elif level > saved_level:
            bands[band_id]["level"] = level
            bands[band_id]["badge"] = True
        if band_id in _BAND_GOALS:
            counter, goal = _BAND_GOALS[band_id]
            done = goal if band_id in earned else metadata.get(counter, 0)
            if bands[band_id]["cond"].copy() != [done, goal]:
                bands[band_id]["cond"] = [done, goal]


def initial_tech_items(theme, config):
    grants = []
    for tech_id in dict.fromkeys(theme["tech"]["unlock"].copy()):
        if tech_id not in config["developmentData"]:
            continue
        tech = config["developmentData"][tech_id]
        if tech["techType"] == "INITIAL" and tech["rawDesc"].startswith("初始获得："):
            grants.extend(re.findall(r"<([^>]+)>(?:([0-9]+)份)?", tech["rawDesc"]))
    if not grants:
        return []
    items = const_json_loader[SANDBOX_PERM_TABLE]["itemData"]
    by_name = {items[key]["itemName"]: key for key, _ in config["itemExtraData"] if key in items}
    return [{"itemId": by_name[name], "cnt": int(count or 1)} for name, count in grants if name in by_name]


_BATTLE_SHOP_DISCOUNT_TECHS = ("sandbox_2_tech_resource_1", "sandbox_2_tech_resource_6")
_BUILDING_STOCK_GOODS = ("sandbox_2_good_wood_10", "sandbox_2_good_stone_10", "sandbox_2_good_iron_10")
_RARE_BUILDING_STOCK_GOODS = (
    "sandbox_2_good_brick_5", "sandbox_2_good_plank_5", "sandbox_2_good_steel_5", "sandbox_2_good_diamond_5",
)
# Only wheat_10 is sold in battle shops; the other five food goods belong to the rest shop.
_FOOD_STOCK_GOODS = (
    "sandbox_2_good_wheat_10", "sandbox_2_good_wheat_9", "sandbox_2_good_beef_6", "sandbox_2_good_poultry_6",
    "sandbox_2_good_crab_9", "sandbox_2_good_venison_9",
)
_BATTLE_SHOP_STOCK_TECHS = (
    ("sandbox_2_tech_resource_2", 10, _BUILDING_STOCK_GOODS),
    ("sandbox_2_tech_resource_10", 5, _RARE_BUILDING_STOCK_GOODS),
    ("sandbox_2_tech_resource_7", 3, _FOOD_STOCK_GOODS),
    ("sandbox_2_tech_resource_8", 6, _FOOD_STOCK_GOODS),
    ("sandbox_2_tech_resource_13", 1, ("sandbox_2_good_supermeat_3",)),
    ("sandbox_2_tech_resource_15", 1, ("sandbox_2_good_supermeat_3",)),
)
_BATTLE_SHOP_RATE_POINTS = {"sandbox_2_tech_resource_9": 10, "sandbox_2_tech_resource_14": 20}
_TASK_REFRESH_TECHS = ("sandbox_2_tech_resource_3", "sandbox_2_tech_resource_5", "sandbox_2_tech_resource_11")


def battle_shop_effect(unlocked_tech):
    discount = 10 * len(unlocked_tech.intersection(_BATTLE_SHOP_DISCOUNT_TECHS))
    stock = {}
    for tech, added, goods in _BATTLE_SHOP_STOCK_TECHS:
        if tech in unlocked_tech:
            for good in goods:
                stock[good] = (stock[good] if good in stock else 0) + added
    rate = sum(points for tech, points in _BATTLE_SHOP_RATE_POINTS.items() if tech in unlocked_tech)
    task_refresh = len(unlocked_tech.intersection(_TASK_REFRESH_TECHS))
    return discount, stock, rate, task_refresh


def apply_band(current, config, band_id, level):
    from .opening_reclamation_v3_shop import _add_to_bag, merchant_sell_prices

    bag = current["bag"].copy()
    effect = current["effect"]
    if band_id == "band_farmer":
        effect["trapDrop"] = {
            trap: {"sandbox_2_wood": [{"rate": 10, "extra": list(_FARMER_FOODS)}]} for trap in _WOOD_TRAPS
        }
        if level >= 2:
            effect["productAdd"] = {item_id: [{"rate": 10, "add": 1}] for item_id in _FARMER_CROPS}
    elif band_id == "band_tailor" and level >= 2:
        recipe_id, percent = _TAILOR_RETURN
        effect["buildReturn"] = {recipe_id: percent}
    elif band_id == "band_merchant":
        if level >= 2:
            effect["shopDiscountRate"] += _MERCHANT_DISCOUNT_RATE
        _add_to_bag(bag, config["gameConst"]["dayPassRecruitRefreshItemId"], 30)
        current["shop"]["sellPrice"] = merchant_sell_prices(config, current)
    elif band_id == "band_nomadic":
        effect["rune"] = [*effect["rune"].copy(), "sandbox_v3_talent_29"]
    elif band_id == "band_urbanplanner":
        rune = "sandbox_v3_talent_37" if level >= 2 else "sandbox_v3_talent_36"
        effect["rune"] = [*effect["rune"].copy(), rune]
        if level >= 3:
            _add_to_bag(bag, config["gameConst"]["aestheticsRewardItem"], 5)
    for required, item_id, count in BAND_ITEMS.get(band_id, ()):
        if level >= required and item_id not in bag["relic"] and item_id not in bag["recipe"]:
            _add_to_bag(bag, item_id, count)
    current["bag"] = bag


def record_expedition(theme, config, metadata, current, battle, stage):
    if battle["success"] and stage["stageId"] in config["exploreStageData"]:
        difficulty = current["game"]["difficultyId"]
        wins = metadata.setdefault("difficultyWins", [])
        if difficulty not in wins:
            wins.append(difficulty)
    if not battle.get("giveUp"):
        gold = config["gameConst"]["dayPassRecruitRefreshItemId"]
        coins = current["bag"]["coin"]
        earned = metadata.setdefault("earnedBands", [])
        flax_credit = metadata["run"].get("flaxCredit", 0)
        if flax_credit:
            metadata["bandFlax"] = metadata.get("bandFlax", 0) + flax_credit
            if metadata["bandFlax"] >= TAILOR_FLAX_TARGET and "band_tailor" not in earned:
                earned.append("band_tailor")
        if gold in coins and coins[gold] >= 500 and "band_merchant" not in earned:
            earned.append("band_merchant")
        statis = battle.get("statis")
        caught = statis.get("musbeastKill") if isinstance(statis, dict) else None
        if type(caught) is int and caught > 0 and "band_nomadic" not in earned:
            total = metadata.get("bandAnimals", 0) + caught
            metadata["bandAnimals"] = total
            if total >= NOMADIC_HUNT_TARGET:
                earned.append("band_nomadic")
    project_difficulties(theme, config, metadata)
    project_bands(theme, config, metadata)


def project_base_progress(theme, config):
    base = theme["base"]
    current = base["wonder"].copy() if "wonder" in base else []
    completed = theme["collect"]["complete"]
    logs = completed["quest"].copy() if "quest" in completed else []
    for _, upgrade in config["basementUpdateDatas"]:
        wonder = upgrade["wonderId"]
        if wonder not in config["wonderDatas"] or upgrade["baseLevel"] > base["level"]:
            continue
        if wonder not in current:
            current.append(wonder)
        story_id = CHAPTER_LOGS.get(wonder)
        if (
            story_id in config["archiveQuestData"] and story_id not in logs
            and all(
                node_cleared(theme, rule["param"][0])
                for _, rule in upgrade["conditions"] if rule["limitCond"] == "FinishNode"
            )
        ):
            logs.append(story_id)
    side_stories = {
        row["name"]: key for key, row in config["archiveQuestData"] if row["questType"] == "SIDE"
    }
    for key, line in config["questLineData"]:
        story_id = side_stories.get(line["questLineTitle"])
        if not story_id or story_id in logs:
            continue
        stages = [
            quest["questRouteParam"] for _, quest in config["questData"]
            if quest["questLine"] == key and quest["questRouteParam"] != config["gameConst"]["basementNodeId"]
        ]
        if stages and all(node_cleared(theme, node) for node in stages):
            logs.append(story_id)
    base["wonder"] = current
    if logs:
        completed["quest"] = logs
