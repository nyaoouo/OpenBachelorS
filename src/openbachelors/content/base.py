from __future__ import annotations

from collections.abc import Callable, Iterable
from dataclasses import dataclass
from typing import TYPE_CHECKING

from ..registry import Entry

if TYPE_CHECKING:
    from fastapi import APIRouter


@dataclass(frozen=True, kw_only=True)
class Content(Entry):
    """What one piece of content adds at the named moments of the game; every hook is optional."""

    # routes only this module uses, mounted by app.py
    router: APIRouter | None = None
    # new save, to change the template in place: (template, timestamp)
    fresh_template: Callable[[dict, int], None] | None = None
    # login, idempotent: (player_data, timestamp)
    synced: Callable[[object, int], object] | None = None
    # before a stage record is created: (player_data, stage_id) -> None for another's stage, False refuses
    stage_unlockable: Callable[[object, str], bool | None] | None = None
    # before an existing stage record is used, at every stage lookup: (player_data, stage_id) -> as above
    stage_playable: Callable[[object, str], bool | None] | None = None
    # a battle report arrived, before the settlement, for an event that scores its own battles:
    # (player_data, attempt, summary) -> complete state to settle with, None for another's battle
    battle_judged: Callable[[object, dict, dict], int | None] | None = None
    # in the settlement, after the stage's own rewards and before linked stages and unlocks, never for practice or lost
    # battles: (player_data, attempt, stage_config, battle_times)
    battle_paid: Callable[[object, dict, dict, int], None] | None = None
    # after the settlement and before missions are counted, also for practice and lost battles:
    # (player_data, attempt, summary, response, first_complete); first_complete only says that the stage had no three
    # stars before this battle, whatever this one brought
    battle_counted: Callable[[object, dict, dict, dict, bool], None] | None = None
    # after missions and event medals, also for practice and lost battles:
    # (player_data, attempt, summary, response, timestamp)
    battle_settled: Callable[[object, dict, dict, dict, int], None] | None = None
    # after a story stage is finished: (player_data, stage_id, response, timestamp)
    story_finished: Callable[[object, str, dict, int], None] | None = None
    # the admin graduates the main story, after its stage records are written: (player_data, timestamp)
    graduated: Callable[[object, int], None] | None = None
    # the admin graduates the permanent stories, after their stage records are written, once per story:
    # (player_data, retro_id, timestamp)
    retro_graduated: Callable[[object, str, int], None] | None = None
    # furniture this content can award, which the shop then leaves out: (timestamp)
    furniture_rewards: Callable[[int], Iterable[dict]] | None = None
