from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from typing import TYPE_CHECKING

from ..const.filepath import ACTIVITY_TABLE
from ..content.base import Content
from ..registry import Entry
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
    # claim of missions the page counts and pays itself: (player_data, activity_id, mission_ids, timestamp) -> items
    claim_missions: Callable[[object, str, list, int], list] | None = None
    # after a new Integrated Strategies settlement: (player_data, activity_id, brief, facts)
    roguelike_settled: Callable[[object, str, dict, list], None] | None = None
    # routes only this module uses, mounted by app.py
    router: APIRouter | None = None


@dataclass(frozen=True, kw_only=True)
class MissionPlay:
    """Missions that a side story counts itself, and may pay itself."""

    # mission refresh, for a template that is no stage clear: (player_data, rule, activity_id, stages) ->
    # (target, value), None for an unknown one
    progress: Callable[[object, dict, str, dict], tuple[int, int] | None]
    # mission claim, before an ACTIVITY_ITEM reward is paid: (activity_id, reward); without it only the event's token is
    item_allowed: Callable[[str, dict], bool] | None = None
    # mission claim, to pay an ACTIVITY_ITEM reward, set together with item_allowed: (player_data, activity_id, reward)
    grant_item: Callable[[object, str, dict], None] | None = None
    # after a claim paid at least one mission: (player_data, activity_id)
    claimed: Callable[[object, str], None] | None = None


@dataclass(frozen=True, kw_only=True)
class MilestonePlay:
    """The reward track of an event, whose state keeps it as `milestone` {point, got}; the claim routes are shared."""

    # a claim: (activity_id) -> {milestone id: (points it needs, its rewards)}, in the order they are paid
    rows: Callable[[str], dict[str, tuple[int, list[dict]]]]
    # after a claim paid at least one: (player_data, activity_id, timestamp)
    claimed: Callable[[object, str, int], None] | None = None


@dataclass(frozen=True, kw_only=True)
class SideStoryPlay(Content):
    """The own play of a side story; it answers to the activity ids it serves."""

    # state of a live event, at login and stage unlocks: (player_data, activity_id, timestamp)
    refresh: Callable[[object, str, int], object]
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


def table_rows():
    return const_json_loader[ACTIVITY_TABLE]["basicInfo"]


def in_window(row, timestamp: int) -> bool:
    return row["startTime"] <= timestamp <= row["rewardEndTime"]
