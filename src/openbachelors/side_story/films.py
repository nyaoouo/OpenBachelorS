"""Serve archived opening films through the resource manager."""
import asyncio
from contextlib import asynccontextmanager
import logging
from pathlib import Path

from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import FileResponse, JSONResponse

from ..resource.inputs import AssetInput, Digest, InvalidResource, ResourceUnavailable
from ..util.helper import get_asset_filename
from .records import RECORDS


logger = logging.getLogger(__name__)
PAGE = Path(__file__).resolve().parents[1] / "platform" / "android" / "film.html"
NO_STORE = {"Cache-Control": "no-store"}


@asynccontextmanager
async def _lifespan(app):
    tasks = app.state.film_tasks = {}
    try:
        yield
    finally:
        for task in tasks.values():
            task.cancel()
        await asyncio.gather(*tasks.values(), return_exceptions=True)


router = APIRouter(prefix="/local/films", include_in_schema=False, lifespan=_lifespan)


def addresses():
    return {record.opening_film["address"]: record.id for record in RECORDS if record.opening_film}


def _film(request, activity_id):
    record = RECORDS.get(activity_id)
    if record is None or not record.opening_film:
        raise HTTPException(status_code=404)
    runtime = getattr(request.app.state, "opening_resources", None)
    if runtime is None or not runtime.ready:
        raise HTTPException(status_code=503)
    return runtime.sources, record.opening_film


async def _acquire(sources, film, *, allow_network):
    name = f"raw/{film['address']}.mp4"
    digest = Digest("sha256", film["sha256"], film["size"])
    asset = AssetInput("Android", film["version"], get_asset_filename(name), member=(name, digest))
    try:
        return await sources.acquire(asset, allow_network=allow_network)
    except (ResourceUnavailable, InvalidResource, OSError) as error:
        logger.warning("Opening film %s unavailable: %s", name, error)
        return None


@router.get("/{activity_id}")
async def page(request: Request, activity_id: str):
    _film(request, activity_id)
    if not PAGE.is_file():
        raise HTTPException(status_code=503)
    tasks = request.app.state.film_tasks
    # Reopening the page retries a failure or rechecks a cache that may have been cleared.
    if activity_id in tasks and tasks[activity_id].done():
        del tasks[activity_id]
    return FileResponse(PAGE, media_type="text/html", headers=NO_STORE)


@router.get("/{activity_id}/status")
async def status(request: Request, activity_id: str):
    sources, film = _film(request, activity_id)
    tasks = request.app.state.film_tasks
    if activity_id not in tasks:
        tasks[activity_id] = asyncio.create_task(_acquire(sources, film, allow_network=True))
    task = tasks[activity_id]
    state = "loading"
    if task.done():
        state = "ready" if task.result() else "error"
    return JSONResponse({"state": state}, headers=NO_STORE)


@router.api_route("/{activity_id}/video.mp4", methods=["GET", "HEAD"])
async def video(request: Request, activity_id: str):
    sources, film = _film(request, activity_id)
    task = request.app.state.film_tasks.get(activity_id)
    if task is not None and not task.done():
        raise HTTPException(status_code=503)
    result = await _acquire(sources, film, allow_network=False)
    if result is None:
        raise HTTPException(status_code=404)
    return FileResponse(result.path, media_type="video/mp4")
