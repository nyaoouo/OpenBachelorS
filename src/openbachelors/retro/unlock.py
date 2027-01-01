from functools import cache

from ..const.filepath import RETRO_TABLE, ZONE_TABLE
from ..util.const_json_loader import const_json_loader
from ..util.faketime import faketime
from ..user.guide import STAGE_STATES
from ..mission.missions import ITEM_TABLE, mission_day
from ..side_story.events import side_story_stage_activity


RETRO_UNLOCK_STAGE = "main_01-10"
RETRO_COIN_WEEK = "opening_retro_coin_week"
MAINLINE_RETRO_TYPE = "TYPE_MAINSS"
CHALLENGE_DIFFICULTIES = ("FOUR_STAR", "SIX_STAR")


def retro_activity(retro_id):
    acts = const_json_loader[RETRO_TABLE]["retroActList"]
    if retro_id in acts:
        return acts[retro_id]


def retro_trail(retro_id):
    act = retro_activity(retro_id)
    trails = const_json_loader[RETRO_TABLE]["retroTrailList"]
    if act is not None and act["haveTrail"] and retro_id in trails:
        return trails[retro_id]


def retro_reward_supported(retro_id, reward):
    if retro_trail(retro_id) is None:
        return False
    item = reward["rewardItem"]
    kind, item_id = item["type"], item["id"]
    if kind in ("CHAR", "CHAR_SKIN", "FURN", "PLAYER_AVATAR", "UNI_COLLECTION"):
        return True
    items = const_json_loader[ITEM_TABLE]
    if kind == "VOUCHER_FULL_POTENTIAL":
        return any(voucher["itemId"] == item_id for _, voucher in items["fullPotentialCharacters"])
    if kind == "ACTIVITY_POTENTIAL":
        return item_id in items["activityPotentialCharacters"]
    return False


def retro_available(player_data, stage_id=RETRO_UNLOCK_STAGE):
    stages = player_data["dungeon"]["stages"]
    return stage_id in stages and stages[stage_id]["state"] >= STAGE_STATES["PASS"]


def retro_opened(player_data, retro_id, timestamp=None):
    blocks = player_data["retro"]["block"]
    if retro_id not in blocks:
        return False
    block = blocks[retro_id]
    act = retro_activity(retro_id)
    now = int(faketime()) if timestamp is None else timestamp
    return act is not None and act["startTime"] <= now and not block["locked"] and block["open"]


def refresh_opening_retro_coins(player_data, timestamp):
    data = const_json_loader[RETRO_TABLE]
    retro = player_data["retro"]
    trail = retro["trail"]
    for retro_id, _ in retro["block"]:
        if (
            retro_id not in trail
            and retro_opened(player_data, retro_id, timestamp)
            and retro_trail(retro_id) is not None
        ):
            trail[retro_id] = {}

    day = mission_day(timestamp)
    week = day - (day + 3) % 7
    extra = player_data.extra_save.save_obj
    if extra.get(RETRO_COIN_WEEK, -1) < week and retro_available(player_data):
        level = player_data["status"]["level"]
        limit = max(count for min_level, count in data["retroCoinMaxOfLevels"] if level >= int(min_level))
        if retro["coin"] < limit:
            retro["coin"] = min(limit, retro["coin"] + data["retroCoinPerWeek"])
            extra[RETRO_COIN_WEEK] = week
    # The client shows 1 as "not yet taken" and 0 as "taken".
    retro["supplement"] = int(extra.get(RETRO_COIN_WEEK) != week)


def unlock_opening_retro(player_data, retro_id, timestamp):
    act = retro_activity(retro_id)
    if act is None or timestamp < act["startTime"] or not retro_available(player_data):
        return False
    if act["customActType"] == MAINLINE_RETRO_TYPE:
        return False
    if retro_opened(player_data, retro_id, timestamp):
        return True
    table = const_json_loader[RETRO_TABLE]
    retro = player_data["retro"]
    cost = table["retroUnlockCost"]
    if retro["coin"] < cost:
        return False
    retro["coin"] -= cost
    _open_retro_block(player_data, retro_id)
    return True


def _open_retro_block(player_data, retro_id):
    retro = player_data["retro"]
    retro["block"][retro_id] = {"locked": 0, "open": 1}
    if retro_id not in retro["trail"] and retro_trail(retro_id) is not None:
        retro["trail"][retro_id] = {}


def open_played_retros(player_data, timestamp):
    """Open without a coin every permanent event of which a stage was played while the event ran."""
    if not retro_available(player_data):
        return
    table = const_json_loader[RETRO_TABLE]
    records = player_data["dungeon"]["stages"]
    for stage_id, stage in table["stageList"]:
        # A locked block already holds empty records of its entry stages.
        if stage_id not in records or not (records[stage_id]["startTimes"] or records[stage_id]["state"]):
            continue
        retro_id = table["zoneToRetro"][stage["zoneId"]]
        act = table["retroActList"][retro_id]
        if (
            act["customActType"] != MAINLINE_RETRO_TYPE and act["startTime"] <= timestamp
            and not retro_opened(player_data, retro_id, timestamp)
            and side_story_stage_activity(stage_id, timestamp) is None
        ):
            _open_retro_block(player_data, retro_id)


def unlock_mainline_retro_blocks(player_data):
    zones = const_json_loader[ZONE_TABLE]
    mainline = zones["mainlineAdditionInfo"]
    retro = const_json_loader[RETRO_TABLE]
    now = int(faketime())
    for zone_id, zone in mainline:
        retro_zone = zones["zones"][zone_id]["bindMainlineRetroZoneId"]
        predecessor = zone["preposedZoneId"]
        if not retro_zone or not predecessor or retro_zone not in retro["zoneToRetro"]:
            continue
        retro_id = retro["zoneToRetro"][retro_zone]
        act = retro["retroActList"][retro_id]
        if (
            act["customActType"] == MAINLINE_RETRO_TYPE
            and act["startTime"] <= now
            and retro_available(player_data, mainline[predecessor]["endStageId"])
            and not retro_opened(player_data, retro_id, now)
        ):
            _open_retro_block(player_data, retro_id)


def _is_battle_stage(stage):
    return stage["code"] != "IS-QT"


def _retro_zone_stages(zone_ids):
    stages = const_json_loader[RETRO_TABLE]["stageList"]
    return {
        stage_id: stage for stage_id, stage in stages
        if stage["zoneId"] in zone_ids and _is_battle_stage(stage)
    }


@cache
def retro_first_areas():
    retro = const_json_loader[RETRO_TABLE]
    zones = const_json_loader[ZONE_TABLE]["zones"]
    activities = retro["retroActList"]
    first_zones = {
        zone_id: retro_id
        for zone_id, retro_id in retro["zoneToRetro"]
        if zone_id in zones and zones[zone_id]["zoneIndex"] == 0
        and zones[zone_id]["type"] in ("SIDESTORY", "BRANCHLINE")
        and activities[retro_id]["customActType"] != MAINLINE_RETRO_TYPE
    }
    areas = {}
    for _, stage in retro["stageList"]:
        zone_id = stage["zoneId"]
        if (
            zone_id in first_zones and stage["difficulty"] == "NORMAL"
            and not stage["isStoryOnly"] and _is_battle_stage(stage)
        ):
            areas.setdefault(first_zones[zone_id], set()).add(stage["stageId"])
    return tuple(
        (activities[retro_id]["startTime"], frozenset(stages))
        for retro_id, stages in areas.items()
    )


@cache
def retro_first_area_stages():
    return frozenset(stage for _, stages in retro_first_areas() for stage in stages)


def opened_retro_stages(player_data):
    blocks = player_data["retro"]["block"]
    now = int(faketime())
    # Mainline retro stages use the normal chapter progression rules.
    opened = {
        retro_id for retro_id, _ in blocks
        if retro_opened(player_data, retro_id, now)
        and retro_activity(retro_id)["customActType"] != MAINLINE_RETRO_TYPE
    }
    if not opened:
        return {}
    table = const_json_loader[RETRO_TABLE]
    return _retro_zone_stages({zone_id for zone_id, retro_id in table["zoneToRetro"] if retro_id in opened})


def available_retro_stages(player_data):
    """Stages of started, non-mainline retros past the retro gate, whether or not the block is open."""
    if not retro_available(player_data):
        return {}
    table = const_json_loader[RETRO_TABLE]
    acts = table["retroActList"]
    now = int(faketime())
    zones = {
        zone_id for zone_id, retro_id in table["zoneToRetro"]
        if acts[retro_id]["startTime"] <= now and acts[retro_id]["customActType"] != MAINLINE_RETRO_TYPE
    }
    return _retro_zone_stages(zones)


def opened_retro_stage(player_data, stage_id, timestamp):
    table = const_json_loader[RETRO_TABLE]
    stages = table["stageList"]
    if stage_id in stages:
        stage = stages[stage_id]
        retro_id = table["zoneToRetro"][stage["zoneId"]]
        if not retro_opened(player_data, retro_id, timestamp):
            return None
        if _is_battle_stage(stage):
            return stage
        # A guard battle is open only while its 叙拉古人 task is DOING.
        from ..stages.siracusa_map import siracusa_map_stage_allowed

        if siracusa_map_stage_allowed(player_data, stage_id) is True:
            return stage


def retro_stage_stars(player_data, stage_ids):
    records = player_data["dungeon"]["stages"]
    stages = const_json_loader[RETRO_TABLE]["stageList"]
    stars = 0
    for stage_id in stage_ids:
        if stage_id not in records:
            continue
        state = records[stage_id]["state"]
        if state < STAGE_STATES["PASS"]:
            continue
        difficulty = stages[stage_id]["difficulty"]
        stars += 1 if difficulty in CHALLENGE_DIFFICULTIES else min(state, STAGE_STATES["COMPLETE"])
    return stars


def retro_stars(player_data, trail):
    return retro_stage_stars(player_data, {stage_id for _, stage_id in trail["stageList"]})


def opened_retro_level_id(attempt):
    """Level an opened-retro attempt started on; attempts saved earlier carry the whole stage row instead."""
    opened = attempt["openedRetro"]
    return opened["levelId"] if "levelId" in opened else opened["stage"]["levelId"]
