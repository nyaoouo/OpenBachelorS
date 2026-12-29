from functools import cache

from .profile_cosmetics import (
    CosmeticGrantResult,
    grant_opening_cosmetic,
    cosmetic_catalog,
    player_owns_opening_cosmetic,
)
from ..push_message import message, push
from ..quest.stage import COMPLETE, has_cleared_opening_stage
from ..retro.unlock import retro_first_areas, retro_first_area_stages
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
    for avatar_id, avatar in cosmetic_catalog("PLAYER_AVATAR").items():
        if avatar["avatarType"] == "DEFAULT":
            grant_opening_cosmetic(
                player_data, "PLAYER_AVATAR", avatar_id, timestamp, source="initial"
            )
    grant_opening_cosmetic(player_data, "HOME_BACKGROUND", "bg_rhodes_night", timestamp)


def cosmetic_progress_changed(modified):
    stages = modified.get("dungeon", {}).get("stages", {})
    return (
        "level" in modified.get("status", {})
        or any(
            "state" in change and (
                stage in _direct_background_stages() or stage in retro_first_area_stages()
            )
            for stage, change in stages.items()
        )
    )


def push_cosmetic_rewards(player_data, response, items):
    """Use the actual grants, excluding previously owned items."""
    backgrounds = [item["id"] for item in items if item["type"] == "HOME_BACKGROUND"]
    themes = [item["id"] for item in items if item["type"] == "HOME_THEME"]
    leaves = [item["id"] for item in items if item["type"] == "MAGAZINE_LEAF"]
    stickers = [item["id"] for item in items if item["type"] == "STICKER"]
    if backgrounds:
        from ..building.rooms import push_background_music

        push(response, message("newBackground", {"bgIdList": backgrounds}))
        push_background_music(player_data, response, backgrounds)
    if themes:
        push(response, message("newHomeTheme", {"themeIdList": themes}))
    if leaves or stickers:
        push(response, message("galleryGainItem", {"leafList": leaves, "stickerList": stickers}))
    for item in items:
        if item["type"] == "EMOTICON_SET":
            push(response, message("emoticonThemeGain", {"themeId": item["id"]}))


def _grant_background(player_data, item_id, timestamp, granted):
    result = grant_opening_cosmetic(player_data, "HOME_BACKGROUND", item_id, timestamp)
    if result is CosmeticGrantResult.GRANTED:
        granted.append({"type": "HOME_BACKGROUND", "id": item_id})


def refresh_opening_cosmetic_progress(player_data, timestamp, response=None):
    granted = []
    level = player_data["status"]["level"]
    if level >= 50:
        result = grant_opening_cosmetic(player_data, "HOME_THEME", "tm_rhodes_night", timestamp)
        if result is CosmeticGrantResult.GRANTED:
            granted.append({"type": "HOME_THEME", "id": "tm_rhodes_night"})
    if level >= 80:
        grant_opening_cosmetic(player_data, "NAME_CARD_SKIN", "nc_rhodes_light", timestamp)
    for item_id, stages in _background_unlocks()["mainStages"].items():
        if all(has_cleared_opening_stage(player_data, stage, COMPLETE) for stage in stages):
            _grant_background(player_data, item_id, timestamp, granted)
    granted.extend(refresh_opening_retro_backgrounds(player_data, timestamp))
    if response is not None and granted and "errorCode" not in response:
        push_cosmetic_rewards(player_data, response, granted)


def refresh_opening_retro_backgrounds(player_data, timestamp):
    unlocks = _background_unlocks()
    granted = []
    for item_id, pair in unlocks["retroStages"].items():
        if all(has_cleared_opening_stage(player_data, stage, COMPLETE) for stage in pair):
            _grant_background(player_data, item_id, timestamp, granted)

    pending = {
        item_id: threshold for item_id, threshold in unlocks["retroAreaCounts"].items()
        if not player_owns_opening_cosmetic(player_data, "HOME_BACKGROUND", item_id)
    }
    if not pending:
        return granted
    count = sum(
        all(has_cleared_opening_stage(player_data, stage) for stage in stages)
        for start, stages in retro_first_areas() if start <= timestamp
    )
    for item_id, threshold in pending.items():
        if count >= threshold:
            _grant_background(player_data, item_id, timestamp, granted)
    return granted
