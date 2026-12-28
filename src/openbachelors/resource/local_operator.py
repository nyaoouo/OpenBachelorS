"""Carry the registered local operators in the Android publication."""

from dataclasses import dataclass, replace
from hashlib import sha256
import re

from ..user.local_operator import CARD_HUBS
from ..util.const_json_loader import const_json_loader
from . import level_data, patch_shop_portraits, stock_base, table_data
from .patch import (
    AddBundle, AddressEdit, BundleIndexEdit, BundleMetadata, FieldEdit, Patch, ReplaceBundle, _apply_field_edits,
    _manifest_metadata,
)
from .patch_fields import field_compilers
from .patch_growth import scaled_character
from .patch_index import AssetRoute, BundleRoute, validate_routes
from .patch_tables import read_model, table_compilers


@dataclass(frozen=True)
class Repair:
    tables: dict
    inputs: dict
    operators: dict
    issues: list
    hubs: dict


def input_files():
    for operator in const_json_loader.local_operator.configured.values():
        yield operator.folder / "operator.json"
        if operator.bundles:
            yield operator.folder / "bundles.json"
            for entry in operator.bundles:
                yield operator.folder / entry["file"]


def _off(reason):
    stock_base.log_off("custom-operator:publication", reason)
    return {"customOperatorReason": reason}


def _refused(error):
    return _off(f"本地干员未写入客户端资源：{error}")


def _table_name(graph, table):
    pattern = re.compile(f"gamedata/excel/{table}_table[0-9a-f]{{6}}")
    found = {route.bundle for address, route in graph.addresses.items() if pattern.fullmatch(address)}
    if len(found) != 1:
        raise ValueError(f"资源索引中找不到唯一的 {table}_table")
    return found.pop()


def _bundle_operations(operator, stock, graph, used):
    if not operator.bundles:
        return []
    available = {stock_base.logical_name(name): name for name in graph.bundles}

    def current(names):
        # A newer client may keep a dependency under another hash suffix.
        return tuple(
            name if name in graph.bundles else available.get(stock_base.logical_name(name), name) for name in names
        )

    bundles, addresses, operations = {}, {}, []
    for rows in operator.bundles:
        row = rows["bundle"]
        name = row["name"]
        if name in used or name in bundles or name in graph.bundles or name in stock.manifest.entries:
            raise ValueError(f"资源包 {name} 重名")
        bundles[name] = BundleRoute(name, row["cacheable"], row["scc"], current(row["direct"]), current(row["closure"]))
        metadata = {key: value for key, value in rows["manifest"].items() if key in ("cat", "meta", "thash")}
        bundle = AddBundle(name, rows["member"], BundleMetadata(**metadata))
        _manifest_metadata(name, bundle.metadata)
        operations += [bundle, BundleIndexEdit(name, None, bundles[name])]
        for address in rows["addresses"]:
            route = AssetRoute(**address)
            if route.address in used or route.address in addresses or route.address in graph.addresses:
                raise ValueError(f"资源地址 {route.address} 重名")
            addresses[route.address] = route
            operations.append(AddressEdit(route.address, None, route))
    validate_routes(graph.bundles | bundles, addresses)
    used.update(bundles)
    used.update(addresses)
    return operations


def plan(stock, sources, graph):
    configured = const_json_loader.local_operator.configured
    tables, inputs, operators, used, issues = {}, {}, {}, set(), []
    for key, operator in configured.items():
        try:
            names = {table: _table_name(graph, table) for table in operator.rows if table not in tables}
            assets = {name: sources.input_for_member(stock, name) for name in names.values()}
            operations = _bundle_operations(operator, stock, graph, used)
        except (OSError, ValueError, KeyError, TypeError, AttributeError) as error:
            issues.append(f"{operator.folder.name}：{error}")
            continue
        tables.update(names)
        inputs.update(assets)
        operators[key] = (operator, operations)
    hubs = {}
    for field, address in CARD_HUBS.items():
        # Every operator gets an avatar key; the portrait hub only matters to own portraits.
        if not any(field == "avatarId" or field in operator.borrowed for operator, _ in operators.values()):
            continue
        try:
            name = graph.addresses[address].bundle
            inputs[name] = sources.input_for_member(stock, name)
            hubs[field] = name
        except (OSError, ValueError, KeyError):
            pass
    return Repair(tables, inputs, operators, issues, hubs) if configured else None


def _rewrite(member, table, operators, growth_cost):
    asset = table_data.read_table(member, table)
    model = table_data.decode(asset.flatbuffer, table)
    for operator in operators:
        for collection, additions in operator.rows.get(table, {}).items():
            if model[collection].keys() & additions.keys():
                raise ValueError(f"{table} 编号与客户端重复")
            if table == "character" and growth_cost is not None:
                additions = {key: scaled_character(row, growth_cost) for key, row in additions.items()}
            model[collection].update(additions)
    result = level_data.write_levels(member, {asset.name: asset.header + table_data.encode(model, table)})
    if read_model(result, table) != model:
        raise table_data.TableDataError(f"{table}_table 重新编码后内容改变")
    return result


def _member(patches, name, plan, stock, sources, acquired, members, compilers):
    """The stock member of a bundle with the field edits other patches make to it."""
    if name not in members:
        members[name] = sources.read_member(stock, name, acquired[plan.inputs[name]])
    # Other field edits (growth costs) address the stock member, so apply them first.
    edits = [op for patch in patches for op in patch.operations if isinstance(op, FieldEdit) and op.bundle == name]
    return _apply_field_edits(name, members[name], edits, compilers[edits[0].compiler]) if edits else members[name]


def _add_cards(name, member, field, address, operators, notes):
    """The hub member with the keys of these operators, or None when they need none."""
    directory, asset = address.rsplit("/", 1)[0] + "/", f"dyn/{address}.asset"
    *_, pictures = patch_shop_portraits._read_hub(member, asset)
    stock_values = {key.lower(): value for key, value in pictures.items()}
    keys = {}
    for char_id, operator in operators.items():
        skin, = operator.rows["skin"]["charSkins"].values()
        if field in operator.borrowed:
            keys[skin[field]] = (directory + skin[field]).lower()
        elif field == "avatarId":
            # The item view asks for the operator id itself.
            if value := stock_values.get((skin[field] or "").lower()):
                keys[char_id] = value
            else:
                notes.append(f"{operator.folder.name}：头像索引中没有 {skin[field]}")
    if not keys:
        return None
    edits = [FieldEdit(name, "card-hub", (key,), None, value) for key, value in keys.items()]
    result = patch_shop_portraits._apply_fields(name, member, edits, asset)
    if patch_shop_portraits._read_hub(result, asset)[-1] != pictures | keys:
        raise ValueError(f"{address} 重新编码后内容改变")
    return result


def _without_card(operator, field):
    """The operator as published when the hub of her own card cannot be written."""
    if field not in operator.borrowed:
        return operator
    skin = operator.rows["skin"]
    rows = {key: row | {field: operator.borrowed[field]} for key, row in skin["charSkins"].items()}
    return replace(operator, rows=operator.rows | {"skin": skin | {"charSkins": rows}})


def append(patches, plan, stock, sources, acquired, members, growth_cost=None):
    """Fold all local rows and assets into one patch."""
    if not plan:
        return {}
    operators, operations, issues, folded = {}, [], plan.issues.copy(), set()
    for key, (operator, bundles) in plan.operators.items():
        if all(plan.inputs[plan.tables[t]] in acquired for t in operator.rows):
            operators[key] = operator
            operations.extend(bundles)
        else:
            issues.append(f"{operator.folder.name}：缺少客户端数据表")
    compilers = {**field_compilers(), **table_compilers()}
    notes = []
    # The hubs come first: a card which cannot be listed there is also left out of the skin row.
    for field, address in CARD_HUBS.items():
        if not any(field == "avatarId" or field in op.borrowed for op in operators.values()):
            continue
        try:
            name = plan.hubs.get(field)
            if name is None or plan.inputs[name] not in acquired:
                raise ValueError("缺少客户端资源")
            member = _member(patches, name, plan, stock, sources, acquired, members, compilers)
            replacement = _add_cards(name, member, field, address, operators, notes)
        except (OSError, TypeError, *stock_base.PARSE_ERRORS) as error:
            notes.append(f"本地干员图片未写入客户端资源，沿用原图（{address}）：{error}")
            operators = {key: _without_card(op, field) for key, op in operators.items()}
            continue
        if replacement:
            operations.append(ReplaceBundle(name, sha256(members[name]).hexdigest(), replacement))
            folded.add(name)
    try:
        for table, name in plan.tables.items():
            if not any(table in op.rows for op in operators.values()):
                continue
            member = _member(patches, name, plan, stock, sources, acquired, members, compilers)
            replacement = _rewrite(member, table, operators.values(), growth_cost)
            operations.append(ReplaceBundle(name, sha256(members[name]).hexdigest(), replacement))
            folded.add(name)
    except (OSError, ValueError, KeyError, TypeError) as error:
        return _refused(error)
    for number, patch in enumerate(patches):
        kept = tuple(op for op in patch.operations if not (isinstance(op, FieldEdit) and op.bundle in folded))
        if len(kept) != len(patch.operations):
            patches[number] = replace(patch, operations=kept)
    if issues:
        notes.insert(0, f"本地干员未写入客户端资源：{'、'.join(issues)}")
    settings = _off("；".join(notes)) if notes else {}
    if operations:
        patches.append(Patch("local-operator", tuple(operations)))
        settings["customOperatorIds"] = list(operators)
    return settings
