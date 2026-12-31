"""The weekly Orundum of Annihilation starts over."""
from .sweep import campaign_week_start
from ..limit_reset import LimitReset, set_back


def _orundum(player_data, timestamp):
    set_back(player_data["campaignsV2"], "lastRefreshTs", campaign_week_start(timestamp))


ENTRY = LimitReset(id="campaign", name="剿灭合成玉", week=_orundum)
