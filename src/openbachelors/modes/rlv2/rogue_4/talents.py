"""rogue_4 萨卡兹的无终奇语: talents whose text the client shows and the server pays."""
from random import Random

from ....util.faketime import faketime
from ..game import record_roguelike_fact
from ..meta import RUN_TALENTS, roguelike_talent_ids
from .nodes import thought_pool
from .rules import IDEA, LOTUS_DUEL_SCENE, add_fragment


PERFECT_THOUGHT_TALENT = "rogue_4_outbuff_50"
EXPEDITION_HOPE_TALENT = "rogue_4_outbuff_66"
DUEL_IDEA_TALENT = "rogue_4_outbuff_67"
SHOP_TALENT = "rogue_4_difficulty_2"


class TalentMixin:
    """What a rogue_4 run pays for its talents."""

    perfect_win = False

    def shop_relic_slots(self):
        talents = roguelike_talent_ids(self.player_data, self.theme_id, self.player_data["rlv2"]["current"]["game"])
        return super().shop_relic_slots() + (2 if SHOP_TALENT in talents else 0)

    def grant_start_talent_ideas(self, rlv2_obj):
        values = self.player_data.extra_save.save_obj.get(RUN_TALENTS, {})
        for _ in range(values.get("display_bat_conceive", 0)):
            add_fragment(rlv2_obj, IDEA, int(faketime()))

    def count_relic_battle(self, current, battle_type, *, won, perfect):
        self.perfect_win = perfect
        super().count_relic_battle(current, battle_type, won=won, perfect=perfect)

    def battle_drops(self, current, stage_id):
        talents = roguelike_talent_ids(self.player_data, self.theme_id, current["game"])
        if not self.perfect_win or PERFECT_THOUGHT_TALENT not in talents:
            return ()
        cursor = current["player"]["cursor"]
        rng = Random(f"{self.procedural_seed()}:perfect-thought:{cursor['zone']}:{self.get_current_node()['index']}")
        return ((rng.choice(thought_pool(("WISH", "INSPIRATION"))),),)

    def grant_talent_node_rewards(self, current, theme, node):
        talents = roguelike_talent_ids(self.player_data, self.theme_id, current["game"])
        node_type = self.node_type_name(node)
        rewards = []
        if EXPEDITION_HOPE_TALENT in talents and node_type == "EXPEDITION":
            rewards.append(theme["gameConst"]["populationItemId"])
        duel = "realContent" in node and node["realContent"]["scene"] == LOTUS_DUEL_SCENE
        if DUEL_IDEA_TALENT in talents and (duel or node_type == "DUEL"):
            rewards.append(IDEA)
        for item_id in rewards:
            self.grant_band_item(current, theme, item_id, 1)
            record_roguelike_fact(
                self.player_data, "item_gain", itemId=item_id, count=1, source="talent_node",
            )
