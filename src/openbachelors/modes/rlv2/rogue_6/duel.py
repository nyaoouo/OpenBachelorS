"""狭路相逢: its scene, its battle result and the pay of a won duel."""
import logging
import re
from random import Random

from ..game import RUN_PROGRESS, opening_roguelike_battle_result, opening_roguelike_theme
from ..battle_pay import PROFESSIONS
from .report import blackflow_duel_result
from .scrap import MORE_PARTS, blackflow_weights
from ..items import opening_battle_rewards
from .talents import apply_blackflow_squad_battle_reward, has_opening_blackflow_life_game_node
from ....util.run_random import weighted_sample


logger = logging.getLogger(__name__)

DUEL_NODE = 262144
DUEL_BATTLES = {"choice_ro6_sala1_3": ("ro6_duel_1",), "choice_ro6_sala2_3": ("ro6_duel_2",)}
# Base experience and Originium Ingots from https://prts.wiki/w/沉沦者的黑流树海
_PAY = {"ro6_duel_1": (13, 3), "ro6_duel_2": (18, 3)}
# (搏杀, 共斗) by floor, after the observed duels of lubiao.wiki.
_SCENE_WEIGHTS = {3: (1, 0), 4: (1, 1), 5: (0, 1)}
_WON = 3
# observed, lubiao.wiki: the parts of the left and the middle enemy and how many are offered; the right one gives a relic.
_PART_DRAWS = {1: ("duel_left", 1), 2: ("duel_middle", 2)}
# observed counts, lubiao.wiki, not official weights: the relics of the right enemy, without their grade variant.
_RELIC_WEIGHTS = {
    f"rogue_6_relic_{suffix}": count for suffix, count in (
        ("cargo_16", 9), ("cargo_18", 6), ("cargo_2", 14), ("cargo_21", 14), ("fight_12", 13), ("fight_24", 13),
        ("fight_27", 14), ("fight_3", 21), ("fight_4", 10), ("fight_5", 16), ("fight_6", 15), ("fight_7", 12),
        ("fight_8", 20), ("legacy_100", 10), ("legacy_101", 13), ("legacy_106", 18), ("legacy_115", 8),
        ("legacy_126", 13), ("legacy_13", 15), ("legacy_139", 7), ("legacy_16", 7), ("legacy_19", 9),
        ("legacy_21", 14), ("legacy_25", 3), ("legacy_26", 2), ("legacy_3", 24), ("legacy_30", 2), ("legacy_31", 1),
        ("legacy_32", 9), ("legacy_34", 18), ("legacy_51", 9), ("legacy_53", 13), ("legacy_54", 17),
        ("legacy_59", 13), ("legacy_6", 19), ("legacy_61", 16), ("legacy_82", 13), ("legacy_85", 12),
        ("legacy_89", 7), ("legacy_9", 9), ("legacy_91", 12), ("legacy_96", 13), ("legacy_98", 19),
    )
}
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


_SINGLE = _mix(single=1)
# observed counts, lubiao.wiki, not official weights: the ticket kinds of the two rows, by (enemy, duel).
_TICKETS = {
    (1, "ro6_duel_1"): (_SINGLE, _SINGLE),
    (1, "ro6_duel_2"): (_mix(single=265, double=42, vip=1), _SINGLE),
    (2, "ro6_duel_1"): (_SINGLE, _mix(single=747, double=128, vip=7)),
    (2, "ro6_duel_2"): (_mix(single=594, double=97, vip=11), _mix(single=597, double=99, vip=6)),
    (3, "ro6_duel_1"): (_SINGLE, _mix(double=226, quad=37, senior_quad=51, all=14, senior_all=13)),
    (3, "ro6_duel_2"): (
        _mix(single=240, double=39, vip=4), _mix(double=175, quad=43, senior_quad=40, all=12, senior_all=13),
    ),
}


def duel_scene(floor, seed):
    """The entry scene of a duel node: 原始娱乐 leads to 搏杀, 掠夺成性 to 共斗."""
    weights = dict(zip(("scene_ro6_sala1_enter", "scene_ro6_sala2_enter"), _SCENE_WEIGHTS[floor]))
    return weighted_sample(Random(seed), weights)[0]


def duel_drops(group, seed, start, relics, more):
    """The group of a won duel after its tickets: parts to pick from, `more` than usual, or one rare relic."""
    rng = Random(f"{seed}:prize")
    if group in _PART_DRAWS:
        draw, count = _PART_DRAWS[group]
        return [weighted_sample(rng, blackflow_weights(draw, start), count + more)]
    listed = {item: _RELIC_WEIGHTS.get(re.sub(r"_[abc]$", "", item), 0) for item, _ in relics}
    weights = {item: count for item, count in listed.items() if count} or dict.fromkeys(listed, 1)
    return [weighted_sample(rng, weights)] if weights else []


class BlackflowDuelMixin:
    def move_to_duel(self):
        # A Blackflow duel node opens the scene drawn for it after the move, and only while it is open.
        if not self.has_blackflow_route():
            super().move_to_duel()

    def read_opening_battle_result(self, current, pending, stage_id):
        if stage_id not in _PAY:
            return super().read_opening_battle_result(current, pending, stage_id)
        decoded = opening_roguelike_battle_result(self.player_data, self.request_json, stage_id)
        if decoded is None:
            return None, None
        reported, kills, _, report_id, _ = decoded
        duel = blackflow_duel_result(self.player_data, self.request_json, stage_id, won=reported)
        if duel is None:
            logger.warning("Duel report of %s has no readable rlv2_duel_result", stage_id)
        group, result = duel or (None, None)
        # A run out of time is reported as a won battle. No duel changes the life, so a won one is perfect.
        won = reported and result == _WON
        prop = current["player"]["property"]
        outcome = (won, kills, prop["hp"]["current"] + prop["shield"] if won else None, report_id, None)
        return outcome, {"stageId": stage_id, "group": group, "outcome": outcome}

    def apply_special_opening_battle(self, duel, reward):
        current = self.player_data["rlv2"]["current"]
        if not duel["outcome"][0]:
            reward["isPerfect"] = 0
            return self.queue_battle_reward(reward)
        stage_id = duel["stageId"]
        run = self.player_data.extra_save.save_obj[RUN_PROGRESS]
        reward = opening_battle_rewards(
            self.player_data, opening_roguelike_theme(self.theme_id), current, "cntBattleNormal",
            stage_id=stage_id, resident_rewards=_PAY[stage_id], ticket_weights=_TICKETS[duel["group"], stage_id],
            drops=duel_drops(
                duel["group"], f"{self.blackflow_incident_seed(current)}:duel", current["game"]["start"],
                self.blackflow_relic_candidates(current), has_opening_blackflow_life_game_node(run, MORE_PARTS),
            ),
        )
        self.accepted_battle_route_reward(current, stage_id, duel["outcome"], reward)
        self.pay_relic_battle(current, reward["earn"], perfect=True)
        apply_blackflow_squad_battle_reward(current, run, reward["earn"])
        self.queue_battle_reward(reward)
