import json
import logging
import re
import zlib
from datetime import datetime
from pathlib import Path

from fastapi import APIRouter
from fastapi import Request
from fastapi.responses import HTMLResponse

from ..const.json_const import true, false, null
from ..const.filepath import CONFIG_JSON, VERSION_JSON
from ..util.const_json_loader import const_json_loader
from ..util.player_data import player_data_decorator
from ..util.server_url import get_server_url


logger = logging.getLogger(__name__)
router = APIRouter()

SERVICE_AGREEMENT_PAGE = Path(__file__).resolve().parents[1] / "web" / "service-agreement.html"
MAX_EVENT_BODY = 4 * 1024 * 1024
MAX_LOGGED_URL = 300
WV_DETAIL_KEYS = ("type", "sys_err_code", "dur", "url")
SDK_FAILURE_EVENT = "sdk_launch_failed"
SDK_FAILURE_KEYS = ("target", "error_code", "sys_error_code", "error_message")
WARNING_EVENTS = ("wv_page_err", SDK_FAILURE_EVENT)
TOKEN_PARAM = re.compile(r"([?&][^=&#]*token[^=&#]*=)[^&#]*", re.IGNORECASE)
body_failures = 0


@router.get("/protocol/service", response_class=HTMLResponse)
async def service_agreement():
    return HTMLResponse(SERVICE_AGREEMENT_PAGE.read_text(encoding="utf-8"), headers={"Cache-Control": "no-store"})


def _printable(value, limit):
    return "".join(c if c.isprintable() else "?" for c in str(value)[:limit])


def _decode_batch_events(body):
    if body.startswith(b"\x1f\x8b"):
        inflater = zlib.decompressobj(wbits=31)
        body = inflater.decompress(body, MAX_EVENT_BODY + 1)
        if len(body) > MAX_EVENT_BODY:
            raise ValueError("decompressed body exceeds the size cap")
        if not inflater.eof:
            raise ValueError("truncated gzip body")
    payload = json.loads(body)
    if not isinstance(payload, dict) or not isinstance(payload.get("data"), list):
        raise ValueError("body is not an object with a data list")
    return payload["data"]


def _format_wv_event(event):
    parts = [_printable(event["#name"], 64)]
    ts = event.get("#ts_c")
    if isinstance(ts, (int, float)) and not isinstance(ts, bool):
        try:
            parts.append(datetime.fromtimestamp(ts / 1000).strftime("%H:%M:%S.%f")[:-3])
        except (OverflowError, OSError, ValueError):
            pass
    for key in SDK_FAILURE_KEYS if event["#name"] == SDK_FAILURE_EVENT else WV_DETAIL_KEYS:
        value = event.get(key)
        if key == "url" and isinstance(value, str):
            value = TOKEN_PARAM.sub(r"\g<1><redacted>", value[:MAX_LOGGED_URL])
            parts.append(f"url={_printable(value, MAX_LOGGED_URL)}")
        elif key != "url" and isinstance(value, (str, int, float)):
            parts.append(f"{key}={_printable(value, 64)}")
    return " ".join(parts)


def _note_body_failure(error):
    global body_failures
    body_failures += 1
    if body_failures == 1:
        logger.warning("Unusable batch_event body: %s: %s", type(error).__name__, error, exc_info=error)
    elif body_failures % 100 == 0:
        logger.warning(
            "Unusable batch_event bodies so far: %d, last %s: %s", body_failures, type(error).__name__, error
        )


@router.post("/batch_event")
async def batch_event(request: Request):
    """Log the WebView SDK's wv_* and sdk_launch_failed events and acknowledge the batch."""
    try:
        for event in _decode_batch_events(await request.body()):
            name = event.get("#name") if isinstance(event, dict) else None
            if isinstance(name, str) and (name.startswith("wv_") or name == SDK_FAILURE_EVENT):
                level = logging.WARNING if name in WARNING_EVENTS else logging.INFO
                logger.log(level, "WebView event %s", _format_wv_event(event))
    except Exception as error:
        _note_body_failure(error)
    # The SDK's default heartbeat interval.
    return {"next": 60}


@router.get("/api/game/get_latest_game_info")
async def api_game_get_latest_game_info(request: Request):
    client_version = const_json_loader[VERSION_JSON]["version"]["clientVersion"]

    response = {
        "version": request.query_params.get("version", ""),
        "action": 0,
        "update_type": 0,
        "update_info": {
            "package": null,
            "patch": null,
            "custom_info": "",
            "source_package": null,
        },
        "client_version": client_version,
        "state": 0,
    }
    return response


@router.get("/api/remote_config/101/prod/default/Android/ak_sdk_config")
async def api_remote_config_101_prod_default_Android_ak_sdk_config(request: Request):
    response = {}
    return response


@router.get(
    "/api/remote_config/104/prod-download/default/Android/download-remote-config"
)
async def api_remote_config_104_prod_download_default_Android_download_remote_config(
    request: Request,
):
    response = {}
    return response


@router.get("/api/game/get_latest")
async def api_game_get_latest(request: Request):
    response = {
        "action": 0,
        "version": "69.0.0",
        "request_version": "69.0.0",
        "pkg": {
            "packs": [],
            "total_size": "0",
            "file_path": "https://ak.hycdn.cn/GzD1CpaWgmSq1wew/69.0/update/1/1/Windows/69.0.0_OCI5nGSI9gIFzxQn/files",
            "url": "",
            "md5": "",
            "package_size": "0",
            "file_id": "0",
            "sub_channel": "1",
            "game_files_md5": "109903ea32fc4d71b6b9541bc0b5f9f0",
        },
        "patch": null,
        "state": 0,
        "launcher_action": 0,
    }
    return response


@router.get("/api/remote_config/1/prod/default/Windows/network_config")
@router.get("/api/remote_config/1/prod/default/Android/network_config")
async def api_remote_config_1_prod_default_Windows_network_config(request: Request):
    url = get_server_url(request)

    response = {
        "an": f"{url}/config/prod/announce_meta/{{0}}/announcement.meta.json",
        "as": f"{url}",
        "gs": f"{url}",
        "hu": f"{url}/assetbundle/official",
        "hv": f"{url}/config/prod/official/{{0}}/version",
        "of": f"{url}/index.html",
        "sl": f"{url}/protocol/service",
        "u8": f"{url}/u8",
        "pkgAd": f"{url}/download",
        "prean": f"{url}",
        "devsdk": false,
        "pkgIOS": "https://apps.apple.com/cn/app/id1454663939",
        "configVer": 5,
    }
    return response


@router.get("/api/remote_config/1/prod/default/Windows/remote_config")
@router.get("/api/remote_config/1/prod/default/Android/remote_config")
async def api_remote_config_1_prod_default_Windows_remote_config(request: Request):
    response = {}
    return response


@router.get("/api/gate/meta/Windows")
@router.get("/api/gate/meta/Android")
async def api_gate_meta_Windows(request: Request):
    response = {
        "preAnnounceId": "528",
        "actived": true,
        "preAnnounceType": 2,
    }
    return response
