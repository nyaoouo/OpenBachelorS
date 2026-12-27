"""Official web content by way of a cache on disk: pages and replies as they are now, the last copy without a network."""
import asyncio
import json
import logging
import time
from pathlib import Path
from urllib.parse import quote

import httpx
from fastapi.responses import JSONResponse, Response

from ..const.filepath import ASSET_DIRPATH
from ..gacha.schedule import write_atomic
from .official import NO_STORE, OFFICIAL_CDN, OFFICIAL_WEBVIEW, fetch_official_static, rewrite_urls


logger = logging.getLogger(__name__)
CACHE = Path(ASSET_DIRPATH) / "webview"
HEADERS = {"User-Agent": "official-data-import/1.0"}
# The client gives a page 10 seconds.
SECONDS = 6
# So long a stored copy is not asked for again, and so long none is after a failure.
FRESH, QUIET = 300, 60
_quiet_until = 0


async def _fetch(url):
    reply = await fetch_official_static("GET", url, headers=HEADERS)
    reply.raise_for_status()
    return reply.content


async def cached_file(name):
    """A file of the official CDN; its name changes with its content, so a stored one stays right."""
    path = CACHE / "files" / name
    if path.is_file():
        return path.read_bytes()
    content = await _fetch(f"{OFFICIAL_CDN}/{quote(name)}")
    # A page asks for hundreds of files at once.
    await asyncio.to_thread(write_atomic, path, content)
    return content


async def _latest(address, path, check):
    """The content of an official address, None when it was never had; `check` raises for an incomplete one."""
    global _quiet_until
    stored, now = path.is_file(), time.time()
    if stored and (now < _quiet_until or now - path.stat().st_mtime < FRESH):
        return path.read_bytes()
    try:
        async with asyncio.timeout(SECONDS):
            content = await _fetch(OFFICIAL_WEBVIEW + address)
            await check(content)
    except (httpx.HTTPError, TimeoutError, ValueError) as error:
        logger.warning("Official web content unavailable (%s): %s", address, type(error).__name__)
        _quiet_until = now + QUIET
        return path.read_bytes() if stored else None
    write_atomic(path, content)
    return content


async def latest_page(address, check):
    return await _latest(address, CACHE / "pages" / (address.strip("/") + ".html"), check)


async def _check_reply(content):
    if json.loads(content)["code"] != 0:
        raise ValueError("refused")


async def _reply(address):
    return await _latest(address, CACHE / "api" / (quote(address.strip("/")) + ".json"), _check_reply)


async def latest_data(address):
    """`data` of a public reply of the official pages, None when it was never had."""
    content = await _reply(address)
    return None if content is None else json.loads(content)["data"]


async def pass_reply(address):
    """A public reply of the official pages for the page."""
    content = await _reply(address)
    if content is None:
        return JSONResponse({"code": 502, "msg": "暂时无法连接官方网站。", "data": None}, headers=NO_STORE)
    return Response(rewrite_urls(content), media_type="application/json", headers=NO_STORE)
