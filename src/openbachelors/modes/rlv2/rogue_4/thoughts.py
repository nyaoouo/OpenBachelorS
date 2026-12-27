"""rogue_4 萨卡兹的无终奇语: the 思绪 which won battles drop."""
from random import Random

from ...run_economy import economy
from .duel import DUEL_STAGES
from .nodes import thought_pool


class ThoughtMixin:
    """What a rogue_4 run does for 思绪 as battle drops."""

    def battle_drops(self, current, stage_id):
        drops = tuple(super().battle_drops(current, stage_id))
        if stage_id in DUEL_STAGES:
            return drops
        place = f"{current['player']['cursor']['zone']}:{self.get_current_node()['index']}"
        rng = Random(f"{self.procedural_seed()}:battle-thought:{place}")
        if rng.random() >= economy("battle.thought_chance"):
            return drops
        return (*drops, (rng.choice(thought_pool(("WISH", "INSPIRATION"))),))
