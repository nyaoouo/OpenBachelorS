"""消耗螺旋: who fought in a won 狭路相逢 cannot fight again before the way back."""
from ....const.filepath import ROGUELIKE_TOPIC_TABLE
from ....util.const_json_loader import const_json_loader
from ..battle_report import battle_journal
from ..game import RUN_PROGRESS
from .employ import EMPLOY_CHAR_TYPE
from .rules import BLACKFLOW_PORTAL


# In the portal record: the squad of the won duel whose reward page is still open.
_FOUGHT = "fought"


def _tired_buff():
    """The `charBuff` id by which the client keeps an operator out of the squad."""
    grid = const_json_loader[ROGUELIKE_TOPIC_TABLE]["modules"]["rogue_6"]["gridZone"]
    return grid["moduleConsts"]["secretZoneDisableBuff"]


def _is_tired(char):
    return "charBuff" in char and _tired_buff() in char["charBuff"].copy()


def note_duel_squad(manager, current, node):
    if manager.node_type_name(node) != "DUEL":
        return
    journal = battle_journal(manager.request_json) or {}
    record = manager.player_data.extra_save.save_obj[RUN_PROGRESS][BLACKFLOW_PORTAL]
    fought, chars = {str(slot.get("charInstId")) for slot in journal.get("squad", ())}, current["troop"]["chars"]
    # An employed operator leaves after the battle, and the next recruit gets his id.
    record[_FOUGHT] = sorted(
        inst_id for inst_id in fought if inst_id in chars and chars[inst_id]["type"] != EMPLOY_CHAR_TYPE
    )


def tire_duel_squad(manager, current, node):
    """Mark the operators when the player is back on the map, where the client shows the message."""
    record = manager.player_data.extra_save.save_obj[RUN_PROGRESS][BLACKFLOW_PORTAL]
    chars = current["troop"]["chars"]
    tired = [inst_id for inst_id in record.pop(_FOUGHT, ()) if inst_id in chars]
    for inst_id in tired:
        char = chars[inst_id]
        char["charBuff"] = [*(char["charBuff"].copy() if "charBuff" in char else ()), _tired_buff()]
    if tired:
        manager.response.setdefault("pushMessage", []).append(
            {"path": "rlv2GotCharBuff", "payload": {"charList": tired, "buffId": _tired_buff()}}
        )


def rest_operators(manager, current):
    for _, char in current["troop"]["chars"]:
        if _is_tired(char):
            char["charBuff"] = [buff for buff in char["charBuff"].copy() if buff != _tired_buff()]


def squad_has_tired(current, squad):
    """Whether a battle request names a tired operator; the client leaves them out by itself."""
    slots = squad.get("slots") if isinstance(squad, dict) else squad
    chars = current["troop"]["chars"]
    inst_ids = {str(slot.get("charInstId")) for slot in slots or () if isinstance(slot, dict)}
    return any(inst_id in chars and _is_tired(chars[inst_id]) for inst_id in inst_ids)
