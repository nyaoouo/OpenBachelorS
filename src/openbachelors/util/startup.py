import asyncio
import logging
from zipfile import BadZipFile

from fastapi import HTTPException

from ..bp import bp_admin, bp_config
from ..resource import gacha_bundle, runtime_assets, stock_base
from ..gacha import schedule as gacha_schedule
from . import startup_progress
from .const_json_loader import const_json_loader
from .state_epoch import (
    LEGACY_OPENING_STATE_EPOCH, OPENING_STATE_EPOCH, complete_opening_state_upgrade, read_opening_state_epoch,
)
from .player_data import migrate_opening_profiles


logger = logging.getLogger(__name__)


async def _prepare_android_version(*, managed, check_schedule_manifest=False):
    if managed:
        roots = runtime_assets.active_roots()
        if roots.release is None or roots.generated is None:
            raise ValueError("Managed asset roots are missing")
        runtime_assets.validate_activation()
    version = (await bp_config.prepare_android_assets(save_settings=False))["resVersion"]
    if managed or check_schedule_manifest:
        try:
            await bp_admin.verify_local_android_manifest(version)
        except bp_admin.LocalManifestUnavailable as error:
            if not (managed and version == stock_base.base_version() and runtime_assets.active_version() is None):
                raise
            logger.warning("Continuing without local base resources for %s: %s", version, error)
    return version


async def _prepare_embedded_assets(*, managed):
    configured = gacha_schedule.load_configured_schedule()
    if not isinstance(configured, dict) or any(mode not in ("open", "closed") for mode in configured.values()):
        raise ValueError("Invalid configured gacha schedule")
    if not gacha_schedule.schedule_supported():
        version = await _prepare_android_version(managed=managed)
        return {"resVersion": version, "poolSchedulePending": False}

    schedule = gacha_schedule.managed_schedule(configured)
    pending = False
    async with bp_admin.pool_schedule_lock:
        if gacha_bundle.legacy_schedule_with_inertia(schedule):
            try:
                if schedule:
                    schedule = await asyncio.to_thread(stock_base.effective_schedule, schedule)
                if bp_admin.schedule_needs_publish(schedule):
                    await bp_admin.publish_pool_schedule(schedule, local_only=True, save_settings=False)
                with gacha_schedule.preparing_schedule(schedule):
                    version = await _prepare_android_version(managed=managed, check_schedule_manifest=True)
            except (BadZipFile, HTTPException, OSError, ValueError, KeyError, TypeError):
                logger.warning("Optional gacha schedule preparation deferred", exc_info=True)
                schedule = {}
                pending = True
        else:
            with gacha_schedule.preparing_schedule(schedule):
                version = await _prepare_android_version(managed=managed)
        if pending:
            with gacha_schedule.preparing_schedule({}):
                version = await _prepare_android_version(managed=managed)
        gacha_schedule.set_effective_schedule(schedule if schedule != configured else None)
    return {"resVersion": version, "poolSchedulePending": pending}


async def warm_android_assets():
    try:
        await bp_config.prepare_android_assets(save_settings=False)
    except Exception:
        # Best-effort warm-up: the version request repeats the preparation and surfaces any error.
        logger.warning("Startup asset preparation deferred to the first version request", exc_info=True)


def clear_embedded_startup(app):
    app.state.obc_startup_result = None
    gacha_schedule.set_effective_schedule(None)


async def prepare_embedded_startup(app):
    clear_embedded_startup(app)
    delivery = getattr(app.state, "obc_delivery", None)
    if delivery is None:
        await _prepare_embedded_assets(managed=False)
        await migrate_opening_profiles()
        return

    result = {"strictReady": False, "stateEpoch": None, "transactionGeneration": None}
    app.state.obc_startup_result = result
    stage = "delivery"
    try:
        if not isinstance(delivery, dict) or type(delivery.get("trial")) is not bool or any(
            type(delivery.get(key)) is not int or delivery[key] < 0
            for key in ("stateEpoch", "transactionGeneration")
        ):
            raise ValueError("Invalid launcher delivery context")
        result["transactionGeneration"] = delivery["transactionGeneration"]

        stage = "state"
        epoch = read_opening_state_epoch()
        result["stateEpoch"] = epoch
        runtime = getattr(app.state, "opening_resources", None)
        target = delivery["stateEpoch"]
        if target == OPENING_STATE_EPOCH:
            if runtime is None or (
                epoch != OPENING_STATE_EPOCH and not (delivery["trial"] and epoch == LEGACY_OPENING_STATE_EPOCH)
            ):
                raise ValueError("Opening state cannot be upgraded in this runtime")
            if epoch == OPENING_STATE_EPOCH and await asyncio.to_thread(runtime.publications.current) is None:
                raise ValueError("Opening state is missing its committed resource publication")
        elif target != LEGACY_OPENING_STATE_EPOCH or epoch != LEGACY_OPENING_STATE_EPOCH:
            raise ValueError("The selected state epoch does not match this runtime")

        # Select the published roster before migrating profiles that may own a local operator.
        select_roster = target == OPENING_STATE_EPOCH and const_json_loader.local_operator.in_use(
            runtime.publications.current())
        if select_roster:
            stage = "assets"
            await asyncio.to_thread(runtime_assets.validate_release_identity, runtime_assets.active_roots())
            await runtime.start()

        stage = "profiles"
        startup_progress.report("profiles")
        migrations = await migrate_opening_profiles(strict=True)
        result["profiles"] = migrations
        if migrations["failures"]:
            result["failedStage"] = stage
            return

        stage = "assets"
        if target == OPENING_STATE_EPOCH:
            if not select_roster:
                await asyncio.to_thread(runtime_assets.validate_release_identity, runtime_assets.active_roots())
                await runtime.start()
            current = runtime.publications.current()
            result["resources"] = {"resVersion": current.version, "poolSchedulePending": bool(current.settings.get("gachaPending"))}
            stage = "state"
            result["stateEpoch"] = complete_opening_state_upgrade()
        else:
            startup_progress.report("assets")
            result["resources"] = await _prepare_embedded_assets(managed=True)
        result["strictReady"] = True
        startup_progress.report("ready")
    except Exception:
        logger.exception("Managed opening startup was rejected during %s", stage)
        result["failedStage"] = stage
