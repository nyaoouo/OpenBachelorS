"""act12d6 刻俄柏的灰蕈迷境: the endings 茫然行者 and 归于荒野 and the hidden floor VI."""
from ..game import roguelike_theme
from ..route import has_route_relic
from .incidents import relic
from .relics import KEY


GUN, CASE = relic(168), relic(169)
KEY_FLOOR, LAST_FLOOR, HIDDEN_FLOOR = 3, 5, 6
# floor -> the boss which ends it, before a held relic changes it (`change_stage`, relics.py)
BOSS_STAGES = {LAST_FLOOR: "ro_b_4", HIDDEN_FLOOR: "ro_b_6"}


class EndingRoute:
    """The boss of floors V and VI, the way on to floor VI and the key to it (PRTS 进入方式)."""

    def build_floor(self, index, floor, seed, types, *, finale, route):
        if stage := BOSS_STAGES.get(floor):
            route = {"stages": (stage,), "scene": None, "extra_floor": False}
        return super().build_floor(index, floor, seed, types, finale=finale, route=route)

    def can_continue_ending(self, current, progress, stage_id):
        return (
            self.logical_floor(current["player"]["cursor"]["zone"]) == LAST_FLOOR
            and roguelike_theme(self.theme_id)["stages"][stage_id]["isBoss"] and has_route_relic(current, GUN)
        )

    def leave_node(self, *, advance_floor=False):
        if self.procedural_seed() is not None:
            current = self.player_data["rlv2"]["current"]
            stage_id = self.node_stage(self.get_current_node())
            # The boss cell of floor V is no exit of its floor.
            advance_floor = advance_floor or stage_id is not None and self.can_continue_ending(current, {}, stage_id)
        super().leave_node(advance_floor=advance_floor)

    def accepted_battle_route_reward(self, current, stage_id, result, reward):
        if (
            result[0] and self.logical_floor(current["player"]["cursor"]["zone"]) == KEY_FLOOR
            and roguelike_theme(self.theme_id)["stages"][stage_id]["isBoss"]
            and has_route_relic(current, CASE) and not has_route_relic(current, KEY)
        ):
            return KEY
        return super().accepted_battle_route_reward(current, stage_id, result, reward)
