"""The assist searches of the day start over."""
from .state import SAVE_KEY
from ...limit_reset import LimitReset, set_back
from ...mission.missions import mission_day


def _assists(player_data, timestamp):
    set_back(player_data.extra_save.save_obj.get(SAVE_KEY, {}), "assistDay", mission_day(timestamp))


ENTRY = LimitReset(id="auto_chess_perm", name="卫戍协议每日助战", day=_assists)
