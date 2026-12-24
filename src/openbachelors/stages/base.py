from collections.abc import Callable
from dataclasses import dataclass

from ..registry import Entry
from ..util.battle_facts import Battle


@dataclass(frozen=True, kw_only=True)
class KeyItem(Entry):
    """A story key item with a battle source; its id is the item id."""

    # a passed battle, no practice, of a stage that drops the item: (battle) -> True grants it, once ever
    earned: Callable[[Battle], bool]


@dataclass(frozen=True, kw_only=True)
class PassRule(Entry):
    """One PassStageWith* condition; its id is the template name."""

    # reading an extraCondition row: (parameters after the stage list) -> predicate over Battle, None for a malformed row
    parse: Callable[[list[str]], Callable[[Battle], bool] | None]
