import base64
import hashlib
import logging
import re
from pathlib import Path

from fastapi import APIRouter, HTTPException
from fastapi.responses import HTMLResponse, JSONResponse

from ..util.opening_gacha_log import load_gacha_log
from ..util.web_player import WebPlayerError, resolve_web_player, web_player_error_response


logger = logging.getLogger(__name__)
router = APIRouter()
admin_router = APIRouter(include_in_schema=False)
GACHA_PAGE = Path(__file__).resolve().parents[1] / "web" / "admin-web" / "app" / "gacha.html"
NO_STORE = {"Cache-Control": "no-store"}
PAGE_HEADERS = {**NO_STORE, "Referrer-Policy": "no-referrer", "X-Content-Type-Options": "nosniff"}
PAGE_SCRIPT = re.compile(rb'<script(?: type="module")?>(.*?)</script>', re.DOTALL)
PAGE_POLICY = (
    "default-src 'none'; script-src {scripts}; style-src 'unsafe-inline'; img-src data: https://web.hycdn.cn; "
    "connect-src 'self'; base-uri 'none'; form-action 'none'; frame-ancestors 'none'"
)


def page_policy(page):
    hashes = [
        "'sha256-" + base64.b64encode(
            hashlib.sha256(text.replace(b"\r\n", b"\n").replace(b"\r", b"\n")).digest()
        ).decode("ascii") + "'"
        for text in PAGE_SCRIPT.findall(page)
    ]
    return PAGE_POLICY.format(scripts=" ".join(hashes) or "'none'")


@router.get("/gacha", include_in_schema=False)
async def gacha_page():
    try:
        page = GACHA_PAGE.read_bytes() if GACHA_PAGE.is_file() else None
    except FileNotFoundError:
        page = None
    if page is None:
        return JSONResponse(
            status_code=404,
            content={"detail": "此版本未包含寻访记录页面。", "code": "not_built"},
            headers=NO_STORE,
        )
    return HTMLResponse(page, headers={**PAGE_HEADERS, "Content-Security-Policy": page_policy(page)})


@router.get("/gacha/records", include_in_schema=False)
async def gacha_records(u8_token: str | None = None, pool_id: str | None = None):
    try:
        return JSONResponse(await load_gacha_log(resolve_web_player(u8_token), pool_id), headers=NO_STORE)
    except WebPlayerError as error:
        return web_player_error_response(error)
    except FileNotFoundError:
        return web_player_error_response(WebPlayerError("no_save"))


@admin_router.get("/api/players/{player_id}/gacha-log")
async def player_gacha_log(player_id: str):
    try:
        return await load_gacha_log(player_id, None)
    except FileNotFoundError as error:
        raise HTTPException(status_code=404, detail="找不到此玩家的开荒存档。") from error
