"""rogue_4 萨卡兹的无终奇语: 罗德之门, which brings operators and after each battle sends the one deployed last ahead."""
from ..battle_report import report_events
from ..expedition import EXPEDITION_NODES, sendable_operators
from ..game import roguelike_theme
from ..recruit import squad_buffs
from ..relics import relic_fields


OPERATORS, SENT_AHEAD = "immediate_recruit", "battle_expedition"
_LAST_DEPLOYED = "rogue_last_deploy"


def last_deployed(events):
    """The instance id of the operator whom the report names as deployed last, None without one."""
    named = (key.split(",") for key in events)
    return next((fields[1] for fields in named if fields[0] == "SIMPLE" and fields[-1] == _LAST_DEPLOYED), None)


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
            self.send_last_deployed(self.player_data["rlv2"]["current"], won=reward["state"] == 0)

    def send_last_deployed(self, current, *, won):
        """LOCAL: he comes back as from an ordinary 先行一步. PRTS: when he cannot go, nobody goes in his place."""
        node, theme = self.get_current_node(), roguelike_theme(self.theme_id)
        if not any(
            fields["event_id"]["valueStr"] == _LAST_DEPLOYED and fields["node"]["valueStr"] != self.node_type_name(node)
            for fields in relic_fields(theme, current["inventory"], SENT_AHEAD)
        ):
            return
        inst_id = last_deployed(report_events(self.player_data, self.request_json, self.node_stage(node), won))
        if inst_id in sendable_operators(current["troop"]):
            EXPEDITION_NODES.send(self, current, inst_id)
