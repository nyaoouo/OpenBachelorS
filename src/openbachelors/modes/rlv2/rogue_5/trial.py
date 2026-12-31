"""rogue_5 岁的界园志异: 明烛试炼, the battle for a candle which 指点迷津 offers with 《伟业篇》."""
from random import Random

from ..event_battle import offer_node_battle
from ..game import roguelike_battle_result


TALENT = "rogue_5_outbuff_9"
CAMP_TRIALS = ("choice_ro5_camp1_2", "choice_ro5_camp2_2")
TRIAL_STAGES = frozenset(f"ro5_fs_{number}{form}" for number in range(1, 6) for form in ("", "_b"))
# PRTS: one 明烛台, two from floor IV on; of the official levels those without "_b" hold the two.
TWO_STANDS_FLOOR = 4


class TrialRoute:
    """What a rogue_5 run does for 明烛试炼; the survivors are lit as the report names them (CoinMoments)."""

    def trial_offered(self):
        return self.procedural_seed() is not None and self.has_talent(TALENT)

    def start_trial(self, current, scene_id, choice):
        """One of the five trials, drawn evenly."""
        rng = Random(f"{self.procedural_seed()}:yan-trial:{self.node_record_key()}")
        form = "" if self.floor_number() >= TWO_STANDS_FLOOR else "_b"
        self.record_node_fact("choice_resolve", sceneId=scene_id, choiceId=choice)
        offer_node_battle(self, current, f"ro5_fs_{rng.randint(1, 5)}{form}")

    def read_battle_result(self, current, pending, stage_id):
        if stage_id not in TRIAL_STAGES:
            return super().read_battle_result(current, pending, stage_id)
        decoded = roguelike_battle_result(self.player_data, self.request_json, stage_id)
        if decoded is None:
            return None, None
        won, kills, _, report_id, observation = decoded
        # LOCAL: the levels have one life point of their own, as those of 狭路相逢, so no trial changes the life.
        prop = current["player"]["property"]
        life = prop["hp"]["current"] + prop["shield"] if won else None
        return (won, kills, life, report_id, observation), None if won else {"trial": stage_id}

    def apply_special_battle(self, special, reward):
        """A failed trial ends nothing and pays nothing."""
        if "trial" not in special:
            return super().apply_special_battle(special, reward)
        self.queue_battle_reward(reward)
