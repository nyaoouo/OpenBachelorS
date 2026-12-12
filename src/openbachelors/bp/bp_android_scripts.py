from pathlib import Path

from fastapi import APIRouter, HTTPException
from fastapi.responses import FileResponse


router = APIRouter()
SCRIPTS = Path(__file__).resolve().parents[1] / "platform" / "android" / "js"


@router.get("/platform/android/js/{name}", include_in_schema=False)
async def android_script(name: str):
    if name not in ("resident.js", "assist.js"):
        raise HTTPException(status_code=404)
    path = SCRIPTS / name
    if not path.is_file():
        raise HTTPException(status_code=503, detail="Android script is missing from this server build")
    return FileResponse(path, media_type="text/javascript", headers={"Cache-Control": "no-store"})
