"""The numbers of a play mode as rows of data: those all seasons share, replaced row by row by those of one season.

A tier (档位) changes single values of either layer, never one from an official text or PRTS. The rows of an
investigation (深入调查) replace those of its season and of the tier.
"""
import json
import re
from collections.abc import Mapping, Sequence
from contextvars import ContextVar
from functools import cache
from math import inf
from types import MappingProxyType
from typing import NamedTuple

from ..resource.stock_base import log_off
from ..util.const_json_loader import const_json_loader


RUN_ECONOMY_DIR = "data/run_economy/"
SHARED = "shared"
TIERS = "tiers"
TIER_FILE = "tier_"
PRESET_FILE = "_investigations"
FIELDS = ("value", "source", "about", "note")
_SOURCE = re.compile(r"official\b|prts\b|local\b|observed\b.*\bn(=\d| unknown\b)")
# The highest number a key may hold, by its last word; none of these goes below 0.
_HIGHEST = {"percent": 100, "chance": 1, "weights": inf, "rarity": inf}
_BOUND = ContextVar("run_economy", default=None)


class EconomyError(ValueError):
    """A broken row, told as "<file>: <key>: <reason>"."""


class Row(NamedTuple):
    value: object
    source: str
    layer: str  # "shared", the id of the season or investigation; "tier_<id>/" stands before it for a value of a tier


def bind_economy(mode: str, season: str, find_tier=lambda: None, find_preset=lambda: None) -> None:
    """Serve the numbers of this request; the two give its tier and its investigation or None at each read."""
    _BOUND.set((mode, season, find_tier, find_preset))


def economy(key: str):
    """The value of `key`, always a literal, for the bound run."""
    bound = _BOUND.get()
    if bound is None or not bound[1]:
        raise LookupError(f"{key} read without a run; use economy_values(mode, season) there")
    mode, season, find_tier, find_preset = bound
    return economy_values(mode, season, find_tier(), find_preset())[key]


@cache
def economy_values(mode: str, season: str, tier: str | None = None, preset: str | None = None) -> Mapping[str, object]:
    """All values of a season, for code reached without a run; an unavailable tier gives the default ones."""
    return MappingProxyType({key: row.value for key, row in economy_rows(mode, season, tier, preset).items()})


def floor_value(row: Sequence, floor: int):
    """The entry of a floor in a row by floor; the last entry holds for deeper floors."""
    return row[min(floor, len(row)) - 1]


def check_economies() -> None:
    """Load every season, so that a broken row stops the start and not the first run; a broken tier is only logged."""
    seasons = economy_seasons()
    if not seasons:
        raise EconomyError(f"{RUN_ECONOMY_DIR}: -: no file")
    for mode, ids in seasons.items():
        if _path(mode, SHARED) not in const_json_loader:
            raise EconomyError(f"{_path(mode, SHARED)}: -: missing")
        for season in (SHARED, *ids):
            economy_values(mode, season)
        for season in preset_seasons(mode):
            preset_rows(mode, season)
        tier_choices(mode)


def economy_seasons() -> dict[str, list[str]]:
    """{mode: its seasons with a file of their own}."""
    seasons = {}
    for path in sorted(const_json_loader.const_json_dict):
        if path.startswith(RUN_ECONOMY_DIR):
            mode, _, layer = path.removeprefix(RUN_ECONOMY_DIR).removesuffix(".json").partition("/")
            ids = seasons.setdefault(mode, [])
            if layer not in (SHARED, TIERS) and not layer.startswith(TIER_FILE) and not layer.endswith(PRESET_FILE):
                ids.append(layer)
    return seasons


def preset_seasons(mode: str) -> list[str]:
    """The seasons with rows of investigations."""
    folder, ending = f"{RUN_ECONOMY_DIR}{mode}/", f"{PRESET_FILE}.json"
    return [
        path.removeprefix(folder).removesuffix(ending)
        for path in sorted(const_json_loader.const_json_dict) if path.startswith(folder) and path.endswith(ending)
    ]


@cache
def economy_rows(mode: str, season: str, tier: str | None = None, preset: str | None = None) -> Mapping[str, Row]:
    """The rows of a season, the shared ones first; those of "shared" alone for SHARED."""
    if preset is not None:
        return MappingProxyType({**economy_rows(mode, season, tier), **preset_rows(mode, season).get(preset, {})})
    if tier is not None:
        rows, changes = economy_rows(mode, season), tier_changes(mode, tier)[0] or {}
        # The shared part of a tier never reaches a row which the season has for itself.
        shared = {key: row for key, row in changes.get(SHARED, {}).items() if rows[key].layer == SHARED}
        return MappingProxyType({**rows, **shared, **changes.get(season, {})})
    if season == SHARED:
        path = _path(mode, SHARED)
        return MappingProxyType({key: _read_row(path, key, row, SHARED) for key, row in _read(path).items()})
    shared, path = economy_rows(mode, SHARED), _path(mode, season)
    own = {key: _read_row(path, key, row, season, shared) for key, row in _read(path).items()}
    return MappingProxyType({**shared, **own})


@cache
def preset_rows(mode: str, season: str) -> Mapping[str, Mapping[str, Row]]:
    """{investigation: the rows it replaces} of a season."""
    path = _path(mode, season + PRESET_FILE)
    presets = _read(path)
    rows, shared, found = economy_rows(mode, season), economy_rows(mode, SHARED), {}
    for preset, changes in presets.items():
        if not isinstance(changes, dict):
            raise EconomyError(f"{path}: {preset}: not a table of rows")
        for key, row in changes.items():
            if problem := _preset_problem(key, row, rows, shared):
                raise EconomyError(f"{path}: {preset}: {key}: {problem}")
        found[preset] = {key: Row(_freeze(row["value"]), row["source"], preset) for key, row in changes.items()}
    return MappingProxyType(found)


def _preset_problem(key, row, rows, shared):
    """What is wrong with a row an investigation puts in place of the one in `rows`, None when nothing is."""
    if key not in rows:
        return "unknown key: neither shared.json nor the season has it"
    if isinstance(row, dict) and "about" in row:
        return "`about` belongs to the row which defines the key"
    if problem := _row_problem(key, row, rows):
        return problem
    return value_problem(key, _freeze(row["value"]), *(layer[key].value for layer in (rows, shared) if key in layer))


def tier_choices(mode: str) -> list[dict]:
    """The tiers of a mode in the order of their file, the default first, each with why it is unavailable or None."""
    reasons = {row["id"]: tier_changes(mode, row["id"])[1] for row in _tier_list(mode)}
    return [{**row, "available": reasons[row["id"]] is None, "reason": reasons[row["id"]]} for row in _tier_list(mode)]


@cache
def tier_changes(mode: str, tier: str) -> tuple[dict[str, dict[str, Row]] | None, str | None]:
    """({"shared" or a season: its changed rows}, None), or (None, why the tier is unavailable), logged once."""
    ids, path = [row["id"] for row in _tier_list(mode)], _path(mode, TIER_FILE + tier)
    if tier in ids[:1]:
        return {}, None
    if tier not in ids:
        reason = f"{_path(mode, TIERS)} 中没有这个档位。"
    elif path not in const_json_loader:
        reason = f"档位文件 {path} 不存在。"
    else:
        try:
            return _read_tier(mode, tier, path), None
        except (EconomyError, OSError) as error:
            reason = f"档位文件未通过校验：{error}。"
    log_off(f"run-economy:{mode}/{tier}", reason)
    return None, reason


@cache
def _tier_list(mode):
    """The rows of tiers.json; none, which is logged, when one of them is broken, since the first is the default."""
    path = _path(mode, TIERS)
    if path not in const_json_loader:
        return []
    try:
        tiers = const_json_loader[path].copy()
    except (OSError, ValueError) as error:
        log_off(f"run-economy:{mode}", f"档位列表 {path} 无法解析：{error}。")
        return []
    if (
        isinstance(tiers, list)
        and all(isinstance(row, dict) and set(row) == {"id", "name", "hint"} for row in tiers)
        and all(_is_text(text) for row in tiers for text in row.values())
        and len({row["id"] for row in tiers}) == len(tiers)
    ):
        return tiers
    log_off(f"run-economy:{mode}", f"档位列表 {path} 的每一行都需要 id、name 和 hint，且 id 不能重复。")
    return []


def _read_tier(mode, tier, path):
    parts = _read(path)
    if unknown := [part for part in parts if part not in (SHARED, "seasons")]:
        raise EconomyError(f"{path}: {unknown[0]}: unknown part; a tier has shared and seasons")
    seasons = parts.get("seasons", {})
    if not isinstance(seasons, dict):
        raise EconomyError(f"{path}: seasons: not a table of seasons")
    if unknown := [season for season in seasons if season not in economy_seasons()[mode]]:
        raise EconomyError(f"{path}: {unknown[0]}: unknown season: it has no file")
    shared, changes = economy_rows(mode, SHARED), {}
    for layer, values in ((SHARED, parts.get(SHARED, {})), *seasons.items()):
        if not isinstance(values, dict):
            raise EconomyError(f"{path}: {layer}: not a table of values")
        rows = economy_rows(mode, layer)
        for key, value in values.items():
            if problem := _tier_problem(key, value, rows, shared):
                raise EconomyError(f"{path}: {layer}: {key}: {problem}")
        changes[layer] = {key: Row(_freeze(value), "local", f"{TIER_FILE}{tier}/{layer}") for key, value in values.items()}
    return changes


def _tier_problem(key, value, rows, shared):
    """What is wrong with a value a tier puts in place of the one in `rows`, None when nothing is."""
    if key not in rows:
        return "unknown key"
    if rows[key].source.startswith(("official", "prts")):
        return f"no tier may change this value, its source is {rows[key].source}"
    if not _is_value(value) or isinstance(value, dict) and "value" in value:
        return "a bare number, text, list or table expected"
    return value_problem(key, _freeze(value), *(layer[key].value for layer in (rows, shared) if key in layer))


def _path(mode, layer):
    return f"{RUN_ECONOMY_DIR}{mode}/{layer}.json"


def _read(path):
    """The rows of a file as written, {} without the file; json alone would keep the last of two equal keys."""
    def table(pairs):
        found = {}
        for key, item in pairs:
            if key in found:
                raise EconomyError(f"{path}: {key}: second definition in this file")
            found[key] = item
        return found

    if path not in const_json_loader:
        return {}
    try:
        with open(const_json_loader[path].filepath, encoding="utf-8") as file:
            rows = json.load(file, object_pairs_hook=table)
    except (json.JSONDecodeError, UnicodeDecodeError) as error:
        raise EconomyError(f"{path}: -: broken JSON: {error}") from error
    if not isinstance(rows, dict):
        raise EconomyError(f"{path}: -: not a table of rows")
    return rows


def _read_row(path, key, row, layer, shared=None):
    """The checked row; `shared` holds the rows below a season."""
    problem = _row_problem(key, row, shared)
    if problem is None:
        value = _freeze(row["value"])
        problem = value_problem(key, value, *([shared[key].value] if shared and key in shared else []))
    if problem is not None:
        raise EconomyError(f"{path}: {key}: {problem}")
    return Row(value, row["source"], layer)


def _row_problem(key, row, shared):
    """What is wrong with the fields of a row, None when nothing is."""
    if not isinstance(row, dict):
        return "not a row with value, source and about"
    if unknown := [field for field in row if field not in FIELDS]:
        return f"unknown field {unknown[0]}"
    if shared is not None and "about" in row and key in shared:
        return "second definition: shared.json defines it; without `about` this row replaces the shared value"
    if shared is not None and "about" not in row and key not in shared:
        return "unknown key: shared.json has none; a key of the season's own needs `about`"
    if (shared is None or key not in shared) and not _is_text(row.get("about")):
        return "missing `about`"
    if not _is_text(row.get("source")):
        return "missing `source`"
    if not _SOURCE.match(row["source"]):
        return "`source` must begin with official, prts, local or observed, the last with n=<number> or n unknown"
    if "value" not in row:
        return "missing `value`"
    if not _is_value(row["value"]):
        return "`value` may hold numbers, texts, lists and tables only"
    return None


def _is_text(value):
    return isinstance(value, str) and bool(value.strip())


def _is_value(value):
    if isinstance(value, (dict, list)):
        return all(map(_is_value, _items(value)))
    return isinstance(value, (int, float, str)) and not isinstance(value, bool)


def _items(value):
    """What a list or table holds; nothing for a number or text."""
    if isinstance(value, Mapping):
        return tuple(value.values())
    return tuple(value) if isinstance(value, (list, tuple)) else ()


def _freeze(value):
    """Lists as tuples, tables read-only, with int keys where all keys are digits."""
    if isinstance(value, dict):
        digits = all(key.isdecimal() for key in value)
        return MappingProxyType({int(key) if digits else key: _freeze(item) for key, item in value.items()})
    return tuple(map(_freeze, value)) if isinstance(value, list) else value


def value_problem(key, value, *defaults):
    """What is wrong with a frozen value of `key` that replaces one like `defaults`, None when nothing is."""
    word = re.split(r"[._]", key)[-1]
    numbers = _numbers(value)
    if defaults and (problem := _shape_problem(value, defaults)):
        return problem
    if word in _HIGHEST:
        if outside := [number for number in numbers if not 0 <= number <= _HIGHEST[word]]:
            limit = "below 0" if _HIGHEST[word] == inf else f"outside 0 to {_HIGHEST[word]}"
            return f"{outside[0]} is {limit}"
    elif defaults and min(numbers, default=0) < 0 <= min(_numbers(defaults), default=0):
        return f"{min(numbers)} is negative, the value it replaces is not"
    if word in ("weights", "rarity") and _is_dead(value):
        return "no positive weight"
    if word == "rarity" and any(isinstance(number, float) for number in numbers):
        return "weights of rarities are whole numbers"
    return None


def _numbers(value):
    if isinstance(value, (int, float)):
        return [value]
    return [number for item in _items(value) for number in _numbers(item)]


def _is_dead(value):
    """Whether a table of weights, at any depth, holds numbers and none above 0."""
    items = _items(value)
    if items and all(isinstance(item, (int, float)) for item in items):
        return max(items) <= 0
    return any(map(_is_dead, items))


def _kind(value):
    if isinstance(value, Mapping):
        return "table"
    if isinstance(value, tuple):
        return "list"
    return "text" if isinstance(value, str) else "number"


def _shape_problem(value, samples):
    """How `value` differs in type or shape from `samples`, the values at its place in the default; none allow any."""
    kind = _kind(value)
    alike = [sample for sample in samples if _kind(sample) == kind]
    if samples and not alike:
        return f"{_kind(samples[0])} expected, not {json.dumps(value, default=dict, ensure_ascii=False)}"
    if kind == "number":
        if isinstance(value, float) and samples and all(isinstance(sample, int) for sample in alike):
            return f"whole number expected, not {value}"
        return None
    if kind == "text":
        return None
    places = value.items() if kind == "table" else enumerate(value)
    if any(len(set(map(_kind, _items(sample)))) > 1 for sample in alike):
        # Unlike elements make a record: every place has its own meaning.
        size = {len(sample) for sample in alike}
        if len(value) not in size:
            return f"{kind} with {min(size)} elements expected, not {len(value)}"
        for place, item in places:
            below = [
                sample[place] for sample in alike if (place in sample if kind == "table" else place < len(sample))
            ]
            if not below:
                return f"unknown element {place}"
            if problem := _shape_problem(item, below):
                return problem
        return None
    if kind == "table":
        names = {type(name) for sample in alike for name in sample}
        if wrong := [name for name in value if names and type(name) not in names]:
            return f"{'number' if int in names else 'name'} expected as key, not {wrong[0]}"
    below = [item for sample in alike for item in _items(sample)]
    return next((problem for _, item in places if (problem := _shape_problem(item, below))), None)
