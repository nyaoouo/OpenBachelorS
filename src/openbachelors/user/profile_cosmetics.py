from copy import deepcopy
from enum import Enum
from functools import lru_cache

from ..const.filepath import DISPLAY_META_TABLE
from ..util.const_json_loader import const_json_loader


_OWNERSHIP_PATHS = {
    "PLAYER_AVATAR": ("avatar", "avatar_icon"),
    "HOME_BACKGROUND": ("background", "bgs"),
    "HOME_THEME": ("homeTheme", "themes"),
    "NAME_CARD_SKIN": ("nameCardStyle", "skin", "state"),
}

_DEFAULT_PATHS = {
    "PLAYER_AVATAR": ("playerAvatarData", "defaultAvatarId"),
    "HOME_BACKGROUND": ("homeBackgroundData", "defaultBackgroundId"),
    "HOME_THEME": ("homeBackgroundData", "defaultThemeId"),
    "NAME_CARD_SKIN": ("nameCardV2Data", "consts", "defaultNameCardSkinId"),
}

COSMETIC_TYPES = frozenset(_OWNERSHIP_PATHS)


class CosmeticGrantResult(Enum):
    GRANTED = "granted"
    ALREADY_OWNED = "already_owned"
    INVALID = "invalid"


@lru_cache(maxsize=1)
def _catalogues(display_meta):
    return {
        "PLAYER_AVATAR": {
            row["avatarId"]: row
            for _, row in display_meta["playerAvatarData"]["avatarList"]
        },
        "HOME_BACKGROUND": {
            row["bgId"]: row
            for _, row in display_meta["homeBackgroundData"]["homeBgDataList"]
        },
        "HOME_THEME": {
            row["id"]: row
            for _, row in display_meta["homeBackgroundData"]["themeList"]
        },
        "NAME_CARD_SKIN": dict(display_meta["nameCardV2Data"]["skinData"]),
    }


def _cosmetic_catalogue(item_type):
    if not isinstance(item_type, str) or item_type not in COSMETIC_TYPES:
        return {}
    return _catalogues(const_json_loader[DISPLAY_META_TABLE])[item_type]


def opening_cosmetic_catalog(item_type):
    return _cosmetic_catalogue(item_type).copy()


def default_opening_cosmetic_id(item_type):
    if not isinstance(item_type, str) or item_type not in COSMETIC_TYPES:
        return None
    entry = const_json_loader[DISPLAY_META_TABLE]
    for key in _DEFAULT_PATHS[item_type]:
        entry = entry[key]
    return entry


def _detached_cosmetic_view(data, key):
    from ..util.player_data import DeltaJson, OverlayJson

    if not isinstance(data, OverlayJson):
        return data

    # Reading nested OverlayJson values creates empty child deltas.
    delta = data.delta_json
    modified = {key: deepcopy(delta.modified_dict[key])} if key in delta.modified_dict else {}
    deleted = {key: deepcopy(delta.deleted_dict[key])} if key in delta.deleted_dict else {}
    base = _detached_cosmetic_view(data.const_json_like, key)
    return OverlayJson(base, DeltaJson(modified, deleted))


def _ownership_map(player_data, item_type, *, create=False):
    for key in _OWNERSHIP_PATHS[item_type]:
        if key not in player_data:
            if not create:
                return {}
            player_data[key] = {}
        player_data = player_data[key]
    return player_data


def _ownership_record(player_data, item_type, item_id):
    view = _detached_cosmetic_view(player_data, _OWNERSHIP_PATHS[item_type][0])
    ownership = _ownership_map(view, item_type)
    return ownership[item_id] if item_id in ownership else None


def _positive_timestamp(timestamp):
    return type(timestamp) is int and timestamp > 0


def _record_is_owned(item_type, record):
    if record is None:
        return False
    if item_type == "PLAYER_AVATAR":
        return (
            "ts" in record and _positive_timestamp(record["ts"])
            and "src" in record and isinstance(record["src"], str)
        )
    if "unlock" not in record:
        return False
    if item_type == "NAME_CARD_SKIN":
        return record["unlock"] is True
    return _positive_timestamp(record["unlock"])


def _cosmetic_entry(item_type, item_id):
    return _cosmetic_catalogue(item_type).get(item_id) if isinstance(item_id, str) else None


def _is_assistant_avatar(item_type, entry):
    return item_type == "PLAYER_AVATAR" and entry["avatarType"] == "ASSISTANT"


def opening_cosmetic_grantable(item_type, item_id):
    entry = _cosmetic_entry(item_type, item_id)
    return entry is not None and not _is_assistant_avatar(item_type, entry)


def player_owns_opening_cosmetic(player_data, item_type, item_id, *, allow_assistant=False):
    entry = _cosmetic_entry(item_type, item_id)
    if entry is None:
        return False
    if _is_assistant_avatar(item_type, entry):
        return allow_assistant
    return _record_is_owned(item_type, _ownership_record(player_data, item_type, item_id))


def grant_opening_cosmetic(player_data, item_type, item_id, timestamp, *, source=None):
    if not opening_cosmetic_grantable(item_type, item_id):
        return CosmeticGrantResult.INVALID

    record = _ownership_record(player_data, item_type, item_id)
    if _record_is_owned(item_type, record):
        if item_type == "NAME_CARD_SKIN" and "progress" not in record:
            _ownership_map(player_data, item_type)[item_id]["progress"] = None
        return CosmeticGrantResult.ALREADY_OWNED

    if item_type == "NAME_CARD_SKIN":
        changes = {"unlock": True}
        if record is None or "progress" not in record:
            changes["progress"] = None
    else:
        if not _positive_timestamp(timestamp):
            return CosmeticGrantResult.INVALID
        if item_type == "PLAYER_AVATAR":
            if not isinstance(source, str):
                return CosmeticGrantResult.INVALID
            changes = {"ts": timestamp, "src": source}
        else:
            changes = {"unlock": timestamp}

    ownership = _ownership_map(player_data, item_type, create=True)
    if record is None:
        ownership[item_id] = changes
    else:
        for key, value in changes.items():
            ownership[item_id][key] = value
    return CosmeticGrantResult.GRANTED
