"""A friend's base counts as not visited today."""
from .friends import FRIEND_VISITS
from ..limit_reset import LimitReset, set_back
from ..mission.missions import mission_day


def _visits(player_data, timestamp):
    visits = player_data.extra_save.save_obj.get(FRIEND_VISITS, {})
    for uid in visits:
        set_back(visits, uid, mission_day(timestamp))


ENTRY = LimitReset(id="friend_visit", name="好友基建访问", day=_visits)
