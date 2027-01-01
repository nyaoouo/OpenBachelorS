from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from typing import TYPE_CHECKING

from ...registry import Entry

if TYPE_CHECKING:
    from fastapi import APIRouter


@dataclass(frozen=True, kw_only=True)
class Topic(Entry):
    """A version of the mode; its id is the topic id of sandbox_perm_table and of its reward shop."""

    # topicTemplate of the topic, which names its part of sandboxPerm.template, sandboxPerm.summary and the table
    template: str
    # every route of the version, mounted by app.py
    router: APIRouter
    # state of the topic while the mode is open, at login and before each action of the mode:
    # (player_data, topic_id, timestamp) -> the row of sandboxPerm.summary
    refresh: Callable[[object, str, int], dict]
    # the client's form of a reply, changed in place: (player_data, response_data, deleted);
    # deleted is None for the login reply, which holds the whole state
    project: Callable[[object, dict, dict | None], None]
    # counted achievements of the archive, for every reply: (detail, theme, extra) -> {id: [value, target]}
    achievement_progress: Callable[[dict, dict, dict], dict]
    # the medal templates medal_progress judges
    medal_templates: frozenset[str]
    # an unearned medal of these templates that names the topic: (detail, theme, template, args, progress) ->
    # (value, target)
    medal_progress: Callable[[dict, dict, str, list, dict], tuple[int, int]]
    # name of the templateShop whose id is the topic's
    shop_name: str
    # reward tiers of that shop, each a tuple of good rows
    shop: tuple
    # of a local topic: () -> True while the published client tables hold it; its rows are then in the server's table
    available: Callable[[], bool] | None = None
    # login, idempotent, after the other repairs: (player_data, timestamp)
    synced: Callable[[object, int], None] | None = None
    # /story/finishStory, for any story: (player_data, story_id, response, timestamp)
    story_read: Callable[[object, str, dict, int], None] | None = None
    # before the medals of a topic with saved state are judged: (player_data, topic_id, theme)
    before_medals: Callable[[object, str, dict], None] | None = None
    # the admin graduates the account: (player_data, timestamp)
    graduated: Callable[[object, int], None] | None = None
