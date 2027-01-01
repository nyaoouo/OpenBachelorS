"""act1sandbox 沙中之火: the parts of a run and the moments at which the core calls them."""
from __future__ import annotations

from collections.abc import Callable, Mapping
from dataclasses import dataclass, field
from typing import TYPE_CHECKING

from ....registry import Entry, Registry

if TYPE_CHECKING:
    from .world import World


@dataclass(frozen=True, kw_only=True)
class Part(Entry):
    """A part of the rules in a module of its own; every hook gets the running World."""

    # a new run, after the state of the core and of the parts before it: (world)
    created: Callable[[World], None] | None = None
    # the day counter has moved, decisions and blocks are renewed: (world)
    day_started: Callable[[World], None] | None = None
    # a request to a block that passed the checks of the core: (world, node_id) -> refusal text or None
    battle_refused: Callable[[World, str], str | None] | None = None
    # decision and stamina are spent: (world, attempt, response); add runes to response["extraRunes"], keep what
    # the settlement needs in attempt
    battle_started: Callable[[World, dict, dict], None] | None = None
    # a reported battle, once: (world, attempt, output, outcome); outcome is {"won", "retreat", "rewards", "counts",
    # "randomRewards", "costItems"} and may be changed
    battle_finished: Callable[[World, dict, dict, dict], None] | None = None
    # points of a run by line of the settlement page: (world) -> {line: points}, lines as in world.LINES
    score: Callable[[World], dict[str, int]] | None = None
    # the run is over and scored: (world, result, points), result is fail, abort or success
    ended: Callable[[World, str, int], None] | None = None
    # requests the part answers: last piece of the route -> (world, request) -> reply
    actions: Mapping[str, Callable[[World, dict], dict]] = field(default_factory=dict)


def _parts():
    from . import economy, encounters, endings, exploration, preparation, raids, stamina, tech, weather

    return (
        weather.ENTRY, stamina.ENTRY, tech.ENTRY, raids.ENTRY, exploration.ENTRY, economy.ENTRY,
        encounters.ENTRY, endings.ENTRY, preparation.ENTRY,
    )


# Registration order is the order of the calls: what a later part reads, an earlier one has written.
PARTS: Registry[Part] = Registry("act1sandbox-parts", _parts)
