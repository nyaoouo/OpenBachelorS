import asyncio
from contextlib import asynccontextmanager, contextmanager
from dataclasses import asdict, dataclass
from errno import EACCES, EAGAIN, EDEADLK
from hashlib import new, sha256
import json
import os
from pathlib import Path
import re
from string import Formatter
from tempfile import NamedTemporaryFile
from time import monotonic
from typing import Literal
from urllib.parse import quote, urlsplit
from uuid import uuid4
from zipfile import BadZipFile, ZipFile
from zlib import error as ZlibError

import httpx

from ..util import startup_progress
from ..util.helper import is_valid_asset_filename


ArtifactKind = Literal["member", "transport"]
BLOCK_SIZE = 1024 * 1024
PULSE_S = 0.5
HASH_LENGTHS = {"md5": 32, "sha256": 64}


class InvalidResource(ValueError):
    pass


class IncompleteTransfer(InvalidResource):
    def __init__(self):
        super().__init__("incomplete resource transfer")


class ResourceUnavailable(ValueError):
    def __init__(self, asset, attempts, mismatches=()):
        self.asset = asset
        self.attempts = tuple(attempts)
        self.mismatches = tuple(mismatches)
        reason = "; ".join(f"{source}: {problem}" for source, problem in attempts)
        super().__init__(f"{asset.version}/{asset.filename}: {reason or 'no matching local resource'}")


@dataclass(frozen=True)
class Digest:
    algorithm: str
    value: str
    size: int | None = None

    def __post_init__(self):
        length = HASH_LENGTHS.get(self.algorithm)
        if length is None or not re.fullmatch(f"[0-9a-f]{{{length}}}", self.value):
            raise ValueError("Expected a full lowercase SHA-256 or MD5 digest")
        if self.size is not None and (type(self.size) is not int or self.size < 0):
            raise ValueError("Expected a nonnegative resource size")

    def matches(self, measured, size):
        return measured[self.algorithm] == self.value and (self.size is None or self.size == size)


class TransportMismatch(InvalidResource):
    def __init__(self):
        super().__init__("transport checksum or size does not match")


class MemberMismatch(InvalidResource):
    def __init__(self, member: str, expected: Digest, observed: Digest, container: Digest | None):
        self.member = member
        self.expected = expected
        self.observed = observed
        self.container = container
        super().__init__(f"archive member checksum or size does not match: {member}")


@dataclass(frozen=True)
class AssetInput:
    platform: str
    version: str
    filename: str
    member: tuple[str, Digest] | None = None
    transport: tuple[Digest, ...] = ()
    complete_members: tuple[tuple[str, Digest], ...] = ()
    transport_size: int | None = None
    unverified: bool = False
    source: Literal["cn", "en"] = "cn"

    def __post_init__(self):
        if (
            self.source not in ("cn", "en")
            or not re.fullmatch(r"[A-Za-z0-9]+", self.platform)
            or not re.fullmatch(r"[A-Fa-f0-9_-]+", self.version)
            or not self.filename or not is_valid_asset_filename(self.filename)
        ):
            raise ValueError("Invalid resource platform, version, or transport filename")
        if self.unverified:
            if self.member is not None or self.transport or self.complete_members:
                raise ValueError("Invalid unverified resource request")
        elif self.member is None:
            if not (self.transport or self.complete_members):
                raise ValueError("Transport needs a full digest or complete archive membership")
        elif self.transport or self.complete_members or self.transport_size is not None:
            raise ValueError("Compilation input and transport are distinct requests")
        if self.transport_size is not None and (type(self.transport_size) is not int or self.transport_size < 0):
            raise ValueError("Expected a nonnegative transport size")
        members = (self.member,) if self.member else self.complete_members
        if any(not name for name, _ in members) or len({name for name, _ in members}) != len(members):
            raise ValueError("Invalid archive member declaration")

    @property
    def kind(self) -> ArtifactKind:
        return "member" if self.member is not None else "transport"

    @property
    def version_path(self):
        return self.version if self.source == "cn" else f"{self.source}/{self.version}"

    @property
    def relative_path(self):
        return f"{self.version_path}/{self.filename}"

    def stock_path(self, root: Path):
        """The development archives group versions under cdn/by-version and cdn/en/by-version."""
        if self.source != "cn" and root.name == "by-version":
            return root.parent / self.source / root.name / self.version / self.filename
        return root / self.relative_path


@dataclass(frozen=True)
class LocalAsset:
    path: Path
    name: str = "local"
    archive_member: str | None = None
    extracted: bool = False


@dataclass(frozen=True)
class RemoteSource:
    name: str
    url_template: str

    def __post_init__(self):
        fields = set()
        for _, field, spec, conversion in Formatter().parse(self.url_template):
            if field is None:
                continue
            if field not in ("platform", "version", "filename") or spec or conversion:
                raise ValueError("Invalid resource URL template field")
            fields.add(field)
        sample = urlsplit(self.url_template.format(platform="Android", version="01-01", filename="file.dat"))
        if not self.name or "filename" not in fields or sample.scheme not in ("http", "https") or not sample.hostname:
            raise ValueError("Expected a named HTTP resource source and filename template")

    def url(self, asset):
        return self.url_template.format(
            platform=quote(asset.platform, safe=""), version=quote(asset.version, safe=""),
            filename=quote(asset.filename, safe=""),
        )


@dataclass(frozen=True)
class ObjectRef:
    kind: ArtifactKind
    sha256: str
    size: int

    def __post_init__(self):
        if self.kind not in ("member", "transport"):
            raise ValueError("Invalid resource object kind")
        Digest("sha256", self.sha256, self.size)


@dataclass(frozen=True)
class AcquiredResource:
    ref: ObjectRef
    path: Path
    source: str
    cached: bool


@dataclass(frozen=True)
class ResourceProgress:
    kind: str
    asset: AssetInput
    source: str | None = None
    received: int = 0
    total: int | None = None
    reason: str | None = None
    cached: bool = False


def _pulse(last):
    """Report startup progress when PULSE_S has passed since `last`; return the new reference time."""
    now = monotonic()
    if now - last < PULSE_S:
        return last
    startup_progress.tick()
    return now


def copy_blocks(source, destination):
    last = monotonic()
    for block in iter(lambda: source.read(BLOCK_SIZE), b""):
        destination.write(block)
        last = _pulse(last)


def measure(stream, algorithms, output=None):
    hashes = {algorithm: new(algorithm, usedforsecurity=False) for algorithm in set(algorithms) | {"sha256"}}
    size = 0
    last = monotonic()
    for block in iter(lambda: stream.read(BLOCK_SIZE), b""):
        for digest in hashes.values():
            digest.update(block)
        if output is not None:
            output.write(block)
        size += len(block)
        last = _pulse(last)
    return {algorithm: digest.hexdigest() for algorithm, digest in hashes.items()}, size


def member_names(package):
    return [info.filename for info in package.infolist() if not info.is_dir()]


def check_transport(path, asset):
    with path.open("rb") as source:
        if asset.transport_size is not None and os.fstat(source.fileno()).st_size != asset.transport_size:
            raise InvalidResource("transport size does not match")
        measured, size = measure(source, (item.algorithm for item in asset.transport))
    if asset.unverified or any(digest.matches(measured, size) for digest in asset.transport):
        return ObjectRef("transport", measured["sha256"], size)
    if not asset.complete_members:
        raise TransportMismatch()
    expected = dict(asset.complete_members)
    with ZipFile(path) as package:
        names = member_names(package)
        if len(names) != len(expected) or set(names) != expected.keys():
            raise InvalidResource("transport archive membership does not match")
        for name, digest in asset.complete_members:
            with package.open(name) as member:
                hashes, member_size = measure(member, (digest.algorithm,))
            if not digest.matches(hashes, member_size):
                raise MemberMismatch(
                    name, digest, Digest("sha256", hashes["sha256"], member_size),
                    Digest("sha256", measured["sha256"], size),
                )
    return ObjectRef("transport", measured["sha256"], size)


def open_input(path):
    try:
        if not path.is_file():
            raise InvalidResource("local resource is missing or is not a file")
        return path.open("rb")
    except OSError as error:
        raise InvalidResource("local resource could not be opened") from error


def extract_member(source, destination, member, archive_member, extracted):
    name, digest = member
    if extracted:
        with open_input(source) as stream, destination.open("wb") as output:
            hashes, size = measure(stream, (digest.algorithm,), output)
    else:
        path = archive_member or name
        with open_input(source) as stream, ZipFile(stream) as package:
            if member_names(package).count(path) != 1:
                raise InvalidResource(f"archive member is missing or not unique: {path}")
            with package.open(path) as contents, destination.open("wb") as output:
                hashes, size = measure(contents, (digest.algorithm,), output)
    if not digest.matches(hashes, size):
        raise MemberMismatch(name, digest, Digest("sha256", hashes["sha256"], size), None)
    return ObjectRef("member", hashes["sha256"], size)


def lock_file(stream):
    if os.name == "nt":
        import msvcrt

        try:
            msvcrt.locking(stream.fileno(), msvcrt.LK_NBLCK, 1)
        except OSError as error:
            if error.errno in (EACCES, EAGAIN, EDEADLK):
                return False
            raise
    else:
        import fcntl

        try:
            fcntl.flock(stream.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            return False
    return True


@asynccontextmanager
async def acquisition_lock(path):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a+b") as stream:
        stream.seek(0)
        while not lock_file(stream):
            await asyncio.sleep(0.05)
        yield


def request_key(asset):
    fields = asdict(asset)
    # Earlier releases have already cached the default source under this key.
    if asset.source == "cn":
        del fields["source"]
    if not asset.unverified:
        del fields["unverified"]
    return sha256(json.dumps(fields, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def remove_staging_lease(path):
    try:
        path.unlink(missing_ok=True)
    except PermissionError as error:
        # The other closer can still have the lease open after the staged file was removed.
        if os.name != "nt" or getattr(error, "winerror", None) not in (5, 32, 33):
            raise


async def run_file_operation(function, *args, **kwargs):
    startup_progress.tick()
    task = asyncio.create_task(asyncio.to_thread(function, *args, **kwargs))
    try:
        return await asyncio.shield(task)
    except asyncio.CancelledError:
        # The acquisition lock and temporary file must outlive background I/O.
        while not task.done():
            try:
                await asyncio.shield(task)
            except asyncio.CancelledError:
                continue
            except Exception:
                break
        if not task.cancelled():
            task.exception()
        raise
    finally:
        startup_progress.tick()


def copy_published_file(source, target):
    """Install an immutable publication file, leaving the previous generation available."""
    target.parent.mkdir(parents=True, exist_ok=True)
    try:
        os.link(source, target)
        return
    except OSError:
        # A different volume, a filesystem without links or a previous interrupted restore.
        pass
    with NamedTemporaryFile(dir=target.parent, suffix=".partial", delete=False) as stream:
        pending = Path(stream.name)
    try:
        with source.open("rb") as reader, pending.open("wb") as writer:
            copy_blocks(reader, writer)
            writer.flush()
            os.fsync(writer.fileno())
        os.replace(pending, target)
    finally:
        pending.unlink(missing_ok=True)


class ResourceCache:
    def __init__(self, root, client=None):
        self.root = Path(root).resolve()
        self.client = client

    def storage_lock(self):
        return acquisition_lock(self.root / "locks" / "storage.lock")

    def object_path(self, ref):
        return self.root / "objects" / ref.sha256[:2] / ref.sha256

    def read_object(self, ref):
        path = self.object_path(ref)
        with path.open("rb") as stream:
            if os.fstat(stream.fileno()).st_size != ref.size:
                raise InvalidResource("cached object size changed")
        return path

    def store_transport(self, contents: bytes, sha256: str | None = None) -> ObjectRef:
        """Store verified transport bytes while the caller holds the storage lock for publication.

        A given `sha256` must equal the SHA-256 of `contents`; it is not re-checked.
        """
        ref = ObjectRef("transport", sha256 if sha256 is not None else new("sha256", contents).hexdigest(), len(contents))
        try:
            self.read_object(ref)
            return ref
        except (FileNotFoundError, InvalidResource):
            pass
        with self._staging_file() as pending:
            pending.write_bytes(contents)
            self._install(pending, ref)
        return ref

    def copy_object(self, path: Path, ref: ObjectRef) -> Path:
        """Copy a verified object while the caller holds the storage lock."""
        target = self.object_path(ref)
        try:
            if target.stat().st_size == ref.size:
                return target
        except FileNotFoundError:
            pass
        try:
            size = path.stat().st_size
        except OSError as error:
            raise InvalidResource("local resource could not be opened") from error
        if size != ref.size:
            raise InvalidResource("transport size does not match")
        copy_published_file(path, target)
        return target

    @contextmanager
    def _staging_file(self):
        pending = self.root / "incoming"
        pending.mkdir(parents=True, exist_ok=True)
        path = pending / f"{uuid4().hex}.partial"
        lease = path.with_suffix(".lease")
        owner = lease.open("x+b")
        try:
            with owner:
                if not lock_file(owner):
                    raise OSError("Could not acquire a resource staging lease")
                path.touch(exist_ok=False)
                try:
                    yield path
                finally:
                    path.unlink(missing_ok=True)
        finally:
            remove_staging_lease(lease)

    def _read_receipt(self, receipt, kind):
        try:
            record = json.loads(receipt.read_bytes())
            ref = ObjectRef(**record["object"])
            if ref.kind == kind and isinstance(record["source"], str):
                return AcquiredResource(ref, self.read_object(ref), record["source"], cached=True)
        except (FileNotFoundError, KeyError, TypeError, ValueError):
            return None

    def _receipt(self, key):
        return self.root / "receipts" / key[:2] / f"{key}.json"

    async def _local_sources(self, asset, key, local, retained):
        for candidate in local:
            yield candidate
        for cache in retained:
            recovered = await run_file_operation(cache._read_receipt, cache._receipt(key), asset.kind)
            if recovered is not None:
                yield LocalAsset(recovered.path, "retained-cache", extracted=asset.member is not None)

    def _install(self, path, ref):
        try:
            return self.read_object(ref)
        except (FileNotFoundError, InvalidResource):
            target = self.object_path(ref)
            target.parent.mkdir(parents=True, exist_ok=True)
        startup_progress.tick()
        with path.open("r+b") as handle:
            os.fsync(handle.fileno())
        try:
            os.replace(path, target)
        except PermissionError as error:
            # A different acquisition can publish these exact bytes at the same time.
            try:
                return self.read_object(ref)
            except (FileNotFoundError, InvalidResource):
                raise error from None
        return target

    def _verified_file(self, asset, local, pending, staged):
        """Check the bytes, in `pending` unless `local` is a staged transport already, and return their path and identity."""
        if asset.member is not None:
            return pending, extract_member(local.path, pending, asset.member, local.archive_member, local.extracted)
        if local.extracted or local.archive_member is not None:
            raise InvalidResource("a member source cannot be used as a download transport")
        if staged:
            return local.path, check_transport(local.path, asset)
        with open_input(local.path) as source, pending.open("wb") as destination:
            copy_blocks(source, destination)
        return pending, check_transport(pending, asset)

    def _check_input(self, asset, local, pending, record, staged):
        try:
            path, ref = self._verified_file(asset, local, pending, staged)
        except (BadZipFile, KeyError, NotImplementedError, RuntimeError, ZlibError) as error:
            raise InvalidResource("resource archive could not be verified") from error
        record.write_bytes(json.dumps({"object": asdict(ref), "source": local.name, "version": asset.version}).encode())
        for written in (path, record):
            startup_progress.tick()
            with written.open("r+b") as stream:
                os.fsync(stream.fileno())
        return path, ref

    def _admit(self, receipt, path, record, ref):
        target = self._install(path, ref)
        receipt.parent.mkdir(parents=True, exist_ok=True)
        os.replace(record, receipt)
        return target

    async def _cache_input(self, receipt, asset, local, *, staged=False):
        open_input(local.path).close()
        with self._staging_file() as pending, self._staging_file() as record:
            # Parallel downloads are checked and synced at the same time; the lock covers only the admission.
            path, ref = await run_file_operation(self._check_input, asset, local, pending, record, staged)
            async with self.storage_lock():
                target = await run_file_operation(self._admit, receipt, path, record, ref)
        return AcquiredResource(ref, target, local.name, cached=False)

    async def _transfer(self, source, asset, path, emit):
        if self.client is None:
            raise ValueError("A resource HTTP client is required to use remote sources")
        async with self.client.stream(
            "GET", source.url(asset), headers={"Accept-Encoding": "identity"}, follow_redirects=True,
            timeout=httpx.Timeout(15, connect=8),
        ) as response:
            if response.status_code != 200:
                raise InvalidResource(f"HTTP {response.status_code}")
            length = response.headers.get("content-length", "")
            encoding = response.headers.get("content-encoding", "identity").lower()
            announced = int(length) if length.isascii() and length.isdecimal() and encoding == "identity" else None
            total = asset.transport_size if asset.transport_size is not None else announced
            emit("download_started", source.name, total=total)
            received = 0
            with path.open("wb") as destination:
                async for data in response.aiter_bytes():
                    await run_file_operation(destination.write, data)
                    received += len(data)
                    emit("download_bytes", source.name, received=received, total=total)
        if total is not None and received != total:
            raise IncompleteTransfer()

    async def _download(self, source, asset, path, emit):
        try:
            await self._transfer(source, asset, path, emit)
        except (httpx.TimeoutException, httpx.ConnectError, httpx.ReadError, httpx.RemoteProtocolError, IncompleteTransfer):
            await self._transfer(source, asset, path, emit)

    async def acquire(self, asset, *, local=(), retained=(), remotes=(), allow_network=False, on_progress=None):
        """Resolve verified bytes from local inputs or ordered, caller-approved remote sources."""
        def emit(kind, source=None, **details):
            if on_progress is not None:
                on_progress(ResourceProgress(kind, asset, source, **details))

        key = request_key(asset)
        receipt = self._receipt(key)
        emit("checking_cache")
        async with acquisition_lock(self.root / "locks" / f"{key}.lock"):
            if result := await run_file_operation(self._read_receipt, receipt, asset.kind):
                emit("available", result.source, cached=True)
                return result
            attempts = []
            mismatches = []
            async for candidate in self._local_sources(asset, key, local, retained):
                try:
                    result = await self._cache_input(receipt, asset, candidate)
                except InvalidResource as error:
                    problem = str(error)
                    attempts.append((candidate.name, problem))
                    if isinstance(error, (MemberMismatch, TransportMismatch)):
                        mismatches.append((candidate.name, error))
                    emit("source_failed", candidate.name, reason=problem)
                else:
                    emit("available", result.source, cached=True)
                    return AcquiredResource(result.ref, result.path, result.source, cached=True)
            if allow_network:
                for source in remotes:
                    try:
                        with self._staging_file() as downloaded:
                            await self._download(source, asset, downloaded, emit)
                            emit("verifying", source.name)
                            result = await self._cache_input(receipt, asset, LocalAsset(downloaded, source.name), staged=True)
                    except (httpx.HTTPError, InvalidResource) as error:
                        problem = type(error).__name__ if isinstance(error, httpx.HTTPError) else str(error)
                        attempts.append((source.name, problem))
                        if isinstance(error, (MemberMismatch, TransportMismatch)):
                            mismatches.append((source.name, error))
                        emit("source_failed", source.name, reason=problem)
                    else:
                        emit("available", source.name)
                        return result
        raise ResourceUnavailable(asset, attempts, mismatches)
