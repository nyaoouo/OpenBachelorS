"""Serves the official pages and their files."""
import asyncio
import logging
import re
from functools import partial
from pathlib import Path

import httpx
from fastapi import APIRouter
from fastapi.responses import HTMLResponse, Response

from . import PAGES
from .cache import cached_file, latest_page
from .official import ASSETS, NO_STORE, plain_page, rewrite_urls


logger = logging.getLogger(__name__)
router = APIRouter(include_in_schema=False)
ASSET = re.compile(r"(?:(?:_(?:dev|staging)/)?arknights|static/js|webview/static/fonts)/[\w@.#/-]+", re.ASCII)
# The scripts and styles a page names; without one of them it stays blank and never sends `ready`.
PARTS = re.compile(rb'"https://web\.hycdn\.cn/([\w@./-]+\.(?:css|js))"')
MEDIA_TYPES = {
    ".css": "text/css", ".gif": "image/gif", ".ico": "image/x-icon", ".jpeg": "image/jpeg", ".jpg": "image/jpeg",
    ".js": "text/javascript", ".otf": "font/otf", ".png": "image/png", ".svg": "image/svg+xml", ".ttf": "font/ttf",
    ".webp": "image/webp", ".woff": "font/woff", ".woff2": "font/woff2",
}
PAGE_POLICY = (
    "default-src 'none'; script-src 'self' 'unsafe-inline'; style-src 'self' 'unsafe-inline'; "
    "img-src 'self' data:; font-src 'self' data:; connect-src 'self'; base-uri 'none'; form-action 'none'"
)


async def _load_parts(content):
    names = {name.decode() for name in PARTS.findall(content)}
    if not names:
        raise ValueError("not an official page")
    await asyncio.gather(*(cached_file(name) for name in names))


async def _page(page):
    content = await latest_page(page.id, _load_parts)
    if content is None:
        return HTMLResponse(plain_page(
            page.title, "暂时无法从官方网站载入此页面，请检查本地服务器所在设备能否访问网络，然后重新打开。",
        ), headers=NO_STORE)
    return HTMLResponse(rewrite_urls(content), headers={**NO_STORE, "Content-Security-Policy": PAGE_POLICY})


@router.get(ASSETS + "/{name:path}")
async def webview_asset(name: str):
    media_type = MEDIA_TYPES.get(Path(name).suffix)
    if media_type is None or not ASSET.fullmatch(name) or {"", ".", ".."}.intersection(name.split("/")):
        return Response(status_code=404, headers=NO_STORE)
    try:
        content = await cached_file(name)
    except httpx.HTTPError as error:
        logger.warning("Official web file unavailable (%s): %s", name, type(error).__name__)
        return Response(status_code=502, headers=NO_STORE)
    if media_type in ("text/css", "text/javascript"):
        content = rewrite_urls(content)
    return Response(content, media_type=media_type, headers=NO_STORE)


def mount(app):
    """Add the pages, their APIs and the files they share."""
    app.include_router(router)
    for page in PAGES:
        app.add_api_route(page.id, partial(_page, page), response_class=HTMLResponse, include_in_schema=False)
        app.include_router(page.router)
