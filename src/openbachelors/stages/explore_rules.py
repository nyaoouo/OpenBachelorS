"""mainline.explore 隐秘战线: the rule sets the administrator can choose from."""
import json
import logging
from pathlib import Path

from ..const.filepath import ACTIVITY_TABLE
from ..util.const_json_loader import ConstJsonLike, const_json_loader
from ..resource.stock_base import log_off

REGISTRY_PATH = "data/opening_explore_rule_sets.json"
RULES_PATH = "data/opening_explore_rules_{}.json"
EXPLORE_RULES_SETTINGS_PATH = Path("admin_data/explore_rules.json")
logger = logging.getLogger(__name__)
_LOADED: dict[str, tuple[dict | None, str | None]] = {}


def _number(value):
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def _plain(value):
    return value.copy() if isinstance(value, ConstJsonLike) else value


def explore_stage_order(table) -> list[str]:
    """Ids of the stages that hold decisions, in stage order."""
    stages = [(row["stageNum"], stage_id) for stage_id, row in table["exploreStageData"].items() if row["eventCount"] > 0]
    return [stage_id for _, stage_id in sorted(stages)]


def _shape_problems(rules) -> list[str]:
    if not isinstance(rules, dict):
        return ["the file is not a JSON object"]
    problems = []
    if rules.get("version") != 1 or type(rules.get("version")) is not int:
        problems.append("version must be 1")
    set_row = rules.get("set")
    if not isinstance(set_row, dict) or not isinstance(set_row.get("id"), str) or not isinstance(set_row.get("name"), str):
        problems.append("set needs a str id and name")
    rate = rules.get("successRate")
    if not (
        isinstance(rate, dict) and rate.get("formula") == "ratio_product" and _number(rate.get("exponent"))
        and rate["exponent"] > 0 and _number(rate.get("floor")) and 0 <= rate["floor"] <= 1
        and _number(rate.get("step")) and 0 < rate["step"] <= 1
    ):
        problems.append("successRate needs formula ratio_product, a positive exponent, a floor in 0..1 and a step in 0..1")
    draw = rules.get("draw")
    if not (
        isinstance(draw, dict) and type(draw.get("eventsPerDraw")) is int and draw["eventsPerDraw"] >= 1
        and isinstance(draw.get("pools"), dict) and isinstance(draw.get("fixed"), list)
        and all(isinstance(pool, list) for pool in draw["pools"].values())
    ):
        problems.append("draw needs eventsPerDraw, pools (lists) and fixed (list)")
    series = rules.get("series")
    if not (isinstance(series, dict) and type(series.get("maxPerDraw")) is int and series["maxPerDraw"] >= 0
            and isinstance(series.get("chains"), list)):
        problems.append("series needs maxPerDraw and chains")
    if not isinstance(rules.get("levels"), dict):
        problems.append("levels must be an object")
    if not isinstance(rules.get("choices"), dict):
        problems.append("choices must be an object")
    return problems


def _chain_problems(rules, stages, events, seen) -> list[str]:
    bad = []
    for chain in rules["series"]["chains"]:
        parts = chain.get("parts") if isinstance(chain, dict) else None
        chance, pity = (chain.get("drawChance"), chain.get("pity")) if isinstance(chain, dict) else (None, None)
        if not (
            isinstance(chain.get("id") if isinstance(chain, dict) else None, str) and isinstance(parts, list) and parts
            and _number(chance) and 0 <= chance <= 1 and "pity" in chain and (pity is None or (type(pity) is int and pity >= 0))
        ):
            bad.append(f"series chain {chain!r:.60}: needs id, drawChance 0..1, pity and parts")
            continue
        last = -1
        for part in parts:
            window = part.get("stages") if isinstance(part, dict) else None
            event_id = part.get("eventId") if isinstance(part, dict) else None
            if (
                not isinstance(event_id, str) or not isinstance(window, list) or not window
                or any(stage not in stages for stage in window)
            ):
                bad.append(f"series {chain['id']}: a part needs an eventId and stages of the table")
                continue
            idx = sorted(stages.index(stage) for stage in window)
            if event_id not in events or event_id in seen or idx[0] < last:
                bad.append(f"series {chain['id']}: part {event_id} is unknown, drawn elsewhere too, or opens before the part ahead of it")
            last = idx[0]
            seen.append(event_id)
    return bad


def _validate(rules, table) -> list[str]:
    problems = _shape_problems(rules)
    if problems:
        return problems
    bad = []
    events, choices, stage_rows = table["exploreEventData"], table["exploreChoiceData"], table["exploreStageData"]
    keys = table["exploreConst"]["choiceValueOrder"]
    if set(rules["choices"]) != set(choices):
        bad.append(f"choices differ from the table: {sorted(set(rules['choices']) ^ set(choices))[:5]}")
    for choice_id, row in rules["choices"].items():
        for part in ("condition", "delta"):
            numbers = row.get(part) if isinstance(row, dict) else None
            if not isinstance(numbers, dict) or set(numbers) != set(keys) or not all(_number(x) and x >= 0 for x in numbers.values()):
                bad.append(f"{choice_id}.{part}: needs one non-negative multiple per value key")
    stages = explore_stage_order(table)
    levels, pools = rules["levels"], rules["draw"]["pools"]
    if set(levels) != set(stages) or set(pools) != set(stages):
        bad.append("levels and draw.pools need exactly the stages that hold decisions")
    for stage_id in stages:
        count = stage_rows[stage_id]["eventCount"]
        level = levels.get(stage_id)
        for part in ("requirement", "gain"):
            numbers = level.get(part) if isinstance(level, dict) else None
            if not isinstance(numbers, list) or len(numbers) != count or not all(_number(x) and x >= 0 for x in numbers):
                bad.append(f"levels.{stage_id}.{part}: needs {count} non-negative numbers (one per decision)")
        pool = pools.get(stage_id, [])
        if (
            not all(isinstance(e, str) for e in pool) or len(set(pool)) != len(pool)
            or len(pool) < rules["draw"]["eventsPerDraw"] or any(e not in events for e in pool)
        ):
            bad.append(f"draw.pools.{stage_id}: unknown or repeated event, or fewer events than one draw shows")
    for fixed in rules["draw"]["fixed"]:
        if not (
            isinstance(fixed, dict) and fixed.get("eventId") in events and fixed.get("stageId") in stages
            and type(fixed.get("nodeIndex")) is int and 0 <= fixed["nodeIndex"] < stage_rows[fixed["stageId"]]["eventCount"]
        ):
            bad.append(f"draw.fixed: {fixed!r:.80}")
    seen = [e for stage_id in stages for e in pools.get(stage_id, ())]
    seen += [f["eventId"] for f in rules["draw"]["fixed"] if isinstance(f, dict) and "eventId" in f]
    bad += _chain_problems(rules, stages, events, seen)
    if set(seen) != set(events):
        bad.append(f"events never drawn: {sorted(set(events) - set(seen))}")
    require = {row["requireEventId"] for _, row in table["exploreTargetData"].items()} - {None}
    finals = {c["parts"][-1]["eventId"] for c in rules["series"]["chains"] if isinstance(c, dict) and c.get("parts")}
    if not require <= finals:
        bad.append(f"a crisis needs an event that closes no series: {sorted(require - finals)}")
    return bad


def validate_rule_set(rules, table=None) -> list[str]:
    """Cross-checks a rule set against fifthAnnivExploreData; returns the problems (empty = fine), never raises."""
    try:
        table = _plain(const_json_loader[ACTIVITY_TABLE]["fifthAnnivExploreData"] if table is None else table)
        return _validate(rules, table)
    except (KeyError, TypeError, AttributeError, ValueError, IndexError) as error:
        return [f"malformed rule set or table: {error!r}"]


def _registry_rows() -> list[dict]:
    """Registry rows with a str id, name and hint, in registry order; [] (reported) when there is no usable registry."""
    try:
        registry = _plain(const_json_loader[REGISTRY_PATH])
    except KeyError:
        log_off("explore:rules", f"registry {REGISTRY_PATH} is missing")
        return []
    except (OSError, ValueError) as error:
        log_off("explore:rules", f"registry {REGISTRY_PATH} cannot be read: {error}")
        return []
    sets = registry.get("sets") if isinstance(registry, dict) else None
    if not isinstance(sets, list):
        log_off("explore:rules", f"registry {REGISTRY_PATH} has no sets list")
        return []
    rows = []
    for row in sets:
        if isinstance(row, dict) and all(isinstance(row.get(key), str) for key in ("id", "name", "hint")):
            rows.append({key: row[key] for key in ("id", "name", "hint")})
        else:
            log_off("explore:rules", f"registry row skipped, it needs a str id, name and hint: {row!r:.80}")
    return rows


def _read_set(set_id: str) -> tuple[dict | None, str | None]:
    path = RULES_PATH.format(set_id)
    try:
        rules = _plain(const_json_loader[path])
    except KeyError:
        return None, f"规则文件 {path} 不存在。"
    except (OSError, ValueError) as error:
        return None, f"规则文件 {path} 无法解析：{error}。"
    problems = validate_rule_set(rules)
    if problems:
        return None, f"规则文件 {path} 未通过校验：{problems[0]}。"
    if rules["set"]["id"] != set_id:
        return None, f"规则文件 {path} 的 set.id 与登记的 id {set_id} 不一致。"
    return rules, None


def load_explore_rule_set(set_id: str) -> dict | None:
    if not isinstance(set_id, str):
        return None
    if set_id in _LOADED:
        return _LOADED[set_id][0]
    if set_id not in [row["id"] for row in _registry_rows()]:
        return None
    _LOADED[set_id] = _read_set(set_id)
    if _LOADED[set_id][0] is None:
        log_off(f"explore:rules/{set_id}", _LOADED[set_id][1])
    return _LOADED[set_id][0]


def explore_rule_set_choices() -> list[dict]:
    choices = []
    for row in _registry_rows():
        available = load_explore_rule_set(row["id"]) is not None
        choices.append({**row, "available": available, "reason": None if available else _LOADED[row["id"]][1]})
    return choices


def default_explore_rule_set_id() -> str | None:
    try:
        registry = _plain(const_json_loader[REGISTRY_PATH])
    except (KeyError, OSError, ValueError):
        return None
    default = registry.get("default") if isinstance(registry, dict) else None
    return default if default in [row["id"] for row in _registry_rows()] else None


def _fallback_set_id() -> str | None:
    default = default_explore_rule_set_id()
    if default is not None and load_explore_rule_set(default) is not None:
        return default
    return next((row["id"] for row in _registry_rows() if load_explore_rule_set(row["id"]) is not None), None)


def active_explore_rule_set_id() -> str | None:
    try:
        settings = json.loads(EXPLORE_RULES_SETTINGS_PATH.read_bytes())
    except FileNotFoundError:
        return _fallback_set_id()
    except (OSError, ValueError) as error:
        logger.warning("Could not load the 隐秘战线 rule-set setting: %s", error)
        return _fallback_set_id()
    if not isinstance(settings, dict) or not isinstance(settings.get("set"), str):
        logger.warning("The 隐秘战线 rule-set setting must be an object with a str set field")
        return _fallback_set_id()
    if load_explore_rule_set(settings["set"]) is None:
        log_off("explore:rules/active", f"the selected set {settings['set']!r} is unknown or unavailable, using the default")
        return _fallback_set_id()
    return settings["set"]
