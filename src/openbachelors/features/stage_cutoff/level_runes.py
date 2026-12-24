from collections import OrderedDict
from collections.abc import Iterable, Mapping
from functools import cache, reduce
from hashlib import sha256
import logging
from operator import or_
import re
from threading import Lock
from time import perf_counter

from ...resource import level_data
from ...util import startup_progress
from ...resource.patch import BundleCompiler, ResourcePatchError

COMPILER_ID = "stage-cutoff-level-runes"
MARKER = "obs_stage_cutoff"
RUNE_KEY = "char_exclude"
LIST_KEY = "char"
ID = re.compile(r"[0-9A-Za-z_]+")
UNREADABLE = "资源包无法解析"
MISSING = "缺少关卡"
DUPLICATE = "关卡重名"
UNSUPPORTED = "关卡格式不支持"
BAD_KEY = "关卡编辑键无效"
REPEATED = "同一关卡重复编辑"
BAD_LIST = "干员列表无效"
MEMO_MEMBERS = 8
logger = logging.getLogger(__name__)
_memo = OrderedDict()  # member sha256 -> {name: (reason, marked text)}; strings only, never a decoded level
_memo_lock = Lock()


@cache
def _masks():
    professions = reduce(or_, level_data.enum_members("ProfessionCategory").values())
    return level_data.enum_members("Difficulty")["ALL"], professions, level_data.enum_members("BuildableType")["ALL"]


def _valid_list(value):
    if type(value) is not str:
        return False
    parts = value.split("|")
    return all(ID.fullmatch(part) for part in parts) and parts == sorted(set(parts))


def _rune(text):
    difficulty, professions, buildable = _masks()
    return {
        "difficultyMask": difficulty,
        "key": RUNE_KEY,
        "professionMask": professions,
        "buildableMask": buildable,
        "blackboard": [{"key": LIST_KEY, "value": 0.0, "valueStr": text}, {"key": MARKER, "value": 1.0}],
    }


def _is_marked(rune):
    return any(entry.get("key") == MARKER for entry in rune.get("blackboard", ()))


def _marked_text(level):
    for rune in level.get("runes", ()):
        if _is_marked(rune):
            return next((e.get("valueStr", "") for e in rune.get("blackboard", ()) if e.get("key") == LIST_KEY), "")
    return None


def _with_rune(level, text):
    runes = [rune for rune in level.get("runes", ()) if not _is_marked(rune)]
    if text is not None:
        runes.append(_rune(text))
    edited = dict(level)
    if runes or "runes" in edited:
        edited["runes"] = runes
    return edited


def _read(member):
    try:
        return level_data.read_levels(member)
    except level_data.LevelDataError as error:
        raise ResourcePatchError(f"{UNREADABLE}：{error}") from None


def _problem(levels, name):
    asset = levels.get(name) if type(name) is str else None
    if asset is None:
        return MISSING, None
    if asset.problem == "duplicate":
        return DUPLICATE, None
    if asset.problem is not None:
        return UNSUPPORTED, None
    try:
        return None, level_data.decode(asset.flatbuffer)
    except level_data.LevelDataError:
        return UNSUPPORTED, None


def _decoded(levels, name):
    reason, level = _problem(levels, name)
    if reason is not None:
        raise ResourcePatchError(f"{reason}：{name}")
    return levels[name], level


def _log(action, count, start):
    logger.info("stage-cutoff level runes %s: %d levels in %.2f s", action, count, perf_counter() - start)


def _member_key(member):
    return sha256(member if type(member) is bytes else bytes(member)).hexdigest()


def _recall(member):
    if not isinstance(member, (bytes, bytearray, memoryview)):
        return None
    with _memo_lock:
        return _memo.get(_member_key(member))


def _remember(member, found):
    key = _member_key(member)
    with _memo_lock:
        held = _memo.pop(key, {})
        _memo[key] = {**held, **found}
        while len(_memo) > MEMO_MEMBERS:
            _memo.popitem(last=False)


def inspect(member: bytes, names: Iterable[str]) -> dict[str, str | None]:
    start = perf_counter()
    names = list(names)
    try:
        levels = level_data.read_levels(member)
    except level_data.LevelDataError:
        levels = None
    result, found = {}, {}
    for name in names:
        reason, level = (UNREADABLE, None) if levels is None else _problem(levels, name)
        try:
            result[name] = reason
        except TypeError:
            continue  # an unhashable name cannot key the result
        if levels is not None and type(name) is str:
            found[name] = (reason, None if level is None else _marked_text(level))
        startup_progress.tick()
    if levels is not None:
        _remember(member, found)
    _log("inspect", len(names), start)
    return result


def _edit_levels(member, edits):
    start = perf_counter()
    levels = _read(member)
    payloads = {}
    for name, text in edits.items():
        asset, level = _decoded(levels, name)
        try:
            payloads[name] = asset.header + level_data.encode(_with_rune(level, text))
        except level_data.LevelDataError as error:
            raise ResourcePatchError(f"关卡无法编码：{name}：{error}") from None
        startup_progress.tick()
    try:
        output = level_data.write_levels(member, payloads)
    except level_data.LevelDataError as error:
        raise ResourcePatchError(f"关卡包无法写入：{error}") from None
    _log("apply", len(edits), start)
    return output


def _name_of(key):
    if type(key) is not tuple or len(key) != 1 or type(key[0]) is not str:
        raise ResourcePatchError(f"{BAD_KEY}：{key!r}")
    return key[0]


def _read_fields(bundle, member, keys):
    start = perf_counter()
    keys = tuple(keys)
    held = _recall(member)
    levels = _read(member) if held is None else None
    result = {}
    for key in keys:
        name = _name_of(key)
        if held is not None and name in held:
            reason, text = held[name]
            if reason is not None:
                raise ResourcePatchError(f"{reason}：{name}")
        else:
            levels = _read(member) if levels is None else levels
            text = _marked_text(_decoded(levels, name)[1])
        result[key] = text
        startup_progress.tick()
    _log("read", len(keys), start)
    return result


def _apply(bundle, member, edits):
    planned = {}
    for edit in edits:
        name = _name_of(edit.key)
        if name in planned:
            raise ResourcePatchError(f"{REPEATED}：{name}")
        if edit.value is not None and not _valid_list(edit.value):
            raise ResourcePatchError(f"{BAD_LIST}：{name}")
        planned[name] = edit.value
    return _edit_levels(member, planned)


def compiler() -> BundleCompiler:
    return BundleCompiler("1", _read_fields, _apply)


def edit_member(member: bytes, plan: Mapping[str, str]) -> bytes | None:
    for name, text in plan.items():
        if type(name) is not str or not _valid_list(text):
            raise ResourcePatchError(f"{BAD_LIST}：{name!r}")
    try:
        present = level_data.read_levels(member).keys() & plan.keys()
    except level_data.LevelDataError:
        return None  # not a level bundle: nothing planned can be in it
    if not present:
        return None
    return _edit_levels(member, {name: plan[name] for name in plan if name in present})


def marked_list(member: bytes, name: str) -> str | None:
    return _marked_text(_decoded(_read(member), name)[1])
