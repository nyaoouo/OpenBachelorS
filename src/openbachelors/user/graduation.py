"""The account itself at graduation: level and stock, then the cosmetics."""
from ..building.rooms import ensure_opening_furniture_stock, unlock_opening_music
from ..const.filepath import BUILDING_DATA, DISPLAY_META_TABLE, GAMEDATA_CONST, SKIN_TABLE, TMPL_JSON
from ..graduation import Graduation
from ..quest.stage import refresh_opening_ap, sync_opening_max_ap
from ..shop.home_bundles import grant_emoticon_theme
from ..util.const_json_loader import ConstJson, const_json_loader
from .gallery import gallery_item_owned, grant_gallery_rewards
from .profile_cosmetics import COSMETIC_TYPES, cosmetic_catalog, grant_opening_cosmetic
from .skin_reward import grant_opening_skin


STOCK = ("ap", "diamondShard", "gachaTicket", "instantFinishTicket", "recruitLicense", "practiceTicket")
# What the full account holds of a piece of furniture which the table does not cap.
UNCAPPED_STOCK = 9999


def _account(player_data, timestamp):
    status = player_data["status"]
    top = const_json_loader[GAMEDATA_CONST]["maxPlayerLevel"]
    refresh_opening_ap(status, timestamp)
    if status["level"] < top:
        status["level"], status["exp"] = top, 0
        sync_opening_max_ap(status, timestamp)
    finished = const_json_loader[TMPL_JSON]["status"]
    for field in STOCK:
        if status[field] < finished[field]:
            status[field] = finished[field]


def _gallery(player_data, timestamp):
    """Give every page and sticker; a collection reward which was already reached stays claimable."""
    meta = const_json_loader[DISPLAY_META_TABLE]
    if "magazineLeafData" not in meta or "stickerData" not in meta:
        return
    gallery = player_data["gallery"]
    claimed = gallery["collectionRewards"]
    collections = meta["artGalleryCollectData"]["collectionSets"] if "artGalleryCollectData" in meta else ()
    for _, collection in collections:
        owned = sum(gallery_item_owned(player_data, item) for _, item in collection["items"])
        for mission_id, mission in collection["missionList"]:
            if mission_id not in claimed and owned < mission["requireItemCount"]:
                claimed[mission_id] = True
    rewards = [
        {"type": kind, "id": item_id, "count": 1}
        for kind, rows in (
            ("MAGAZINE_LEAF", meta["magazineLeafData"]["leafMap"]), ("STICKER", meta["stickerData"]["stickerMap"]),
        )
        for item_id, _ in rows
    ]
    grant_gallery_rewards(gallery, meta, ConstJson(rewards), timestamp)
    gallery["firstRewards"] = 1  # or the next login claims the first pages again


def _cosmetics(player_data, timestamp):
    _gallery(player_data, timestamp)  # before the items which its collections count
    for skin_id, _ in const_json_loader[SKIN_TABLE]["charSkins"]:
        if "@" in skin_id:  # the others come with their operator
            grant_opening_skin(player_data, skin_id, timestamp)
    for kind in sorted(COSMETIC_TYPES):
        for item_id in cosmetic_catalog(kind):
            grant_opening_cosmetic(player_data, kind, item_id, timestamp, source="initial")
    for theme_id, _ in const_json_loader[DISPLAY_META_TABLE]["emoticonData"]["emoticonThemeDataDict"]:
        grant_emoticon_theme(player_data, theme_id)
    building = player_data["building"]
    data = const_json_loader[BUILDING_DATA]
    for item_id, item in data["customData"]["furnitures"]:
        cap = item["isOnly"]
        ensure_opening_furniture_stock(building["furniture"], item_id, cap if cap > 0 else UNCAPPED_STOCK)
    for music_id, _ in data["musicData"]["musicDatas"]:
        unlock_opening_music(building, music_id)


ENTRIES = (
    Graduation(
        id="status",
        name="博士等级与资源",
        note="等级升到上限；理智、合成玉、寻访凭证、招聘许可、加急许可和演习券补到固定数量，更多的不变。",
        graduated=_account,
    ),
    Graduation(
        id="cosmetics",
        name="时装与家具",
        note="含头像、名片、背景、表情等装扮；当前选用的不变。",
        graduated=_cosmetics,
    ),
)
