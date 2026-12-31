"""Daily missions, weekly missions and the newcomer check-in open again."""
from .missions import CHECKIN_DAY, OPENING_COUNTERS, mission_day
from ..limit_reset import LimitReset, set_back


def _period(player_data, kind, start):
    # The next refresh sees another period and empties the missions, points and counters itself.
    counters = player_data.extra_save.save_obj.get(OPENING_COUNTERS, {})
    if kind in counters:
        set_back(counters[kind], "day", start)


def _daily(player_data, timestamp):
    _period(player_data, "DAILY", mission_day(timestamp))


def _weekly(player_data, timestamp):
    day = mission_day(timestamp)
    _period(player_data, "WEEKLY", day - (day + 3) % 7)


def _newcomer_checkin(player_data, timestamp):
    set_back(player_data.extra_save.save_obj, CHECKIN_DAY, mission_day(timestamp))


ENTRIES = (
    LimitReset(id="daily_mission", name="每日任务", day=_daily),
    LimitReset(id="weekly_mission", name="每周任务", week=_weekly),
    LimitReset(id="newcomer_checkin", name="新人签到", day=_newcomer_checkin),
)
