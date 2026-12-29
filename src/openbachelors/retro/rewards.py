"""Payment of one retro or story review reward item."""
from ..const.filepath import CHARACTER_TABLE
from ..util.const_json_loader import const_json_loader
from ..mission.missions import (
    ITEM_TABLE,
    full_potential_letter_char,
    grant_mission_reward,
    record_full_potential_letter,
)
from ..shop.gp import grant_furniture_reward
from ..push_message import message, push
from ..user.operator_reward import award_opening_activity_potential, award_opening_operator


def full_potential_letter_opens_on_receipt(player_data, item_id):
    """Whether a full-potential letter is used up on receipt because its operator is already at max potential."""
    char = full_potential_letter_char(player_data, item_id)
    if char is None:
        return False
    return char["potentialRank"] >= const_json_loader[CHARACTER_TABLE][char["charId"]]["maxPotentialLevel"]


def grant_retro_reward(player_data, item, items, timestamp, *, response=None):
    kind = item["type"]
    if kind == "CHAR":
        char_get = award_opening_operator(player_data, item["id"], timestamp)
        if not char_get["isNew"]:
            char = player_data["troop"]["chars"][str(char_get["charInstId"])]
            char_get["potent"] = {"delta": 0, "now": char["potentialRank"]}
        items.append({**item.copy(), "charGet": char_get})
    elif kind == "ACTIVITY_POTENTIAL":
        voucher = const_json_loader[ITEM_TABLE]["activityPotentialCharacters"][item["id"]]
        char_get = award_opening_activity_potential(player_data, voucher["charId"], timestamp)
        items.append({**item.copy(), "charGet": char_get})
    elif kind == "VOUCHER_FULL_POTENTIAL" and full_potential_letter_opens_on_receipt(player_data, item["id"]):
        record_full_potential_letter(player_data, item["id"], item["count"])
        items.append(item.copy())
        if response is not None:
            push(response, message("itemDestroyed", {"itemId": item["id"], "count": item["count"]}))
    elif kind in ("FURN", "UNI_COLLECTION"):
        grant_furniture_reward(player_data, item, timestamp)
        items.append(item.copy())
    else:
        grant_mission_reward(player_data, item, items)
