from base64 import b64decode, b64encode
from dataclasses import asdict, dataclass, replace
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
import re
from struct import pack, unpack_from
from zipfile import BadZipFile, ZipFile
from zlib import error as ZipDataError

from . import bundle_patch, gacha_bundle, gacha_linkage_asset, entry_hub
from ..features.permanent_side_story_medals.patch import reopened_medal_edits
from ..side_story import assets as side
from ..util import startup_progress
from . import stock_base
from ..util.helper import get_asset_filename
from ..side_story.local_reopen import local_reopen_record
from ..side_story.records import RECORDS
from ..side_story.history import _activity_asset_map, pack_activity_asset_map
from ..side_story.reopen import build_reopen_window
from .inputs import member_names
from .patch import (
    AddBundle, AddressEdit, BundleArchive, BundleCompiler, BundleIndexEdit, BundleMetadata, FieldEdit, Patch,
    ResourcePatchError, _archive, _load_manifest, _manifest_metadata, _read_member,
)
from .patch_index import AssetRoute, BundleRoute, ResourceIndexError, read_resource_index
from .sources import packaged_cdn_input
from .state import record_warning
from .runtime_assets import SIDE_STORY_RESOURCES


WINDOW_TABLES = ("activity", "zone", "stage")
THEME_HUB_ADDRESS = "dyn/arts/ui/stage/hometheme/theme_hub.asset"
ACTIVITY_ASSET_MAP = "activity-asset-map"
COLLISION_ITEM = "resource-publication:history-delta"
# Anonymous stock bundles the stored routes name, and the StockIndex method that finds each on the current base.
ANONYMOUS_DEPENDENCIES = {
    "anon/c43f29ece5d302ba5b24e1f1aee81907.bin": "scripts_name",
    "anon/94ffc461d3d8b93b8d90c613fcd7a994.bin": "scripts_name",
    "anon/4d9852fb8b507754df8e18a4c5f2e07f.bin": "common_name",
    "anon/508dbc8e5479f0c8b4b24cf1d9c558e8.bin": "config_name",
}
DIRECTORY = re.compile(r"[A-Za-z0-9._-]+")
DELTA_KEYS = {"format", "activity", "bundles", "addresses", "hubs", "monoScripts", "assetMap"}
BUNDLE_KEYS = {"name", "file", "memberSha256", "metadata", "route"}
MEMBER_FIELDS = {"member", "memberSha256", "memberBytes"}
METADATA_TYPES = {"cat": int, "meta": int, "hash": str, "md5": str, "thash": str}
ENTRY_MISSING = "当前资源基线缺少活动 {} 的入口资源，需要先补存增量。"


def _base_record(activity_id):
    record = local_reopen_record(activity_id)
    return record is not None and record.resources == "base"


def _delta_record(activity_id):
    record = local_reopen_record(activity_id)
    return record is not None and record.resources == "delta"


def hub_has_entry(hub_bundle, activity_id):
    return activity_id in hub_values(hub_bundle, entry_hub.HUB_ADDRESS)


def _stock_layout(manifest_bytes, raw_index):
    manifest, entries, _ = _load_manifest(manifest_bytes, raw_index)
    name = manifest["manifestName"]
    return manifest, entries, stock_base.StockIndex(raw_index, name, entries[name]["md5"])


def _matches_cdn_member(receipt, payload):
    if "cdnVersion" not in receipt:
        return False
    asset = packaged_cdn_input(receipt)
    if not asset.complete_members or len(payload) != asset.transport_size:
        return False
    (name, digest), = asset.complete_members
    with ZipFile(BytesIO(payload)) as package:
        if member_names(package) != [name]:
            return False
        member = package.read(name)
    return digest.matches({"sha256": sha256(member).hexdigest()}, len(member))


def _patched_file(directory, receipts, receipt, remote_files):
    key = receipt["path"]
    patches = _package_file(directory, receipts, receipt["patch"])
    try:
        member = bundle_patch.build_member(receipt, remote_files[key], patches)
    except (BadZipFile, OSError, RuntimeError, *stock_base.PARSE_ERRORS, ZipDataError) as error:
        raise ResourcePatchError(f"Cannot build patched activity resource: {key}") from error
    if len(member) != receipt["memberBytes"] or sha256(member).hexdigest() != receipt["memberSha256"]:
        raise ResourcePatchError(f"Patched activity resource checksum mismatch: {key}")
    return _archive(receipt["member"], member)


def _package_file(directory, receipts, filename, remote_files=None):
    key = f"{directory.name}/{filename}"
    try:
        receipt = receipts[key]
        if "patch" in receipt:
            return _patched_file(directory, receipts, receipt, remote_files)
        path = (remote_files or {}).get(key, directory / filename)
        payload = path.read_bytes()
        if len(payload) == receipt["bytes"] and ("cdnVersion" not in receipt or receipt["sha256"] == sha256(payload).hexdigest()):
            return payload
    except (OSError, KeyError) as error:
        raise ResourcePatchError(f"Missing packaged activity resource or receipt: {key}") from error
    try:
        if _matches_cdn_member(receipt, payload):
            return payload
    except (BadZipFile, KeyError, RuntimeError, ValueError, ZipDataError) as error:
        raise ResourcePatchError(f"Invalid packaged activity archive or member identity: {key}") from error
    raise ResourcePatchError(f"Packaged activity resource checksum mismatch: {key}")


def _invalid(activity_id, reason):
    error = ResourcePatchError(f"本地复刻增量格式无效：{activity_id}")
    error.__cause__ = reason if isinstance(reason, BaseException) else ValueError(reason)
    return error


def _unique_pairs(pairs):
    keys = [key for key, _ in pairs]
    if len(set(keys)) != len(keys):
        raise ValueError("repeated JSON key")
    return dict(pairs)


@dataclass(frozen=True)
class Delta:
    activity: str
    directory: Path
    receipts: dict
    remote_files: dict
    data: dict


def _check_receipt(row):
    if type(row) is not dict or type(row.get("path")) is not str:
        raise ValueError("receipt path")
    # The archive of a patched file is made here, so its row pins the original's archive and the built member.
    archive = row["original"] if "patch" in row else row
    if type(archive.get("bytes")) is not int or archive["bytes"] < 0:
        raise ValueError(f"receipt bytes of {row['path']}")
    if type(archive.get("sha256")) is not str or re.fullmatch(r"[0-9a-f]{64}", archive["sha256"]) is None:
        raise ValueError(f"receipt sha256 of {row['path']}")
    if (present := MEMBER_FIELDS.intersection(row)) and present != MEMBER_FIELDS:
        raise ValueError(f"member identity of {row['path']}")


def read_catalog(activity_id, root):
    """The directory name and receipts of one schema-2 catalog entry."""
    try:
        catalog = json.loads((root / "catalog.json").read_bytes(), object_pairs_hook=_unique_pairs)
        entry = catalog["activities"][activity_id]
        directory = entry["directory"]
        if (
            catalog["schema"] != 2 or type(directory) is not str or DIRECTORY.fullmatch(directory) is None
            or directory in (".", "..") or entry["delta"] != f"{directory}/delta.json"
        ):
            raise ValueError("catalog entry")
        for row in catalog["files"]:
            _check_receipt(row)
        receipts = {row["path"]: row for row in catalog["files"]}
        if len(receipts) != len(catalog["files"]):
            raise ValueError("repeated receipt")
        if entry["delta"] not in receipts:
            raise ValueError("receipt of delta.json")
    except (OSError, KeyError, TypeError, ValueError) as error:
        raise _invalid(activity_id, error)
    return directory, receipts


def _check_metadata(name, metadata):
    if type(metadata) is not dict or metadata.keys() - METADATA_TYPES.keys():
        raise ValueError(f"metadata of {name}")
    if any(type(value) is not METADATA_TYPES[key] for key, value in metadata.items()):
        raise ValueError(f"metadata type in {name}")
    try:
        _manifest_metadata(name, BundleMetadata(**metadata))
    except ResourcePatchError as error:
        raise ValueError(str(error)) from error


def _check_route(name, route):
    if type(route) is not dict or route.keys() != {"cacheable", "direct", "closure"} or type(route["cacheable"]) is not bool:
        raise ValueError(f"route of {name}")
    for key in ("direct", "closure"):
        names = route[key]
        if type(names) is not list or any(type(item) is not str for item in names) or len(set(names)) != len(names):
            raise ValueError(f"route {key} of {name}")


def _rows(data, key, keys):
    rows = data[key]
    if type(rows) is not list or any(type(row) is not dict or row.keys() != keys for row in rows):
        raise ValueError(key)
    return rows


def _sprite_hubs(data):
    """Rows of the picture hubs that must list pictures of the package, which a base without the event does not."""
    return _rows(data, "spriteHubs", {"hub", "key", "value"}) if "spriteHubs" in data else []


def sprite_hub_bundle(index, hub):
    """Hubs below activity/ share the bundle of their folder while story pictures have a bundle per hub."""
    logical = "/".join(hub.split("/", 2)[:2]) if hub.startswith("activity/") else hub
    return index.by_logical(f"{logical}.ab")


def _sorted_unique(values, what):
    if values != sorted(set(values)):
        raise ValueError(f"{what} out of order or repeated")


def _check_delta(activity_id, data, directory, receipts):
    if type(data) is not dict or data.keys() - {"spriteHubs"} != DELTA_KEYS or type(data["format"]) is not int or data["format"] != 1:
        raise ValueError("top level")
    if data["activity"] != activity_id:
        raise ValueError("activity")
    bundles = _rows(data, "bundles", BUNDLE_KEYS)
    for row in bundles:
        name, filename, member = row["name"], row["file"], row["memberSha256"]
        if any(type(value) is not str or not value for value in (name, filename)):
            raise ValueError("bundle name or file")
        if filename != get_asset_filename(name) or f"{directory}/{filename}" not in receipts:
            raise ValueError(f"file of {name}")
        if type(member) is not str or re.fullmatch(r"[0-9a-f]{64}", member) is None:
            raise ValueError(f"memberSha256 of {name}")
        _check_metadata(name, row["metadata"])
        _check_route(name, row["route"])
    _sorted_unique([row["name"] for row in bundles], "bundles")
    addresses = _rows(data, "addresses", {"address", "bundle", "asset", "path"})
    for row in addresses:
        if any(type(row[key]) is not str or not row[key] for key in ("address", "bundle")) or any(
            row[key] is not None and type(row[key]) is not str for key in ("asset", "path")
        ):
            raise ValueError("address row")
    _sorted_unique([row["address"] for row in addresses], "addresses")
    if data["hubs"] != RECORDS.get(activity_id).restoration.hubs(activity_id):
        raise ValueError("hubs")
    sprites = _sprite_hubs(data)
    if any(type(value) is not str or not value for row in sprites for value in row.values()):
        raise ValueError("spriteHubs row")
    _sorted_unique([(row["hub"], row["key"]) for row in sprites], "spriteHubs")
    scripts = _rows(data, "monoScripts", {"pathId", "record"})
    for row in scripts:
        if type(row["pathId"]) is not int or type(row["record"]) is not str or re.fullmatch(r"(?:[0-9a-f]{2})+", row["record"]) is None:
            raise ValueError("monoScript row")
    _sorted_unique([row["pathId"] for row in scripts], "monoScripts")
    routes = _rows(data, "assetMap", {"aspect", "key", "value"})
    owners = RECORDS.get(activity_id).restoration.route_owners(activity_id)
    for row in routes:
        value = row["value"]
        if any(type(row[key]) is not str or not row[key] for key in ("aspect", "key")) or type(value) is not dict:
            raise ValueError("assetMap row")
        if value.get("activity") not in owners or type(value.get("resPath")) is not str:
            raise ValueError("assetMap value")
    _sorted_unique([(row["aspect"], row["key"]) for row in routes], "assetMap")


def _load_delta(activity_id, root, remote_files=None):
    return read_delta(activity_id, root, remote_files) if _delta_record(activity_id) else None


def read_delta(activity_id, root, remote_files=None):
    name, receipts = read_catalog(activity_id, root)
    directory = root / name
    payload = _package_file(directory, receipts, "delta.json")
    try:
        data = json.loads(payload, object_pairs_hook=_unique_pairs)
        _check_delta(activity_id, data, name, receipts)
    except (KeyError, TypeError, ValueError) as error:
        raise _invalid(activity_id, error)
    return Delta(activity_id, directory, receipts, remote_files or {}, data)


def _shared_bundles(index, delta, activity_id):
    names = {kind: index.locate(kind) for kind in WINDOW_TABLES}
    names["medal"] = index.locate("medal")
    if _base_record(activity_id):
        names["hub"] = index.locate("hub")
    if delta is not None:
        names["hub"] = index.locate("hub")
        if "theme" in delta.data["hubs"]:
            names["theme"] = index.by_logical("arts/ui/stage/hometheme/theme_hub.ab")
        names["config"] = index.by_logical("config/common.ab")
        names.update((row["hub"], sprite_hub_bundle(index, row["hub"])) for row in _sprite_hubs(delta.data))
        if delta.data["monoScripts"]:
            names["scripts"] = index.scripts_name()
    return names


def history_patch_members(window, stock):
    """Declare which stock members must be verified before compiling one activity patch."""
    return _members(window, stock.manifest.entries, stock.index, _load_delta(window.activity_id, SIDE_STORY_RESOURCES))


def _members(window, entries, index, delta):
    names = list(_shared_bundles(index, delta, window.activity_id).values())
    if delta is not None:
        rows = [row for row in delta.data["bundles"] if row["name"] not in entries and row["name"] not in index.names]
        names.extend(name for found in _stock_siblings(rows, index.names).values() for name in found)
    return tuple(names)


def checked_history_members(window, stock, graph):
    """Check the combined stock and delta routes before requesting any historical downloads."""
    activity = window.activity_id
    delta = _load_delta(activity, SIDE_STORY_RESOURCES)
    entries, index = stock.manifest.entries, stock.index
    members = _members(window, entries, index, delta)
    needed = set(side.level_addresses(activity))
    supplied, added, renamed = set(), {}, {}
    dependencies = set(members)
    if delta:
        data = delta.data
        supplied = {row["name"] for row in data["bundles"]}
        added = {row["address"]: row["bundle"] for row in data["addresses"]}
        renamed = _renamed_dependencies(data["bundles"], data["addresses"], index)
        for row in data["bundles"]:
            dependencies.update(row["route"]["direct"])
            dependencies.update(row["route"]["closure"])
        needed.update(data["hubs"].values())
        needed.update(row["value"] for row in _sprite_hubs(data))
        needed.update(row["value"]["resPath"].lower() for row in data["assetMap"])
        needed.update(added)
    else:
        needed.add("arts/ui/stage/hometheme/" + activity)
    for address in sorted(needed):
        if route := graph.addresses.get(address):
            dependencies.add(route.bundle)
        elif address in added:
            dependencies.add(added[address])
        else:
            raise stock_base.StockError(f"缺少资源地址 {address}")
    for name in sorted(dependencies - supplied):
        actual = renamed.get(name, name)
        if actual not in graph.bundles or actual not in entries:
            raise stock_base.StockError(f"缺少依赖资源 {actual}")
    return members, index.locate("hub") if delta is None else None


def check_history_entry(activity, member, graph):
    address = hub_values(member, entry_hub.HUB_ADDRESS).get(activity)
    if not address:
        raise stock_base.StockError(ENTRY_MISSING.format(activity))
    if address.lower() not in graph.addresses:
        raise stock_base.StockError(f"缺少入口地址 {address}")


def history_remote_inputs(window, *, template_root=SIDE_STORY_RESOURCES):
    return delta_inputs(window.activity_id, template_root) if _delta_record(window.activity_id) else {}


def delta_inputs(activity_id, template_root=SIDE_STORY_RESOURCES):
    """The files of a stored package which the CDN serves, by their path in the catalog."""
    name, receipts = read_catalog(activity_id, template_root)
    try:
        return {
            path: packaged_cdn_input(row) for path, row in receipts.items()
            if path.startswith(f"{name}/") and "cdnVersion" in row
        }
    except (AttributeError, KeyError, TypeError, ValueError) as error:
        raise _invalid(activity_id, error)


def _reachable(name, graph):
    seen, pending = set(), [name]
    while pending:
        name = pending.pop()
        if name not in seen:
            seen.add(name)
            pending.extend(graph[name] - seen)
    return seen


def _added_components(original, added):
    direct = {name: set(route.direct) & added.keys() for name, route in added.items()}
    reverse = {name: set() for name in added}
    for name, dependencies in direct.items():
        for dependency in dependencies:
            reverse[dependency].add(name)
    next_scc = max((route.scc for route in original.values()), default=-1) + 1
    components, remaining = {}, set(added)
    while remaining:
        name = min(remaining)
        group = _reachable(name, direct) & _reachable(name, reverse)
        remaining -= group
        if len(group) > 1:
            components.update(dict.fromkeys(group, next_scc))
            next_scc += 1
    return components


def _window_changes(kind, data, plan, window):
    changes = side._window_updates(kind, data, plan, window)
    offsets = sorted(offset for offset, _ in changes)
    if any(right - left < 8 for left, right in zip(offsets, offsets[1:])):
        raise ResourcePatchError(f"Overlapping field edits in {kind} for activity {plan.activity_id}")
    return changes


def _activity_root(data):
    from . import table_data
    from .patch_fields import SIGN_HEADER_SIZE, text_assets

    asset = stock_base.only(text_assets(data), "活动表")
    return table_data._layout("activity", table_data.BASE_REVISION).root, stock_base.target(data, asset.body + SIGN_HEADER_SIZE)


def _banner_edits(name, data, activity_id):
    """Take the banner off Home: its page and an open contingency contract ask the server at once, and one waits for ever."""
    layout, root = _activity_root(data)
    slot, _, entries = layout.by_name["basicInfo"]
    rows = (stock_base.target(data, row) for row in stock_base.vector_slots(data, stock_base.field(data, root, slot)))
    row = stock_base.only([value for row in rows if (value := side._dict_value(data, row, activity_id)) is not None], activity_id)
    position = stock_base.field(data, row, entries.table.by_name["value"][2].table.by_name["displayOnHome"][0])
    if position is not None and data[position]:
        yield FieldEdit(name, "flatbuffer-i64", (position, 1), "\x01", "\x00")


def _activity_details(data, record):
    layout, root = _activity_root(data)
    slot, _, kind = layout.by_name["activity"]
    activity = stock_base.target(data, stock_base.field(data, root, slot))
    slot, _, entries = kind.table.by_name[record.reopen.type]
    rows = stock_base.vector_slots(data, stock_base.field(data, activity, slot))
    values = [side._dict_value(data, stock_base.target(data, row), record.id) for row in rows]
    entry = stock_base.only([value for value in values if value is not None], record.id)
    return entry, entries.table.by_name["value"][2].table


def _constant_edits(name, data, record):
    entry, details = _activity_details(data, record)
    slot, _, constants = details.by_name["constData"]
    table = stock_base.target(data, stock_base.field(data, entry, slot))
    for key, value in record.restoration.const_data_strings.items():
        position = stock_base.field(data, table, constants.table.by_name[key][0])
        current = stock_base.string(data, position)
        if current != value:
            yield FieldEdit(name, "flatbuffer-i64", (position, "utf8"), current, value)


def _chapter_edits(name, data, record):
    from ..const.filepath import STAGE_TABLE
    from ..util.const_json_loader import const_json_loader

    stages = const_json_loader[STAGE_TABLE]["stages"]
    entry, details = _activity_details(data, record)
    slot, _, jumps = details.by_name["stageInfo"]
    fields = jumps.elem.table.by_name
    for offset in stock_base.vector_slots(data, stock_base.field(data, entry, slot)):
        jump = stock_base.target(data, offset)
        stage_id = stock_base.string(data, stock_base.field(data, jump, fields["stageId"][0]))
        if stage_id in record.mainline_stages:
            position = stock_base.field(data, jump, fields["zoneId"][0])
            current = stock_base.string(data, position)
            zone = stages[stage_id]["zoneId"]
            if current != zone:
                yield FieldEdit(name, "flatbuffer-i64", (position, "utf8"), current, zone)


def _supply_edits(name, data, record, plan, window):
    """Move the printed expiry of event supplies with the end of the rewards, as their claim does."""
    entry, details = _activity_details(data, record)
    slot, _, _ = details.by_name["apSupplyOutOfDateDict"]
    for offset in stock_base.vector_slots(data, stock_base.field(data, entry, slot)):
        position = stock_base.field(data, stock_base.target(data, offset), 1)
        expiry, = unpack_from("<q", data, position)
        yield FieldEdit(name, "flatbuffer-i64", (position,), expiry, window.reward_end + expiry - plan.reward_end)


def _without_table(document, key):
    """One BSON document without the embedded table under this key."""
    head = b"\x03" + key.encode() + b"\x00"
    at = stock_base.only([found.start() for found in re.finditer(re.escape(head), document)], key)
    body = at + len(head)
    kept = document[4:at] + document[body + unpack_from("<i", document, body)[0]:]
    return pack("<i", len(kept) + 4) + kept


def _page_edits(name, data, record):
    layout, root = _activity_root(data)
    slot, _, entries = layout.by_name["dynActs"]
    rows = stock_base.vector_slots(data, stock_base.field(data, root, slot))
    values = [side._dict_value(data, stock_base.target(data, row), record.id) for row in rows]
    page = stock_base.only([value for value in values if value is not None], record.id)
    position = stock_base.field(data, page, entries.table.by_name["value"][2].table.by_name["base64"][0])
    current = stock_base.string(data, position)
    document = b64decode(current)
    for key in record.restoration.hidden_page_tables:
        document = _without_table(document, key)
    yield FieldEdit(name, "flatbuffer-i64", (position, "utf8"), current, b64encode(document).decode())


def _window_edits(kind, name, raw, plan, window):
    _, _, data = gacha_bundle.read_bundle(raw)
    edits = [
        FieldEdit(name, "flatbuffer-i64", (offset,), unpack_from("<q", data, offset)[0], timestamp)
        for offset, timestamp in _window_changes(kind, data, plan, window)
    ]
    if kind == "activity":
        record = RECORDS.get(plan.activity_id)
        if record.mainline_stages:
            edits.extend(_chapter_edits(name, data, record))
            edits.extend(_supply_edits(name, data, record, plan, window))
        if record.restoration and record.restoration.const_data_strings:
            edits.extend(_constant_edits(name, data, record))
        if record.restoration and record.restoration.hidden_page_tables:
            edits.extend(_page_edits(name, data, record))
        if record.reopen.type == "MULTIPLAY_V3":
            edits.extend(_banner_edits(name, data, record.id))
    return edits


def _strings(record, position):
    count, = unpack_from("<I", record, position)
    position += 4
    strings = []
    for _ in range(count):
        size, = unpack_from("<I", record, position)
        start = position + 4
        strings.append(record[start:start + size].decode())
        position = (start + size + 3) & ~3
    return strings


def hub_values(member, address):
    _, _, data = gacha_bundle.read_bundle(member)
    _, data_offset, start, size = entry_hub.hub_record(data, address)
    record = data[data_offset + start:data_offset + start + size]
    keys, values = (_strings(record, offset) for offset in entry_hub.vector_offsets(record))
    mapping = dict(zip(keys, values, strict=True))
    if len(mapping) != len(keys):
        raise ResourcePatchError(f"Duplicate keys in activity hub {address}")
    return mapping


def _map_fields(name, raw, keys):
    aspects = _activity_asset_map(raw)[-1]["aspects"]
    return {(aspect, key): aspects.get(aspect, {}).get(key) for aspect, key in keys}


def _compile_map(name, raw, edits):
    parts = _activity_asset_map(raw)
    mapping = parts[-1]
    for edit in edits:
        aspect, key = edit.key
        if not isinstance(edit.value, dict) or not isinstance(edit.value.get("resPath"), str):
            raise ResourcePatchError(f"Invalid activity asset map route {aspect}/{key} in {name}")
        records = mapping["aspects"].setdefault(aspect, {})
        records[key] = edit.value

    packed = pack_activity_asset_map(name, parts)
    with ZipFile(BytesIO(packed)) as package:
        return package.read(name)


ACTIVITY_ASSET_MAP_COMPILER = BundleCompiler("1", _map_fields, _compile_map)


def _script_records(member):
    _, directory, data = gacha_bundle.read_bundle(member)
    gacha_linkage_asset.check_layout(directory, data)
    return gacha_linkage_asset.script_records(data)


def _collision(activity_id, label):
    record_warning(COLLISION_ITEM, f"{activity_id}: {label} 与当前资源不同，保留官方资源。")


def _missing(activity_id, name):
    return ResourcePatchError(f"本地复刻增量缺少依赖资源：{activity_id} {name}")


def _delta_package(delta, row):
    """The transport, member bytes and single-member flag of one stored row, once they match the record."""
    name, filename = row["name"], row["file"]
    transport = _package_file(delta.directory, delta.receipts, filename, delta.remote_files)
    try:
        with ZipFile(BytesIO(transport)) as package:
            single_member = package.namelist() == [name]
            receipt = delta.receipts[f"{delta.directory.name}/{filename}"]
            if not single_member and (
                "cdnVersion" not in receipt or not packaged_cdn_input(receipt).complete_members
                or member_names(package) != [name]
            ):
                raise ResourcePatchError(f"Expected one packaged activity member in {filename}: {name}")
            raw = package.read(name)
    except (BadZipFile, RuntimeError, OSError, ZipDataError) as error:
        raise ResourcePatchError(f"Invalid packaged activity archive: {filename}") from error
    return transport, raw, single_member


def _delta_bundle(row, destination, package):
    """The `AddBundle` for one stored row under its destination name."""
    transport, raw, single_member = package
    archive = transport if single_member and destination == row["name"] else _archive(destination, raw)
    return AddBundle(destination, BundleArchive(archive, row["memberSha256"]), BundleMetadata(**row["metadata"]))


def _stock_siblings(rows, stock_names):
    """For each row sharing a logical name with stock bundles, those bundle names in sorted order."""
    groups = {}
    for name in stock_names:
        groups.setdefault(stock_base.logical_name(name), []).append(name)
    return {row["name"]: sorted(groups[logical]) for row in rows if (logical := stock_base.logical_name(row["name"])) in groups}


def _stock_twins(activity, name, raw, siblings, entries, read_member):
    """The siblings holding the row's CAB; warns when none does and one could not be compared."""
    try:
        own = gacha_bundle.bundle_cab(raw)
    except stock_base.PARSE_ERRORS:
        own = None
    twins, unread = [], own is None
    for sibling in siblings:
        try:
            if gacha_bundle.bundle_cab(_read_member(sibling, entries[sibling], read_member)) == own:
                twins.append(sibling)
        except (*stock_base.PARSE_ERRORS, OSError, BadZipFile, ZipDataError):
            unread = True
    if unread and not twins:
        record_warning(COLLISION_ITEM, f"{activity}: {name} 未能比对 CAB，按历史资源单独发布。")
    return twins


def _edited_bundle(row, destination, raw, member_edits):
    """The `AddBundle` carrying the member after the edits, or None when no edit changed it."""
    member = raw
    for edit in member_edits:
        result = edit(destination, member)
        if result is None:
            continue
        if not isinstance(result, bytes) or not result:
            raise ResourcePatchError(f"Invalid member edit result for {destination}")
        member = result
    if member is raw:
        return None
    metadata = {key: value for key, value in row["metadata"].items() if key not in ("md5", "hash")}
    return AddBundle(destination, member, BundleMetadata(**metadata))


def _renamed_dependencies(rows, addresses, index):
    """Current names of the stock bundles the stored rows name but a later base has repacked under a new hash."""
    stored = {dep for row in rows for dep in (*row["route"]["direct"], *row["route"]["closure"])}
    stored.update(row["bundle"] for row in addresses)
    missing = stored - set(index.names) - {row["name"] for row in rows}
    siblings = _stock_siblings([{"name": name} for name in missing], index.names)
    renamed = {name: found[0] for name, found in siblings.items() if len(found) == 1}
    for name in missing & ANONYMOUS_DEPENDENCIES.keys():
        renamed[name] = getattr(index, ANONYMOUS_DEPENDENCIES[name])()
    return renamed


def delta_operations(delta, entries, raw_index, stock, names, members, read_member, member_edits=()):
    """The stored additions as operations on the current base, and the receipt digests they read."""
    activity, data = delta.activity, delta.data
    try:
        index = read_resource_index(raw_index)
    except ResourceIndexError as error:
        raise ResourcePatchError(f"Invalid resource index for activity {activity}") from error
    rows = {}
    for row in data["bundles"]:
        name, md5 = row["name"], row["metadata"].get("md5")
        if name not in entries and name not in index.bundles:
            rows[name] = row
        elif md5 is None or entries.get(name, {}).get("md5") != md5:
            _collision(activity, name)
    # The client treats a stock bundle and its unsuffixed historical name as the same download.
    siblings = _stock_siblings(rows.values(), index.bundles)
    packages, destinations = {}, _renamed_dependencies(data["bundles"], data["addresses"], stock)
    for name, row in rows.items():
        destinations[name] = name
        if name in siblings:
            packages[name] = _delta_package(delta, row)
            if twins := _stock_twins(activity, name, packages[name][1], siblings[name], entries, read_member):
                record_warning(COLLISION_ITEM, f"{activity}: {name} 与当前资源 {twins[0]} 的 CAB 相同，客户端无法同时加载，保留官方资源，它新增的资源地址可能缺图。")
                destinations[name] = twins[0]
            else:
                destinations[name] = f"local/history/{activity}/{name}"
    routes = {}
    for name, row in rows.items():
        if destinations[name] in index.bundles:
            continue
        destination, route = destinations[name], row["route"]
        routes[destination] = BundleRoute(
            destination, route["cacheable"], None,
            tuple(destinations.get(dep, dep) for dep in route["direct"]),
            tuple(destinations.get(dep, dep) for dep in route["closure"]),
        )
    known_bundles = index.bundles.keys() | routes.keys()
    for route in routes.values():
        if missing := next((item for item in (*route.direct, *route.closure) if item not in known_bundles), None):
            raise _missing(activity, missing)
    groups = _added_components(index.bundles, routes)
    operations = [BundleIndexEdit(name, None, replace(route, scc=groups.get(name))) for name, route in routes.items()]
    addresses = {}
    for row in data["addresses"]:
        bundle = row["bundle"]
        route = AssetRoute(row["address"], destinations.get(bundle, bundle), row["asset"], row["path"])
        if (current := index.addresses.get(route.address)) is None:
            if route.bundle not in known_bundles:
                raise _missing(activity, route.bundle)
            addresses[route.address] = route
        elif current != route:
            _collision(activity, route.address)
    operations.extend(AddressEdit(address, None, route) for address, route in addresses.items())
    inputs = {f"{delta.directory.name}/delta.json": delta.receipts[f"{delta.directory.name}/delta.json"]["sha256"]}
    for name, row in rows.items():
        if destinations[name] not in index.bundles:
            package = packages.get(name) or _delta_package(delta, row)
            operations.append(
                _edited_bundle(row, destinations[name], package[1], member_edits)
                or _delta_bundle(row, destinations[name], package)
            )
        path = f"{delta.directory.name}/{row['file']}"
        inputs[path] = delta.receipts[path].get("sha256", row["memberSha256"])
    known = index.addresses.keys() | addresses.keys()
    hub_rows = [
        (kind, address, activity, data["hubs"][key])
        for key, kind, address in (("homeentry", "hub", entry_hub.HUB_ADDRESS), ("theme", "theme", THEME_HUB_ADDRESS))
        if key in data["hubs"]
    ]
    hub_rows.extend(
        (row["hub"], f"dyn/{row['hub']}.asset", row["key"], row["value"]) for row in _sprite_hubs(data)
    )
    for kind, address, key, value in hub_rows:
        current = hub_values(members[names[kind]], address)
        if key not in current:
            if value not in known:
                raise _missing(activity, value)
            operations.append(FieldEdit(names[kind], "entry-hub", (address, key), None, value))
        elif current[key].lower() != value:
            _collision(activity, f"{address} {key}")
    if data["monoScripts"]:
        scripts = names["scripts"]
        current = _script_records(members[scripts])
        for row in data["monoScripts"]:
            if row["pathId"] not in current:
                operations.append(FieldEdit(scripts, "mono-script", (row["pathId"],), None, row["record"]))
            elif current[row["pathId"]].hex() != row["record"]:
                _collision(activity, f"MonoScript {row['pathId']}")
    config = names["config"]
    current = _activity_asset_map(members[config])[-1]["aspects"]
    for row in data["assetMap"]:
        aspect, key, value = row["aspect"], row["key"], row["value"]
        if key not in current.get(aspect, {}):
            if value["resPath"].lower() not in known:
                raise _missing(activity, value["resPath"])
            operations.append(FieldEdit(config, ACTIVITY_ASSET_MAP, (aspect, key), None, value))
        elif current[aspect][key] != value:
            _collision(activity, f"{aspect}/{key}")
    return operations, tuple(digest for _, digest in sorted(inputs.items()))


def build_history_patch(
    window, manifest_bytes, raw_index, read_member, *, template_root=SIDE_STORY_RESOURCES, remote_files=None,
    member_edits=(), defer_windows=(),
):
    """Build one current or packaged historical activity declaration from verified stock members."""
    activity = window.activity_id
    if build_reopen_window(window.battle_end, activity) != window:
        raise ResourcePatchError(f"Invalid reward window for activity {activity}")
    manifest, entries, index = _stock_layout(manifest_bytes, raw_index)
    delta = _load_delta(activity, template_root, remote_files)
    names = _shared_bundles(index, delta, activity)
    members = {name: _read_member(name, entries[name], read_member) for name in names.values()}
    plan = side._windows(activity)
    operations, inputs = [], ()
    try:
        if _base_record(activity) and not hub_has_entry(members[names["hub"]], activity):
            raise ResourcePatchError(ENTRY_MISSING.format(activity))
        for kind in WINDOW_TABLES:
            if names[kind] not in defer_windows:
                operations.extend(_window_edits(kind, names[kind], members[names[kind]], plan, window))
            startup_progress.tick()
        operations.extend(reopened_medal_edits(names["medal"], members[names["medal"]], window))
        if delta is not None:
            added, inputs = delta_operations(
                delta, entries, raw_index, index, names, members, read_member, member_edits,
            )
            operations.extend(added)
    except ResourcePatchError:
        raise
    except stock_base.PARSE_ERRORS as error:
        raise ResourcePatchError(f"Cannot derive valid resource edits for activity {activity}: {error}") from error
    return Patch(f"activity-reopen:{activity}", tuple(operations), inputs=inputs, parameters=asdict(window))
