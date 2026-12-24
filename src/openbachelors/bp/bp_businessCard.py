from fastapi import APIRouter
from fastapi import Request
from fastapi.responses import JSONResponse

from ..const.json_const import true, false, null
from ..const.filepath import CONFIG_JSON, VERSION_JSON, ASSIST_JSON
from ..util.const_json_loader import const_json_loader
from ..user.profile_cosmetics import (
    opening_cosmetic_catalog,
    player_owns_opening_cosmetic,
)
from ..util.player_data import player_data_decorator
from ..social.friends import get_opening_friend_card
from ..util.helper import (
    get_friend_uid_from_assist_lst_idx,
    get_assist_lst_idx_from_friend_uid,
    get_friend_uid_from_assist_lst_idx_ext,
    get_assist_lst_idx_from_friend_uid_ext,
)
from ..util.assist_ext import (
    build_assist_char_obj,
    profession_lst,
    profession_assist_lst_dict,
)

router = APIRouter()

NAME_CARD_COMPONENT = 1
NAME_CARD_SELECTION = 2
NAME_CARD_DISPLAY = 4
NAME_CARD_TEMPLATE = 8


@router.post("/businessCard/getOtherPlayerNameCard")
@player_data_decorator
async def businessCard_getOtherPlayerNameCard(player_data, request: Request):
    request_json = await request.json()

    friend_uid = request_json["uid"]
    if player_data.is_opening:
        card = get_opening_friend_card(player_data, friend_uid)
        if card is not None:
            return {"nameCard": card}

    if const_json_loader[CONFIG_JSON]["assist_ext"]:
        profession_idx, assist_lst_idx = get_assist_lst_idx_from_friend_uid_ext(
            friend_uid
        )
        profession = profession_lst[profession_idx]
        assist_lst = profession_assist_lst_dict[profession].copy()
    else:
        assist_lst_idx = get_assist_lst_idx_from_friend_uid(friend_uid)
        assist_lst = const_json_loader[ASSIST_JSON]["assist_lst"].copy()
    assist_char_id = assist_lst[assist_lst_idx]
    assist_char_obj = build_assist_char_obj(player_data, assist_char_id)

    response = {
        "nameCard": {
            "nickName": "Undergraduate",
            "nickNumber": "1234",
            "uid": friend_uid,
            "registerTs": 1700000000,
            "mainStageProgress": null,
            "charCnt": 0,
            "skinCnt": 0,
            "secretary": "char_002_amiya",
            "secretarySkinId": "char_002_amiya#1",
            "resume": "",
            "teamV2": {},
            "level": 120,
            "avatarId": "0",
            "avatar": {"type": "ICON", "id": "avatar_def_01"},
            "assistCharList": [assist_char_obj, null, null],
            "medalBoard": {"type": "EMPTY", "custom": null, "template": null},
            "medalBoardList": [],
            "nameCardStyle": {
                "componentOrder": ["module_sign", "module_assist", "module_medal"],
                "skin": {"selected": "nc_rhodes_default", "state": {}, "tmpl": {}},
                "misc": {"showDetail": true, "showBirthday": false},
            },
        }
    }
    return response


def _name_card_edit_error(info):
    return JSONResponse(
        {"code": 5847, "msg": "invalid parameter", "info": info, "message": "server error"},
        status_code=400,
    )


@router.post("/businessCard/editNameCard")
@player_data_decorator
async def businessCard_editNameCard(player_data, request: Request):
    request_json = await request.json()

    request_content = request_json["content"]

    skin_id = request_content["skinId"]
    component_order = request_content["component"]
    misc = request_content["misc"]

    if player_data.is_opening:
        flag = request_json.get("flag")
        if type(flag) is not int:
            return _name_card_edit_error("invalid name card edit flag")
        if flag & (NAME_CARD_SELECTION | NAME_CARD_TEMPLATE):
            if not player_owns_opening_cosmetic(player_data, "NAME_CARD_SKIN", skin_id):
                return _name_card_edit_error("name card is unavailable")
        if flag & NAME_CARD_TEMPLATE:
            skin = opening_cosmetic_catalog("NAME_CARD_SKIN")[skin_id]
            template = request_content.get("skinTmpl")
            if (
                not skin["canChangeTmpl"]
                or type(template) is not int
                or not 0 <= template < skin["skinTmplCnt"]
            ):
                return _name_card_edit_error("invalid name card template")
    else:
        flag = NAME_CARD_SELECTION | NAME_CARD_COMPONENT | NAME_CARD_DISPLAY
        if skin_id is not None:
            flag |= request_json["flag"] & NAME_CARD_TEMPLATE

    if skin_id is not None and flag & NAME_CARD_SELECTION:
        player_data["nameCardStyle"]["skin"]["selected"] = skin_id
    if skin_id is not None and flag & NAME_CARD_TEMPLATE:
        player_data["nameCardStyle"]["skin"]["tmpl"][skin_id] = request_content["skinTmpl"]

    if component_order is not None and flag & NAME_CARD_COMPONENT:
        player_data["nameCardStyle"]["componentOrder"] = component_order

    if misc is not None and flag & NAME_CARD_DISPLAY:
        player_data["nameCardStyle"]["misc"]["showDetail"] = bool(misc["showDetail"])
        player_data["nameCardStyle"]["misc"]["showBirthday"] = bool(
            misc["showBirthday"]
        )

    response = {}
    return response
