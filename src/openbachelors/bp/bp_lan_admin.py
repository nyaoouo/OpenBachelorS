import logging

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import JSONResponse
from pydantic import BaseModel, ConfigDict, StrictBool, ValidationError

from ..admin import lan_admin
from ..admin.request_origin import reject_cross_site


logger = logging.getLogger(__name__)
NO_STORE = {"Cache-Control": "no-store"}


class LanAdminSwitch(BaseModel):
    model_config = ConfigDict(extra="forbid")
    enabled: StrictBool


def require_lan_control(request: Request):
    if not lan_admin.is_local_request(request) or not lan_admin.lan_admin_available(request.app):
        raise HTTPException(status_code=404, headers=NO_STORE)
    reject_cross_site(request)


router = APIRouter(
    prefix="/obc/lan-admin", dependencies=[Depends(require_lan_control)], include_in_schema=False
)


def state_response():
    return JSONResponse(lan_admin.state_view(), headers=NO_STORE)


def save_failed(error):
    logger.exception("Could not save the LAN admin settings", exc_info=error)
    return HTTPException(status_code=500, detail="保存局域网访问设置失败。", headers=NO_STORE)


@router.get("")
async def read_lan_admin():
    async with lan_admin.control_lock:
        return state_response()


@router.put("")
async def write_lan_admin(request: Request):
    async with lan_admin.control_lock:
        try:
            switch = LanAdminSwitch.model_validate_json(await request.body())
        except ValidationError as error:
            raise HTTPException(
                status_code=422, headers=NO_STORE,
                detail=error.errors(include_url=False, include_context=False, include_input=False),
            ) from error
        try:
            if switch.enabled:
                await lan_admin.enable_lan_access(request.app)
            else:
                await lan_admin.disable_lan_access()
        except OSError as error:
            raise save_failed(error) from error
        return state_response()


@router.post("/key")
async def refresh_lan_admin_key():
    async with lan_admin.control_lock:
        try:
            refreshed = await lan_admin.refresh_link_key()
        except OSError as error:
            raise save_failed(error) from error
        if not refreshed:
            raise HTTPException(status_code=409, detail="局域网访问未开启。", headers=NO_STORE)
        return state_response()
