"""season_admin 赛季: what the admin page lists and saves for the season choice of each mode."""
import asyncio

from .season_choice import MODES, season_choices


def validate_choices(changes):
    offered = {mode.id: mode.choices() for mode in MODES}
    for mode, season_id in (changes or {}).items():
        if mode not in offered or season_id is not None and not any(
            row["id"] == season_id and row["available"] for row in offered[mode]
        ):
            raise ValueError("所选赛季不可用。")
    return offered


async def prepare_choices(changes):
    pending = [mode for mode in MODES if mode.id in changes and mode.prepare_choice is not None]
    if pending:
        await asyncio.to_thread(validate_choices, changes)
        for mode in pending:
            await mode.prepare_choice(changes[mode.id])


def season_settings(changes=None):
    offered = validate_choices(changes)
    settings = season_choices(changes)
    result = {}
    for mode in MODES:
        choice = settings[mode.id]
        row = {"choice": choice, "seasons": offered[mode.id]}
        if mode.active_choice is not None:
            active = mode.active_choice(choice)
            row.update(active=active, waiting=choice != active)
        result[mode.id] = row
    return result
