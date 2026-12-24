import io
import json
from dataclasses import dataclass
from hashlib import md5, sha256
from pathlib import Path
from struct import pack, pack_into
from zipfile import BadZipFile, ZIP_DEFLATED, ZipFile
from zlib import error as ZlibError

from ..const.filepath import ASSET_DIRPATH
from . import stock_base
from ..gacha.schedule import write_atomic
from ..util.helper import get_asset_filename
from .runtime_assets import active_roots, generated_path, source_path
from .stock_base import PAYLOAD_OFFSET, StockError, field, read_index, string, uint, vector_slots


INDEX_CACHE = Path(ASSET_DIRPATH) / "gacha-history"
LEGACY_INDEX_CACHE = Path(ASSET_DIRPATH) / "gacha-history-64"
LEGACY_SOURCE_VERSION = "25-07-31-10-43-49_0755eb"
UNITY2017_SOURCE_VERSION = "25-01-21-15-29-57-98ea04"
UNITY2017_SHADER = "ui/gacha/legacy/v058-shaders.ab"
UNITY2017_COMMON = "ui/gacha/legacy/v058-cmgachapool.ab"


@dataclass(frozen=True)
class ArchiveDependency:
    member: str
    sha256: str
    cacheable: bool
    dependencies: tuple[str, ...] = ()


# These two CABs are distinct from their V079 counterparts. V056 and V058
# banners both reference the same legacy common CAB and its serialized objects.
UNITY2017_DEPENDENCIES = {
    UNITY2017_SHADER: ArchiveDependency(
        "[uc]shaders.ab", "37fb4df2e94f12e49a12234ca56a12adcc75c82621590f9656df4b27d5b33b6f", False,
    ),
    UNITY2017_COMMON: ArchiveDependency(
        "arts/[pack]cmgachapool.ab", "2e4bb46da80735d160e756caf1124c0f0b9dabbb78621fef1a3accac88ce3fa6",
        True, (UNITY2017_SHADER,),
    ),
}


def archive_dependencies(pools):
    aliases = {name for spec in pools for name in spec["dependencies"].values()}
    for name in aliases & UNITY2017_DEPENDENCIES.keys():
        aliases.update(UNITY2017_DEPENDENCIES[name].dependencies)
    return {name: spec for name, spec in UNITY2017_DEPENDENCIES.items() if name in aliases}


def banner_name(pool_id):
    return f"ui/gacha/{pool_id.lower()}.ab"


def compact_index_name(pool_id, digest):
    return f"local-compact-{pool_id.lower().replace('_', '-')}-{digest[:12]}.idx"


def read_member(archive_path, entry, expected_sha256):
    with ZipFile(archive_path) as archive:
        try:
            data = archive.read(entry)
        except KeyError as error:
            raise ValueError(f"历史卡池资源缺少 {entry}。") from error
    if sha256(data).hexdigest() != expected_sha256:
        raise ValueError(f"历史卡池资源版本不匹配：{entry}")
    return data


def source_member(version, name, expected_sha256):
    path = source_path(version, get_asset_filename(name))
    try:
        return read_member(path, name, expected_sha256)
    except FileNotFoundError as error:
        raise StockError(f"缺少历史卡池资源 {path.name}。") from error
    except (OSError, BadZipFile, ValueError, ZlibError) as error:
        raise StockError(f"历史卡池资源与记录不符：{path.name}。") from error


def base_names(dependencies, index):
    """Resolve catalog dependency values to names in the base index; archive dependencies stay as named."""
    resolved = {}
    for source, value in dependencies.items():
        if value in UNITY2017_DEPENDENCIES:
            resolved[source] = value
        elif value.startswith("CAB-"):
            resolved[source] = index.resolve_cab(value)
        else:
            resolved[source] = index.by_logical(value)
    return resolved


def check_history_pool(pool_id, spec):
    """Read-only: the pool's pinned sources, archive dependencies and base dependencies resolve and match."""
    index = stock_base.stock_index()
    chosen, _ = preferred_index(pool_id, spec)
    banner = source_path(chosen["version"], get_asset_filename(banner_name(pool_id)))
    source = source_path(chosen["version"], get_asset_filename(chosen["index"]))
    names = base_names(chosen["dependencies"], index)
    archives = archive_dependencies([chosen])
    archive_paths = [source_path(UNITY2017_SOURCE_VERSION, get_asset_filename(dep.member)) for dep in archives.values()]
    base_paths = [stock_base.local_path(name) for name in names.values() if name not in UNITY2017_DEPENDENCIES]

    def derive():
        source_member(chosen["version"], banner_name(pool_id), chosen["bannerSha256"])
        source_index = source_member(chosen["version"], chosen["index"], chosen["indexSha256"])
        for dep in archives.values():
            source_member(UNITY2017_SOURCE_VERSION, dep.member, dep.sha256)
        resolved = dict(chosen, dependencies=names)
        numbers = {name: number for number, name in enumerate(index.names)}
        numbers.update((name, len(numbers) + extra) for extra, name in enumerate(UNITY2017_DEPENDENCIES))
        try:
            remap_banner(pool_id, source_index, resolved, numbers)
        except stock_base.PARSE_ERRORS as error:
            raise StockError(f"{pool_id} 的历史预制体与当前资源索引不符。") from error

    stock_base.memoized(f"history:{pool_id}", [banner, source, *archive_paths, *base_paths], derive)


def preferred_index(pool_id, spec):
    digest = spec.get("compactIndexSha256")
    if digest is None:
        return spec, None
    name = compact_index_name(pool_id, digest)
    path = source_path(spec["version"], get_asset_filename(name))
    try:
        with ZipFile(path) as archive:
            archive.read(name)
    except (OSError, BadZipFile, KeyError, ZlibError):
        return spec, None
    return dict(spec, index=name, indexSha256=digest), path


class IndexPrefix:
    def __init__(self):
        self.data = bytearray(4)

    def put(self, data):
        self.data.extend(bytes(-len(self.data) % 4))
        pos = len(self.data)
        self.data.extend(data)
        return pos

    def link(self, slot, destination):
        pack_into("<I", self.data, slot, destination - slot)

    def table(self, object_size, *offsets):
        vtable = self.put(pack("<" + "H" * (len(offsets) + 2), 4 + 2 * len(offsets), object_size, *offsets))
        obj = self.put(bytes(object_size))
        pack_into("<i", self.data, obj, obj - vtable)
        return obj

    def vector(self, values):
        return self.put(pack("<I", len(values)) + b"".join(pack("<I", value) for value in values))

    def string(self, value):
        encoded = value.encode()
        return self.put(pack("<I", len(encoded)) + encoded + b"\0")


def read_banner_index(pool_id, source_index, spec):
    source = source_index[PAYLOAD_OFFSET:]
    _, source_bundles, source_assets = read_index(source)
    source_names = [string(source, field(source, row, 0)) for row in source_bundles]
    banner = banner_name(pool_id)
    path = banner.removesuffix(".ab")
    legacy_path = spec.get("legacyAssetPath")
    address = (path, pool_id.lower(), legacy_path or f"dyn/{path}.prefab")
    source_address = (*address[:2], None) if legacy_path else address
    source_number = source_names.index(banner)
    source_bundle = source_bundles[source_number]
    addresses = [
        tuple(string(source, field(source, row, slot)) for slot in (0, 2, 3))
        for row in source_assets if uint(source, field(source, row, 1)) == source_number
    ]
    if addresses != [source_address]:
        raise ValueError(f"历史卡池预制体的索引与预期不符：{pool_id}")
    direct, closure = (
        [source_names[uint(source, pos)] for pos in vector_slots(source, field(source, source_bundle, slot))]
        for slot in (3, 4)
    )
    cacheable = field(source, source_bundle, 1)
    return banner, address, source[cacheable] if cacheable is not None else 0, direct, closure


def remap_banner(pool_id, source_index, spec, stock_indices):
    banner, address, cacheable, direct, closure = read_banner_index(pool_id, source_index, spec)
    if banner in stock_indices:
        raise ValueError(f"历史卡池预制体的索引与预期不符：{pool_id}")
    aliases = spec["dependencies"]
    if (
        set(direct) | set(closure) != aliases.keys()
        or any(current not in stock_indices for current in aliases.values())
        or (closure and not spec.get("legacyAssetPath"))
    ):
        raise ValueError(f"历史卡池依赖的索引与预期不符：{pool_id}")
    direct_indices = [stock_indices[aliases[name]] for name in direct]
    closure_indices = [stock_indices[aliases[name]] for name in closure]
    return banner, address, cacheable, direct_indices, closure_indices


def merge_index(base_index, archives, dependencies=()):
    base = base_index[PAYLOAD_OFFSET:]
    raw_count, base_bundles, base_assets = read_index(base)
    stock_indices = {
        string(base, field(base, table, 0)): i for i, table in enumerate(base_bundles)
    }
    for i, name in enumerate(dependencies, start=len(base_bundles)):
        stock_indices[name] = i
    shared = []
    for name in dependencies:
        spec = UNITY2017_DEPENDENCIES[name]
        refs = [stock_indices[dependency] for dependency in spec.dependencies]
        shared.append((name, None, spec.cacheable, refs, refs))
    restored = [
        remap_banner(pool_id, source_index, spec, stock_indices)
        for pool_id, source_index, spec in archives
    ]
    return extend_index(
        base_index, raw_count, base_bundles, base_assets,
        [(name, (address,) if address else (), cacheable, direct, closure)
         for name, address, cacheable, direct, closure in shared + restored],
    )


def extend_index(base_index, raw_count, base_bundles, base_assets, additions):
    base = base_index[PAYLOAD_OFFSET:]
    next_scc = max(uint(base, field(base, row, 2)) for row in base_bundles) + 1

    # Keep all offsets inside the existing resource graph intact.
    prefix = IndexPrefix()
    root = prefix.table(16, 4, 8, 12)
    prefix.link(0, root)
    pack_into("<I", prefix.data, root + 4, raw_count)
    bundles = prefix.vector([0] * (len(base_bundles) + len(additions)))
    assets = prefix.vector([0] * (len(base_assets) + sum(len(row[1]) for row in additions)))
    prefix.link(root + 8, bundles)
    prefix.link(root + 12, assets)
    asset_pos = len(base_assets)
    for i, (name, addresses, cacheable, direct, closure) in enumerate(additions):
        bundle_pos = len(base_bundles) + i
        new_bundle = prefix.table(24, 4, 8, 12, 16, 20)
        prefix.link(bundles + 4 + bundle_pos * 4, new_bundle)
        prefix.link(new_bundle + 4, prefix.string(name))
        prefix.data[new_bundle + 8] = cacheable
        pack_into("<I", prefix.data, new_bundle + 12, next_scc + i)
        prefix.link(new_bundle + 16, prefix.vector(direct))
        prefix.link(new_bundle + 20, prefix.vector(closure))
        for address in addresses:
            # A raw file such as a film has no asset name or path: leave those fields absent.
            new_asset = prefix.table(20, 4, 8, *(slot if value is not None else 0 for slot, value in zip((12, 16), address[1:])))
            prefix.link(assets + 4 + asset_pos * 4, new_asset)
            pack_into("<I", prefix.data, new_asset + 8, bundle_pos)
            for slot, value in zip((4, 12, 16), address):
                if value is not None:
                    prefix.link(new_asset + slot, prefix.string(value))
            asset_pos += 1
    prefix.data.extend(bytes(-len(prefix.data) % 8))
    stock_offset = len(prefix.data)
    for vector, old_rows in ((bundles, base_bundles), (assets, base_assets)):
        for i, row in enumerate(old_rows):
            prefix.link(vector + 4 + i * 4, stock_offset + row)
    return base_index[:PAYLOAD_OFFSET] + prefix.data + base


def index_cache_path(legacy=False):
    directory = LEGACY_INDEX_CACHE if legacy else INDEX_CACHE
    return generated_path(directory.name) if active_roots().generated is not None else directory


def wrap_archive_dependency(name, source_path):
    spec = UNITY2017_DEPENDENCIES[name]
    content = read_member(source_path, spec.member, spec.sha256)
    path = index_cache_path() / get_asset_filename(name)
    if not path.is_file():
        wrapped = io.BytesIO()
        with ZipFile(wrapped, "w", ZIP_DEFLATED) as archive:
            archive.writestr(name, content)
        write_atomic(path, wrapped.getvalue())
    digest = md5(content).hexdigest()
    return {
        "name": name, "hash": digest, "md5": digest,
        "abSize": len(content), "totalSize": path.stat().st_size,
    }


def prepare_history(sources, dependency_paths=None):
    ordered_sources = sorted(sources.items())
    banners = []
    for pool_id, (spec, _, banner_path) in ordered_sources:
        name = banner_name(pool_id)
        banner = read_member(banner_path, name, spec["bannerSha256"])
        banners.append({
            "version": spec["version"],
            "entry": {
                "name": name, "hash": spec["bannerHash"], "md5": md5(banner).hexdigest(),
                "abSize": len(banner), "totalSize": Path(banner_path).stat().st_size,
            },
        })

    index_sources = {
        pool_id: {
            key: spec.get(key)
            for key in ("version", "index", "indexSha256", "dependencies", "legacyAssetPath")
        }
        for pool_id, (spec, _, _) in ordered_sources
    }
    dependency_paths = dependency_paths or {}
    shared_entries = [wrap_archive_dependency(name, path) for name, path in dependency_paths.items()]
    index = stock_base.stock_index()
    for values in index_sources.values():
        values["dependencies"] = base_names(values["dependencies"], index)
    cache_fields = {"stockIndexSha256": index.sha256, "sources": index_sources}
    if dependency_paths:
        cache_fields["dependencies"] = {
            name: UNITY2017_DEPENDENCIES[name].sha256 for name in dependency_paths
        }
    cache_inputs = json.dumps(cache_fields, sort_keys=True, separators=(",", ":"))
    key = sha256(cache_inputs.encode()).hexdigest()
    index_cache = index_cache_path()
    metadata_path = index_cache / f"{key}.json"
    if metadata_path.is_file():
        metadata = json.loads(metadata_path.read_bytes())
        if (index_cache / get_asset_filename(metadata["index"]["name"])).is_file():
            return dict(metadata, banners=banners, dependencies=shared_entries)
    combined = merge_index(
        stock_base.stock_index_raw(),
        (
            (
                pool_id,
                read_member(source_path, spec["index"], spec["indexSha256"]),
                dict(spec, dependencies=index_sources[pool_id]["dependencies"]),
            )
            for pool_id, (spec, source_path, _) in ordered_sources
        ),
        tuple(dependency_paths),
    )
    digest = md5(combined).hexdigest()
    name = digest + ".idx"
    saved = io.BytesIO()
    with ZipFile(saved, "w", ZIP_DEFLATED, compresslevel=3) as archive:
        archive.writestr(name, combined)
    metadata = {
        "index": {"name": name, "md5": digest, "abSize": len(combined), "totalSize": saved.tell()},
        "banners": banners,
        "dependencies": shared_entries,
    }
    write_atomic(index_cache / get_asset_filename(name), saved.getvalue())
    write_atomic(metadata_path, json.dumps(metadata).encode())
    return metadata


def revision_history(res_version):
    path = generated_path(res_version, "gacha_history.json")
    if not path.is_file():
        return None
    history = json.loads(path.read_bytes())
    if "banner" in history:
        history["banners"] = [{"version": LEGACY_SOURCE_VERSION, "entry": history["banner"]}]
    return history


def history_asset(res_version, filename):
    history = revision_history(res_version)
    if history is None:
        return None
    if filename == get_asset_filename(history["index"]["name"]):
        return index_cache_path(legacy="banner" in history) / filename
    replacement = history.get("linkageScripts")
    if replacement and filename == get_asset_filename(replacement["name"]):
        return generated_path(res_version, filename)
    for banner in history["banners"]:
        if filename == get_asset_filename(banner["entry"]["name"]):
            return source_path(banner["version"], filename)
    for dependency in history.get("dependencies", ()):
        if filename == get_asset_filename(dependency["name"]):
            return index_cache_path() / filename
    return None
