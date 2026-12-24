from functools import cache

from .profile_cosmetics import (
    grant_opening_cosmetic,
    opening_cosmetic_catalog,
    player_owns_opening_cosmetic,
)
from ..quest.stage import COMPLETE, has_cleared_opening_stage
from ..retro.unlock import opening_retro_first_areas, opening_retro_first_area_stages
from ..util.const_json_loader import const_json_loader


# Backgrounds by the stages or the number of retro first areas that unlock them.
BACKGROUND_DATA = "data/opening_background_unlocks.json"


@cache
def _background_unlocks():
    return const_json_loader[BACKGROUND_DATA].copy()


@cache
def _direct_background_stages():
    unlocks = _background_unlocks()
    return frozenset(
        stage for section in ("mainStages", "retroStages") for stages in unlocks[section].values() for stage in stages
    )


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
                stage in _direct_background_stages() or stage in opening_retro_first_area_stages()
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
    for item_id, stages in _background_unlocks()["mainStages"].items():
        if all(has_cleared_opening_stage(player_data, stage, COMPLETE) for stage in stages):
            grant_opening_cosmetic(player_data, "HOME_BACKGROUND", item_id, timestamp)
    refresh_opening_retro_backgrounds(player_data, timestamp)


def refresh_opening_retro_backgrounds(player_data, timestamp):
    unlocks = _background_unlocks()
    for item_id, pair in unlocks["retroStages"].items():
        if all(has_cleared_opening_stage(player_data, stage, COMPLETE) for stage in pair):
            grant_opening_cosmetic(player_data, "HOME_BACKGROUND", item_id, timestamp)

    pending = {
        item_id: threshold for item_id, threshold in unlocks["retroAreaCounts"].items()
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
