"""The 评喻 of a won battle: one registered entry per condition of the season catalogues."""
from collections import Counter
from collections.abc import Callable
from dataclasses import dataclass

from ..const.filepath import CHAR_PATCH_TABLE
from ..util.const_json_loader import const_json_loader
from ..medals.activity_battle import simple_token_count
from ..medals.battle_rules.enemy_kills import enemy_counters, kill_total
from ..char_build.equipment import NON_OPERATOR_PROFESSIONS, battle_member_definition, opening_battle_stats
from ..registry import Entry, Registry
from ..resource.stock_base import log_unsupported


@dataclass(frozen=True)
class CommentRun:
    """What a won battle shows the conditions."""

    score: list  # per dimension
    slots: frozenset  # chosen node ids
    professions: Counter  # squad and support, by profession
    deployments: Counter | None  # operator spawns by id; None when the report cannot prove them
    events: dict | None  # extraBattleInfo of the report
    enemies: Counter  # (enemy id, counter name, isInvalidKilled)


@dataclass(frozen=True, kw_only=True)
class CommentCondition(Entry):
    """A condition of the season catalogues; `id` is its name there."""

    met: Callable[..., bool]  # at the settlement of a won battle: (run, *paramList of the comment)


def _squad_professions(members, assist):
    if not isinstance(members, list):
        return Counter()
    # A support can identify the selected form directly. Count each underlying operator once.
    base_ids = {
        form: char_id
        for char_id, info in const_json_loader[CHAR_PATCH_TABLE]["infos"]
        for _, form in info["tmplIds"]
    }
    operators = {}
    for member in [*members, assist]:
        if not isinstance(member, dict):
            continue
        char_id = member.get("charId")
        if not isinstance(char_id, str):
            continue
        base_id = base_ids.get(char_id, char_id)
        form = member.get("currTmplId") or member.get("templateId") or member.get("currentTmpl") or char_id
        if base_id in operators or not isinstance(form, str) or base_ids.get(form, form) != base_id:
            continue
        definition = battle_member_definition(form)
        if definition is not None:
            operators[base_id] = definition["profession"]
    return Counter(operators.values())


def _operator_deployments(rows):
    if not isinstance(rows, list):
        return None
    deployments = Counter()
    for row in rows:
        key = row.get("Key") if isinstance(row, dict) else None
        if not isinstance(key, dict) or "counterType" not in key:
            return None
        counter = key["counterType"]
        if type(counter) is int:
            counter = {0: "SPAWN", 1: "DEAD", 2: "WITHDRAW"}.get(counter)
        if counter in ("DEAD", "WITHDRAW"):
            continue
        if counter != "SPAWN":
            return None
        char_id = key.get("charId")
        actor = battle_member_definition(char_id)
        amount = row.get("Value")
        if actor is None or type(amount) is not int or amount < 0:
            return None
        if actor["profession"] not in NON_OPERATOR_PROFESSIONS:
            deployments[char_id] += amount
    return deployments or None


def _has_deployment_cost(events, deployments, threshold):
    if not isinstance(events, dict) or deployments is None:
        return False
    for key, count in events.items():
        if not isinstance(key, str) or type(count) is not int or count <= 0:
            continue
        fields = key.split(",")
        if len(fields) != 4:
            continue
        category, char_id, attribute, cost = fields
        if (
            category != "ATTRIBUTE" or attribute != "COST" or deployments[char_id] <= 0
            or not cost.isascii() or not cost.isdecimal()
        ):
            continue
        try:
            paid_cost = int(cost)
        except ValueError:
            continue
        if paid_cost >= threshold:
            return True
    return False


def _dimension_score(run, dimensions, threshold):
    return sum(run.score[int(index)] for index in dimensions.split(";")) >= int(threshold)


def _squad_profession(run, profession, threshold):
    return run.professions[profession] >= int(threshold)


def _deployed_more(run, threshold):
    return run.deployments is not None and sum(run.deployments.values()) >= int(threshold)


def _deployed_less(run, threshold):
    return run.deployments is not None and sum(run.deployments.values()) < int(threshold)


def _event_count(run, token):
    # The client writes a counter only when its event happens, so a full report without one counted nothing;
    # COST alone is written at every end of a battle.
    return None if run.events is None else simple_token_count(run.events, token, missing=None if token == "COST" else 0)


def _event_at_most(run, token, limit):
    count = _event_count(run, token)
    return count is not None and count <= int(limit)


def _event_at_least(run, token, threshold):
    count = _event_count(run, token)
    return count is not None and count >= int(threshold)


def _deployment_cost(run, attribute, threshold):
    if attribute != "COST":
        log_unsupported("crisis-comment:PassWithAttrExistMore", f"危机合约评喻不支持属性 {attribute}。")
        return False
    return _has_deployment_cost(run.events, run.deployments, int(threshold))


def _leaked_attributes(events, attribute):
    """The values logged as `ATTRIBUTE,<enemy>,<attribute>,<value>`; None when one is unreadable."""
    values = []
    for key, count in (events or {}).items():
        fields = key.split(",") if isinstance(key, str) else []
        if len(fields) != 4 or fields[0] != "ATTRIBUTE" or not fields[1].startswith("enemy_") or fields[2] != attribute:
            continue
        try:
            value = float(fields[3])
        except ValueError:
            return None
        if type(count) is int and count > 0:
            values.append(value)
    return values


def _every_leak_at_most(run, attribute, limit):
    # Official text: at least one enemy got through, and each had this share of its life or less.
    values = _leaked_attributes(run.events, attribute)
    return bool(values) and all(value <= float(limit) for value in values)


def _kills_with_slots(run, slots, required, enemy_id, kills):
    if len(run.slots.intersection(slots.split(";"))) < int(required):
        return False
    # Official text counts every death, also by self-destruction.
    return sum(kill_total(run.enemies, (enemy_id,), counter) for counter in ("HP_ZERO", "FALLDOWN")) >= int(kills)


CONDITIONS = Registry("crisis-comment-conditions", lambda: tuple(
    CommentCondition(id=name, met=met) for name, met in (
        ("PassWithDimensionScoreMore", _dimension_score),
        ("PassWithSpecProf", _squad_profession),
        ("PassWithDeployMore", _deployed_more),
        ("PassWithDeployLess", _deployed_less),
        ("PassWithEventLess", _event_at_most),
        ("PassWithEventMore", _event_at_least),
        ("PassWithAttrExistMore", _deployment_cost),
        ("PassWithAttrAllLess", _every_leak_at_most),
        ("KillWithSpecSlot", _kills_with_slots),
    )
))


def opening_crisis_comment_ids(rules, score, members, assist, summary, slots=()):
    # Local interpretation of #5 (PRTS 涤墨作战, 圣所评喻): squad jobs include the selected
    # support, deployments count operator spawns. Missing counters never establish a low deployment.
    stats = opening_battle_stats(summary)
    events = stats.get("extraBattleInfo")
    run = CommentRun(
        score=score,
        slots=frozenset(slots),
        professions=_squad_professions(members, assist),
        deployments=_operator_deployments(stats.get("charStats")),
        events=events if isinstance(events, dict) else None,
        enemies=enemy_counters(summary)[0] or Counter(),
    )
    matched = []
    for comment_id, rule in sorted(rules, key=lambda item: item[1]["sortId"]):
        condition = CONDITIONS.get(rule["condition"])
        if condition is None:
            log_unsupported(f"crisis-comment:{rule['condition']}", "危机合约评喻的这个条件没有实现，不会发放。")
            continue
        if condition.met(run, *rule["paramList"].copy()):
            matched.append(comment_id)
    return matched
