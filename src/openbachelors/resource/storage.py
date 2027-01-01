"""What the resource caches hold on disk, and removing what nothing reads again."""
import asyncio
from collections import Counter
from contextlib import AsyncExitStack
from functools import partial
import json
import logging
from threading import Event

from ..gacha import schedule
from ..util.helper import get_asset_filename
from ..util.windows_sharing import retry_windows_sharing
from . import garrison
from .inputs import (
    InvalidResource, ObjectRef, ResourceCache, acquisition_lock, lock_file, remove_staging_lease, request_key,
    run_file_operation,
)
from .jobs import OFFICIAL_FILES
from .official_files import official_files
from .publications import ResourcePublicationError, read_download, read_json, write_atomic


GAME_FILES, OLD_VERSIONS, IN_USE = "game-files", "old-versions", "in-use"
CLEANABLE = (GAME_FILES, OLD_VERSIONS, OFFICIAL_FILES)
AUTOMATIC_DELAY_S = 30.0
logger = logging.getLogger(__name__)


class StorageBusy(ValueError):
    pass


def _size(path):
    try:
        return path.stat().st_size
    except FileNotFoundError:
        return 0


def _remove(path):
    size = _size(path)
    retry_windows_sharing(partial(path.unlink, missing_ok=True))
    return size


def _read_receipt(path):
    try:
        record = json.loads(retry_windows_sharing(path.read_bytes))
        return ObjectRef(**record["object"]), record.get("version")
    except (FileNotFoundError, KeyError, TypeError, ValueError):
        return None


def _downloads(directory):
    record = read_json(directory / "downloads.json")
    return tuple(map(read_download, record["files"].values())) if record else ()


def _dead_partials(cache):
    """Staged files whose writer was killed, each with its lease."""
    for path in (cache.root / "incoming").glob("*.partial"):
        lease = path.with_suffix(".lease")
        try:
            with lease.open("r+b") as owner:
                dead = lock_file(owner)
        except FileNotFoundError:
            dead = True
        if dead:
            yield path, lease


class _Store:
    """One resource-manager directory: its publications, and the receipts and objects of its cache."""

    def __init__(self, root):
        self.cache = ResourceCache(root / "cache")
        self.versions = {path: _downloads(path) for path in (root / "versions").glob("*") if path.is_dir()}
        self.objects = tuple((self.cache.root / "objects").glob("*/*"))  # before the receipts that name them
        receipts = (self.cache.root / "receipts").glob("*/*.json")
        found = {path.stem: receipt for path in receipts if (receipt := _read_receipt(path))}
        self.receipts = {key: ref for key, (ref, _) in found.items()}
        self.resource_versions = {key: version for key, (_, version) in found.items()}

    def published(self):
        return {row.ref.sha256 for rows in self.versions.values() for row in rows if row.ref is not None}

    def forget(self, key):
        """Drop a receipt; the next sweep takes its object unless something else names it."""
        del self.receipts[key]
        _remove(self.cache._receipt(key))
        _remove(self.cache.root / "locks" / f"{key}.lock")


class ResourceStorage:
    """Sorts and cleans the own generation and the shared cache; of older generations only copies of official files."""

    def __init__(self, runtime):
        self.runtime = runtime
        self.publications = runtime.publications
        self.sources = runtime.sources
        self._stopped = Event()
        self._task = None

    def busy(self):
        tasks = self.runtime.handoff_task, self.runtime.timed_refresh_task
        return bool(self.runtime.jobs._workers) or any(task is not None and not task.done() for task in tasks)

    def _stores(self):
        own, shared = self.publications.generated, self.sources.cache.root.parent
        return [_Store(root) for root in dict.fromkeys((own, shared, *self.publications.retained))]

    def _old_versions(self, own):
        active, pending = self.publications.current(), self.runtime.pending_activation
        kept = {active.version, active.previous_version, pending and pending.frozen.version}
        old = [path for path in own.versions if path.name not in kept]
        if len(old) == len(own.versions):
            raise ResourcePublicationError(f"The current resource version is unavailable: {active.version}")
        return old

    def _game_keys(self, store, rows):
        """The receipts of `store` for unchanged files of the game, as only `download` requests them."""
        sizes = {ref.size for ref in store.receipts.values() if ref.kind == "transport"}
        keys = set()
        for row in rows:
            # Without digests the request is the one that builds use for a table, so it does not tell them apart.
            digests = [item.md5 or item.sha256 for item in row.members]
            if row.ref is None and row.size in sizes and digests and all(digests):
                keys.add(request_key(self.sources.input_for_download(row, get_asset_filename(row.name))))
        return keys & store.receipts.keys()

    def _kept_rows(self, stores):
        old = self._old_versions(stores[0])
        return {row for store in stores for path, rows in store.versions.items() if path not in old for row in rows}

    def _official_keys(self):
        active = self.publications.current()
        keys = {request_key(asset) for asset in official_files(active)}
        # Keep local-only inputs too, including a completed rebuild awaiting activation.
        for publication in (active, self.runtime.pending_activation):
            if publication:
                for name in publication.settings.get("garrisonArchives", ()):
                    keys.add(request_key(garrison.archive_inputs()[name]))
        return keys

    def _former_inputs(self, store, kept):
        """The receipts of build inputs from a resource version that no kept publication stands on."""
        current = {schedule.base_version(), *(row.base_version for row in kept if row.ref is None)}
        return {
            key for key in store.receipts.keys() - self._official_keys()
            if (version := store.resource_versions[key]) is not None and version not in current
        }

    async def _original_keys(self):
        originals = await self.runtime.original_files(self.publications.current())
        return {request_key(asset) for asset in originals}

    def _usage(self, originals):
        stores, official = self._stores(), self._official_keys()
        kept_rows = self._kept_rows(stores)
        rows = {row for store in stores for rows in store.versions.values() for row in rows}
        files, sizes = Counter(), Counter()

        def count(category, path):
            files[category] += 1
            sizes[category] += _size(path)

        for store in stores:
            old = self._old_versions(store) if store is stores[0] else ()
            game = self._game_keys(store, rows) | (store.receipts.keys() & originals)
            former = self._former_inputs(store, kept_rows)
            owners = {}
            for key, ref in store.receipts.items():
                category = (
                    GAME_FILES if key in game else OFFICIAL_FILES if key in official
                    else OLD_VERSIONS if key in former else IN_USE
                )
                owners.setdefault(ref.sha256, set()).add(category)
            for path, published in store.versions.items():
                category = OLD_VERSIONS if path in old else IN_USE
                for row in published:
                    if row.ref is not None:
                        owners.setdefault(row.ref.sha256, set()).add(category)
                for file in path.glob("*"):
                    count(category, file)
            for path in store.objects:
                named = owners.get(path.name, {OLD_VERSIONS})
                count(next(item for item in (IN_USE, OFFICIAL_FILES, GAME_FILES, OLD_VERSIONS) if item in named), path)
            for path, _ in _dead_partials(store.cache):
                count(OLD_VERSIONS, path)
        return {
            "categories": [
                {"id": item, "files": files[item], "bytes": sizes[item], "cleanable": item in CLEANABLE}
                for item in (*CLEANABLE, IN_USE)
            ],
        }

    async def view(self):
        return {**await run_file_operation(self._usage, await self._original_keys()), "busy": self.busy()}

    def _take_over(self, store, shared):
        """Move the listed official files of a generation into the shared cache."""
        published = store.published()
        for asset in official_files(self.publications.current()):
            key = request_key(asset)
            ref = store.receipts.get(key)
            if ref is None or self._stopped.is_set():
                continue
            source = store.cache.object_path(ref)
            if shared.cache._read_receipt(shared.cache._receipt(key), asset.kind) is None and (
                source.is_file() or shared.cache.object_path(ref).is_file()
            ):
                # The receipt goes first: a sweep after a kill in between must not see an object without a name.
                write_atomic(shared.cache._receipt(key), store.cache._receipt(key).read_bytes())
                try:
                    # A publication for the rollback still serves this object.
                    (shared.cache.copy_object if ref.sha256 in published else shared.cache._install)(source, ref)
                except (InvalidResource, OSError) as error:
                    logger.warning("Could not take over %s/%s: %s", asset.version, asset.filename, error)
                    continue
            shared.receipts[key] = ref
            store.forget(key)

    def _forget_receipts(self, stores, categories, originals, automatic):
        shared = next(store for store in stores if store.cache.root == self.sources.cache.root)
        for store in stores:
            if store is not shared and OFFICIAL_FILES not in categories:
                self._take_over(store, shared)
        kept = self._kept_rows(stores)
        gone = {row for path in self._old_versions(stores[0]) for row in stores[0].versions[path]} - kept
        rows = gone | kept if GAME_FILES in categories else gone if OLD_VERSIONS in categories else ()
        for store in stores:
            keys = self._game_keys(store, rows)
            if GAME_FILES in categories:
                keys |= store.receipts.keys() & originals
            if automatic:
                keys -= originals  # a client that holds the whole game needs these again, maybe offline
            if OFFICIAL_FILES in categories:
                keys |= store.receipts.keys() & self._official_keys()
            if OLD_VERSIONS in categories:
                keys |= self._former_inputs(store, kept)
            for key in keys:
                if self._stopped.is_set():
                    return
                store.forget(key)

    def _remove_versions(self, own):
        freed = 0
        for path in self._old_versions(own):
            # Without its record a version does not exist for a build, whatever else is left of it.
            for file in sorted(path.iterdir(), key=lambda file: file.name != "downloads.json"):
                freed += _remove(file)
            path.rmdir()
            del own.versions[path]
        return freed

    def _sweep(self, stores):
        freed = 0
        for store in stores:
            named = store.published() | {ref.sha256 for ref in store.receipts.values()}
            unnamed = [path for path in store.objects if path.name not in named]
            for path in unnamed:
                if self._stopped.is_set():
                    return freed
                freed += _remove(path)
            for path, lease in list(_dead_partials(store.cache)):
                freed += _remove(path)
                remove_staging_lease(lease)
        return freed

    async def clean(self, categories, *, automatic=False):
        """Free the given categories; a new resource job waits for the end, a running one refuses the cleaning."""
        # Before the locks: reading the base manifest can take the storage lock itself.
        originals = await self._original_keys()
        async with AsyncExitStack() as locks:
            await locks.enter_async_context(acquisition_lock(self.runtime.jobs.root / "index.lock"))
            if self.busy():
                raise StorageBusy("有资源任务正在进行，请等它结束后再清理。")
            for root in dict.fromkeys((self.sources.cache.root, self.publications.cache.root)):
                await locks.enter_async_context(ResourceCache(root).storage_lock())
            stores = await run_file_operation(self._stores)
            await run_file_operation(self._forget_receipts, stores, categories, originals, automatic)
            freed = 0
            if OLD_VERSIONS in categories and not self._stopped.is_set():
                async with self.runtime._activation_lock, acquisition_lock(self.publications.state / "activation.lock"):
                    if not self.busy():
                        freed = await run_file_operation(self._remove_versions, stores[0])
            return freed + await run_file_operation(self._sweep, stores)

    async def _clean_automatically(self):
        # Where the server does not redirect, its copies of the game's files are what it serves.
        categories = (GAME_FILES, OLD_VERSIONS) if self.runtime.redirects() else (OLD_VERSIONS,)
        while True:
            await asyncio.sleep(AUTOMATIC_DELAY_S)
            try:
                freed = await self.clean(categories, automatic=True)
            except StorageBusy:
                continue
            except Exception:
                logger.exception("Could not clean the resource caches")
            else:
                logger.info("Cleaned the resource caches: %.1f MiB", freed / 2**20)
            return

    def start(self):
        self._task = asyncio.create_task(self._clean_automatically())

    async def close(self):
        self._stopped.set()
        if self._task is not None:
            self._task.cancel()
            await asyncio.gather(self._task, return_exceptions=True)
