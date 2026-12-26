"""The battle medals of 矢量突破."""
from ...activities.by_type.vec_break_v2 import START
from ...char_build.equipment import battle_counter, battle_stats
from ...const.filepath import ACTIVITY_TABLE
from ...features.permanent_side_story_medals.store import NAMESPACE
from ...quest.stage import PASSED
from ...util.const_json_loader import const_json_loader
from ..activity_battle import AT_LEAST_TOKEN_TEMPLATE, same_battle_rule_met, simple_token_count
from ..base import BattleRule
from ._levels import EVIDENCE
from .enemy_kills import enemy_counters, kill_total


TOTAL_TEMPLATE = "ActVecBreakV2SimpleEventAtLeast"
STAGE_TEMPLATE = "ActVecBreakV2LevelSimpleEventAtLeast"
SKILL_TEMPLATE = "ActVecBreakV2PassStageWithSkillUsed"
ENEMY_TEMPLATE = "ActVecBreakV2PassStageWithEnemyKilled"
SUPPLY_TEMPLATE = "ActVecBreakV2PassStageWithBuff"
FIRST_WEEK_TEMPLATE = "ActVecBreakV2PassStageBeforeTime"


def _stored(player_data, suite, *, create=False):
    """By medal id: the count, or the stages that count with the time of their last clear."""
    extra = player_data.extra_save.save_obj
    if create:
        return extra.setdefault(NAMESPACE, {}).setdefault("vecBreakV2", {}).setdefault(suite.totals_key, {})
    return extra.get(NAMESPACE, {}).get("vecBreakV2", {}).get(suite.totals_key, {})


def _count_events(player_data, suite, rule, attempt, counters):
    activity_id, stars, token, target = rule["unlockParam"].copy()
    count = simple_token_count(counters, token) or 0
    if count and attempt["completeState"] >= int(stars):
        stored = _stored(player_data, suite, create=True)
        stored[rule["medalId"]] = stored.get(rule["medalId"], 0) + count
    return _stored(player_data, suite).get(rule["medalId"], 0) >= int(target)


def _count_stages(player_data, suite, rule, attempt, timestamp):
    params, start = rule["unlockParam"].copy(), attempt.get(START)
    if start is None:
        return False
    cleared, counted = _stored(player_data, suite).get(rule["medalId"], {}), True
    if rule["template"] == SUPPLY_TEMPLATE:
        stars, stages, _, supplies = params
        counted = set(start["buff"]) <= set(supplies.split(";"))
    else:
        # The first week of an event that opens again and again is any week with a clear of every stage.
        activity_id, stars, stages, cutoff = params
        week = int(cutoff) - const_json_loader[ACTIVITY_TABLE]["basicInfo"][activity_id]["startTime"]
        cleared = {stage_id: cleared_at for stage_id, cleared_at in cleared.items() if timestamp - cleared_at <= week}
    stages, stage_id = set(stages.split(";")), attempt["stageId"]
    if counted and stage_id in stages and attempt["completeState"] >= int(stars):
        cleared = {**cleared, stage_id: timestamp}
        _stored(player_data, suite, create=True)[rule["medalId"]] = cleared
    return stages <= set(cleared)


def supported(suite, rules):
    verified = const_json_loader[EVIDENCE]["scoped_totals"].copy()
    return {
        rule["medalId"] for rule in rules
        if rule["template"] != TOTAL_TEMPLATE or rule["unlockParam"][2] in verified
    }


def qualify(player_data, suite, rules, attempt, summary, timestamp):
    stats = battle_stats(summary)
    counters = stats.get("extraBattleInfo")
    counters = counters if isinstance(counters, dict) else {}
    known, qualifying = supported(suite, rules), set()
    for rule in rules:
        if rule["medalId"] not in known:
            continue
        if rule["template"] == TOTAL_TEMPLATE:
            met = _count_events(player_data, suite, rule, attempt, counters)
        elif rule["template"] == STAGE_TEMPLATE:
            same_battle = {"template": AT_LEAST_TOKEN_TEMPLATE, "unlockParam": rule["unlockParam"].copy()[1:]}
            met = same_battle_rule_met(same_battle, attempt, counters)
        elif rule["template"] in (SKILL_TEMPLATE, ENEMY_TEMPLATE):
            stage_id, subject, *params = rule["unlockParam"].copy()
            if attempt["stageId"] != stage_id or attempt["completeState"] < PASSED:
                continue
            if rule["template"] == SKILL_TEMPLATE:
                count = battle_counter(stats, "skillTrigStats", skillId=subject)
            else:
                enemies, _ = enemy_counters(summary)
                count = kill_total(enemies, (subject,), params[0]) if enemies is not None else 0
            met = count >= int(params[-1])
        else:
            met = _count_stages(player_data, suite, rule, attempt, timestamp)
        if met:
            qualifying.add(rule["medalId"])
    return qualifying


def progress(player_data, suite, rules, timestamp):
    stored, values = _stored(player_data, suite), {}
    for rule in rules:
        params, value = rule["unlockParam"].copy(), stored.get(rule["medalId"])
        if rule["template"] == TOTAL_TEMPLATE:
            values[rule["medalId"]] = value or 0, int(params[3])
        elif rule["template"] in (SUPPLY_TEMPLATE, FIRST_WEEK_TEMPLATE):
            stages = params[1] if rule["template"] == SUPPLY_TEMPLATE else params[2]
            values[rule["medalId"]] = len(value or ()), len(stages.split(";"))
    return values


ENTRY = BattleRule(
    id="vec_break_v2",
    keys=(TOTAL_TEMPLATE, STAGE_TEMPLATE, SKILL_TEMPLATE, ENEMY_TEMPLATE, SUPPLY_TEMPLATE, FIRST_WEEK_TEMPLATE),
    supported=supported,
    qualify=qualify,
    progress=progress,
    # Some event totals count lost battles.
    every_run=True,
)
