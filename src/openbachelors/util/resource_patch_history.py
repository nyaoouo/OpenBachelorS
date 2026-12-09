from dataclasses import asdict, dataclass, fields, replace
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
from struct import pack, pack_into, unpack_from
from zipfile import BadZipFile, ZipFile
from zlib import error as ZipDataError

from . import gacha_bundle, gacha_linkage_asset, opening_crisis_entry_hub as entry_hub
from . import opening_side_story_assets as side, startup_progress, stock_base
from .helper import get_asset_filename, is_valid_res_version
from .opening_side_story_frozen import SNAPSHOT_FILE
from .opening_side_story_history import CRYSTAL_ACTIVITY, _activity_asset_map
from .opening_side_story_reopen import ACTIVITY_ID, ReopenWindow, build_reopen_window
from .resource_inputs import member_names
from .resource_patch import (
    AddBundle, AddressEdit, BundleArchive, BundleCompiler, BundleIndexEdit, BundleMetadata, FieldEdit, Patch,
    ResourcePatchError, _archive, _load_manifest, _read_member,
)
from .resource_patch_index import ResourceIndexError, read_resource_index
from .resource_runtime_sources import packaged_cdn_input
from .runtime_assets import MANIFEST_NAME, SIDE_STORY_RESOURCES


WINDOW_TABLES = ("activity", "zone", "stage")
THEME_HUB_ADDRESS = "dyn/arts/ui/stage/hometheme/theme_hub.asset"
ACTIVITY_ASSET_MAP = "activity-asset-map"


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


def _package_file(directory, receipts, filename, remote_files=None):
    key = f"{directory.name}/{filename}"
    try:
        receipt = receipts[key]
        path = (remote_files or {}).get(key, directory / filename)
        payload = path.read_bytes()
        if len(payload) == receipt["bytes"] and sha256(payload).hexdigest() == receipt["sha256"]:
            return payload
    except (OSError, KeyError) as error:
        raise ResourcePatchError(f"Missing packaged activity resource or receipt: {key}") from error
    try:
        if _matches_cdn_member(receipt, payload):
            return payload
    except (BadZipFile, KeyError, RuntimeError, ValueError, ZipDataError) as error:
        raise ResourcePatchError(f"Invalid packaged activity archive or member identity: {key}") from error
    raise ResourcePatchError(f"Packaged activity resource checksum mismatch: {key}")


@dataclass(frozen=True)
class _Template:
    directory: Path
    receipts: dict
    window: ReopenWindow
    manifest: dict
    entries: dict
    filenames: frozenset[str]
    remote_files: dict

    def member(self, name):
        entry = self.entries[name]
        filename = get_asset_filename(name)
        if filename not in self.filenames or entry.get("pid"):
            raise ResourcePatchError(f"Activity template does not contain standalone member {name}")
        transport = _package_file(self.directory, self.receipts, filename, self.remote_files)
        try:
            with ZipFile(BytesIO(transport)) as package:
                single_member = package.namelist() == [name]
                receipt = self.receipts[f"{self.directory.name}/{filename}"]
                if not single_member and (
                    "cdnVersion" not in receipt or not packaged_cdn_input(receipt).complete_members
                    or member_names(package) != [name]
                ):
                    raise ResourcePatchError(f"Expected one packaged activity member in {filename}: {name}")
                raw = package.read(name)
        except (BadZipFile, RuntimeError, OSError) as error:
            raise ResourcePatchError(f"Invalid packaged activity archive: {filename}") from error
        if len(transport) != entry["totalSize"] or not stock_base.matches_entry(raw, entry):
            raise ResourcePatchError(f"Packaged activity member does not match its manifest: {name}")
        return raw, transport if single_member else _archive(name, raw)

    def input_digests(self):
        return tuple(self.receipts[f"{self.directory.name}/{name}"]["sha256"] for name in sorted({
            *self.filenames, MANIFEST_NAME, SNAPSHOT_FILE,
        }))


def _load_template(activity_id, manifest_bytes, base_version, root, remote_files=None):
    if activity_id == ACTIVITY_ID:
        return None
    try:
        catalog = json.loads((root / "catalog.json").read_bytes())
        baseline, activity = catalog["baseline"], catalog["activities"][activity_id]
        if (
            catalog["schema"] != 1 or baseline["resVersion"] != base_version or activity["sourceVersion"] != base_version
            or baseline["manifestSha256"] != sha256(manifest_bytes).hexdigest()
        ):
            raise ResourcePatchError(f"Activity {activity_id} requires its pinned stock resource baseline")
        receipts = {row["path"]: row for row in catalog["files"]}
        version = activity["version"]
        if len(receipts) != len(catalog["files"]) or not version or not is_valid_res_version(version):
            raise ResourcePatchError(f"Invalid packaged resource catalog for activity {activity_id}")
        directory = root / version
        marker = json.loads(_package_file(directory, receipts, SNAPSHOT_FILE))
        manifest = _package_file(directory, receipts, MANIFEST_NAME)
        detail = marker["window"]
        if (
            marker["sourceVersion"] != base_version or detail["activityId"] != activity_id
            or detail["identity"][:16] != version.rsplit("-", 1)[-1]
            or marker["manifestSha256"] != sha256(manifest).hexdigest()
        ):
            raise ResourcePatchError(f"Packaged activity snapshot does not match its catalog: {activity_id}")
        template_manifest = json.loads(manifest)
        entries = stock_base.Manifest(template_manifest)
        if stock_base.manifest_problem(template_manifest, version) or entries.duplicates:
            raise ResourcePatchError(f"Invalid packaged manifest for activity {activity_id}")
        filenames = frozenset(marker["files"])
        if len(filenames) != len(marker["files"]):
            raise ResourcePatchError(f"Duplicate packaged resource filenames for activity {activity_id}")
        window = build_reopen_window(detail["battleEndTime"], activity_id)
        if window.reward_end != detail["rewardEndTime"]:
            raise ResourcePatchError(f"Invalid packaged reward window for activity {activity_id}")
    except ResourcePatchError:
        raise
    except (OSError, KeyError, TypeError, ValueError) as error:
        raise ResourcePatchError(f"Cannot load the packaged resource template for activity {activity_id}") from error
    return _Template(directory, receipts, window, template_manifest, entries.entries, filenames, remote_files or {})


def _shared_bundles(index, entries, template):
    names = {kind: index.locate(kind) for kind in WINDOW_TABLES}
    if template is not None:
        names.update(
            hub=index.locate("hub"), theme=index.by_logical("arts/ui/stage/hometheme/theme_hub.ab"),
            config=index.by_logical("config/common.ab"),
        )
        scripts = index.scripts_name()
        if entries[scripts] != template.entries.get(scripts):
            names["scripts"] = scripts
    return names


def history_patch_members(window, manifest_bytes, raw_index, *, template_root=SIDE_STORY_RESOURCES):
    """Declare which stock members must be verified before compiling one activity patch."""
    manifest, entries, index = _stock_layout(manifest_bytes, raw_index)
    template = _load_template(window.activity_id, manifest_bytes, manifest["versionId"], template_root)
    return tuple(_shared_bundles(index, entries, template).values())


def history_remote_inputs(window, *, template_root=SIDE_STORY_RESOURCES):
    if window.activity_id == ACTIVITY_ID:
        return {}
    catalog = json.loads((template_root / "catalog.json").read_bytes())
    version = catalog["activities"][window.activity_id]["version"]
    return {
        row["path"]: packaged_cdn_input(row)
        for row in catalog["files"]
        if row["path"].startswith(f"{version}/") and "cdnVersion" in row
    }


def _template_changes(manifest, base, template, shared):
    old_index = manifest["manifestName"]
    new_index = template.manifest["manifestName"]
    indexed_base = base.keys() - {old_index}
    indexed_template = template.entries.keys() - {new_index}
    common = indexed_base & indexed_template
    changes = {name for name in common if base[name] != template.entries[name]}
    additions = indexed_template - indexed_base
    if (
        indexed_base - common or changes != set(shared) or old_index == new_index
        or template.filenames != {get_asset_filename(name) for name in additions | changes | {new_index}}
        or template.manifest["packInfos"] != manifest["packInfos"]
        or template.manifest["manifestVersion"] != manifest["manifestVersion"]
    ):
        raise ResourcePatchError(f"Unexpected manifest delta for packaged activity {template.window.activity_id}")
    for name in changes:
        before, after = base[name], template.entries[name]
        permitted = {"abSize", "totalSize", "hash", "md5", "pid"}
        if any(before.get(key) != after.get(key) for key in (before.keys() | after.keys()) - permitted):
            raise ResourcePatchError(f"Unsupported template metadata change for shared resource {name}")
    return sorted(additions)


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


def _index_additions(raw_index, template, additions):
    index_name = template.manifest["manifestName"]
    template_raw, _ = template.member(index_name)
    try:
        original = read_resource_index(raw_index)
        restored = read_resource_index(template_raw)
    except ResourceIndexError as error:
        raise ResourcePatchError(f"Invalid resource index for activity {template.window.activity_id}") from error
    if (
        set(additions) != restored.bundles.keys() - original.bundles.keys()
        or any(restored.bundles.get(name) != route for name, route in original.bundles.items())
        or any(restored.addresses.get(key) != address for key, address in original.addresses.items())
    ):
        raise ResourcePatchError(f"Packaged activity index does not preserve its stock routes: {template.window.activity_id}")
    components = {restored.bundles[name].scc for name in additions}
    if len(components) != len(additions) or components & {route.scc for route in original.bundles.values()}:
        raise ResourcePatchError(f"Unsupported packaged activity component groups: {template.window.activity_id}")
    added = {name: restored.bundles[name] for name in additions}
    # The old template numbered all additions separately, including a mutual legacy scene dependency.
    groups = _added_components(original.bundles, added)
    operations = [BundleIndexEdit(name, None, replace(route, scc=groups.get(name))) for name, route in added.items()]
    operations.extend(AddressEdit(key, None, restored.addresses[key]) for key in sorted(restored.addresses.keys() - original.addresses.keys()))
    return restored, operations


def _window_changes(kind, data, plan, window, hidden):
    changes = side._window_updates(kind, data, plan, window)
    if hidden is not None:
        close_window = ReopenWindow(hidden.start, hidden.start, hidden.activity_id)
        changes.extend(side._window_updates(kind, data, hidden, close_window))
    offsets = sorted(offset for offset, _ in changes)
    if any(right - left < 8 for left, right in zip(offsets, offsets[1:])):
        raise ResourcePatchError(f"Overlapping field edits in {kind} for activity {plan.activity_id}")
    return changes


def _window_edits(kind, name, raw, plan, window, hidden, template):
    header, directory, data = gacha_bundle.read_bundle(raw)
    changes = _window_changes(kind, data, plan, window, hidden)
    if template is not None:
        reference = changes if window == template.window else _window_changes(kind, data, plan, template.window, hidden)
        expected = bytearray(data)
        for offset, value in reference:
            pack_into("<q", expected, offset, value)
        template_header, template_directory, template_data = gacha_bundle.read_bundle(template.member(name)[0])
        if (header, directory, expected) != (template_header, template_directory, template_data):
            raise ResourcePatchError(f"Unexpected shared activity table payload delta: {name}")
    return [
        FieldEdit(name, "flatbuffer-i64", (offset,), unpack_from("<q", data, offset)[0], timestamp)
        for offset, timestamp in changes
    ]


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


def _hub_values(member, address):
    _, _, data = gacha_bundle.read_bundle(member)
    _, data_offset, start, size = entry_hub.hub_record(data, address)
    record = data[data_offset + start:data_offset + start + size]
    keys, values = (_strings(record, offset) for offset in entry_hub.vector_offsets(record))
    mapping = dict(zip(keys, values, strict=True))
    if len(mapping) != len(keys):
        raise ResourcePatchError(f"Duplicate keys in activity hub {address}")
    return mapping


def _hub_edit(name, raw, restored, address, key, value, index):
    before = _hub_values(raw, address)
    after = _hub_values(restored, address)
    if key in before or after != {**before, key: value} or value not in index.addresses:
        raise ResourcePatchError(f"Unexpected activity hub delta for {key} in {name}")
    return FieldEdit(name, "entry-hub", (address, key), None, value)


def _script_edits(name, raw, restored):
    def records(member):
        _, directory, data = gacha_bundle.read_bundle(member)
        gacha_linkage_asset.check_layout(directory, data)
        return gacha_linkage_asset.script_records(data)

    before, after = records(raw), records(restored)
    if any(after.get(path_id) != value for path_id, value in before.items()):
        raise ResourcePatchError(f"Packaged activity changes an existing shared MonoScript in {name}")
    return [FieldEdit(name, "mono-script", (key,), None, after[key].hex()) for key in sorted(after.keys() - before.keys())]


def _map_fields(name, raw, keys):
    aspects = _activity_asset_map(raw)[-1]["aspects"]
    return {(aspect, key): aspects.get(aspect, {}).get(key) for aspect, key in keys}


def _compile_map(name, raw, edits):
    header, directory, data, row, data_offset, asset_name, mapping = _activity_asset_map(raw)
    for edit in edits:
        aspect, key = edit.key
        if not isinstance(edit.value, dict) or not isinstance(edit.value.get("resPath"), str):
            raise ResourcePatchError(f"Invalid activity asset map route {aspect}/{key} in {name}")
        records = mapping["aspects"].setdefault(aspect, {})
        records[key] = edit.value

    payload = json.dumps(mapping, ensure_ascii=False, separators=(",", ":")).encode()
    record = asset_name + pack("<I", len(payload)) + payload + bytes(-len(payload) % 4)
    nodes, _, cab_size = unpack_from(">IQQ", directory)
    cab = data[:cab_size] + bytes(-cab_size % 8)
    offset = len(cab) - data_offset
    cab.extend(record)
    pack_into("<QI", cab, row + 8, offset, len(record))
    pack_into(">Q", cab, 24, len(cab))
    directory = bytearray(directory)
    pack_into(">Q", directory, 12, len(cab))
    if nodes == 2:
        pack_into(">Q", directory, directory.index(0, 24) + 1, len(cab))
    packed = gacha_bundle.pack_asset(name, header, directory, cab + data[cab_size:], stable=True)
    with ZipFile(BytesIO(packed)) as package:
        return package.read(name)


ACTIVITY_ASSET_MAP_COMPILER = BundleCompiler("1", _map_fields, _compile_map)


def _map_edits(name, raw, restored, activity, index):
    before = _activity_asset_map(raw)[-1].copy()
    after = _activity_asset_map(restored)[-1].copy()
    previous, current = before.pop("aspects"), after.pop("aspects")
    if before != after:
        raise ResourcePatchError(f"Unexpected activity asset map header change in {name}")
    for aspect, items in previous.items():
        updated = current.get(aspect, {})
        if not items.keys() <= updated.keys() or any(updated[key] != item for key, item in items.items()):
            raise ResourcePatchError(f"Unexpected changes to existing activity asset map records: {name}/{aspect}")
    changes = []
    for aspect, items in current.items():
        for key in sorted(items.keys() - previous.get(aspect, {}).keys()):
            item = items[key]
            if item["activity"] != activity or item["resPath"].lower() not in index.addresses:
                raise ResourcePatchError(f"Invalid packaged asset map route {aspect}/{key} for {activity}")
            changes.append(FieldEdit(name, ACTIVITY_ASSET_MAP, (aspect, key), None, item))
    required = {"ZONE_MAP", "TEMPLATE_SHOP"}
    if activity != CRYSTAL_ACTIVITY:
        required.add("TEMPLATE_MISSION")
    if not required <= {edit.key[0] for edit in changes}:
        raise ResourcePatchError(f"Packaged activity asset map is missing required routes for {activity}")
    return changes


def _add_bundle(template, name):
    raw, transport = template.member(name)
    entry = template.entries[name]
    metadata_fields = {field.name for field in fields(BundleMetadata)}
    if entry.keys() - metadata_fields - {"name", "cid", "abSize", "totalSize"}:
        raise ResourcePatchError(f"Unsupported packaged activity bundle metadata in {name}")
    metadata = BundleMetadata(**{key: entry[key] for key in metadata_fields & entry.keys()})
    return AddBundle(name, BundleArchive(transport, sha256(raw).hexdigest()), metadata)


def _historical_edits(activity, raw_index, manifest, entries, template, names, members):
    additions = _template_changes(manifest, entries, template, names.values())
    restored_index, operations = _index_additions(raw_index, template, additions)
    operations.extend(_add_bundle(template, name) for name in additions)
    for kind, address, path in (
        ("hub", entry_hub.HUB_ADDRESS, f"arts/ui/stage/[uc]homeentry/{activity}"),
        ("theme", THEME_HUB_ADDRESS, f"arts/ui/stage/hometheme/{activity}"),
    ):
        name = names[kind]
        operations.append(_hub_edit(name, members[name], template.member(name)[0], address, activity, path, restored_index))
    if scripts := names.get("scripts"):
        operations.extend(_script_edits(scripts, members[scripts], template.member(scripts)[0]))
    config = names["config"]
    operations.extend(_map_edits(config, members[config], template.member(config)[0], activity, restored_index))
    return operations


def build_history_patch(window, manifest_bytes, raw_index, read_member, *, template_root=SIDE_STORY_RESOURCES, remote_files=None):
    """Build one current or packaged historical activity declaration from verified stock members."""
    activity = window.activity_id
    if build_reopen_window(window.battle_end, activity) != window:
        raise ResourcePatchError(f"Invalid reward window for activity {activity}")
    manifest, entries, index = _stock_layout(manifest_bytes, raw_index)
    template = _load_template(activity, manifest_bytes, manifest["versionId"], template_root, remote_files)
    names = _shared_bundles(index, entries, template)
    members = {name: _read_member(name, entries[name], read_member) for name in names.values()}
    plan = side._windows(activity)
    hidden = side._windows() if template is not None else None
    operations = []
    try:
        for kind in WINDOW_TABLES:
            operations.extend(_window_edits(kind, names[kind], members[names[kind]], plan, window, hidden, template))
            startup_progress.tick()
        if template is not None:
            operations.extend(_historical_edits(activity, raw_index, manifest, entries, template, names, members))
    except ResourcePatchError:
        raise
    except stock_base.PARSE_ERRORS as error:
        raise ResourcePatchError(f"Cannot derive valid resource edits for activity {activity}: {error}") from error
    return Patch(
        f"activity-reopen:{activity}", tuple(operations),
        inputs=template.input_digests() if template is not None else (), parameters=asdict(window),
    )
