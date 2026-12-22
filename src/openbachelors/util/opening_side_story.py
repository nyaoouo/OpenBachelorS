import re
from collections import defaultdict
from random import getrandbits, sample

from ..const.filepath import (
    ACTIVITY_TABLE,
    BUILDING_DATA,
    OPENING_STAGE_DROP_CALIBRATION,
    RES_EXCEL_DIRPATH,
    RETRO_TABLE,
    STAGE_TABLE,
    STORY_REVIEW_TABLE,
    ZONE_TABLE,
)
from .const_json_loader import ConstJson, const_json_loader
from .faketime import faketime
from .opening_guide import STAGE_STATES
from .opening_hand_table import hand_section
from .opening_local_reopen import local_reopen_record
from .opening_side_story_reopen import (
    ACTIVITY_ID,
    ACTIVITY_TYPE,
    ACTIVITY_TYPES,
    RERUN_TYPE,
    active_reopen,
    json_field,
    live_reruns,
    rerun_basic,
    side_story_basic,
    unsupported_events,
)
from .stock_base import log_off


_NORMAL_CODE = re.compile(r"^[A-Z]+-\d+$")
_S_CODE = re.compile(r"-S-\d+(-[AB])?$")
_ZERO_AP_CODE = re.compile(r"-(MO|P|SP)-(\d+)$")
ENTRY_REQUIREMENT = "main_01-10"
REWARDS_CONFIG = "data/opening_side_story_rewards.json"
RETRO_STAGE_FIRST_COMPLETES = "opening_retro_stage_first_completes"
REPLICATE_TABLE = RES_EXCEL_DIRPATH + "replicate_table.json"
MOON_ACTIVITY_ID = "act54side"
MOON_NORMAL_ZONE = "act54side_zone1"
MOON_CARD_LOCKED, MOON_CARD_AVAILABLE, MOON_CARD_COLLECTED = range(3)
MOON_SPREAD_LOCKED, MOON_SPREAD_AVAILABLE, MOON_SPREAD_COMPLETE = 0, 2, 3
MOON_REWARD_LOCKED, MOON_REWARD_AVAILABLE, MOON_REWARD_CLAIMED = range(3)


def _check_timestamp(timestamp):
    if timestamp is not None and type(timestamp) is not int:
        raise ValueError("The side-story timestamp must be an integer")


_rerun_zone_cache = (None, {})


def _rerun_zones():
    """zone id -> (table SideStory id, rewardEndTime) for the current table, rebuilt when the table object changes."""
    global _rerun_zone_cache
    activity = const_json_loader[ACTIVITY_TABLE]
    if "zoneToActivity" not in activity:
        return {}
    table, zones = _rerun_zone_cache
    if table is not activity.json_obj:
        zones = {}
        for zone_id, rerun_id in activity["zoneToActivity"]:
            basic = rerun_basic(rerun_id)
            if basic is not None:
                zones[zone_id] = (rerun_id, basic["rewardEndTime"])
        _rerun_zone_cache = (activity.json_obj, zones)
    return zones


def side_story_stage_activity(stage_id, timestamp=None, *, battle_end=None):
    _check_timestamp(timestamp)
    if not isinstance(stage_id, str):
        return None
    activity_id, separator, _ = stage_id.partition("_")
    stages = const_json_loader[STAGE_TABLE]["stages"]
    zone_id = stages[stage_id]["zoneId"] if stage_id in stages else None
    zones = _rerun_zones()
    # A kept record owns its stages by their prefix until another table SideStory owns their zone.
    if separator and activity_id in ACTIVITY_TYPES and zones.get(zone_id, (activity_id,))[0] == activity_id:
        return activity_id
    if zone_id is None or zone_id not in zones:
        return None
    rerun_id, reward_end = zones[zone_id]
    now = int(faketime()) if timestamp is None else timestamp
    if now <= reward_end or (battle_end is not None and now <= battle_end):
        return rerun_id
    if local_reopen_record(rerun_id) is None:
        return None
    window = active_reopen()
    return rerun_id if window is not None and window.activity_id == rerun_id and now <= window.reward_end else None


def side_story_battle_activity(attempt):
    if "openedRetro" in attempt:
        return None
    return side_story_stage_activity(
        attempt.get("stageId"), attempt.get("stageConfigTs"), battle_end=attempt.get("sideStoryBattleEnd"),
    )


CURRENT_ACTIVITY = object()
USE_ACTIVE_REOPEN = object()


def battle_reward_activity(attempt):
    """Activity an attempt's tokens belong to: None for a permanent run, CURRENT_ACTIVITY without a saved source."""
    if "openedRetro" in attempt:
        return None
    return side_story_battle_activity(attempt) if "sideStoryBattleEnd" in attempt else CURRENT_ACTIVITY


def is_side_story_stage(stage_id, timestamp=None):
    return side_story_stage_activity(stage_id, timestamp) is not None


def active_side_story_id():
    """The activity the administrator reopened, else None."""
    window = active_reopen()
    return window.activity_id if window else None


def live_side_stories(timestamp):
    """The reopened activity, if any, then every table SideStory inside its own window."""
    configured = active_side_story_id()
    live = tuple(activity_id for activity_id in live_reruns(timestamp) if activity_id != configured)
    return live if configured is None else (configured, *live)


def side_story_activity_type(activity_id):
    if activity_id in ACTIVITY_TYPES:
        return ACTIVITY_TYPES[activity_id]
    if (row := rerun_basic(activity_id)) is not None:
        return row["type"]


def _activity_basic(activity_id):
    basic = side_story_basic(activity_id)
    return basic if basic is not None else rerun_basic(activity_id)


def side_story_can_enter(player_data):
    stages = player_data["dungeon"]["stages"]
    return (
        ENTRY_REQUIREMENT in stages
        and stages[ENTRY_REQUIREMENT]["state"] >= STAGE_STATES["PASS"]
    )


def _within(timestamp, start, end):
    return (start < 0 or start <= timestamp) and (end < 0 or timestamp <= end)


def side_story_reward_window(activity_id=ACTIVITY_ID, *, reopen=USE_ACTIVE_REOPEN):
    basic = side_story_basic(activity_id)
    window = active_reopen() if reopen is USE_ACTIVE_REOPEN else reopen
    if basic is not None and window is not None and activity_id == window.activity_id:
        return basic["startTime"], window.reward_end
    if (rerun := rerun_basic(activity_id)) is not None:
        return rerun["startTime"], rerun["rewardEndTime"]


def side_story_rewards_open(timestamp, activity_id=ACTIVITY_ID):
    window = side_story_reward_window(activity_id)
    return window is not None and _within(timestamp, *window)


def side_story_shop_id(activity_id=ACTIVITY_ID):
    basic = _activity_basic(activity_id)
    return basic["templateShopId"] if basic is not None else None


def is_side_story_shop(shop_id):
    """True for the exchange shop of any table or recorded SideStory, live or not."""
    return isinstance(shop_id, str) and any(
        side_story_shop_id(activity_id) == shop_id
        for activity_id, row in const_json_loader[ACTIVITY_TABLE]["basicInfo"]
        if json_field(row, "templateShopId") == shop_id
    )


def side_story_token_id(activity_id=ACTIVITY_ID):
    activity = const_json_loader[ACTIVITY_TABLE]
    activity_type = side_story_activity_type(activity_id)
    if activity_type is None:
        return None
    if activity_type == ACTIVITY_TYPE:
        by_type = activity["activity"]
        if ACTIVITY_TYPE in by_type and activity_id in by_type[ACTIVITY_TYPE]:
            return by_type[ACTIVITY_TYPE][activity_id]["tokenItemId"]
        return None
    return next((
        theme["itemId"]
        for _, theme in activity["actThemes"]
        if theme["type"] == "ACTIVITY" and theme["funcId"] == activity_id
    ), None)


def side_story_local_rewards(activity_id=ACTIVITY_ID):
    if REWARDS_CONFIG in const_json_loader:
        config = const_json_loader[REWARDS_CONFIG]
        if activity_id in config:
            return config[activity_id]


def is_side_story_token(stage, item, activity_id=CURRENT_ACTIVITY):
    if activity_id is CURRENT_ACTIVITY:
        activity_id = side_story_stage_activity(stage["stageId"])
    return (
        item["type"] == "ACTIVITY_ITEM"
        and activity_id is not None
        and item["id"] == side_story_token_id(activity_id)
    )


def _code_number(code):
    return int(re.search(r"(\d+)(?:-[AB])?$", code)[1])


def first_clear_tokens():
    return const_json_loader[OPENING_STAGE_DROP_CALIBRATION]["firstClearTokens"]


def activity_token_ids():
    table = const_json_loader[ACTIVITY_TABLE]
    tokens = {}
    for _, group in table["activity"]:
        for activity_id, row in group:
            if isinstance(json_field(row, "tokenItemId"), str):
                tokens[activity_id] = row["tokenItemId"]
    for _, theme in table["actThemes"]:
        if theme["type"] == "ACTIVITY":
            tokens.setdefault(theme["funcId"], theme["itemId"])
    return tokens


def has_complete_token_row(stage, token_id):
    drops = stage["stageDropInfo"]
    return any(
        drop["dropType"] == "COMPLETE" and drop["type"] == "ACTIVITY_ITEM" and drop["id"] == token_id
        for _, drop in (drops["displayDetailRewards"] if drops else None) or ()
    )


_first_clear_cache = ((), {})


def _big_event_ranks():
    """stage id -> rank among the normal stages of each big event, rebuilt when a source table object changes."""
    global _first_clear_cache
    stage_table, activity = const_json_loader[STAGE_TABLE], const_json_loader[ACTIVITY_TABLE]
    stages, zones = stage_table["stages"], activity["zoneToActivity"]
    config = first_clear_tokens()["rule"]["bigEvent"]
    sources = (stage_table.json_obj, activity.json_obj, const_json_loader[OPENING_STAGE_DROP_CALIBRATION].json_obj)
    cached_sources, ranks = _first_clear_cache
    if len(cached_sources) == len(sources) and all(a is b for a, b in zip(cached_sources, sources)):
        return ranks
    tokens = activity_token_ids()
    normal, with_s = defaultdict(list), defaultdict(int)
    for stage_id, stage in stages:
        zone_id = stage["zoneId"]
        if "#f#" in stage_id or zone_id not in zones or not has_complete_token_row(stage, tokens.get(zones[zone_id])):
            continue
        code = stage["code"]
        if _NORMAL_CODE.match(code):
            normal[zones[zone_id]].append((_code_number(code), stage_id))
        elif _S_CODE.search(code):
            with_s[zones[zone_id]] += 1
    ranks = {}
    for activity_id, entries in normal.items():
        if len(entries) >= config["minNormalStages"] and with_s[activity_id] >= config["minSStages"]:
            ranks.update((stage_id, rank) for rank, (_, stage_id) in enumerate(sorted(entries), 1))
    _first_clear_cache = (sources, ranks)
    return ranks


def rule_token_count(stage):
    """First-clear count from the table's rule: raid stage, big-event ladder, zero-AP kinds, then the per-AP map."""
    rule = first_clear_tokens()["rule"]
    if "#f#" in stage["stageId"]:
        return rule["raidPerAp"] * stage["apCost"]
    rank = _big_event_ranks().get(stage["stageId"])
    if rank is not None:
        ladder = rule["bigEvent"]["ladder"]
        return ladder[rank - 1] if rank <= len(ladder) else rule["bigEvent"]["afterLadder"]
    ap_cost = stage["apCost"]
    if ap_cost <= 0:
        zero = rule["zeroAp"]
        match = _ZERO_AP_CODE.search(stage["code"])
        if match is None:
            return zero["other"]
        return zero["MO"] if match[1] == "MO" else zero["pBase"] + zero["pStep"] * int(match[2])
    by_ap = rule["byApCost"]
    return by_ap[str(ap_cost)] if str(ap_cost) in by_ap else rule["perAp"] * ap_cost


def first_clear_token_count(stage):
    """Listed official count for the stage, else the rule's."""
    listed = first_clear_tokens()["stages"]
    return listed[stage["stageId"]]["count"] if stage["stageId"] in listed else rule_token_count(stage)


def side_story_battle_token(stage, drop_type, activity_id=CURRENT_ACTIVITY):
    if stage["zoneId"] in const_json_loader[RETRO_TABLE]["zoneToRetro"]:
        return None
    if activity_id is CURRENT_ACTIVITY:
        activity_id = side_story_stage_activity(stage["stageId"])
    if activity_id is None or not stage["stageDropInfo"]:
        return None
    count = (
        first_clear_token_count(stage) if drop_type == "COMPLETE"
        else stage["apCost"] * hand_section("defaultRules")["repeatTokensPerAp"]
    )
    if count <= 0:
        return None
    for _, drop in stage["stageDropInfo"]["displayDetailRewards"] or ():
        if drop["dropType"] == drop_type and is_side_story_token(stage, drop, activity_id):
            return {"type": drop["type"], "id": drop["id"], "count": count}


def side_story_wallet(player_data, shop_id):
    if "tshop" not in player_data or player_data["tshop"] is None:
        player_data["tshop"] = {}
    shops = player_data["tshop"]
    if shop_id not in shops or shops[shop_id] is None:
        shops[shop_id] = {"coin": 0, "info": [], "progressInfo": {}, "coinUsed": 0, "mainRewardRecv": []}
    return shops[shop_id]


def sync_side_story_coin(player_data, coin, activity_id=ACTIVITY_ID):
    # The activity and mission screens read this field. The shop wallet owns the balance.
    activities = player_data["activity"]
    activity_type = side_story_activity_type(activity_id)
    if activity_type is None:
        return None
    if activity_type not in activities:
        activities[activity_type] = {}
    side_stories = activities[activity_type]
    if activity_id not in side_stories:
        side_stories[activity_id] = {"favorList": [], "news": {}, "campaignCnt": 0} if activity_type == ACTIVITY_TYPE else {}
    state = side_stories[activity_id]
    if "coin" not in state or state["coin"] != coin:
        state["coin"] = coin
    return state


def _refresh_act45side_state(player_data, state, timestamp):
    data = const_json_loader[ACTIVITY_TABLE]["activity"]["TYPE_ACT45SIDE"]["act45side"]
    stages = player_data["dungeon"]["stages"]

    def passed(stage_id):
        return stage_id in stages and stages[stage_id]["state"] >= STAGE_STATES["PASS"]

    if "favorList" not in state:
        state["favorList"] = []
    platform_unlocked = passed(data["constData"]["entryStageId"])
    if "platformUnlock" not in state or (platform_unlocked and not state["platformUnlock"]):
        state["platformUnlock"] = platform_unlocked
    for field, rows, key, unlocked in (
        ("charState", data["charData"], "charId", lambda row: passed(row["unlockStageId"])),
        ("mailState", data["mailData"], "mailId", lambda row: row["sendTime"] <= timestamp),
    ):
        if field not in state:
            state[field] = {}
        for _, row in rows:
            item = row[key]
            if item not in state[field] or (state[field][item] == 0 and unlocked(row)):
                state[field][item] = int(unlocked(row))


def moon_activity_data():
    return const_json_loader[ACTIVITY_TABLE]["activity"][ACTIVITY_TYPES[MOON_ACTIVITY_ID]][MOON_ACTIVITY_ID]


def moon_spread_cards(state, count):
    card_map = state["cardMap"]
    collected = [card_id for card_id, _ in moon_activity_data()["cards"] if card_map[card_id] == MOON_CARD_COLLECTED]
    if len(collected) < count:
        return []
    return [{"id": card_id, "upright": bool(getrandbits(1))} for card_id in sample(collected, count)]


def refresh_moon_activity(player_data, state):
    config = moon_activity_data()
    stages = player_data["dungeon"]["stages"]

    def passed(stage_id):
        return stage_id in stages and stages[stage_id]["state"] >= STAGE_STATES["PASS"]

    for field, default in (("favorList", []), ("cardMap", {}), ("spreads", {}), ("rewardState", MOON_REWARD_LOCKED)):
        if field not in state:
            state[field] = default
    outer_open = passed(config["constData"]["divinationUnlockStageId"])
    if "outerOpen" not in state or (outer_open and not state["outerOpen"]):
        state["outerOpen"] = outer_open

    cards = state["cardMap"]
    for card_id, card in config["cards"]:
        if card_id not in cards:
            cards[card_id] = MOON_CARD_LOCKED
        if cards[card_id] == MOON_CARD_LOCKED and passed(card["unlockStageId"]):
            cards[card_id] = MOON_CARD_AVAILABLE

    spreads = state["spreads"]
    for spread_id, _ in config["spreads"]:
        if spread_id not in spreads:
            spreads[spread_id] = {"state": MOON_SPREAD_LOCKED, "cards": []}
    for spread_id, spread in config["spreads"]:
        record = spreads[spread_id]
        prerequisite = spread["unlockSpreadId"]
        if (
            record["state"] < MOON_SPREAD_AVAILABLE and state["outerOpen"]
            and (not spread["unlockStageId"] or passed(spread["unlockStageId"]))
            and (not prerequisite or spreads[prerequisite]["state"] == MOON_SPREAD_COMPLETE)
        ):
            record["state"] = MOON_SPREAD_AVAILABLE
        count = len(spread["spreadInfoList"])
        if record["state"] == MOON_SPREAD_AVAILABLE and len(record["cards"]) != count:
            if layout := moon_spread_cards(state, count):
                # The native reveal button requires every slot to have a card model.
                record["cards"] = layout
    if state["rewardState"] == MOON_REWARD_LOCKED and all(
        spreads[spread_id]["state"] == MOON_SPREAD_COMPLETE
        for spread_id, spread in config["spreads"] if spread["availTimesDivination"] != -1
    ):
        state["rewardState"] = MOON_REWARD_AVAILABLE


def collect_moon_cards(player_data, battle_times):
    wallet = side_story_wallet(player_data, side_story_shop_id(MOON_ACTIVITY_ID))
    state = sync_side_story_coin(player_data, wallet["coin"], MOON_ACTIVITY_ID)
    refresh_moon_activity(player_data, state)
    cards = state["cardMap"]
    available = [card_id for card_id, status in cards if status == MOON_CARD_AVAILABLE]
    for card_id in sample(available, min(battle_times, len(available))):
        cards[card_id] = MOON_CARD_COLLECTED


def grant_side_story_token(player_data, item_id, count, activity_id=CURRENT_ACTIVITY):
    if count <= 0 or activity_id is None:
        return False
    candidates = (
        (*ACTIVITY_TYPES, *live_side_stories(int(faketime())))
        if activity_id is CURRENT_ACTIVITY else (activity_id,)
    )
    for activity_id in candidates:
        if item_id == side_story_token_id(activity_id) and (shop_id := side_story_shop_id(activity_id)):
            wallet = side_story_wallet(player_data, shop_id)
            wallet["coin"] += count
            sync_side_story_coin(player_data, wallet["coin"], activity_id)
            return True
    return False


def _stage_windows(stage, activity_id):
    stage_table = const_json_loader[STAGE_TABLE]
    zone_table = const_json_loader[ZONE_TABLE]
    activity_table = const_json_loader[ACTIVITY_TABLE]
    if (
        stage["stageType"] != "ACTIVITY"
        or "stageValidInfo" not in stage_table
        or "zoneValidInfo" not in zone_table
        or "zoneToActivity" not in activity_table
    ):
        return None
    stages = stage_table["stageValidInfo"]
    zones = zone_table["zoneValidInfo"]
    locations = activity_table["zoneToActivity"]
    stage_id, zone_id = stage["stageId"], stage["zoneId"]
    if (
        stage_id in stages and zone_id in zones
        and zone_id in locations and locations[zone_id] == activity_id
    ):
        windows = stages[stage_id], zones[zone_id]
        if all(window is not None and "startTs" in window and "endTs" in window for window in windows):
            return windows


def current_side_story_battle_end(activity_id):
    basic = side_story_basic(activity_id)
    window = active_reopen()
    if basic is not None and window is not None and activity_id == window.activity_id:
        return window.battle_end
    if (rerun := rerun_basic(activity_id)) is not None:
        return rerun["endTime"]


def side_story_stage_is_open(stage, timestamp, *, battle_end=None):
    activity_id = side_story_stage_activity(stage["stageId"], timestamp, battle_end=battle_end)
    basic = _activity_basic(activity_id)
    if basic is None:
        return False
    original_end = basic["endTime"]
    end = current_side_story_battle_end(activity_id) if battle_end is None else battle_end
    if end is None or not _within(timestamp, basic["startTime"], end):
        return False
    windows = _stage_windows(stage, activity_id)
    return windows is not None and all(
        _within(timestamp, window["startTs"], end if window["endTs"] == original_end else window["endTs"])
        for window in windows
    )


def refresh_side_story_entry(player_data, timestamp):
    from .opening_hunting import HUNTING_ACTIVITIES, hunting_state
    from .opening_terra_meal import TERRA_MEAL_ID, terra_meal_handbook

    if not side_story_can_enter(player_data):
        return
    for live_id in live_side_stories(timestamp):
        _refresh_side_story_archive(player_data, timestamp, live_id)
    activity_id = active_side_story_id()
    if activity_id is not None and side_story_rewards_open(timestamp, activity_id):
        shop_id = side_story_shop_id(activity_id)
        coin = side_story_wallet(player_data, shop_id)["coin"] if shop_id else 0
        state = sync_side_story_coin(player_data, coin, activity_id)
        if activity_id in HUNTING_ACTIVITIES:
            hunting_state(player_data, activity_id, timestamp)
        elif activity_id == "act45side":
            _refresh_act45side_state(player_data, state, timestamp)
        elif activity_id == MOON_ACTIVITY_ID:
            refresh_moon_activity(player_data, state)
        elif activity_id == TERRA_MEAL_ID:
            if "favorList" not in state:
                state["favorList"] = side_story_local_rewards(activity_id)["favorOperators"].copy()
            terra_meal_handbook(player_data)
    for rerun_id in live_reruns(timestamp):
        if rerun_id in HUNTING_ACTIVITIES:
            hunting_state(player_data, rerun_id, timestamp)
            continue
        shop_id = side_story_shop_id(rerun_id)
        sync_side_story_coin(player_data, side_story_wallet(player_data, shop_id)["coin"] if shop_id else 0, rerun_id)


def _refresh_side_story_archive(player_data, timestamp, activity_id):
    review = const_json_loader[STORY_REVIEW_TABLE]
    if activity_id not in review:
        return
    group = review[activity_id]
    starts = group["startShowTime"]
    if not _within(timestamp, starts, group["endShowTime"]):
        return
    groups = player_data["storyreview"]["groups"]
    if activity_id not in groups:
        groups[activity_id] = {"rts": -1, "stories": [], "trailRewards": []}
    player_group = groups[activity_id]
    stories = player_group["stories"].copy()
    by_id = {story["id"]: story for story in stories}
    flags = player_data["status"]["flags"]
    changed = False
    for _, story in group["infoUnlockDatas"]:
        if story["unLockType"] != "BY_START_TIME" or not story["storyCanShow"]:
            continue
        story_id = story["storyId"]
        stored = by_id.get(story_id)
        if stored is None:
            story_text = story["storyTxt"]
            read_count = int(story_text in flags and bool(flags[story_text]))
            stories.append({"id": story_id, "uts": starts, "rc": read_count})
            changed = True
        elif stored["uts"] <= 0:
            stored["uts"] = starts
            changed = True
    if changed:
        player_group["stories"] = stories


def side_story_missing_stages():
    activities = const_json_loader[ACTIVITY_TABLE]
    stages = const_json_loader[STAGE_TABLE]["stages"]
    items = []
    for activity_id in live_side_stories(int(faketime())):
        stage_ids = {stage_id for stage_id, _ in stages if side_story_stage_activity(stage_id) == activity_id}
        for _, mission in activities["missionData"]:
            param = json_field(mission, "param")
            if (
                mission["missionGroup"] == activity_id and mission["template"] in {"CompleteAnyStage", "CompleteStageAct"}
                and param is not None and len(param) > 1 and isinstance(param[1], str)
            ):
                stage_ids.update(param[1].split("^"))
        for stage_id in sorted(stage_ids):
            if stage_id not in stages:
                reason = "当前 stage_table 没有此活动关卡。"
            elif _stage_windows(stages[stage_id], activity_id) is None:
                reason = "当前活动关卡缺少所属区域或开放时间。"
            else:
                continue
            item_id = f"activity-stage:{stage_id}"
            log_off(item_id, reason)
            items.append({"id": item_id, "state": "off", "reason": reason})
    return items


def unsupported_event_items():
    rows = const_json_loader[ACTIVITY_TABLE]["basicInfo"]
    return [
        {
            "id": f"activity-unsupported:{activity_id}", "state": "off",
            "reason": f"当前活动「{rows[activity_id]['name']}」（{rows[activity_id]['type']}）的关卡缺少本地代码或表数据，保持关闭。",
        }
        for activity_id in unsupported_events(int(faketime()))
    ]


def replicate_rows(activity_id):
    basic = rerun_basic(activity_id)
    if json_field(basic, "isReplicate") is not True or not side_story_rewards_open(int(faketime()), activity_id):
        return {}
    off_id, off_reason = f"activity-rep-coin:{activity_id}", "当前活动缺少情报凭证转换数据。"
    table = const_json_loader[REPLICATE_TABLE] if REPLICATE_TABLE in const_json_loader else {}
    listed = json_field(table[activity_id] if activity_id in table else None, "replicateList")
    if not isinstance(listed, ConstJson) or listed.is_dict:
        log_off(off_id, off_reason)
        return {}
    furniture = const_json_loader[BUILDING_DATA]["customData"]["furnitures"]
    rows = {}
    for _, row in listed:
        item, token = json_field(row, "item"), json_field(row, "replicateTokenItem")
        count, pays = json_field(item, "count"), json_field(token, "count")
        if (
            json_field(item, "type") == "FURN" and json_field(item, "id") in furniture
            and type(count) is int and count >= 1
            and json_field(token, "type") == "REP_COIN" and json_field(token, "id") == "REP_COIN"
            and type(pays) is int and pays >= 1
        ):
            rows[item["id"]] = {"count": count, "repCoin": pays}
        else:
            log_off(off_id, off_reason)
    return rows


def replicate_reward(player_data, activity_id, reward):
    """The grants for a reward: the furniture that fits plus REP_COIN for the overflow; `[reward]` when none converts."""
    from .opening_building import opening_furniture_room

    if reward["type"] != "FURN":
        return [reward]
    rows = replicate_rows(activity_id)
    row = rows[reward["id"]] if reward["id"] in rows else None
    if row is None:
        return [reward]
    room = opening_furniture_room(player_data["building"]["furniture"], reward["id"])
    if room is None or room >= reward["count"]:
        return [reward]
    overflow = reward["count"] - room
    pays, remainder = divmod(row["repCoin"] * overflow, row["count"])
    if remainder:
        log_off(f"activity-rep-coin:{activity_id}", "当前活动情报凭证转换数据不能整除。")
    grants = [{**reward, "count": room}] if room else []
    if pays:
        grants.append({"type": "REP_COIN", "id": "REP_COIN", "count": pays})
    return grants
