"""The goods (货物) among the engine parts of rogue_6 黑流树海: how each gains value, sells and is exchanged."""
import random
from collections.abc import Callable, Mapping
from dataclasses import dataclass, field

from ....registry import Entry, Registry
from ...run_economy import economy


@dataclass(frozen=True, kw_only=True)
class Good(Entry):
    """What one goods part does; the id is its scrap id. A part with no play of its own has no entry."""

    # an accepted action, per action: {"battle" | "reveal" | "recruit" | "nonbattle" | "shop": value gained}
    gains: Mapping[str, int] = field(default_factory=dict)
    # a battle was accepted, in place of its gain: (perfect, frostcrystal_defeat) -> value gained, None = it breaks
    battle: Callable | None = None
    # a move was accepted: (run, player, slot, distance) -> value gained
    moved: Callable | None = None
    # the most value a gain can bring it to
    value_cap: int | None = None
    # another part enters the box: value gained
    acquired_gain: int = 0
    # parts which enter the box with it
    byproducts: tuple[str, ...] = ()
    # a floor is entered for the first time: each one held brings this part
    zone_gift: str | None = None
    # a merchant of any run buys it at its value; the others only one of an ordinary run
    sold_in_any_run: bool = False
    # shelf refreshes that selling it brings
    sale_refreshes: int = 0
    # 失与得 never gives it for a delivered part
    never_exchanged: bool = False
    # 失与得 gives one of these for it, on a result of its own
    exchanged_for: tuple[str, ...] = ()


SEED = "rogue_6_scrap_G_01"
BLACKFLOW_MOSS_BALL = "rogue_6_scrap_G_08"


def _break_or_gain(perfect, frostcrystal_defeat):
    if perfect is False or frostcrystal_defeat:
        return None
    return 4 if perfect is True else 0


def _wave(run, player, slot, distance):
    rng = random.Random(f"{run['map_seed']}:{slot}:{len(player['trace'])}:wave")
    return rng.choice(economy("parts.wave_gain"))


def _leak(run, player, slot, distance):
    return -2


def _burn_gold(run, player, slot, distance):
    if player["property"]["gold"] <= 0:
        return 0
    player["property"]["gold"] -= 1
    return 3


def _travel(run, player, slot, distance):
    return max(0, distance)


_ENTRIES = (
    Good(id=SEED, never_exchanged=True),
    Good(id="rogue_6_scrap_G_02", gains={"battle": 2}),
    Good(id="rogue_6_scrap_G_03", gains={"reveal": 1}),
    Good(id="rogue_6_scrap_G_04", gains={"recruit": 3}),
    Good(id="rogue_6_scrap_G_05", moved=_wave, value_cap=999),
    Good(id="rogue_6_scrap_G_06", battle=_break_or_gain),
    Good(id="rogue_6_scrap_G_07", acquired_gain=1, byproducts=(BLACKFLOW_MOSS_BALL,) * 3, sold_in_any_run=True),
    Good(id=BLACKFLOW_MOSS_BALL, sold_in_any_run=True, never_exchanged=True),
    Good(id="rogue_6_scrap_G_09", acquired_gain=4),
    Good(id="rogue_6_scrap_G_10", moved=_leak),
    Good(id="rogue_6_scrap_G_12", never_exchanged=True),
    Good(
        id="rogue_6_scrap_G_13", never_exchanged=True,
        exchanged_for=tuple(f"rogue_6_scrap_G_{number:02d}" for number in (4, 6, 7, 9, 10, 11, 14, 16, 17, 18)),
    ),
    Good(id="rogue_6_scrap_G_14", moved=_burn_gold),
    Good(id="rogue_6_scrap_G_15", gains={"nonbattle": 2, "shop": 2}),
    Good(id="rogue_6_scrap_G_16", moved=_travel, sold_in_any_run=True),
    Good(id="rogue_6_scrap_G_17", gains={"battle": 6}),
    Good(id="rogue_6_scrap_G_18", gains={"shop": 10}, sale_refreshes=1),
    Good(id="rogue_6_scrap_G_19", zone_gift=SEED),
)
GOODS: Registry[Good] = Registry("rlv2-goods-parts", lambda: _ENTRIES)
