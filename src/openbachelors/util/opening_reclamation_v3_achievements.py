# Counts are taken from accepted actions. Inventories alone cannot prove historical production.
BASE_TOTALS = {
    "placements": ("achieve_2_5", 30),
    "harvests": ("achieve_2_8", 1),
    "produced": ("achieve_2_9", 10000),
    "spent": ("achieve_2_10", 10000),
}
EXPEDITION_TOTALS = {
    "elite": ("achieve_3_8", 3),
    "boss": ("achieve_3_9", 1),
    "recruits": ("achieve_3_10", 30),
    "relics": ("achieve_3_11", 20),
    "recipes": ("achieve_3_12", 20),
    "power": ("achieve_3_13", 1000),
    "aesthetics": ("achieve_3_14", 1000),
    "prosperity": ("achieve_3_15", 1000),
    "tasks": ("achieve_3_26", 50),
    "goldSpent": ("achieve_3_27", 1000),
    "meals": ("achieve_3_28", 20),
    "dispatches": ("achieve_3_29", 10),
}
PROCESSED_GOODS = {
    "sandbox_2_fiber": ("achieve_3_16", 10),
    "sandbox_2_leather": ("achieve_3_17", 10),
    "sandbox_2_binder": ("achieve_3_18", 10),
    "sandbox_2_protein": ("achieve_3_19", 10),
    "sandbox_2_rice": ("achieve_3_20", 30),
    "sandbox_2_fabric": ("achieve_3_21", 30),
}
STORY_ACHIEVEMENTS = {
    "story_1": "achieve_1_1", "story_2": "achieve_1_2", "story_3": "achieve_1_3", "story_4": "achieve_1_4",
    "story_5": "achieve_1_5", "story_7": "achieve_1_6", "story_6": "achieve_1_7",
}
BAND_ACHIEVEMENTS = {
    "band_farmer": "achieve_3_30", "band_merchant": "achieve_3_31", "band_nomadic": "achieve_3_32",
    "band_tailor": "achieve_3_33", "band_slaveholder": "achieve_3_34", "band_urbanplanner": "achieve_3_35",
}


def _award(theme, config, eligible):
    catalog = config["achievementData"]
    complete = theme["collect"]["complete"]
    previous = complete["achievement"].copy() if "achievement" in complete else []
    earned = {key for key in previous if key in catalog}
    earned.update(key for key in eligible if key in catalog)
    if len(earned) >= 10:
        earned.add("achieve_2_15")
    if len(earned) * 2 >= len(catalog):
        earned.add("achieve_2_16")
    if len(earned - {"achieve_2_17"}) == len(catalog) - 1:
        earned.add("achieve_2_17")
    additions = [key for key, _ in catalog if key in earned and key not in previous]
    if additions:
        complete["achievement"] = [*previous, *additions]


def v3_achievement_progress(metadata):
    totals = metadata.get("achievementTotals", {})
    return {
        achievement: [totals.get(key, 0), target]
        for key, (achievement, target) in (BASE_TOTALS | EXPEDITION_TOTALS).items()
    }


def _advance(theme, metadata, thresholds, amounts):
    """Count the amounts, show the counters to the client and return the achievements that are reached."""
    collect = theme["collect"]
    totals = metadata.setdefault("achievementTotals", {})
    eligible = []
    for key, count in amounts.items():
        achievement, target = thresholds[key]
        if count > 0:
            totals[key] = min(target, totals.get(key, 0) + count)
            if "achievement" not in collect["pending"]:
                collect["pending"]["achievement"] = {}
            collect["pending"]["achievement"][achievement] = [totals[key], target]
            if totals[key] == target:
                eligible.append(achievement)
    return eligible


def record_base_activity(theme, config, metadata, **amounts):
    _award(theme, config, _advance(theme, metadata, BASE_TOTALS, amounts))


def project_achievements(theme, config, *, energy=None, cleared=None, support=None):
    from .opening_reclamation_v3_progress import region_open
    from .opening_reclamation_v3_story import resident_ids

    base = theme["base"]
    complete = theme["collect"]["complete"]
    logs = complete["quest"].copy() if "quest" in complete else ()
    recipes = config["cookbookData"]
    owned = set(theme["inventory"]["cookbook"].copy())
    tech = set(theme["tech"]["unlock"].copy())
    bands = theme["band"] if "band" in theme else {}
    conditions = {
        "achieve_2_1": base["level"] >= 8,
        "achieve_2_2": base["level"] >= 12,
        "achieve_2_3": energy is not None and energy >= 4000,
        "achieve_2_4": "score" in base and base["score"] >= 15000,
        "achieve_2_6": cleared is not None and cleared >= 20,
        "achieve_2_7": sum(map(len, resident_ids(theme, config))) >= 5,
        "achieve_2_11": support is not None and support >= 120,
        "achieve_2_12": sum(key in recipes for key in owned) >= 15,
        "achieve_2_13": all(key in owned for key, _ in recipes),
        "achieve_2_14": all(key in tech for key, _ in config["developmentData"]),
        "achieve_3_25": sum(key in bands and bands[key]["level"] > 0 for key, _ in config["bandDataMap"]) >= 6,
    }
    eligible = [key for key, met in conditions.items() if met]
    eligible.extend(STORY_ACHIEVEMENTS[key] for key in logs if key in STORY_ACHIEVEMENTS)
    for index in range(1, 5):
        if region_open(theme, config, f"z_2_{index}"):
            eligible.append(f"achieve_3_{index}")
    _award(theme, config, eligible)


def record_expedition_achievements(theme, config, metadata, current, stage, battle, score):
    run = metadata["run"]
    if battle.get("giveUp"):
        return
    bag = current["bag"]
    counts = {
        "elite": score["enemy"].get("ELITE", {}).get("count", 0),
        "boss": score["enemy"].get("BOSS", {}).get("count", 0),
        "recruits": len(run.get("recruited", ())) + run.get("guests", 0),
        "relics": len(bag["relic"]) - run.get("startingRelics", len(bag["relic"])),
        "recipes": len(bag["recipe"]) - run.get("startingRecipes", len(bag["recipe"])),
        "power": score["power"],
        "aesthetics": int(current["game"]["aesth"]),
        "prosperity": int(current["game"]["pros"]),
        "tasks": len(run.get("medalTaskIds", ())),
        "goldSpent": run.get("goldSpent", 0),
        "meals": run.get("meals", 0),
        "dispatches": run.get("dispatches", 0),
    }
    eligible = _advance(theme, metadata, EXPEDITION_TOTALS, counts)
    band_id = current["band"]["id"]
    if score["totalScore"] >= config["gameConst"]["bandAchievementScore"] and band_id in BAND_ACHIEVEMENTS:
        eligible.append(BAND_ACHIEVEMENTS[band_id])
    if stage["stageId"] in config["exploreStageData"]:
        level = config["exploreStageDifficultyData"][score["difficultyId"]]["difficultyLevel"]
        levels = {0: "achieve_3_5", 3: "achieve_3_6", 5: "achieve_3_7"}
        if battle["success"] and level in levels:
            eligible.append(levels[level])
        statis = battle.get("statis")
        caught = statis.get("musbeastKill") if isinstance(statis, dict) else None
        if type(caught) is int and caught >= 20:
            eligible.append("achieve_3_22")
        if counts["prosperity"] >= 300:
            eligible.append("achieve_3_23")
        if counts["aesthetics"] >= 200:
            eligible.append("achieve_3_24")
        processed = run.get("processedGoods", {})
        eligible.extend(
            achievement for item_id, (achievement, target) in PROCESSED_GOODS.items()
            if processed.get(item_id, 0) >= target
        )
    _award(theme, config, eligible)
