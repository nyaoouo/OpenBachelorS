from typing import Literal
from urllib.parse import unquote

from fastapi.responses import JSONResponse

from ..admin.players import existing_player_path
from .helper import get_username_by_token
from .player_data import is_opening_mode


WebPlayerCode = Literal["not_opening", "no_token", "no_save"]
ERRORS = {
    "not_opening": (404, "本地服未开启开荒存档模式。"),
    "no_token": (401, "未登录，请从游戏或网页后台打开。"),
    "no_save": (404, "未找到该开荒存档。"),
}


class WebPlayerError(Exception):
    def __init__(self, code: WebPlayerCode) -> None:
        self.code = code
        self.status, self.message = ERRORS[code]
        super().__init__(self.message)


def resolve_web_player(u8_token: object) -> str:
    if not is_opening_mode():
        raise WebPlayerError("not_opening")
    if not isinstance(u8_token, str) or not u8_token:
        raise WebPlayerError("no_token")
    try:
        player_id = get_username_by_token(u8_token)
        path = existing_player_path(player_id)
        found = path.is_file() and path.resolve(strict=True).parent.name == path.parent.name
    except (UnicodeEncodeError, FileNotFoundError, OSError):
        found = False
    if not found:
        raise WebPlayerError("no_save")
    return player_id


def web_token_for_player(player_id: object) -> str | None:
    if not isinstance(player_id, str) or not player_id:
        return None
    token = unquote(player_id)
    try:
        return token if get_username_by_token(token) == player_id else None
    except UnicodeEncodeError:
        return None


def web_player_error_response(error: WebPlayerError) -> JSONResponse:
    return JSONResponse(
        status_code=error.status,
        content={"detail": error.message, "code": error.code},
        headers={"Cache-Control": "no-store"},
    )
