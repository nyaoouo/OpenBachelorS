from dataclasses import dataclass
from hashlib import sha256
from struct import unpack_from

from ..const.filepath import GACHA_TABLE
from . import gacha_bundle, gacha_history, gacha_linkage_asset, gacha_professions, gacha_schedule, gacha_shop_bundle, stock_base
from . import startup_progress
from .const_json_loader import const_json_loader
from .helper import get_asset_filename
from .resource_inputs import AssetInput, Digest
from .resource_patch import AddBundle, AddressEdit, BundleIndexEdit, BundleMetadata, FieldEdit, Patch, ReplaceBundle
from .resource_patch_fields import field_compilers
from .resource_patch_index import AssetRoute, BundleRoute
from .resource_patch_professions import add_pools, banner_edits


@dataclass(frozen=True)
class HistoryInput:
    required: AssetInput
    local_alternative: AssetInput | None = None


def supported_profession_pools(index):
    try:
        index.by_logical(f"{gacha_professions.DONOR_ADDRESS}.ab")
    except stock_base.StockError:
        return ()
    return tuple(
        pool.id for pool in gacha_professions.POOLS.values()
        if all(path.is_file() for path in pool.artwork_layers.values()) and all(pool.roster()[3:])
    )


def _selection(schedule, manifest, catalog):
    selected = gacha_schedule.without_retired_pools(schedule)
    selected = {pool: mode for pool, mode in selected.items() if pool not in gacha_professions.POOLS}
    if not selected:
        return selected, {}, {}, {}
    pools = {row["gachaPoolId"]: row for _, row in const_json_loader[GACHA_TABLE]["gachaPoolClient"]}
    if catalog is None:
        path = gacha_schedule.HISTORY_CATALOG
        catalog = const_json_loader[path].copy() if path in const_json_loader else {}
    histories = {}
    for pool_id, mode in sorted(selected.items()):
        if mode not in ("open", "closed"):
            raise stock_base.StockError(f"Unsupported schedule mode for {pool_id}: {mode}")
        if pool_id not in pools:
            raise stock_base.StockError(f"{pool_id} is not in the current pool table")
        if pool_id.lower() in manifest.banners:
            continue
        if pool_id not in catalog:
            raise stock_base.StockError(f"{pool_id} has no current or historical banner")
        if mode == "open":
            histories[pool_id] = catalog[pool_id]
    shop_windows = {
        pool_id: gacha_schedule.contract_shop_window(shop, "open")
        for _, shop in const_json_loader[gacha_schedule.SHOP_CLIENT_TABLE]["ls"]
        if (pool_id := shop["gachaPoolId"]) and selected.get(pool_id) == "open"
    }
    return selected, pools, histories, shop_windows


def _member_input(version, name, sha):
    return AssetInput("Android", version, get_asset_filename(name), member=(name, Digest("sha256", sha)))


def _history_inputs(pool_id, spec):
    version, name = spec["version"], spec["index"]
    index = _member_input(version, name, spec["indexSha256"])
    preferred = None
    if digest := spec.get("compactIndexSha256"):
        compact = gacha_history.compact_index_name(pool_id, digest)
        preferred = _member_input(version, compact, digest)
    banner = _member_input(version, gacha_history.banner_name(pool_id), spec["bannerSha256"])
    return HistoryInput(index, preferred), HistoryInput(banner)


def _legacy_input(spec):
    return HistoryInput(_member_input(gacha_history.UNITY2017_SOURCE_VERSION, spec.member, spec.sha256))


def _shared_cab_name(index, cab):
    role = stock_base.SHARED_BANNER_CABS.get(cab)
    if role is None:
        raise stock_base.StockError(f"Unknown historical banner dependency: {cab}")
    return index.scripts_name() if role == "scripts" else index.common_name()


def _dependency_names(histories, index):
    names = {}
    for spec in histories.values():
        for dependency in spec["dependencies"].values():
            if dependency in names:
                continue
            if dependency in gacha_history.UNITY2017_DEPENDENCIES:
                names[dependency] = dependency
            elif dependency.startswith("CAB-"):
                names[dependency] = _shared_cab_name(index, dependency)
            else:
                names[dependency] = index.by_logical(dependency)
    return names


def gacha_inputs(schedule, manifest, index, *, catalog=None):
    """List current logical members and archived inputs for a prepared gacha patch."""
    selected, _, histories, shop = _selection(schedule, manifest, catalog)
    names = {index.locate("gacha")} if selected else set()
    if any(schedule.get(pool_id) == "open" for pool_id in gacha_professions.POOLS):
        names.update((index.locate("gacha"), index.by_logical(f"{gacha_professions.DONOR_ADDRESS}.ab")))
    if shop:
        names.add(index.locate("shop"))
    if gacha_schedule.needs_linkage_script_asset(selected):
        names.add(index.scripts_name())
    _dependency_names(histories, index)  # resolve or raise; the patch reads only names, the client loads the bytes
    archived = gacha_history.archive_dependencies(histories.values())
    sources = [_legacy_input(spec) for spec in archived.values()]
    for pool_id, spec in histories.items():
        sources.extend(_history_inputs(pool_id, spec))
    return tuple(sorted(names)), tuple(sources)


def _inertia_pool_ids(schedule, manifest, catalog):
    if catalog is None:
        path = gacha_schedule.HISTORY_CATALOG
        catalog = const_json_loader[path] if path in const_json_loader else {}
    return {
        pool_id for pool_id in gacha_schedule.inertia_candidates() - schedule.keys()
        if pool_id.lower() in manifest.banners or pool_id in catalog
    }


def inertia_member_name(schedule, manifest, index, *, catalog=None):
    if _inertia_pool_ids(schedule, manifest, catalog):
        return index.locate("gacha")
    return None


def _read_history(source, read_member):
    asset = source.local_alternative
    member = read_member(asset) if asset is not None else None
    if member is None:
        asset = source.required
        member = read_member(asset)
    name, digest = asset.member
    if member is None:
        raise stock_base.StockError(f"Missing historical resource {asset.version}/{asset.filename}")
    if sha256(member).hexdigest() != digest.value:
        raise stock_base.StockError(f"Historical member digest mismatch: {name}")
    return member, digest.value


def _range_edits(name, compiler, data, offsets, values):
    return [
        FieldEdit(name, compiler, (offset,), unpack_from("<q", data, offset)[0], value)
        for offset, value in zip(offsets, values) if offset is not None
    ]


def _pool_edits(name, member, selected, pools, banners):
    header, directory, data = gacha_bundle.read_bundle(member)
    database = header, directory, data, stock_base.references(data)
    edits, extended = [], []
    for pool_id, mode in sorted(selected.items()):
        pool = pools[pool_id]
        try:
            *offsets, summary = gacha_bundle.locate_pool(database, pool_id, mode, base_banners=banners)
        except stock_base.StockError as error:
            if mode is not None:
                raise
            stock_base.log_off("inertia-headhunting", str(error))
            continue
        window = gacha_schedule.pool_window(pool, mode)
        if mode is None:
            end_edits = _range_edits(name, "gacha-field", data, offsets[1::2], (window[1],) * 2)
            if end_edits:
                edits.extend(end_edits)
                extended.append(pool_id)
            continue
        edits.extend(_range_edits(name, "gacha-field", data, offsets, window * 2))
        if mode == "open":
            original = pool["gachaPoolSummary"]
            width = len(original.encode("utf-8"))
            label = gacha_bundle.OPEN_LABEL.encode("utf-8").ljust(width).decode("utf-8")
            edits.append(FieldEdit(name, "gacha-field", (summary, width), original, label))
    return edits, tuple(extended)


def _shop_edits(name, member, windows):
    _, _, data = gacha_bundle.read_bundle(member)
    offsets = gacha_shop_bundle.shop_window_offsets(data, windows.keys())
    edits = []
    for pool_id, window in sorted(windows.items()):
        offset = offsets[pool_id]
        edits.extend(_range_edits(name, "flatbuffer-fixed", data, (offset, offset + 8), window))
    return edits


def _linkage_edits(name, member):
    gacha_linkage_asset.check_bundle(member, name, gacha_linkage_asset.RULE_SCRIPTS)
    return [
        FieldEdit(
            name, "mono-script", (path_id,), None,
            gacha_linkage_asset.mono_script(script, properties, "Torappu.UI.Recruit.GachaPlugins").hex(),
        )
        for path_id, script, properties in gacha_linkage_asset.RULE_SCRIPTS
    ]


def _history_edits(histories, index, read_stock, read_history):
    if not histories:
        return [], []
    dependencies = _dependency_names(histories, index)
    for cab, name in dependencies.items():
        if not cab.startswith("CAB-"):
            continue
        try:
            member = read_stock(name)
        except KeyError:
            continue  # not a build input: the idx structure picks it, as StockIndex.resolve_cab does without the bundle
        if gacha_bundle.bundle_cab(member) != cab:
            raise stock_base.StockError(f"Historical banner dependency {name} does not contain {cab}")
        startup_progress.tick()

    inputs, edits = [], []
    archived = gacha_history.archive_dependencies(histories.values())
    for name, spec in archived.items():
        member, digest = _read_history(_legacy_input(spec), read_history)
        inputs.append(digest)
        edits.extend((
            AddBundle(name, member),
            BundleIndexEdit(name, None, BundleRoute(name, spec.cacheable, direct=spec.dependencies, closure=spec.dependencies)),
        ))
        startup_progress.tick()

    names = (*index.names, *archived)
    positions = {name: number for number, name in enumerate(names)}
    for pool_id, spec in histories.items():
        index_source, banner_source = _history_inputs(pool_id, spec)
        historical_index, index_digest = _read_history(index_source, read_history)
        member, banner_digest = _read_history(banner_source, read_history)
        resolved = {source: dependencies[target] for source, target in spec["dependencies"].items()}
        try:
            name, address, cacheable, direct, closure = gacha_history.remap_banner(
                pool_id, historical_index, dict(spec, dependencies=resolved), positions,
            )
        except stock_base.PARSE_ERRORS as error:
            raise stock_base.StockError(f"Historical banner index does not match the current base: {pool_id}") from error
        inputs.extend((index_digest, banner_digest))
        path, asset, prefab = address
        edits.extend((
            AddBundle(name, member, BundleMetadata(hash=spec["bannerHash"])),
            BundleIndexEdit(name, None, BundleRoute(
                name, bool(cacheable), direct=tuple(names[i] for i in direct), closure=tuple(names[i] for i in closure),
            )),
            AddressEdit(path, None, AssetRoute(path, name, asset, prefab)),
        ))
        startup_progress.tick()
    return edits, inputs


def gacha_patch(schedule, manifest, index, read_member, read_history, *, catalog=None, graph=None,
                include_inertia=True) -> Patch | None:
    """Describe the effective schedule using verified source members and no publication writes."""
    return gacha_patch_and_inertia(
        schedule, manifest, index, read_member, read_history, catalog=catalog, graph=graph, include_inertia=include_inertia,
    )[0]


def gacha_patch_and_inertia(schedule, manifest, index, read_member, read_history, *, catalog=None, graph=None,
                            include_inertia=True) -> tuple[Patch | None, tuple[str, ...]]:
    """Build the gacha patch and record the pools it extends through inertia."""
    selected, pools, histories, shop = _selection(schedule, manifest, catalog)
    custom = [
        pool for pool in gacha_professions.POOLS.values() if schedule.get(pool.id) == "open"
    ]
    inertia = _inertia_pool_ids(schedule, manifest, catalog) if include_inertia else set()
    if not selected and not inertia and not (schedule.keys() & gacha_professions.POOLS.keys()):
        return None, ()
    if inertia and not pools:
        pools = {
            row["gachaPoolId"]: row for _, row in const_json_loader[GACHA_TABLE]["gachaPoolClient"]
            if row["gachaPoolId"] in inertia
        }
    edits = []
    extended = ()
    if selected or custom or inertia:
        name = index.locate("gacha")
        original = read_member(name)
        if selected or inertia:
            edits, extended = _pool_edits(name, original, selected | dict.fromkeys(inertia), pools, manifest.banners)
        startup_progress.tick()
        if custom:
            previous = field_compilers()["gacha-field"].apply(name, original, tuple(edits)) if edits else original
            edits = [ReplaceBundle(name, sha256(original).hexdigest(), add_pools(name, previous, custom))]
            startup_progress.tick()
            for pool in custom:
                edits.extend(banner_edits(graph, read_member, pool))
                startup_progress.tick()
    if shop:
        name = index.locate("shop")
        edits.extend(_shop_edits(name, read_member(name), shop))
    if gacha_schedule.needs_linkage_script_asset(selected):
        name = index.scripts_name()
        edits.extend(_linkage_edits(name, read_member(name)))
    historical_edits, inputs = _history_edits(histories, index, read_member, read_history)
    edits.extend(historical_edits)
    if not schedule and not edits:
        return None, ()
    return Patch("gacha-schedule", tuple(edits), inputs=tuple(inputs), parameters=schedule), extended
