from dataclasses import dataclass
from functools import lru_cache
from hashlib import sha256
from io import BytesIO
import json
import logging
import os
from pathlib import Path
from zipfile import BadZipFile, ZipFile
from zlib import error as ZlibError

from ..const.filepath import ASSET_DIRPATH
from . import runtime_assets, stock_base
from ..util.helper import get_asset_filename, get_httpx_client
from .inputs import (
    AssetInput, Digest, InvalidResource, LocalAsset, ObjectRef, RemoteSource, ResourceCache,
    ResourceUnavailable, member_names, request_key, run_file_operation,
)
from .state import record_warning


TRANSPORT_PINS = Path("data/resource_transport_pins.json")
BASE_PINS_DIR = Path("data/resource_base_pins")
DELIVERY_CONFIG = Path("data/resource_delivery.json")
PINS_ITEM = "resource-publication:base-pins"
CLIENT_ITEM = "resource-publication:base-client"
FILES_ITEM = "resource-publication:base-files"
OFFICIAL_ANDROID = RemoteSource("official", "https://ak.hycdn.cn/assetbundle/official/{platform}/assets/{version}/{filename}")
OFFICIAL_EN = RemoteSource(
    "official-en", "https://ark-us-static-online.yo-star.com/assetbundle/official/{platform}/assets/{version}/{filename}",
)

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class TransportPin:
    transport: tuple[Digest, ...]
    member: Digest | None


@dataclass(frozen=True)
class BasePins:
    version: str
    manifest_sha256: str
    client_version: str | None
    enforce: bool
    files: dict
    obs_inputs: dict
    skipped: tuple = ()
    enforce_invalid: bool = False


@dataclass(frozen=True)
class ResourceStock:
    manifest_bytes: bytes
    raw_index: bytes
    manifest: stock_base.Manifest
    index: stock_base.StockIndex


def online_bootstrap_enabled():
    try:
        return json.loads(DELIVERY_CONFIG.read_bytes())["bootstrap"] == "cdn"
    except FileNotFoundError:
        return True


def packaged_cdn_input(row: dict) -> AssetInput:
    """The official file a catalog row needs: the file itself, or the original its patch applies to."""
    source = row.get("cdnSource", "cn")
    if "patch" in row:
        row = {**row["original"], "path": row["original"]["file"], "cdnVersion": row["cdnVersion"]}
    members = ()
    fields = {"member", "memberSha256", "memberBytes"}
    if present := fields.intersection(row):
        if present != fields:
            raise InvalidResource(f"Incomplete member identity in catalog row: {row['path']}")
        if not isinstance(row["memberSha256"], str):
            raise ValueError("Expected a full lowercase SHA-256 or MD5 digest")
        if row["memberBytes"] is None:
            raise ValueError("Expected a nonnegative resource size")
        digest = Digest("sha256", row["memberSha256"], row["memberBytes"])
        members = ((row["member"], digest),)
    return AssetInput(
        "Android", row["cdnVersion"], Path(row["path"]).name,
        transport=(Digest("sha256", row["sha256"], row["bytes"]),), complete_members=members,
        transport_size=row["bytes"], source=source,
    )


def _mirrors(configured):
    if configured is None:
        configured = json.loads(os.environ.get("OBS_RESOURCE_MIRRORS", "[]"))
    if not isinstance(configured, (list, tuple)):
        raise ValueError("OBS_RESOURCE_MIRRORS must be a list of resource sources")
    sources = tuple(source if isinstance(source, RemoteSource) else RemoteSource(**source) for source in configured)
    names = {source.name for source in sources}
    if len(names) != len(sources) or OFFICIAL_ANDROID.name in names:
        raise ValueError("Resource mirrors need distinct names other than official")
    return sources


def _read_row(name, row):
    if not isinstance(row, dict) or "sha256" not in row:
        raise ValueError(f"bad row: {name}")
    try:
        transport = tuple(Digest("sha256", row[key], row["size"]) for key in ("sha256", "cdnSha256") if key in row)
    except (KeyError, TypeError, ValueError) as error:
        raise ValueError(f"bad row: {name}") from error
    member = None
    if "memberSha256" in row or "memberSize" in row:
        digest, size = row.get("memberSha256"), row.get("memberSize")
        if not isinstance(digest, str) or type(size) is not int:
            raise ValueError(f"bad member pin: {name}")
        try:
            member = Digest("sha256", digest, size)
        except ValueError as error:
            raise ValueError(f"bad member pin: {name}") from error
    return TransportPin(transport, member)


def _read_pins(path):
    try:
        data = json.loads(path.read_bytes())
        version, files = data["version"], data["files"]
        client, enforce, obs_inputs = data.get("clientVersion"), data.get("enforce", False), data.get("obsInputs", {})
        if not isinstance(version, str) or not isinstance(files, dict) or not (client is None or isinstance(client, str)):
            raise ValueError("bad version, files or clientVersion")
        manifest_sha256 = Digest("sha256", data["manifestSha256"]).value
    except (OSError, KeyError, TypeError, ValueError, AttributeError) as error:
        logger.warning("Ignoring resource pins %s: %r", path, error)
        return None
    pins, skipped = {}, []
    for name, row in files.items():
        try:
            pins[name] = _read_row(name, row)
        except ValueError as error:
            logger.warning("Ignoring a row of resource pins %s: %r", path, error)
            skipped.append(name)
    enforce_invalid = type(enforce) is not bool
    kinds = set(stock_base.ASSET_PATTERNS) | {"scripts"}
    if (
        not isinstance(obs_inputs, dict)
        or any(
            not isinstance(name, str) or not isinstance(kind, str) or kind not in kinds
            for name, kind in obs_inputs.items()
        )
        or len(set(obs_inputs.values())) != len(obs_inputs)
    ):
        logger.warning("Ignoring resource pins %s: invalid obsInputs", path)
        return None
    return BasePins(
        version, manifest_sha256, client, enforce is True, pins, obs_inputs, tuple(skipped), enforce_invalid,
    )


@lru_cache(maxsize=8)
def _pins_file(path):
    return _read_pins(path)


@lru_cache(maxsize=8)
def _pins_present(path):
    return path.exists()


def pins_present() -> bool:
    return _pins_present(TRANSPORT_PINS.resolve())


def pins_enforced() -> bool:
    if not pins_present():
        return False
    pins = _pins_file(TRANSPORT_PINS.resolve())
    return pins is not None and pins.enforce


def pin_mismatch(item: str, reason: str, error: str, warn=record_warning) -> None:
    if pins_enforced():
        raise InvalidResource(error)
    warn(item, reason)


def _ignore(item, reason):
    pass


def _file_reason(filename):
    return f"{filename} 与记录的校验值不符或没有钉值，已照常使用官方文件。"


def _warn_invalid_enforce(pins):
    if pins.enforce_invalid:
        record_warning(PINS_ITEM, "资源钉值的 enforce 不是布尔值，按未启用处理。")


def _current_pins():
    if not pins_present():
        return None
    pins = _pins_file(TRANSPORT_PINS.resolve())
    if pins is None:
        record_warning(PINS_ITEM, "资源钉值文件无法读取，已按官方清单照常运行。")
        return None
    base = stock_base.base_version()
    if pins.version != base:
        pin_mismatch(
            PINS_ITEM, f"资源钉值属于 {pins.version}，当前资源版本是 {base}，已忽略钉值。",
            "Resource transport pins do not match the configured base",
        )
        _warn_invalid_enforce(pins)
        return None
    client = stock_base.base_client_version()
    if pins.client_version is not None and pins.client_version != client:
        pin_mismatch(
            CLIENT_ITEM, f"资源钉值记录的客户端版本 {pins.client_version} 与当前 {client} 不同。",
            "Resource transport pins do not match the configured client",
        )
    _warn_invalid_enforce(pins)
    for name in pins.skipped:
        pin_mismatch(PINS_ITEM, f"资源钉值中 {name} 的记录无效，已忽略该记录。", f"Invalid resource pins row: {name}")
    return pins


def base_pins(version: str) -> BasePins | None:
    if not isinstance(version, str) or not version or "/" in version or "\\" in version or ".." in version:
        return None
    if version == stock_base.base_version():
        return _current_pins()
    path = BASE_PINS_DIR / f"{version}.json"
    if not path.is_file():
        return None
    pins = _pins_file(path.resolve())
    if pins is None or pins.version != version or pins.skipped:
        pin_mismatch(PINS_ITEM, f"保留的资源钉值 {version} 无法使用，已忽略。", f"Invalid retained resource pins: {version}")
        return None
    return pins


def _pinned_transport(version: str, filename: str, size: int, warn=record_warning) -> TransportPin | None:
    pins = base_pins(version)
    pin = pins.files.get(filename) if pins else None
    if pin is not None and any(digest.size != size for digest in pin.transport):
        pin_mismatch(FILES_ITEM, _file_reason(filename), f"Transport size does not match its pin: {filename}", warn)
        return None
    return pin


def _manifest_entry(stock, name):
    if name not in stock.manifest.entries or name in stock.manifest.duplicates:
        raise InvalidResource(f"Unknown or duplicate base bundle: {name}")
    return stock.manifest.entries[name]


def _read_archive_member(source, name):
    try:
        with ZipFile(source) as archive:
            if member_names(archive).count(name) != 1:
                raise InvalidResource(f"Archive member is missing or not unique: {name}")
            return archive.read(name)
    except (BadZipFile, KeyError, RuntimeError, ZlibError) as error:
        raise InvalidResource(f"Resource archive is unreadable: {name}") from error


def _relaxed_request(asset):
    return AssetInput(asset.platform, asset.version, asset.filename, transport_size=asset.transport_size, unverified=True)


def _release_candidate(roots, asset):
    try:
        return runtime_assets.release_path(roots, asset.version_path, asset.filename)
    except FileNotFoundError:
        return None


class ResourceRuntimeSources:
    def __init__(self, cache: ResourceCache, *, base_version, mirrors=None, stock_root=None, roots=None, fixed_inputs=()):
        self.cache = cache
        self.base_version = base_version
        self.mirrors = _mirrors(mirrors)
        stock_root = os.environ.get("OBS_RESOURCE_STOCK_ROOT") if stock_root is None else stock_root
        self.stock_root = Path(stock_root).resolve() if stock_root else None
        self.roots = runtime_assets.read_roots() if roots is None else tuple(roots)
        self.online_bootstrap = online_bootstrap_enabled()
        self._relaxed = set()
        self._fixed = frozenset(request_key(asset) for asset in fixed_inputs)
        self._unpinned = set()
        self.retained_caches = tuple(
            ResourceCache(root.generated / "resource-manager" / "cache")
            for root in self.roots if root.generated is not None
        )

    def _local_candidates(self, asset):
        relative = asset.relative_path
        candidates = {}

        def add(path, name):
            if path is not None:
                candidates.setdefault(path.absolute(), name)

        if self.roots:
            current = self.roots[0]
            add(_release_candidate(current, asset), "release")
            if current.generated is not None:
                add(runtime_assets.download_path(asset.version_path, asset.filename, current), "managed-cache")
        packaged = runtime_assets.SIDE_STORY_RESOURCES.absolute()
        if relative in runtime_assets.packaged_assets(packaged):
            add(packaged / relative, "packaged")
        if self.stock_root is not None:
            add(asset.stock_path(self.stock_root), "stock-cache")
        add(Path(ASSET_DIRPATH) / relative, "local-cache")
        for roots in self.roots[1:]:
            add(_release_candidate(roots, asset), "retained-release")
            if roots.generated is not None:
                add(runtime_assets.download_path(asset.version_path, asset.filename, roots), "retained-cache")
        for digest in asset.transport:
            if digest.algorithm == "sha256" and digest.size is not None:
                ref = ObjectRef("transport", digest.value, digest.size)
                for cache in (self.cache, *self.retained_caches):
                    path = cache.object_path(ref)
                    if path.is_file():
                        add(path, "retained-object")
        return tuple(LocalAsset(path, name) for path, name in candidates.items())

    async def acquire(self, asset: AssetInput, *, allow_network, on_progress=None):
        key = request_key(asset)
        strict = None
        if key not in self._relaxed:
            try:
                result = await self._acquire(asset, allow_network, on_progress)
            except ResourceUnavailable as error:
                if (
                    asset.source != "cn" or asset.member is not None or not error.mismatches
                    or pins_enforced() or key in self._fixed
                ):
                    raise
                strict = error
            else:
                if key in self._unpinned:
                    record_warning(FILES_ITEM, _file_reason(asset.filename))
                return result
        try:
            result = await self._acquire(_relaxed_request(asset), allow_network, on_progress)
        except ResourceUnavailable as error:
            if strict is None:
                raise
            raise error from strict
        self._relaxed.add(key)
        record_warning(FILES_ITEM, _file_reason(asset.filename))
        if strict is not None:
            logger.warning(
                "Using %s/%s (sha256 %s) despite: %s", asset.version, asset.filename, result.ref.sha256, strict,
            )
        return result

    async def acquire_held(self, asset):
        """The file a cache or release directory holds with the recorded content, else None; no network."""
        try:
            return await self._acquire(asset, False, None)
        except ResourceUnavailable:
            return None

    async def acquire_member(self, asset, original):
        """Take a build input out of the official archive the cache holds, instead of downloading it again."""
        receipt = self.cache._receipt(request_key(original))
        if held := await run_file_operation(self.cache._read_receipt, receipt, original.kind):
            await self.cache.acquire(asset, local=(LocalAsset(held.path, "official-original"),))

    async def _acquire(self, asset, allow_network, on_progress):
        if asset.platform != "Android":
            raise InvalidResource(f"Unsupported resource platform: {asset.platform}")
        local = await run_file_operation(self._local_candidates, asset)
        cache = self.cache
        if allow_network and cache.client is None:
            cache = ResourceCache(cache.root, get_httpx_client())
        official = OFFICIAL_EN if asset.source == "en" else OFFICIAL_ANDROID
        return await cache.acquire(
            asset, local=local, retained=self.retained_caches, remotes=(*self.mirrors, official),
            allow_network=allow_network, on_progress=on_progress,
        )

    def _manifest_request(self):
        if self.base_version != stock_base.base_version():
            raise InvalidResource(f"No verified base manifest for {self.base_version}")
        pins = base_pins(self.base_version)
        return AssetInput(
            "Android", self.base_version, runtime_assets.MANIFEST_NAME,
            transport=(Digest("sha256", pins.manifest_sha256),) if pins else (), unverified=pins is None,
        )

    async def held_manifest(self):
        """The base manifest a cache holds, without the index that `load_stock` takes long to parse; no network."""
        acquired = await self.acquire(self._manifest_request(), allow_network=False)
        return await run_file_operation(lambda: stock_base.Manifest(json.loads(acquired.path.read_bytes())))

    async def load_stock(self, *, allow_network, on_progress=None):
        request = self._manifest_request()
        acquired = await self.acquire(request, allow_network=allow_network, on_progress=on_progress)
        manifest_bytes = await run_file_operation(acquired.path.read_bytes)
        try:
            document = json.loads(manifest_bytes)
            if problem := stock_base.manifest_problem(document, self.base_version):
                raise InvalidResource(problem)
            manifest = stock_base.Manifest(document)
            name = manifest.index_name
            if name not in manifest.entries or name in manifest.duplicates:
                raise InvalidResource(f"Unknown or duplicate base index: {name}")
            index_request = self._input_for_member(name, manifest.entries[name])
        except Exception:
            self._discard_unverified(request)
            raise
        acquired = await self.acquire(index_request, allow_network=allow_network, on_progress=on_progress)
        raw_index = await run_file_operation(self._read_member, name, manifest.entries[name], acquired)
        index = await run_file_operation(stock_base.StockIndex, raw_index, name, manifest.entries[name]["md5"])
        return ResourceStock(manifest_bytes, raw_index, manifest, index)

    def _discard_unverified(self, request):
        """Forget the receipt of an unverified acquisition so the next read fetches again."""
        key = request_key(request)
        if not request.unverified:
            if key not in self._relaxed:
                return
            self._relaxed.discard(key)
            request = _relaxed_request(request)
        try:
            self.cache._receipt(request_key(request)).unlink(missing_ok=True)
        except OSError as error:
            logger.warning("Could not discard the receipt of %s/%s: %r", request.version, request.filename, error)

    def _defer_warning(self, asset):
        key = request_key(asset)
        return lambda item, reason: self._unpinned.add(key)

    def _input_for_member(self, name, entry):
        filename = get_asset_filename(name)
        if len(entry["md5"]) == 32:
            digest = Digest("md5", entry["md5"], entry["abSize"])
            return AssetInput("Android", self.base_version, filename, member=(name, digest))
        pin = _pinned_transport(self.base_version, filename, entry["totalSize"], _ignore)
        if pin is None:
            asset = AssetInput("Android", self.base_version, filename, transport_size=entry["totalSize"], unverified=True)
            if pins_present():
                pin_mismatch(
                    FILES_ITEM, _file_reason(filename), f"No verified transport identity for base member: {name}",
                    self._defer_warning(asset),
                )
            return asset
        members = ((name, pin.member),) if pin.member is not None else ()
        return AssetInput(
            "Android", self.base_version, filename, transport=pin.transport,
            complete_members=members, transport_size=entry["totalSize"],
        )

    def input_for_member(self, stock, name):
        return self._input_for_member(name, _manifest_entry(stock, name))

    def _read_member(self, name, entry, acquired):
        if len(entry["md5"]) != 32:
            filename = get_asset_filename(name)
            if acquired.ref.kind != "transport":
                raise InvalidResource(f"Base member needs its verified transport: {name}")
            pin = _pinned_transport(self.base_version, filename, entry["totalSize"])
            if pin is None:
                member = _read_archive_member(acquired.path, name)
            else:
                contents = acquired.path.read_bytes()
                digest = Digest("sha256", sha256(contents).hexdigest(), len(contents))
                member = _read_archive_member(BytesIO(contents), name)
                if digest not in pin.transport:
                    member_digest = Digest("sha256", sha256(member).hexdigest(), len(member))
                    if member_digest != pin.member:
                        pin_mismatch(FILES_ITEM, _file_reason(filename), f"Base member needs its verified transport: {name}")
        elif acquired.ref.kind == "transport":
            member = _read_archive_member(acquired.path, name)
        else:
            member = acquired.path.read_bytes()
        if not stock_base.matches_entry(member, entry):
            raise InvalidResource(f"Resource member does not match the base manifest: {name}")
        return member

    def read_member(self, stock, name, acquired):
        return self._read_member(name, _manifest_entry(stock, name), acquired)

    def input_for_download(self, download, filename):
        version = download.base_version
        if version is None or filename != get_asset_filename(download.name):
            raise InvalidResource(f"Not an inherited resource transport: {filename}")
        members = []
        for member in download.members:
            if member.sha256:
                digest = Digest("sha256", member.sha256, member.size)
            elif member.md5:
                digest = Digest("md5", member.md5, member.size)
            else:
                if pin := _pinned_transport(version, filename, download.size, _ignore):
                    complete_members = ((member.name, pin.member),) if len(download.members) == 1 and pin.member else ()
                    return AssetInput(
                        "Android", version, filename, transport=pin.transport,
                        complete_members=complete_members, transport_size=download.size,
                    )
                asset = AssetInput("Android", version, filename, transport_size=download.size, unverified=True)
                if pins_present():
                    pin_mismatch(
                        FILES_ITEM, _file_reason(filename), f"Missing a complete digest for {member.name} in {filename}",
                        self._defer_warning(asset),
                    )
                return asset
            members.append((member.name, digest))
        if not members:
            raise InvalidResource(f"No verified members for inherited transport: {filename}")
        return AssetInput("Android", version, filename, complete_members=tuple(members), transport_size=download.size)
