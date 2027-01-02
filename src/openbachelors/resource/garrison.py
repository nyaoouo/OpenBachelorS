"""Restore missing 卫戍协议 entries through the normal Android publication."""

from dataclasses import dataclass
from functools import cache
from pathlib import Path

from ..features.permanent_side_story_medals.patch import obtainable_medal_edits
from ..modes.auto_chess_perm.retained import restore_tables
from ..side_story import retained
from ..util.const_json_loader import const_json_loader
from . import bundle_patch, entry_hub, garrison_table, stock_base
from .gacha_bundle import read_bundle
from .inputs import AssetInput
from .patch import AddBundle, AddressEdit, BundleArchive, BundleIndexEdit, BundleMetadata, FieldEdit, Patch, ReplaceBundle
from .patch_hub import ENTRY_HUB_COMPILER, _hub_layout
from .patch_index import AssetRoute, BundleRoute
from .sources import packaged_cdn_input


TITLE = Path("data/garrison_title.zip")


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
    editions: dict | None = None
    # The edition of the season choice: the goals page and the title pictures are one for the whole server.
    chosen: str | None = None
    # The member of the client's medal table, while there are editions.
    medals: str | None = None
    # Client tables in which our features fill empty places.
    filling: tuple[str, ...] = ()


def plan(stock, sources, graph, window, editions=None, filling=()):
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

    versions = chosen = medals = None
    if editions:
        from ..modes.auto_chess_perm.editions import MODE, client_rows
        from ..modes.season_choice import season_choice

        versions = {}
        for key in editions:
            try:
                projected = client_rows([key])
                name = stock.index.locate("activity")
                inputs[name] = sources.input_for_member(stock, name)
            except (KeyError, ValueError, TypeError, IndexError, OSError) as error:
                stock_base.log_unsupported("garrison:edition", f"跳过卫戍协议旧赛季 {key}：{error}")
                continue
            versions[key] = projected
            tables.setdefault(name, ("activity", {}))
        choice = season_choice(MODE)
        chosen = choice if choice in versions else None
        if versions:
            try:
                medals = stock.index.locate("medal")
                inputs[medals] = sources.input_for_member(stock, medals)
            except stock_base.StockError as error:
                stock_base.log_unsupported("garrison:medal", f"卫戍协议旧赛季的蚀刻章仍显示为无法获得：{error}")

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
    event_tables = dict(retained.client_tables(stock, window)) | {stock.index.locate(kind): kind for kind in filling}
    for name, kind in event_tables.items():
        inputs[name] = sources.input_for_member(stock, name)
        tables.setdefault(name, (kind, {}))
    if not inputs and not routes and versions is None:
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
    if chosen:
        name = data["title"]["original"]["member"]
        if stock.manifest.entries.get(name, {}).get("md5") == pins[name]["metadata"]["md5"]:
            archives[name] = archive_inputs()[name]
        else:
            stock_base.log_unsupported("garrison:title", "卫戍协议旧赛季的标题图不适用于当前客户端资源，显示当前赛季的标题图。")
    return Repair(tables, event_tables, inputs, archives, routes, versions, chosen, medals, filling)


def append(patches, plan, stock, sources, acquired, members, read_payload, window, rows=None):
    if not plan:
        return {}
    for name, asset in plan.inputs.items():
        if asset in acquired and name not in members:
            members[name] = sources.read_member(stock, name, acquired[asset])
    installed = []
    for name, (kind, pinned) in plan.tables.items():
        versions = plan.editions if kind == "activity" else None
        if versions and name not in members:
            stock_base.log_unsupported("garrison:edition", "卫戍协议旧赛季所需的活动表未就绪。")
        if name in members:
            events = name in plan.event_tables
            installed.extend(garrison_table.restore(
                patches, name, members[name], pinned, kind, events=events,
                reopen=window if events else None, editions=versions, chosen=plan.chosen,
                filling=(rows or {}).get(kind),
            ))

    pins = record()["bundles"]
    # One unavailable archive must not hide independent assets such as the entry or a stage.
    missing = {
        name for name, asset in plan.archives.items() if asset not in acquired and name not in stock.manifest.entries
    }
    status = {"garrisonArchives": sorted(plan.archives)} if plan.archives else {}
    if plan.filling:
        written = {op.name for patch in patches for op in patch.operations if isinstance(op, ReplaceBundle)}
        status["filledTables"] = sorted(kind for kind in plan.filling if stock.index.locate(kind) in written)
    if plan.editions is not None:
        status["garrisonInstalled"] = installed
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
    if plan.chosen in installed:
        status["garrisonChosen"] = plan.chosen
        title = record()["title"]
        name = title["original"]["member"]
        asset = plan.archives.get(name)
        if name in stock.manifest.entries and asset in acquired:
            member = bundle_patch.build_member(title, acquired[asset].path, TITLE.read_bytes())
            operations.append(ReplaceBundle(name, pins[name]["metadata"]["md5"], member))
    if installed and plan.medals in members:
        ids = {
            medal for key in installed for row in plan.editions[key]["basicInfo"].values() for medal in row["ungroupedMedalIds"]
        }
        try:
            operations.extend(obtainable_medal_edits(plan.medals, members[plan.medals], ids))
        except stock_base.PARSE_ERRORS as error:
            stock_base.log_unsupported("garrison:medal", f"卫戍协议旧赛季的蚀刻章仍显示为无法获得：{error}")
    entry = record()["entry"]
    for hub in plan.inputs.keys() - plan.tables.keys() - {plan.medals}:
        if hub not in members:
            continue
        _, _, data = read_bundle(members[hub])
        if entry["id"] not in _hub_layout(data, entry_hub.HUB_ADDRESS)[-1]:
            key = (entry_hub.HUB_ADDRESS, entry["id"])
            operations.append(FieldEdit(hub, ENTRY_HUB_COMPILER, key, None, entry["path"]))
    if operations:
        patches.append(Patch("garrison", tuple(operations)))
    return status
