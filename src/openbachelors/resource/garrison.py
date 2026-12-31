"""Restore missing 卫戍协议 entries through the normal Android publication."""

from dataclasses import dataclass
from functools import cache

from ..modes.auto_chess_perm.retained import restore_tables
from ..side_story import retained
from ..util.const_json_loader import const_json_loader
from . import entry_hub, garrison_table, stock_base
from .gacha_bundle import read_bundle
from .inputs import AssetInput
from .patch import AddBundle, AddressEdit, BundleArchive, BundleIndexEdit, BundleMetadata, FieldEdit, Patch
from .patch_hub import ENTRY_HUB_COMPILER, _hub_layout
from .patch_index import AssetRoute, BundleRoute
from .sources import packaged_cdn_input


@cache
def record():
    return const_json_loader["data/garrison_resources.json"].copy()


@cache
def archive_inputs():
    data = record()
    files = const_json_loader["data/official_files.json"]["files"]
    pins = {row["path"]: row for _, row in files if "garrison" in row}
    result = {}
    for name, row in data["bundles"].items():
        source = row if row.get("localOnly") else pins[row["path"]]
        result[name] = packaged_cdn_input({
            "cdnVersion": data["version"], "path": row["path"], "sha256": source["sha256"], "bytes": source["bytes"],
            "member": name, "memberSha256": row["memberSha256"], "memberBytes": row["memberBytes"],
        })
    return result


def preload(names):
    return [archive_inputs()[name] for name in names if not record()["bundles"][name].get("localOnly")]


@dataclass(frozen=True)
class Repair:
    tables: dict
    event_tables: dict
    inputs: dict[str, AssetInput]
    archives: dict[str, AssetInput]
    routes: list


def plan(stock, sources, graph, window):
    data = record()
    pins = data["bundles"]
    tables, inputs = {}, {}
    for kind, rows in restore_tables().items():
        try:
            name = stock.index.locate(kind)
            inputs[name] = sources.input_for_member(stock, name)
            tables[name] = (kind, rows)
        except stock_base.StockError as error:
            stock_base.log_unsupported("garrison:table", f"卫戍协议缺少可补行的客户端表：{error}")

    needed, routes = set(), []
    for name, bundle in pins.items():
        for path in bundle.get("assets", ()):
            address = path.rsplit(".", 1)[0]
            if address not in graph.addresses:
                route = AssetRoute(address, name, address.rsplit("/", 1)[1], "dyn/" + path)
                routes.append(AddressEdit(address, None, route))
                needed.add(name)
    if tables or routes or sources.base_version != data["version"]:
        try:
            hub = stock.index.locate("hub")
            inputs[hub] = sources.input_for_member(stock, hub)
        except stock_base.StockError as error:
            stock_base.log_unsupported("garrison:entry", f"卫戍协议找不到入口索引：{error}")
    event_tables = dict(retained.client_tables(stock, window))
    for name, kind in event_tables.items():
        inputs[name] = sources.input_for_member(stock, name)
        tables.setdefault(name, (kind, {}))
    if not inputs and not routes:
        return None

    # Restore only absent dependencies. A newer bundle of the same logical name stays in use.
    remap = {}
    available = {stock_base.logical_name(name): name for name in graph.bundles}
    pending = list(needed - graph.bundles.keys())
    archives = {}
    while pending:
        name = pending.pop()
        if name in archives:
            continue
        row = pins[name]
        archives[name] = archive_inputs()[name]
        for dep in row.get("direct", []) + row.get("closure", []):
            replacement = available.get(stock_base.logical_name(dep))
            if replacement:
                remap[dep] = replacement
            else:
                pending.append(dep)

    def deps(row, kind):
        return tuple(dict.fromkeys(remap.get(dep, dep) for dep in row.get(kind, ())))

    # Members of a dependency cycle must share a component, distinct from the new base's components.
    offset = max((r.scc or 0 for r in graph.bundles.values()), default=0) + 1
    for name in sorted(archives):
        row = pins[name]
        component = offset + row["component"] if "component" in row else None
        route = BundleRoute(name, row.get("cacheable", False), component, deps(row, "direct"), deps(row, "closure"))
        routes.append(BundleIndexEdit(name, None, route))
    return Repair(tables, event_tables, inputs, archives, routes)


def append(patches, plan, stock, sources, acquired, members, read_payload, window):
    if not plan:
        return {}
    for name, asset in plan.inputs.items():
        if asset in acquired and name not in members:
            members[name] = sources.read_member(stock, name, acquired[asset])
    for name, (kind, rows) in plan.tables.items():
        if name in members:
            events = name in plan.event_tables
            garrison_table.restore(patches, name, members[name], rows, kind, events=events, reopen=window if events else None)

    pins = record()["bundles"]
    # One unavailable archive must not hide independent assets such as the entry or a stage.
    missing = {
        name for name, asset in plan.archives.items() if asset not in acquired and name not in stock.manifest.entries
    }
    status = {"garrisonArchives": sorted(plan.archives)} if plan.archives else {}
    unavailable = missing | {name for name, asset in plan.inputs.items() if asset not in acquired and name not in members}
    if unavailable:
        status["garrisonMissing"] = sorted(unavailable)
    if missing:
        while more := {
            op.name for op in plan.routes if isinstance(op, BundleIndexEdit) and op.name not in missing
            and missing.intersection(op.value.direct + op.value.closure)
        }:
            missing.update(more)
    operations = [
        op for op in plan.routes if (op.name if isinstance(op, BundleIndexEdit) else op.value.bundle) not in missing
    ]
    for name, asset in plan.archives.items():
        if name in stock.manifest.entries or name in missing:
            continue
        row = pins[name]
        archive = BundleArchive(read_payload(acquired[asset]), row["memberSha256"])
        operations.append(AddBundle(name, archive, BundleMetadata(**row["metadata"])))
    entry = record()["entry"]
    for hub in plan.inputs.keys() - plan.tables.keys():
        if hub not in members:
            continue
        _, _, data = read_bundle(members[hub])
        if entry["id"] not in _hub_layout(data, entry_hub.HUB_ADDRESS)[-1]:
            key = (entry_hub.HUB_ADDRESS, entry["id"])
            operations.append(FieldEdit(hub, ENTRY_HUB_COMPILER, key, None, entry["path"]))
    if operations:
        patches.append(Patch("garrison", tuple(operations)))
    return status
