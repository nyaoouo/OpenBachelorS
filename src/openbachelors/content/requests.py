"""Route dependencies and request bodies shared by the modules that have routes."""
from fastapi import HTTPException

from ..const.json_const import null
from ..util.player_data import is_opening_mode


async def require_opening_mode():
    if not is_opening_mode():
        raise HTTPException(status_code=404)


def require_opening_missions():
    if not is_opening_mode():
        raise HTTPException(status_code=404, detail="Not Found")


async def json_payload(request):
    try:
        payload = await request.json()
    except ValueError:
        payload = None
    if not isinstance(payload, dict):
        raise HTTPException(status_code=400, detail="Invalid request")
    return payload


def refused(error):
    return HTTPException(status_code=400, detail=str(error))


async def checked_payload(request, *required, nullable=()):
    payload = await json_payload(request)
    for name in (*required, *nullable):
        if name not in payload or not (isinstance(payload[name], str) or (name in nullable and payload[name] is null)):
            raise HTTPException(status_code=400, detail=f"Invalid {name}")
    return payload
