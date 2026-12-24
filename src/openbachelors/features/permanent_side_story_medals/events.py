"""Medals of a rerun's event battles, which the permanent switch does not govern."""
from dataclasses import replace

from ...medals.battle_rules import progress_values, qualifying_medals, supported_medals
from ...medals.activity_battle import is_activity_total, publish_counter_progress
from ...medals.activity import (
    award_opening_side_story_medal,
    medal_activity_basic,
    side_story_medal_battle_in_window,
)
from ...side_story.events import side_story_battle_activity
from .catalog import permanent_medal_catalog


def event_suite(activity):
    """The rerun's suite for the battle rules, without the totals the activity counts and with its own counters."""
    for suite in permanent_medal_catalog().values():
        if activity["id"] in suite.activity_ids and suite.group_id == activity["medalGroupId"]:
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
    if not side_story_medal_battle_in_window(attempt, timestamp):
        return
    activity_id = side_story_battle_activity(attempt)
    activity = medal_activity_basic(activity_id)
    suite = event_suite(activity)
    if suite is None:
        return
    qualifying = qualifying_medals(player_data, suite, attempt, summary, timestamp)
    # A plating needs its base, which the same battle can award.
    for rule in sorted(suite.medals, key=lambda rule: bool(rule["originMedal"])):
        if rule["medalId"] in qualifying:
            award_opening_side_story_medal(player_data, rule, timestamp, attempt=attempt, activity_id=activity_id)
    publish_event_progress(player_data, activity, timestamp)
