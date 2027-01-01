import asyncio
from collections.abc import Awaitable, Callable, Iterable, Mapping
from dataclasses import asdict, dataclass
from functools import partial
from hashlib import sha256
import logging
import re
from time import monotonic, time_ns
from typing import Literal

from pydantic import (
    BaseModel, ConfigDict, Field, FiniteFloat, StrictBool, StrictInt, StrictStr, model_validator,
)

from .. import features
from ..features.base import check_distinct
from ..gacha.schedule import PoolCategory
from .inputs import (
    AcquiredResource, AssetInput, InvalidResource, MemberMismatch, ResourceProgress, ResourceUnavailable,
    acquisition_lock, lock_file, request_key, run_file_operation,
)
from ..char_build.upgrade_cost import parse_growth_setting
from .patch import ResourcePatchError
from .publications import (
    ActiveResources, FrozenResources, ResourcePublicationError, ResourcePublications, ResourceRevisionConflict,
    json_bytes, read_json, write_atomic,
)
from .sources import base_pins
from .stock_base import ASSET_LABELS, StockError


logger = logging.getLogger(__name__)
PENDING = {"queued", "running"}
OFFICIAL_FILES = "official-files"
PARALLEL_DOWNLOADS = 8
PROGRESS_INTERVAL = 0.25


class _Input(BaseModel):
    model_config = ConfigDict(extra="forbid")


class _PoolInput(_Input):
    mode: Literal["default", "open", "closed"]
    poolId: StrictStr | None = Field(default=None, min_length=1)
    category: PoolCategory | None = None

    @model_validator(mode="after")
    def check_selection(self):
        if self.poolId is not None and self.category is not None:
            raise ValueError("Choose either a pool or a category")
        if self.mode == "closed" and self.poolId is None:
            raise ValueError("Closing a pool requires its ID")
        return self


class _WeeklyInput(_Input):
    enabled: StrictBool


class _ActivityInput(_Input):
    activityId: StrictStr | None = Field(default=None, min_length=1)
    battleEndTime: StrictInt | None = None

    @model_validator(mode="after")
    def check_selection(self):
        if not self.model_fields_set:
            raise ValueError("Choose an activity or an end time")
        return self


class _GrowthCostInput(_Input):
    multiplier: FiniteFloat = Field(ge=0, le=10, strict=True)
    rounding: Literal["up", "down", "nearest"]

    @model_validator(mode="after")
    def check_setting(self):
        parse_growth_setting(self.model_dump())
        return self


class _OperatorInput(_Input):
    operatorId: StrictStr = Field(min_length=1)
    enabled: StrictBool


class _PrepareInput(_Input):
    assetIds: list[StrictStr] = Field(min_length=1)

    @model_validator(mode="after")
    def check_selection(self):
        if not all(self.assetIds) or len(set(self.assetIds)) != len(self.assetIds):
            raise ValueError("Choose distinct asset IDs")
        return self


class _RebuildInput(_Input):
    draftRevision: StrictInt = Field(ge=1)


class _OfficialFilesInput(_Input):
    parallel: Literal[4, 8, 16, 32] = PARALLEL_DOWNLOADS


_BUILTIN_INPUTS = {
    "pool-schedules": _PoolInput, "weekly-supply": _WeeklyInput, "side-story-reopen": _ActivityInput,
    "growth-cost": _GrowthCostInput, "custom-operators": _OperatorInput,
}
check_distinct(
    "scope", (f.setting.scope for f in features.FEATURES if f.setting),
    (*_BUILTIN_INPUTS, "prepare", "rebuild", OFFICIAL_FILES),
)
_SETTING_INPUTS = {**_BUILTIN_INPUTS, **{f.setting.scope: f.setting.input_model for f in features.FEATURES if f.setting}}
ResourceSettingScope = Literal[tuple(_SETTING_INPUTS)]


class ResourceSettingRequest(_Input):
    scope: ResourceSettingScope
    input: dict

    @model_validator(mode="after")
    def check_input(self):
        self.input = _SETTING_INPUTS[self.scope].model_validate(self.input).model_dump(exclude_unset=True)
        return self


class ResourceJobRequest(_Input):
    scope: ResourceSettingScope | Literal["prepare", "rebuild", OFFICIAL_FILES]
    input: dict
    baseRevision: StrictInt = Field(ge=0)
    requestId: StrictStr = Field(min_length=1, max_length=128)

    @model_validator(mode="after")
    def check_input(self):
        model = {
            **_SETTING_INPUTS, "prepare": _PrepareInput, "rebuild": _RebuildInput, OFFICIAL_FILES: _OfficialFilesInput,
        }[self.scope]
        self.input = model.model_validate(self.input).model_dump(exclude_unset=True)
        return self


class ResourceJobConflict(ValueError):
    pass


class ResourceJobFailure(ValueError):
    def __init__(self, message, *, status_code=503, retryable=True):
        super().__init__(message)
        self.status_code = status_code
        self.retryable = retryable


@dataclass(frozen=True)
class ApplyResources:
    frozen: FrozenResources
    settings: dict


@dataclass(frozen=True)
class PreparedInputs:
    assets: Mapping[str, AcquiredResource]


@dataclass(frozen=True)
class FetchedFiles:
    failed: tuple[str, ...]


class JobProgress:
    def __init__(self):
        self._loop = asyncio.get_running_loop()
        self._events = asyncio.Queue()
        self._closed = False

    def _put(self, event):
        if not self._closed:
            self._events.put_nowait(event)
            if event is None:
                self._closed = True

    def resources(self, assets: Iterable[AssetInput]):
        self._loop.call_soon_threadsafe(self._put, ("resources", tuple(assets)))

    def resource(self, event: ResourceProgress):
        self._loop.call_soon_threadsafe(self._put, ("resource", event))

    def compile(self, finished, total, name):
        self._loop.call_soon_threadsafe(self._put, ("compile", (finished, total, name)))

    def phase(self, phase: Literal["checking", "compiling", "verifying"]):
        self._loop.call_soon_threadsafe(self._put, ("phase", phase))

    def _finish(self):
        self._loop.call_soon_threadsafe(self._put, None)


PrepareJob = Callable[
    [ResourceJobRequest, ActiveResources | None, JobProgress], Awaitable[ApplyResources | PreparedInputs | FetchedFiles],
]


class _ProgressState:
    def __init__(self, job):
        self.job = job
        self.inputs = {}
        self.transfers = {}

    def _download(self, key, event):
        current = self.transfers.get(key)
        if event.kind == "download_started" or current is not None:
            self.transfers[key] = {
                "filename": event.asset.filename, "source": event.source, "received": event.received, "total": event.total,
            }
        self.job["download"] = self.transfers.get(key)
        self.job.update(phase="downloading", issue=None)

    def _resource(self, event):
        key = request_key(event.asset)
        self.inputs.setdefault(key, None)
        if event.kind in {"download_started", "download_bytes"}:
            self._download(key, event)
            return
        if event.kind == "verifying":
            self.job["phase"] = "verifying"
        elif event.kind == "available":
            self.inputs[key] = "cached" if event.cached else "downloaded"
            issue = self.job["issue"]
            if issue is not None and issue["filename"] == event.asset.filename:
                self.job["issue"] = None
        elif event.kind == "source_failed":
            self.job["issue"] = {"filename": event.asset.filename, "source": event.source, "reason": event.reason}
        if event.kind in {"available", "source_failed"}:
            self.transfers.pop(key, None)
            self.job["download"] = next(iter(self.transfers.values()), None)
            if self.transfers:
                self.job["phase"] = "downloading"
            elif event.kind == "available":
                self.job["phase"] = "checking"

    def update(self, kind, value):
        if kind == "phase":
            self.job["phase"] = value
        elif kind == "compile":
            finished, total, name = value
            self.job.update(phase="compiling", compile={"finished": finished, "total": total, "name": name})
        elif kind == "resources":
            for asset in value:
                self.inputs.setdefault(request_key(asset), None)
        else:
            self._resource(value)
        cached = sum(state == "cached" for state in self.inputs.values())
        downloaded = sum(state == "downloaded" for state in self.inputs.values())
        self.job["resources"] = {
            "required": len(self.inputs), "cached": cached, "downloaded": downloaded,
            "pending": len(self.inputs) - cached - downloaded,
        }


def _job_id(request_id):
    return sha256(request_id.encode()).hexdigest()


def _failure(message, status_code, *, retryable=True, code="failed"):
    return {"code": code, "message": message, "retryable": retryable, "statusCode": status_code}


def _resource_failure(error):
    if isinstance(error, ResourceUnavailable) and error.asset.source == "en":
        return _failure(f"缺少国际服资源 {error.asset.filename}，请联网后重试。", 503)
    mismatches = error.mismatches if isinstance(error, ResourceUnavailable) else ()
    for source, mismatch in reversed(mismatches):
        if not isinstance(mismatch, MemberMismatch):
            continue
        asset = error.asset
        kind = pins.obs_inputs.get(asset.filename) if (pins := base_pins(asset.version)) else None
        label = "寻访脚本资源" if kind == "scripts" else ASSET_LABELS.get(kind)
        name = f"{label}（{asset.filename}）" if label else f"资源 {asset.filename}"
        observed, container = mismatch.observed, mismatch.container
        key = f"{asset.version}\n{asset.filename}\n{observed.value}"
        detail = {
            "id": sha256(key.encode()).hexdigest()[:32], "version": asset.version, "filename": asset.filename,
            "member": mismatch.member, "kind": kind, "label": label, "obsInput": kind is not None, "source": source,
            "expected": asdict(mismatch.expected), "observed": {"sha256": observed.value, "size": observed.size},
            "container": {"sha256": container.value, "size": container.size} if container else None,
        }
        return dict(_failure(f"{name}解包后的内容与固定校验值不一致。", 503, code="member_mismatch"), mismatch=detail)
    return _failure(str(error), 503)


def _applied(job, committed):
    job.update(
        status="done", error=None, download=None,
        result={"kind": "applied", "revision": committed.revision, "resVersion": committed.version},
    )


def _failed_files(paths):
    names = "、".join(path.rpartition("/")[2] for path in paths[:5]) + (" 等" if len(paths) > 5 else "")
    return f"{len(paths)} 个文件未能下载，可以重试：{names}"


def _interrupted(job):
    job.update(status="interrupted", download=None, error=_failure("资源任务已中断，可以重新提交。", 503, code="interrupted"))


class ResourceJobs:
    def __init__(self, publications: ResourcePublications, prepare: PrepareJob):
        self.publications = publications
        self.prepare = prepare
        self.root = publications.state / "jobs"
        self._workers = set()
        self._closing = False

    def _path(self, job_id):
        return self.root / f"{job_id}.json"

    def _lease(self, job_id):
        directory = self.root / "leases"
        directory.mkdir(parents=True, exist_ok=True)
        stream = (directory / f"{job_id}.lock").open("a+b")
        try:
            stream.seek(0)
            if lock_file(stream):
                return stream
        except BaseException:
            stream.close()
            raise
        stream.close()
        return None

    async def _save(self, job):
        job["sequence"] += 1
        await run_file_operation(write_atomic, self._path(job["jobId"]), json_bytes(job))

    def _current_result(self, job):
        if job["scope"] != "prepare" and job["phase"] == "applying" and job["status"] != "done":
            if committed := self.publications.result(job["jobId"]):
                _applied(job, committed)
                return True
        return False

    @staticmethod
    def _view(job, active):
        result = job["result"]
        current = active is not None and active.job_id == job["jobId"] if result and result["kind"] == "applied" else None
        return dict(job, current=current, currentRevision=active.revision if active else 0)

    def _read(self, job_id):
        job = read_json(self._path(job_id))
        if job is None or (job["status"] not in PENDING and (job["phase"] != "applying" or job["status"] == "done")):
            return job
        lease = self._lease(job_id)
        if lease is None:
            if self._current_result(job):
                job["sequence"] += 1
            return job
        with lease:
            # A worker can finish between the initial read and taking its lease.
            job = read_json(self._path(job_id))
            if job is None:
                return None
            if not self._current_result(job):
                if job["status"] not in PENDING:
                    return job
                _interrupted(job)
            job["sequence"] += 1
            try:
                write_atomic(self._path(job_id), json_bytes(job))
            except OSError:
                # A write failure must not make an ownerless job appear active indefinitely.
                logger.debug("Could not save recovered resource job %s", job_id, exc_info=True)
            return job

    def _get(self, job_id):
        job = self._read(job_id)
        return self._view(job, self.publications.current()) if job is not None else None

    async def get(self, job_id):
        if re.fullmatch(r"[0-9a-f]{64}", job_id) is not None:
            return await run_file_operation(self._get, job_id)
        return None

    def _list_view(self):
        jobs = [job for path in self.root.glob("*.json") if (job := self._read(path.stem)) is not None]
        jobs.sort(key=lambda job: (job["createdAt"], job["jobId"]), reverse=True)
        active = self.publications.current()
        views, scopes = [], set()
        for index, job in enumerate(jobs):
            if index < 40 or job["status"] in PENDING or job["scope"] not in scopes:
                views.append(self._view(job, active))
            scopes.add(job["scope"])
        return {
            "revision": active.revision if active else 0, "resVersion": active.version if active else None,
            "jobs": views,
        }

    async def list(self):
        return await run_file_operation(self._list_view)

    async def latest(self, scope):
        return next((job for job in (await self.list())["jobs"] if job["scope"] == scope), None)

    async def cancel(self, job_id):
        """Stop a download of the official files; the finished ones stay in the cache."""
        job = await self.get(job_id)
        if job is None:
            return None
        if job["scope"] != OFFICIAL_FILES:
            raise ResourceJobConflict("只能停止官方资源的下载。")
        workers = [worker for worker in self._workers if worker.get_name() == job_id]
        for worker in workers:
            worker.cancel()
        await asyncio.gather(*workers, return_exceptions=True)
        return await self.get(job_id)

    async def submit(self, request: ResourceJobRequest):
        job_id = _job_id(request.requestId)
        data = request.model_dump()
        async with acquisition_lock(self.root / "index.lock"):
            if existing := await self.get(job_id):
                if json_bytes({key: existing[key] for key in data}) != json_bytes(data):
                    raise ResourceJobConflict("此请求标识已用于另一项资源任务。")
                return existing
            if self._closing:
                raise ResourceJobFailure("资源任务服务正在停止。")
            if request.scope == "rebuild":
                for job in (await self.list())["jobs"]:
                    if job["scope"] == "rebuild" and job["status"] in PENDING:
                        if job["baseRevision"] == request.baseRevision and job["input"] == request.input:
                            return job
                        raise ResourceJobConflict("已有资源重建正在处理，请等待任务结束。")
                active = await run_file_operation(self.publications.current)
                draft = await run_file_operation(self.publications.draft, active) if active is not None else None
                if (active is None or active.revision != request.baseRevision
                        or draft.revision != request.input["draftRevision"] or not draft.changes):
                    raise ResourceJobConflict("保存的资源设定已更新，请重新确认后重建。")
            if request.scope == OFFICIAL_FILES:
                running = await self.latest(OFFICIAL_FILES)
                if running is not None and running["status"] in PENDING:
                    return running
            lease = self._lease(job_id)
            if lease is None:
                raise ResourceJobConflict("此资源任务正在启动。")
            try:
                active = await run_file_operation(self.publications.current)
                job = dict(
                    data, jobId=job_id, sequence=0, createdAt=time_ns() // 1_000_000, status="queued", phase="queued",
                    resources={"required": 0, "cached": 0, "downloaded": 0, "pending": 0},
                    download=None, compile=None, issue=None, result=None, error=None,
                )
                try:
                    await self._save(job)
                except asyncio.CancelledError:
                    if self._path(job_id).is_file():
                        self._start(job, lease)
                        lease = None
                    raise
                self._start(job, lease)
                lease = None
                return self._view(job, active)
            finally:
                if lease is not None:
                    lease.close()

    def _start(self, job, lease):
        worker = asyncio.create_task(self._run(job), name=job["jobId"])
        self._workers.add(worker)
        worker.add_done_callback(partial(self._worker_done, lease))

    def _worker_done(self, lease, worker):
        lease.close()
        self._workers.discard(worker)
        if not worker.cancelled() and (error := worker.exception()) is not None:
            logger.error("Resource job worker could not persist its result", exc_info=error)

    async def _checkpoint(self, job, progress):
        state = _ProgressState(job)
        deadline = monotonic() + PROGRESS_INTERVAL
        dirty = False
        while True:
            try:
                if dirty:
                    async with asyncio.timeout(max(0, deadline - monotonic())):
                        event = await progress._events.get()
                else:
                    event = await progress._events.get()
            except TimeoutError:
                await self._save(job)
                deadline = monotonic() + PROGRESS_INTERVAL
                dirty = False
                continue
            if event is None:
                if dirty:
                    await self._save(job)
                return
            kind, value = event
            old_phase = job["phase"]
            state.update(kind, value)
            if old_phase != job["phase"] or (kind == "resource" and value.kind == "download_started") or monotonic() >= deadline:
                await self._save(job)
                deadline = monotonic() + PROGRESS_INTERVAL
                dirty = False
            else:
                dirty = True

    async def _prepare(self, job, request, active):
        progress = JobProgress()
        observer = asyncio.create_task(self._checkpoint(job, progress))
        try:
            return await self.prepare(request, active, progress)
        finally:
            progress._finish()
            try:
                await asyncio.shield(observer)
            except asyncio.CancelledError:
                await asyncio.gather(observer, return_exceptions=True)
                raise

    async def _run(self, job):
        try:
            await self._execute(job)
        except asyncio.CancelledError:
            await self._finish_interrupted(job)
            raise
        except (ResourceJobFailure, ResourceUnavailable, InvalidResource, ResourcePublicationError, ResourcePatchError, StockError, OSError) as error:
            await self._finish_error(job, error)
        except Exception as error:
            logger.exception("Resource job %s failed", job["jobId"])
            await self._finish_error(job, error)

    async def _execute(self, job):
        request = ResourceJobRequest(**{key: job[key] for key in ResourceJobRequest.model_fields})
        active = await run_file_operation(self.publications.current)
        job.update(status="running", phase="checking")
        await self._save(job)
        if request.scope not in ("prepare", OFFICIAL_FILES) and request.baseRevision != (active.revision if active else 0):
            raise ResourceRevisionConflict("资源设置已更新，请重新读取后再提交。")
        prepared = await self._prepare(job, request, active)
        if request.scope == OFFICIAL_FILES:
            job.update(download=None, issue=None, result={"kind": "fetched", "failed": list(prepared.failed)})
            if prepared.failed:
                raise ResourceJobFailure(_failed_files(prepared.failed))
            job["status"] = "done"
            await self._save(job)
            return
        if request.scope == "prepare":
            job.update(phase="verifying", download=None)
            await self._save(job)
            assets = await run_file_operation(self._verify_prepared, prepared, request.input["assetIds"])
            job.update(status="done", result={"kind": "cached", "assets": assets}, issue=None)
            await self._save(job)
            return
        else:
            if not isinstance(prepared, ApplyResources):
                raise ResourceJobFailure("应用任务未返回资源快照和设置。")
            job.update(phase="applying", download=None, issue=None)
            await self._save(job)
            draft = {"draft_revision": request.input["draftRevision"]} if request.scope == "rebuild" else {}
            await self.publications.activate(
                prepared.frozen, prepared.settings, base_revision=request.baseRevision, job_id=job["jobId"], **draft,
            )
            if not await run_file_operation(self._current_result, job):
                raise ResourceJobFailure("资源设置尚未完成提交。")
        await self._save(job)

    def _verify_prepared(self, prepared, asset_ids):
        if not isinstance(prepared, PreparedInputs) or not isinstance(prepared.assets, Mapping) or set(prepared.assets) != set(asset_ids):
            raise ResourceJobFailure("资源准备结果与请求的资源列表不符。")
        assets, verified = [], set()
        for asset_id in asset_ids:
            asset = prepared.assets[asset_id]
            if not isinstance(asset, AcquiredResource):
                raise ResourceJobFailure(f"资源 {asset_id} 未返回已验证对象。")
            if asset.ref not in verified:
                try:
                    if asset.path.stat().st_size != asset.ref.size:
                        raise InvalidResource("cached object size changed")
                except (FileNotFoundError, InvalidResource) as error:
                    raise ResourceJobFailure(f"资源 {asset_id} 未通过当前本机缓存校验。") from error
                verified.add(asset.ref)
            assets.append({"assetId": asset_id, "object": asdict(asset.ref), "source": asset.source, "cached": asset.cached})
        return assets

    async def _finish_error(self, job, error):
        if job["scope"] == "prepare" and job["status"] == "done":
            job.update(status="running", result=None)
        if job["status"] != "done" and not await run_file_operation(self._current_result, job):
            if isinstance(error, ResourceRevisionConflict):
                failure = _failure("资源设置已更新，请重新读取后再提交。", 409, code="stale_revision")
            elif isinstance(error, ResourceJobFailure):
                failure = _failure(str(error), error.status_code, retryable=error.retryable)
            elif isinstance(error, (ResourceUnavailable, InvalidResource, ResourcePublicationError, ResourcePatchError, StockError)):
                failure = _resource_failure(error)
            else:
                logger.error("Resource job %s could not finish", job["jobId"], exc_info=error)
                failure = _failure("资源任务未能完成，请检查主机日志。", 503)
            job.update(status="failed", error=failure, download=None)
        await self._save(job)

    async def _finish_interrupted(self, job):
        if not await run_file_operation(self._current_result, job) and job["status"] in PENDING:
            _interrupted(job)
        await self._save(job)

    async def recover(self):
        async with acquisition_lock(self.root / "index.lock"):
            for path in self.root.glob("*.json"):
                await run_file_operation(self._read, path.stem)

    async def wait(self, job_id):
        while (job := await self.get(job_id)) is not None and job["status"] in PENDING:
            await asyncio.sleep(0.1)
        return job

    async def close(self):
        async with acquisition_lock(self.root / "index.lock"):
            self._closing = True
            workers = tuple(self._workers)
        for worker in workers:
            worker.cancel()
        await asyncio.gather(*workers, return_exceptions=True)
