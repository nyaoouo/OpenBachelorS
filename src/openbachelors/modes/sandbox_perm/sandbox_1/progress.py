from collections import Counter
from decimal import Decimal

from ....const.filepath import SANDBOX_PERM_TABLE
from ....util.const_json_loader import const_json_loader
from ...run_economy import economy, economy_values
from ..medals import _valid_count, reclamation_medal_progress
from ..player_summary import count_item
from .base_animal import saved_livestock
from .layout import leaders_defeated


PROSPERITY_ITEM = "sandbox_1_tokencoin"
PROSPERITY_CAP = 292_900
ASSESSMENT_KEY = "opening_reclamation_v2"
PROGRESS_KEY = "opening_reclamation_v2_progress"
# By enemyRushType, the kind of a saved raid.
_RAID_KINDS = ("NORMAL", "ELITE", "BOSS", "BANDIT", "RALLY", "THIEF")
_BLOCKS = ((20, "achieve_3_1"), (50, "achieve_3_2"), (100, "achieve_3_3"))
_COUNTERS = {
    "tactical": ((20, "achieve_2_11"), (60, "achieve_2_12")),
    "cookingActions": ((30, "achieve_2_14"),),
    "toolBattles": ((20, "achieve_2_22"),),
    "produced/sandbox_1_wood": ((100, "achieve_2_25"),),
    "produced/sandbox_1_stone": ((100, "achieve_2_26"),),
    "produced/sandbox_1_iron": ((100, "achieve_2_27"),),
    "preservedFood": ((20, "achieve_2_29"),),
    "eliteRaids": ((3, "achieve_3_8"), (10, "achieve_3_9")),
    "outpostBattles": ((5, "achieve_3_13"),),
    "encounters": ((20, "achieve_3_14"),),
    "towns/sandbox_1_wood": ((100, "achieve_3_18"),),
    "towns/sandbox_1_stone": ((100, "achieve_3_19"),),
    "towns/sandbox_1_iron": ((100, "achieve_3_20"),),
    "goldSpent": ((5000, "achieve_3_21"),),
    "slugs": ((50, "achieve_3_25"),),
    "races": ((7, "achieve_3_26"),),
    "raceWins": ((7, "achieve_3_27"),),
    "beastsBeaten": ((1, "achieve_3_28"), (10, "achieve_3_29")),
    "beastsCaught": ((1, "achieve_3_30"), (10, "achieve_3_31")),
    "lures": ((1, "achieve_3_33"), (10, "achieve_3_34")),
}
_BASE_LEVELS = ((3, "achieve_2_1"), (6, "achieve_2_2"), (7, "achieve_2_20"))
RECIPE_COUNT = 43
_FIXED_RIFTS = 5


def raid_points():
    """The score of a raid by the text of its type; a reply can need it without a run."""
    points = economy_values("sandbox_perm", "sandbox_1")["score.raids"]
    return {str(number): points[kind] for number, kind in enumerate(_RAID_KINDS)}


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
    from ..shop import reclamation_wallet

    balance = v2_prosperity_balance(world.player_data, world.theme)
    ledger = world.extra.setdefault(PROGRESS_KEY, {"earned": balance})
    actual = min(amount, max(0, PROSPERITY_CAP - ledger["earned"]))
    if actual:
        world.player_data["inventory"][PROSPERITY_ITEM] = balance + actual
        ledger["earned"] += actual
        reclamation_wallet(world.player_data, "sandbox_1")
    return actual


def record_v2_achievement(world, achievement):
    if "achievementData" not in world.detail or achievement not in world.detail["achievementData"]:
        return
    complete = world.theme["collect"]["complete"]
    previous = complete["achievement"].copy() if "achievement" in complete else []
    if achievement not in previous:
        complete["achievement"] = [*previous, achievement]


def record_v2_progress(world, total, achievements):
    """Grant the achievements that the total has reached and show how far the others are."""
    collect = world.theme["collect"]
    complete, pending = collect["complete"], collect["pending"]
    for threshold, achievement in achievements:
        if total >= threshold:
            record_v2_achievement(world, achievement)
        elif "achievement" not in complete or achievement not in complete["achievement"].copy():
            if "achievement" not in pending:
                pending["achievement"] = {}
            pending["achievement"][achievement] = [total, threshold]


def record_v2_blocks(world):
    nodes = world.theme["main"]["map"]["node"].copy()
    record_v2_progress(world, sum(node["state"] >= 2 for node in nodes.values()), _BLOCKS)


def record_v2_keepsakes(world):
    """Count every keepsake that was ever owned, also those given away."""
    ledger = _ledger(world)
    ledger["keepsakes"] = list(dict.fromkeys([*ledger.get("keepsakes", ()), *world.theme["bag"]["craft"].copy()]))
    record_v2_progress(world, len(ledger["keepsakes"]), ((17, "achieve_3_22"),))


def record_v2_new_day(world, products, town_goods):
    """Count what the facilities and the expeditions to towns brought in overnight."""
    goods = [("produced", row["itemId"], row["count"]) for row in products]
    goods += [("towns", item, count) for item, count in town_goods.items()]
    for source, item, count in goods:
        if f"{source}/{item}" in _COUNTERS:
            _record_v2_craft_units(world, f"{source}/{item}", count)
    record_v2_blocks(world)
    record_v2_keepsakes(world)


def _score_buildings(theme, detail):
    stages = theme["main"]["stage"]["node"] if "stage" in theme["main"] else {}
    items = detail["buildingItemData"]
    points, by_rarity = {}, economy("score.buildings")
    for node_id, rule in detail["buildingNodeScoreData"]:
        subtotal = 0
        if node_id in stages:
            for _, entry in stages[node_id]["building"]:
                item = entry["key"]
                if entry["hpRatio"] > 0 and item in items:
                    subtotal += by_rarity.get(items[item]["itemRarity"], 0)
        points[node_id] = min(rule["limitScore"], subtotal)
    return points


def _ledger(world):
    if PROGRESS_KEY not in world.extra:
        inventory = world.player_data["inventory"]
        pocket = world.theme["bank"]["coin"]
        earned = pocket[PROSPERITY_ITEM] if PROSPERITY_ITEM in pocket else 0
        if PROSPERITY_ITEM in inventory:
            earned = inventory[PROSPERITY_ITEM]
        world.extra[PROGRESS_KEY] = {"earned": earned}
    return world.extra[PROGRESS_KEY]


def v2_recipe_count(detail, book):
    return sum(food_id in book and bool(food["recipes"]) for food_id, food in detail["foodData"])


def v2_achievement_progress(detail, theme, extra):
    """Return how far the player is with the achievements that count something."""
    counters = extra.get(PROGRESS_KEY, {}).get("crafting", {})
    totals = [(counters.get(category, 0), rows) for category, rows in _COUNTERS.items()]
    if "base" in theme:
        totals.append((theme["base"]["baseLv"], _BASE_LEVELS))
    if theme.get("cook"):
        totals.append((v2_recipe_count(detail, theme["cook"]["book"]), ((RECIPE_COUNT, "achieve_2_15"),)))
    if theme.get("riftInfo"):
        totals.append((len(theme["riftInfo"]["fixFinish"]), ((_FIXED_RIFTS, "achieve_3_15"),)))
    return {key: [min(total, target), target] for total, rows in totals for target, key in rows}


def v2_counter(world, category):
    return _ledger(world).get("crafting", {}).get(category, 0)


def _record_v2_craft_units(world, category, count):
    crafting = _ledger(world).setdefault("crafting", {})
    total = crafting.get(category, 0) + count
    crafting[category] = total
    record_v2_progress(world, total, _COUNTERS[category])


def record_v2_economy_activity(world, kind, item, count, *, recognized_recipe=False, seasoned=False):
    if world.theme["status"]["isChallenge"]:
        return
    if kind == "tactical":
        _record_v2_craft_units(world, "tactical", count)
    elif world.detail["foodData"][item]["duration"] < 0:
        _record_v2_craft_units(world, "preservedFood", count)
    if recognized_recipe:
        count_item(_ledger(world), "food", item, count)
        _record_v2_craft_units(world, "cookingActions", 1)
    if seasoned:
        record_v2_achievement(world, "achieve_2_13")
    items = const_json_loader[SANDBOX_PERM_TABLE]["itemData"]
    points = economy("score.food") if kind == "food" else economy("score.tactical")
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
    from .rift import fixed_rift_score

    week = range(day - world.game_const["daysBetweenAssessment"] + 1, day + 1)
    theme = world.theme
    main = theme["main"]
    nodes = main["map"]["node"] if "node" in main["map"] else {}
    battle_days = world.checkpoints.get("battle_days", {})
    craft_days = world.checkpoints.get("craft_days", {})
    day_score = max(points for start, points in economy("score.survival").items() if start <= day)
    ap_score = sum(battle_days.get(str(d), {}).get("decisions", 0) * economy("score.decision") for d in week)
    raid_counts = {}
    explored = {}
    for d in week:
        row = battle_days.get(str(d), {})
        explored.update(dict.fromkeys(row.get("firstNodes", ())))
        for key, count in row.get("raids", {}).items():
            raid_counts[key] = raid_counts.get(key, 0) + count
    per_raid, per_block = raid_points(), economy("score.blocks")
    raids = {key: [count, count * per_raid.get(key, 0)] for key, count in raid_counts.items()}
    explore_score = sum(
        per_block.get(nodes[node]["type"], 0) for node in explored if node in nodes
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


def _completed_rift_types(theme):
    if "riftInfo" not in theme or theme["riftInfo"] is None:
        return set()
    info = theme["riftInfo"].copy()
    return set(info.get("fixFinish", ())) | info.get("completedDifficultyLevel", {}).keys()


def _has_v2_building(theme, item_id):
    if "main" not in theme or theme["main"] is None or "stage" not in theme["main"]:
        return False
    return any(
        row["key"] == item_id and row["hpRatio"] > 0
        for _, stage in theme["main"]["stage"]["node"]
        if "building" in stage
        for _, row in stage["building"]
    )


def _v2_rift_level(theme, detail, difficulty_id):
    catalog = detail["riftDifficultyData"]
    if difficulty_id not in catalog or "riftInfo" not in theme or theme["riftInfo"] is None:
        return False
    info = theme["riftInfo"]
    if "completedDifficultyLevel" not in info:
        return False
    from .random_dungeon_1 import RANDOM_RIFT_ID

    levels = info["completedDifficultyLevel"]
    return RANDOM_RIFT_ID in levels and levels[RANDOM_RIFT_ID] >= catalog[difficulty_id]["difficultyLevel"]


MEDAL_TEMPLATES = frozenset({
    "Sbv2UpgradeBase", "Sbv2FinishQuest", "Sbv2BattleFinishWithChar", "Sbv2UnlockTech", "Sbv2UnlockCook",
    "Sbv2PlaceBuilding", "Sbv2PassRiftLevel", "Sbv2PassRiftCount", "Sbv2SurviveDays",
    "Sbv2CatchAnimal", "Sbv2KillBoss",
})
CAVE = 7


def _medal_progress(detail, theme, template, args, progress):
    if template == "Sbv2UpgradeBase":
        return theme["base"]["baseLv"], int(args[0])
    if template == "Sbv2FinishQuest":
        return int(args[0] in theme["quest"]["complete"].copy()), 1
    if template == "Sbv2BattleFinishWithChar":
        return progress.get("operatorBattles", {}).get(args[0], 0), int(args[1])
    if template == "Sbv2UnlockTech":
        return _valid_count(theme["tech"]["unlock"].copy(), detail["developmentData"]), int(args[0])
    if template == "Sbv2UnlockCook":
        # A finished run clears its cooking state before medal refresh runs.
        cook = theme["cook"] if "cook" in theme else None
        if cook is None or "book" not in cook or cook["book"] is None:
            return 0, int(args[0])
        book = cook["book"]
        count = sum(food_id in book and bool(food["recipes"]) for food_id, food in detail["foodData"])
        return count, int(args[0])
    if template == "Sbv2PlaceBuilding":
        return int(_has_v2_building(theme, args[0])), 1
    if template == "Sbv2PassRiftLevel":
        return int(_v2_rift_level(theme, detail, args[0])), 1
    if template == "Sbv2PassRiftCount":
        return max(progress.get("riftClears", 0), len(_completed_rift_types(theme))), int(args[0])
    if template == "Sbv2CatchAnimal":
        catches = progress.get("catches", {})
        return sum(catches.get(item, 0) for item in args[1].split(";")), int(args[0])
    if template == "Sbv2KillBoss":
        return len(progress.get("beatenCaves", ())), int(args[0])
    if template == "Sbv2SurviveDays":
        if args[0] != "challenge" or "challenge" not in theme:
            return 0, int(args[1])
        best = theme["challenge"]["best"]
        return (best["day"] if best is not None else 0), int(args[1])
    return 0, 1


def record_v2_catches(world, topic_id, captured):
    if world.theme["status"]["isChallenge"]:
        return
    catches = reclamation_medal_progress(world.player_data, topic_id).setdefault("catches", {})
    for item, count in captured.items():
        catches[item] = catches.get(item, 0) + count


def _remember_beaten_caves(player_data, topic_id, blocks):
    if blocks:
        progress = reclamation_medal_progress(player_data, topic_id)
        # 〔本地近似〕 A block counts once even after its leaders return.
        progress["beatenCaves"] = sorted(set(progress.get("beatenCaves", ())).union(blocks))


def record_v2_cave_clear(world, topic_id, node_id, node, stage):
    if node["type"] == CAVE and not world.theme["status"]["isChallenge"] and leaders_defeated(stage):
        _remember_beaten_caves(world.player_data, topic_id, [node_id])


def recover_v2_medal_progress(player_data, topic_id, theme):
    # Reading nested overlay entries would write empty branches to the player delta.
    state = theme.copy()
    if (state.get("status") or {}).get("isChallenge"):
        return
    holdings = Counter(row["item"] for row in saved_livestock(player_data.extra_save.save_obj))
    animals = (state.get("build") or {}).get("animal") or {}
    holdings.update({item: count for item, count in animals.items() if type(count) is int and count > 0})
    if holdings:
        catches = reclamation_medal_progress(player_data, topic_id).setdefault("catches", {})
        for item, count in holdings.items():
            # The surviving animals may already be in the battle tally.
            catches[item] = max(catches.get(item, 0), count)

    main = state.get("main") or {}
    nodes = main.get("map", {}).get("node", {})
    stages = main.get("stage", {}).get("node", {})
    beaten = [
        node_id for node_id, node in nodes.items()
        if node["type"] == CAVE and node_id in stages and leaders_defeated(stages[node_id])
    ]
    _remember_beaten_caves(player_data, topic_id, beaten)


def record_opening_reclamation_rift_clear(player_data, topic_id, theme):
    progress = reclamation_medal_progress(player_data, topic_id)
    progress["riftClears"] = max(progress.get("riftClears", 0), len(_completed_rift_types(theme))) + 1


def record_opening_reclamation_v2_battle(player_data, topic_id, attempt):
    if attempt["visit"] or not attempt.get("operators"):
        return
    roster = player_data["troop"]["chars"]
    progress = reclamation_medal_progress(player_data, topic_id)
    counts = progress.setdefault("operatorBattles", {})
    for char_id in {roster[str(instance)]["charId"] for instance in attempt["operators"] if str(instance) in roster}:
        counts[char_id] = counts.get(char_id, 0) + 1
