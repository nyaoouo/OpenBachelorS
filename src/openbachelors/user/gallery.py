from ..const.filepath import DISPLAY_META_TABLE
from ..util.const_json_loader import ConstJson, const_json_loader
from ..mission.missions import ITEM_TABLE
from .profile_cosmetics import player_owns_opening_cosmetic
from ..quest.stage import has_cleared_opening_stage
from ..util.skin_reward import player_owns_skin


def expand_gallery_rewards(rewards, tables):
    packs = const_json_loader[ITEM_TABLE]["itemPackInfos"]
    for _, reward in rewards:
        item_id, kind = reward["id"], reward["type"]
        if kind == "ITEM_PACK" and item_id in packs:
            yield from expand_gallery_rewards(packs[item_id]["content"], tables)
        elif kind in tables and item_id in tables[kind] and reward["count"] > 0:
            yield kind, item_id


def grant_gallery_rewards(gallery, meta, rewards, timestamp):
    tables = {"MAGAZINE_LEAF": meta["magazineLeafData"]["leafMap"], "STICKER": meta["stickerData"]["stickerMap"]}
    leaves, stickers = gallery["leafMap"], gallery["stickerMap"]
    items = []
    for kind, item_id in expand_gallery_rewards(rewards, tables):
        if kind == "MAGAZINE_LEAF":
            if item_id in leaves:
                continue
            leaves[item_id] = {
                "leafId": item_id, "charSkin": None, "decorList": [], "getTs": timestamp, "version": 0,
            }
        else:
            if item_id in stickers:
                continue
            stickers[item_id] = timestamp
        items.append({"type": kind, "id": item_id, "count": 1})
    return items


def claim_opening_gallery_first_rewards(player_data, timestamp):
    gallery = player_data["gallery"]
    meta = const_json_loader[DISPLAY_META_TABLE]
    if (
        gallery["firstRewards"] or "magazineLeafData" not in meta
        or "stickerData" not in meta or not has_cleared_opening_stage(player_data, "main_00-04")
    ):
        return []
    rewards = meta["magazineLeafData"]["constData"]["sysUnlockRewards"]
    items = grant_gallery_rewards(gallery, meta, rewards, timestamp)
    gallery["firstRewards"] = 1
    return items


def gallery_item_owned(player_data, item):
    kind, item_id = item["itemType"], item["itemId"]
    if kind == "CHAR_SKIN":
        return player_owns_skin(player_data, item_id)
    return player_owns_opening_cosmetic(player_data, kind, item_id)


def backfill_opening_gallery(player_data, timestamp):
    meta = const_json_loader[DISPLAY_META_TABLE]
    if "magazineLeafData" not in meta or "stickerData" not in meta:
        return
    gallery = player_data["gallery"]
    item_tables = {
        "MAGAZINE_LEAF": meta["magazineLeafData"]["leafMap"],
        "STICKER": meta["stickerData"]["stickerMap"],
    }
    inventory = player_data["inventory"]
    rewards = [
        {"type": kind, "id": item_id, "count": 1}
        for kind, definitions in item_tables.items() for item_id, _ in definitions
        if item_id in inventory and inventory[item_id] > 0
    ]
    if rewards:
        grant_gallery_rewards(gallery, meta, ConstJson(rewards), timestamp)


def claim_opening_gallery_collection_reward(player_data, set_id, mission_id, timestamp):
    meta = const_json_loader[DISPLAY_META_TABLE]
    if (
        not isinstance(set_id, str) or not isinstance(mission_id, str)
        or "artGalleryCollectData" not in meta or "magazineLeafData" not in meta
        or "stickerData" not in meta or not has_cleared_opening_stage(player_data, "main_00-04")
    ):
        return []
    sets = meta["artGalleryCollectData"]["collectionSets"]
    if set_id not in sets:
        return []
    collection = sets[set_id]
    missions = collection["missionList"]
    if (
        mission_id not in missions or timestamp < collection["startTime"]
        or (collection["completeTime"] >= 0 and timestamp > collection["completeTime"])
    ):
        return []
    gallery = player_data["gallery"]
    claimed = gallery["collectionRewards"]
    if mission_id in claimed and claimed[mission_id]:
        return []
    mission = missions[mission_id]
    owned = {
        (item["itemType"], item["itemId"]) for _, item in collection["items"]
        if gallery_item_owned(player_data, item)
    }
    if len(owned) < mission["requireItemCount"]:
        return []
    items = grant_gallery_rewards(gallery, meta, mission["rewardList"], timestamp)
    claimed[mission_id] = True
    return items
