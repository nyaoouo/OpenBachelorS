from .profile_cosmetics import (
    grant_opening_cosmetic,
    opening_cosmetic_catalog,
    player_owns_opening_cosmetic,
)
from ..quest.stage import COMPLETE, has_cleared_opening_stage
from ..retro.unlock import opening_retro_first_areas, opening_retro_first_area_stages


# The client displays 9-19 for main_09-17 in the normal environment.
NIGHT_CLOUD_STAGE_ID = "main_09-17"
RETRO_BACKGROUND_STAGES = {
    "bg_iberia_1": ("act18d3_09", "act17side_10"),  # SV-9 and SN-10
    "bg_rhine_1": ("act19side_08", "act25side_10"),  # DV-8 and CW-10
}
RETRO_BACKGROUND_COUNTS = {
    "bg_siesta_1": 3,
    "bg_kazimierz_1": 6,
    "bg_ursus_1": 9,
    "bg_yan_1": 11,
    "bg_laterano_1": 13,
}
DIRECT_BACKGROUND_STAGES = frozenset((
    NIGHT_CLOUD_STAGE_ID,
    *(stage for pair in RETRO_BACKGROUND_STAGES.values() for stage in pair),
))


def grant_default_opening_cosmetics(player_data, timestamp):
    for avatar_id, avatar in opening_cosmetic_catalog("PLAYER_AVATAR").items():
        if avatar["avatarType"] == "DEFAULT":
            grant_opening_cosmetic(
                player_data, "PLAYER_AVATAR", avatar_id, timestamp, source="initial"
            )
    grant_opening_cosmetic(player_data, "HOME_BACKGROUND", "bg_rhodes_night", timestamp)


def opening_cosmetic_progress_changed(modified):
    stages = modified.get("dungeon", {}).get("stages", {})
    return (
        "level" in modified.get("status", {})
        or any(
            "state" in change and (
                stage in DIRECT_BACKGROUND_STAGES or stage in opening_retro_first_area_stages()
            )
            for stage, change in stages.items()
        )
    )


def refresh_opening_cosmetic_progress(player_data, timestamp):
    level = player_data["status"]["level"]
    if level >= 50:
        grant_opening_cosmetic(player_data, "HOME_THEME", "tm_rhodes_night", timestamp)
    if level >= 80:
        grant_opening_cosmetic(player_data, "NAME_CARD_SKIN", "nc_rhodes_light", timestamp)
    if has_cleared_opening_stage(player_data, NIGHT_CLOUD_STAGE_ID, COMPLETE):
        grant_opening_cosmetic(player_data, "HOME_BACKGROUND", "bg_main_victoria_1", timestamp)
    refresh_opening_retro_backgrounds(player_data, timestamp)


def refresh_opening_retro_backgrounds(player_data, timestamp):
    for item_id, pair in RETRO_BACKGROUND_STAGES.items():
        if all(has_cleared_opening_stage(player_data, stage, COMPLETE) for stage in pair):
            grant_opening_cosmetic(player_data, "HOME_BACKGROUND", item_id, timestamp)

    pending = {
        item_id: threshold for item_id, threshold in RETRO_BACKGROUND_COUNTS.items()
        if not player_owns_opening_cosmetic(player_data, "HOME_BACKGROUND", item_id)
    }
    if not pending:
        return
    count = sum(
        all(has_cleared_opening_stage(player_data, stage) for stage in stages)
        for start, stages in opening_retro_first_areas() if start <= timestamp
    )
    for item_id, threshold in pending.items():
        if count >= threshold:
            grant_opening_cosmetic(player_data, "HOME_BACKGROUND", item_id, timestamp)
