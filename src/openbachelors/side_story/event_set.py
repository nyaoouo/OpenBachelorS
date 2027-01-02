"""The set of historical events this server opens itself: listed, woken and handed back (ours)."""
from collections.abc import Mapping
from dataclasses import dataclass

from ..const.filepath import ACTIVITY_TABLE, RETRO_TABLE, STAGE_TABLE
from ..resource.state import active_resources
from ..util.const_json_loader import const_json_loader
from ..util.faketime import faketime
from .local_reopen import local_reopen_ids
from .reopen import (
    DEFAULT_BATTLE_END, ReopenWindow, _configured_window, _reopen_problem, active_reopen, build_reopen_window,
    effective_reopen_id, reopen_successor, side_story_basic,
)


OPEN, KEPT = "open", "kept"
_active = (None, None, None, None)


@dataclass(frozen=True)
class EventSet:
    """The listed events, the windows of the open ones and those whose shared stages were handed back."""

    listed: tuple[str, ...]             # oldest event first
    open: Mapping[str, ReopenWindow]
    kept: tuple[str, ...]

    def dated(self) -> tuple[str, ...]:
        return self.listed or tuple(self.open)

    def with_files(self) -> frozenset[str]:
        return frozenset((*self.open, *self.kept))


def _switched_on(settings):
    from ..features.event_cards import SETTING

    return settings.get(SETTING) is True


def _official_windows(activity_id):
    # Lazy: the features import side_story modules that read this one.
    from ..features.event_cards.cards import editions, official_windows

    return official_windows(editions(activity_id))


def _unclaimed(activity_id, now):
    """Whether no official run of the event or an edition is on or ahead, and no rerun holds its stages."""
    if side_story_basic(activity_id) is None or reopen_successor(activity_id):
        return False
    return all(end < now for _, end in _official_windows(activity_id))


def listable(now: int) -> tuple[str, ...]:
    """The events a build may open, oldest first."""
    return tuple(
        activity_id for activity_id in reversed(local_reopen_ids())
        if _unclaimed(activity_id, now) and not _reopen_problem(activity_id, side_story_basic(activity_id))
    )


def next_listing(now: int) -> int | None:
    """One second after the next official end that can put an event back on the list."""
    return min((
        end + 1 for activity_id in local_reopen_ids() if side_story_basic(activity_id) is not None
        for _, end in _official_windows(activity_id) if end >= now
    ), default=None)


def _woken(settings):
    woken = settings.get("wokenEvents", {})
    if not isinstance(woken, dict) or any(state not in (OPEN, KEPT) for state in woken.values()):
        raise ValueError("已唤醒活动的记录无法识别。")
    return dict(woken)


def _chosen(settings):
    return _configured_window(settings["sideStoryReopen"]) if effective_reopen_id(settings) else None


def _listed(settings):
    """The stored list without what the tables in memory no longer allow; the clock never adds to it."""
    now = int(faketime())
    return tuple(activity_id for activity_id in settings.get("listedEvents", ()) if _unclaimed(activity_id, now))


def _event_set(listed, woken, chosen):
    opened = {key: build_reopen_window(DEFAULT_BATTLE_END, key) for key in listed if woken.get(key) == OPEN}
    if chosen is not None and chosen.activity_id in listed:
        opened[chosen.activity_id] = chosen
    return EventSet(listed, opened, tuple(key for key in listed if woken.get(key) == KEPT and key not in opened))


def _chosen_only(window):
    return EventSet((), {window.activity_id: window} if window else {}, ())


def planned(settings, now: int) -> EventSet:
    """The set a build from these settings publishes."""
    if not _switched_on(settings):
        return _chosen_only(_chosen(settings))
    return _event_set(listable(now), _woken(settings), _chosen(settings))


def active_events() -> EventSet:
    """The set the running server serves, from the list the active publication stored."""
    global _active
    active = active_resources()
    if active is None or not _switched_on(active.settings):
        return _chosen_only(active_reopen())
    activity, stage = const_json_loader[ACTIVITY_TABLE].json_obj, const_json_loader[STAGE_TABLE].json_obj
    revision, cached_activity, cached_stage, events = _active
    if revision != active.revision or cached_activity is not activity or cached_stage is not stage:
        events = _event_set(_listed(active.settings), _woken(active.settings), _chosen(active.settings))
        _active = (active.revision, activity, stage, events)
    return events


def shared_stages(activity_id) -> tuple[str, ...]:
    """Stage ids of the event that its permanent version uses too."""
    zones = const_json_loader[ACTIVITY_TABLE]["zoneToActivity"]
    permanent = const_json_loader[RETRO_TABLE]["stageList"]
    return tuple(
        stage_id for stage_id, row in const_json_loader[STAGE_TABLE]["stages"]
        if stage_id in permanent and row["zoneId"] in zones and zones[row["zoneId"]] == activity_id
    )


def changed(settings, *, wake=(), back=(), drop=()) -> dict:
    """New settings with events woken, their shared stages handed back or the events removed."""
    if not _switched_on(settings) or not {*wake, *back, *drop} <= set(listed := _listed(settings)):
        raise ValueError("活动不在本地开放列表中。")
    woken = _woken(settings)
    opened = set(_event_set(listed, woken, _chosen(settings)).open)
    woken.update({activity_id: OPEN for activity_id in wake if activity_id not in opened})
    opened.update(wake)
    for activity_id in back:
        if activity_id not in opened or not shared_stages(activity_id):
            raise ValueError("这个活动没有可交还的关卡。")
        woken[activity_id] = KEPT
    for activity_id in drop:
        woken.pop(activity_id, None)
    new = {**settings, "wokenEvents": woken}
    if (choice := settings.get("sideStoryReopen")) and choice.get("activityId") in (*back, *drop):
        new["sideStoryReopen"] = None
    return new
