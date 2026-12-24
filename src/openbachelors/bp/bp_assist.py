from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import JSONResponse

from ..util import obc_assist
from ..util.player_data import is_opening_mode


router = APIRouter()


@router.get("/obc/assist/state", include_in_schema=False)
async def assist_state(request: Request):
    if not is_opening_mode():
        raise HTTPException(status_code=404)
    client = request.client
    peer = f"{client.host}:{client.port}" if client is not None else "?"
    obc_assist.record_poll(peer, request.scope["query_string"])
    return JSONResponse(obc_assist.load_state(), headers={"Cache-Control": "no-store"})
