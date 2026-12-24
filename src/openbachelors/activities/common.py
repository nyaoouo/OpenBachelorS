from ..const.filepath import BUILDING_DATA, DISPLAY_META_TABLE
from ..util.const_json_loader import const_json_loader
from ..util.opening_mission import (
    CONSUMABLE_REWARDS,
    ITEM_TABLE,
    OPENING_RENAME_CARD_IDS,
    STATUS_REWARDS,
    grant_mission_reward,
)
from ..util.opening_profile_cosmetics import COSMETIC_TYPES
from .base import in_window, table_rows


# Types grant_mission_reward pays correctly; gacha tickets and activity tokens are not among them.
PLAIN_REWARDS = (
    COSMETIC_TYPES | (CONSUMABLE_REWARDS - {"RENAMING_CARD"}) | STATUS_REWARDS.keys()
    | {"CARD_EXP", "CHAR", "CHAR_SKIN", "DIAMOND", "MATERIAL", "UNI_COLLECTION"}
)
GALLERY_REWARDS = {"MAGAZINE_LEAF": ("magazineLeafData", "leafMap"), "STICKER": ("stickerData", "stickerMap")}


def rewards_supported(rewards: list) -> bool:
    """Whether every entry of a plain reward list can be granted."""
    return bool(rewards) and all(_reward_supported(reward) for reward in rewards)


def _reward_supported(reward):
    kind, item_id, count = reward["type"], reward["id"], reward["count"]
    if type(count) is not int or count < 1:
        return False
    if kind == "ITEM_PACK":
        return rewards_supported(const_json_loader[ITEM_TABLE]["itemPackInfos"][item_id]["content"].copy())
    if kind == "FURN":
        return item_id in const_json_loader[BUILDING_DATA]["customData"]["furnitures"]
    if kind == "RENAMING_CARD":
        return item_id in OPENING_RENAME_CARD_IDS
    if kind in GALLERY_REWARDS:
        section, table = GALLERY_REWARDS[kind]
        return item_id in const_json_loader[DISPLAY_META_TABLE][section][table]
    return kind in PLAIN_REWARDS


def saved_state(player_data, activity_type: str, activity_id: str):
    """The saved entry of one activity, added empty; a graduated save already holds an empty one."""
    activities = player_data["activity"]
    if activity_type not in activities:
        activities[activity_type] = {}
    if activity_id not in activities[activity_type]:
        activities[activity_type][activity_id] = {}
    return activities[activity_type][activity_id]


def open_state(player_data, activity_type: str, supported, activity_id, timestamp: int):
    """The saved state a claim may change, or None outside opening mode, the window or the supported data."""
    rows = table_rows()
    if (
        not player_data.is_opening or not isinstance(activity_id, str) or activity_id not in rows
        or rows[activity_id]["type"] != activity_type or not in_window(rows[activity_id], timestamp)
        or not supported(activity_id)
    ):
        return None
    activities = player_data["activity"]
    if activity_type in activities and activity_id in activities[activity_type]:
        return activities[activity_type][activity_id]


def grant(player_data, rewards: list, expiry: dict) -> list:
    """Grant a claimed reward list; `expiry` holds the event's own AP supply expiry times."""
    items = []
    for reward in rewards:
        if reward["id"] in expiry:
            reward = {**reward, "ts": expiry[reward["id"]]}
        grant_mission_reward(player_data, reward, items)
    return items
