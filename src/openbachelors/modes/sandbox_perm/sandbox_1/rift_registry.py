"""The rifts of 沙洲遗闻 (sandbox_1): what differs from one rift to the next."""
from collections.abc import Callable, Mapping
from dataclasses import dataclass

from ....registry import Entry, Registry
from ...run_economy import economy


UPGRADE_TARGET = "sandbox_1_subquest_04"
REVEAL_TARGET = "sandbox_1_subquest_05"


@dataclass(frozen=True)
class RiftTarget:
    """The block and initial progress of one variant main objective."""

    stage: str
    kind: int
    count: int = 1
    reveal: int = 0
    marked: bool = True
    npc: str | None = None


@dataclass(frozen=True, kw_only=True)
class Rift(Entry):
    """One rift; its id is the official rift id."""

    # the fields of a booking, as a new dict: () -> reservation
    reservation: Callable
    # the answers of the order dialogs that book it: ((dialog id, (answer, ...)), ...)
    order_answers: tuple[tuple[str, tuple[str, ...]], ...] = ()
    # raid group -> (enemy, number of its captured item)
    prey: Mapping[str, tuple[str, int]] | None = None

    # A fixed rift is cleared once and keeps its own saved visit; fixed rifts are registered in clearing order.

    # extra key of its visit; None = a variant rift, booked anew at a pressure level
    state_key: str | None = None
    # the won ordinary battle that prepares it: (node id, stage id)
    order: tuple[str, str] | None = None
    # id of the rift to clear first
    previous: str | None = None
    # its map, by which a battle or a night finds it
    map_id: str | None = None
    # its main objective counts up to this
    target_count: int = 1
    # rune of every battle on its map
    map_rune: str | None = None
    # it is created: (detail, state, min_distances) -> dungeon
    build: Callable | None = None
    # it is settled; core_complete only on the first clear: (*, core_complete) -> (items, score)
    clear_award: Callable | None = None
    # a battle on its map starts, after the attempt has its fields: (rift state, dungeon, attempt)
    rift_battle_started: Callable | None = None
    # a battle on its map is reported, before anything of it is settled:
    # (world, rift state, attempt, output, *, won, retreat) -> error reply or None
    battle_reported: Callable | None = None
    # a raid battle on its map is settled: (world, rift state, dungeon, attempt, output, *, won, retreat)
    # -> ([enemies before, after], whether the rift is lost) or an error reply
    raid_battle: Callable | None = None
    # the day on its map ends, before the blocks are renewed: (world, rift state, dungeon, day) -> error reply or None
    day_ending: Callable | None = None
    # a new day on its map starts: (rift state, *, day) -> ids of the operators who cannot join
    unavailable: Callable | None = None

    # A variant rift.

    # its maps are the hunting ones, and one ordinary block becomes an encounter
    hunting: bool = False
    # the main targets of a booking, by official target id
    targets: Mapping[str, RiftTarget] | None = None
    # animal group on the target block: (target id, level) -> group or None; may draw
    raid_group: Callable | None = None
    # the sub objectives a booking can draw: (map_id) -> ids
    sub_targets: Callable | None = None
    # pressure runes: (level) -> runes, or None for an unknown level
    runes: Callable | None = None
    # it is settled: (level, *, core_complete, legacy) -> (items, score)
    award: Callable | None = None
    # what a met sub objective adds: key of riftConst that names the item
    sub_reward: str | None = None
    # it is laid out: (level) -> (days fewer, stage ids of the resource blocks)
    pressed: Callable | None = None
    # it is laid out, before the stages are checked: (dungeon, detail, rift state)
    built: Callable | None = None
    # a raid on the target block is reported: (world, raid, output, *, won, retreat, dropped)
    # -> whether the target fell, None refuses the report
    target_cleared: Callable | None = None
    # it is settled with the main objective met: (world, rift state)
    cleared: Callable | None = None
    # drinks are brewed while in it: (rift state, energy) -> energy
    drink_energy: Callable | None = None

    @property
    def variant(self) -> bool:
        return self.state_key is None


def fixed_reservation(rift_id, map_id, main_target, *, climate="sandbox_1_climate_01", effect=""):
    return {
        "rift": rift_id, "mainTarget": main_target, "subTarget": "",
        "climate": climate, "terrain": "sandbox_1_landscape_01",
        "map": map_id, "enemy": "sandbox_1_enemy_none", "effect": effect,
        "difficulty": "", "team": "",
    }


def fixed_award(rift_id, *, core_complete):
    """Items and score of a fixed rift; nothing without a first clear."""
    if not core_complete:
        return [], 0
    items = [{"id": f"sandbox_1_{item}", "count": count} for item, count in economy("rift.fixed_awards")[rift_id].items()]
    return items, economy("rift.fixed_scores")[rift_id]


def _rifts():
    from . import (
        fixed_dungeon_1, fixed_dungeon_2, fixed_dungeon_3, fixed_dungeon_4, fixed_dungeon_5, hunt_dungeon_1,
        random_dungeon_1,
    )

    return (
        fixed_dungeon_1.ENTRY, fixed_dungeon_2.ENTRY, fixed_dungeon_3.ENTRY, fixed_dungeon_4.ENTRY,
        fixed_dungeon_5.ENTRY, random_dungeon_1.ENTRY, hunt_dungeon_1.ENTRY,
    )


RIFTS: Registry[Rift] = Registry("sandbox-1-rifts", _rifts)


def variant_rift(rift_id):
    entry = RIFTS.get(rift_id)
    return entry if entry and entry.variant else None


def rift_on_map(map_id):
    """The fixed rift of this map."""
    return next((entry for entry in RIFTS if entry.map_id == map_id), None)
