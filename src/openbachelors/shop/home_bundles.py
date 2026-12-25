from functools import cache

from ..const.filepath import DISPLAY_META_TABLE
from ..util.const_json_loader import const_json_loader
from ..user.profile_cosmetics import COSMETIC_TYPES, cosmetic_catalog, player_owns_opening_cosmetic
from .goods import SHOP_CLIENT_TABLE
from ..resource.stock_base import log_off


HOME_BUNDLE_TABLE = "data/opening_home_cosmetic_bundles.json"
HOME_BUNDLE_PREFIX = "GP_LocalHome_"
HOME_BUNDLE_TABS = ("Tab_permPackage",)
CATEGORY_TAB = "Tab_permPackage_0"
CATEGORY_TAB_NAME = "装扮组合"  # user ruling [74], the planner's default name
CATEGORY_SORT_ID = 9999
HOME_BUNDLE_FIELDS = (
    ("backgrounds", "HOME_BACKGROUND"), ("themes", "HOME_THEME"), ("avatars", "PLAYER_AVATAR"),
    ("nameCards", "NAME_CARD_SKIN"), ("stickers", "STICKER"), ("emoticons", "EMOTICON_SET"),
)

# The in-place edit rewrites the retired row's 12-byte name; another length would need a relocating edit.
if len(CATEGORY_TAB_NAME.encode()) != 12:
    raise ValueError("CATEGORY_TAB_NAME must be 12 UTF-8 bytes")


@cache
def home_bundle_definitions():
    return tuple(row for row in const_json_loader[HOME_BUNDLE_TABLE].copy())


def _items(definition):
    return [
        {"id": item_id, "type": kind, "count": 1}
        for field, kind in HOME_BUNDLE_FIELDS
        for item_id in definition.get(field, ())
    ]


def _catalogs():
    catalogs = {kind: cosmetic_catalog(kind) for _, kind in HOME_BUNDLE_FIELDS if kind in COSMETIC_TYPES}
    meta = const_json_loader[DISPLAY_META_TABLE]
    catalogs["STICKER"] = meta["stickerData"]["stickerMap"] if "stickerData" in meta else {}
    catalogs["EMOTICON_SET"] = meta["emoticonData"]["emoticonThemeDataDict"] if "emoticonData" in meta else {}
    return catalogs


@cache
def home_bundle_tabs():
    tabs = const_json_loader[SHOP_CLIENT_TABLE]["tabDisplayData"]
    return {
        key: tab["tabStartTime"] for key, tab in tabs
        if key != CATEGORY_TAB and any(key == prefix or key.startswith(f"{prefix}_") for prefix in HOME_BUNDLE_TABS)
    }


def current_permanent_bundle_tab(timestamp):
    tabs = home_bundle_tabs()
    active = (key for key, start in tabs.items() if start <= timestamp)
    return max(active, key=tabs.__getitem__, default=None)


@cache
def _home_bundle_goods():
    goods = {}
    catalogs = _catalogs()
    tabs = home_bundle_tabs()
    for priority, definition in enumerate(home_bundle_definitions(), -1000):
        good_id = HOME_BUNDLE_PREFIX + definition["id"]
        items = _items(definition)
        issue = None
        if not items or any(item["id"] not in catalogs[item["type"]] for item in items):
            issue = "装扮在当前客户端目录中缺失。"
        elif not tabs:
            issue = "当前客户端没有常驻组合包页签。"
        if issue:
            log_off(f"home-cosmetic-bundle:{good_id}", issue)
            continue
        goods[good_id] = {
            "goodId": good_id,
            "giftPackageId": definition.get("art", "LocalHome_" + definition["id"]),
            "priority": priority, "displayName": definition["name"],
            "currencyUnit": "DIAMOND", "availCount": 1, "buyCount": 0,
            "price": 0, "originPrice": 0, "discount": 0,
            "items": items, "specialItemInfos": {}, "startDateTime": -1, "endDateTime": -1,
            "tab": list(tabs), "gpTicketIdList": [], "imgDisplayDataList": [],
        }
    return goods


def home_bundle_goods():
    from .home_cosmetic_assets import home_cosmetic_covers, home_cosmetic_tab

    goods = _home_bundle_goods()
    category = {"tab": [CATEGORY_TAB]} if home_cosmetic_tab() == CATEGORY_TAB else {}
    return {
        good_id: {**goods[good_id], "giftPackageId": art, **category}
        for good_id, art in home_cosmetic_covers().items()
        if good_id in goods
    }


def _owns(player_data, item):
    if item["type"] == "STICKER":
        return item["id"] in player_data["gallery"]["stickerMap"]
    if item["type"] == "EMOTICON_SET":
        return item["id"] in player_data["emoticon"]["unlockTheme"].copy()
    return player_owns_opening_cosmetic(player_data, item["type"], item["id"])


def grant_emoticon_theme(player_data, theme_id):
    themes = player_data["emoticon"]["unlockTheme"].copy()
    if theme_id not in themes:
        player_data["emoticon"]["unlockTheme"] = [*themes, theme_id]


def missing_home_bundle_items(player_data, good):
    return [item for item in good["items"] if not _owns(player_data, item)]
