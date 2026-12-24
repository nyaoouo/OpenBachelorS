from collections.abc import Callable
from dataclasses import dataclass

from ..registry import Entry


@dataclass(frozen=True, kw_only=True)
class ModuleMissions(Entry):
    """The missions of one module that its own code counts; the id is the module's, the key its operator."""

    # the mission ids it counts: the template rules skip them, and their partial counts are saved
    missions: tuple[str, ...]
    # a counted battle with the operator deployed, before the template missions: (player_data, attempt, squad)
    operator_deployed: Callable
