"""SANDBOX_V2 沙洲遗闻 (sandbox_1) at graduation: account progress; the map, saves and buildings on it stay."""
from ....const.filepath import SANDBOX_PERM_TABLE, SANDBOX_TMPL_JSON
from ....graduation import keep_unique
from ....util.const_json_loader import const_json_loader
from ....util.run_random import bind_mode
from ...run_economy import bind_economy
from ..topics import add_missing, raise_amounts
from .economy import add_food_stack
from .manager import V2_TEMPLATE, V2_TOPIC, OpeningReclamationV2, day_tier
from .rift import team_level_from_tech
from .runes import refresh_v2_runes
from .shop import restock_days, shop_slots
from .special import CHALLENGE_PARENT, SPECIAL_KEY, active_challenge
from .story_progress import STARTER_HUNT_NODE, finish_story
from .training import in_training, leave


def _raise_base(detail, rows):
    """The highest base level with what its upgrades open."""
    base, main = rows["base"], rows["main"]
    top = detail["baseUpdate"][len(detail["baseUpdate"]) - 1]["baseLevel"]
    if base["baseLv"] < top:
        base["baseLv"] = top
    for key in ("portableUnlock", "outpostUnlock"):
        if key not in base or not base[key]:
            base[key] = True
    if "shop" not in rows or not rows["shop"] or not rows["shop"]["unlock"]:
        interval = detail["gameConst"]["daysBetweenAssessment"]
        rows["shop"] = {
            "unlock": True, "day": restock_days(main["game"]["day"], interval),
            "slots": shop_slots(detail, rows, top),
        }
    nodes = main["map"]["node"]
    portable = detail["mapData"][main["game"]["mapId"]]["monthModeNodeId"]
    if portable in nodes and nodes[portable]["state"] < 2:
        nodes[portable]["state"] = 2


def _finish_quests(detail, quest):
    add_missing(quest, "complete", [key for key, _ in detail["questLineData"]])
    # Completing a quest takes it off the tracker, or its tip would play again.
    quests, done = detail["questData"], set(quest["complete"].copy())
    pending = quest["pending"].copy()
    kept = [
        row for row in pending
        if row["id"] not in quests or quests[row["id"]]["questLine"] not in done
        or quests[row["id"]]["questLineType"] == "NONE"
    ]
    if kept != pending:
        quest["pending"] = kept


def _raise_stock(detail, rows, template):
    """The stocks of today's finished account."""
    raise_amounts(rows["bag"]["material"], template["bag"]["material"].copy())
    raise_amounts(rows["bank"]["coin"], template["bank"]["coin"].copy())
    for kind in ("building", "tactical"):
        raise_amounts(rows["build"][kind], template["build"][kind].copy())
    raise_amounts(rows["racing"], {"token": template["racing"]["token"]})
    cook = rows["cook"]
    # The template holds the drinks as the energy the client shows.
    raise_amounts(cook, {"drink": template["cook"]["drink"] // detail["basicConst"]["drinkCostOnce"]})
    for _, food in template["cook"]["food"]:
        seasoning = sorted(food["sub"].copy())
        owned = sum(
            row["count"] for row in cook["food"].copy().values()
            if row["id"] == food["id"] and sorted(row["sub"]) == seasoning
        )
        if owned < food["count"]:
            add_food_stack(cook["food"], food["id"], seasoning, food["count"] - owned)


def _raise_rifts(detail, rows):
    info = rows["riftInfo"]
    if not info["isUnlocked"]:
        info["isUnlocked"] = True
    levels = {}
    for _, row in detail["riftDifficultyData"]:
        levels[row["riftId"]] = max(row["difficultyLevel"], levels.get(row["riftId"], 0))
    for key in ("completedDifficultyLevel", "difficultyLvMax"):
        if key not in info:
            info[key] = {}
        raise_amounts(info[key], levels)
    raise_amounts(info, {"teamLv": team_level_from_tech(detail, rows["tech"]["unlock"].copy())})
    # A booked rift is still to be played.
    booked = info["reservation"] if "reservation" in info else None
    add_missing(info, "fixFinish", [
        key for key, _ in detail["fixedRiftData"] if booked is None or key != booked["rift"]
    ])


def _raise_world(detail, rows):
    """Account progress of the standard world, live or suspended by a challenge."""
    template = const_json_loader[SANDBOX_TMPL_JSON]["template"][V2_TEMPLATE][V2_TOPIC]
    add_missing(rows["tech"], "unlock", [key for key, _ in detail["developmentData"]])
    _finish_quests(detail, rows["quest"])
    for book, table in (("cook", "foodData"), ("build", "craftItemData")):
        known = rows[book]["book"]
        for key, _ in detail[table]:
            if key not in known:
                known[key] = 0
    keepsakes = [
        key for key, item in const_json_loader[SANDBOX_PERM_TABLE]["itemData"]
        if key.startswith(f"{V2_TOPIC}_") and item["itemType"] == "CRAFT"
    ]
    add_missing(rows["bag"], "craft", keepsakes)
    add_missing(rows["base"], "bossKill", template["base"]["bossKill"].copy())
    if "unlock" not in rows["racing"] or not rows["racing"]["unlock"]:
        rows["racing"]["unlock"] = True
    _raise_base(detail, rows)
    _raise_rifts(detail, rows)
    _raise_stock(detail, rows, template)


def _raise_records(player_data, detail, theme, timestamp):
    """The archive, the monthly battles and the best challenge."""
    collected = theme["collect"]["complete"]
    add_missing(collected, "achievement", [key for key, _ in detail["achievementData"]])
    add_missing(collected, "quest", [key for key, _ in detail["archiveQuestData"]])

    if "month" not in theme or theme["month"] is None:
        theme["month"] = {"rushPass": []}
    passed = theme["month"]["rushPass"].copy()
    rushes = [row for _, row in detail["monthRushData"] if row["monthlyRushId"] not in passed]
    keep_unique(player_data, [reward.copy() for row in rushes for _, reward in row["rewardItemList"]], timestamp)
    add_missing(theme["month"], "rushPass", [row["monthlyRushId"] for row in rushes])

    tracker = theme["challenge"]
    rewards = detail["challengeModeData"]["challengeModeRewardData"]
    top = max(row["rewardDay"] for _, row in rewards)
    best = tracker["best"]
    reached = best["day"] if best is not None else 0
    for key, row in rewards:
        if row["rewardDay"] > reached and (key not in tracker["reward"] or not tracker["reward"][key]):
            keep_unique(player_data, [reward.copy() for _, reward in row["rewardItemList"]], timestamp)
            tracker["reward"][key] = 1
    if reached < top:
        tracker["best"] = {"startDay": 1, "startLoadTimes": 0, "day": top, "enemyKill": 0, "ts": timestamp}


def graduated(player_data, timestamp):
    bind_mode(player_data, V2_TOPIC, "graduation")
    bind_economy("sandbox_perm", V2_TOPIC, lambda: day_tier(player_data))
    world = OpeningReclamationV2(player_data, timestamp)
    if in_training(world.extra):
        leave(world)
    created = world._game() is None
    if created:
        world.create_game({})
    challenge = active_challenge(world)
    rows = world.extra[SPECIAL_KEY][CHALLENGE_PARENT] if challenge else world.theme
    _raise_world(world.detail, rows)
    if world.checkpoints.get("daily"):
        # Loading the day's own checkpoint must not undo the progress.
        _raise_world(world.detail, world.checkpoints["daily"])
    finish_story(world, rows, rows if challenge else world.extra)
    _raise_records(player_data, world.detail, world.theme, timestamp)
    if not challenge:
        refresh_v2_runes(world)
    if created:
        # The first day's checkpoint was taken before the progress; loading it must not undo it.
        daily = world._world()
        daily["main"]["map"]["node"][STARTER_HUNT_NODE]["state"] = 2
        world._save_daily(daily)
