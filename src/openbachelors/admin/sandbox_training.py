from .players import existing_player_path, load_existing_player
from ..user.migrations import apply_opening_migrations
from ..util.faketime import faketime
from ..util.player_data import PlayerData
from ..util.profile_store import backup_opening_profile, get_opening_profile_lock


async def start_sandbox_training(player_id):
    """Open 教程局 of 沙洲遗闻 in a save at its next login; the run in progress waits and comes back after it."""
    from ..modes.sandbox_perm.sandbox_1.training import start_by_choice

    path = existing_player_path(player_id)
    async with get_opening_profile_lock(path):
        profile = await load_existing_player(path)
        timestamp = int(faketime())
        player_data = PlayerData._from_opening_profile(path, profile, timestamp)
        apply_opening_migrations(player_data, timestamp)
        start_by_choice(player_data, timestamp)
        backup = backup_opening_profile(path, "sandbox-training")
        # Moves the changes out of the pending layer, as graduation does.
        player_data.build_delta_response()
        await player_data.save()
    return {"id": player_id, "backup": backup.as_posix()}
