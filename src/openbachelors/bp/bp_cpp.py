import asyncio
import json
import mimetypes
import re
import threading
from pathlib import Path

from fastapi import APIRouter, Request
from fastapi.responses import FileResponse, JSONResponse, RedirectResponse, Response

from ..const import region
from ..util import cpp_details, cpp_tables
from ..util.admin_players import get_player_snapshot
from ..util.cpp_matrix import build_effective_matrix, split_stage_ids
from ..util.cpp_player_export import export_skland
from ..util.cpp_tables import CppDataUnavailable
from ..util.faketime import faketime
from ..util.player_data import is_opening_mode
from ..util.web_player import WebPlayerError, resolve_web_player, web_player_error_response


router = APIRouter()
CPP_APP_ROOT = Path(__file__).resolve().parents[1] / "web" / "cpp" / "app"
CONTAINERS = {cpp_tables.CONTAINER_NAME: cpp_tables, cpp_details.CONTAINER_NAME: cpp_details}
NO_STORE = {"Cache-Control": "no-store"}
NO_CACHE = {"Cache-Control": "no-cache"}
ASSET_CACHE = {"Cache-Control": "public, max-age=31536000, immutable"}
DRIVE = re.compile(r"[A-Za-z]:")
MEDIA_TYPES = {
    ".js": "text/javascript", ".mjs": "text/javascript", ".css": "text/css", ".json": "application/json",
    ".html": "text/html", ".svg": "image/svg+xml", ".wasm": "application/wasm",
}
ERRORS = {
    "unsupported_region": "本地服不是国服数据，Closure++ 数据不可用。",
    "unknown_container": "未知的数据容器。",
    "missing_source": "缺少游戏数据文件。",
    "not_built": "此版本未包含 Closure++。",
    "not_found": "未找到。",
}
body_locks = {name: threading.Lock() for name in CONTAINERS}
encoded_bodies = {}


class OutsideRoot(Exception):
    pass


def error_response(code):
    return JSONResponse({"detail": ERRORS[code], "code": code}, status_code=404, headers=NO_STORE)


def encode_json(body):
    return json.dumps(body, ensure_ascii=False, allow_nan=False, separators=(",", ":")).encode("utf-8")


def json_response(body, headers):
    return Response(body, media_type="application/json", headers=headers)


def obs_denied():
    if not is_opening_mode():
        return web_player_error_response(WebPlayerError("not_opening"))
    if region.GAME_REGION != region.GameRegion.GAME_REGION_CN:
        return error_response("unsupported_region")
    return None


def url_parts(path):
    if path.startswith("/") or "\\" in path or "\0" in path:
        return None
    parts = [part for part in path.split("/") if part]
    if any(part in {".", ".."} for part in parts) or (parts and DRIVE.match(parts[0])):
        return None
    return parts


def find_file(parts):
    # A colon cannot occur in a built file name (a profile name may carry one).
    if not parts or any(":" in part for part in parts):
        return None
    root = CPP_APP_ROOT.resolve()
    try:
        target = (root / Path(*parts)).resolve()
        if not target.is_relative_to(root):
            raise OutsideRoot
        return target if target.is_file() else None
    except (OSError, ValueError):
        return None


def send_file(target, headers):
    media_type = MEDIA_TYPES.get(target.suffix.lower()) or mimetypes.guess_type(target.name)[0]
    return FileResponse(target, media_type=media_type, headers=headers)


def container_body(name):
    module = CONTAINERS[name]
    version_id = module.header()["version"]["id"]
    with body_locks[name]:
        cached = encoded_bodies.get(name)
        if cached is None or cached[0] != version_id:
            data = module.container()
            cached = encoded_bodies[name] = (data["version"]["id"], encode_json(data))
        return cached[1]


def header_body(name):
    return encode_json(CONTAINERS[name].header())


def stages_body(snapshot, now):
    playable, unplayable = split_stage_ids(snapshot, now)
    return encode_json({
        "playable": playable,
        "unplayable": unplayable,
        "obs": {"faketime": now, "stages": len(playable) + len(unplayable), "playable": len(playable)},
    })


async def container_route(name, build):
    if (denied := obs_denied()) is not None:
        return denied
    if name not in CONTAINERS:
        return error_response("unknown_container")
    try:
        body = await asyncio.to_thread(build, name)
    except CppDataUnavailable as exc:
        return error_response(exc.code)
    return json_response(body, NO_CACHE)


@router.get("/cpp")
async def cpp_root(request: Request):
    query = request.url.query
    return RedirectResponse("/cpp/" + (f"?{query}" if query else ""), status_code=307)


@router.get("/cpp/obs/data/versions/{name}.version.json")
async def cpp_obs_version(name: str):
    return await container_route(name, header_body)


@router.get("/cpp/obs/data/files/{name}.json")
async def cpp_obs_container(name: str):
    return await container_route(name, container_body)


@router.get("/cpp/obs/penguin-matrix")
async def cpp_obs_matrix(server: str | None = None):
    if (denied := obs_denied()) is not None:
        return denied
    if server not in {None, "CN"}:
        return error_response("unsupported_region")
    body = await asyncio.to_thread(lambda: encode_json(build_effective_matrix()))
    return json_response(body, NO_CACHE)


@router.get("/cpp/obs/player")
async def cpp_obs_player(u8_token: str | None = None):
    if (denied := obs_denied()) is not None:
        return denied
    try:
        # A coroutine: the profile lock belongs to the event loop, so the export stays on it.
        export = await export_skland(resolve_web_player(u8_token))
    except WebPlayerError as exc:
        return web_player_error_response(exc)
    except FileNotFoundError:
        return web_player_error_response(WebPlayerError("no_save"))
    return json_response(await asyncio.to_thread(encode_json, export), NO_STORE)


@router.get("/cpp/obs/player-stages")
async def cpp_obs_player_stages(u8_token: str | None = None):
    if (denied := obs_denied()) is not None:
        return denied
    try:
        snapshot = await get_player_snapshot(resolve_web_player(u8_token))
    except WebPlayerError as exc:
        return web_player_error_response(exc)
    except FileNotFoundError:
        return web_player_error_response(WebPlayerError("no_save"))
    body = await asyncio.to_thread(stages_body, snapshot, int(faketime()))
    return json_response(body, NO_STORE)


@router.api_route("/cpp/{path:path}", methods=["GET", "HEAD"], include_in_schema=False)
async def cpp_app(path: str):
    parts = url_parts(path)
    if parts is None or parts[:1] == ["obs"]:
        return error_response("not_found")
    try:
        target = find_file(parts)
    except OutsideRoot:
        return error_response("not_found")
    if parts[:1] == ["assets"]:
        return send_file(target, ASSET_CACHE) if target is not None else error_response("not_found")
    if target is not None and target != CPP_APP_ROOT.resolve() / "index.html":
        return send_file(target, NO_CACHE)
    index = CPP_APP_ROOT / "index.html"
    if not index.is_file():
        return error_response("not_built")
    return send_file(index, NO_STORE)
