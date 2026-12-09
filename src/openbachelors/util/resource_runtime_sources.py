from dataclasses import dataclass
from functools import lru_cache
from hashlib import sha256
from io import BytesIO
import json
import os
from pathlib import Path
from zipfile import BadZipFile, ZipFile
from zlib import error as ZlibError

from ..const.filepath import ASSET_DIRPATH
from . import runtime_assets, stock_base
from .helper import get_asset_filename, get_httpx_client
from .resource_inputs import (
    AssetInput, Digest, InvalidResource, LocalAsset, ObjectRef, RemoteSource, ResourceCache,
    member_names, run_file_operation,
)


V080_VERSION = "26-11-27-15-06-12-14016618"
V080_MANIFEST_SHA256 = "90b057306537d43bfbda48d8616a071e04453ca00412c9e63d6110065bb416bb"
TRANSPORT_PINS = Path("data/resource_transport_pins.json")
DELIVERY_CONFIG = Path("data/resource_delivery.json")
OFFICIAL_ANDROID = RemoteSource("official", "https://ak.hycdn.cn/assetbundle/official/{platform}/assets/{version}/{filename}")


@dataclass(frozen=True)
class TransportPin:
    transport: tuple[Digest, ...]
    member: Digest | None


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
        return False


def packaged_cdn_input(row: dict) -> AssetInput:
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
        transport_size=row["bytes"],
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


@lru_cache(maxsize=2)
def _transport_pins(path):
    data = json.loads(path.read_bytes())
    if data["version"] != V080_VERSION or data["manifestSha256"] != V080_MANIFEST_SHA256:
        raise InvalidResource("Resource transport pins do not match the verified base manifest")
    pins = {}
    for name, row in data["files"].items():
        transport = tuple(Digest("sha256", row[key], row["size"]) for key in ("sha256", "cdnSha256") if key in row)
        member = None
        if "memberSha256" in row or "memberSize" in row:
            digest, size = row.get("memberSha256"), row.get("memberSize")
            if not isinstance(digest, str) or type(size) is not int:
                raise InvalidResource(f"Invalid member pin: {name}")
            try:
                member = Digest("sha256", digest, size)
            except ValueError as error:
                raise InvalidResource(f"Invalid member pin: {name}") from error
        pins[name] = TransportPin(transport, member)

    obs_inputs = data.get("obsInputs", {})
    kinds = set(stock_base.ASSET_PATTERNS) | {"scripts"}
    if (
        not isinstance(obs_inputs, dict)
        or any(
            not isinstance(name, str) or not isinstance(kind, str) or kind not in kinds
            for name, kind in obs_inputs.items()
        )
        or len(set(obs_inputs.values())) != len(obs_inputs)
    ):
        raise InvalidResource("Invalid OBS input map in the transport pins")
    return pins, obs_inputs


def _pinned_transport(version: str, filename: str, size: int) -> TransportPin | None:
    if version != V080_VERSION:
        return None
    pins, _ = _transport_pins(TRANSPORT_PINS.resolve())
    pin = pins.get(filename)
    if pin is not None and any(digest.size != size for digest in pin.transport):
        raise InvalidResource(f"Transport size does not match its pin: {filename}")
    return pin


def obs_input_kind(version: str, filename: str) -> str | None:
    if version != V080_VERSION:
        return None
    _, obs_inputs = _transport_pins(TRANSPORT_PINS.resolve())
    return obs_inputs.get(filename)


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


def _release_candidate(roots, asset):
    try:
        return runtime_assets.release_path(roots, asset.version, asset.filename)
    except FileNotFoundError:
        return None


class ResourceRuntimeSources:
    def __init__(self, cache: ResourceCache, *, base_version, mirrors=None, stock_root=None, roots=None):
        self.cache = cache
        self.base_version = base_version
        self.mirrors = _mirrors(mirrors)
        stock_root = os.environ.get("OBS_RESOURCE_STOCK_ROOT") if stock_root is None else stock_root
        self.stock_root = Path(stock_root).resolve() if stock_root else None
        self.roots = runtime_assets.read_roots() if roots is None else tuple(roots)
        self.online_bootstrap = online_bootstrap_enabled()
        self.retained_caches = tuple(
            ResourceCache(root.generated / "resource-manager" / "cache")
            for root in self.roots[1:] if root.generated is not None
        )

    def _local_candidates(self, asset):
        relative = f"{asset.version}/{asset.filename}"
        candidates = {}

        def add(path, name):
            if path is not None:
                candidates.setdefault(path.absolute(), name)

        if self.roots:
            current = self.roots[0]
            add(_release_candidate(current, asset), "release")
            if current.generated is not None:
                add(runtime_assets.download_path(asset.version, asset.filename, current), "managed-cache")
        packaged = runtime_assets.SIDE_STORY_RESOURCES.absolute()
        if relative in runtime_assets.packaged_assets(packaged):
            add(packaged / relative, "packaged")
        if self.stock_root is not None:
            add(self.stock_root / relative, "stock-cache")
        add(Path(ASSET_DIRPATH) / relative, "local-cache")
        for roots in self.roots[1:]:
            add(_release_candidate(roots, asset), "retained-release")
            if roots.generated is not None:
                add(runtime_assets.download_path(asset.version, asset.filename, roots), "retained-cache")
        for digest in asset.transport:
            if digest.algorithm == "sha256" and digest.size is not None:
                ref = ObjectRef("transport", digest.value, digest.size)
                for cache in (self.cache, *self.retained_caches):
                    path = cache.object_path(ref)
                    if path.is_file():
                        add(path, "retained-object")
        return tuple(LocalAsset(path, name) for path, name in candidates.items())

    async def acquire(self, asset: AssetInput, *, allow_network, on_progress=None):
        if asset.platform != "Android":
            raise InvalidResource(f"Unsupported resource platform: {asset.platform}")
        local = await run_file_operation(self._local_candidates, asset)
        cache = self.cache
        if allow_network and cache.client is None:
            cache = ResourceCache(cache.root, get_httpx_client())
        return await cache.acquire(
            asset, local=local, retained=self.retained_caches, remotes=(*self.mirrors, OFFICIAL_ANDROID),
            allow_network=allow_network, on_progress=on_progress,
        )

    async def load_stock(self, *, allow_network, on_progress=None):
        if self.base_version != V080_VERSION:
            raise InvalidResource(f"No verified base manifest for {self.base_version}")
        request = AssetInput(
            "Android", self.base_version, runtime_assets.MANIFEST_NAME,
            transport=(Digest("sha256", V080_MANIFEST_SHA256),),
        )
        acquired = await self.acquire(request, allow_network=allow_network, on_progress=on_progress)
        manifest_bytes = await run_file_operation(acquired.path.read_bytes)
        if sha256(manifest_bytes).hexdigest() != V080_MANIFEST_SHA256:
            raise InvalidResource("Cached base manifest does not match the verified SHA-256")
        document = json.loads(manifest_bytes)
        if problem := stock_base.manifest_problem(document, self.base_version):
            raise InvalidResource(problem)
        manifest = stock_base.Manifest(document)
        name = manifest.index_name
        if name not in manifest.entries or name in manifest.duplicates:
            raise InvalidResource(f"Unknown or duplicate base index: {name}")
        index_request = self._input_for_member(name, manifest.entries[name])
        acquired = await self.acquire(index_request, allow_network=allow_network, on_progress=on_progress)
        raw_index = await run_file_operation(self._read_member, name, manifest.entries[name], acquired)
        index = await run_file_operation(stock_base.StockIndex, raw_index, name, manifest.entries[name]["md5"])
        return ResourceStock(manifest_bytes, raw_index, manifest, index)

    def _input_for_member(self, name, entry):
        filename = get_asset_filename(name)
        if len(entry["md5"]) == 32:
            digest = Digest("md5", entry["md5"], entry["abSize"])
            return AssetInput("Android", self.base_version, filename, member=(name, digest))
        pin = _pinned_transport(self.base_version, filename, entry["totalSize"])
        if pin is None:
            raise InvalidResource(f"No verified transport identity for base member: {name}")
        members = ((name, pin.member),) if pin.member is not None else ()
        return AssetInput(
            "Android", self.base_version, filename, transport=pin.transport,
            complete_members=members, transport_size=entry["totalSize"],
        )

    def input_for_member(self, stock, name):
        return self._input_for_member(name, _manifest_entry(stock, name))

    def _read_member(self, name, entry, acquired):
        if len(entry["md5"]) != 32:
            pin = _pinned_transport(self.base_version, get_asset_filename(name), entry["totalSize"])
            if pin is None or acquired.ref.kind != "transport":
                raise InvalidResource(f"Base member needs its verified transport: {name}")
            contents = acquired.path.read_bytes()
            digest = Digest("sha256", sha256(contents).hexdigest(), len(contents))
            member = _read_archive_member(BytesIO(contents), name)
            if digest not in pin.transport:
                member_digest = Digest("sha256", sha256(member).hexdigest(), len(member))
                if member_digest != pin.member:
                    raise InvalidResource(f"Base member needs its verified transport: {name}")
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
                if pin := _pinned_transport(version, filename, download.size):
                    complete_members = ((member.name, pin.member),) if len(download.members) == 1 and pin.member else ()
                    return AssetInput(
                        "Android", version, filename, transport=pin.transport,
                        complete_members=complete_members, transport_size=download.size,
                    )
                raise InvalidResource(f"Missing a complete digest for {member.name} in {filename}")
            members.append((member.name, digest))
        if not members:
            raise InvalidResource(f"No verified members for inherited transport: {filename}")
        return AssetInput("Android", version, filename, complete_members=tuple(members), transport_size=download.size)
