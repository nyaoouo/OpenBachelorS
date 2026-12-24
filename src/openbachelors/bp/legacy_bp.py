from fastapi import APIRouter
from fastapi import Request
from fastapi.responses import JSONResponse

from ..const.json_const import true, false, null
from ..const.filepath import CONFIG_JSON, VERSION_JSON
from ..util.const_json_loader import const_json_loader
from ..user.profile_cosmetics import player_owns_opening_cosmetic
from ..util.player_data import player_data_decorator
from ..util.helper import get_char_id_from_skin_id

router = APIRouter()


@router.post("/user/changeSecretary")
@player_data_decorator
async def user_changeSecretary(player_data, request: Request):
    request_json = await request.json()

    skin_id = request_json["skinId"]
    # broken (by amiya)
    char_id = get_char_id_from_skin_id(skin_id)

    player_data["status"] = {
        "secretary": char_id,
        "secretarySkinId": skin_id,
        "secretarySkinSp": bool(request_json.get("skinSp")),
    }

    response = {}
    return response


def _unavailable_home_cosmetic(info):
    return JSONResponse(
        {"code": 5847, "msg": "invalid parameter", "info": info, "message": "server error"},
        status_code=400,
    )


@router.post("/background/setBackground")
@player_data_decorator
async def background_setBackground(player_data, request: Request):
    request_json = await request.json()
    background_id = request_json.get("bgID") if player_data.is_opening else request_json["bgID"]
    if player_data.is_opening and not player_owns_opening_cosmetic(
        player_data, "HOME_BACKGROUND", background_id
    ):
        return _unavailable_home_cosmetic("background is unavailable")

    player_data["background"]["selected"] = background_id

    response = {}
    return response


@router.post("/homeTheme/change")
@player_data_decorator
async def homeTheme_change(player_data, request: Request):
    request_json = await request.json()
    theme_id = request_json.get("themeId") if player_data.is_opening else request_json["themeId"]
    if player_data.is_opening and not player_owns_opening_cosmetic(
        player_data, "HOME_THEME", theme_id
    ):
        return _unavailable_home_cosmetic("home theme is unavailable")

    player_data["homeTheme"]["selected"] = theme_id

    response = {}
    return response
