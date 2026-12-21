from decimal import Decimal

from ..const.filepath import SANDBOX_PERM_TABLE
from .const_json_loader import const_json_loader


PROSPERITY_ITEM = "sandbox_1_tokencoin"
PROSPERITY_CAP = 292_900
ASSESSMENT_KEY = "opening_reclamation_v2"
PROGRESS_KEY = "opening_reclamation_v2_progress"
SURVIVAL = ((3, 10), (6, 30), (9, 40), (15, 50), (24, 60), (33, 70),
            (42, 80), (51, 90), (60, 100))
RAID_POINTS = {"0": 100, "1": 300, "2": 500, "3": 200, "4": 200, "5": 200}
EXPLORATION_POINTS = {3: 150, 4: 500, 5: 150, 6: 150, 7: 1000, 8: 500,
                      9: 150, 10: 150, 12: 500, 16: 150, 17: 150}
BUILDING_POINTS = {2: 1, 3: 3, 4: 5, 5: 50}
COOK_POINTS = {2: 2, 3: 5, 4: 10, 5: 20}
TACTICAL_POINTS = {2: 2, 3: 5, 4: 10}


def v2_prosperity_balance(player_data, theme):
    inventory = player_data["inventory"]
    pocket = theme["bank"]["coin"]
    if PROSPERITY_ITEM in pocket and pocket[PROSPERITY_ITEM]:
        if PROSPERITY_ITEM not in inventory:
            inventory[PROSPERITY_ITEM] = pocket[PROSPERITY_ITEM]
        pocket[PROSPERITY_ITEM] = 0
    return inventory[PROSPERITY_ITEM] if PROSPERITY_ITEM in inventory else 0


def begin_v2_progress(player_data, theme):
    balance = v2_prosperity_balance(player_data, theme)
    ledger = player_data.extra_save.save_obj.setdefault(PROGRESS_KEY, {"earned": balance})
    ledger["assessments"] = {}


def credit_v2_prosperity(world, amount):
    balance = v2_prosperity_balance(world.player_data, world.theme)
    ledger = world.extra.setdefault(PROGRESS_KEY, {"earned": balance})
    actual = min(amount, max(0, PROSPERITY_CAP - ledger["earned"]))
    if actual:
        world.player_data["inventory"][PROSPERITY_ITEM] = balance + actual
        ledger["earned"] += actual
    return actual


def record_v2_achievement(world, achievement):
    if "achievementData" not in world.detail or achievement not in world.detail["achievementData"]:
        return
    complete = world.theme["collect"]["complete"]
    previous = complete["achievement"].copy() if "achievement" in complete else []
    if achievement not in previous:
        complete["achievement"] = [*previous, achievement]


def _score_buildings(theme, detail):
    stages = theme["main"]["stage"]["node"] if "stage" in theme["main"] else {}
    items = detail["buildingItemData"]
    points = {}
    for node_id, rule in detail["buildingNodeScoreData"]:
        subtotal = 0
        if node_id in stages:
            for _, entry in stages[node_id]["building"]:
                item = entry["key"]
                if entry["hpRatio"] > 0 and item in items:
                    subtotal += BUILDING_POINTS.get(items[item]["itemRarity"], 0)
        points[node_id] = min(rule["limitScore"], subtotal)
    return points


def _record_v2_craft_units(world, category, count, achievements):
    if PROGRESS_KEY not in world.extra:
        inventory = world.player_data["inventory"]
        pocket = world.theme["bank"]["coin"]
        earned = pocket[PROSPERITY_ITEM] if PROSPERITY_ITEM in pocket else 0
        if PROSPERITY_ITEM in inventory:
            earned = inventory[PROSPERITY_ITEM]
        world.extra[PROGRESS_KEY] = {"earned": earned}
    crafting = world.extra[PROGRESS_KEY].setdefault("crafting", {})
    total = crafting.get(category, 0) + count
    crafting[category] = total
    for threshold, achievement in achievements:
        if total >= threshold:
            record_v2_achievement(world, achievement)


def record_v2_economy_activity(world, kind, item, count, *, recognized_recipe=False, seasoned=False):
    if world.theme["status"]["isChallenge"]:
        return
    if kind == "tactical":
        _record_v2_craft_units(world, "tactical", count, ((20, "achieve_2_11"), (60, "achieve_2_12")))
    elif world.detail["foodData"][item]["duration"] < 0:
        _record_v2_craft_units(world, "preservedFood", count, ((20, "achieve_2_29"),))
    if recognized_recipe:
        _record_v2_craft_units(world, "cookingActions", 1, ((30, "achieve_2_14"),))
    if seasoned:
        record_v2_achievement(world, "achieve_2_13")
    items = const_json_loader[SANDBOX_PERM_TABLE]["itemData"]
    points = COOK_POINTS if kind == "food" else TACTICAL_POINTS
    score = points.get(items[item]["itemRarity"], 0) * count
    reports = world.checkpoints.setdefault("craft_days", {})
    day = str(world._game()["day"])
    report = reports.setdefault(day, {"food": 0, "tactical": 0})
    report[kind] += score
    world.extra[ASSESSMENT_KEY] = world.checkpoints


def record_v2_decisions(world, count):
    reports = world.checkpoints.setdefault("battle_days", {})
    day = str(world._game()["day"])
    report = reports.setdefault(day, {"decisions": 0, "firstNodes": [], "raids": {}})
    report["decisions"] += count
    world.extra[ASSESSMENT_KEY] = world.checkpoints


def _assessment_score(world, day):
    from .opening_reclamation_v2_rift import fixed_rift_score

    week = range(day - world.game_const["daysBetweenAssessment"] + 1, day + 1)
    theme = world.theme
    main = theme["main"]
    nodes = main["map"]["node"] if "node" in main["map"] else {}
    battle_days = world.checkpoints.get("battle_days", {})
    craft_days = world.checkpoints.get("craft_days", {})
    day_score = max(points for start, points in SURVIVAL if start <= day)
    ap_score = sum(battle_days.get(str(d), {}).get("decisions", 0) * 50 for d in week)
    raid_counts = {}
    explored = set()
    for d in week:
        row = battle_days.get(str(d), {})
        explored.update(row.get("firstNodes", ()))
        for key, count in row.get("raids", {}).items():
            raid_counts[key] = raid_counts.get(key, 0) + count
    raids = {key: [count, count * RAID_POINTS.get(key, 0)] for key, count in raid_counts.items()}
    explore_score = sum(
        EXPLORATION_POINTS.get(nodes[node]["type"], 0) for node in explored if node in nodes
    )
    make = {category: sum(craft_days.get(str(d), {}).get(category, 0) for d in week)
            for category in ("food", "tactical")}
    home = _score_buildings(theme, world.detail)
    base = world.detail["baseUpdate"][theme["base"]["baseLv"] - 1]
    ratio = base["scoreFactor"]
    raid_score = sum(points for _, points in raids.values())
    survival = day_score + ap_score + raid_score + sum(make.values()) + sum(home.values())
    rift_score = fixed_rift_score(world, week)
    score = int(Decimal(ratio) * survival) + explore_score + rift_score
    return score, ratio, {
        "dayScore": day_score, "apScore": ap_score, "exploreScore": explore_score,
        "hasRift": bool(rift_score), "riftScore": rift_score, "enemyRush": raids, "home": home, "make": make,
    }


def record_v2_assessment(world, day):
    score, ratio, detail = _assessment_score(world, day)
    theme = world.theme
    balance = v2_prosperity_balance(world.player_data, theme)
    ledger = world.extra.setdefault(PROGRESS_KEY, {"earned": balance})
    assessments = ledger.setdefault("assessments", {})
    date = str(day)
    prior = assessments.get(date, 0)
    capped = credit_v2_prosperity(world, max(0, score - prior))
    assessments[date] = max(prior, score)

    tech = theme["tech"]
    costs = world.detail["developmentData"]
    spent = sum(costs[node]["tokenCost"] for node in set(tech["unlock"].copy()) if node in costs)
    available = max(0, world.detail["developmentConst"]["techPointsTotal"] - spent - tech["token"])
    gained, remainder = divmod(tech["cent"] + score, world.game_const["techProgressScore"])
    awarded = min(available, gained)
    tech["token"] += awarded
    tech["cent"] = remainder if available > awarded else 0
    return {
        "score": score, "scoreRatio": ratio, "techToken": awarded, "techCent": tech["cent"],
        "shopCoin": capped, "shopCoinMax": ledger["earned"] >= PROSPERITY_CAP, "detail": detail,
    }
