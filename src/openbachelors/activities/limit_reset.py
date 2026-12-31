"""Event sign-ins and once-a-day pages open again; each type's module says what it frees."""
from . import ACTIVITIES, SIDE_STORIES, live_activities
from ..limit_reset import LimitReset


def _pages(player_data, timestamp):
    for activity, activity_id in live_activities(timestamp):
        if activity.limits_reset is not None:
            activity.limits_reset(player_data, activity_id, timestamp)
    for play in SIDE_STORIES:
        if play.limits_reset is not None:
            for activity_id in play.keys:
                play.limits_reset(player_data, activity_id, timestamp)


ENTRY = LimitReset(id="activity", name="活动签到与每日次数", day=_pages)
