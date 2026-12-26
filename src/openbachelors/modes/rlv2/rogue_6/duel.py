"""狭路相逢: its scene, its battle result and the pay of a won duel."""
import logging
import re
from random import Random

from ...run_economy import economy
from ..game import RUN_PROGRESS, roguelike_battle_result, roguelike_theme
from ..battle_pay import PROFESSIONS
from .report import duel_result
from .scrap import MORE_PARTS, draw_weights
from ..items import battle_rewards
from .talents import apply_squad_battle_reward, has_life_game_node
from ....util.run_random import weighted_sample


logger = logging.getLogger(__name__)

DUEL_NODE = 262144
DUEL_BATTLES = {"choice_ro6_sala1_3": ("ro6_duel_1",), "choice_ro6_sala2_3": ("ro6_duel_2",)}
# Base experience and Originium Ingots from https://prts.wiki/w/沉沦者的黑流树海
_PAY = {"ro6_duel_1": (13, 3), "ro6_duel_2": (18, 3)}
_WON = 3
# The draw of the parts of the left and the middle enemy; the right one gives a relic.
_PART_DRAWS = {1: "duel_left", 2: "duel_middle"}
_TICKET_KINDS = {
    "single": PROFESSIONS,
    "double": ("double_1", "double_2", "double_3", "double_4"),
    "vip": ("double_1_vip", "double_2_vip", "double_3_vip", "double_4_vip"),
    "quad": ("quad_melee", "quad_ranged"),
    "senior_quad": ("quad_melee_discount", "quad_ranged_discount"),
    "all": ("all",),
    "senior_all": ("all_discount",),
}


def _mix(**shares):
    """{ticket: whole weight} of a row from the share of each group, split equally inside the group."""
    return {
        kind: share * 8 // len(_TICKET_KINDS[group]) for group, share in shares.items() for kind in _TICKET_KINDS[group]
    }


def _duel_tickets(enemy, stage_id):
    """The ticket kinds of the rows of a won duel."""
    return tuple(_mix(**shares) for shares in economy("duel.ticket_weights")[enemy][stage_id])


def duel_scene(floor, seed, weights=None):
    """The entry scene of a duel node: 原始娱乐 leads to 搏杀, 掠夺成性 to 共斗."""
    weights = weights or economy("duel.scene_weights")
    shares = dict(zip(("scene_ro6_sala1_enter", "scene_ro6_sala2_enter"), weights[floor]))
    return weighted_sample(Random(seed), shares)[0]


def duel_drops(group, seed, start, relics, more):
    """The group of a won duel after its tickets: parts to pick from, `more` than usual, or one rare relic."""
    rng = Random(f"{seed}:prize")
    if group in _PART_DRAWS:
        count = economy("duel.part_options")[group] + more
        return [weighted_sample(rng, draw_weights(_PART_DRAWS[group], start), count)]
    by_relic = economy("duel.relic_weights")
    listed = {item: by_relic.get(re.sub(r"_[abc]$", "", item), 0) for item, _ in relics}
    weights = {item: count for item, count in listed.items() if count} or dict.fromkeys(listed, 1)
    return [weighted_sample(rng, weights)] if weights else []


class DuelMixin:
    def move_to_duel(self):
        # A Blackflow duel node opens the scene drawn for it after the move, and only while it is open.
        if not self.has_route_rules():
            super().move_to_duel()

    def read_battle_result(self, current, pending, stage_id):
        if stage_id not in _PAY:
            return super().read_battle_result(current, pending, stage_id)
        decoded = roguelike_battle_result(self.player_data, self.request_json, stage_id)
        if decoded is None:
            return None, None
        reported, kills, _, report_id, _ = decoded
        duel = duel_result(self.player_data, self.request_json, stage_id, won=reported)
        if duel is None:
            logger.warning("Duel report of %s has no readable rlv2_duel_result", stage_id)
        group, result = duel or (None, None)
        # A run out of time is reported as a won battle. No duel changes the life, so a won one is perfect.
        won = reported and result == _WON
        prop = current["player"]["property"]
        outcome = (won, kills, prop["hp"]["current"] + prop["shield"] if won else None, report_id, None)
        return outcome, {"stageId": stage_id, "group": group, "outcome": outcome}

    def apply_special_battle(self, duel, reward):
        current = self.player_data["rlv2"]["current"]
        if not duel["outcome"][0]:
            return self.queue_battle_reward(reward)
        stage_id = duel["stageId"]
        run = self.player_data.extra_save.save_obj[RUN_PROGRESS]
        reward = battle_rewards(
            self.player_data, roguelike_theme(self.theme_id), current, "cntBattleNormal",
            stage_id=stage_id, resident_rewards=_PAY[stage_id], ticket_weights=_duel_tickets(duel["group"], stage_id),
            drops=duel_drops(
                duel["group"], f"{self.incident_seed(current)}:duel", current["game"]["start"],
                self.relic_candidates(current), has_life_game_node(run, MORE_PARTS),
            ),
        )
        self.accepted_battle_route_reward(current, stage_id, duel["outcome"], reward)
        self.pay_relic_battle(current, reward["earn"], perfect=True)
        apply_squad_battle_reward(current, run, reward["earn"])
        self.queue_battle_reward(reward)
