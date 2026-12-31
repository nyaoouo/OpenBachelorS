"""The weekly tasks of the special operators start over."""
from .missions import EXTRA
from ..limit_reset import LimitReset, set_back
from ..mission.missions import mission_day


def _weekly(player_data, timestamp):
    saved = player_data.extra_save.save_obj.get(EXTRA, {})
    day = mission_day(timestamp)
    if "week" in saved:
        set_back(saved["week"], "day", day - (day + 3) % 7)


ENTRY = LimitReset(id="special_operator", name="特勤每周任务", week=_weekly)
