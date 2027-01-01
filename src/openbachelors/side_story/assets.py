import io
import json
from dataclasses import asdict, dataclass
from hashlib import sha256
from pathlib import Path
from struct import iter_unpack, pack, pack_into, unpack_from
from threading import Lock
from zipfile import BadZipFile, ZipFile

from ..const.filepath import ACTIVITY_TABLE, STAGE_TABLE, ZONE_TABLE
from ..resource import gacha_bundle, entry_hub, runtime_assets, stock_base as stock
from ..gacha import schedule
from ..crisis_v2 import assets as crisis_v2_assets
from ..util.const_json_loader import ConstJson, const_json_loader
from ..util.helper import get_asset_filename
from .local_reopen import local_reopen_record
from .records import RECORDS
from .reopen import ACTIVITY_ID, json_field, mainline_event_stages, side_story_basic, stage_ends_with_event
from .history import HistoricalAssets


_MARKER = "side-story.json"
_publication_lock = Lock()
_published = None
_unavailable = None


@dataclass(frozen=True)
class _Windows:
    activity_id: str
    start: int
    battle_end: int
    reward_end: int
    shop_id: str | None
    mission_start: int | None
    mission_ids: tuple[str, ...]
    theme_id: str | None
    theme_start: int | None
    theme_end: int | None
    token_id: str | None
    sync_points: tuple[int, ...]
    zones: dict[str, tuple[int, int]]
    stages: dict[str, tuple[int, int]]
    # windows the event keeps in its own rows of the activity table
    parts: dict[str, tuple[int, int]]
    # windows of a bonus inside such a row, which the reopening keeps open to its end
    bonuses: dict[str, tuple[int, int]]
    check_in: tuple[str, int, int, int] | None = None


def level_addresses(activity_id):
    """Reruns use the original stage ids, so resolve ownership through the current zones."""
    record = RECORDS.get(activity_id)
    aliases = record.restoration.level_aliases if record and record.restoration else None

    def address(level):
        resolved = aliases.get(level, level) if aliases else level
        return "gamedata/levels/" + resolved.lower()

    if record is not None and record.level_tables:
        config = const_json_loader[ACTIVITY_TABLE]["activity"][record.reopen.type][activity_id]
        for table in record.level_tables:
            rows = json_field(config, table)
            if not rows:
                raise stock.StockError(f"活动 {activity_id} 缺少关卡表 {table}。")
            for key, row in rows:
                level = json_field(row, "levelId")
                if not level:
                    raise stock.StockError(f"活动 {activity_id} 的关卡 {key} 缺少资源路径。")
                yield address(level)
        return
    zones = {zone for zone, owner in const_json_loader[ACTIVITY_TABLE]["zoneToActivity"] if owner == activity_id}
    jumps = mainline_event_stages(activity_id)
    for key, row in const_json_loader[STAGE_TABLE]["stages"]:
        if (row["zoneId"] in zones or key in jumps) and row["levelId"]:
            yield address(row["levelId"])


def _windows(activity_id):
    activity = const_json_loader[ACTIVITY_TABLE]
    basic = side_story_basic(activity_id)
    if basic is None:
        raise stock.StockError(f"当前活动表缺少 {activity_id}。")
    missions = [row for _, row in activity["missionGroup"] if row["id"] == activity_id]
    themes = [row for _, row in activity["actThemes"] if row["type"] == "ACTIVITY" and row["funcId"] == activity_id]
    has_missions = any(row["missionGroup"] == activity_id for _, row in activity["missionData"])
    mission = stock.only(missions, "活动任务组") if missions or has_missions else None
    theme = stock.only(themes, "活动入口主题") if themes else None
    battle_end, reward_end = basic["endTime"], basic["rewardEndTime"]
    if (mission is not None and mission["endTs"] != reward_end) or (
        theme is not None and theme["endTs"] > battle_end and theme["endTs"] != reward_end
    ):
        raise stock.StockError("活动入口或任务组窗口与活动基础窗口不一致。")
    stage_table = const_json_loader[STAGE_TABLE]
    zone_table = const_json_loader[ZONE_TABLE]
    collection = RECORDS.get(activity_id).collection
    owners = set(collection["editions"].copy()) if collection else {activity_id}
    zone_ids = {zone for zone, owner in activity["zoneToActivity"] if owner in owners}

    def shared_ends(ids, rows):
        return {
            key: (rows[key]["startTs"], battle_end)
            for key in sorted(ids)
            if key in rows and rows[key] is not None and rows[key]["endTs"] == battle_end
        }

    parts, bonuses = {}, {}
    for _, section in json_field(json_field(activity["activity"], basic["type"]), activity_id) or ():
        if isinstance(section, ConstJson) and section.is_dict:
            rows = {key: row for key, row in section if json_field(row, "endTs") is not None}
            parts.update(shared_ends(rows, rows))
            for key, row in section:
                for _, value in row if isinstance(row, ConstJson) and row.is_dict else ():
                    if json_field(value, "endTs") is not None:
                        bonuses[key] = value["startTs"], value["endTs"]
    # A zone may outlast its event. Match its actual end in the client table.
    zone_rows = zone_table["zoneValidInfo"]
    zones = {
        key: (row["startTs"], row["endTs"]) for key in sorted(zone_ids)
        if key in zone_rows and (row := zone_rows[key]) is not None and row["endTs"] >= battle_end
    }
    # A collection can own a normal stage whose validity follows the latest edition.
    valid = stage_table["stageValidInfo"]
    jumps = mainline_event_stages(activity_id)
    stages = {
        key: (valid[key]["startTs"], valid[key]["endTs"])
        for key, row in stage_table["stages"]
        if (row["zoneId"] in zone_ids or key in jumps) and row["stageType"] == "ACTIVITY" and key in valid and valid[key] is not None
        and (stage_ends_with_event(valid[key]["endTs"], battle_end) or collection and valid[key]["endTs"] >= battle_end)
    }
    if RECORDS.get(activity_id).level_tables:
        if not parts:
            raise stock.StockError("活动缺少可延长窗口的独立关卡。")
    elif jumps and not set(jumps).issubset(stages):
        raise stock.StockError("活动缺少挂接主线章节的关卡。")
    elif basic["hasStage"] and not jumps and (not zones or not stages):
        raise stock.StockError("活动缺少可延长窗口的区域或关卡。")
    check_in = None
    if linked := RECORDS.get(activity_id).check_in:
        row = activity["basicInfo"][linked]
        check_in = linked, row["startTime"], row["endTime"], row["rewardEndTime"]
    points = activity["syncPoints"]
    sync_points = tuple(value for _, value in points[activity_id]) if activity_id in points else ()
    return _Windows(
        activity_id, basic["startTime"], battle_end, reward_end, basic["templateShopId"],
        mission["startTs"] if mission else None, tuple(value for _, value in mission["missionIds"]) if mission else (),
        theme["id"] if theme else None, theme["startTs"] if theme else None,
        theme["endTs"] if theme else None, theme["itemId"] if theme else None,
        sync_points, zones, stages, parts, bonuses, check_in,
    )


def _references(data, keys):
    targets = set()
    for key in keys:
        raw = key.encode()
        marker = pack("<I", len(raw)) + raw + b"\0"
        pos = data.find(marker)
        while pos >= 0:
            targets.add(pos)
            pos = data.find(marker, pos + 1)
    return stock.references(data, targets)


def _vector(data, slot, length, item_size):
    if slot is not None and 0 <= slot <= len(data) - 4:
        target = stock.target(data, slot)
        if target + 4 + length * item_size <= len(data) and stock.uint(data, target) == length:
            return range(target + 4, target + 4 + length * item_size, item_size)
    return ()


def _text_at(data, slot, text):
    if slot is None or not 0 <= slot <= len(data) - 4:
        return False
    target = stock.target(data, slot)
    encoded = text.encode()
    return data[target:target + 5 + len(encoded)] == pack("<I", len(encoded)) + encoded + b"\0"


def _has_strings(data, table, slots, expected):
    for offset in slots:
        elements = _vector(data, table + offset, len(expected), 4)
        if elements and all(_text_at(data, item, text) for item, text in zip(elements, expected)):
            return True
    return False


def _slots(data, table):
    """Field offsets of a FlatBuffer table; () where no table can start."""
    vtable = table - unpack_from("<i", data, table)[0]
    if not 0 <= vtable <= len(data) - 4:
        return ()
    size = unpack_from("<H", data, vtable)[0]
    if size < 4 or size % 2 or size > 200 or vtable + size > len(data):
        return ()
    return [offset for (offset,) in iter_unpack("<H", data[vtable + 4:vtable + size]) if offset]


def _keyed_tables(data, refs, key):
    """Tables that hold the string `key`, and those a dictionary keeps under it, whose own search can miss them."""
    tables = stock.string_tables(data, refs, key)
    for entry in tuple(tables):
        value = _dict_value(data, entry, key)
        if value is not None:
            tables[value] = _slots(data, value)
    return tables


def _activity_row(data, refs, key, times, *, strings=(), mission_ids=(), part=False):
    rows = []
    for table, slots in _keyed_tables(data, refs, key).items():
        # A part's id also occurs as a prerequisite in other parts with the same dates.
        if part and (not slots or not _text_at(data, table + slots[0], key)):
            continue
        if not all(stock.string_slots(data, table, slots, text) for text in strings):
            continue
        if mission_ids and not _has_strings(data, table, slots, mission_ids):
            continue
        # Pages without a claim period have two fields with the same end time.
        fields = {value: stock.int64_slots(data, table, slots, value) for value in times}
        if all(len(offsets) == times.count(value) for value, offsets in fields.items()):
            rows.append(tuple(fields[value].pop() for value in times))
    return stock.only(rows, f"{key} 的活动窗口")


def _bonus_end(data, refs, key, start, end):
    ends = set()
    for table, slots in _keyed_tables(data, refs, key).items():
        for offset in slots:
            child = stock.target(data, table + offset) if table + offset <= len(data) - 4 else len(data)
            if child <= len(data) - 4 and (inner := _slots(data, child)):
                found = stock.int64_slots(data, child, inner, end)
                if len(found) == len(stock.int64_slots(data, child, inner, start)) == 1:
                    ends.update(found)
    return stock.only(sorted(ends), f"{key} 的限时奖励窗口")


def _dict_value(data, table, key):
    key_slot = stock.field(data, table, 0)
    if _text_at(data, key_slot, key):
        value = stock.field(data, table, 1)
        if value is not None and 0 <= value <= len(data) - 4:
            return stock.target(data, value)


def _sync_end(data, refs, key, values, battle_end):
    matches = []
    for table in stock.string_tables(data, refs, key):
        vector = _dict_value(data, table, key)
        if vector is None or vector + 4 + len(values) * 8 > len(data) or stock.uint(data, vector) != len(values):
            continue
        offsets = range(vector + 4, vector + 4 + len(values) * 8, 8)
        if tuple(unpack_from("<q", data, offset)[0] for offset in offsets) == values:
            matches.append(offsets[values.index(battle_end)])
    return stock.only(matches, f"{key} 的活动同步时点")


def _valid_until(data, refs, key, start, end):
    matches = []
    for table in stock.string_tables(data, refs, key):
        value = _dict_value(data, table, key)
        if value is None or value > len(data) - 4:
            continue
        vtable = value - unpack_from("<i", data, value)[0]
        if not 0 <= vtable <= len(data) - 8 or unpack_from("<H", data, vtable)[0] != 8:
            continue
        first, last = (stock.field(data, value, slot) for slot in (0, 1))
        if first is None or last is None or max(first, last) + 8 > len(data):
            continue
        if unpack_from("<q", data, first)[0] == start and unpack_from("<q", data, last)[0] == end:
            matches.append(last)
    return stock.only(matches, f"{key} 的关卡或区域窗口")


def _activity_updates(data, plan, window):
    activity_id = plan.activity_id
    refs = _references(data, tuple(key for key in (activity_id, plan.theme_id, plan.shop_id, *plan.parts, *plan.bonuses) if key))
    _, end, reward = _activity_row(
        data, refs, plan.shop_id or activity_id, (plan.start, plan.battle_end, plan.reward_end),
        strings=(activity_id,) if plan.shop_id else (),
    )
    changes = [(end, window.battle_end), (reward, window.reward_end)]
    if plan.check_in:
        key, *times = plan.check_in
        _, until, claim_end = _activity_row(data, _references(data, (key,)), key, times)
        changes.extend(((until, window.battle_end), (claim_end, window.battle_end)))
    if plan.theme_id is not None:
        _, theme_end = _activity_row(
            data, refs, plan.theme_id, (plan.theme_start, plan.theme_end),
            strings=(activity_id, plan.token_id) if plan.token_id else (activity_id,),
        )
        entry_end = window.battle_end if plan.theme_end <= plan.battle_end else window.reward_end
        changes.append((theme_end, entry_end))
    if plan.mission_start is not None:
        _, mission_end = _activity_row(data, refs, activity_id, (plan.mission_start, plan.reward_end), mission_ids=plan.mission_ids)
        changes.append((mission_end, window.reward_end))
    if plan.battle_end in plan.sync_points:
        changes.append((_sync_end(data, refs, activity_id, plan.sync_points, plan.battle_end), window.battle_end))
    for key, (start, part_end) in plan.parts.items():
        _, slot = _activity_row(data, refs, key, (start, part_end), part=True)
        changes.append((slot, max(start, window.battle_end)))
    for key, (start, bonus_end) in plan.bonuses.items():
        changes.append((_bonus_end(data, refs, key, start, bonus_end), window.battle_end))
    return changes


def _rewrite(kind, name, bundle, plan, window):
    header, directory, data = gacha_bundle.read_bundle(bundle)
    try:
        changes = _window_updates(kind, data, plan, window)
    except stock.StockError:
        raise
    except (*stock.PARSE_ERRORS, TypeError) as error:
        raise stock.StockError(f"无法定位活动重开的{stock.ASSET_LABELS[kind]}窗口。") from error
    offsets = sorted(offset for offset, _ in changes)
    if any(b - a < 8 for a, b in zip(offsets, offsets[1:])):
        raise stock.StockError(f"活动重开的{stock.ASSET_LABELS[kind]}窗口相互重叠。")
    for offset, timestamp in changes:
        pack_into("<q", data, offset, timestamp)
    return gacha_bundle.pack_asset(name, header, directory, data, stable=True)


def _window_updates(kind, data, plan, window):
    if kind == "activity":
        return _activity_updates(data, plan, window)
    rows = plan.zones if kind == "zone" else plan.stages
    refs = _references(data, rows)
    return [
        (_valid_until(data, refs, key, start, end), max(start, window.battle_end))
        for key, (start, end) in rows.items()
    ]


def _parent(version, roots):
    base = stock.base_version()
    parent = runtime_assets.publication(version)
    if parent is not None:
        if parent.roots != roots or parent.source_version != base:
            raise stock.StockError("活动重开的父资源版本不属于当前基础资源。")
        return parent.manifest, parent.files
    if version != base:
        raise stock.StockError("活动重开的父资源版本尚未完整发布。")
    return runtime_assets.source_path(base, runtime_assets.MANIFEST_NAME, roots), {}


def _parent_bundle(path, entry, *, standalone=False):
    name = entry["name"]
    if entry.get("pid") and not standalone:
        raise stock.StockError(f"活动重开暂无法替换合包中的 {name}。")
    try:
        with ZipFile(path) as archive:
            bundle = archive.read(name)
            size = path.stat().st_size
    except (BadZipFile, KeyError, OSError) as error:
        raise stock.StockError(f"活动重开缺少或无法读取父资源 {name}。") from error
    if size != entry["totalSize"] or not stock.matches_entry(bundle, entry):
        raise stock.StockError(f"活动重开的父资源 {name} 与清单不符。")
    return bundle


def _json_bytes(value):
    return json.dumps(value, ensure_ascii=False, separators=(",", ":"), sort_keys=True).encode()


def _publication_identity(version):
    return runtime_assets.generated_path(version, ".published", _MARKER)


def _publication_marker(identity, window):
    marker = {"identity": identity, "battleEndTime": window.battle_end, "rewardEndTime": window.reward_end}
    if window.activity_id != ACTIVITY_ID:
        marker["activityId"] = window.activity_id
    return marker


def _write_publication(parent_version, window, roots, plan):
    base = stock.base_version()
    manifest_path, inherited = _parent(parent_version, roots)
    manifest = json.loads(manifest_path.read_bytes())
    if problem := stock.manifest_problem(manifest, parent_version):
        raise stock.StockError(problem)
    entries = stock.Manifest(manifest)

    def parent_asset(name, *, standalone=False):
        if name in entries.duplicates or name not in entries.entries:
            raise stock.StockError(f"活动重开的父清单没有唯一的 {name}。")
        filename = get_asset_filename(name)
        path = Path(inherited[filename]) if filename in inherited else runtime_assets.source_path(base, filename, roots)
        entry = entries.entries[name]
        return entry, filename, _parent_bundle(path, entry, standalone=standalone)

    selected = []
    for kind in ("activity", "zone", "stage"):
        selected.append((kind, *parent_asset(stock.stock_index().locate(kind))))

    plan_data = asdict(plan)
    if plan.theme_end == plan.battle_end:
        del plan_data["theme_end"]  # Keep the identity of earlier publications.
    history = None
    identity_data = [
        "side-story-reopen-v1", manifest, plan_data, window.battle_end, window.reward_end,
        [sha256(bundle).hexdigest() for _, _, _, bundle in selected],
    ]
    record = local_reopen_record(plan.activity_id)
    if plan.activity_id == ACTIVITY_ID:
        # Keep resource versions for existing Stars reopen settings stable.
        del plan_data["activity_id"]
    for part in ("parts", "bonuses", "check_in"):
        if not plan_data[part]:
            # The same for every event without windows of its own.
            del plan_data[part]
    if record is not None and record.resources == "base":
        from ..resource.patch_history import ENTRY_MISSING, hub_has_entry

        hub_bundle = parent_asset(stock.stock_index().locate("hub"), standalone=True)[2]
        if not hub_has_entry(hub_bundle, plan.activity_id):
            raise stock.StockError(ENTRY_MISSING.format(plan.activity_id))
    else:
        history = HistoricalAssets(plan.activity_id)
        parent_index = parent_asset(entries.index_name)[2]
        history_index = history.extend(parent_index, entries.entries, lambda name: parent_asset(name, standalone=True)[2])
        hub_archive = None
        if history.entry_address:
            hub_entry, hub_filename, hub_bundle = parent_asset(stock.stock_index().locate("hub"), standalone=True)
            hub_archive = entry_hub.build_bundle(
                hub_entry["name"], hub_bundle, plan.activity_id, history.entry_address,
            )
        theme_archive = None
        if history.restoration.has_theme:
            theme_name = stock.stock_index().by_logical("arts/ui/stage/hometheme/theme_hub.ab")
            theme_entry, theme_filename, theme_bundle = parent_asset(theme_name, standalone=True)
            theme_archive = entry_hub.build_bundle(
                theme_name, theme_bundle, plan.activity_id, history.restoration.hubs(plan.activity_id)["theme"],
                hub_address="dyn/arts/ui/stage/hometheme/theme_hub.asset",
            )
        route_name = stock.stock_index().by_logical("config/common.ab")
        route_entry, route_filename, route_bundle = parent_asset(route_name, standalone=True)
        route_archive = history.restore_activity_routes(route_name, route_bundle)
        identity_data.extend((
            history.digests, sha256(history_index).hexdigest(), sha256(hub_archive).hexdigest() if hub_archive else None,
            sha256(history.scripts[1]).hexdigest() if history.scripts else None,
            sha256(theme_archive).hexdigest() if theme_archive is not None else None,
            sha256(route_archive).hexdigest(),
            {name: sha256(asset).hexdigest() for name, (_, asset) in history.files.items() if isinstance(asset, bytes)},
        ))
    identity = sha256(_json_bytes(identity_data)).hexdigest()
    version = f"{base.rsplit('-', 1)[0]}-{identity[:16]}"
    marker_path = _publication_identity(version)
    marker = _publication_marker(identity, window)
    if ready := runtime_assets.publication(version):
        if ready.roots != roots or not marker_path.is_file() or json.loads(marker_path.read_bytes()) != marker:
            raise stock.StockError("活动重开的资源版本与现有发布版本冲突。")
        if not ready.manifest.is_file() or not all(Path(path).is_file() for path in ready.files.values()):
            raise stock.StockError("活动重开的既有发布缺少必要文件。")
        return version

    replacements = [
        (entry, filename, _rewrite(kind, entry["name"], bundle, plan, window))
        for kind, entry, filename, bundle in selected
    ]
    paths = dict(inherited)
    if history is not None:
        if hub_archive is not None:
            hub_entry.pop("pid", None)
            replacements.append((hub_entry, hub_filename, hub_archive))
        if theme_archive is not None:
            theme_entry.pop("pid", None)
            replacements.append((theme_entry, theme_filename, theme_archive))
        route_entry.pop("pid", None)
        replacements.append((route_entry, route_filename, route_archive))
        if history.scripts is not None:
            name, archive = history.scripts
            entry = entries.entries[name]
            entry.pop("pid", None)
            replacements.append((entry, get_asset_filename(name), archive))
        generated = history.append_manifest(manifest, history_index, paths, version)
        for name, archive in generated.items():
            filename = get_asset_filename(name)
            path = runtime_assets.generated_path(version, filename)
            schedule.write_atomic(path, archive)
            paths[filename] = path
    for entry, filename, archive in replacements:
        crisis_v2_assets.replace_asset_entry(entry, archive)
        path = runtime_assets.generated_path(version, filename)
        schedule.write_atomic(path, archive)
        paths[filename] = path
    if not all(Path(path).is_file() for path in paths.values()):
        raise stock.StockError("活动重开的父版本缺少已发布资源。")
    manifest["versionId"] = version
    schedule.write_atomic(marker_path, _json_bytes(marker))
    runtime_assets.freeze_publication(version, _json_bytes(manifest), base, paths)
    return version


def publish_reopen(parent_version, window):
    global _published
    roots = runtime_assets.active_roots()
    if roots.generated is None:
        raise stock.StockError("活动重开需要配置独立的 OBS_ASSET_GENERATED_ROOT。")
    if problem := schedule.schedule_gate():
        raise stock.StockError(problem)
    try:
        stock.stock_manifest()
        with _publication_lock:
            key = (roots, stock.base_version(), parent_version, window, stock.signature(_parent(parent_version, roots)[0]))
            if _published is not None and _published[0] == key and reopen_publication_ready(_published[1], window):
                return _published[1]
            plan = _windows(window.activity_id)
            if (
                type(window.battle_end) is not int or type(window.reward_end) is not int
                or not plan.battle_end < window.battle_end <= window.reward_end < (1 << 63)
                or window.reward_end - window.battle_end != plan.reward_end - plan.battle_end
            ):
                raise stock.StockError("活动重开窗口与当前活动和领奖尾窗不一致。")
            version = _write_publication(parent_version, window, roots, plan)
            _published = key, version
            return version
    except stock.StockError:
        raise
    except (OSError, ValueError, KeyError, TypeError) as error:
        raise stock.StockError("无法读取或写入活动重开的本地资源。") from error


def report_reopen_problem(window, reason):
    global _unavailable
    if reason:
        _unavailable = stock.base_version(), window, reason
        stock.log_off(f"activity-reopen:{window.activity_id}", reason)
    elif reopen_publication_problem(window):
        _unavailable = None


def reopen_publication_problem(window):
    if _unavailable is not None and _unavailable[:2] == (stock.base_version(), window):
        return _unavailable[2]
    return None


def reopen_publication_ready(version, window):
    if schedule.schedule_gate():
        return False
    try:
        ready = runtime_assets.publication(version)
        if ready is None or ready.source_version != stock.base_version() or not ready.manifest.is_file():
            return False
        marker = json.loads(ready.manifest.with_name(_MARKER).read_bytes())
        identity = marker["identity"]
        return (
            isinstance(identity, str) and identity[:16] == version.rsplit("-", 1)[-1]
            and marker == _publication_marker(identity, window)
            and all(Path(path).is_file() for path in ready.files.values())
        )
    except (OSError, ValueError, KeyError, TypeError):
        return False
