"""Put a theme of Integrated Strategies which is an old event into the Android publication: rows, pages and bundles."""
from dataclasses import dataclass, replace
from hashlib import sha256

from ..modes.rlv2 import THEMES
from ..modes.rlv2.base import Theme
from ..modes.rlv2.retained import merged_topics
from ..util.const_json_loader import const_json_loader
from . import level_data, stock_base, table_data
from .patch import AddressEdit, FieldEdit, Patch, ReplaceBundle, ResourcePatchError, _apply_field_edits
from .patch_fields import field_compilers
from .patch_history import delta_inputs, delta_operations, hub_values, read_delta, sprite_hub_bundle
from .patch_hub import ENTRY_HUB_COMPILER
from .patch_index import AssetRoute, read_resource_index
from .patch_tables import read_model
from .runtime_assets import SIDE_STORY_RESOURCES

TABLE = "roguelike_topic"
# Tables of a detail which are keyed by a mode or a node type: the client keeps them as lists of pairs.
PAIRS = (("nodeTypeData",), ("battleSummeryDescriptions",), ("gameConst", "itemDropTagDict"))


@dataclass(frozen=True)
class Plan:
    theme: Theme
    table: str
    members: dict  # stock member -> its input, and what the package calls it
    names: dict
    archives: dict

    def assets(self):
        return [*self.members.values(), *self.archives.values()]


def _off(theme, reason):
    """Log why the theme stays out; returns the reason for the settings view."""
    stock_base.log_off(f"rlv2-retained:{theme.id}", f"{theme.id} 未写入客户端资源：{reason}")
    return str(reason)


def plan(stock, sources, graph, settings):
    """The themes switched on; the second value says why one of them cannot be built: {setting: reason}."""
    plans, reasons = [], {}
    for theme in THEMES:
        if theme.retained is None or not settings.get(theme.retained.setting):
            continue
        try:
            names = {"config": stock.index.by_logical("config/common.ab")}
            data = read_delta(theme.retained.package, SIDE_STORY_RESOURCES).data
            names.update((row["hub"], sprite_hub_bundle(stock.index, row["hub"])) for row in data.get("spriteHubs", ()))
            hubs = [*theme.retained.hub_keys, *([theme.retained.item_hub] if theme.retained.item_hub else ())]
            names.update((hub, graph.addresses[hub].bundle) for hub in hubs)
            table = stock.index.locate("roguelike")
            if theme.retained.music:
                names["audio"] = stock.index.locate("audio")
            members = {name: sources.input_for_member(stock, name) for name in {table, *names.values()}}
            plans.append(Plan(theme, table, members, names, delta_inputs(theme.retained.package)))
        except (stock_base.StockError, ResourcePatchError, OSError, KeyError) as error:
            reasons[theme.retained.setting] = _off(theme, error)
    return plans, reasons


def client_rows(rows):
    """The rows of a retained theme in the form of the client's table."""
    rows = {section: dict(added) for section, added in rows.items() if section != "customizeData"}
    for theme_id, detail in rows["details"].items():
        detail = rows["details"][theme_id] = dict(detail)
        for *path, key in PAIRS:
            holder = detail
            for step in path:
                holder[step] = dict(holder[step])
                holder = holder[step]
            holder[key] = [{"key": name, "value": value} for name, value in holder[key].items()]
    return rows


def _rewritten(member, rows):
    asset = table_data.read_table(member, TABLE)
    model = merged_topics(table_data.decode(asset.flatbuffer, TABLE), client_rows(rows))
    return level_data.write_levels(member, {asset.name: asset.header + table_data.encode(model, TABLE)})


def _with_music(member, music):
    asset = table_data.read_table(member, "audio")
    model = table_data.decode(asset.flatbuffer, "audio")
    if lost := set(music.values()) - {bank["name"] for bank in model["bgmBanks"]}:
        raise ResourcePatchError(f"音频表缺少 {sorted(lost)}")
    model = {**model, "bankAlias": model["bankAlias"] | music}
    return level_data.write_levels(member, {asset.name: asset.header + table_data.encode(model, "audio")})


def alias_operations(aliases, addresses):
    """Routes which open what stands under one prefix by another one as well."""
    found = []
    for prefix, target in aliases.items():
        for address, route in addresses.items():
            alias = prefix + address.removeprefix(target)
            if address.startswith(target) and alias not in addresses:
                found.append(AddressEdit(alias, None, AssetRoute(alias, route.bundle, route.asset, route.path)))
    return found


def _operations(plan, stock, members, files):
    retained = plan.theme.retained
    delta = read_delta(retained.package, SIDE_STORY_RESOURCES, files)
    operations, inputs = delta_operations(
        delta, stock.manifest.entries, stock.raw_index, stock.index, plan.names,
        {name: members[name] for name in plan.names.values()}, members.__getitem__,
    )
    base = read_resource_index(stock.raw_index).addresses
    addresses = base | {edit.address: edit.value for edit in operations if isinstance(edit, AddressEdit)}
    keys = [
        FieldEdit(base[hub].bundle, ENTRY_HUB_COMPILER, (base[hub].path, key), None, value)
        for hub, rows in retained.hub_keys.items() for key, value in rows.items()
    ]
    if hub := retained.item_hub:
        route = base[hub]
        pictures = hub_values(members[route.bundle], route.path)
        pictures |= {row["key"]: row["value"] for row in delta.data.get("spriteHubs", ()) if row["hub"] == hub}
        items = const_json_loader[retained.rows].copy()["details"][plan.theme.id]["items"]
        keys += [
            FieldEdit(route.bundle, ENTRY_HUB_COMPILER, (route.path, item_id), None, pictures[item["iconId"]])
            for item_id, item in items.items() if item["iconId"] in pictures and item_id not in pictures
        ]
    if retained.music:
        name = plan.names["audio"]
        operations = [*operations, ReplaceBundle(name, sha256(members[name]).hexdigest(), _with_music(members[name], retained.music))]
    return [*operations, *alias_operations(retained.aliases, addresses), *keys], inputs


def append(patches, plans, stock, sources, acquired, members):
    """Fold each theme into one patch; returns why one stays out: {setting: reason}.

    A missing file does not count as a degraded build: a start without network would then build anew every time.
    """
    reasons = {}
    for plan in plans:
        theme = plan.theme
        if absent := [name for name, asset in {**plan.members, **plan.archives}.items() if asset not in acquired]:
            reasons[theme.retained.setting] = _off(theme, f"缺少 {len(absent)} 个资源")
            continue
        for name, asset in plan.members.items():
            if name not in members:
                members[name] = sources.read_member(stock, name, acquired[asset])
        files = {path: acquired[asset].path for path, asset in plan.archives.items()}
        try:
            operations, inputs = _operations(plan, stock, members, files)
            # The dates of the month squads are written at places of the stock table, so they go in first.
            edits = [op for patch in patches for op in patch.operations if isinstance(op, FieldEdit) and op.bundle == plan.table]
            table = members[plan.table]
            if edits:
                table = _apply_field_edits(plan.table, table, edits, field_compilers()[edits[0].compiler])
            result = _rewritten(table, const_json_loader[theme.retained.rows].copy())
        except (ResourcePatchError, table_data.TableDataError, level_data.LevelDataError, *stock_base.PARSE_ERRORS) as error:
            reasons[theme.retained.setting] = _off(theme, error)
            continue
        for number, patch in enumerate(patches):
            kept = tuple(op for op in patch.operations if not (isinstance(op, FieldEdit) and op.bundle == plan.table))
            if len(kept) != len(patch.operations):
                patches[number] = replace(patch, operations=kept)
        operations.append(ReplaceBundle(plan.table, sha256(members[plan.table]).hexdigest(), result))
        patches.append(Patch(f"rlv2-retained:{theme.id}", tuple(operations), inputs=inputs))
    return reasons
