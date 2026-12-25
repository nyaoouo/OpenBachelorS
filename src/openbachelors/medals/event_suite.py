"""Medals of event battles, which the permanent switch does not govern."""
from dataclasses import replace
from functools import cache

from ..const.filepath import ACTIVITY_TABLE, MEDAL_TABLE, RETRO_TABLE, STAGE_TABLE
from ..util.const_json_loader import const_json_loader
from .base import MedalSuite, group_medals
from .battle_rules import every_run_medals, progress_values, qualifying_medals, supported_medals
from .activity_battle import (
    AT_LEAST_TOKEN_TEMPLATE, AT_MOST_TOKEN_TEMPLATE, is_activity_total, publish_counter_progress,
)
from .activity import (
    award_opening_side_story_medal,
    medal_activity_basic,
    side_story_medal_battle_in_window,
)
from ..features.permanent_side_story_medals.catalog import permanent_medal_catalog
from ..side_story.events import side_story_battle_activity
from ..user.guide import STAGE_STATES


def permanent_suite(activity):
    """The suite of the activity's permanent version."""
    for suite in permanent_medal_catalog().values():
        if activity["id"] in suite.activity_ids and suite.group_id == activity["medalGroupId"]:
            return suite


@cache
def _own_suite(activity_id, group_id):
    """The suite of an event without a permanent version, read from its own medal group and stages."""
    retros = const_json_loader[RETRO_TABLE]["retroActList"]
    if any(linked == activity_id for _, retro in retros for _, linked in retro["linkedActId"] or ()):
        return None
    groups = const_json_loader[MEDAL_TABLE]["medalTypeData"]["activityMedal"]["groupData"]
    group = next((row for _, row in groups if row["groupId"] == group_id), None)
    if group is None:
        return None
    medals = {row["medalId"]: row for _, row in const_json_loader[MEDAL_TABLE]["medalList"]}
    zones = {zone for zone, owner in const_json_loader[ACTIVITY_TABLE]["zoneToActivity"] if owner == activity_id}
    # The activity's battles already judge its same-battle token counts.
    rules = tuple(
        rule for rule in group_medals(group, medals)
        if rule["template"] not in (AT_LEAST_TOKEN_TEMPLATE, AT_MOST_TOKEN_TEMPLATE)
    )
    return MedalSuite(
        group_id, None, frozenset({activity_id, *(value for _, value in group["linkedActIds"] or ())}),
        frozenset(stage_id for stage_id, stage in const_json_loader[STAGE_TABLE]["stages"] if stage["zoneId"] in zones),
        rules, activity_id,
    )


def event_suite(activity):
    """The event's suite for the battle rules, without the totals the activity counts and with its own counters."""
    suite = permanent_suite(activity) or _own_suite(activity["id"], activity["medalGroupId"])
    if suite is not None:
        medals = tuple(rule for rule in suite.medals if not is_activity_total(rule))
        return replace(suite, medals=medals, totals_key=f"{activity['id']}:{activity['startTime']}")


def supported_event_medals(activity):
    suite = event_suite(activity)
    return supported_medals(suite) if suite is not None else set()


def publish_event_progress(player_data, activity, timestamp):
    suite = event_suite(activity)
    if suite is None:
        return
    rules = {rule["medalId"]: rule for rule in suite.medals}
    for medal_id, (count, target) in progress_values(player_data, suite, timestamp).items():
        publish_counter_progress(player_data, activity, rules[medal_id], timestamp, count, target)


def record_event_battle(player_data, attempt, summary, timestamp):
    counted = attempt["completeState"] >= STAGE_STATES["PASS"] and not attempt["practice"]
    if not side_story_medal_battle_in_window(attempt, timestamp, practice_counts=True):
        return
    activity_id = side_story_battle_activity(attempt)
    activity = medal_activity_basic(activity_id)
    suite = event_suite(activity)
    if suite is None:
        return
    if not counted:
        suite = replace(suite, medals=every_run_medals(suite))
        if not suite.medals:
            return
    qualifying = qualifying_medals(player_data, suite, attempt, summary, timestamp)
    # A plating needs its base, which the same battle can award.
    for rule in sorted(suite.medals, key=lambda rule: bool(rule["originMedal"])):
        if rule["medalId"] in qualifying:
            award_opening_side_story_medal(
                player_data, rule, timestamp, attempt=attempt, activity_id=activity_id, practice_counts=not counted,
            )
    publish_event_progress(player_data, activity, timestamp)
