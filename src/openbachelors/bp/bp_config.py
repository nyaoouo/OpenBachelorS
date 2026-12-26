import asyncio
import json
import logging
import re
from datetime import datetime
from decimal import Decimal
from typing import Annotated
from uuid import uuid4

from fastapi import APIRouter
from fastapi import HTTPException, Path, Request
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse
from pydantic import BaseModel

from ..const.json_const import true, false, null
from ..const.filepath import CONFIG_JSON, VERSION_JSON, VERSION_WINDOWS_JSON
from ..util.const_json_loader import const_json_loader
from ..resource import gacha_bundle, runtime_assets, stock_base
from ..gacha import schedule
from ..crisis_v2 import assets as crisis_v2_assets
from ..shop import home_cosmetic_assets
from ..side_story import assets as side_story_assets, reopen as side_story_reopen
from ..quest import weekly_supply
from ..util.runtime_announcement import (
    ANNOUNCEMENT_JSON, BANNER_PATH, BANNER_ROOT, CHINA_TIME, render_announcement_page,
)
from ..resource.state import active_resources, resource_runtime
from ..util.server_url import get_server_url
from ..util.web_player import WebPlayerError, web_player_error_response
from ..push_message.notice_page import confirm_notice, notice_window
from . import bp_assetbundle


logger = logging.getLogger(__name__)
router = APIRouter()
RUNTIME_ANNOUNCEMENT_ID = "900001"
RUNTIME_ANNOUNCEMENT_PATH = "/announce/Android/announcement/local-runtime.html"
GAME_VERSION_PATTERN = re.compile(r"[0-9]+\.[0-9]+\.[0-9]+")
VERSION_FORMAT_DETAIL = "must be three dot-separated non-negative integers"
_SAVED_REOPEN = object()


@router.get("/config/prod/official/network_config")
async def config_prod_official_network_config(request: Request):
    url = get_server_url(request)

    funcVer = const_json_loader[VERSION_JSON]["funcVer"]

    content_obj = {
        "configVer": "5",
        "funcVer": funcVer,
        "configs": {},
    }

    funcVer_num = int(funcVer[1:])

    for i in range(10):
        cur_funcVer = f"V{funcVer_num - i:03}"
        content_obj["configs"][cur_funcVer] = {
            "override": true,
            "network": {
                "gs": f"{url}",
                "as": f"{url}",
                "u8": f"{url}/u8",
                "hu": f"{url}/assetbundle/official",
                "hv": f"{url}/config/prod/official/{{0}}/version",
                "rc": f"{url}/config/prod/official/remote_config",
                "an": f"{url}/config/prod/announce_meta/{{0}}/announcement.meta.json",
                "prean": f"{url}/config/prod/announce_meta/{{0}}/preannouncement.meta.json",
                "sl": f"{url}/protocol/service",
                "of": f"{url}/index.html",
                "pkgAd": f"{url}/download",
                "pkgIOS": f"{url}/cn/app/id1454663939",
                "secure": false,
            },
        }

    content = json.dumps(content_obj)
    response = {
        "sign": "fake",
        "content": content,
    }
    return response


@router.get("/config/prod/official/remote_config")
async def config_prod_official_remote_config(request: Request):
    return {}


async def prepare_android_assets(*, reopen=_SAVED_REOPEN, save_settings=True):
    version = const_json_loader[VERSION_JSON]["version"].copy()
    if explicit := runtime_assets.active_version():
        version["resVersion"] = explicit
    if schedule.schedule_supported():
        version["resVersion"] = gacha_bundle.active_resource_version(schedule.load_schedule())
        version["resVersion"] = crisis_v2_assets.active_resource_version(version["resVersion"])
        version["resVersion"] = weekly_supply.active_resource_version(version["resVersion"])
    if version["resVersion"] != explicit and bp_assetbundle.managed_generated_version(version["resVersion"]):
        result = await bp_assetbundle.prepare_managed_publication(version["resVersion"])
        if not isinstance(result, bp_assetbundle.DownloadAssetResult.SendFile):
            raise HTTPException(status_code=503, detail="Managed asset publication is incomplete")
    if schedule.schedule_supported():
        version["resVersion"] = await asyncio.to_thread(
            home_cosmetic_assets.publish_home_cosmetic_assets, version["resVersion"],
        )
    use_saved = reopen is _SAVED_REOPEN
    window = side_story_reopen.configured_reopen() if use_saved else reopen
    if window is None:
        return version
    try:
        reopened_version = await asyncio.to_thread(side_story_assets.publish_reopen, version["resVersion"], window)
    except stock_base.StockError as error:
        if not use_saved:
            raise HTTPException(status_code=503, detail=str(error)) from error
        if side_story_reopen.configured_reopen() == window:
            side_story_assets.report_reopen_problem(window, str(error))
    else:
        if not use_saved or side_story_reopen.configured_reopen() == window:
            side_story_assets.report_reopen_problem(window, None)
            if use_saved and save_settings:
                side_story_reopen.record_reopen_publication(window, reopened_version)
            version["resVersion"] = reopened_version
            return version

    if existing := side_story_reopen.active_reopen_version():
        version["resVersion"] = existing
    return version


@router.get("/config/prod/official/Android/version")
async def config_prod_official_Android_version(request: Request):
    if active := active_resources():
        version = const_json_loader[VERSION_JSON]["version"].copy()
        if (runtime := resource_runtime()) is not None:
            await runtime.activate_pending()
            active = await asyncio.to_thread(runtime.publications.current) or active
            active = await runtime.refresh_timed_resources(active) or active
        version["resVersion"] = active.version
        return version
    version = await prepare_android_assets()
    if const_json_loader[CONFIG_JSON]["mod"]:
        src_res_version = version["resVersion"]
        if "_" in src_res_version:
            src_res_version_prefix = src_res_version.rpartition("_")[0]
        else:
            src_res_version_prefix = src_res_version.rpartition("-")[0]
        dst_res_version = f"{src_res_version_prefix}-{uuid4().hex[:6]}"
        version["resVersion"] = dst_res_version
    return version


@router.get("/config/prod/official/Windows/version")
async def config_prod_official_Windows_version(request: Request):
    version = const_json_loader[VERSION_WINDOWS_JSON]["version"].copy()
    if const_json_loader[CONFIG_JSON]["mod"]:
        src_res_version = version["resVersion"]
        if "_" in src_res_version:
            src_res_version_prefix = src_res_version.rpartition("_")[0]
        else:
            src_res_version_prefix = src_res_version.rpartition("-")[0]
        dst_res_version = f"{src_res_version_prefix}-{uuid4().hex[:6]}"
        version["resVersion"] = dst_res_version
    return version


@router.get("/config/prod/announce_meta/Android/announcement.meta.json")
async def config_prod_announce_meta_Android_announcement_meta_json(request: Request):
    releases = const_json_loader[ANNOUNCEMENT_JSON].copy().get("releases")
    newest = releases[0] if releases else {}
    title = newest.get("title") or "本地服版本"
    date = newest.get("date")
    when = datetime.fromisoformat(date) if date else datetime.now(CHINA_TIME)

    if const_json_loader[CONFIG_JSON]["adaptive"]:
        url = str(request.url_for("local_runtime_announcement"))
    else:
        url = get_server_url(request) + RUNTIME_ANNOUNCEMENT_PATH

    return JSONResponse({
        "focusAnnounceId": null,
        "announceList": [{
            "announceId": RUNTIME_ANNOUNCEMENT_ID,
            "title": title,
            "isWebUrl": true,
            "webUrl": url,
            "day": when.day,
            "month": when.month,
            "group": "SYSTEM",
        }],
        "extra": {"enable": false, "name": "额外活动"},
    }, headers={"Cache-Control": "no-store"})


@router.get("/gameBulletin", name="runtime_announcement_portal")
@router.get(RUNTIME_ANNOUNCEMENT_PATH)
async def local_runtime_announcement(request: Request):
    content = await notice_window(request.query_params.get("u8_token"))
    if content is None:
        content = render_announcement_page(const_json_loader[ANNOUNCEMENT_JSON].copy())
    return HTMLResponse(content, headers={"Cache-Control": "no-store"})


class NoticeRead(BaseModel):
    u8_token: str = ""
    read: list[int]


@router.post("/gameBulletin/notice")
async def game_bulletin_notice(body: NoticeRead):
    try:
        await confirm_notice(body.u8_token, body.read)
    except WebPlayerError as error:
        return web_player_error_response(error)
    return JSONResponse({}, headers={"Cache-Control": "no-store"})


@router.get(BANNER_PATH + "/{name}.webp")
async def announcement_banner(name: Annotated[str, Path(pattern="^[a-z-]+$")]):
    return FileResponse(BANNER_ROOT / f"{name}.webp", media_type="image/webp")


@router.get("/config/prod/announce_meta/Android/preannouncement.meta.json")
async def config_prod_announce_meta_Android_preannouncement_meta_json(request: Request):
    url = get_server_url(request)

    response = {
        "preAnnounceId": "478",
        "actived": true,
        "preAnnounceType": 2,
        "preAnnounceUrl": f"{url}/announce/Android/preannouncement/478_1730418060.html",
    }
    return response


def game_compatibility_range(config):
    """Return the (min, max) game versions from `gameCompatibility` or `version.clientVersion`."""
    if not isinstance(config, dict):
        raise TypeError("version file must be a JSON object")
    configured = config.get("gameCompatibility")
    if configured is None:
        version = config.get("version")
        client = version.get("clientVersion") if isinstance(version, dict) else None
        if not isinstance(client, str) or not GAME_VERSION_PATTERN.fullmatch(client):
            raise ValueError(f"version.clientVersion {VERSION_FORMAT_DETAIL}")
        return client, client
    if not isinstance(configured, dict):
        raise ValueError("gameCompatibility must be an object")
    bounds = []
    for key in ("minClientVersion", "maxClientVersion"):
        value = configured.get(key)
        if not isinstance(value, str):
            raise ValueError(f"gameCompatibility.{key} must be a string")
        if not GAME_VERSION_PATTERN.fullmatch(value):
            raise ValueError(f"gameCompatibility.{key} {VERSION_FORMAT_DETAIL}")
        bounds.append(value)
    low, high = bounds
    if tuple(map(int, low.split("."))) > tuple(map(int, high.split("."))):
        raise ValueError("gameCompatibility.minClientVersion is greater than gameCompatibility.maxClientVersion")
    return low, high


def launcher_compatibility_range(config) -> tuple[str | None, str | None] | None:
    """Return the declared launcher bounds, or None if both sides are unbounded."""
    if not isinstance(config, dict):
        raise TypeError("version file must be a JSON object")
    configured = config.get("launcherCompatibility")
    if configured is None:
        return None
    if not isinstance(configured, dict):
        raise ValueError("launcherCompatibility must be an object")
    bounds = []
    for key in ("minLauncherVersion", "maxLauncherVersion"):
        value = configured.get(key)
        if value is not None and (not isinstance(value, str) or not GAME_VERSION_PATTERN.fullmatch(value)):
            raise ValueError(f"launcherCompatibility.{key} {VERSION_FORMAT_DETAIL}")
        bounds.append(value)
    low, high = bounds
    if low is None and high is None:
        return None
    if low is not None and high is not None:
        # Decimal avoids Python's digit limit for direct string-to-int conversion.
        low_parts = tuple(int(Decimal(part)) for part in low.split("."))
        high_parts = tuple(int(Decimal(part)) for part in high.split("."))
        if low_parts > high_parts:
            raise ValueError("launcherCompatibility.minLauncherVersion is greater than launcherCompatibility.maxLauncherVersion")
    return low, high


@router.get("/obc/game-compatibility")
async def obc_game_compatibility():
    """Report the game client range and any declared launcher range."""
    headers = {"Cache-Control": "no-store"}
    config = const_json_loader[VERSION_JSON].copy()
    try:
        low, high = game_compatibility_range(config)
    except ValueError as e:
        body = {"error": "invalid_game_compatibility", "detail": str(e)}
        return JSONResponse(body, status_code=500, headers=headers)
    body = {"minClientVersion": low, "maxClientVersion": high}
    try:
        launcher_range = launcher_compatibility_range(config)
    except ValueError as e:
        logger.warning("Ignoring invalid launcher range: %s", e)
    else:
        if launcher_range is not None:
            body["minLauncherVersion"], body["maxLauncherVersion"] = launcher_range
    return JSONResponse(body, headers=headers)
