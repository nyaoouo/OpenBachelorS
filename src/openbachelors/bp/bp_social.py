from fastapi import APIRouter
from fastapi import Depends
from fastapi import HTTPException
from fastapi import Request

from ..const.json_const import true, false, null
from ..content.requests import require_opening_mode
from ..const.filepath import CONFIG_JSON, GAMEDATA_CONST, VERSION_JSON
from ..util.const_json_loader import const_json_loader
from ..util.faketime import faketime
from ..building.visit import receive_opening_social_point
from ..util.player_data import player_data_decorator
from ..social.friends import (
    FRIEND_ALIASES,
    delete_opening_friend,
    friend_and_sent_lists,
    friend_details,
    friend_ids,
    name_card_with_status,
    set_star_friends,
    social_context,
    sort_friends,
    process_opening_friend_request,
    send_opening_friend_request,
)


router = APIRouter()

opening_router = APIRouter(dependencies=[Depends(require_opening_mode)])

# Defensive bound on stored text; the client's own input limit is not known.
MAX_FRIEND_ALIAS_LENGTH = 64


def _friend_aliases(player_data):
    return player_data.extra_save.save_obj.get(FRIEND_ALIASES, {})


@router.post("/social/getSortListInfo")
@player_data_decorator
async def social_getSortListInfo(player_data, request: Request):
    request_json = await request.json()
    if player_data.is_opening:
        payload = request_json.get("param") or {}
        return sort_friends(player_data, request_json.get("type", 1), payload.get("nickName", ""))
    return {"result": []}


@router.post("/social/getFriendList")
@player_data_decorator
async def social_getFriendList(player_data, request: Request):
    request_json = await request.json()
    if player_data.is_opening:
        response = friend_details(player_data, request_json["idList"], "friends")
        aliases = _friend_aliases(player_data)
        response["friendAlias"] = [aliases.get(uid, "") for uid in response["resultIdList"]]
        return response
    return {"friends": [], "friendAlias": [], "resultIdList": []}


@opening_router.post("/social/searchPlayer")
@player_data_decorator
async def social_searchPlayer(player_data, request: Request):
    payload = await request.json()
    return friend_details(player_data, payload["idList"], "players")


@opening_router.post("/social/getNameCardWithStatus")
@player_data_decorator
async def social_getNameCardWithStatus(player_data, request: Request):
    payload = await request.json()
    return name_card_with_status(player_data, payload["uid"])


@opening_router.post("/social/getFriendRequestList")
@player_data_decorator
async def social_getFriendRequestList(player_data, request: Request):
    payload = await request.json()
    return friend_details(player_data, payload["idList"], "requestList")


@opening_router.post("/social/getFriendAndRequestSendList")
@player_data_decorator
async def social_getFriendAndRequestSendList(player_data, request: Request):
    response = friend_and_sent_lists(player_data)
    aliases = _friend_aliases(player_data)
    for friend in response["friendsList"]:
        friend["friendAlias"] = aliases.get(friend["uid"])
    return response


@opening_router.post("/social/sendFriendRequest")
@player_data_decorator
async def social_sendFriendRequest(player_data, request: Request):
    payload = await request.json()
    response = send_opening_friend_request(player_data, payload["friendId"])
    if response["result"] == 0:
        _friend_aliases(player_data).pop(payload["friendId"], None)
    return response


@opening_router.post("/social/processFriendRequest")
@player_data_decorator
async def social_processFriendRequest(player_data, request: Request):
    payload = await request.json()
    state, uid = social_context(player_data)
    accepts_pending = payload["action"] == 1 and [payload["friendId"], uid] in state["requests"]
    response = process_opening_friend_request(player_data, payload["friendId"], payload["action"])
    if accepts_pending and response["result"] == 0:
        _friend_aliases(player_data).pop(payload["friendId"], None)
    return response


@opening_router.post("/social/deleteFriend")
@player_data_decorator
async def social_deleteFriend(player_data, request: Request):
    payload = await request.json()
    _friend_aliases(player_data).pop(payload["friendId"], None)
    return delete_opening_friend(player_data, payload["friendId"])


@opening_router.post("/social/setFriendAlias")
@player_data_decorator
async def social_setFriendAlias(player_data, request: Request):
    try:
        payload = await request.json()
    except ValueError:
        payload = None
    friend_id, alias = (payload.get("friendId"), payload.get("alias")) if isinstance(payload, dict) else (None, None)
    if not isinstance(friend_id, str) or not isinstance(alias, str):
        raise HTTPException(status_code=400, detail="Invalid friend alias")
    if len(alias) > MAX_FRIEND_ALIAS_LENGTH:
        return {"result": 1}
    state, uid = social_context(player_data)
    if friend_id not in friend_ids(state, uid):
        return {"result": 6}
    aliases = player_data.extra_save.save_obj.setdefault(FRIEND_ALIASES, {})
    if alias:
        aliases[friend_id] = alias
    else:
        aliases.pop(friend_id, None)
    return {"result": 0}


@opening_router.post("/social/receiveSocialPoint")
@player_data_decorator
async def social_receiveSocialPoint(player_data, request: Request):
    return receive_opening_social_point(player_data, int(faketime()))


@router.post("/social/setAssistCharList")
@player_data_decorator
async def social_setAssistCharList(player_data, request: Request):
    request_json = await request.json()

    assist_char_list = request_json["assistCharList"]

    player_data["social"]["assistCharList"] = assist_char_list

    response = {}
    return response


@router.post("/social/setCardShowMedal")
@player_data_decorator
async def social_setCardShowMedal(player_data, request: Request):
    request_json = await request.json()
    social = player_data["social"]

    if "medalBoardList" in request_json:
        requested = request_json["medalBoardList"]
        limit_key = "friendNameCardShowMedalGroupCountLimit"
        consts = const_json_loader[GAMEDATA_CONST]
        if not isinstance(requested, list) or limit_key not in consts or len(requested) > consts[limit_key]:
            raise HTTPException(status_code=400, detail="Invalid medal board list")
        boards = [_requested_medal_board(item) for item in requested]
        social["medalBoardList"] = boards
        # The client falls back to the legacy board when the list is empty.
        social["medalBoard"] = boards[0] if boards else {"type": "EMPTY", "custom": None, "template": None}
    else:
        board = _requested_medal_board(request_json)
        social["medalBoard"] = board
        if "medalBoardList" in social:
            existing = social["medalBoardList"]
            boards = existing.copy() if existing is not None else []
            social["medalBoardList"] = _replace_legacy_medal_board(boards, board)
    return {}


def _medal_board_selection(board):
    if board.get("type") in (1, "CUSTOM"):
        return "CUSTOM", board.get("custom") or None
    if board.get("type") in (2, "TEMPLATE"):
        return "TEMPLATE", board.get("template") or None
    return None


def _replace_legacy_medal_board(boards, board):
    selection = _medal_board_selection(board)
    if selection is None:
        return boards[1:]
    others = [other for other in boards if _medal_board_selection(other) != selection]
    if len(others) == len(boards):
        # A new legacy choice replaces the first slot. A selected board moves there.
        others = boards[1:]
    return [board, *others]


def _requested_medal_board(payload):
    if not isinstance(payload, dict):
        raise HTTPException(status_code=400, detail="Invalid medal board")
    kind = payload.get("type")
    custom = payload.get("customIndex")
    template = payload.get("templateGroup")
    if type(kind) not in (int, str) or kind not in (0, 1, 2, "EMPTY", "CUSTOM", "TEMPLATE"):
        raise HTTPException(status_code=400, detail="Invalid medal board type")
    if (custom is not None and not isinstance(custom, str)) or (
        template is not None and not isinstance(template, str)
    ):
        raise HTTPException(status_code=400, detail="Invalid medal board selection")
    return {"type": kind, "custom": custom, "template": template}


@router.post("/social/setStarFriendList")
@player_data_decorator
async def social_setStarFriendList(player_data, request: Request):
    request_json = await request.json()
    if player_data.is_opening:
        return set_star_friends(player_data, request_json["idList"])
    response = {
        "result": 0,
        "newIdList": [],
    }
    return response


router.include_router(opening_router)
