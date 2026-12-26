"""Medal rules by template: the counters read from the save and the families judged from a battle."""
from ..registry import Registry
from . import counters, milestones
from .base import BattleRule, Counter, Milestone


def _battle_rules():
    # Imported at call time: the rules import medals.award, which imports this package.
    from .battle_rules import (
        battle_heal, deep_sea_components, device_state, enemy_kills, same_battle_at_most, same_battle_positive,
        scoped_totals, vec_break_v2,
    )

    return (
        scoped_totals.ENTRY,
        same_battle_positive.ENTRY,
        enemy_kills.ENTRY,
        deep_sea_components.ENTRY,
        same_battle_at_most.ENTRY,
        device_state.ENTRY,
        battle_heal.ENTRY,
        vec_break_v2.ENTRY,
    )


def _counters():
    # Imported at call time: the modules import medals.award, which imports this package.
    from . import auto_chess_perm, crisis_v2

    return counters.ENTRIES + crisis_v2.ENTRIES + auto_chess_perm.ENTRIES


COUNTERS: Registry[Counter] = Registry("medal-counters", _counters)
MILESTONES: Registry[Milestone] = Registry("medal-milestones", lambda: milestones.ENTRIES)
BATTLE_RULES: Registry[BattleRule] = Registry("battle-rules", _battle_rules)
