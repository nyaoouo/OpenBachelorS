from .const_json_loader import ConstJson, const_json_loader
from ..const.filepath import CHARACTER_TABLE
from .helper import convert_char_obj_to_assist_char_obj, get_char_num_id
from .player_data import char_id_lst, player_data_template

profession_lst = ConstJson(
    [
        "PIONEER",
        "WARRIOR",
        "TANK",
        "SNIPER",
        "CASTER",
        "MEDIC",
        "SUPPORT",
        "SPECIAL",
    ]
)


def build_profession_assist_lst_dict():
    profession_char_id_lst_dict = {}

    for i, profession in profession_lst:
        profession_char_id_lst_dict[profession] = []

    character_table = const_json_loader[CHARACTER_TABLE]

    for i, char_id in char_id_lst:
        if character_table[char_id]["rarity"] != "TIER_6":
            continue

        profession = character_table[char_id]["profession"]

        profession_char_id_lst_dict[profession].append(char_id)

    return ConstJson(profession_char_id_lst_dict)


profession_assist_lst_dict = build_profession_assist_lst_dict()


def build_assist_char_obj(player_data, char_id):
    source = player_data_template if player_data.is_opening else player_data
    char_num_id = get_char_num_id(char_id)
    char_obj = source["troop"]["chars"][str(char_num_id)].copy()
    convert_char_obj_to_assist_char_obj(char_obj)
    return char_obj


def squad_assist(player_data, char_id, uid):
    """The virtual player's support card for a requested operator."""
    return {
        "uid": uid, "aliasName": None, "nickName": "Undergraduate", "nickNumber": "1234",
        "level": 120, "avatarId": "0", "avatar": {"type": "ICON", "id": "avatar_def_01"},
        "lastOnlineTime": 1700000000, "assistCharList": [build_assist_char_obj(player_data, char_id), None, None],
        "powerScore": 0, "isFriend": True, "canRequestFriend": False, "assistSlotIndex": 0,
    }
