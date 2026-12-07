from ..const.filepath import STAGE_TABLE, ZONE_TABLE
from .const_json_loader import const_json_loader
from .opening_guide import OPEN_SERVER_TABLE, STAGE_STATES


FULL_OPEN_KEY = "opening_full_open"
DAY = 86400
# CN's 04:00 reset is four hours before UTC midnight.
RESET_SHIFT = 4 * 3600


def game_day(timestamp):
    return (timestamp + RESET_SHIFT) // DAY


def _forced_days_cover(day, weekly_zones):
    day_start = day * DAY - RESET_SHIFT
    day_end = day_start + DAY - 1
    # 推断 (quest.md Q17): a day is another all-day opening when one force-open row spans it and lists every weekly zone.
    return any(
        row["startTime"] <= day_start and day_end <= row["endTime"]
        and weekly_zones <= {zone for _, zone in row["forceOpenList"]}
        for _, row in const_json_loader[STAGE_TABLE]["forceOpenTable"]
    )


def full_open_state(start_day, timestamp):
    """Returns (today, remain) of the window that began on game day start_day; remain includes today."""
    today = game_day(timestamp)
    if today < start_day:
        return False, 0
    duration = const_json_loader[OPEN_SERVER_TABLE]["constant"]["resFullOpenDuration"]
    weekly_zones = {zone for zone, _ in const_json_loader[ZONE_TABLE]["weeklyAdditionInfo"]}
    used = 0
    day = start_day
    while day < today and used < duration:
        if not _forced_days_cover(day, weekly_zones):
            used += 1
        day += 1
    remain = duration - used
    return remain > 0, remain


def full_open_today(player_data, timestamp):
    record = player_data.extra_save.save_obj.get(FULL_OPEN_KEY)
    return record is not None and full_open_state(record["start"], timestamp)[0]


def refresh_full_open(player_data, timestamp):
    """Writes openServerV3.fullOpen from the recorded window; a profile without a record is left alone."""
    record = player_data.extra_save.save_obj.get(FULL_OPEN_KEY)
    if record is None or "openServerV3" not in player_data:
        return False
    today, remain = full_open_state(record["start"], timestamp)
    full_open = player_data["openServerV3"]["fullOpen"]
    if full_open["today"] == today and full_open["remain"] == remain:
        return False
    full_open["today"] = today
    full_open["remain"] = remain
    return True


def repair_full_open(player_data, timestamp):
    """Records the registerTs window once resFullOpenUnlockStageId is passed and refreshes fullOpen."""
    if "openServerV3" not in player_data:
        return False
    extra = player_data.extra_save.save_obj
    started = False
    if FULL_OPEN_KEY not in extra:
        unlock = const_json_loader[OPEN_SERVER_TABLE]["constant"]["resFullOpenUnlockStageId"]
        stages = player_data["dungeon"]["stages"]
        if unlock not in stages or stages[unlock]["state"] < STAGE_STATES["PASS"]:
            return False
        extra[FULL_OPEN_KEY] = {"start": game_day(player_data["status"]["registerTs"])}
        started = True
    return refresh_full_open(player_data, timestamp) or started


def settle_full_open(player_data, stage_id, first_pass, timestamp):
    """Only the first pass of resFullOpenUnlockStageId records the window; any other clear just refreshes it."""
    if stage_id == const_json_loader[OPEN_SERVER_TABLE]["constant"]["resFullOpenUnlockStageId"] and first_pass:
        return repair_full_open(player_data, timestamp)
    return refresh_full_open(player_data, timestamp)
