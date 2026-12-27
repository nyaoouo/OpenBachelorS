"""act3autochess 卫戍协议:规程: the web page 协议数据库, official texts with the read marks of our accounts."""
import json
from urllib.parse import quote

from fastapi import APIRouter, Request
from fastapi.responses import JSONResponse

from ...admin.players import existing_player_path
from ...util.profile_store import write_opening_profile
from ...util.web_player import WebPlayerError, resolve_web_player
from ...webview.base import WebPage
from ...webview.cache import latest_data, pass_reply
from ...webview.official import NO_STORE


PATH = "/autoChess/updateLog"
API = PATH + "/api"
# What each readType of the page marks as read.
READ_TYPES = {
    "ENTRY": ("game-wiki", "update-log"),
    "GAME_WIKI_TAB": ("game-wiki",), "GAME_WIKI_ITEM": ("game-wiki",),
    "UPDATE_LOG_TAB": ("update-log",), "UPDATE_LOG_ITEM": ("update-log",),
}

router = APIRouter(prefix=API, include_in_schema=False)


async def _ids(kind):
    listed = [await latest_data(f"{API}/{part}/list") for part in READ_TYPES[kind]]
    return [row["id"] for data in listed if data for row in data["list"]]


def _reply(data):
    return JSONResponse({"code": 0, "data": data, "msg": ""}, headers=NO_STORE)


def _marks_path(token):
    """Where the account keeps what it has read, None without a save."""
    try:
        return existing_player_path(resolve_web_player(token)).parent / "webview" / "auto_chess_update_log.json"
    except WebPlayerError:
        return None


def _marks(path):
    """{readType: ids read}"""
    return json.loads(path.read_text(encoding="utf-8")) if path is not None and path.is_file() else {}


async def _unread(marks, kind):
    return not set(await _ids(kind)) <= set(marks.get(kind, ()))


@router.get("/user-notice")
async def update_log_user_notice(u8_token: str | None = None):
    path = _marks_path(u8_token)
    return _reply({"redDot": path is not None and await _unread(_marks(path), "ENTRY")})


@router.post("/login")
async def update_log_login():
    # Without a login the page shows no text at all.
    return _reply({})


@router.get("/user-notice-web")
async def update_log_user_notice_web(request: Request):
    path = _marks_path(request.headers.get("x-role-token"))
    marks = _marks(path)

    async def rows(kind):
        read = marks.get(kind, ())
        return [{"id": row, "redDot": path is not None and row not in read} for row in await _ids(kind)]

    return _reply({
        "gameWikiRedDot": path is not None and await _unread(marks, "GAME_WIKI_TAB"),
        "updateLogRedDot": path is not None and await _unread(marks, "UPDATE_LOG_TAB"),
        "gameWikiList": await rows("GAME_WIKI_ITEM"), "updateLogList": await rows("UPDATE_LOG_ITEM"),
    })


@router.post("/user-notice-read")
async def update_log_user_notice_read(request: Request):
    read = (await request.json())["list"]
    path = _marks_path(request.headers.get("x-role-token"))
    if path is not None:
        marks = _marks(path)
        for row in read:
            kind = row["readType"]
            ids = [row["id"]] if "id" in row else await _ids(kind)
            marks[kind] = sorted({*marks.get(kind, ()), *ids})
        write_opening_profile(path, marks)
    return _reply({})


@router.get("/{part}/list")
async def update_log_list(part: str):
    return await pass_reply(f"{API}/{part}/list")


@router.get("/{part}/detail")
async def update_log_detail(part: str, id: str):
    return await pass_reply(f"{API}/{part}/detail?id={quote(id)}")


ENTRY = WebPage(id=PATH, title="协议数据库", router=router)
