from ..const.filepath import MEDAL_TABLE, SANDBOX_PERM_TABLE
from .const_json_loader import const_json_loader
from .opening_medals import award_opening_medal, has_earned_medal, medal_in_window


MEDAL_PROGRESS = "opening_reclamation_medal_progress"
SUPPORTED_TEMPLATES = {
    "Sbv2UpgradeBase", "Sbv2FinishQuest", "Sbv2BattleFinishWithChar", "Sbv2UnlockCook", "Sbv2PlaceBuilding",
    "Sbv2PassRiftLevel", "Sbv2PassRiftCount", "Sbv2UnlockTech", "Sbv2SurviveDays",
    "Sbv3BaseUpgrade", "Sbv3QuestFinish", "Sbv3BattleTaskCount", "Sbv3GainCookbook", "Sbv3ElectricScore",
    "Sbv3ClearDebris", "Sbv3PassDungeon", "Sbv3DeployBuilding", "Sbv3TechUnlock", "Sbv3DungeonKillEnemyType",
}


def _valid_count(ids, catalog):
    return sum(key in catalog for key in set(ids))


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
    from .opening_reclamation_v2_random_rift import RANDOM_RIFT_ID

    levels = info["completedDifficultyLevel"]
    return RANDOM_RIFT_ID in levels and levels[RANDOM_RIFT_ID] >= catalog[difficulty_id]["difficultyLevel"]


def _v3_debris_count(theme):
    base = theme["base"]
    return len(base["debris"].copy()) if "debris" in base else 0


def _v3_building_count(theme, detail, trap_type):
    items = {
        trap["itemId"] for _, trap in detail["baseTrapData"]
        if trap["itemId"] and trap["trapType"] == trap_type
    }
    return sum(item in items and bool(len(placements)) for item, placements in theme["base"]["building"])


def _cumulative_by_difficulty(counts, minimum):
    return sum(count for level, count in counts.items() if int(level) >= minimum)


def _v3_confirmed_dungeons(theme, detail):
    nodes = theme["map"]["node"]
    return sum(
        rules["stageId"] in detail["exploreStageData"] and key in nodes and nodes[key]["state"] == 2
        for key, rules in detail["mainMapData"]["nodes"]
    )


def _medal_progress(theme, detail, topic_id, template, args, progress):
    if template == "Sbv2UpgradeBase":
        return theme["base"]["baseLv"], int(args[0])
    if template == "Sbv3BaseUpgrade":
        return theme["base"]["level"], int(args[0])
    if template in ("Sbv2FinishQuest", "Sbv3QuestFinish"):
        return int(args[0] in theme["quest"]["complete"].copy()), 1
    if template == "Sbv2BattleFinishWithChar":
        return progress.get("operatorBattles", {}).get(args[0], 0), int(args[1])
    if template in ("Sbv2UnlockTech", "Sbv3TechUnlock"):
        return _valid_count(theme["tech"]["unlock"].copy(), detail["developmentData"]), int(args[0])
    if template == "Sbv2UnlockCook":
        # A finished run clears its cooking state before medal refresh runs.
        cook = theme["cook"] if "cook" in theme else None
        if cook is None or "book" not in cook or cook["book"] is None:
            return 0, int(args[0])
        book = cook["book"]
        count = sum(food_id in book and bool(food["recipes"]) for food_id, food in detail["foodData"])
        return count, int(args[0])
    if template == "Sbv3GainCookbook":
        return _valid_count(theme["inventory"]["cookbook"].copy(), detail["cookbookData"]), int(args[0])
    if template == "Sbv2PlaceBuilding":
        return int(_has_v2_building(theme, args[0])), 1
    if template == "Sbv2PassRiftLevel":
        return int(_v2_rift_level(theme, detail, args[0])), 1
    if template == "Sbv2PassRiftCount":
        return max(progress.get("riftClears", 0), len(_completed_rift_types(theme))), int(args[0])
    if template == "Sbv2SurviveDays":
        if args[0] != "challenge" or "challenge" not in theme:
            return 0, int(args[1])
        best = theme["challenge"]["best"]
        return (best["day"] if best is not None else 0), int(args[1])
    if template == "Sbv3BattleTaskCount":
        return progress.get("battleTasks", 0), int(args[0])
    if template == "Sbv3ElectricScore":
        from .opening_reclamation_v3_base import base_energy

        return int(base_energy(detail, theme["base"]["building"].copy())), int(args[0])
    if template == "Sbv3ClearDebris":
        return _v3_debris_count(theme), int(args[0])
    if template == "Sbv3PassDungeon":
        target, minimum = map(int, args)
        count = _cumulative_by_difficulty(progress.get("dungeonClears", {}), minimum)
        if minimum == 0:
            count = max(count + progress.get("legacyDungeonClears", 0), _v3_confirmed_dungeons(theme, detail))
        return count, target
    if template == "Sbv3DeployBuilding":
        return _v3_building_count(theme, detail, args[0]), int(args[1])
    if template == "Sbv3DungeonKillEnemyType":
        minimum, kind, target = args
        counts = progress.get("dungeonKills", {}).get(kind, {})
        return _cumulative_by_difficulty(counts, int(minimum)), int(target)
    return 0, 1


def reclamation_medal_progress(player_data, topic_id):
    return player_data.extra_save.save_obj.setdefault(MEDAL_PROGRESS, {}).setdefault(topic_id, {})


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


def record_opening_reclamation_expedition_tasks(detail, stage, run, statis, day) -> set[str]:
    quest = statis.get("quest") if isinstance(statis, dict) else None
    completed = quest.get("questComplete") if isinstance(quest, dict) else None
    if not isinstance(completed, list):
        return set()
    slots = detail["taskSlotData"]
    available_slots = [
        slots[slot_id]
        for _, slot_id in stage["taskSlots"] or ()
        if slot_id in slots and slots[slot_id]["unlockDay"] <= day
    ]
    allowed = {
        task_id for slot in available_slots for _, task_id in slot["fixedTasks"] or ()
    }
    if any(not slot["isFixed"] for slot in available_slots):
        pools = detail["taskPoolData"]
        allowed.update(
            row["taskId"]
            for _, pool in stage["taskPool"] or ()
            if pool in pools
            for _, row in pools[pool]["taskWeights"]
        )
    task_data = detail["taskData"]
    eligible = {
        row["taskId"] for row in completed
        if isinstance(row, dict) and isinstance(row.get("taskId"), str)
        and row["taskId"] in allowed and row["taskId"] in task_data
        and (
            row.get("difficulty") == task_data[row["taskId"]]["difficulty"]
            or (type(row.get("difficulty")) is int and 0 <= row["difficulty"] <= 3)
        )
        and type(row.get("time")) is int and row["time"] >= 0
    }
    if eligible:
        prior = run.get("medalTaskIds", ())
        run["medalTaskIds"] = sorted(set(prior) | eligible)
    return eligible


def record_opening_reclamation_expedition(player_data, topic_id, theme, detail, stage, run, battle, score, snapshot):
    if battle.get("giveUp"):
        return
    progress = reclamation_medal_progress(player_data, topic_id)
    completed = run.get("medalTaskIds", ())
    if completed:
        progress["battleTasks"] = progress.get("battleTasks", 0) + len(completed)
    difficulties = detail["exploreStageDifficultyData"]
    difficulty_id = score["difficultyId"]
    if not battle["success"] or stage["stageId"] not in detail["exploreStageData"] or difficulty_id not in difficulties:
        return
    level = str(difficulties[difficulty_id]["difficultyLevel"])
    # Existing cleared nodes prove distinct successful expeditions at an unknown difficulty.
    progress.setdefault("legacyDungeonClears", _v3_confirmed_dungeons(theme, detail))
    clears = progress.setdefault("dungeonClears", {})
    clears[level] = clears.get(level, 0) + 1
    statis = battle.get("statis")
    fallback = statis.get("enemyKillByType") if isinstance(statis, dict) else None
    enemies = snapshot.get("enemyDeathCountByLevel", fallback)
    if not isinstance(enemies, dict):
        return
    for tier, kind in enumerate(("NORMAL", "ELITE", "BOSS")):
        # The client sends EnemyLevelType as integer dictionary keys, serialized as strings.
        count = enemies.get(str(tier), enemies.get(tier))
        if type(count) is not int or count <= 0:
            continue
        counts = progress.setdefault("dungeonKills", {}).setdefault(kind, {})
        counts[level] = counts.get(level, 0) + count


def _skin_purchase_time(player_data, topic_id, args):
    from .opening_reclamation_shop import reclamation_skin_purchase_time

    kind, skin_id, deadline = args
    if kind != "1":
        return None
    purchased_at = reclamation_skin_purchase_time(player_data, topic_id, skin_id)
    return purchased_at if purchased_at is not None and purchased_at <= int(deadline) else None


def refresh_opening_reclamation_medals(player_data, timestamp, *, topic_id=None, progress_writer=None):
    from .opening_reclamation import opening_reclamation_available, opening_reclamation_topics
    from .opening_reclamation_v3_base import repair_debris

    if not opening_reclamation_available(player_data) or "sandboxPerm" not in player_data:
        return
    sandbox = player_data["sandboxPerm"]
    if "template" not in sandbox:
        return
    themes = sandbox["template"]
    available = opening_reclamation_topics()
    table = const_json_loader[SANDBOX_PERM_TABLE]
    topics = {
        key: (themes[mode][key], table["detail"][mode][key])
        for key, mode in available.items()
        if (topic_id is None or topic_id == key) and mode in themes and key in themes[mode]
    }
    if not topics:
        return
    for key, (theme, _) in topics.items():
        if available[key] == "SANDBOX_V3" and "base" in theme:
            repair_debris(theme, player_data.extra_save.save_obj, key)
    medal_table = const_json_loader[MEDAL_TABLE]
    groups = {
        group["groupId"]: group["medalId"].copy()
        for _, group in medal_table["medalTypeData"]["rogueMedal"]["groupData"]
    }
    topic_ids = {
        medal_id: key
        for key in topics
        for medal_id in groups.get(table["basicInfo"][key]["medalGroupId"], ())
    }
    medals = player_data["medal"]["medals"]
    progress = player_data.extra_save.save_obj.get(MEDAL_PROGRESS, {})
    sets = []
    for _, rule in medal_table["medalList"]:
        medal_id = rule["medalId"]
        key = topic_ids.get(medal_id) or topic_ids.get(rule["originMedal"])
        if key is None or has_earned_medal(medals, medal_id):
            continue
        template = rule["template"]
        args = rule["unlockParam"].copy()
        if template is None and rule["preMedalIdList"]:
            sets.append(rule)
        elif template == "GotItemBeforeTime":
            purchased_at = _skin_purchase_time(player_data, key, args)
            if purchased_at is not None and purchased_at <= timestamp:
                award_opening_medal(player_data, rule, purchased_at)
        elif template in SUPPORTED_TEMPLATES and args and args[0] == key:
            theme, detail = topics[key]
            current, target = _medal_progress(theme, detail, key, template, args[1:], progress.get(key, {}))
            if current >= target:
                award_opening_medal(player_data, rule, timestamp)
            elif progress_writer is not None and 0 < current < target and medal_in_window(rule, timestamp):
                progress_writer(player_data, medal_id, current, target)

    for rule in sets:
        award_opening_medal(player_data, rule, timestamp)
