"""The daily free pull of a limited pool comes back."""
from .cost import FREE_PULL_DAY_KEY
from ..limit_reset import LimitReset, set_back
from ..mission.missions import mission_day


def _free_pulls(player_data, timestamp):
    days = player_data.extra_save.save_obj.get(FREE_PULL_DAY_KEY, {})
    for pool_id in days:
        set_back(days, pool_id, mission_day(timestamp))


ENTRY = LimitReset(id="free_pull", name="每日免费寻访", day=_free_pulls)
