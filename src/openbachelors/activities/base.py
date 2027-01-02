from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from typing import TYPE_CHECKING

from ..const.filepath import ACTIVITY_TABLE
from ..content.base import Content
from ..registry import Entry
from ..side_story.local_reopen import local_reopen_ids
from ..side_story.records import RECORDS
from ..util.const_json_loader import const_json_loader

if TYPE_CHECKING:
    from fastapi import APIRouter


@dataclass(frozen=True, kw_only=True)
class Activity(Entry):
    """An event page; its id is the activity_table type it serves."""

    # whether the rows it needs are readable, never raises: (activity_id)
    supported: Callable[[str], bool]
    # state of a live page, at login, sync and day change: (player_data, activity_id, timestamp)
    refresh: Callable[[object, str, int], None] | None = None
    # Retire a saved entry flag when no page of this type is live.
    close: Callable[[object, int], None] | None = None
    # claim of missions the page counts and pays itself: (player_data, activity_id, mission_ids, timestamp) -> items
    claim_missions: Callable[[object, str, list, int], list] | None = None
    # An alternate mission owner accepted by this page: (player_data, requested_id).
    mission_alias: Callable[[object, str], bool] | None = None
    # after a new Integrated Strategies settlement: (player_data, activity_id, brief, facts)
    roguelike_settled: Callable[[object, str, dict, list], None] | None = None
    # the admin resets the daily limits: (player_data, activity_id, timestamp)
    limits_reset: Callable[[object, str, int], None] | None = None
    # the client's view of a reply, in place: (player_data, response_data, deleted), deleted is None at login
    project: Callable[[object, dict, dict | None], None] | None = None
    # routes only this module uses, mounted by app.py
    router: APIRouter | None = None


@dataclass(frozen=True, kw_only=True)
class MissionPlay:
    """Missions that a side story counts itself, and may pay itself."""

    # mission refresh for an event's own templates: (player_data, rule, activity_id, stages) ->
    # (target, value), None for an unknown one
    progress: Callable[[object, dict, str, dict], tuple[int, int] | None]
    # Non-inventory rewards that also need the activity's item handlers.
    extra_item_types: frozenset[str] = frozenset()
    # mission claim, before an activity reward is paid: (activity_id, reward); without it only the event's token is
    item_allowed: Callable[[str, dict], bool] | None = None
    # mission claim, to pay an activity reward, set together with item_allowed: (player_data, activity_id, reward)
    grant_item: Callable[[object, str, dict], None] | None = None
    # after a claim paid at least one mission: (player_data, activity_id)
    claimed: Callable[[object, str], None] | None = None
    # Notifications for items actually paid by a mission route: (player_data, activity_id, items, response)
    claim_push: Callable[[object, str, list, dict], None] | None = None
    # Count CompleteStageAct in progress too when inherited stage clears do not count toward the event.
    counts_stage_clears: bool = False


@dataclass(frozen=True, kw_only=True)
class MilestonePlay:
    """The reward track of an event, whose state keeps it as `milestone` {point, got}; the claim routes are shared."""

    # a claim: (activity_id) -> {milestone id: (points it needs, its rewards)}, in the order they are paid
    rows: Callable[[str], dict[str, tuple[int, list[dict]]]]
    # after conversion, return True if this play paid the item: (player_data, activity_id, reward, response)
    grant_item: Callable[[object, str, dict, dict], bool] | None = None
    # after a claim paid at least one: (player_data, activity_id, timestamp)
    claimed: Callable[[object, str, int], None] | None = None


@dataclass(frozen=True, kw_only=True)
class SideStoryPlay(Content):
    """The own play of a side story; it answers to the activity ids it serves."""

    # state of a live event, at login and stage unlocks: (player_data, activity_id, timestamp)
    refresh: Callable[[object, str, int], object]
    # the admin resets the daily limits: (player_data, activity_id, timestamp)
    limits_reset: Callable[[object, str, int], None] | None = None
    # the client's view of a reply, in place: (player_data, response_data, deleted), deleted is None at login
    project: Callable[[object, dict, dict | None], None] | None = None
    # After all start checks, reserve event tickets or return a refusal before either balance changes.
    reserve_battle: Callable[[object, dict | None, object, str | None, bool], str | None] | None = None
    # an accepted battle starts: (player_data, attempt, request_json), keep what settlement needs
    battle_started: Callable[[object, dict, dict], None] | None = None
    # on a fog unlock request for this event: (player_data, activity_id, stage_id) -> error text or None
    unlock_stage_fog: Callable[[object, str, str], str | None] | None = None
    # missions the play counts and pays itself, asked by activity id
    missions: MissionPlay | None = None
    # reward track the player claims from, asked by activity id
    milestones: MilestonePlay | None = None
    # medal templates the play awards itself, so the event's medal report counts them as supported
    medal_templates: frozenset[str] | None = None
    # field of the event's state that holds the token balance, None for an event without a token
    coin_field: str | None = "coin"
    # At token payout, after matching the activity's item id, in place of a shop deposit: (player_data, activity_id, count)
    grant_token: Callable[[object, str, int], None] | None = None


def table_rows():
    return const_json_loader[ACTIVITY_TABLE]["basicInfo"]


REOPENED_PAGES = frozenset(local_reopen_ids(kind="page"))
CHECK_IN_OWNERS = {record.check_in: record.id for record in RECORDS if record.check_in and record.reopen}


def in_window(row, timestamp: int) -> bool:
    if row["startTime"] <= timestamp <= row["rewardEndTime"]:
        return True
    if owner := CHECK_IN_OWNERS.get(row["id"]):
        from ..side_story.events import current_side_story_battle_end

        end = current_side_story_battle_end(owner)
        return end is not None and row["startTime"] <= timestamp <= end
    if row["id"] in REOPENED_PAGES:
        from ..side_story.events import side_story_rewards_open

        return side_story_rewards_open(timestamp, row["id"])
    return False
