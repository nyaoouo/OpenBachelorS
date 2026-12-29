from hashlib import sha256
import json

from fastapi import APIRouter
from fastapi import Request
from fastapi.responses import JSONResponse

from ..const.json_const import true, false, null
from ..const.filepath import CONFIG_JSON, GAMEDATA_CONST, VERSION_JSON
from ..util.const_json_loader import const_json_loader
from ..util.faketime import faketime
from ..util.helper import get_username_by_token
from ..user.ap import ApRecoveryError, buy_ap, use_ap_supplies
from ..char_build.handbook import claim_team_collection_reward
from ..depot.item_use import ItemUseError, consume_opening_consumable
from ..mission.missions import OPENING_RENAME_CARD_IDS
from ..user.profile_cosmetics import player_owns_opening_cosmetic
from ..shop.cash import find_opening_cash_checkout, paid_amount_and_name
from ..social.friends import get_opening_public_uid
from ..util.player_data import (
    is_opening_mode,
    player_data_decorator,
    serialize_legacy_player_request,
)


router = APIRouter()


@router.post("/user/receiveTeamCollectionReward")
@player_data_decorator
async def user_receiveTeamCollectionReward(player_data, request: Request):
    if not player_data.is_opening:
        return JSONResponse({"detail": "Not Found"}, status_code=404)
    payload = await request.json()
    return {"items": claim_team_collection_reward(player_data, payload.get("rewardId"))}


@router.post("/user/pay/order/v2/create/app_product")
async def user_pay_order_v2_create_app_product(request: Request):
    if not is_opening_mode():
        return JSONResponse({"detail": "Not Found"}, status_code=404)
    payload = await request.json() if await request.body() else {}
    order_id = payload.get("outOrderId")
    if order_id is None:
        order_id = payload.get("orderId")
    checkout = await find_opening_cash_checkout(payload.get("token"), order_id)
    if checkout is None:
        return {"status": 101, "msg": "未找到该本地订单", "data": None, "type": "A"}

    order_id, order = checkout
    amount, name = paid_amount_and_name(order)
    return {
        # The Android SDK acknowledges 116 as already paid without opening checkout.
        "status": 116,
        "msg": "本地模拟充值已到账",
        "type": "A",
        "data": {
            "orderId": order_id,
            "amount": amount,
            "productName": name,
            "payState": 3,
        },
    }


@router.post("/user/auth/v1/token_by_phone_password")
@router.post("/user/auth/v2/token_by_phone_code")
async def user_auth_v1_token_by_phone_password(request: Request):
    request_json = await request.json()

    phone = request_json["phone"]

    response = {"data": {"token": phone}, "msg": "OK", "status": 0, "type": "A"}
    return response


@router.get("/user/info/v1/basic")
async def user_info_v1_basic(request: Request):
    token = request.query_params.get("token", "")
    username = get_username_by_token(token)
    # Android keys quick switch by hgId. The login name stays fixed when the public UID changes.
    hg_id = "123456789"
    if is_opening_mode():
        hg_id = str(10**14 + int.from_bytes(sha256(username.encode()).digest()[:6], "big"))
    response = {
        "data": {
            "hgId": hg_id,
            "phone": username,
            "email": null,
            "identityNum": "123456789",
            "identityName": "123456789",
            "isMinor": false,
            "isLatestUserAgreement": true,
        },
        "msg": "OK",
        "status": 0,
        "type": "A",
    }
    return response


@router.post("/user/oauth2/v2/grant")
async def user_oauth2_v2_grant(request: Request):
    request_json = await request.json()

    token = request_json["token"]
    uid = get_opening_public_uid(get_username_by_token(token)) if is_opening_mode() else "123456789"
    response = {
        "data": {"uid": uid, "code": token},
        "msg": "OK",
        "status": 0,
        "type": "A",
    }
    return response


@router.post("/user/online/v1/loginout")
async def user_online_v1_loginout(request: Request):
    request_json = await request.json()

    response = {"msg": "OK", "status": 0, "type": "A"}
    return response


@router.post("/user/info/v1/logout")
async def user_info_v1_logout(request: Request):
    request_json = await request.json()

    response = {"msg": "OK", "status": 0, "type": "A"}
    return response


@router.post("/user/info/v1/update_agreement")
async def user_info_v1_update_agreement(request: Request):
    request_json = await request.json()

    response = {"msg": "OK", "status": 0, "type": "A"}
    return response


@router.post("/user/changeAvatar")
@player_data_decorator
async def user_changeAvatar(player_data, request: Request):
    avatar = await request.json()
    if player_data.is_opening:
        avatar_type = avatar.get("type")
        avatar_id = avatar.get("id")
        if avatar_type == "ASSISTANT":
            status = player_data["status"]
            # The client submits the displayed secretary skin for the follow-assistant option.
            if avatar_id and "secretarySkinId" in status and avatar_id == status["secretarySkinId"]:
                avatar_id = "avatar_ass_01"
                avatar["id"] = avatar_id
        assistant = avatar_type == "ASSISTANT" and avatar_id == "avatar_ass_01"
        selectable = (avatar_type == "ICON" or assistant) and player_owns_opening_cosmetic(
            player_data, "PLAYER_AVATAR", avatar_id, allow_assistant=assistant
        )
        if not selectable:
            return JSONResponse(
                {
                    "code": 5847, "msg": "invalid parameter",
                    "info": "avatar is unavailable", "message": "server error",
                },
                status_code=400,
            )

    player_data["status"]["avatar"] = avatar

    response = {}
    return response


@router.post("/user/changeResume")
@player_data_decorator
async def user_changeResume(player_data, request: Request):
    request_json = await request.json()

    resume = request_json["resume"]

    player_data["status"]["resume"] = resume

    response = {}
    return response


@router.post("/user/exchangeDiamondShard")
@player_data_decorator
async def user_exchangeDiamondShard(player_data, request: Request):
    payload = await request.json()
    count = payload.get("count") if isinstance(payload, dict) else None
    if type(count) is not int or count <= 0:
        return JSONResponse({"result": 1, "errMsg": "兑换数量无效"})

    status = player_data["status"]
    if status["androidDiamond"] < count or status["iosDiamond"] < count:
        return JSONResponse({"result": 1, "errMsg": "剩余源石无法兑换合成玉"})

    rate = const_json_loader[GAMEDATA_CONST]["diamondToShdRate"]
    status["androidDiamond"] -= count
    status["iosDiamond"] -= count
    status["diamondShard"] += count * rate
    return {}


@router.post("/user/buyAp")
@serialize_legacy_player_request
@player_data_decorator
async def user_buyAp(player_data, request: Request):
    response = {"result": 0}
    try:
        buy_ap(player_data, int(faketime()), response)
    except ApRecoveryError as error:
        return JSONResponse({"result": 1, "errMsg": str(error)})
    return response


@router.post("/user/useItem")
@router.post("/user/useItems")
@serialize_legacy_player_request
@player_data_decorator
async def user_useItems(player_data, request: Request):
    payload = await request.json()
    if request.url.path == "/user/useItem":
        items = [payload]
    else:
        items = payload.get("items") if isinstance(payload, dict) else None
    response = {"items": []}
    try:
        use_ap_supplies(player_data, items, int(faketime()), response)
    except ApRecoveryError as error:
        return JSONResponse({"result": 1, "errMsg": str(error), "items": []})
    return response


@router.post("/user/login")
@router.post("/user/quick-login")
@router.post("/user/detail")
async def user_login(request: Request):
    request_json = await request.json()

    token = request_json.get("Token", "")

    if not token:
        authorization_obj = json.loads(request.headers.get("Authorization"))
        token = authorization_obj["Head"]["Token"]

    username = get_username_by_token(token)

    response = {
        "Code": 200,
        "Data": {
            "AgeVerifyMethod": 0,
            "IsNew": 0,
            "Destroy": null,
            "IsTestAccount": false,
            "Keys": [
                {
                    "ID": "123456789",
                    "Type": "yostar",
                    "Key": "123456789",
                    "NickName": username,
                    "CreatedAt": 1700000000,
                }
            ],
            "ServerNowAt": 1700000000,
            "UserInfo": {
                "ID": "123456789",
                "UID2": 0,
                "PID": "US-ARKNIGHTS",
                "Token": token,
                "Birthday": "",
                "RegChannel": "googleplay",
                "TransCode": "",
                "State": 1,
                "DeviceID": "",
                "CreatedAt": 1700000000,
            },
            "Yostar": {
                "ID": "123456789",
                "Country": "US",
                "Nickname": "Bachelor",
                "Picture": "",
                "State": 1,
                "AgreeAd": 0,
                "CreatedAt": 1700000000,
            },
        },
        "Msg": "OK",
    }
    return response


@router.post("/user/agreement/confirm")
async def user_agreement_confirm(request: Request):
    request_json = await request.json()

    response = {"Code": 200, "Data": {}, "Msg": "OK"}
    return response


@router.post("/user/bindNickName")
@player_data_decorator
async def user_bindNickName(player_data, request: Request):
    if not player_data.is_opening:
        return JSONResponse({"detail": "Not Found"}, status_code=404)

    payload = await request.json()
    nickname = payload.get("nickName") if isinstance(payload, dict) else None
    if not isinstance(nickname, str) or not nickname.strip():
        return JSONResponse({"result": 1})

    status = player_data["status"]
    if status["nickName"] and status["nickName"] != nickname:
        return JSONResponse({"result": 4})

    # Resend the nickname delta if the original reply was lost.
    status["nickName"] = nickname
    return {"result": 0}


@router.post("/user/useRenameCard")
@player_data_decorator
async def user_useRenameCard(player_data, request: Request):
    request_json = await request.json()
    if player_data.is_opening:
        nickname = request_json.get("nickName") if isinstance(request_json, dict) else None
        if not isinstance(nickname, str) or not nickname.strip():
            return JSONResponse({"result": 1, "errMsg": "昵称无效"})

        item_id = request_json.get("itemId")
        inst_id = request_json.get("instId")
        if (
            not isinstance(item_id, str) or item_id not in OPENING_RENAME_CARD_IDS
            or type(inst_id) is not int
        ):
            return JSONResponse({"result": 1, "errMsg": "改名卡实例无效"})
        try:
            consume_opening_consumable(player_data, item_id, inst_id, 1, int(faketime()))
        except ItemUseError as error:
            return JSONResponse({"result": 1, "errMsg": str(error)})

    player_data["status"]["nickName"] = request_json["nickName"]

    response = {
        "result": 0,
    }
    return response
