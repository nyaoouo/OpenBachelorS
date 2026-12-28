"""rogue_4 萨卡兹的无终奇语: 罗德之门, which brings operators and after each battle sends the one deployed last ahead."""
import logging

from ..battle_report import DEPLOYED, battle_journal, logged_characters
from ..expedition import EXPEDITION_NODES, sendable_operators
from ..game import roguelike_theme
from ..recruit import squad_buffs
from ..relics import relic_fields


OPERATORS, SENT_AHEAD = "immediate_recruit", "battle_expedition"
_LAST_DEPLOYED = "rogue_last_deploy"
logger = logging.getLogger(__name__)


def last_deployed(journal, troop):
    """The instance id of the operator deployed last, None without one; tokens are not of the troop."""
    fielded = {str(entry["charInstId"]) for entry in journal["squad"]}
    actors = {}
    for inst_id, char in troop["chars"]:
        if inst_id in fielded:
            actors[char["charId"]] = inst_id
            if "currentTmpl" in char:
                actors[char["currentTmpl"]] = inst_id
    return next((
        actors[actor] for actor in reversed(logged_characters(journal, DEPLOYED)) if actor in actors
    ), None)


class BattleExpeditionMixin:
    """What a run of rogue_4 does for the relic."""

    def add_run_relic(self, item_id):
        slot = super().add_run_relic(item_id)
        theme = roguelike_theme(self.theme_id)
        if self.player_data.is_opening and any(squad_buffs(theme, (item_id,), (OPERATORS,), kinds=("RELIC",))):
            self.add_squad_characters(theme, item_id)
            self.reconcile_carry(self.player_data["rlv2"]["current"])
        return slot

    def queue_battle_reward(self, reward):
        super().queue_battle_reward(reward)
        if self.player_data.is_opening:
            self.send_last_deployed(self.player_data["rlv2"]["current"])

    def send_last_deployed(self, current):
        """LOCAL: he comes back as from an ordinary 先行一步. PRTS: when he cannot go, nobody goes in his place."""
        node, theme = self.get_current_node(), roguelike_theme(self.theme_id)
        if not any(
            fields["event_id"]["valueStr"] == _LAST_DEPLOYED and fields["node"]["valueStr"] != self.node_type_name(node)
            for fields in relic_fields(theme, current["inventory"], SENT_AHEAD)
        ):
            return
        journal, troop = battle_journal(self.request_json), current["troop"]
        try:
            if journal is None or journal["metadata"]["stageId"] != self.node_stage(node):
                return
            inst_id = last_deployed(journal, troop)
        except (KeyError, TypeError) as error:
            logger.warning("Unreadable deployments in a battle journal: %s", type(error).__name__)
            return
        if inst_id in sendable_operators(troop):
            EXPEDITION_NODES.send(self, current, inst_id)
