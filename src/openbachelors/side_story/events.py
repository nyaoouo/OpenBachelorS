import logging
import re
from collections import defaultdict
from copy import deepcopy

from ..const.filepath import (
    ACTIVITY_TABLE,
    BUILDING_DATA,
    OPENING_STAGE_DROP_CALIBRATION,
    RES_EXCEL_DIRPATH,
    RETRO_TABLE,
    SKIN_TABLE,
    STAGE_TABLE,
    STORY_REVIEW_TABLE,
    ZONE_TABLE,
)
from ..util.const_json_loader import ConstJson, const_json_loader
from ..util.faketime import faketime
from ..user.guide import STAGE_STATES
from ..quest.hand_table import hand_section
from .local_reopen import local_reopen_ids, local_reopen_record
from .records import RECORDS
from .reopen import (
    ACTIVITY_ID,
    ACTIVITY_TYPE,
    ACTIVITY_TYPES,
    MINI_STORY_TYPE,
    RERUN_TYPE,
    current_events,
    json_field,
    live_reruns,
    mainline_event_stages,
    official_row,
    reopen_successor,
    rerun_basic,
    side_story_basic,
    stage_ends_with_event,
    unsupported_events,
)
from ..resource.stock_base import log_off, log_unsupported


_NORMAL_CODE = re.compile(r"^[A-Z]+-\d+$")
_S_CODE = re.compile(r"-S-\d+(-[AB])?$")
_ZERO_AP_CODE = re.compile(r"-(MO|P|SP)-(\d+)$")
ENTRY_REQUIREMENT = "main_01-10"
RETRO_STAGE_FIRST_COMPLETES = "opening_retro_stage_first_completes"
REPLICATE_TABLE = RES_EXCEL_DIRPATH + "replicate_table.json"
MISSING_REPLICATE = "当前活动缺少情报凭证转换数据。"
BROKEN_STATE = "活动数据刷新失败，原记录已保留，请查看服务器日志。"
logger = logging.getLogger(__name__)
_reported_failures = set()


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
        if (buttons := mainline_event_stages(activity_id)) and stage_id not in buttons:
            return None
        return activity_id
    if zone_id is None:
        return None
    if zone_id not in zones:
        # Some original stage ids use a different prefix from the owning activity.
        owner = json_field(json_field(const_json_loader[ACTIVITY_TABLE], "zoneToActivity"), zone_id)
        return owner if owner in ACTIVITY_TYPES else None
    rerun_id, reward_end = zones[zone_id]
    now = int(faketime()) if timestamp is None else timestamp
    if now <= reward_end or (battle_end is not None and now <= battle_end):
        return rerun_id
    if local_reopen_record(rerun_id) is None:
        return None
    window = current_events().open.get(rerun_id)
    return rerun_id if window is not None and now <= window.reward_end else None


def side_story_battle_activity(attempt):
    if "openedRetro" in attempt:
        return None
    if "sideStoryActivityId" in attempt:
        return attempt["sideStoryActivityId"]
    if "sideStoryBattleEnd" in attempt:
        # Older reservations only kept the authorized window.
        original = attempt["stageId"].partition("_")[0]
        if successor := reopen_successor(original):
            rerun = const_json_loader[ACTIVITY_TABLE]["basicInfo"][successor]
            if attempt["stageConfigTs"] < rerun["startTime"] or attempt["sideStoryBattleEnd"] != rerun["endTime"]:
                return original
    return side_story_stage_activity(
        attempt.get("stageId"), attempt.get("stageConfigTs"), battle_end=attempt.get("sideStoryBattleEnd"),
    )


def transferred_battle(attempt):
    """The successor's zone windows cannot decide eligibility for an already authorized battle."""
    return "sideStoryBattleEnd" in attempt and reopen_successor(side_story_battle_activity(attempt)) is not None


CURRENT_ACTIVITY = object()
USE_ACTIVE_REOPEN = object()


def battle_reward_activity(attempt):
    """Activity an attempt's tokens belong to: None for a permanent run, CURRENT_ACTIVITY without a saved source."""
    if "openedRetro" in attempt:
        return None
    return side_story_battle_activity(attempt) if "sideStoryBattleEnd" in attempt else CURRENT_ACTIVITY


def is_side_story_stage(stage_id, timestamp=None):
    return side_story_stage_activity(stage_id, timestamp) is not None


def open_side_story_ids():
    """The open events that have stages."""
    return tuple(key for key in current_events().open if local_reopen_record(key).kind != "page")


def live_side_stories(timestamp):
    """The open events, then every other event inside its own official window."""
    return tuple(dict.fromkeys((*open_side_story_ids(), *live_reruns(timestamp))))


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
    window = current_events().open.get(activity_id) if reopen is USE_ACTIVE_REOPEN else reopen
    if basic is not None and window is not None and activity_id == window.activity_id:
        return basic["startTime"], window.reward_end
    if (row := official_row(activity_id)) is not None:
        return row["startTime"], row["rewardEndTime"]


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
    if mainline_event_stages(activity_id):
        return activity["activity"][activity_type][activity_id]["tokenItem"]["id"]
    if activity_type in (ACTIVITY_TYPE, MINI_STORY_TYPE):
        by_type = activity["activity"]
        if activity_type in by_type and activity_id in by_type[activity_type]:
            return by_type[activity_type][activity_id]["tokenItemId"]
        return None
    return next((
        theme["itemId"]
        for _, theme in activity["actThemes"]
        if theme["type"] == "ACTIVITY" and theme["funcId"] == activity_id
    ), None)


def side_story_local_rewards(activity_id=ACTIVITY_ID):
    record = RECORDS.get(activity_id)
    if record is not None and record.favor_operators is not None:
        return ConstJson({"favorOperators": list(record.favor_operators)})


def side_story_shelves():
    """activity id -> exchange shop shelf, for every record that has one."""
    return ConstJson({record.id: record.shop.json_obj for record in RECORDS if record.shop is not None})


def is_side_story_token(stage, item, activity_id=CURRENT_ACTIVITY):
    if item["type"] != "ACTIVITY_ITEM":
        return False
    if activity_id is CURRENT_ACTIVITY:
        activity_id = side_story_stage_activity(stage["stageId"])
    if activity_id is None:
        return False
    if item["id"] == side_story_token_id(activity_id):
        return True
    successor = reopen_successor(activity_id)
    return successor is not None and item["id"] == side_story_token_id(successor)


def _code_number(code):
    return int(re.search(r"(\d+)(?:-[AB])?$", code)[1])


def first_clear_tokens():
    return const_json_loader[OPENING_STAGE_DROP_CALIBRATION]["firstClearTokens"]


def activity_token_ids():
    table = const_json_loader[ACTIVITY_TABLE]
    tokens = {key: side_story_token_id(key) for key in ACTIVITY_TYPES if mainline_event_stages(key)}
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
        drop["dropType"] in ("COMPLETE", "ONCE") and drop["type"] == "ACTIVITY_ITEM" and drop["id"] == token_id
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


def _is_mini_story_stage(stage):
    activity = const_json_loader[ACTIVITY_TABLE]
    zones, zone_id = activity["zoneToActivity"], stage["zoneId"]
    return zone_id in zones and activity["basicInfo"][zones[zone_id]]["type"] == MINI_STORY_TYPE


def rule_token_count(stage):
    """First-clear count from the table's rule: mini story, raid stage, big-event ladder, zero-AP kinds, then the per-AP map."""
    rule = first_clear_tokens()["rule"]
    if _is_mini_story_stage(stage):
        by_ap, ap_cost = rule["miniStory"]["byApCost"], str(stage["apCost"])
        return by_ap[ap_cost] if ap_cost in by_ap else 0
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
    if drop_type in ("COMPLETE", "ONCE"):
        count = first_clear_token_count(stage)
    else:
        record = RECORDS.get(activity_id)
        rate = record.repeat_tokens_per_ap if record else None
        count = stage["apCost"] * (rate if rate is not None else hand_section("defaultRules")["repeatTokensPerAp"])
    if count <= 0:
        return None
    for _, drop in stage["stageDropInfo"]["displayDetailRewards"] or ():
        if drop["dropType"] == drop_type and is_side_story_token(stage, drop, activity_id):
            return {"type": drop["type"], "id": side_story_token_id(activity_id), "count": count}


def side_story_wallet(player_data, shop_id):
    if "tshop" not in player_data or player_data["tshop"] is None:
        player_data["tshop"] = {}
    shops = player_data["tshop"]
    if shop_id not in shops or shops[shop_id] is None:
        shops[shop_id] = {"coin": 0, "info": [], "progressInfo": {}, "coinUsed": 0, "mainRewardRecv": []}
    return shops[shop_id]


def sync_side_story_wallet(player_data, activity_id):
    shop = side_story_shop_id(activity_id)
    coin = side_story_wallet(player_data, shop)["coin"] if shop else 0
    return sync_side_story_coin(player_data, coin, activity_id)


def sync_side_story_coin(player_data, coin, activity_id=ACTIVITY_ID):
    # The activity and mission screens read this field. The shop wallet owns the balance.
    from ..activities import SIDE_STORIES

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
    play = SIDE_STORIES.get(activity_id)
    field = play.coin_field if play is not None else "coin"
    if field is not None and (field not in state or state[field] != coin):
        state[field] = coin
    return state


def record_side_story_campaign(player_data, attempt, kills):
    """Keep the most kills in the event's annihilation stage, which its map shows."""
    activity_id = None if attempt["practice"] else side_story_battle_activity(attempt)
    activity_type = side_story_activity_type(activity_id) if activity_id is not None else None
    if activity_type is None or activity_type not in const_json_loader[ACTIVITY_TABLE]["activity"]:
        return
    config = const_json_loader[ACTIVITY_TABLE]["activity"][activity_type][activity_id]
    if "constData" not in config or "campaignStageId" not in config["constData"]:
        return
    if attempt["stageId"] == config["constData"]["campaignStageId"] and type(kills) is int:
        # The map hides the kill count until the stage reaches PLAYED, even after a loss.
        stage = player_data["dungeon"]["stages"][attempt["stageId"]]
        if stage["state"] == 0:
            stage["state"] = 1
        state = player_data["activity"][activity_type][activity_id]
        state["campaignCnt"] = max(state["campaignCnt"], kills) if "campaignCnt" in state else kills


def grant_side_story_token(player_data, item_id, count, activity_id=CURRENT_ACTIVITY):
    from ..activities import SIDE_STORIES

    if count <= 0 or activity_id is None:
        return False
    candidates = (
        (*ACTIVITY_TYPES, *live_side_stories(int(faketime())))
        if activity_id is CURRENT_ACTIVITY else (activity_id,)
    )
    for activity_id in candidates:
        if item_id != side_story_token_id(activity_id):
            continue
        play = SIDE_STORIES.get(activity_id)
        if play is not None and play.grant_token is not None:
            play.grant_token(player_data, activity_id, count)
            return True
        if shop_id := side_story_shop_id(activity_id):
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
    if stage_id in mainline_event_stages(activity_id):
        if stage_id in stages and stages[stage_id] is not None:
            return stages[stage_id], {"startTs": -1, "endTs": -1}
        return None
    if (
        stage_id in stages and zone_id in zones
        and zone_id in locations and locations[zone_id] == activity_id
    ):
        windows = stages[stage_id], zones[zone_id]
        if all(window is not None and "startTs" in window and "endTs" in window for window in windows):
            return windows


def current_side_story_battle_end(activity_id):
    basic = side_story_basic(activity_id)
    window = current_events().open.get(activity_id)
    if basic is not None and window is not None:
        return window.battle_end
    if (row := official_row(activity_id)) is not None:
        return row["endTime"]


def outside_drop_events(timestamp):
    """The events that pay outside their own stages for a battle begun at `timestamp`; listed events never do."""
    events = current_events()
    chosen = (
        key for key, window in events.open.items()
        if key not in events.listed and side_story_basic(key)["startTime"] <= timestamp <= window.battle_end
    )
    official = (key for key in live_reruns(timestamp) if timestamp <= official_row(key)["endTime"])
    return tuple(dict.fromkeys((*chosen, *official)))


def mainline_event(attempt):
    """A chapter event giving bonuses outside its own stages during the battle window."""
    if "mainlineEventId" in attempt:
        return attempt["mainlineEventId"]
    if "openedRetro" in attempt:
        return None
    events = outside_drop_events(attempt.get("stageConfigTs", 0))
    key = next((key for key in events if mainline_event_stages(key)), None)
    if key is None:
        return None
    stage = const_json_loader[STAGE_TABLE]["stages"][attempt["stageId"]]
    if stage["stageType"] not in ("CAMPAIGN", "ACTIVITY"):
        return key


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
    if windows is None:
        return False
    level, zone = windows
    return (
        _within(timestamp, level["startTs"], end if stage_ends_with_event(level["endTs"], original_end) else level["endTs"])
        and _within(timestamp, zone["startTs"], end if zone["endTs"] >= original_end else zone["endTs"])
    )


def _refresh_side_story_state(player_data, activity_id, timestamp):
    from ..activities import SIDE_STORIES

    # Several plays expect the node, so it is written before them.
    shop_id = side_story_shop_id(activity_id)
    coin = side_story_wallet(player_data, shop_id)["coin"] if shop_id else 0
    sync_side_story_coin(player_data, coin, activity_id)
    if (play := SIDE_STORIES.get(activity_id)) is not None:
        play.refresh(player_data, activity_id, timestamp)

    # Some activities grant extra trust without exposing a favor list on the client.
    record = RECORDS.get(activity_id)
    if record is not None and record.favor_operators:
        state = player_data["activity"][side_story_activity_type(activity_id)][activity_id]
        if "favorList" in state and not len(state["favorList"]):
            state["favorList"] = list(record.favor_operators)


def failed_events(player_data):
    """The events whose refresh failed in this request."""
    return getattr(player_data, "failed_events", frozenset())


def _pending_nodes(player_data, activity_type):
    """The unsaved changes and deletions among the nodes of one activity type."""
    delta = player_data.delta_json
    for part in (delta.modified_dict, delta.deleted_dict):
        nodes = part.get("activity", {}).get(activity_type)
        yield nodes if isinstance(nodes, dict) else {}


def refresh_side_story_entry(player_data, timestamp):
    """Bring the open and running events up to date; one that fails keeps its saved node and does not stop the rest."""
    if not side_story_can_enter(player_data):
        return
    opened = open_side_story_ids()
    reruns = live_reruns(timestamp)
    for activity_id in dict.fromkeys((*opened, *reruns)):
        activity_type = side_story_activity_type(activity_id)
        before = [(activity_id in nodes, deepcopy(nodes.get(activity_id)))
                  for nodes in _pending_nodes(player_data, activity_type)]
        try:
            _refresh_side_story_archive(player_data, timestamp, activity_id)
            if activity_id in reruns or side_story_rewards_open(timestamp, activity_id):
                _refresh_side_story_state(player_data, activity_id, timestamp)
        except Exception as error:
            for nodes, (present, node) in zip(_pending_nodes(player_data, activity_type), before):
                if present:
                    nodes[activity_id] = node
                else:
                    nodes.pop(activity_id, None)
            player_data.failed_events = failed_events(player_data) | {activity_id}
            if (failure := (activity_id, repr(error))) not in _reported_failures:
                _reported_failures.add(failure)
                logger.exception("Could not refresh the state of event %s", activity_id)
            log_unsupported(f"activity-state:{activity_id}", BROKEN_STATE)


def leave_out_unplayable(player_data, user, timestamp):
    """Take out of a login reply the dated events that are not open and those that failed; the save keeps them."""
    events = current_events()
    asleep = set(events.dated()) - set(events.open) - set(live_reruns(timestamp))
    hidden = asleep | failed_events(player_data)
    pages = {record.check_in for key in asleep if (record := RECORDS.get(key)) and record.check_in}
    if not hidden:
        return
    for nodes in user["activity"].values():
        for key in (hidden | pages) & nodes.keys():
            del nodes[key]
    missions = user["mission"]["missions"].get("ACTIVITY", {})
    for key in asleep | pages:
        for mission_id in activity_missions(key):
            missions.pop(mission_id, None)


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


def _old_token_stages(activity_id, stage_ids, stages):
    token = side_story_token_id(activity_id)
    for stage_id in stage_ids:
        original = stage_id.partition("_")[0]
        if reopen_successor(original) != activity_id:
            continue
        old = side_story_token_id(original)
        drops = stages[stage_id]["stageDropInfo"]
        if old and old != token and drops and any(
            row["type"] == "ACTIVITY_ITEM" and row["id"] == old
            for _, row in drops["displayDetailRewards"] or ()
        ):
            yield stage_id


_mission_cache = (None, {})


def activity_missions(activity_id):
    """mission id -> row of one event's missions, grouped once per table object."""
    global _mission_cache
    table = const_json_loader[ACTIVITY_TABLE]
    source, groups = _mission_cache
    if source is not table.json_obj:
        groups = defaultdict(dict)
        for _, rule in table["missionData"]:
            groups[rule["missionGroup"]][rule["id"]] = rule
        _mission_cache = (table.json_obj, groups)
    return groups.get(activity_id, {})


def side_story_missing_stages():
    stages = const_json_loader[STAGE_TABLE]["stages"]
    items = []
    owned = defaultdict(set)
    for stage_id, _ in stages:
        owned[side_story_stage_activity(stage_id)].add(stage_id)
    for activity_id in live_side_stories(int(faketime())):
        stage_ids = set(owned.get(activity_id, ()))
        if stale := sorted(_old_token_stages(activity_id, stage_ids, stages)):
            reason = f"复刻关卡掉落仍指向原活动代币，请核对关卡表：{'、'.join(stale)}。"
            items.append({"id": f"activity-rep-token:{activity_id}", "state": "off", "reason": reason})
        for mission in activity_missions(activity_id).values():
            param = json_field(mission, "param")
            if (
                mission["template"] in {"CompleteAnyStage", "CompleteStageAct"}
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
    timestamp = int(faketime())
    items = [
        {
            "id": f"activity-unsupported:{activity_id}", "state": "off",
            "reason": f"当前活动「{rows[activity_id]['name']}」（{rows[activity_id]['type']}）的关卡缺少本地代码或表数据，保持关闭。",
        }
        for activity_id in unsupported_events(timestamp)
    ]
    reruns = set(local_reopen_ids(kind="rerun"))
    reruns.update(key for key in live_reruns(timestamp) if json_field(rows[key], "isReplicate"))
    for activity_id in sorted(reruns):
        if not replicate_rows(activity_id):
            items.append({"id": f"activity-rep-coin:{activity_id}", "state": "off", "reason": MISSING_REPLICATE})
    return items


def replicate_rows(activity_id):
    """Conversion limits and per-copy rates for the rerun selected by the reward source."""
    table = const_json_loader[REPLICATE_TABLE] if REPLICATE_TABLE in const_json_loader else {}
    listed = json_field(table[activity_id] if activity_id in table else None, "replicateList")
    if not isinstance(listed, ConstJson) or listed.is_dict:
        return {}
    furniture = const_json_loader[BUILDING_DATA]["customData"]["furnitures"]
    rows = {}
    for _, row in listed:
        item, token = json_field(row, "item"), json_field(row, "replicateTokenItem")
        kind, item_id = json_field(item, "type"), json_field(item, "id")
        count, pays = json_field(item, "count"), json_field(token, "count")
        if (
            (kind == "FURN" and item_id in furniture
             or kind == "CHAR_SKIN" and item_id in const_json_loader[SKIN_TABLE]["charSkins"])
            and type(count) is int and count >= 1
            and json_field(token, "type") == "REP_COIN" and json_field(token, "id") == "REP_COIN"
            and type(pays) is int and pays >= 1
        ):
            rows[item_id] = {"type": kind, "count": count, "repCoin": pays}
        else:
            log_off(f"activity-rep-coin:{activity_id}", MISSING_REPLICATE)
    return rows


def replicate_reward(player_data, activity_id, reward):
    """Keep copies up to the rerun limit and replace each excess copy at the listed rate."""
    from ..user.skin_reward import player_owns_skin

    if reward["type"] not in ("FURN", "CHAR_SKIN", "NONE"):
        return [reward]
    item_id = reward["id"]
    row = replicate_rows(activity_id).get(item_id)
    if row is None:
        return [reward]
    # Early missions can label a listed piece of furniture as NONE.
    if reward["type"] == "NONE":
        reward = {**reward.copy(), "type": row["type"]}
    if row["type"] == "CHAR_SKIN":
        owned = int(player_owns_skin(player_data, item_id))
    else:
        furniture = player_data["building"]["furniture"]
        owned = furniture[item_id]["count"] if item_id in furniture else 0
    room = max(0, row["count"] - owned)
    if room >= reward["count"]:
        return [reward]
    pays = row["repCoin"] * (reward["count"] - room)
    grants = [{**reward.copy(), "count": room}] if room else []
    grants.append({"type": "REP_COIN", "id": "REP_COIN", "count": pays})
    return grants
