import json
import logging
import re
from collections import Counter, defaultdict
from hashlib import md5, sha256
from itertools import compress, count
from operator import add
from struct import error as StructError, unpack_from
from zipfile import BadZipFile, ZipFile

from ..const.filepath import VERSION_JSON
from ..util.const_json_loader import const_json_loader
from ..util.helper import get_asset_filename
from .state import active_resources
from .runtime_assets import active_roots, source_path


MANIFEST_NAME = "hot_update_list.json"
PAYLOAD_OFFSET = 128
BANNER = re.compile(r"ui/gacha/([^/]+?)(?:\.[0-9a-f]{6})?\.ab")
HASH_SUFFIX = re.compile(r"\.[0-9a-f]{6}(?=\.[a-z]+$)")
CONFIG_ADDRESS = "config/config"
ADDRESS_PREFIXES = ("gamedata/excel/", "arts/ui/stage/", CONFIG_ADDRESS)
ASSET_PATTERNS = {
    "activity": r"gamedata/excel/activity_table[0-9a-f]{6}",
    "arkvent": r"gamedata/excel/arkvent_table[0-9a-f]{6}",
    "campaign": r"gamedata/excel/campaign_table[0-9a-f]{6}",
    "zone": r"gamedata/excel/zone_table[0-9a-f]{6}",
    "gacha": r"gamedata/excel/gacha_table[0-9a-f]{6}",
    "roguelike": r"gamedata/excel/roguelike_topic_table[0-9a-f]{6}",
    "audio": r"gamedata/excel/audio_data[0-9a-f]{6}",
    "shop": r"gamedata/excel/shop_client_table[0-9a-f]{6}",
    "stage": r"gamedata/excel/stage_table[0-9a-f]{6}",
    "crisis": r"gamedata/excel/crisis_v2_table[0-9a-f]{6}",
    "hub": r"arts/ui/stage/\[uc\]homeentry/entry_hub",
    "character": r"gamedata/excel/character_table[0-9a-f]{6}",
    "char_patch": r"gamedata/excel/char_patch_table[0-9a-f]{6}",
    "uniequip": r"gamedata/excel/uniequip_table[0-9a-f]{6}",
    "gamedata_const": r"gamedata/excel/gamedata_const[0-9a-f]{6}",
    "retro": r"gamedata/excel/retro_table[0-9a-f]{6}",
    "medal": r"gamedata/excel/medal_table[0-9a-f]{6}",
    "item": r"gamedata/excel/item_table[0-9a-f]{6}",
    "story_review": r"gamedata/excel/story_review_table[0-9a-f]{6}",
}
ASSET_LABELS = {
    "activity": "活动表", "zone": "区域表", "gacha": "卡池数据", "shop": "契约交换所数据",
    "stage": "关卡表", "crisis": "危机合约数据", "hub": "终端入口索引",
    "roguelike": "集成战略主题表", "character": "角色表", "char_patch": "角色形态表", "uniequip": "模组表",
    "gamedata_const": "游戏常量表", "retro": "回顾表", "medal": "蚀刻章表", "item": "道具表",
    "arkvent": "场景玩法表", "campaign": "剿灭作战表", "audio": "音频表",
    "story_review": "剧情回顾表",
}
# Role of each shared banner dependency by its internal CAB; the bundle name is derived from the index.
SHARED_BANNER_CABS = {
    "CAB-658d74aab777086fc32b93f385be999a": "scripts",
    "CAB-967586173c51ac60f86de17c3e4b1a32": "common",
}
PARSE_ERRORS = (ValueError, IndexError, KeyError, OverflowError, ZeroDivisionError, StructError)
logger = logging.getLogger(__name__)
_manifest = (None, None)
_index = (None, None, None)
_reported = set()
_unsupported = {}
_memo = {}


class StockError(ValueError):
    """A base fact that cannot be read or checked; the message is the one-line reason shown to the admin."""


def base_version():
    return const_json_loader[VERSION_JSON]["version"]["resVersion"]


def base_client_version():
    return const_json_loader[VERSION_JSON]["version"]["clientVersion"]


def uint(data, pos):
    return unpack_from("<I", data, pos)[0] if pos is not None else 0


def field(data, table, slot):
    vtable = table - unpack_from("<i", data, table)[0]
    position = 4 + slot * 2
    if position >= unpack_from("<H", data, vtable)[0]:
        return None
    rel = unpack_from("<H", data, vtable + position)[0]
    return table + rel if rel else None


def target(data, pos):
    return pos + uint(data, pos)


def string(data, pos):
    if pos is None:
        return None
    pos = target(data, pos)
    return data[pos + 4:pos + 4 + uint(data, pos)].decode()


def vector_slots(data, pos):
    if pos is None:
        return ()
    pos = target(data, pos)
    return range(pos + 4, pos + 4 + 4 * uint(data, pos), 4)


def read_index(data):
    root = target(data, 0)
    bundles = [target(data, offset) for offset in vector_slots(data, field(data, root, 1))]
    assets = [target(data, offset) for offset in vector_slots(data, field(data, root, 2))]
    return uint(data, field(data, root, 0)), bundles, assets


def table_at(data, ref):
    """Start and slot offsets of the FlatBuffer table that holds the field at `ref`, or None."""
    for start in range(ref - 4, max(0, ref - 512), -4):
        try:
            vtable = start - unpack_from("<i", data, start)[0]
            if not 0 <= vtable < len(data) - 4:
                continue
            vtable_size, object_size = unpack_from("<HH", data, vtable)
            if vtable_size < 4 or vtable_size % 2 or vtable_size > 200 or not ref - start + 4 <= object_size <= 1024:
                continue
            slots = [unpack_from("<H", data, vtable + 4 + 2 * i)[0] for i in range((vtable_size - 4) // 2)]
        except StructError:
            continue
        if ref - start in slots:
            return start, [offset for offset in slots if offset]
    return None


def references(data, targets=None):
    """Map each position to the positions of the 4-byte relative offsets that point at it."""
    words = unpack_from(f"<{len(data) // 4}I", data, 0)
    result = defaultdict(list)
    found = enumerate(words)
    if targets is not None:
        found = compress(found, map(targets.__contains__, map(add, words, count(0, 4))))
    for i, word in found:
        if word:
            result[i * 4 + word].append(i * 4)
    return result


def text_references(data, texts):
    """`references` of the strings equal to one of `texts`."""
    targets = set()
    for text in texts:
        raw = text.encode()
        needle = len(raw).to_bytes(4, "little") + raw + b"\0"
        pos = data.find(needle)
        while pos >= 0:
            targets.add(pos)
            pos = data.find(needle, pos + 1)
    return references(data, targets)


def string_tables(data, refs, text):
    """Tables that hold a reference to a string equal to `text`, as {start: slot offsets}."""
    raw = text.encode()
    needle = len(raw).to_bytes(4, "little") + raw + b"\0"
    tables = {}
    pos = data.find(needle)
    while pos >= 0:
        for ref in refs.get(pos, ()):
            found = table_at(data, ref)
            if found is not None:
                tables[found[0]] = found[1]
        pos = data.find(needle, pos + 1)
    return tables


def int64_slots(data, start, slots, value):
    return [
        start + offset for offset in slots
        if start + offset + 8 <= len(data) and unpack_from("<q", data, start + offset)[0] == value
    ]


def string_slots(data, start, slots, text):
    raw = text.encode()
    found = []
    for offset in slots:
        pos = start + offset
        if pos + 4 > len(data):
            continue
        tail = pos + unpack_from("<I", data, pos)[0]
        if 0 <= tail < len(data) - 4 and data[tail:tail + 4 + len(raw)] == len(raw).to_bytes(4, "little") + raw:
            found.append(tail + 4)
    return found


def only(positions, what):
    if len(positions) != 1:
        raise StockError(f"{what}的客户端位置{'不唯一' if positions else '找不到'}。")
    return positions[0]


def logical_name(name):
    return HASH_SUFFIX.sub("", name)


def signature(path):
    try:
        stat = path.stat()
    except OSError:
        return None
    return str(path), stat.st_mtime_ns, stat.st_size


def raise_again(error):
    """Raise a cached failure as a fresh error so a repeated raise does not grow one traceback."""
    raise StockError(str(error)) from None


class Manifest:
    def __init__(self, data):
        self.entries = {entry["name"]: entry for entry in data["abInfos"]}
        counts = Counter(entry["name"] for entry in data["abInfos"])
        self.duplicates = frozenset(name for name, count in counts.items() if count > 1)
        self.index_name = data["manifestName"]
        self.banners = frozenset(
            match[1] for name in self.entries if (match := BANNER.fullmatch(name))
        )


def manifest_problem(data, version):
    """Why a parsed base manifest cannot be used, or None; one rule for `stock_manifest` and the publication."""
    if not isinstance(data, dict) or data.get("versionId") != version:
        return "原始热更新清单与当前资源版本不符。"
    entries = data.get("abInfos")
    packs = data.get("packInfos")
    if packs is None:
        packs = []
    if (
        not isinstance(data.get("manifestName"), str) or not isinstance(entries, list) or not isinstance(packs, list)
        or not all(
            isinstance(entry, dict) and isinstance(entry.get("name"), str) and isinstance(entry.get("cid"), int)
            for entry in entries + packs
        )
    ):
        return "原始热更新清单缺少有效的资源条目。"
    return None


def stock_manifest():
    """The base manifest, read once per base; an unreadable one is re-read only when its file changes."""
    global _manifest
    version = base_version()
    roots = active_roots()
    if isinstance(_manifest[1], Manifest) and _manifest[0][0] == (version, roots):
        return _manifest[1]
    path = source_path(version, MANIFEST_NAME)
    current = signature(path)
    if current is None:
        raise StockError(f"缺少原始热更新清单 {version}/{MANIFEST_NAME}。")
    key = ((version, roots), current)
    if _manifest[0] != key:
        try:
            data = json.loads(path.read_bytes())
            problem = manifest_problem(data, version)
            result = StockError(problem) if problem else Manifest(data)
        except (OSError, ValueError):
            result = StockError("无法读取原始热更新清单。")
        _manifest = (key, result)
    if isinstance(_manifest[1], StockError):
        raise_again(_manifest[1])
    return _manifest[1]


def base_banners():
    """Lower-case pool ids whose banner is in the base manifest; empty while the manifest is unusable."""
    try:
        banners = stock_manifest().banners
    except StockError as error:
        log_off("gacha-base", str(error))
        return frozenset()
    return banners


def manifest_entry(name):
    manifest = stock_manifest()
    if name in manifest.duplicates:
        raise StockError(f"原始热更新清单中的 {name} 不唯一。")
    entry = manifest.entries.get(name)
    if entry is None:
        raise StockError(f"原始热更新清单缺少 {name}。")
    return entry


def matches_entry(data, entry):
    """Size always; the manifest keeps a full md5 only for some entries (the others carry a short hash)."""
    digest = entry.get("md5")
    return len(data) == entry.get("abSize") and (
        not isinstance(digest, str) or len(digest) != 32 or md5(data).hexdigest() == digest
    )


def read_member_checked(path, name):
    """Bundle bytes of `name` from a local archive, checked against the manifest size and, when it has one, md5."""
    entry = manifest_entry(name)
    try:
        with ZipFile(path) as archive:
            data = archive.read(name)
    except FileNotFoundError as error:
        raise StockError(f"缺少原始资源 {path.name}。") from error
    except (BadZipFile, KeyError, OSError) as error:
        raise StockError(f"无法读取原始资源 {path.name}。") from error
    if not matches_entry(data, entry):
        raise StockError(f"原始资源与热更新清单不符：{path.name}。")
    return data


def local_path(name):
    return source_path(base_version(), get_asset_filename(name))


def read_stock_bundle(name):
    return read_member_checked(local_path(name), name)


class StockIndex:
    def __init__(self, raw, entry_name, digest):
        self.name = entry_name
        self.md5 = digest
        self.sha256 = sha256(raw).hexdigest()
        data = raw[PAYLOAD_OFFSET:]
        try:
            _, bundles, assets = read_index(data)
            self.names = [string(data, field(data, row, 0)) for row in bundles]
            self.direct = [
                [uint(data, pos) for pos in vector_slots(data, field(data, row, 3))] for row in bundles
            ]
            self.addresses = defaultdict(set)
            for row in assets:
                path = string(data, field(data, row, 0))
                if path.startswith(ADDRESS_PREFIXES):
                    self.addresses[path].add(uint(data, field(data, row, 1)))
        except PARSE_ERRORS as error:
            raise StockError(f"无法解析原始资源索引 {get_asset_filename(entry_name)}。") from error
        self._logical = None
        self._cabs = {}
        self._candidates = None
        self._scripts = None
        self._common = None
        self._located = {}

    def locate(self, kind):
        if kind not in self._located:
            pattern = re.compile(ASSET_PATTERNS[kind])
            numbers = {n for path, found in self.addresses.items() if pattern.fullmatch(path) for n in found}
            if len(numbers) != 1:
                raise StockError(f"资源索引中找不到唯一的{ASSET_LABELS[kind]}资源。")
            self._located[kind] = self.names[next(iter(numbers))]
        return self._located[kind]

    def by_logical(self, value):
        if self._logical is None:
            groups = defaultdict(list)
            for name in self.names:
                groups[logical_name(name)].append(name)
            self._logical = groups
        found = self._logical.get(value, ())
        if len(found) != 1:
            raise StockError(f"资源索引中找不到唯一的依赖资源 {value}。")
        return found[0]

    def banner_numbers(self):
        pool_ids = {pool_id.lower() for pool_id in pool_id_set()}
        return [
            number for number, name in enumerate(self.names)
            if (match := BANNER.fullmatch(name)) and match[1] in pool_ids
        ]

    def anon_candidates(self):
        """Anonymous bundles that every base banner depends on directly."""
        if self._candidates is None:
            banners = self.banner_numbers()
            if not banners:
                raise StockError("资源索引中没有当前版本的寻访预制体。")
            sets = ({n for n in self.direct[b] if self.names[n].startswith("anon/")} for b in banners)
            self._candidates = sorted(self.names[n] for n in set.intersection(*sets))
        return self._candidates

    def scripts_name(self):
        """The shared script bundle: the common anonymous banner dependency with the most dependents."""
        if self._scripts is None:
            candidates = self.anon_candidates()
            dependents = Counter(n for row in self.direct for n in row)
            number = {name: i for i, name in enumerate(self.names)}
            ranked = sorted(((dependents[number[name]], name) for name in candidates), reverse=True)
            if not ranked or (len(ranked) > 1 and ranked[0][0] == ranked[1][0]):
                raise StockError("资源索引中找不到唯一的寻访脚本资源。")
            self._scripts = ranked[0][1]
        return self._scripts

    def common_name(self):
        """The shared banner dependency other than the script bundle; it must be the only one."""
        if self._common is None:
            scripts = self.scripts_name()
            others = [name for name in self.anon_candidates() if name != scripts]
            if len(others) != 1:
                raise StockError("资源索引中找不到唯一的寻访公共依赖资源。")
            self._common = others[0]
        return self._common

    def config_name(self):
        """The anonymous bundle of the client's start-up config."""
        found = self.addresses.get(CONFIG_ADDRESS, ())
        if len(found) != 1:
            raise StockError("资源索引中找不到唯一的启动配置资源。")
        return self.names[next(iter(found))]

    def cab_of(self, name):
        """Internal CAB of a local base bundle, cached per file signature (a failure too)."""
        key = (name, signature(local_path(name)))
        if key not in self._cabs:
            from .gacha_bundle import bundle_cab

            self._cabs = {old: value for old, value in self._cabs.items() if old[0] != name}
            try:
                self._cabs[key] = bundle_cab(read_stock_bundle(name)), None
            except StockError as error:
                self._cabs[key] = None, str(error)
        found, problem = self._cabs[key]
        if problem is not None:
            raise StockError(problem)
        return found

    def resolve_cab(self, cab):
        """Base bundle of a shared banner dependency, by role; confirmed by its CAB when the bundle is local."""
        role = SHARED_BANNER_CABS.get(cab)
        if role is None:
            raise StockError(f"资源索引不认识依赖资源 {cab}。")
        name = self.scripts_name() if role == "scripts" else self.common_name()
        if signature(local_path(name)) is not None and (found := self.cab_of(name)) != cab:
            raise StockError(f"资源索引中的依赖资源 {get_asset_filename(name)} 是 {found}，应为 {cab}。")
        return name


def read_index_raw(entry_name, entry):
    """The base idx bytes from the local archive, checked against the manifest entry."""
    path = local_path(entry_name)
    try:
        with ZipFile(path) as archive:
            raw = archive.read(entry_name)
    except FileNotFoundError as error:
        raise StockError(f"缺少原始资源索引 {path.name}。") from error
    except (BadZipFile, KeyError, OSError) as error:
        raise StockError(f"无法读取原始资源索引 {path.name}。") from error
    if not matches_entry(raw, entry):
        raise StockError(f"原始资源索引与热更新清单不符：{path.name}。")
    return raw


def stock_index():
    """The parsed base idx, once per manifest md5; a failure is kept until the idx file or the manifest changes."""
    global _index
    entry_name = stock_manifest().index_name
    entry = manifest_entry(entry_name)
    key = (base_version(), entry.get("md5"))
    if _index[0] != key or (isinstance(_index[1], StockError) and _index[2] != signature(local_path(entry_name))):
        current = signature(local_path(entry_name))
        try:
            result = StockIndex(read_index_raw(entry_name, entry), entry_name, entry["md5"])
        except StockError as error:
            result = error
        _index = (key, result, current)
    if isinstance(_index[1], StockError):
        raise_again(_index[1])
    return _index[1]


def stock_index_raw():
    """The idx bytes again for a merge, checked against the manifest entry."""
    index = stock_index()
    return read_index_raw(index.name, manifest_entry(index.name))


def entry_name(kind):
    """Base bundle name of an overlay target: gacha, shop, stage, crisis, hub or scripts. None if unlocated."""
    try:
        index = stock_index()
        return index.scripts_name() if kind == "scripts" else index.locate(kind)
    except StockError:
        return None


def asset_filename(kind):
    name = entry_name(kind)
    return get_asset_filename(name) if name is not None else None


def pool_id_set():
    from ..const.filepath import GACHA_TABLE

    return frozenset(row["gachaPoolId"] for _, row in const_json_loader[GACHA_TABLE]["gachaPoolClient"])


def memoized(item, paths, derive):
    """Run `derive` once per change of the base files named by `paths`; errors are kept too."""
    key = (stock_manifest().index_name, base_version(), tuple(signature(path) for path in paths))
    cached = _memo.get(item)
    if cached is None or cached[0] != key:
        try:
            cached = (key, derive(), None)
        except StockError as error:
            cached = (key, None, error)
        _memo[item] = cached
    if cached[2] is not None:
        raise_again(cached[2])
    return cached[1]


def log_off(item, reason):
    """Log each distinct off reason once per base."""
    key = (base_version(), item, reason)
    if key not in _reported:
        _reported.add(key)
        logger.warning("Opening overlay item %s is off: %s", item, reason)


def log_unsupported(item, reason):
    """log_off for a fact of the base tables, which also marks the item for the overview while that base is served."""
    log_off(item, reason)
    _unsupported.setdefault((base_version(), item), {})[reason] = None


def unsupported_items():
    """One overview row per item that log_unsupported has marked on this base."""
    version = base_version()
    return [
        {"id": item, "state": "off", "reason": "".join(tuple(reasons))}
        for (key, item), reasons in sorted(tuple(_unsupported.items())) if key == version
    ]


def unsupported_rows(kind, uses, reason):
    """Overview rows `<kind>:<key>` for keys in use without a rule; `reason` may name {key}, {count} and {first}."""
    return [
        {"id": f"{kind}:{key}", "state": "off", "reason": reason.format(key=key, count=len(users), first=users[0])}
        for key, users in sorted(uses.items(), key=lambda use: str(use[0])) if users
    ]


def log_note(item, message):
    """Log each distinct note once per base."""
    key = (base_version(), item, "note", message)
    if key not in _reported:
        _reported.add(key)
        logger.warning("Opening overlay item %s: %s", item, message)


def evaluate(schedule):
    """Check every item a configured schedule needs.

    Returns (effective schedule, item state function, {item id: reason or None} so far, ids of pools with a shop row).
    """
    from ..const.filepath import GACHA_TABLE
    from . import gacha_bundle, gacha_history, gacha_linkage_asset, gacha_shop_bundle
    from ..gacha import schedule as gacha_schedule
    from ..crisis_v2 import assets as crisis_v2_assets
    from ..quest import weekly_supply
    from ..gacha.schedule import SHOP_CLIENT_TABLE

    checks = {
        "gacha-base": (stock_manifest, ()),
        "gacha-history-index": (stock_index, ("gacha-base",)),
        "gacha-shop": (gacha_shop_bundle.check_shop, ("gacha-history-index",)),
        "gacha-linkage": (gacha_linkage_asset.check, ("gacha-history-index",)),
        "weekly-supply": (weekly_supply.check, ("gacha-history-index",)),
        "crisis-entry": (crisis_v2_assets.check, ("gacha-history-index", "gacha-linkage")),
    }
    states = {}

    def state(item):
        if item not in states:
            check, needs = checks[item]
            reason = next((f"需要 {need}" for need in needs if state(need) is not None), None)
            if reason is None:
                try:
                    check()
                except StockError as error:
                    reason = str(error)
            states[item] = reason
            if reason is not None:
                log_off(item, reason)
        return states[item]

    catalog = gacha_schedule.history_catalog()
    shop_pools = {row["gachaPoolId"] for _, row in const_json_loader[SHOP_CLIENT_TABLE]["ls"]}
    table_pools = gacha_schedule.table_pool_ids()
    effective = {}
    for pool_id, mode in sorted(schedule.items()):
        item = f"gacha-pool:{pool_id}"
        needs = ["gacha-history-index"]
        if mode == "open" and pool_id in gacha_schedule.linkage_native_ui_pools():
            needs.append("gacha-linkage")
        if mode == "open" and pool_id in shop_pools:
            needs.append("gacha-shop")
        reason = next((f"需要 {need}" for need in needs if state(need) is not None), None)
        if reason is None:
            try:
                if pool_id not in table_pools:
                    raise StockError("当前卡池表没有此卡池。")
                if not gacha_schedule.is_schedulable(pool_id):
                    raise StockError("当前版本的热更新清单已不含此卡池的卡面，也没有历史来源。")
                gacha_bundle.check_pool(pool_id, mode)
                if mode == "open" and pool_id in catalog:
                    gacha_history.check_history_pool(pool_id, catalog[pool_id])
                if mode == "open" and pool_id in shop_pools:
                    gacha_shop_bundle.check_pool_row(pool_id)
            except StockError as error:
                reason = str(error)
        states[item] = reason
        if reason is None:
            effective[pool_id] = mode
        else:
            log_off(item, reason)
    return effective, state, states, shop_pools


def effective_schedule(schedule):
    return evaluate(schedule)[0]


def overlay_items(schedule, gate=None):
    """Admin overview rows for a configured schedule, in the frozen order; all off with the gate's reason if any."""
    from ..gacha import schedule as gacha_schedule, supplements
    from ..crisis_v2 import assets as crisis_v2_assets
    from ..quest import weekly_supply

    schedule = gacha_schedule.managed_schedule(schedule)
    roles = []
    if supplements.SUPPLEMENTS in const_json_loader:
        prefix = supplements.ROLE_PREFIX
        roles = sorted(key[len(prefix):] for key, _ in const_json_loader[supplements.SUPPLEMENTS] if key.startswith(prefix))
    if gate:
        ids = ["gacha-base", *(f"gacha-pool:{pool_id}" for pool_id in sorted(schedule))]
        ids += ["gacha-history-index", "gacha-shop", "gacha-linkage", "weekly-supply", "crisis-entry"]
        ids += [f"gacha-supplement:{name}" for name in roles]
        return [{"id": item, "state": "off", "reason": gate} for item in ids]
    managed = active_resources() is not None
    if managed:
        effective = schedule
        shop_pools = gacha_schedule.open_contract_shop_windows(schedule)
    else:
        effective, state, states, shop_pools = evaluate(schedule)
    shop_open = any(mode == "open" and pool_id in shop_pools for pool_id, mode in schedule.items())
    linkage_open = gacha_schedule.needs_linkage_script_asset(schedule)
    crisis = bool(tuple(crisis_v2_assets.SEASONS))
    weekly = weekly_supply.configured()
    needed = {
        "gacha-base": True,
        "gacha-history-index": bool(schedule) or weekly or crisis,
        "gacha-shop": shop_open,
        "gacha-linkage": linkage_open or crisis,
        "weekly-supply": weekly,
        "crisis-entry": crisis,
    }
    rows = [("gacha-base", True)]
    rows += [(f"gacha-pool:{pool_id}", True) for pool_id in sorted(schedule)]
    rows += [(item, needed[item]) for item in ("gacha-history-index", "gacha-shop", "gacha-linkage", "weekly-supply", "crisis-entry")]
    # What a managed publication was built without.
    gaps = {"crisis-entry": crisis_v2_assets.publication_gap()} if managed else {}
    items = []
    for item, is_needed in rows:
        if not is_needed:
            items.append({"id": item, "state": "unused", "reason": None})
            continue
        reason = gaps.get(item) if managed else (states[item] if item in states else state(item))
        items.append({"id": item, "state": "off" if reason else "on", "reason": reason})
    for name in roles:
        item = f"gacha-supplement:{name}"
        reason = supplements.role_state(name, effective)
        if reason:
            log_off(item, reason)
        items.append({"id": item, "state": "off" if reason else "on", "reason": reason})
    return items
