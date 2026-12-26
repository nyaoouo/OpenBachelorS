"""season_admin 赛季: what the admin page lists and saves for the season choice of each mode."""
from .season_choice import MODES, season_choices


def season_settings(changes=None):
    """{mode: its stored choice and its seasons}."""
    offered = {mode.id: mode.choices() for mode in MODES}
    for mode, season_id in (changes or {}).items():
        if mode not in offered or season_id is not None and not any(
            row["id"] == season_id and row["available"] for row in offered[mode]
        ):
            raise ValueError("所选赛季不可用。")
    settings = season_choices(changes)
    return {mode: {"choice": settings[mode], "seasons": rows} for mode, rows in offered.items()}
