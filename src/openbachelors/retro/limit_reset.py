"""The Crystallized Phases of the week arrive again, up to their cap."""
from .unlock import RETRO_COIN_WEEK
from ..limit_reset import LimitReset, set_back
from ..mission.missions import mission_day


def _coins(player_data, timestamp):
    day = mission_day(timestamp)
    set_back(player_data.extra_save.save_obj, RETRO_COIN_WEEK, day - (day + 3) % 7)


ENTRY = LimitReset(id="retro_coin", name="事相结晶", week=_coins)
