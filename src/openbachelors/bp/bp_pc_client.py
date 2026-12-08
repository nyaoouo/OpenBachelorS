from fastapi import APIRouter, FastAPI, Request

from . import bp_api, bp_config


router = APIRouter()


def pc_flag(config, key: str) -> bool:
    return key in config and config[key] is True


def include_pc_routers(app: FastAPI, config) -> None:
    if pc_flag(config, "pc_client"):
        app.include_router(router)


@router.get("/config/prod/announce_meta/Windows/announcement.meta.json")
async def config_prod_announce_meta_Windows_announcement_meta_json(request: Request):
    return await bp_config.config_prod_announce_meta_Android_announcement_meta_json(request)


@router.get("/config/prod/announce_meta/Windows/preannouncement.meta.json")
async def config_prod_announce_meta_Windows_preannouncement_meta_json(request: Request):
    return await bp_config.config_prod_announce_meta_Android_preannouncement_meta_json(request)


@router.get("/api/remote_config/101/prod/default/Windows/ak_sdk_config")
async def api_remote_config_101_prod_default_Windows_ak_sdk_config(request: Request):
    return await bp_api.api_remote_config_101_prod_default_Android_ak_sdk_config(request)


@router.get("/api/remote_config/104/prod-download/default/Windows/download-remote-config")
async def api_remote_config_104_prod_download_default_Windows_download_remote_config(request: Request):
    return await bp_api.api_remote_config_104_prod_download_default_Android_download_remote_config(request)
