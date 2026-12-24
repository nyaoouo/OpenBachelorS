"""Calls into stage content; the hooks whose results have to be combined have a helper here."""
from collections.abc import Iterator

from ..registry import Registry
from .base import Content


def _entries():
    # Imported at call time: content modules import quest.stage, which imports this package.
    from .. import activities, stages

    return (*activities.SIDE_STORIES, *stages.REGISTRY)


REGISTRY: Registry[Content] = Registry("content", _entries)


def stage_unlockable(player_data, stage_id: str) -> bool:
    return all(hook(player_data, stage_id) is not False for hook in REGISTRY.hooks("stage_unlockable"))


def stage_playable(player_data, stage_id: str) -> bool:
    return all(hook(player_data, stage_id) is not False for hook in REGISTRY.hooks("stage_playable"))


def furniture_rewards(timestamp: int) -> Iterator[dict]:
    for hook in REGISTRY.hooks("furniture_rewards"):
        yield from hook(timestamp)
