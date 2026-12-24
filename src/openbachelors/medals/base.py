from collections.abc import Callable
from dataclasses import dataclass
from functools import cached_property

from ..registry import Entry


@dataclass(frozen=True)
class CounterInput:
    """What a counter may read."""

    player_data: object
    totals: dict | None  # lifetime mission counters
    timestamp: int
    known_chars: dict | None = None  # {charId: char}, when the caller has it already

    @cached_property
    def chars(self) -> dict:
        if self.known_chars is not None:
            return self.known_chars
        return {char["charId"]: char for _, char in self.player_data["troop"]["chars"]}


@dataclass(frozen=True, kw_only=True)
class Counter(Entry):
    """A medal template whose progress is read from the save; its id is the template name."""

    # when progress or a milestone is asked: (data, unlockParam) -> (current, target); None = no evidence in the save
    value: Callable[[CounterInput, list[str]], tuple[int, int] | None]
    # at the end of every request: (pending delta) -> True when it wrote an input, so progress is republished
    written: Callable[[dict], bool] | None = None
    # at the start and end of every request: the lifetime mission counter the value reads; a change republishes progress
    total: str | None = None


@dataclass(frozen=True, kw_only=True)
class Milestone(Entry):
    """A medal template that is met or not, with no progress to show; its id is the template name."""

    # when medals are refreshed: (data, unlockParam) -> True awards the medal
    met: Callable[[CounterInput, list[str]], bool]


@dataclass(frozen=True, kw_only=True)
class BattleRule(Entry):
    """One family of battle conditions; its keys are the medal templates it judges."""

    # listing a suite's medals, for the resource build and event medals: (suite, rules) -> ids a battle can award
    supported: Callable[[object, list], set[str]]
    # settling an accepted, non-practice battle: (player_data, suite, rules, attempt, summary, timestamp) -> ids met
    # (with `every_run`, also a failed or practice one)
    qualify: Callable[[object, object, list, dict, dict, int], set[str]]
    # publishing progress, after a battle and in the medal sync: (player_data, suite, rules, timestamp)
    # -> {medal id: (current, target)} of the rules that keep a counter
    progress: Callable[[object, object, list, int], dict[str, tuple[int, int]]] | None = None
    # an accepted battle starts: (player_data, attempt, request_json); keeps in attempt what the settlement needs
    battle_started: Callable[[object, dict, dict], None] | None = None
    # failed and practice battles of an event count too
    every_run: bool = False
