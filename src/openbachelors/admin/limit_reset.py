import logging

from .players import existing_player_path, is_openable_id, load_existing_player
from ..const.filepath import OPENING_SAV_DIRPATH
from ..limit_reset import limit_reset_names, reset_limits
from ..user.migrations import apply_opening_migrations
from ..util.faketime import faketime
from ..util.player_data import PlayerData
from ..util.profile_store import get_opening_profile_lock, iter_opening_profiles


logger = logging.getLogger(__name__)


def limit_reset_features():
    return limit_reset_names()


async def reset_player_limits(player_id, period):
    """Reset the daily or weekly limits of one save; it takes effect at the next login."""
    path = existing_player_path(player_id)
    async with get_opening_profile_lock(path):
        profile = await load_existing_player(path)
        timestamp = int(faketime())
        player_data = PlayerData._from_opening_profile(path, profile, timestamp)
        apply_opening_migrations(player_data, timestamp)
        reset_limits(player_data, period, timestamp)
        # Moves the changes out of the pending layer, as graduation does.
        player_data.build_delta_response()
        await player_data.save()
    return {"id": player_id}


async def reset_all_limits(period):
    """Reset every local save; a save that fails is logged and named, the others go on."""
    done, failed = 0, []
    for player_id, _ in iter_opening_profiles(OPENING_SAV_DIRPATH):
        if not is_openable_id(player_id):
            continue
        try:
            await reset_player_limits(player_id, period)
            done += 1
        except Exception:
            logger.exception("Could not reset the limits of save %s", player_id)
            failed.append(player_id)
    return {"done": done, "failed": failed}
