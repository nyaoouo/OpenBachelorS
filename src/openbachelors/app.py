import sys
import asyncio

if sys.platform == "win32":
    asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())

from contextlib import asynccontextmanager

from fastapi import Depends, FastAPI, Request
import uvicorn

from .bp import (
    bp_account,
    bp_activity,
    bp_admin,
    bp_android_scripts,
    bp_api,
    bp_app,
    bp_assetbundle,
    bp_assist,
    bp_building,
    bp_businessCard,
    bp_campaignV2,
    bp_char,
    bp_charBuild,
    bp_charBuild_specialization_voucher,
    bp_charBuild_vouchers,
    bp_charRotation,
    bp_common,
    bp_communication_channel,
    bp_config,
    bp_cpp,
    bp_crisisV2,
    bp_depot,
    bp_depot_char_voucher,
    bp_depot_full_potential,
    bp_depot_material_voucher,
    bp_depot_option_voucher,
    bp_depot_random_operator_voucher,
    bp_gacha,
    bp_gacha_log,
    bp_general,
    bp_lan_admin,
    bp_mail,
    bp_mission,
    bp_openServerV3,
    bp_opening_minimal,
    bp_pay,
    bp_pc_client,
    bp_quest,
    bp_recalRune,
    bp_reslock,
    bp_retro,
    bp_rlv2,
    bp_rlv2_meta,
    bp_settings,
    bp_shop,
    bp_shop_gift_tickets,
    bp_shop_skin_blindbox,
    bp_shop_skin_vouchers,
    bp_social,
    bp_storyreview,
    bp_templateShop,
    bp_tower,
    bp_u8,
    bp_user,
    bp_yostar,
    legacy_bp,
    misc_bp,
)
from . import content
from .activities import ACTIVITIES
from .const.filepath import CONFIG_JSON
from .modes.ark_hub import server as ark_hub_server
from .modes.auto_chess_perm import routes as auto_chess_routes
from .modes.auto_chess_perm import server as auto_chess_server
from .modes.run_economy import check_economies
from .modes.sandbox_perm import TOPICS
from .modes.sandbox_perm import routes as sandbox_perm_routes
from .registry import check_registries
from .special_operator import routes as special_operator_routes
from .bp import bp_admin_item_audit
from .bp.bp_resource_jobs import create_resource_jobs_router
from .util.const_json_loader import const_json_loader
from .admin import lan_admin
from .util.db_manager import get_db_conn_or_pool, IS_DB_READY, clear_db_pool
from .util.helper import get_httpx_client, is_android, is_app_frozen
from .util.official_version_check import start_official_version_check
from .util.startup import clear_embedded_startup, prepare_embedded_startup, warm_android_assets
from .util.player_data import is_opening_mode, migrate_opening_profiles
from .util.request_diagnostics import add_request_diagnostics
from .resource.runtime import require_resource_jobs, runtime_for_app
from .resource.state import resource_view
from .webview import routes as webview_routes


@asynccontextmanager
async def lifespan(app: FastAPI):
    if is_opening_mode():
        from .modes.auto_chess_perm.retained import restore_tables

        restore_tables()
    if IS_DB_READY:
        pool = get_db_conn_or_pool()
        await pool.open()

    httpx_client = get_httpx_client()

    embedded = getattr(app.state, "obc_embedded_runtime", False)
    runtime = None
    version_check = None
    try:
        runtime = runtime_for_app(app)
        app.state.opening_resources = runtime
        if runtime is None:
            const_json_loader.local_operator.select(None)
        if embedded:
            await prepare_embedded_startup(app)
        else:
            if runtime is None:
                await bp_admin.migrate_pool_schedules()
                await warm_android_assets()
            else:
                await runtime.start()
            await migrate_opening_profiles()
        if runtime is not None and runtime.ready and not (getattr(app.state, "obc_delivery", None) or {}).get("trial"):
            runtime.storage.start()
        await lan_admin.restore_listener(app)
        if is_opening_mode():
            await auto_chess_server.start_server()
            await ark_hub_server.start_server()
        version_check = start_official_version_check()
        yield
    finally:
        if version_check is not None:
            version_check.cancel()
            await asyncio.gather(version_check, return_exceptions=True)
        await lan_admin.close_listener()
        await ark_hub_server.stop_server()
        await auto_chess_server.stop_server()
        if embedded:
            clear_embedded_startup(app)
        try:
            if runtime is not None:
                await runtime.close()
            await httpx_client.aclose()
        finally:
            get_httpx_client.cache_clear()
            if IS_DB_READY:
                await pool.close()
                clear_db_pool()


app = FastAPI(lifespan=lifespan)
add_request_diagnostics(app, const_json_loader[CONFIG_JSON])
opening_item_use_dependencies = [Depends(bp_mission.require_opening_missions)]


@app.middleware("http")
async def bind_opening_resource_view(request: Request, call_next):
    runtime = getattr(request.app.state, "opening_resources", None)
    if runtime is None or not runtime.ready:
        return await call_next(request)
    active = await asyncio.to_thread(runtime.publications.current)
    const_json_loader.local_operator.select(active)
    with resource_view(runtime, active):
        return await call_next(request)


app.include_router(bp_account.router)
app.include_router(bp_activity.router)
app.include_router(bp_admin.router)
app.include_router(bp_admin_item_audit.router, prefix="/admin", dependencies=[Depends(bp_admin.allow_local_admin)])
app.include_router(bp_android_scripts.router)
app.include_router(create_resource_jobs_router(require_resource_jobs), prefix="/admin", dependencies=[Depends(bp_admin.allow_local_admin)])
app.include_router(bp_assist.router)
app.include_router(auto_chess_routes.router)
app.include_router(bp_api.router)
app.include_router(bp_app.router)
app.include_router(bp_assetbundle.router)
app.include_router(bp_building.router)
app.include_router(bp_businessCard.router)
app.include_router(bp_campaignV2.router)
app.include_router(bp_char.router)
app.include_router(bp_charBuild.router)
app.include_router(
    bp_charBuild_specialization_voucher.router, dependencies=opening_item_use_dependencies
)
app.include_router(bp_charBuild_vouchers.router, dependencies=opening_item_use_dependencies)
app.include_router(bp_charRotation.router)
app.include_router(bp_common.router)
app.include_router(bp_communication_channel.router)
app.include_router(
    bp_communication_channel.admin_router, prefix="/admin", dependencies=[Depends(bp_admin.allow_local_admin)],
)
app.include_router(bp_config.router)
app.include_router(bp_cpp.router)
app.include_router(bp_crisisV2.router)
app.include_router(bp_depot.router)
app.include_router(bp_depot_char_voucher.router, dependencies=opening_item_use_dependencies)
app.include_router(bp_depot_full_potential.router, dependencies=opening_item_use_dependencies)
app.include_router(bp_depot_material_voucher.router)
app.include_router(bp_depot_option_voucher.router, dependencies=opening_item_use_dependencies)
app.include_router(bp_depot_random_operator_voucher.router)
app.include_router(bp_gacha.router)
app.include_router(bp_gacha_log.router)
app.include_router(bp_gacha_log.admin_router, prefix="/admin", dependencies=[Depends(bp_admin.allow_local_admin)])
app.include_router(bp_general.router)
app.include_router(bp_lan_admin.router)
app.include_router(bp_mail.router)
app.include_router(bp_mission.router)
app.include_router(bp_openServerV3.router)
app.include_router(bp_pay.router)
app.include_router(bp_quest.router)
app.include_router(bp_recalRune.router)
app.include_router(bp_reslock.router, dependencies=opening_item_use_dependencies)
app.include_router(bp_retro.router)
app.include_router(bp_rlv2.router)
app.include_router(bp_rlv2_meta.router)
# The topic switches keep their place in the route list: after the routes of the first version.
first_topic, *later_topics = TOPICS
for router in (first_topic.router, sandbox_perm_routes.router, *(topic.router for topic in later_topics)):
    app.include_router(router)
app.include_router(bp_settings.router)
app.include_router(bp_shop.router)
app.include_router(bp_shop_gift_tickets.router)
app.include_router(bp_shop_skin_blindbox.router)
app.include_router(bp_shop_skin_vouchers.router)
app.include_router(bp_social.router)
app.include_router(bp_storyreview.router)
app.include_router(bp_templateShop.router)
app.include_router(bp_tower.router)
app.include_router(bp_u8.router)
app.include_router(bp_user.router)
app.include_router(bp_yostar.router)
app.include_router(legacy_bp.router)
app.include_router(misc_bp.router)
app.include_router(special_operator_routes.router)
app.include_router(bp_opening_minimal.router)
for entry in (*content.REGISTRY, *ACTIVITIES):
    if entry.router is not None:
        app.include_router(entry.router)
webview_routes.mount(app)
bp_pc_client.include_pc_routers(app, const_json_loader[CONFIG_JSON])
check_registries()
check_economies()

if not is_android():
    import truststore

    truststore.inject_into_ssl()


def main():

    if is_app_frozen():
        config = uvicorn.Config(
            "openbachelors.app:app",
            host="127.0.0.1",
            port=8443,
        )
        server = uvicorn.Server(config)
        asyncio.run(server.serve())
    else:
        uvicorn.run(
            "openbachelors.app:app",
            host="127.0.0.1",
            port=8443,
            reload=True,
        )


if __name__ == "__main__":
    main()
