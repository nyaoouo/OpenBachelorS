"""The custom operators for the admin page: what each folder holds and whether it is in play."""

from ..const.filepath import CHARACTER_TABLE
from ..user.local_operator import DIGESTS, SHIPPED
from ..util.const_json_loader import const_json_loader
from ..util.helper import str_tag_cn_dict


IMAGE_FIELDS = {"avatarId": "头像", "portraitId": "编队卡", "illustId": "立绘", "buildingId": "小人"}


def _folder(path):
    return {"folder": path.as_posix(), "origin": "内置" if path.parent == SHIPPED else "自己添加"}


def _state(key, operator, on, published, drafted):
    live = key in published.get("customOperatorIds", ())
    changed = live and published.get(DIGESTS, {}).get(key) != operator.digest
    if live == on and not (on and changed):
        return {"state": "on" if on else "off", "reason": None, "changed": False}
    reason = published.get("customOperatorReason") if on and not live and not drafted else None
    return {"state": "error" if reason else "pending", "reason": reason, "changed": changed}


def list_operators(published, choices, *, drafted=False):
    """One row per valid folder, then one per faulty folder; `choices` are the switches as last saved."""
    registry = const_json_loader.local_operator
    characters = const_json_loader[CHARACTER_TABLE]
    rows = []
    for key, operator in sorted(registry.configured.items()):
        character = operator.rows["character"]["characters"][key]
        handbook = operator.rows.get("handbook_info", {}).get("handbookDict", {})
        profession = str_tag_cn_dict.get(character["profession"], character["profession"])
        on = choices.get(key, operator.default)
        rows.append({
            "id": key, "name": character["name"], **_folder(operator.folder),
            "rarity": int(character["rarity"].rpartition("_")[2]), "profession": profession.removesuffix("干员"),
            "base": characters[operator.stand_in[key]]["name"], "enabled": on,
            **_state(key, operator, on, published, drafted),
            "model": bool(operator.bundles),
            "images": [label for field, label in IMAGE_FIELDS.items() if field in operator.borrowed],
            "voiceLines": len(operator.rows.get("charword", {}).get("charWords", {})),
            "archiveSections": len(handbook[key]["storyTextAudio"]) if key in handbook else 0,
        })
    for path, error in registry.issues.items():
        rows.append({"id": None, "name": path.name, **_folder(path), "state": "error", "reason": error})
    return rows
