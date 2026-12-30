import json
import logging
from pathlib import Path

from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import FileResponse, Response

from .. import features
from ..resource.state import record_warning
from ..side_story import films


logger = logging.getLogger(__name__)
router = APIRouter()
router.include_router(films.router)
SCRIPTS = Path(__file__).resolve().parents[1] / "platform" / "android" / "js"
NO_STORE = {"Cache-Control": "no-store"}
MAX_RESIDENT = 2 * 1024 * 1024
NO_MODS = b"// no modules\n"


def composed_mods(resource_manager: bool) -> bytes:
    mods = b""
    for feature in features.FEATURES:
        if feature.client_script is None or (feature.setting is not None and not resource_manager):
            continue
        try:
            js = feature.client_script()
        except Exception:
            logger.exception("Client script of feature %s failed", feature.id)
            continue
        if isinstance(js, bytes):
            mods += (b";(() => { try {\n" + js + b"\n} catch (e) { console.log(\"mod " + feature.id.encode()
                     + b" failed: \" + e); } })();\n")
    if resource_manager and (addresses := films.addresses()):
        mods += b";globalThis.obcResident?.setFilms?.(" + json.dumps(addresses).encode() + b");\n"
    return mods


@router.get("/platform/android/js/{name}", include_in_schema=False)
async def android_script(name: str, request: Request):
    if name not in ("resident.js", "assist.js", "_mod.js"):
        raise HTTPException(status_code=404)
    resource_manager = getattr(request.app.state, "opening_resources", None) is not None
    if name == "_mod.js":
        return Response(composed_mods(resource_manager) or NO_MODS, media_type="text/javascript", headers=NO_STORE)
    path = SCRIPTS / name
    if not path.is_file():
        raise HTTPException(status_code=503, detail="Android script is missing from this server build")
    mods = composed_mods(resource_manager) if name == "resident.js" else b""
    if mods:
        body = path.read_bytes() + b"\n" + mods
        if len(body) <= MAX_RESIDENT:
            return Response(body, media_type="text/javascript", headers=NO_STORE)
        record_warning("android-mods:size",
                       f"客户端脚本模块使 resident.js 达到 {len(body)} 字节，超过 {MAX_RESIDENT} 字节上限，已不附加。")
    return FileResponse(path, media_type="text/javascript", headers=NO_STORE)
