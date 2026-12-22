from ....util.opening_activity_battle_medals import AT_LEAST_TOKEN_TEMPLATE, same_battle_rule_met
from ....util.opening_equipment import opening_battle_stats
from ._log import warn_once


UNIT_COUNT_TEMPLATE = "PassStageWithSimpleCountMore"
MANY_STAGES_TEMPLATE = "SimpleTokenCountMoreInManyStages"
ACTIVITY_TEMPLATE = "ActivityPassStageWithSimpleTokenCountMore"
HOST_KILL_TEMPLATE = "PassStageWithKillSurvive"
DISTINCT_TEMPLATE = "PassStageWithDetailDiffCountMore"
LARGEST_TEMPLATE = "PassStageWithSimpleTokenCountMax"
TEMPLATES = frozenset({
    AT_LEAST_TOKEN_TEMPLATE, UNIT_COUNT_TEMPLATE, MANY_STAGES_TEMPLATE, ACTIVITY_TEMPLATE, HOST_KILL_TEMPLATE,
    DISTINCT_TEMPLATE, LARGEST_TEMPLATE,
})
# The parameters of a largest-count rule name no entity; only the heater logs its token.
LARGEST_UNIT = "trap_137_winfire"


def _warn_unsupported(rule, params):
    warn_once(f"Rule {rule['medalId']} ({rule['template']}) has unsupported parameters {params} and will not award")


def _condition(rule):
    params = rule["unlockParam"]
    params = None if params is None else tuple(params.copy())
    units = None
    single = (AT_LEAST_TOKEN_TEMPLATE, MANY_STAGES_TEMPLATE, LARGEST_TEMPLATE)
    if rule["template"] in single and params is not None and len(params) == 4:
        stars, stages, token, target = params
        stages = frozenset(stages.split(";")) if rule["template"] == MANY_STAGES_TEMPLATE else frozenset({stages})
    elif rule["template"] in (UNIT_COUNT_TEMPLATE, DISTINCT_TEMPLATE) and params is not None and len(params) == 5:
        stars, stages, listed, token, target = params
        stages = frozenset({stages})
        units = frozenset(listed.split(";"))
    elif rule["template"] == ACTIVITY_TEMPLATE and params is not None and len(params) == 5:
        _, stars, stages, token, target = params
        stages = frozenset({stages})
    elif rule["template"] == HOST_KILL_TEMPLATE and params is not None and len(params) == 4:
        stars, stages, *_ = params
        stages, token, target = frozenset({stages}), "host_killed", "1"
    else:
        _warn_unsupported(rule, params)
        return None
    if not (stars.isdigit() and target.isdigit() and int(target) > 0) or "" in {token, *stages, *(units or ())}:
        _warn_unsupported(rule, params)
        return None
    return stars, stages, units, token, target


def supported(suite, rules):
    return {rule["medalId"] for rule in rules if _condition(rule)}


def _unit_counters(counters, units):
    return {
        key: value for key, value in counters.items()
        if isinstance(key, str) and len(parts := key.split(",")) == 3 and parts[1] in units
    }


def _instance_count(counters, units, token):
    """How many instances of the units logged the token, from their `DETAILED` keys."""
    return sum(
        1 for key, value in counters.items()
        if type(value) is int and value > 0
        and len(parts := key.split(",")) == 4 and parts[0] == "DETAILED" and parts[1] in units and parts[3] == token
    )


def _largest_count(counters, unit, token):
    """The largest value among the unit's `<frame>_<token>` keys."""
    return max(
        (value for key, value in counters.items()
         if key.startswith(f"SIMPLE,{unit},") and key.endswith(f"_{token}")),
        default=0,
    )


def qualify(player_data, suite, rules, attempt, summary, timestamp):
    counters = opening_battle_stats(summary).get("extraBattleInfo")
    if not isinstance(counters, dict):
        return set()

    qualifying = set()
    for rule in rules:
        condition = _condition(rule)
        if condition is None:
            continue
        stars, stages, units, token, target = condition
        if attempt["stageId"] not in stages:
            continue
        if rule["template"] == DISTINCT_TEMPLATE:
            reported = {f"SIMPLE,,{token}": _instance_count(counters, units, token)}
        elif rule["template"] == LARGEST_TEMPLATE:
            reported = {f"SIMPLE,,{token}": _largest_count(counters, LARGEST_UNIT, token)}
        else:
            reported = counters if units is None else _unit_counters(counters, units)
        same_battle = {"template": AT_LEAST_TOKEN_TEMPLATE, "unlockParam": [stars, attempt["stageId"], token, target]}
        if same_battle_rule_met(same_battle, attempt, reported):
            qualifying.add(rule["medalId"])
    return qualifying


def progress(player_data, suite, rules, timestamp):
    # The event path publishes no progress for same-battle thresholds and these rules keep no counter.
    return {}
