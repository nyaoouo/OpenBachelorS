import io
import json
import os
from collections import defaultdict
from hashlib import md5, sha256
from pathlib import Path
from struct import pack, pack_into, unpack_from
from zipfile import ZIP_DEFLATED, BadZipFile, ZipFile, ZipInfo

from . import gacha_bundle, gacha_history, gacha_linkage_asset, runtime_assets, stock_base as stock
from .helper import get_asset_filename


RECOMPILED_LEVEL_BUNDLES = {
    "act45side": "anon/06eab610f9e177e9f15772c2f37be73a.bin",
    "act54side": "anon/265b80a6d533b180480b50b7711c67cb.bin",
    "act32side": "gamedata/levels/activities.ab",
    "act1r6sre": "gamedata/levels/activities.ab",
    "act36side": "gamedata/levels/activities.ab",
    "act24sre": "anon/eeec28316d51334582a9825207cf37c5.bin",
    "act50side": "anon/eeec28316d51334582a9825207cf37c5.bin",
}
LEVEL_HEADER_SIZE = 128
MOON_LIGHTING_BUNDLE = "scenes/lightingsettings/lighting_settings.ab"
TD_AUDIO_BUNDLE = "audio/custom_se/act50side.ab"
CF_STORY_BACKGROUNDS = "avg/bg/avg_bkg_h1_36_0.ab"
LEGACY_STAGE_IDS = {"act32side": "act32side", "act1r6sre": "act17d0", "act36side": "act36side"}
HUNTING_STAGE_IDS = {"act24sre": "act24side", "act50side": "act50side"}


def _read_index(raw):
    data = raw[stock.PAYLOAD_OFFSET:]
    count, bundles, assets = stock.read_index(data)
    numbers = {stock.string(data, stock.field(data, row, 0)): i for i, row in enumerate(bundles)}
    return data, count, bundles, assets, numbers


def _addresses(data, rows):
    for row in rows:
        yield stock.uint(data, stock.field(data, row, 1)), tuple(
            stock.string(data, stock.field(data, row, slot)) for slot in (0, 2, 3)
        )


def _zip_member(name, data):
    buffer = io.BytesIO()
    with ZipFile(buffer, "w", ZIP_DEFLATED, compresslevel=3) as archive:
        archive.writestr(ZipInfo(name), data, compress_type=ZIP_DEFLATED, compresslevel=3)
    return buffer.getvalue()


def _activity_asset_map(bundle):
    scripts = gacha_linkage_asset
    header, directory, data = gacha_bundle.read_bundle(bundle)
    nodes, first_offset, first_size = unpack_from(">IQQ", directory)
    if not (nodes in (1, 2) and first_offset == 0 and first_size <= len(data)):
        raise stock.StockError("活动资源映射包的目录结构与预期不符。")
    _, classes, first, count = scripts.object_rows(data)
    _, _, data_offset = unpack_from(">IQQ", data, 20)
    name = scripts.unity_string("act_asset_map")
    matches = []
    for row in range(first, first + count * scripts.OBJECT_SIZE, scripts.OBJECT_SIZE):
        _, offset, size, type_id = unpack_from(scripts.OBJECT_FORMAT, data, row)
        start = data_offset + offset
        if classes[type_id] == 49 and data[start:start + len(name)] == name:
            length, = unpack_from("<I", data, start + len(name))
            payload = start + len(name) + 4
            if payload + length > start + size:
                raise stock.StockError("活动资源映射的文本长度无效。")
            matches.append((row, json.loads(data[payload:payload + length])))
    row, mapping = stock.only(matches, "活动资源映射")
    return header, directory, data, row, data_offset, name, mapping


def _recompiled_level_cab(directory, original, input_path, expected_count):
    if unpack_from(">IQQ", directory) != (1, 0, len(original)):
        raise stock.StockError("历史关卡的重编资源需要单个序列化文件。")
    receipt = json.loads(input_path("all-levels.json").read_bytes())
    expected = {row["asset"]: row for row in receipt}
    if len(expected) != len(receipt) or len(expected) != expected_count:
        raise stock.StockError(f"活动需要 {expected_count} 个唯一的重编关卡。")
    _, classes, first, count = gacha_linkage_asset.object_rows(original)
    _, _, data_offset = unpack_from(">IQQ", original, 20)
    cab = bytearray(original)
    rebuilt = set()
    for row in range(first, first + count * gacha_linkage_asset.OBJECT_SIZE, gacha_linkage_asset.OBJECT_SIZE):
        _, offset, size, type_id = unpack_from(gacha_linkage_asset.OBJECT_FORMAT, original, row)
        if classes[type_id] != 49:
            continue
        start = data_offset + offset
        name_size, = unpack_from("<I", original, start)
        name = original[start + 4:start + 4 + name_size].decode()
        if name not in expected:
            continue
        if name in rebuilt:
            raise stock.StockError(f"重编资源中存在重复的原始关卡：{name}。")
        name_record = gacha_linkage_asset.unity_string(name)
        length, = unpack_from("<I", original, start + len(name_record))
        payload = start + len(name_record) + 4
        record = expected[name]
        if (
            original[start:start + len(name_record)] != name_record
            or payload + length > start + size
            or sha256(original[payload:payload + length]).hexdigest() != record["signedSourceSha256"]
        ):
            raise stock.StockError(f"重编记录与原始关卡不匹配：{name}。")
        buffer = input_path(f"{name}.v080-flatbuffer").read_bytes()
        if len(buffer) != record["v080Size"] or sha256(buffer).hexdigest() != record["v080FlatbufferSha256"]:
            raise stock.StockError(f"重编关卡未通过完整性校验：{name}。")
        # This is a local launcher resource. Its reserved header carries no publisher signature.
        text = name_record + pack("<I", LEVEL_HEADER_SIZE + len(buffer)) + bytes(LEVEL_HEADER_SIZE) + buffer
        text += bytes(-len(text) % 4)
        cab.extend(bytes(-len(cab) % 8))
        pack_into("<QI", cab, row + 8, len(cab) - data_offset, len(text))
        cab.extend(text)
        rebuilt.add(name)
    if rebuilt != expected.keys():
        raise stock.StockError("重编记录缺少对应的原始关卡。")
    pack_into(">Q", cab, 24, len(cab))
    directory = bytearray(directory)
    pack_into(">Q", directory, 12, len(cab))
    return directory, cab


def _configured_input_root(env_key):
    if value := os.environ.get(env_key):
        path = Path(value)
        if not path.is_absolute():
            raise stock.StockError(f"{env_key} 必须使用绝对路径。")
        return path


def _release_input_path(roots, logical_path):
    # The launcher accepts only direct files below a resource version.
    key = sha256(logical_path.encode()).hexdigest()
    file = runtime_assets.release_path(roots, stock.base_version(), f"obs_side_story_{key}.dat")
    if file is None or not file.is_file():
        raise stock.StockError(f"本地发布资源缺少历史活动输入：{logical_path}。")
    return file


class HistoricalAssets:
    def __init__(self, activity_id):
        self.activity_id = activity_id
        self.history_root = _configured_input_root("OBS_SIDE_STORY_HISTORY_ROOT")
        self.compiled_root = _configured_input_root("OBS_SIDE_STORY_RECOMPILED_LEVEL_ROOT")
        self.release_roots = runtime_assets.active_roots()
        compiled_dir = f"staged-{activity_id}"
        if self.compiled_root is not None and not (self.compiled_root / compiled_dir).is_dir():
            raise stock.StockError(f"缺少 {activity_id} 的 V080 重编关卡。")
        manifest = json.loads(self._history_input(f"manifests/{activity_id}.json").read_bytes())
        self.source_version = manifest["versionId"]
        self.legacy = None
        self.isolated_bundles = {}
        self.battle_ui = None
        self.stage_activity_id = LEGACY_STAGE_IDS.get(activity_id, HUNTING_STAGE_IDS.get(activity_id, activity_id))
        if activity_id in LEGACY_STAGE_IDS:
            legacy_path = self._compiled_input("legacy-projection.json")
            if not legacy_path.is_file():
                raise stock.StockError("缺少历史活动的 Unity 2017 资源索引。")
            self.legacy = json.loads(legacy_path.read_bytes())
            if self.legacy["sourceVersion"] != manifest["versionId"]:
                raise stock.StockError("历史活动的历史索引与原清单版本不同。")
            manifest["manifestName"] = "torappu_index.ab"
            self.graph = {name: row["closure"] for name, row in self.legacy["bundles"].items()}
            self.required = {
                address[0] for row in self.legacy["bundles"].values() for address in row["addresses"]
                if activity_id in address[0] or self.stage_activity_id in address[0]
            }
            self.receipts = self.legacy["archiveHashes"]
            isolation = self._compiled_input("legacy-isolation.json")
            if not isolation.is_file():
                raise stock.StockError("缺少历史活动的 Unity 2017 资源包隔离记录。")
            record = json.loads(isolation.read_bytes())
            if record["parentVersion"] != stock.base_version() or not record["bundles"].keys() <= self.graph.keys():
                raise stock.StockError("历史活动的资源包隔离记录与当前父版本不符。")
            self.isolated_bundles = record["bundles"]
            self.battle_ui = record["battleUI"]
        else:
            inventory = json.loads(self._history_input("modern-index-inventory.json").read_bytes())
            if activity_id not in inventory:
                raise stock.StockError(f"{activity_id} 的历史索引格式尚未接入。")
            selection = inventory[activity_id]
            if selection["manifest_version"] != manifest["versionId"]:
                raise stock.StockError("历史活动资源清单与依赖清单版本不同。")
            self.graph = selection["dependency_graph"]
            self.required = {
                path for path, bundle in selection["addresses"].items()
                if bundle in self.graph and (activity_id in path or self.stage_activity_id in path)
            }
            receipts = json.loads(self._history_input("battle-support-report.json").read_bytes())
            self.receipts = {
                row["name"]: row["transport_sha256"]
                for row in receipts if row["event"] == activity_id and row["version"] == manifest["versionId"]
            }
        self.manifest = stock.Manifest(manifest)
        self.entry_address = f"arts/ui/stage/[uc]homeentry/{activity_id}"
        self.required.add(self.entry_address)
        self.files = {}
        self.digests = {}
        self.scripts = None

    def _history_input(self, logical_path):
        if self.history_root is not None:
            return self.history_root / logical_path
        return _release_input_path(self.release_roots, logical_path)

    def _compiled_input(self, relative):
        logical_path = f"staged-{self.activity_id}/{relative}"
        if self.compiled_root is not None:
            return self.compiled_root / logical_path
        return _release_input_path(self.release_roots, logical_path)

    def _source(self, name):
        entry = self.manifest.entries[name]
        path = self._history_input(f"assets/{self.source_version}/{get_asset_filename(name)}")
        try:
            archive = path.read_bytes()
        except FileNotFoundError as error:
            raise stock.StockError(f"缺少历史活动资源：{name}。") from error
        digest = sha256(archive).hexdigest()
        try:
            with ZipFile(io.BytesIO(archive)) as bundle:
                raw = bundle.read(name)
        except (BadZipFile, KeyError) as error:
            raise stock.StockError(f"无法读取历史活动资源包：{name}。") from error
        if (
            len(archive) != entry["totalSize"]
            or not stock.matches_entry(raw, entry)
            or ((self.legacy is not None or len(entry["md5"]) != 32) and self.receipts.get(name) != digest)
        ):
            raise stock.StockError(f"历史资源和原清单不符：{name}。")
        self.digests[name] = digest
        return entry, path, raw

    def _local_cab(self, cab):
        return b"CAB-" + sha256(f"{self.activity_id}:{cab}".encode()).hexdigest()[:32].encode()

    def _history_rows(self):
        source_index = self._source(self.manifest.index_name)[2]
        if self.legacy is not None:
            self._source("torappu.ab")
            return self.legacy["bundles"]
        source, _, old_bundles, old_assets, source_numbers = _read_index(source_index)
        source_names = sorted(source_numbers, key=source_numbers.get)
        history = {}
        for name, graph in self.graph.items():
            bundle = old_bundles[source_numbers[name]]
            direct, closure = (
                [source_names[stock.uint(source, pos)] for pos in stock.vector_slots(source, stock.field(source, bundle, slot))]
                for slot in (3, 4)
            )
            if set(graph) != set(direct) | set(closure):
                raise stock.StockError(f"历史资源依赖和原索引不符：{name}。")
            cacheable = stock.field(source, bundle, 1)
            history[name] = {
                "cacheable": source[cacheable] if cacheable else 0,
                "direct": direct, "closure": closure, "addresses": [],
            }
        for number, address in _addresses(source, old_assets):
            name = source_names[number]
            if name in history:
                history[name]["addresses"].append(address)
        return history

    def _legacy_levels(self, name):
        receipt = json.loads(self._compiled_input("bundle-receipt.json").read_bytes())
        archive = self._compiled_input(get_asset_filename(name)).read_bytes()
        if (
            receipt["activityId"] != self.activity_id or receipt["member"] != name
            or receipt["sourceArchiveSha256"] != self.digests[name]
            or sha256(archive).hexdigest() != receipt["archiveSha256"]
        ):
            raise stock.StockError("历史活动重编关卡未通过完整性校验。")
        with ZipFile(io.BytesIO(archive)) as reader:
            return reader.read(name)

    def _isolated_bundle(self, name, record):
        destination = record["destination"]
        archive = self._compiled_input(f"isolated/{get_asset_filename(destination)}").read_bytes()
        if record["sourceArchiveSha256"] != self.digests[name] or sha256(archive).hexdigest() != record["archiveSha256"]:
            raise stock.StockError(f"历史活动隔离资源未通过完整性校验：{name}。")
        with ZipFile(io.BytesIO(archive)) as reader:
            raw = reader.read(destination)
        directory = gacha_bundle.read_directory(raw)[1]
        if sha256(raw).hexdigest() != record["bundleSha256"] or record["cab"].encode() + b"\0" not in directory:
            raise stock.StockError(f"历史活动隔离资源的内容与记录不符：{name}。")
        digest = md5(raw).hexdigest()
        return archive, {"hash": digest, "md5": digest, "abSize": len(raw)}

    def extend(self, parent_index, parent_entries, read_parent):
        history = self._history_rows()
        base, count, bundles, assets, numbers = _read_index(parent_index)
        occupied = {path for _, (path, _, _) in _addresses(base, assets)}
        addresses = {
            name: [address for address in row["addresses"] if address[0] not in occupied]
            for name, row in history.items()
        }
        if missing := self.required - occupied - {row[0] for rows in addresses.values() for row in rows}:
            raise stock.StockError(f"历史活动索引缺少资源地址：{min(missing)}。")

        logical = defaultdict(list)
        for name in numbers:
            logical[stock.logical_name(name)].append(name)
        ui_index = None
        ui_dependencies = ()
        if self.legacy is not None:
            renamed = {name for name, record in self.isolated_bundles.items() if record["destination"] != name}
            if renamed != self.graph.keys() & logical.keys():
                raise stock.StockError("历史活动需要重新隔离与父版本同名的历史资源包。")
            ui_name = self.battle_ui["member"]
            ui_index = numbers.get(ui_name)
            if ui_index is None:
                raise stock.StockError("父版本缺少历史活动需用的战斗界面资源。")
            ui_bundle = read_parent(ui_name)
            if sha256(ui_bundle).hexdigest() != self.battle_ui["memberSha256"] or gacha_bundle.bundle_cab(ui_bundle) != self.battle_ui["cab"]:
                raise stock.StockError("历史活动的战斗界面资源与父版本不符。")
            ui_dependencies = tuple(
                stock.uint(base, pos) for pos in stock.vector_slots(base, stock.field(base, bundles[ui_index], 4))
            )
        current = stock.stock_index()
        level_bundles = {
            name for name, row in history.items()
            if any(address[0].startswith(f"gamedata/levels/activities/{self.stage_activity_id}/") for address in row["addresses"])
        }
        lighting = MOON_LIGHTING_BUNDLE if self.activity_id == "act54side" else None
        if lighting:
            old_light_cab = gacha_bundle.bundle_cab(self._source(lighting)[2])
            old_name, new_name = old_light_cab.encode(), self._local_cab(old_light_cab)
            original_light_ref = b"archive:/" + old_name + b"/" + old_name + b"\0"
            local_light_ref = b"archive:/" + new_name + b"/" + new_name + b"\0"
        audio = TD_AUDIO_BUNDLE if self.activity_id == "act50side" and TD_AUDIO_BUNDLE in self.graph else None
        if audio:
            audio_cab = gacha_bundle.bundle_cab(self._source(audio)[2])
            audio_replacements = [(audio_cab.encode(), self._local_cab(audio_cab))]
            audio_replacements += [(old.lower(), new.lower()) for old, new in audio_replacements]
        shared = {}
        selected = {}
        cab_cache = {}
        for name in self.graph:
            entry, path, raw = self._source(name)
            present = parent_entries.get(name)
            separate_lighting = name == lighting
            uses_lighting = lighting in self.graph[name]
            audio_refs = audio and (name == audio or audio in self.graph[name])
            isolated = self.isolated_bundles.get(name)
            if present and present["md5"] == entry["md5"] and name in numbers and not addresses[name] and not uses_lighting and not isolated and not audio_refs:
                continue
            candidates = logical[stock.logical_name(name)]
            if name.startswith("anon/") and name not in candidates:
                candidates = [*candidates, current.scripts_name(), current.common_name()]
            cab = gacha_bundle.bundle_cab(raw) if candidates or name in level_bundles or separate_lighting else None
            matches = []
            for candidate in candidates:
                if candidate not in cab_cache:
                    parent_entry = parent_entries[candidate]
                    if len(parent_entry["md5"]) == 32 and stock.matches_entry(raw, parent_entry):
                        cab_cache[candidate] = cab
                    else:
                        cab_cache[candidate] = gacha_bundle.bundle_cab(read_parent(candidate))
                if cab_cache[candidate] == cab:
                    matches.append(candidate)
            new_addresses = addresses.get(name, ())
            # The stock bundle keeps the same CAB but omits several CF backgrounds.
            restore_cf_backgrounds = self.activity_id == "act24sre" and name == CF_STORY_BACKGROUNDS and new_addresses
            if restore_cf_backgrounds and matches and any(name in refs for refs in self.graph.values()):
                raise stock.StockError(f"历史活动剧情背景包需要重新链接依赖：{name}。")
            if (matches and not isolated and not uses_lighting and not separate_lighting and not audio_refs
                and not restore_cf_backgrounds and not any(address[0] in self.required for address in new_addresses)):
                parent = stock.only(matches, f"{name} 的同名 CAB")
                shared[name] = parent
                if parent == current.scripts_name():
                    self.scripts = self._restore_activity_scripts(parent, raw, read_parent(parent))
                continue
            destination = name
            if name in numbers or present or logical.get(stock.logical_name(name)):
                destination = f"local/history/{self.activity_id}/{name}"
            if isolated:
                destination = isolated["destination"]
                if matches or name in level_bundles or destination in numbers or destination in parent_entries:
                    raise stock.StockError(f"历史活动隔离资源与现有资源冲突：{name}。")
                asset, metadata = self._isolated_bundle(name, isolated)
                entry = dict(entry, **metadata)
            elif matches or name in level_bundles or separate_lighting or uses_lighting or audio_refs:
                entry_art = any(address[0] == self.entry_address for address in new_addresses)
                if (matches or name in level_bundles) and not separate_lighting and not restore_cf_backgrounds and name != audio and (
                    (not entry_art and name not in level_bundles) or any(name in refs for refs in self.graph.values())
                ):
                    raise stock.StockError(f"历史资源与父版本共用 CAB 并包含新增资源：{name}。")
                if entry_art:
                    addresses[name] = [address for address in new_addresses if address[0] == self.entry_address]
                if self.legacy is not None and name == RECOMPILED_LEVEL_BUNDLES[self.activity_id]:
                    raw = self._legacy_levels(name)
                header, directory, data = gacha_bundle.read_bundle(raw)
                if self.legacy is None and name == RECOMPILED_LEVEL_BUNDLES[self.activity_id]:
                    count = 19 if self.activity_id in HUNTING_STAGE_IDS else 17
                    directory, data = _recompiled_level_cab(directory, data, self._compiled_input, count)
                if (matches or name in level_bundles or separate_lighting) and name != audio:
                    own, replacement = cab.encode(), self._local_cab(cab)
                    directory, data = directory.replace(own, replacement), data.replace(own, replacement)
                if uses_lighting:
                    if original_light_ref not in data:
                        raise stock.StockError(f"月行水上场景缺少原版灯光引用：{name}。")
                    data = data.replace(original_light_ref, local_light_ref)
                if audio_refs:
                    for old, new in audio_replacements:
                        directory, data = directory.replace(old, new), data.replace(old, new)
                archive = gacha_bundle.pack_asset(destination, header, directory, data, stable=True)
                with ZipFile(io.BytesIO(archive)) as reader:
                    patched = reader.read(destination)
                digest = md5(patched).hexdigest()
                entry = dict(entry, hash=digest, md5=digest, abSize=len(patched))
                asset = archive
            else:
                asset = path if name == destination else _zip_member(destination, raw)
            numbers[destination] = len(numbers)
            selected[name] = destination
            self.files[destination] = (entry, asset)

        additions = []
        for name, destination in selected.items():
            row = history[name]
            try:
                direct_indices, closure_indices = (
                    [numbers[selected.get(dep, shared.get(dep, dep))] for dep in refs]
                    for refs in (row["direct"], row["closure"])
                )
            except KeyError as error:
                raise stock.StockError(f"历史资源缺少依赖：{error.args[0]}。") from error
            if "battleUI" in self.isolated_bundles.get(name, ()):
                direct_indices = list(dict.fromkeys([*direct_indices, ui_index]))
                closure_indices = list(dict.fromkeys([*closure_indices, ui_index, *ui_dependencies]))
            additions.append((destination, addresses[name], row["cacheable"], direct_indices, closure_indices))
        return gacha_history.extend_index(parent_index, count, bundles, assets, additions)

    def _restore_activity_scripts(self, name, historical, parent):
        scripts = gacha_linkage_asset
        header, directory, parent_data = gacha_bundle.read_bundle(parent)
        scripts.check_layout(directory, parent_data)
        _, original_directory, original_data = gacha_bundle.read_bundle(historical)
        scripts.check_layout(original_directory, original_data)
        missing = scripts.script_records(original_data)
        for path_id in scripts.script_records(parent_data):
            missing.pop(path_id, None)
        _, _, activity = gacha_bundle.read_bundle(self._source(f"activity/[uc]{self.activity_id}.ab")[2])
        _, classes, first, count = scripts.object_rows(activity)
        _, _, data_offset = unpack_from(">IQQ", activity, 20)
        records = {}
        for row in range(first, first + count * scripts.OBJECT_SIZE, scripts.OBJECT_SIZE):
            _, offset, size, type_id = unpack_from(scripts.OBJECT_FORMAT, activity, row)
            if classes[type_id] == 114 and size >= 28:
                file_id, path_id = unpack_from("<iq", activity, data_offset + offset + 16)
                if file_id > 0 and path_id in missing:
                    records[path_id] = missing[path_id]
        if not records:
            return None
        merged = scripts.append_script_records(parent_data, records)
        directory = bytearray(directory)
        pack_into(">Q", directory, 12, len(merged))
        return name, gacha_bundle.pack_asset(name, header, directory, merged, stable=True)

    def restore_activity_routes(self, name, parent):
        source = stock.only(
            [entry for entry in self.manifest.entries if stock.logical_name(entry) == "config/common.ab"],
            "历史活动资源映射包",
        )
        source_bundle = self._source(source)[2]
        original = self.legacy["routes"] if self.legacy is not None else _activity_asset_map(source_bundle)[-1]["aspects"]
        header, directory, data, row, data_offset, asset_name, current = _activity_asset_map(parent)
        selected = {}
        for aspect, items in original.items():
            for key, item in items.items():
                if item["activity"] != self.activity_id:
                    continue
                path = item["resPath"].lower()
                if path not in self.required:
                    raise stock.StockError(f"历史活动资源映射缺少目标：{path}。")
                selected.setdefault(aspect, {})[key] = item
        required = {"ZONE_MAP", "TEMPLATE_SHOP"}
        if self.activity_id in HUNTING_STAGE_IDS:
            required = {"ZONE_MAP", "BATTLE_FINISH", "SQUAD_HOME_PLUGIN", "STAGE_PREVIEW_PLUGIN"}
        elif self.legacy is None:
            required.add("TEMPLATE_MISSION")
        if not required <= selected.keys():
            raise stock.StockError("历史活动资源映射缺少地图、商店或任务。")
        for aspect, items in selected.items():
            active = current["aspects"].setdefault(aspect, {})
            for key, item in items.items():
                if key in active and active[key] != item:
                    raise stock.StockError(f"历史活动资源映射与父版本冲突：{key}。")
                active[key] = item
        payload = json.dumps(current, ensure_ascii=False, separators=(",", ":")).encode()
        record = asset_name + pack("<I", len(payload)) + payload + bytes(-len(payload) % 4)
        nodes, _, first_size = unpack_from(">IQQ", directory)
        cab = data[:first_size] + bytes(-first_size % 8)
        offset = len(cab) - data_offset
        cab.extend(record)
        pack_into("<QI", cab, row + 8, offset, len(record))
        pack_into(">Q", cab, 24, len(cab))
        directory = bytearray(directory)
        pack_into(">Q", directory, 12, len(cab))
        if nodes == 2:
            next_node = directory.index(0, 24) + 1
            pack_into(">Q", directory, next_node, len(cab))
        return gacha_bundle.pack_asset(name, header, directory, cab + data[first_size:], stable=True)

    def append_manifest(self, manifest, index, paths, version):
        index_entry = next(row for row in manifest["abInfos"] if row["name"] == manifest["manifestName"])
        digest = md5(index).hexdigest()
        index_name = f"{digest}.idx"
        index_archive = _zip_member(index_name, index)
        paths.pop(get_asset_filename(index_entry["name"]), None)
        index_entry.update(
            name=index_name, hash=version, md5=digest, totalSize=len(index_archive), abSize=len(index),
        )
        manifest["manifestName"] = index_name
        generated = {index_name: index_archive}
        next_cid = max(row["cid"] for row in manifest["abInfos"] + (manifest.get("packInfos") or [])) + 1
        for cid, (name, (original, asset)) in enumerate(self.files.items(), next_cid):
            entry = dict(original, name=name, cid=cid)
            entry.pop("pid", None)
            if isinstance(asset, Path):
                paths[get_asset_filename(name)] = asset
            else:
                entry["totalSize"] = len(asset)
                generated[name] = asset
            manifest["abInfos"].append(entry)
        return generated
