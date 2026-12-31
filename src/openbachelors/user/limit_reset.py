"""The next cell of the daily check-in can be signed, and the practice tickets come back."""
from .checkin import DAILY_CHECKIN_DAY, PRACTICE_TICKET_DAY
from ..limit_reset import LimitReset, set_back
from ..mission.missions import mission_day


def _checkin(player_data, timestamp):
    set_back(player_data.extra_save.save_obj, DAILY_CHECKIN_DAY, mission_day(timestamp))


def _practice_tickets(player_data, timestamp):
    set_back(player_data.extra_save.save_obj, PRACTICE_TICKET_DAY, mission_day(timestamp))


ENTRIES = (
    LimitReset(id="daily_checkin", name="每日签到", day=_checkin),
    LimitReset(id="practice_ticket", name="演习券", day=_practice_tickets),
)
