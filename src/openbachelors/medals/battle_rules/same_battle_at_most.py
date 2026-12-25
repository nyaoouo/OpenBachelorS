from ..activity_battle import AT_MOST_TOKEN_TEMPLATE
from ...util.const_json_loader import const_json_loader
from ...char_build.equipment import battle_stats
from ..base import BattleRule
from ._levels import EVIDENCE, attempt_level_id, level_unchanged
from ._log import warn_once


UNIT_COUNT_TEMPLATE = "PassStageWithSimpleCountLess"
DEAD_IN_TEMPLATE = "PassStageWithDeadInLess"
ACTIVE_TEMPLATE = "PassStageWithActiveLess"
BOSS_SHIELD_TEMPLATE = "PassStageWithoutBossShield"
ENEMY_ACTIVE_TEMPLATE = "PassStageWithEnemyActiveLess"


def _parameters(template, params):
    """(stars, stage id, counter, listed units or None, bound) of one at-most rule."""
    units = None
    if template == AT_MOST_TOKEN_TEMPLATE:
        stars, stage_id, token, bound = params
        # The parameters name no entity, and other devices log `born` too, so a stage row may list the units.
        stages = const_json_loader[EVIDENCE]["same_battle_at_most"]
        row = stages[stage_id] if stage_id in stages else None
        units = frozenset(row["units"].copy()) if row and "units" in row else None
    elif template == UNIT_COUNT_TEMPLATE:
        stars, stage_id, listed, token, bound = params
        units = frozenset(unit.strip() for unit in listed.split(";"))
    elif template == DEAD_IN_TEMPLATE:
        stars, stage_id, bound = params
        token = "empgrd_instant_kill"
    elif template == ACTIVE_TEMPLATE:
        stars, stage_id, unit, bound = params
        token, units = "actived_bell", frozenset({unit})
    elif template == BOSS_SHIELD_TEMPLATE:
        stars, stage_id = params
        token, bound = "shield_broken", 0
    else:
        stars, stage_id, enemy, _, bound = params
        # A key prefix: the client appends the changed SP value to the key.
        token = f"ATTRIBUTE,{enemy},SP,"
    return stars, stage_id, token, units, bound


def _condition(rule):
    stars, stage_id, token, units, bound = _parameters(rule["template"], rule["unlockParam"].copy())
    medal_id = rule["medalId"]
    stages = const_json_loader[EVIDENCE]["same_battle_at_most"]
    row = stages[stage_id] if stage_id in stages else None
    level_id, verified = (row["level"], row["counter"]) if row else (None, None)
    if token != verified:
        warn_once(f"At-most rule {medal_id} reads {token} on {stage_id}, which was never verified; it never awards")
        return None
    if not level_unchanged(medal_id, stage_id, level_id):
        return None
    return int(stars), stage_id, level_id, token, units, int(bound)


def supported(suite, rules):
    return {rule["medalId"] for rule in rules if _condition(rule)}


def _count(counters, token, units):
    if token.startswith("ATTRIBUTE,"):
        return sum(value for key, value in counters.items() if key.startswith(token))
    return sum(
        value for key, value in counters.items()
        if len(parts := key.split(",")) == 3 and parts[0] == "SIMPLE" and parts[2] == token
        and (units is None or parts[1] in units)
    )


def qualify(player_data, suite, rules, attempt, summary, timestamp):
    counters = battle_stats(summary).get("extraBattleInfo")
    if not isinstance(counters, dict):
        return set()
    qualifying = set()
    for rule in rules:
        condition = _condition(rule)
        if condition is None:
            continue
        stars, stage_id, level_id, token, units, bound = condition
        if attempt["stageId"] != stage_id or attempt["completeState"] < stars:
            continue
        if attempt_level_id(attempt) == level_id and _count(counters, token, units) <= bound:
            qualifying.add(rule["medalId"])
    return qualifying


ENTRY = BattleRule(
    id="same_battle_at_most",
    keys=(
        AT_MOST_TOKEN_TEMPLATE, UNIT_COUNT_TEMPLATE, DEAD_IN_TEMPLATE, ACTIVE_TEMPLATE, BOSS_SHIELD_TEMPLATE,
        ENEMY_ACTIVE_TEMPLATE,
    ),
    supported=supported,
    qualify=qualify,
)
