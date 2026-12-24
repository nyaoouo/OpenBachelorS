from ..admin.players import get_player_snapshot, player_identity
from ..social.friends import read_opening_social


GOLD_ID = "4001"


def _clamp(value, low, high):
    return min(max(int(value), low), high)


def _skills(skills):
    return [{"id": skill["skillId"], "level": _clamp(skill["specializeLevel"], 0, 3)} for skill in skills]


def _equip_level(state):
    level = _clamp(state["level"], 1, 3)
    return 0 if state.get("locked") else level


def _equips(equip):
    return [
        {"id": equip_id, "level": _equip_level(state)}
        for equip_id, state in sorted(equip.items())
    ]


def _characters(chars):
    characters = []
    for char in chars.values():
        if "charId" not in char:
            continue
        common = {
            "level": max(1, int(char["level"])),
            "evolvePhase": _clamp(char["evolvePhase"], 0, 2),
            "mainSkillLevel": _clamp(char["mainSkillLvl"], 1, 7),
            "potentialRank": _clamp(char["potentialRank"], 0, 5),
        }
        forms = char.get("tmpl")
        if isinstance(forms, dict):
            sources = list(forms.items())
        else:
            sources = [(char["charId"], char)]
        for form_id, form in sources:
            characters.append({
                "id": form_id,
                **common,
                "skills": _skills(form["skills"]),
                "equips": _equips(form["equip"]),
            })
    return sorted(characters, key=lambda character: character["id"])


def _items(inventory, gold):
    items = {
        item_id: str(count)
        for item_id, count in inventory.items()
        if type(count) is int and count > 0
    }
    items[GOLD_ID] = str(max(0, gold))
    return [{"id": item_id, "count": count} for item_id, count in sorted(items.items())]


def _skins(skin):
    skin_ts = skin["skinTs"]
    return [
        {"id": skin_id, "ts": int(skin_ts.get(skin_id, 0))}
        for skin_id, owned in sorted(skin["characterSkins"].items())
        if owned
    ]


async def export_skland(player_id: str) -> dict:
    snapshot = await get_player_snapshot(player_id)
    status = {}
    uid = read_opening_social()["uids"].get(player_id)
    if uid is not None:
        status["uid"] = uid
    return {
        "player": player_identity(player_id, snapshot["status"]),
        "skland": {
            "chars": [],
            "status": status,
            "cultivate": {
                "characters": _characters(snapshot["troop"]["chars"]),
                "items": _items(snapshot["inventory"], snapshot["status"]["gold"]),
            },
            "skins": _skins(snapshot["skin"]),
        },
    }
