import asyncio
from dataclasses import dataclass
import json
import logging
import os
from pathlib import Path
import shutil
import time
from uuid import uuid4

from fastapi import HTTPException, Request

from .. import features
from ..const.filepath import ASSET_DIRPATH, CONFIG_JSON
from ..gacha import schedule
from . import generator_fingerprint, runtime_assets
from ..util import startup_progress
from ..util.const_json_loader import const_json_loader
from ..crisis_v2 import assets as crisis_v2_assets
from ..side_story import reopen as side_story_reopen
from ..quest import weekly_supply
from ..util.faketime import faketime
from ..char_build.upgrade_cost import growth_setting_value, parse_growth_setting
from ..util.state_epoch import OPENING_STATE_EPOCH
from .inputs import (
    AcquiredResource, AssetInput, Digest, InvalidResource, ResourceCache, ResourceProgress, ResourceUnavailable,
    run_file_operation,
)
from .jobs import (
    OFFICIAL_FILES, PARALLEL_DOWNLOADS, FetchedFiles, PreparedInputs, ResourceJobConflict, ResourceJobFailure,
    ResourceJobRequest, ResourceJobs,
)
from . import garrison
from .official_files import (
    available, base_inputs, changed_files, files_to_cache, missing_files, official_files, original_files,
    remember_originals,
)
from .patch import ResourcePatchError
from .patch_crisis import all_crisis_archive_inputs, crisis_archive_inputs
from ..gacha.professions import LOCAL_POOLS
from .patch_gacha import gacha_inputs, supported_local_pools
from .patch_rogue import BLACKFLOW_REPAIR, rogue_repair_input
from .publications import (
    RESOURCE_SETTING_KEYS, ResourcePublicationError, ResourcePublications, ResourceRevisionConflict, json_bytes,
)
from .build import build_resource_candidate
from .sources import OFFICIAL_ANDROID, ResourceRuntimeSources, online_bootstrap_enabled
from .state import active_resources, resource_runtime, resource_view, warning_items
from .storage import ResourceStorage
from ..util.startup_progress import StartupBuildProgress
from .stock_base import StockError, log_off


STATE_ROOT = Path("admin_data")
STARTUP_NETWORK_BUDGET_S = 20.0
STARTUP_REBUILD_WINDOW_S = 40.0
# The client gives up on its version request after about 30 seconds.
VERSION_REQUEST_WINDOW_S = 25.0
TIMED_REFRESH_RETRY_S = 30.0
GENERATOR_ROW = "resource-publication:generator"
PROJECT_ERRORS = (ResourceUnavailable, InvalidResource, ResourcePublicationError, ResourcePatchError, ResourceJobFailure, StockError)
logger = logging.getLogger(__name__)


def _blackflow_setting():
    setting = os.environ.get("OBS_RESOURCE_BLACKFLOW_REPAIR")
    if setting not in (None, "0", "1"):
        raise ValueError("OBS_RESOURCE_BLACKFLOW_REPAIR must be 0 or 1")
    return None if setting is None else setting == "1"


def _reopen_settings(input):
    end = input.get("battleEndTime")
    activity_id = input.get("activityId", side_story_reopen.ACTIVITY_ID if end is not None else None)
    if activity_id is None:
        if end is not None:
            raise ResourceJobFailure("官方默认活动使用官服结束时间。", status_code=422, retryable=False)
        return None
    if _history_blocked(activity_id):
        raise ResourceJobFailure(side_story_reopen.HISTORY_UNAVAILABLE, status_code=422, retryable=False)
    if end is None:
        end = side_story_reopen.DEFAULT_BATTLE_END
    try:
        window = side_story_reopen.build_reopen_window(end, activity_id)
    except ValueError as error:
        raise ResourceJobFailure(str(error), status_code=422, retryable=False) from error
    return {"activityId": window.activity_id, "battleEndTime": window.battle_end}


def _history_blocked(activity_id):
    if side_story_reopen.history_available(activity_id):
        return False
    log_off(f"activity-reopen:{activity_id}", side_story_reopen.HISTORY_UNAVAILABLE)
    return True


def _without_blocked_history(reopen):
    if reopen is not None:
        activity_id = reopen.get("activityId", side_story_reopen.ACTIVITY_ID)
        if not side_story_reopen.reopen_successor(activity_id) and _history_blocked(activity_id):
            return None
    return reopen


def _legacy_settings():
    old_reopen = side_story_reopen._read_settings()
    activity = None
    if old_reopen.get("battleEndTime") is not None:
        activity_id = side_story_reopen._configured_activity(old_reopen)
        if not side_story_reopen.reopen_successor(activity_id) and side_story_reopen.configured_reopen() is None:
            raise ResourceJobFailure("当前活动数据无法读取原有重开设置。")
        activity = {"activityId": activity_id, "battleEndTime": old_reopen["battleEndTime"]}
    return {
        "gachaSchedule": schedule.managed_schedule(schedule.load_configured_schedule()),
        "weeklySupply": weekly_supply.configured(),
        "sideStoryReopen": activity,
        "crisis": False,
        "rogueRepair": bool(_blackflow_setting()),
        "growthCost": None,
        **{f.setting.key: f.setting.default for f in features.FEATURES if f.setting},
    }


class _StartupSources:
    """Caps the time one build spends in network acquisitions; the rest of the build sees the usual sources."""

    def __init__(self, sources, seconds):
        self._sources = sources
        self._left = seconds
        self._busy = 0
        self._since = 0.0
        self._spent = False

    def __getattr__(self, name):
        return getattr(self._sources, name)

    async def acquire(self, asset, *, allow_network, on_progress=None):
        return await self._run(asset, allow_network, lambda network: self._sources.acquire(
            asset, allow_network=network, on_progress=on_progress,
        ))

    async def load_stock(self, *, allow_network, on_progress=None):
        return await type(self._sources).load_stock(self, allow_network=allow_network, on_progress=on_progress)

    async def _run(self, asset, allow_network, call):
        if not allow_network or self._spent or self._left <= 0:
            return await call(False)
        try:
            return await call(False)
        except ResourceUnavailable:
            pass
        remaining = self._left - (time.monotonic() - self._since if self._busy else 0)
        if remaining <= 0:
            self._spent = True
            raise ResourceUnavailable(asset, [("startup", "network time budget exhausted")])
        if not self._busy:
            self._since = time.monotonic()
        self._busy += 1
        try:
            async with asyncio.timeout(remaining) as limit:
                return await call(True)
        except TimeoutError:
            if not limit.expired():
                raise
            self._spent = True
            raise ResourceUnavailable(asset, [("startup", "network time budget exhausted")]) from None
        finally:
            self._busy -= 1
            if not self._busy:
                self._left -= time.monotonic() - self._since


def _failure_reason(error):
    if isinstance(error, ResourceUnavailable):
        return "还缺少官方资源。联网后在「官方资源」点「预载所有资源」，或下次启动时自动重试。"
    if isinstance(error, PROJECT_ERRORS):
        return str(error)
    kind = type(error)
    name = kind.__qualname__ if kind.__module__ == "builtins" else f"{kind.__module__}.{kind.__qualname__}"
    return f"资源重建失败（{name}），详见日志。"


def _resource_refresh_due(settings):
    timestamp = int(faketime())
    return any(hook(settings, timestamp) for hook in features.FEATURES.hooks("resource_refresh_due"))


@dataclass(frozen=True)
class _Activation:
    frozen: object
    settings: dict
    base_revision: int
    job_id: str
    draft_revision: int | None


class OpeningResourceRuntime:
    def __init__(self, roots, *, progress_launcher=False):
        self.progress_launcher = progress_launcher
        self.publications = ResourcePublications(
            STATE_ROOT, roots[0].generated or Path(ASSET_DIRPATH),
            retained_generated=tuple(root.generated for root in roots[1:] if root.generated is not None),
        )
        # On Android each release has its own generated root, while asset/ is shared by all of them.
        self.sources = ResourceRuntimeSources(
            ResourceCache(Path(ASSET_DIRPATH, "resource-manager", "cache")), base_version=schedule.base_version(),
            roots=roots, fixed_inputs=[*all_crisis_archive_inputs(), *garrison.archive_inputs().values()],
        )
        self.jobs = ResourceJobs(self.publications, self.prepare)
        self.ready = False
        self.generator_error = None
        self.generator_current = None
        self.startup_phases = None
        self.handoff_task = None
        self.pending_activation = None
        self.timed_refresh_task = None
        self.timed_refresh_retry = (-1, 0.0)
        self._activation_lock = asyncio.Lock()
        self._originals = None, {}
        self.storage = ResourceStorage(self)

    async def start(self):
        entered = time.monotonic()
        window = None if self.progress_launcher else STARTUP_REBUILD_WINDOW_S
        startup_progress.report("fingerprint")
        self.generator_current = await run_file_operation(generator_fingerprint.generator_fingerprint)
        phases = self.startup_phases = {
            "restoreSeconds": None, "rebuildStartSeconds": None, "rebuildSeconds": None, "handoff": False, "window": window,
        }
        active = self.publications.current()
        if active is None:
            await self._build_initial()
        else:
            began = time.monotonic()
            startup_progress.report("restore")
            restored = await self.publications.restore_active()
            phases["restoreSeconds"] = time.monotonic() - began
            settings = active.settings.copy()
            repair = _blackflow_setting()
            if repair is not None:
                settings["rogueRepair"] = repair
            current = generator_fingerprint.with_operators(self.generator_current, settings)
            if restored.base_version != schedule.base_version():
                await self._start_cross_base(active, settings, entered)
            elif current is not None and active.settings.get("generatorFingerprint") != current:
                await self._start_stale(active, restored, settings, entered, window)
            else:
                await self._start_current(active, restored, settings)
        logger.info("Resource startup phases: %s", json.dumps(phases))
        startup_progress.report("jobs")
        await self.jobs.recover()
        const_json_loader.local_operator.select(self.publications.current())
        self.ready = True

    async def _build_initial(self):
        legacy = _legacy_settings()
        legacy["sideStoryReopen"] = _without_blocked_history(legacy["sideStoryReopen"])
        settings = await self._startup_settings(legacy, initial=True)
        sources = self.sources if self.sources.online_bootstrap else _StartupSources(self.sources, STARTUP_NETWORK_BUDGET_S)
        candidate = await build_resource_candidate(
            self.publications, sources, settings, allow_network=True, progress=StartupBuildProgress(),
        )
        startup_progress.report("publish")
        await self.publications.activate(candidate.frozen, candidate.settings, base_revision=0, job_id="startup:0")
        self.generator_error = None

    async def _start_current(self, active, restored, settings):
        if await self._apply_startup_draft(active, settings) is not None:
            return
        settings = await self._startup_settings(settings)
        if settings == active.settings:
            await self._refresh_local_pool_choices(active, restored)
            return
        try:
            candidate = await build_resource_candidate(
                self.publications, self.sources, settings, allow_network=False, progress=StartupBuildProgress(),
            )
        except ResourceUnavailable as error:
            if settings["rogueRepair"] != active.settings["rogueRepair"]:
                raise
            logger.warning("Retaining the verified publication while optional resources remain pending: %s", error)
        else:
            startup_progress.report("publish")
            await self.publications.activate(
                candidate.frozen, candidate.settings, base_revision=active.revision, job_id=f"startup:{active.revision}",
            )
            self.generator_error = None

    async def _start_stale(self, active, restored, settings, entered, window):
        repair_changed = settings["rogueRepair"] != active.settings["rogueRepair"]
        phases = self.startup_phases
        began = time.monotonic()
        phases["rebuildStartSeconds"] = began - entered
        build = asyncio.create_task(self._stale_build(active, settings, _StartupSources(self.sources, STARTUP_NETWORK_BUDGET_S)))
        wait = None if repair_changed or window is None else window - (began - entered)
        if wait is None or wait > 0:
            try:
                await asyncio.wait({build}, timeout=wait)
            except BaseException:
                build.cancel()
                raise
        if not build.done():
            phases["handoff"] = True
            self.handoff_task = asyncio.create_task(self._hold_handoff(build, active, restored, began))
            return
        phases["rebuildSeconds"] = time.monotonic() - began
        try:
            activation = self._stale_activation(active, *build.result())
            if activation is not None:
                startup_progress.report("publish")
                await self._activate(activation)
        except Exception as error:
            if repair_changed:
                raise
            self._keep_publication(error)
            await self._refresh_local_pool_choices(active, restored)
            if isinstance(error, ResourceUnavailable):
                await self._rebuild_in_background()
        else:
            self.generator_error = None

    async def _rebuild_in_background(self):
        """Repeat a rebuild that lacked files, without the time limit of a start; the next game entry takes it over."""
        restored = await self.publications.restore_active()
        active = self.publications.current()
        build = asyncio.create_task(self._stale_build(active, active.settings, self.sources))
        self.handoff_task = asyncio.create_task(self._hold_handoff(build, active, restored, time.monotonic()))

    async def _saved_changes(self, active):
        try:
            draft = await run_file_operation(self.publications.draft, active)
            return draft.changes, draft.revision if draft.changes else None
        except (ResourcePublicationError, OSError) as error:
            logger.warning("Rebuilding without the saved resource settings draft: %s", error, exc_info=True)
            return {}, None

    async def _start_cross_base(self, active, settings, entered):
        phases = self.startup_phases
        began = time.monotonic()
        phases["rebuildStartSeconds"] = began - entered
        changes, draft_revision = await self._saved_changes(active)
        desired = {**settings, **changes}
        desired["sideStoryReopen"] = _without_blocked_history(desired["sideStoryReopen"])
        startup_progress.report("settings")
        stock = await self.sources.load_stock(allow_network=True, on_progress=StartupBuildProgress().resource)
        desired = await self._prepare_saved_schedule(desired, cross_base=True, stock=stock)
        if not desired["crisis"]:
            desired["crisis"] = await self._crisis_available(allow_network=True)
        candidate = await build_resource_candidate(
            self.publications, self.sources, desired, allow_network=True, progress=StartupBuildProgress(),
        )
        phases["rebuildSeconds"] = time.monotonic() - began
        startup_progress.report("publish")
        await self._activate(self._stale_activation(active, candidate, draft_revision))
        self.generator_error = None

    async def _stale_build(self, active, settings, sources):
        changes, draft_revision = await self._saved_changes(active)
        desired = await self._startup_settings({**settings, **changes}, stale=True, sources=sources)
        candidate = await build_resource_candidate(
            self.publications, sources, desired, allow_network=True, progress=StartupBuildProgress(),
        )
        return candidate, draft_revision

    def _stale_activation(self, active, candidate, draft_revision):
        unchanged = candidate.frozen.version == active.version and json_bytes(candidate.settings) == json_bytes(active.settings)
        if unchanged and draft_revision is None:
            return None
        return _Activation(
            candidate.frozen, candidate.settings, active.revision, f"startup-generator:{active.revision}", draft_revision,
        )

    async def _activate(self, activation):
        return await self.publications.activate(
            activation.frozen, activation.settings, base_revision=activation.base_revision, job_id=activation.job_id,
            draft_revision=activation.draft_revision,
        )

    async def _hold_handoff(self, build, active, restored, began):
        try:
            candidate, draft_revision = await build
            if _resource_refresh_due(candidate.settings):
                # A season was chosen during the build.
                candidate, draft_revision = await self._stale_build(active, active.settings, self.sources)
            self.pending_activation = self._stale_activation(active, candidate, draft_revision)
            self.generator_error = None
        except Exception as error:
            self._keep_publication(error)
            try:
                await self._refresh_local_pool_choices(active, restored)
            except Exception:
                logger.exception("Could not refresh the pool choices after the background resource rebuild failed")
        finally:
            self.startup_phases["handoffSeconds"] = time.monotonic() - began

    async def activate_pending(self):
        """Activate the candidate a hand-off finished, if one is held; concurrent callers wait for it. Never raises."""
        async with self._activation_lock:
            activation, self.pending_activation = self.pending_activation, None
            if activation is None:
                return None
            try:
                active = await self._activate(activation)
            except ResourceRevisionConflict as error:
                logger.info("Dropping the background resource rebuild: %s", error)
                return None
            except Exception as error:
                self._keep_publication(error)
                return None
            self.generator_error = None
            return active

    def start_timed_refresh(self, active):
        """Rebuild in the background when something is due; returns the task, the running one if there is one."""
        if not self.ready or not _resource_refresh_due(active.settings):
            return None
        if self.handoff_task is not None and not self.handoff_task.done():
            return None
        task = self.timed_refresh_task
        if task is None or task.done():
            retry_revision, retry_after = self.timed_refresh_retry
            now = time.monotonic()
            if retry_revision == active.revision and now < retry_after:
                return None
            self.timed_refresh_retry = (active.revision, now + TIMED_REFRESH_RETRY_S)
            self.timed_refresh_task = task = asyncio.create_task(self._refresh_timed_resources(active))
        return task

    async def refresh_timed_resources(self, active):
        task = self.start_timed_refresh(active)
        if task is None:
            return None
        done, _ = await asyncio.wait((task,), timeout=VERSION_REQUEST_WINDOW_S)
        if task in done and not task.cancelled():
            task.result()
        return await run_file_operation(self.publications.current)

    async def _refresh_timed_resources(self, active):
        try:
            with resource_view(None, None):
                candidate = await build_resource_candidate(
                    self.publications, self.sources, active.settings, refresh_icons=True,
                )
            if _resource_refresh_due(candidate.settings):
                logger.info("A resource window changed during candidate preparation, retrying on a later version check")
                return None
            await self.publications.activate(
                candidate.frozen, candidate.settings, base_revision=active.revision,
                job_id=f"timed-resource-refresh:{active.revision}",
                still_current=lambda settings: not _resource_refresh_due(settings),
            )
        except ResourceRevisionConflict as error:
            logger.info("Dropping a timed resource refresh that is no longer current: %s", error)
        except Exception:
            logger.exception("Keeping the current publication after a timed resource refresh failed")

    def _keep_publication(self, error):
        logger.warning("Keeping the verified publication while the resource generator update fails: %s", error, exc_info=error)
        self.generator_error = _failure_reason(error)

    async def _refresh_local_pool_choices(self, active, restored):
        allowed = active.settings["gachaPoolIds"]
        if not any(pool.id not in allowed and pool.artwork.is_file() for pool in LOCAL_POOLS.values()):
            return
        try:
            stock = await self.sources.load_stock(allow_network=False)
            new_choices = [pool for pool in supported_local_pools(stock.index) if pool not in allowed]
            if new_choices:
                # Adding closed choices changes the admin catalog without changing installed client resources.
                settings = {**active.settings, "gachaPoolIds": [*allowed, *new_choices]}
                startup_progress.report("publish")
                await self.publications.activate(
                    restored, settings, base_revision=active.revision, job_id=f"startup-local-pools:{active.revision}",
                )
        except (ResourceUnavailable, InvalidResource, ResourceRevisionConflict, StockError, OSError) as error:
            logger.warning("Keeping the published pool catalog while local pool choices are unavailable: %s", error)

    async def _startup_settings(self, settings, *, initial=False, stale=False, sources=None):
        startup_progress.report("settings")
        if initial or stale or settings.get("gachaPending"):
            try:
                settings = await self._prepare_saved_schedule(settings, initial=initial, stale=stale, sources=sources or self.sources)
            except ResourceUnavailable as error:
                if initial:
                    raise
                logger.warning("Keeping the verified publication while saved pools remain pending: %s", error)
        if not settings["crisis"]:
            settings["crisis"] = await self._crisis_available(allow_network=initial and self.sources.online_bootstrap)
        return settings

    async def _apply_startup_draft(self, active, settings):
        try:
            draft = await run_file_operation(self.publications.draft, active)
            if not draft.changes:
                return None
            desired = await self._startup_settings({**settings, **draft.changes})
            candidate = await build_resource_candidate(
                self.publications, self.sources, desired, allow_network=self.sources.online_bootstrap,
                progress=StartupBuildProgress(),
            )
            startup_progress.report("publish")
            return await self.publications.activate(
                candidate.frozen, candidate.settings, base_revision=active.revision,
                job_id=f"startup-draft:{active.revision}:{draft.revision}", draft_revision=draft.revision,
            )
        except Exception as error:
            logger.warning("Keeping the verified publication while saved resource settings remain pending: %s", error, exc_info=error)
            return None

    async def _crisis_available(self, *, allow_network):
        for season in crisis_v2_assets.SEASONS:
            try:
                for asset in crisis_archive_inputs(season).values():
                    await self.sources.acquire(asset, allow_network=allow_network)
            except ResourceUnavailable:
                continue
            return True
        return False

    async def _prepare_saved_schedule(
        self, settings, *, initial=False, stale=False, cross_base=False, sources=None, stock=None,
    ):
        sources = sources or self.sources
        scheduled = schedule.managed_schedule(settings["gachaSchedule"])
        rows = [(pool, mode, initial or cross_base) for pool, mode in scheduled.items() if initial or stale or cross_base]
        if not initial:
            rows.extend((pool, mode, True) for pool, mode in schedule.managed_schedule(settings.get("gachaPending", {})).items())
        effective = {} if initial else {pool: mode for pool, mode in scheduled.items() if not (stale or cross_base)}
        pending, checked = {}, {}

        async def available(asset, *, allow_network=False):
            key = asset, allow_network
            if key not in checked:
                try:
                    await sources.acquire(asset, allow_network=allow_network)
                except ResourceUnavailable:
                    checked[key] = False
                else:
                    checked[key] = True
            return checked[key]

        if rows:
            online = cross_base or (initial and sources.online_bootstrap)
            stock = stock or await sources.load_stock(allow_network=online)
            custom_pools = supported_local_pools(stock.index)
            for pool_id, mode, check in rows:
                startup_progress.tick()
                if pool_id in LOCAL_POOLS and pool_id not in custom_pools:
                    logger.warning("%s 所需的卡面或角色表未通过当前资源检查。", pool_id)
                    pending[pool_id] = mode
                    continue
                try:
                    names, histories = gacha_inputs({pool_id: mode}, stock.manifest, stock.index)
                    inputs = [sources.input_for_member(stock, name) for name in names]
                except (StockError, InvalidResource) as error:
                    log_off(f"gacha-pool:{pool_id}", str(error))
                    pending[pool_id] = mode
                    continue
                if not check:
                    effective[pool_id] = mode
                    continue
                for history in histories:
                    if history.local_alternative is None or not await available(history.local_alternative):
                        inputs.append(history.required)
                for asset in inputs:
                    if not await available(asset, allow_network=online):
                        pending[pool_id] = mode
                        break
                else:
                    effective[pool_id] = mode
        return {**settings, "gachaSchedule": effective, "gachaPending": pending}

    async def close(self):
        self.ready = False
        await self.storage.close()
        tasks = [task for task in (self.handoff_task, self.timed_refresh_task) if task is not None and not task.done()]
        for task in tasks:
            task.cancel()
        await asyncio.gather(*tasks, return_exceptions=True)
        self.pending_activation = None
        await self.jobs.close()

    async def resource_settings(self, change=None):
        if change is None:
            active = await run_file_operation(self.publications.current)
            if active is None:
                raise ResourceJobFailure("已生效资源尚未就绪。")
            draft = await run_file_operation(self.publications.draft, active)
        else:
            active, draft = await self.publications.stage_settings(
                lambda settings: self.updated_settings(change, settings), scope=change.scope,
            )
        desired = {**active.settings, **draft.changes}
        response = {
            "revision": active.revision,
            "draftRevision": draft.revision,
            "pending": [scope for scope, keys in RESOURCE_SETTING_KEYS.items() if draft.changes.keys() & set(keys)],
            "schedule": {**desired["gachaSchedule"], **desired.get("gachaPending", {})},
            "weeklySupply": desired["weeklySupply"],
            "sideStoryReopen": desired["sideStoryReopen"],
            "growthCost": desired.get("growthCost"),
            "customOperators": desired.get("customOperators", {}),
            "growthCostActive": {
                "setting": active.settings.get("growthCost"),
                "effective": active.settings.get("growthCostEffective") is True,
                "reason": active.settings.get("growthCostReason"),
            },
        }
        for feature in features.FEATURES:
            if feature.setting is not None and feature.admin_view is not None:
                response[feature.setting.key] = feature.admin_view(
                    {feature.setting.key: feature.setting.default, **desired}, active.settings,
                )
        return response

    async def prepare(self, request, active, progress):
        with resource_view(None, None):
            if request.scope == "prepare":
                return await self.prepare_inputs(request.input["assetIds"], active, progress)
            if active is None:
                raise ResourceJobFailure("已生效资源尚未就绪。")
            if request.scope == OFFICIAL_FILES:
                return await self.fetch_official_files(active, progress, request.input.get("parallel", PARALLEL_DOWNLOADS))
            if request.scope == "rebuild":
                draft = await run_file_operation(self.publications.draft, active)
                if draft.revision != request.input["draftRevision"] or not draft.changes:
                    raise ResourceRevisionConflict("保存的资源设定已更新，请重新确认后重建。")
                settings = {**active.settings, **draft.changes}
            else:
                settings = self.updated_settings(request, active.settings)
            return await build_resource_candidate(self.publications, self.sources, settings, allow_network=True, progress=progress)

    def updated_settings(self, request, settings):
        settings = settings.copy()
        match request.scope:
            case "weekly-supply":
                settings["weeklySupply"] = request.input["enabled"]
            case "side-story-reopen":
                settings["sideStoryReopen"] = _reopen_settings(request.input)
            case "growth-cost":
                settings["growthCost"] = growth_setting_value(parse_growth_setting(request.input))
            case "custom-operators":
                key, enabled = request.input["operatorId"], request.input["enabled"]
                operator = const_json_loader.local_operator.configured.get(key)
                if operator is None:
                    raise ResourceJobFailure("找不到这名自定义干员。", status_code=404, retryable=False)
                settings["customOperators"] = {**settings.get("customOperators", {}), key: enabled}
                # Saved with the switch, so that saving again after her files changed is a change to rebuild.
                digests = dict(settings.get("customOperatorFiles", {}))
                if enabled:
                    digests[key] = operator.digest
                else:
                    digests.pop(key, None)
                settings["customOperatorFiles"] = digests
            case "pool-schedules":
                pool_id, mode = request.input.get("poolId"), request.input["mode"]
                category = request.input.get("category")
                allowed = schedule.editable_pool_ids(settings["gachaPoolIds"], category)
                current = settings["gachaSchedule"]
                pending = settings.get("gachaPending", {})
                if pool_id is None:
                    selected = allowed if mode == "open" else schedule.editable_pool_ids(
                        current.keys() | pending.keys(), category,
                    )
                    if category is None:
                        selected -= LOCAL_POOLS.keys()
                elif pool_id not in allowed:
                    raise ResourceJobFailure("找不到可调整档期的卡池。", status_code=404, retryable=False)
                else:
                    selected = {pool_id}
                settings["gachaSchedule"] = schedule.apply_schedule_selection(current, selected, mode)
                settings["gachaPending"] = schedule.apply_schedule_selection(pending, selected, "default")
            case scope:
                feature = next(f for f in features.FEATURES if f.setting is not None and f.setting.scope == scope)
                settings[feature.setting.key] = feature.setting.to_value(request.input)
        return settings

    async def prepare_inputs(self, asset_ids, active, progress):
        if active is None:
            raise ResourceJobFailure("已生效资源尚未就绪。")
        snapshot = self.publications.snapshot(active.version)
        if snapshot is None:
            raise ResourceJobFailure("已生效的资源版本不可读取。")
        assets, inputs, cached_inputs = {}, {}, {}
        crisis_inputs = {asset.filename: asset for asset in all_crisis_archive_inputs()}
        for asset_id in asset_ids:
            if asset_id == BLACKFLOW_REPAIR.stage:
                stock = await self.sources.load_stock(allow_network=True, on_progress=progress.resource)
                repair = rogue_repair_input(stock.manifest_bytes, stock.raw_index, enabled=True)
                if repair is None:
                    raise ResourceJobFailure(
                        f"当前资源没有需要修复的 {asset_id} 关卡场景（已单独提供，或当前资源没有此场景）。",
                        status_code=409, retryable=False,
                    )
                inputs[asset_id] = repair
                continue
            download = snapshot.files.get(asset_id)
            if download is None:
                if asset_id in crisis_inputs:
                    inputs[asset_id] = crisis_inputs[asset_id]
                    continue
                raise ResourceJobFailure(f"资源 {asset_id} 未登记。", status_code=404, retryable=False)
            if download.ref is not None:
                path = await asyncio.to_thread(snapshot.cache.read_object, download.ref)
                assets[asset_id] = AcquiredResource(download.ref, path, "冻结版本", cached=True)
                cached_inputs[asset_id] = AssetInput(
                    "Android", snapshot.version, asset_id,
                    transport=(Digest("sha256", download.ref.sha256, download.ref.size),),
                )
            else:
                inputs[asset_id] = self.sources.input_for_download(download, asset_id)
        progress.resources((*cached_inputs.values(), *inputs.values()))
        for descriptor in cached_inputs.values():
            progress.resource(ResourceProgress("available", descriptor, source="冻结版本", cached=True))
        for asset_id, descriptor in inputs.items():
            assets[asset_id] = await self.sources.acquire(descriptor, allow_network=True, on_progress=progress.resource)
        return PreparedInputs(assets)

    async def original_files(self, active):
        """The official files the active publication's client can need back; none without a held base manifest."""
        revision, files = self._originals
        if revision != active.revision:
            try:
                manifest = await self.sources.held_manifest()
            except ResourceUnavailable:
                return {}
            files = await run_file_operation(original_files, self.sources, manifest, self.publications)
            self._originals = active.revision, files
        return files

    async def official_files_state(self):
        def summary(files):
            return {"files": len(files), "bytes": sum(files.values())}

        active = self.publications.current()
        originals = await self.original_files(active)
        missing = await run_file_operation(missing_files, self.sources, active, originals)
        return {
            "total": summary(official_files(active) | originals), "missing": summary(missing),
            "job": await self.jobs.latest(OFFICIAL_FILES),
        }

    async def _fetch(self, assets, progress, parallel):
        """Fetch the assets a few at a time; return those that failed."""
        progress.resources(assets)
        slots = asyncio.Semaphore(parallel)
        failed = []

        async def fetch(asset):
            async with slots:
                try:
                    await self.sources.acquire(asset, allow_network=True, on_progress=progress.resource)
                except ResourceUnavailable as error:
                    logger.warning("Could not fetch an official file: %s", error)
                    failed.append(asset)

        async with asyncio.TaskGroup() as group:
            for asset in assets:
                group.create_task(fetch(asset))
        return failed

    async def fetch_official_files(self, active, progress, parallel):
        """Fetch the listed files, the few base bundles that builds edit and the originals a client can need back."""
        stock = await self.sources.load_stock(allow_network=True)
        base = await run_file_operation(base_inputs, self.sources, stock, active.settings["gachaPoolIds"])
        changed = await run_file_operation(changed_files, self.publications)
        # Kept by name, so that they stay wanted after the publications that changed them are removed.
        await run_file_operation(remember_originals, self.sources, changed | {asset.filename for asset in base})
        self._originals = None, {}
        originals = await self.original_files(active)
        wanted = await run_file_operation(files_to_cache, self.sources, active, originals)
        needed, free = sum(wanted.values()), shutil.disk_usage(self.sources.cache.root).free
        if needed > free:
            raise ResourceJobFailure(f"存储空间不足：还需要约 {needed >> 20} MB，可用 {free >> 20} MB。")
        # The whole list comes first, so that the count the player sees ends with the work.
        progress.resources(dict.fromkeys([*wanted, *base]))
        failed = await self._fetch(wanted, progress, parallel)
        archives = {asset.filename: asset for asset in originals}
        for asset in base:
            if asset.member is not None and asset.filename in archives:
                await self.sources.acquire_member(asset, archives[asset.filename])
        failed += await self._fetch(dict.fromkeys(base), progress, parallel)
        # A file that came with other content than listed counts as failed too.
        failed += await run_file_operation(files_to_cache, self.sources, active, originals)
        if self.generator_error is not None and (self.handoff_task is None or self.handoff_task.done()):
            await self._rebuild_in_background()
        return FetchedFiles(tuple(dict.fromkeys(asset.relative_path for asset in failed)))

    async def legacy_save(self, scope, input, revision):
        request = ResourceJobRequest(scope=scope, input=input, baseRevision=revision, requestId=uuid4().hex)
        try:
            job = await self.jobs.submit(request)
        except ResourceJobConflict as error:
            raise HTTPException(409, str(error)) from error
        except ResourceJobFailure as error:
            raise HTTPException(error.status_code, str(error)) from error
        result = await self.jobs.wait(job["jobId"])
        if result is None or result["status"] != "done":
            error = result["error"] if result else None
            if error is None:
                raise HTTPException(503, "资源任务尚未完成。")
            raise HTTPException(error["statusCode"], error["message"])
        committed = await asyncio.to_thread(self.publications.result, job["jobId"])
        if committed is None or (committed.revision, committed.version) != (result["result"]["revision"], result["result"]["resVersion"]):
            raise HTTPException(503, "资源任务的提交记录不可用。")
        return committed

    def candidate_version(self, version):
        prefix = schedule.base_version().rpartition("-")[0] + "-"
        suffix = version.removeprefix(prefix)
        return version.startswith(prefix) and len(suffix) == 16 and all(char in "0123456789abcdef" for char in suffix)

    def redirects(self):
        """Whether the client loads the game's own files from the official CDN instead of from this server."""
        return const_json_loader[CONFIG_JSON]["redirect_asset"] and not self.sources.mirrors

    async def download(self, version, filename, *, local_only, force_local=False):
        """The local path of a file, or the CDN address of an unchanged one."""
        snapshot = await asyncio.to_thread(self.publications.snapshot, version)
        if snapshot is None:
            if self.publications.manages(version):
                raise HTTPException(404, "资源版本未发布。")
            return None
        if filename == runtime_assets.MANIFEST_NAME:
            return snapshot.manifest
        item = snapshot.files.get(filename)
        if item is None:
            raise HTTPException(404, "资源未列入该版本。")
        if item.ref is not None:
            return await asyncio.to_thread(snapshot.cache.read_object, item.ref)
        asset = self.sources.input_for_download(item, filename)
        if self.redirects() and not (local_only or force_local):
            # The client may be offline, so a file the server already holds comes from here.
            if await asyncio.to_thread(available, self.sources, asset, item.size):
                if held := await self.sources.acquire_held(asset):
                    return held.path
            return OFFICIAL_ANDROID.url(asset)
        try:
            result = await self.sources.acquire(asset, allow_network=not local_only)
        except ResourceUnavailable as error:
            raise HTTPException(404 if local_only else 503, str(error)) from error
        return result.path


def resource_overlay_items():
    runtime, active = resource_runtime(), active_resources()
    if runtime is None or active is None:
        return []
    current = generator_fingerprint.with_operators(runtime.generator_current, active.settings)
    stored = active.settings.get("generatorFingerprint")
    if current is None:
        code, reason = "fingerprint-unavailable", "无法计算资源生成指纹。"
    elif runtime.handoff_task is not None and not runtime.handoff_task.done():
        code, reason = "handoff-running", "资源正在后台重建，完成后下次进入游戏时生效。"
    elif runtime.pending_activation is not None:
        code, reason = "handoff-pending-entry", "资源已在后台重建，下次进入游戏时生效。"
    elif stored == current:
        code, reason = None, None
    elif runtime.generator_error is not None:
        code, reason = "generator-error", runtime.generator_error
    elif stored is None:
        code, reason = "optional-missing", "可选资源缺失，下次启动重试。"
    else:
        code, reason = "fingerprint-stale", "资源生成指纹已过期，下次启动重建。"
    items = [{"id": GENERATOR_ROW, "state": "off" if reason else "on", "reason": reason, "code": code}, *warning_items()]
    if missing := active.settings.get("garrisonMissing"):
        items.append({"id": "garrison:assets", "state": "off", "reason": "卫戍协议缺少资源：" + "、".join(missing)})
    if reason := active.settings.get("customOperatorReason"):
        items.append({"id": "custom-operator:publication", "state": "off", "reason": reason})
    return items


def runtime_for_app(app):
    embedded = getattr(app.state, "obc_embedded_runtime", False)
    delivery = getattr(app.state, "obc_delivery", None)
    if embedded and (not isinstance(delivery, dict) or delivery.get("stateEpoch") != OPENING_STATE_EPOCH):
        return None
    if not schedule.schedule_supported():
        return None
    if not embedded and not (os.environ.get("OBS_RESOURCE_MANAGER") == "1" or online_bootstrap_enabled()):
        return None
    roots = runtime_assets.read_roots()
    if embedded and (roots[0].release is None or roots[0].generated is None):
        return None
    flag = isinstance(delivery, dict) and type(delivery.get("startupProgress")) is int and delivery["startupProgress"] == 1
    return OpeningResourceRuntime(roots, progress_launcher=flag and startup_progress.installed())


def require_resource_runtime(request: Request):
    runtime = getattr(request.app.state, "opening_resources", None)
    if runtime is None:
        raise HTTPException(404, "当前服务未启用资源任务。")
    if not runtime.ready:
        raise HTTPException(503, "资源管理器尚未就绪。")
    return runtime


def require_resource_jobs(request: Request):
    runtime = getattr(request.app.state, "opening_resources", None)
    if runtime is None or not runtime.ready:
        raise HTTPException(404, "当前服务未启用资源任务。")
    return runtime.jobs
