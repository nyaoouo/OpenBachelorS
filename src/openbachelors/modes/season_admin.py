"""season_admin 赛季: what the admin page lists and saves for the season choice of each mode."""
from ..campaign_v2 import rotation as campaign_rotation
from ..crisis_v2 import season as crisis_season
from ..tower import seasons as tower_seasons
from .season_choice import save_season_choice, season_choice


SEASON_LISTS = {
    "tower": tower_seasons.season_choices,
    "crisis_v2": crisis_season.season_choices,
    "campaign_v2": campaign_rotation.season_choices,
}


def season_settings():
    """{mode: its stored choice and its seasons}."""
    return {mode: {"choice": season_choice(mode), "seasons": seasons()} for mode, seasons in SEASON_LISTS.items()}


def choose_seasons(changes):
    """Save {mode: season id or None}; a season its mode does not offer raises ValueError before any write."""
    for mode, season_id in changes.items():
        if mode not in SEASON_LISTS or season_id is not None and not any(
            row["id"] == season_id and row["available"] for row in SEASON_LISTS[mode]()
        ):
            raise ValueError("所选赛季不可用。")
    for mode, season_id in changes.items():
        save_season_choice(mode, season_id)
