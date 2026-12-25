"""Whether there is a saved run, and what login repairs in one."""
from .shop import is_shop_event
from . import get_rlv2_manager, theme_of


def missing_opening_roguelike_run(player_data):
    if not player_data.is_opening:
        return False
    rogue = player_data["rlv2"]
    return "current" not in rogue or not rogue["current"]["game"]


def mark_saved_refreshable_shop(player_data):
    if missing_opening_roguelike_run(player_data) or not player_data["rlv2"]["current"]["game"]["theme"]:
        return
    manager = get_rlv2_manager(player_data, {}, {})
    current = player_data["rlv2"]["current"]
    pending = current["player"]["pending"]
    if current["player"]["state"] == "PENDING" and len(pending) and is_shop_event(pending[0]):
        manager.mark_refreshable_shop(current)


def resume_saved_run(player_data):
    """Login: repair what an earlier build or a crash left in a saved run."""
    mark_saved_refreshable_shop(player_data)
    if missing_opening_roguelike_run(player_data):
        return
    theme_id = player_data["rlv2"]["current"]["game"]["theme"]
    theme = theme_of(theme_id)
    manager = theme.manager(player_data, theme_id, {}, {})
    if theme.resume_run is not None:
        theme.resume_run(manager)
    manager.reopen_interrupted_battle()
    manager.close_last_battle()
