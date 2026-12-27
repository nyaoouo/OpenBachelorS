"""Shared requests of the Integrated Strategies and Reclamation Algorithm pages."""
import json
from urllib.parse import quote

from fastapi import APIRouter, Request
from fastapi.responses import JSONResponse, Response

from ..util.player_data import PlayerData
from ..util.web_player import WebPlayerError, resolve_web_player
from .cache import latest_data, pass_reply
from .official import NO_STORE, rewrite_urls


def _reply(data):
    content = json.dumps({"code": 0, "data": data}, ensure_ascii=False).encode()
    return Response(rewrite_urls(content), media_type="application/json", headers=NO_STORE)


def statistics_router(path, summary, *, notice=None, detail=None):
    api = "/api" + path
    router = APIRouter(prefix=api, include_in_schema=False)

    @router.get("/bulletinList")
    async def bulletin_list():
        address = api + "/bulletinList"
        if not notice:
            return await pass_reply(address)
        rows = await latest_data(address)
        return _reply([notice(), *(rows or [])])

    @router.get("/bulletin/{cid}")
    async def bulletin(cid: str, request: Request):
        if notice and cid == notice()["cid"]:
            return _reply(await detail(request))
        return await pass_reply(f"{api}/bulletin/{quote(cid)}")

    @router.get("/serverSummary")
    async def server_summary():
        return await pass_reply(api + "/serverSummary")

    @router.get("/playerSummary")
    async def player_summary(code: str = ""):
        try:
            resolve_web_player(code)
        except WebPlayerError as error:
            return JSONResponse({"code": error.status, "msg": error.message, "data": None}, headers=NO_STORE)
        data = summary(await PlayerData.create(player_id=code))
        return JSONResponse({"code": 0, "data": data}, headers=NO_STORE)

    return router
