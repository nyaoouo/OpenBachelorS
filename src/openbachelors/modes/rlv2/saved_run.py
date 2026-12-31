"""Whether there is a saved run, and what login repairs in one."""
from ...const.json_const import null
from .game import EMPTY_RUN, RUN_PROGRESS
from .meta import BANK_WITHDRAWN, RUN_TALENTS
from .retained import published
from .shop import is_shop_event
from . import get_rlv2_manager, theme_of

_RUN_ASIDE = "opening_roguelike_run_aside"
_RUN_RECORDS = (RUN_PROGRESS, RUN_TALENTS, BANK_WITHDRAWN)


def missing_roguelike_run(player_data):
    if not player_data.is_opening:
        return False
    rogue = player_data["rlv2"]
    return "current" not in rogue or not rogue["current"]["game"]


def mark_saved_refreshable_shop(player_data):
    if missing_roguelike_run(player_data) or not player_data["rlv2"]["current"]["game"]["theme"]:
        return
    manager = get_rlv2_manager(player_data, {}, {})
    current = player_data["rlv2"]["current"]
    pending = current["player"]["pending"]
    if current["player"]["state"] == "PENDING" and len(pending) and is_shop_event(pending[0]):
        manager.mark_refreshable_shop(current)


def leave_unpublished(player_data):
    """Login and a new run: a theme which the client is not served keeps no pin, and its run waits aside."""
    rogue = player_data["rlv2"]
    if "pinned" in rogue and rogue["pinned"] and not published(theme_of(rogue["pinned"])):
        rogue["pinned"] = null
    if not missing_roguelike_run(player_data) and not published(theme_of(rogue["current"]["game"]["theme"])):
        # The client locks every other theme while this run lasts.
        extra = player_data.extra_save.save_obj
        records = {key: extra.pop(key) for key in _RUN_RECORDS if key in extra}
        extra[_RUN_ASIDE] = {"current": rogue["current"].copy(), "records": records}
        rogue["current"] = EMPTY_RUN.copy()


def _take_up_run(player_data):
    """Login: the run put aside goes on once its theme is served and no other run is under way."""
    extra = player_data.extra_save.save_obj
    aside = extra.get(_RUN_ASIDE)
    if aside is None or not missing_roguelike_run(player_data):
        return
    if not published(theme_of(aside["current"]["game"]["theme"])):
        return
    for key in _RUN_RECORDS:
        extra.pop(key, None)
    extra.update(aside["records"])
    player_data["rlv2"]["current"] = aside["current"]
    del extra[_RUN_ASIDE]


def resume_saved_run(player_data):
    """Login: repair what an earlier build or a crash left in a saved run."""
    leave_unpublished(player_data)
    _take_up_run(player_data)
    mark_saved_refreshable_shop(player_data)
    if missing_roguelike_run(player_data):
        return
    theme_id = player_data["rlv2"]["current"]["game"]["theme"]
    theme = theme_of(theme_id)
    manager = theme.manager(player_data, theme_id, {}, {})
    if theme.resume_run is not None:
        theme.resume_run(manager)
    manager.reopen_interrupted_battle()
    manager.close_last_battle()
