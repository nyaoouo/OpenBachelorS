import asyncio
import logging

from ..const.filepath import VERSION_JSON_CN, VERSION_WINDOWS_JSON_CN
from ..const.region import GAME_REGION, GameRegion
from .const_json_loader import const_json_loader
from .helper import get_httpx_client
from .resource_runtime_state import record_warning

logger = logging.getLogger(__name__)

VERSION_URL = "https://ak-conf.hypergryph.com/config/prod/official/{}/version"
REQUEST_TIMEOUT_S = 5.0
WARNING_ITEM = "official-version"
PLATFORMS = (("Android", "安卓", VERSION_JSON_CN), ("Windows", "PC", VERSION_WINDOWS_JSON_CN))


async def _fetch_official(platform):
    url = VERSION_URL.format(platform)
    response = await get_httpx_client().get(url, timeout=REQUEST_TIMEOUT_S, follow_redirects=False)
    response.raise_for_status()
    data = response.json()
    if not isinstance(data, dict) or not all(isinstance(data.get(key), str) for key in ("resVersion", "clientVersion")):
        raise ValueError("unexpected version payload")
    return data


def _gap_text(label, official, local):
    parts = []
    if official["resVersion"] != local["resVersion"]:
        parts.append(f"{label} {official['resVersion']}（本地 {local['resVersion']}）")
    if official["clientVersion"] != local["clientVersion"]:
        client = f"客户端 {official['clientVersion']}（本地 {local['clientVersion']}）"
        parts.append(client if parts else f"{label} {client}")
    return "，".join(parts)


async def check_official_version():
    """Warn once if the official CN versions differ from ours; never raises."""
    try:
        official = await asyncio.gather(*(_fetch_official(platform) for platform, _, _ in PLATFORMS))
        gaps = []
        for (_, label, path), latest in zip(PLATFORMS, official):
            local = const_json_loader[path]["version"]
            gap = _gap_text(label, latest, {key: local[key] for key in ("resVersion", "clientVersion")})
            if gap:
                gaps.append(gap)
    except Exception as error:
        logger.warning("Official version check failed: %s", type(error).__name__)
        return
    if not gaps:
        logger.info("Local version matches the official CN version.")
        return
    text = f"官服版本已更新：{'，'.join(gaps)}，请跟进官方更新。"
    record_warning(WARNING_ITEM, text)


def start_official_version_check():
    if GAME_REGION != GameRegion.GAME_REGION_CN:
        return None
    return asyncio.create_task(check_official_version())
