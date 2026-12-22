from dataclasses import dataclass

from ...const.filepath import RETRO_TABLE
from ...util.const_json_loader import const_json_loader
from ...util.opening_activity_medals import medal_activity_basic
from ...util.opening_side_story import USE_ACTIVE_REOPEN, side_story_reward_window
from ...util.resource_runtime_state import active_resources
from . import SETTING
from .catalog import MedalSuite, permanent_medal_catalog


@dataclass(frozen=True)
class Availability:
    permanent: bool
    next_change: int | None


def suite_availability(suite: MedalSuite, timestamp: int, *, reopen=USE_ACTIVE_REOPEN) -> Availability:
    retro_start = const_json_loader[RETRO_TABLE]["retroActList"][suite.retro_id]["startTime"]
    if retro_start > timestamp:
        return Availability(False, retro_start)

    active_until = []
    future_starts = []
    for activity_id in suite.activity_ids:
        activity = medal_activity_basic(activity_id)
        if activity is None or activity["medalGroupId"] != suite.group_id:
            continue
        window = side_story_reward_window(activity_id, reopen=reopen)
        if window is None:
            continue
        start, reward_end = window
        if start <= timestamp <= reward_end:
            active_until.append(reward_end + 1)
        elif timestamp < start:
            future_starts.append(start)

    if active_until:
        # Subsequent windows are evaluated again at the next boundary.
        return Availability(False, min((*active_until, *future_starts)))
    return Availability(True, min(future_starts, default=None))


def available_suite(retro_id: str, timestamp: int) -> MedalSuite | None:
    active = active_resources()
    if active is None or not active.settings.get(SETTING):
        return None
    suite = permanent_medal_catalog().get(retro_id)
    if suite is not None and suite_availability(suite, timestamp).permanent:
        return suite
