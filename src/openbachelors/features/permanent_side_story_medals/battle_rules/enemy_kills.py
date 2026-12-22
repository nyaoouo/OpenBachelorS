from collections import Counter

from ....util.opening_equipment import opening_battle_stats
from ....util.opening_retro import opened_retro_level_id
from ._levels import level_unchanged
from ._log import warn_once


AT_LEAST_TEMPLATE = "PassStageKilled"
AT_MOST_TEMPLATE = "PassStageKilledLess"
TEMPLATES = frozenset({AT_LEAST_TEMPLATE, AT_MOST_TEMPLATE})
# An at-most rule reads a missing kill row as 0 only on a stage level whose baseline level data holds one of these.
CARRIERS = {
    "act18d0_ex05": (
        "Activities/act18d0/level_act18d0_ex05",
        frozenset({"enemy_1145_atkspd", "enemy_1145_atkspd_2", "enemy_1146_defspd", "enemy_1146_defspd_2"}),
    ),
    "act15side_ex08": ("Activities/ACT15side/level_act15side_ex08", frozenset({"enemy_1211_msfsui"})),
    "act19side_ex07": ("Activities/act19side/level_act19side_ex07", frozenset({"enemy_1257_lydrty"})),
}
_COUNTER_NAMES = {0: "HP_ZERO", 1: "FALLDOWN", 2: "REACH_EXIT", 3: "ENCOUNTER", 4: "DEADLIKE_REACH_EXIT"}


def _carrier_rule_usable(medal_id, stage_id, listed):
    if stage_id not in CARRIERS or any(item not in CARRIERS[stage_id][1] for item in listed):
        warn_once(f"At-most kill rule {medal_id} has no carrier evidence for stage {stage_id} and never awards")
        return False
    return level_unchanged(medal_id, stage_id, CARRIERS[stage_id][0])


def _conditions(suite, rules):
    conditions = []
    for rule in rules:
        medal_id = rule["medalId"]
        params = rule["unlockParam"]
        params = None if params is None else params.copy()
        if params is None or len(params) not in (4, 5):
            warn_once(f"Kill rule {medal_id} has an unparseable parameter list and never awards")
            continue
        stars, stage_id, enemy_ids, bound, *extra = params
        if stage_id not in suite.stage_ids or stars not in ("1", "2", "3") or not bound.isdigit():
            warn_once(f"Kill rule {medal_id} has an unparseable stage, star or bound parameter and never awards")
            continue
        at_most = rule["template"] == AT_MOST_TEMPLATE
        listed = enemy_ids.split(";")
        # A fifth `0` (13d5_045) is read as the valid-kill filter, which at-least rows apply anyway.
        if extra not in ([[]] if at_most else [[], ["0"]]):
            warn_once(f"Kill rule {medal_id} has an extra parameter {extra} pending evidence and never awards")
            continue
        if not at_most:
            listed = [item for item in listed if item.startswith(("enemy_", "trap_"))]
            if not listed:
                warn_once(f"Kill rule {medal_id} lists no enemy or trap target; it never awards")
                continue
        if at_most and not _carrier_rule_usable(medal_id, stage_id, listed):
            continue
        conditions.append((medal_id, at_most, int(stars), stage_id, tuple(listed), int(bound)))
    return conditions


def enemy_counters(summary):
    """(Counter of (enemy id, counter name, isInvalidKilled), enemy ids with an unreadable row).

    `(None, set())` without an `enemyStats` list.
    """
    rows = opening_battle_stats(summary).get("enemyStats")
    if not isinstance(rows, list):
        return None, set()
    counters, unreadable = Counter(), set()
    for row in rows:
        key = row.get("Key") if isinstance(row, dict) else None
        enemy_id = key.get("enemyId") if isinstance(key, dict) else None
        counter = key.get("counterType") if isinstance(key, dict) else None
        if type(counter) is int:
            counter = _COUNTER_NAMES.get(counter)
        # A row that names no enemy or an unknown counter belongs to nobody we evaluate.
        if not isinstance(enemy_id, str) or counter not in _COUNTER_NAMES.values():
            continue
        invalid, value = key.get("isInvalidKilled"), row.get("Value")
        if type(invalid) is not int or type(value) is not int:
            unreadable.add(enemy_id)
            continue
        counters[(enemy_id, counter, invalid)] += value
    return counters, unreadable


def kill_total(counters, enemies, counter, invalid=(0, 1)):
    return sum(counters[(enemy_id, counter, flag)] for enemy_id in enemies for flag in invalid)


def valid_kills(counters, info, targets):
    """Valid kills among the targets; the client logs destroyed traps as tokens, not in `enemyStats`."""
    return sum(
        info.get(f"SIMPLE,{target},killed", 0) if target.startswith("trap_") else counters[(target, "HP_ZERO", 0)]
        for target in targets
    )


def _met(condition, attempt, counters, unreadable, info):
    _, at_most, stars, stage_id, enemies, bound = condition
    if attempt["stageId"] != stage_id or attempt["completeState"] < stars:
        return False
    if not at_most:
        return valid_kills(counters, info, enemies) >= bound

    if broken := unreadable.intersection(enemies):
        warn_once(f"enemyStats rows of {sorted(broken)} are unreadable; at-most rules withhold")
        return False
    level_id, _ = CARRIERS[stage_id]
    if opened_retro_level_id(attempt) != level_id:
        return False
    # The kill rows are absent at zero, so only a report that met a listed enemy can prove the count.
    if not kill_total(counters, enemies, "ENCOUNTER"):
        return False
    # Whether a fall counts as a kill is unproven; counting it keeps the bound safe under either reading.
    return kill_total(counters, enemies, "HP_ZERO") + kill_total(counters, enemies, "FALLDOWN") <= bound


def supported(suite, rules):
    return {condition[0] for condition in _conditions(suite, rules)}


def qualify(player_data, suite, rules, attempt, summary, timestamp):
    conditions = _conditions(suite, rules)
    if not conditions:
        return set()

    counters, unreadable = enemy_counters(summary)
    counters = counters or Counter()
    info = opening_battle_stats(summary).get("extraBattleInfo") or {}
    return {condition[0] for condition in conditions if _met(condition, attempt, counters, unreadable, info)}


def progress(player_data, suite, rules, timestamp):
    return {}
