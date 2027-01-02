"""Calls into stage content; the hooks whose results have to be combined have a helper here."""
from collections.abc import Iterator

from ..registry import Registry
from .base import Content


def _entries():
    # Imported at call time: content modules import quest.stage, which imports this package.
    from .. import activities, stages

    return (*activities.SIDE_STORIES, *stages.REGISTRY)


REGISTRY: Registry[Content] = Registry("content", _entries)


def project_side_story(player_data, response_data, deleted):
    from ..activities import ACTIVITIES, SIDE_STORIES

    for project in (*SIDE_STORIES.hooks("project"), *ACTIVITIES.hooks("project")):
        project(player_data, response_data, deleted)


def side_story_battle_started(player_data, attempt, request_json):
    from ..activities import SIDE_STORIES
    from ..side_story.events import mainline_event

    if activity_id := attempt.get("sideStoryActivityId"):
        play = SIDE_STORIES.get(activity_id)
        if play is not None and play.battle_started is not None:
            play.battle_started(player_data, attempt, request_json)
    elif not attempt["practice"] and "openedRetro" not in attempt:
        # A switch between start and settlement must not create or redirect chapter bonuses.
        attempt["mainlineEventId"] = mainline_event(attempt)


def stage_unlockable(player_data, stage_id: str) -> bool:
    return all(hook(player_data, stage_id) is not False for hook in REGISTRY.hooks("stage_unlockable"))


def stage_playable(player_data, stage_id: str) -> bool:
    return all(hook(player_data, stage_id) is not False for hook in REGISTRY.hooks("stage_playable"))


def furniture_rewards(timestamp: int) -> Iterator[dict]:
    for hook in REGISTRY.hooks("furniture_rewards"):
        yield from hook(timestamp)
