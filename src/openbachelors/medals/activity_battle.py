from ..const.filepath import MEDAL_TABLE
from ..util.const_json_loader import const_json_loader
from ..util.faketime import faketime
from .activity import (
    PROGRESS_KEY,
    achievement_time,
    medal_activities,
    award_opening_side_story_medal,
    medal_activity_basic,
    names_activity,
    rerun_rule_reopened,
    side_story_medal_battle_in_window,
)
from ..char_build.equipment import opening_battle_stats
from ..user.guide import STAGE_STATES
from .award import (
    has_earned_medal, medal_expiration_type, set_opening_medal_progress, show_opening_medal_zero,
)
from ..side_story.events import side_story_battle_activity, side_story_reward_window


BATTLE_TOKEN_PROGRESS = "opening_side_story_battle_medal_progress"
TOTAL_TOKEN_TEMPLATE = "TotalSimpleTokenCount"
AT_LEAST_TOKEN_TEMPLATE = "PassStageWithSimpleTokenCountMore"
AT_MOST_TOKEN_TEMPLATE = "PassStageWithSimpleTokenCountLess"
STAGE_TEMPLATE = "PassStageSome"
BATTLE_TOKEN_TEMPLATES = {TOTAL_TOKEN_TEMPLATE, AT_LEAST_TOKEN_TEMPLATE, AT_MOST_TOKEN_TEMPLATE}


def is_activity_total(rule):
    """Whether the activity's own totals count this rule; excluded stages (a fourth parameter) need battle_rules."""
    return rule["template"] == TOTAL_TOKEN_TEMPLATE and len(rule["unlockParam"].copy()) == 3


def battle_medal_rules(activity, templates=BATTLE_TOKEN_TEMPLATES):
    table = const_json_loader[MEDAL_TABLE]
    groups = table["medalTypeData"]["activityMedal"]["groupData"]
    group = next((row for _, row in groups if row["groupId"] == activity["medalGroupId"]), None)
    if group is None:
        return []

    base_ids = {medal_id for _, medal_id in group["medalId"]}
    rules = [
        rule for _, rule in table["medalList"]
        if rule["template"] in templates
        and (rule["medalId"] in base_ids or rule["originMedal"] in base_ids)
        and (rule["template"] != TOTAL_TOKEN_TEMPLATE or is_activity_total(rule))
    ]
    # Coating requires the base medal, including when both unlock in the same battle.
    return sorted(rules, key=lambda rule: bool(rule["originMedal"]))


def simple_token_count(counters, token, *, missing=None):
    # The client logs `SIMPLE,<unit id>,<token>` per logging unit, and the unit part may be empty.
    values = [
        value for key, value in counters.items()
        if isinstance(key, str) and len(parts := key.split(",")) == 3 and parts[0] == "SIMPLE" and parts[2] == token
    ] or [missing]
    if all(type(value) is int and value >= 0 for value in values):
        return sum(values)
    return None


def _record_token_totals(player_data, activity, rules, counters):
    tokens = {
        rule["unlockParam"][1] for rule in rules
        if rule["template"] == TOTAL_TOKEN_TEMPLATE and names_activity(rule["unlockParam"][0], activity)
    }
    reported = {
        token: count for token in tokens if (count := simple_token_count(counters, token))
    }
    if not reported:
        return {}

    extra = player_data.extra_save.save_obj
    activity_progress = extra.setdefault(BATTLE_TOKEN_PROGRESS, {}).setdefault(activity["id"], {})
    totals = activity_progress.setdefault(str(activity["startTime"]), {})
    # The packet already reports the settled battle. The AP/drop multiplier is not a statistic.
    for token, count in reported.items():
        totals[token] = totals.get(token, 0) + count
    return {token: totals[token] for token in reported}


def same_battle_rule_met(rule, attempt, counters):
    stars, stage_id, token, target = rule["unlockParam"].copy()
    if attempt["stageId"] != stage_id or attempt["completeState"] < int(stars):
        return False

    at_most = rule["template"] == AT_MOST_TOKEN_TEMPLATE
    # The logger inserts an entry on the first event. A valid stats map can omit a zero count.
    missing = 0 if at_most and all(type(value) is int for value in counters.values()) else None
    count = simple_token_count(counters, token, missing=missing)
    if count is None:
        return False
    return count <= int(target) if at_most else count >= int(target)


def publish_counter_progress(player_data, activity, rule, timestamp, count, target):
    expiration = medal_expiration_type(rule, timestamp)
    if rule["displayTime"] > timestamp or (
        expiration is not None and (expiration != "TEMP" or timestamp <= activity["rewardEndTime"])
        and not rerun_rule_reopened(rule, timestamp, activity, side_story_reward_window(activity["id"]))
    ):
        return
    if count == 0:
        show_opening_medal_zero(player_data, rule["medalId"], target)
        return
    set_opening_medal_progress(player_data, rule["medalId"], count, target)


def _award_stage_medals(player_data, activity, attempt, timestamp):
    """Evaluate the attempt's own stage medals once its activity has left the periodic refresh."""
    if activity["id"] in medal_activities(timestamp):
        return
    progress = player_data.extra_save.save_obj.get(PROGRESS_KEY, {}).get(activity["id"], {}).get(
        str(activity["startTime"]), {},
    )
    for rule in battle_medal_rules(activity, {STAGE_TEMPLATE}):
        if has_earned_medal(player_data["medal"]["medals"], rule["medalId"]):
            continue
        params = rule["unlockParam"].copy()
        achieved_at = achievement_time(player_data, STAGE_TEMPLATE, params, progress, activity, None)
        if achieved_at is not None and achieved_at <= timestamp:
            award_opening_side_story_medal(player_data, rule, achieved_at, attempt=attempt, activity_id=activity["id"])


def record_opening_activity_battle_medals(player_data, attempt, summary):
    from ..features.permanent_side_story_medals.events import permanent_suite

    activity_id = side_story_battle_activity(attempt)
    if activity_id is None or attempt["practice"] or attempt["completeState"] < STAGE_STATES["PASS"]:
        return
    timestamp = int(faketime())
    if not side_story_medal_battle_in_window(attempt, timestamp):
        return

    activity = medal_activity_basic(activity_id)
    if activity is None:
        return
    _award_stage_medals(player_data, activity, attempt, timestamp)
    counters = opening_battle_stats(summary).get("extraBattleInfo")
    if not isinstance(counters, dict):
        return
    # The permanent version's rules cover the same-battle counts of an activity that has one.
    templates = {TOTAL_TOKEN_TEMPLATE} if permanent_suite(activity) else BATTLE_TOKEN_TEMPLATES
    rules = battle_medal_rules(activity, templates)
    totals = _record_token_totals(player_data, activity, rules, counters)
    for rule in rules:
        if rule["template"] == TOTAL_TOKEN_TEMPLATE:
            rule_activity, token, target = rule["unlockParam"].copy()
            if not names_activity(rule_activity, activity) or token not in totals:
                continue
            count, target = totals[token], int(target)
            if count < target:
                publish_counter_progress(player_data, activity, rule, timestamp, count, target)
                continue
        elif not same_battle_rule_met(rule, attempt, counters):
            continue
        award_opening_side_story_medal(player_data, rule, timestamp, attempt=attempt, activity_id=activity_id)
