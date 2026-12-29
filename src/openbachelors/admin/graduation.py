from .players import existing_player_path, load_existing_player
from ..graduation import GRADUATIONS, graduate
from ..user.migrations import apply_opening_migrations
from ..util.faketime import faketime
from ..util.player_data import PlayerData
from ..util.profile_store import backup_opening_profile, get_opening_profile_lock


def graduation_features():
    return {"features": [{"id": entry.id, "name": entry.name, "note": entry.note} for entry in GRADUATIONS]}


async def graduate_player(player_id, features=None):
    """Bring the chosen features of a save, or all, to the finished state after a backup."""
    path = existing_player_path(player_id)
    async with get_opening_profile_lock(path):
        profile = await load_existing_player(path)
        timestamp = int(faketime())
        player_data = PlayerData._from_opening_profile(path, profile, timestamp)
        apply_opening_migrations(player_data, timestamp)
        result = graduate(player_data, features, timestamp)
        backup = backup_opening_profile(path, "graduation")
        # Moves the changes out of the pending layer, or thousands of rows would go out with the next request.
        player_data.build_delta_response()
        await player_data.save()
    return {"id": player_id, "backup": backup.as_posix(), **result}
