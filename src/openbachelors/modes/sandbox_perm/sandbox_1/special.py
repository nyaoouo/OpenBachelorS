from ....const.filepath import SANDBOX_PERM_TABLE
from ....util.const_json_loader import const_json_loader
from ....util.helper import decode_battle_log
from ....mission.missions import copy_mission_state, grant_mission_reward
from ....quest.stage import COMPLETE, FAILED, PASSED
from .progress import ASSESSMENT_KEY, PROSPERITY_ITEM, credit_v2_prosperity, record_v2_achievement
from .weather import WORST_LEVEL, month_runes, month_weather, refresh_weather
from .raids import (
    BANDIT_SOURCE, CRAB_QUEST, EVENT_SOURCE, INHERITED_SOURCE, NATURAL_SOURCE, advance_reclamation_raids,
)
from .rare_raids import RALLY_SOURCE, THIEF_SOURCE
from .layout import DAY, SEASON, WEEK, heal_leaders, renew_blocks
from .runes import refresh_v2_runes
from ....util.run_random import uuid4
from ...run_economy import economy


SPECIAL_KEY = "opening_reclamation_v2_special"
BATTLE_ATTEMPT_KEY = "opening_reclamation_v2_battle"
CHALLENGE_PARENT = "challenge_parent"
_CHALLENGE_SEASON = 3
ZONE_UNLOCK_ACHIEVEMENTS = {
    "z_1_1": "achieve_3_4",
    "z_1_2": "achieve_3_5",
    "z_1_3": "achieve_3_6",
    "z_1_4": "achieve_3_7",
    "z_1_5": "achieve_3_23",
}


def special_error(message):
    return {"result": 1, "error": message}


def reveal_v2_neighbors(map_data, node_id):
    nodes = map_data["node"]
    zones = map_data["zone"]
    opened_zones = []
    for _, neighbor in nodes[node_id]["relate"]["adj"]:
        node = nodes[neighbor]
        if node["state"] < 2:
            node["state"] = 2
        zone = zones[node["zone"]]
        if not zone["state"]:
            zone["state"] = 1
            opened_zones.append(node["zone"])
    return opened_zones


def record_v2_zone_unlock(world, zone_id):
    achievement = ZONE_UNLOCK_ACHIEVEMENTS.get(zone_id)
    if achievement is not None:
        record_v2_achievement(world, achievement)


def side_state(extra):
    return extra.setdefault(SPECIAL_KEY, {})


def active_side_battle(extra):
    side = extra.get(SPECIAL_KEY, {})
    return any(kind in side and "finish" not in side[kind] for kind in ("month", "race"))


def clear_side_battles(extra):
    side = extra.get(SPECIAL_KEY, {})
    for kind in ("month", "race"):
        side.pop(kind, None)


def side_outcome(world, request, attempt):
    data = request.get("data")
    if not isinstance(data, str):
        return None
    try:
        result = decode_battle_log(world.player_data, data)
    except ValueError:
        return None
    if not isinstance(result, dict) or result.get("completeState") not in (FAILED, PASSED, COMPLETE):
        return None
    if not attempt or result.get("battleId") != attempt["id"]:
        return None
    return result


def _grant_rewards(world, rewards):
    items = []
    for _, reward in rewards:
        if reward["type"] == "SANDBOX_TOKEN" and reward["id"] == PROSPERITY_ITEM:
            granted = credit_v2_prosperity(world, reward["count"])
            if granted:
                items.append({"id": PROSPERITY_ITEM, "count": granted, "type": "SANDBOX_TOKEN"})
        else:
            grant_mission_reward(world.player_data, reward, items)
    return items


def _latest_assessment(theme, extra):
    """Day and world of the latest assessment; a save of an older version may have no world of it."""
    saves = theme["archive"]["save"].copy()
    if not saves:
        return None, None
    day = saves[-1]["day"]
    return day, extra.get(ASSESSMENT_KEY, {}).get("assessments", {}).get(str(day))


def refresh_v2_challenge(theme, extra):
    if "challenge" not in theme or theme["challenge"] is None:
        theme["challenge"] = {
            "status": 0, "unlock": {}, "hasSettleDayDoc": False,
            "cur": None, "best": None, "last": None, "reward": {}, "hasEnteredOnce": False,
        }
    tracker = theme["challenge"]
    if tracker["status"] == 2 and not theme["status"]["isChallenge"]:
        # Older versions left the trial with the settlement, and the client could not close its page.
        tracker["status"], tracker["cur"] = 0, None
    if "unlock" not in tracker:
        tracker["unlock"] = {}
    saves = theme["archive"]["save"].copy()
    ordered = sorted(saves, key=lambda save: save["ts"])
    if saves != ordered:
        theme["archive"]["save"] = ordered
    if tracker["status"] == 0:
        world = _latest_assessment(theme, extra)[1] or theme
        quest = world["quest"]["complete"].copy()
        act = 3 if "mainline3c" in quest else 2 if "mainline2b" in quest else 0
        unlock = {"challenge_unlock_1": [act, 3], "challenge_unlock_2": [world["base"]["baseLv"], 6]}
        for key, progress in unlock.items():
            if key not in tracker["unlock"] or tracker["unlock"][key].copy() != progress:
                tracker["unlock"][key] = progress
    has_save = bool(saves)
    if "hasSettleDayDoc" not in tracker or tracker["hasSettleDayDoc"] != has_save:
        tracker["hasSettleDayDoc"] = has_save


def active_challenge(world):
    """A trial, until its settlement page is closed: the client reads that page only inside the trial."""
    return CHALLENGE_PARENT in world.extra.get(SPECIAL_KEY, {}) and world.theme["status"]["isChallenge"]


def _prepare_challenge_environment(world, projected, start_day):
    from .manager import _daily_report, _season
    from .encounters import remove_encounters
    from .missions import advance_v2_missions
    from .story_quests import hide_story_quests

    main = projected["main"]
    # A main-world wave keeps its route, but its birth day belongs to the suspended calendar.
    main.get("enemy", {})["rareAnimal"] = {}
    raids = main.get("enemy", {}).get("enemyRush", {})
    for uid, raid in list(raids.items()):
        source = raid.get("src", {}).get("id")
        if source == THIEF_SOURCE:
            del raids[uid]
        elif source in (NATURAL_SOURCE, BANDIT_SOURCE, EVENT_SOURCE, RALLY_SOURCE, CRAB_QUEST):
            raid["src"] = {"type": 0, "id": INHERITED_SOURCE}
            raid.pop("wait", None)
    for key in ("npc", "event"):
        main.get(key, {}).get("node", {}).pop("n918E", None)
    remove_encounters(main)
    hide_story_quests(projected)
    region = main["map"]
    season = region.get("season") or _season(world.game_const, start_day)
    region["season"] = {**season, "type": _CHALLENGE_SEASON}
    renew_blocks(main, (DAY, WEEK, SEASON))
    heal_leaders(main)
    refresh_weather(main, renew=True)
    daily = _daily_report(0, season_change=True)
    main.setdefault("report", {})["daily"] = daily

    advance_v2_missions(projected, start_day, world.detail, challenge=True)


def enter_challenge(world, _request):
    if active_challenge(world):
        return {}
    error = world._require_day_transition()
    if error:
        return error
    refresh_v2_challenge(world.theme, world.extra)
    tracker = world.theme["challenge"]
    if (
        tracker["status"] != 0 or not tracker["hasSettleDayDoc"]
        or any(row[0] < row[1] for _, row in tracker["unlock"])
    ):
        return special_error("Reclamation challenge is locked or already settled")
    parent = world._world()
    side_state(world.extra)[CHALLENGE_PARENT] = parent
    start_day, checkpoint = _latest_assessment(world.theme, world.extra)
    if checkpoint:
        world.restore_checkpoint(checkpoint)
    world.take_tier()
    world.extra.pop(BATTLE_ATTEMPT_KEY, None)
    world.extra.pop("cur_node_id", None)
    game = world._game()
    world_day = game["day"]
    tracker["cur"] = {
        "instId": 1, "startDay": start_day if checkpoint else world_day,
        "startLoadTimes": world.archive["loadTimes"] if "loadTimes" in world.archive else 0,
        "enemyKill": 0, "hardRatio": 11,
    }
    tracker["status"] = 1
    tracker["hasEnteredOnce"] = True
    world.summary["inChallenge"] = True
    status = world.theme["status"]
    status["isChallenge"] = True
    status["isGuide"] = False
    status["mode"] = 0
    game["day"] = 1
    game["maxDay"] = 0
    game["ap"] = game["maxAp"]
    world.theme["troop"]["usedChar"] = []
    rune = world.theme["buff"]["rune"]
    runes = [name for _, name in rune["global"] if name not in ("normal_mode_buff1", "normal_mode_buff3")]
    if "season_rainy" not in runes:
        runes.append("season_rainy")
    rune["global"] = runes
    projected = world._world()
    _prepare_challenge_environment(world, projected, world_day)
    advance_reclamation_raids(projected, world.detail)
    world._restore_world(projected)
    return {}


def _produce_challenge_goods(projected, detail):
    from .base import facility_products
    from .economy import add_balance

    main = projected["main"]
    if main["map"]["season"]["type"] != _CHALLENGE_SEASON:
        return
    home = detail["mapData"][main["game"]["mapId"]]["centerNodeId"]
    buildings = main.get("stage", {}).get("node", {}).get(home, {}).get("building", ())
    products = facility_products(projected, buildings, planter_output=economy("facility.trial_planter_output"))
    for product in products:
        add_balance(projected["bag"]["material"], product["itemId"], product["count"])
    if products:
        main["report"]["daily"]["baseProduct"] = products


def challenge_next_day(world):
    day = world._game()["day"] + 1
    projected = world._next_world(ordinary=False)
    _produce_challenge_goods(projected, world.detail)
    world._restore_world(projected)
    world.theme["challenge"]["cur"]["hardRatio"] = 10 + day + (day - 1) // 9 * 10
    return {}


def _restore_challenge_parent(world):
    side = side_state(world.extra)
    parent = side.pop(CHALLENGE_PARENT)
    world._restore_world(parent)
    world.summary["day"] = parent["main"]["game"]["day"]
    world.summary["inChallenge"] = False
    world.extra.pop(BATTLE_ATTEMPT_KEY, None)


def settle_challenge(world, _request):
    if world.theme["challenge"]["status"] == 2:
        return {}
    if not active_challenge(world) or (
        world.extra.get(BATTLE_ATTEMPT_KEY) and "finish" not in world.extra[BATTLE_ATTEMPT_KEY]
    ):
        return special_error("No ended Reclamation challenge to settle")
    world.theme["challenge"]["status"] = 2
    if world._game()["day"] >= 18:
        record_v2_achievement(world, "achieve_3_24")
    return {}


def _record_challenge(world, tracker):
    """The settlement page shows the day of the trial and compares it with the former best, so this follows it."""
    progress = tracker["cur"]
    record = {
        "startDay": progress["startDay"], "startLoadTimes": progress["startLoadTimes"],
        "day": world._game()["day"], "enemyKill": progress["enemyKill"], "ts": world.timestamp,
    }
    tracker["last"] = record
    best = tracker["best"]
    if best is None or record["day"] > best["day"]:
        tracker["best"] = record


def exit_challenge(world, _request):
    tracker = world.theme["challenge"]
    if active_challenge(world):
        if tracker["status"] == 2:
            _record_challenge(world, tracker)
        _restore_challenge_parent(world)
    elif world.theme["status"]["isChallenge"]:
        return special_error("Original Reclamation world is unavailable")
    tracker["status"] = 0
    tracker["cur"] = None
    return {}


def claim_challenge_rewards(world, request):
    ids = request.get("rewardIds")
    if not isinstance(ids, list) or any(not isinstance(key, str) for key in ids):
        return special_error("Invalid Reclamation challenge reward list")
    tracker = world.theme["challenge"]
    if tracker["status"] == 1:
        return special_error("Settle the Reclamation challenge before claiming")
    best = tracker["best"]
    earned_day = best["day"] if best is not None else 0
    paid = tracker["reward"]
    table = world.detail["challengeModeData"]["challengeModeRewardData"]
    if any(key not in table or table[key]["rewardDay"] > earned_day for key in ids):
        return special_error("Reclamation challenge reward is locked")
    items = []
    for key in dict.fromkeys(ids):
        if key not in paid or not paid[key]:
            items.extend(_grant_rewards(world, table[key]["rewardItemList"]))
            paid[key] = 1
    return {"items": items}


def _month_reward(world, month_id):
    for _, data in world.detail["monthRushData"]:
        if data["monthlyRushId"] == month_id:
            return data


def _month_open(world, row):
    topics = const_json_loader[SANDBOX_PERM_TABLE]["basicInfo"]
    stored = topics["sandbox_1"]["fullStoredTime"]
    return world.timestamp >= stored or row["startTime"] <= world.timestamp <= row["endTime"]


def start_month_battle(world, manager):
    error = world._require_main_world()
    if error:
        return error
    request = manager.request_json
    month_id = request.get("monthRushId")
    row = _month_reward(world, month_id)
    if row is None or not _month_open(world, row):
        return special_error("Reclamation monthly battle is unavailable")
    squad = request.get("squadIdx")
    if type(squad) is not int or not 0 <= squad < len(world.theme["troop"]["squad"]):
        return special_error("Unknown Reclamation squad")
    side = side_state(world.extra)
    existing = side.get("month")
    if existing and "finish" not in existing and (existing["month"], existing["squad"]) == (month_id, squad):
        return dict(existing["start"])
    error = world._require_day_transition()
    if error:
        return error
    start = {"battleId": str(uuid4()), "extraRunes": []}
    manager.response = start
    manager.calc_extra_rune()
    start["extraRunes"].extend(month_runes(world.detail, row))
    refresh_v2_runes(world)
    side["month"] = {"id": start["battleId"], "month": month_id, "squad": squad, "start": start}
    return dict(start)


def finish_month_battle(world, request):
    side = side_state(world.extra)
    attempt = side.get("month")
    result = side_outcome(world, request, attempt)
    if result is None:
        return special_error("Invalid or unrecognized Reclamation monthly battle")
    if "finish" in attempt:
        return dict(attempt["finish"])
    row = _month_reward(world, attempt["month"])
    won = result["completeState"] >= PASSED and result.get("giveUp") != 1
    group = next(
        group for _, entries in world.detail["rushEnemyData"]["rushEnemyGroupConfigs"]
        for _, group in entries if group["enemyGroupKey"] == row["rushGroupKey"]
    )
    count = sum(unit["count"] for _, unit in group["enemy"])
    theme = world.theme
    if "month" not in theme or theme["month"] is None:
        theme["month"] = {"rushPass": []}
    passed = theme["month"]["rushPass"].copy()
    first = won and attempt["month"] not in passed
    if won and month_weather(world.detail, row)["weatherLevel"] == WORST_LEVEL:
        record_v2_achievement(world, "achieve_3_12")
    if first:
        theme["month"]["rushPass"] = [*passed, attempt["month"]]
        _grant_rewards(world, row["rewardItemList"])
    finish = {
        "success": won, "firstPass": first, "enemyRushCount": [count, 0 if won else count],
    }
    attempt["finish"] = finish
    return dict(finish)
