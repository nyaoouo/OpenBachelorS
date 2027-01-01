"""rogue_4 萨卡兹的无终奇语: operators whom a battle sends ahead, by 罗德之门 or by the enemy “门”."""
from ....push_message import message, push
from ..battle_report import report_events
from ..expedition import EXPEDITION_NODES, sendable_operators
from ..game import roguelike_theme
from ..recruit import squad_buffs
from ..relics import relic_fields


OPERATORS, SENT_AHEAD = "immediate_recruit", "battle_expedition"
_LAST_DEPLOYED = "rogue_last_deploy"
DOOR, _TRAVEL = "rogue_4_feature_expedition_door", "battle_travel"


def taken_by_door(events, event_id):
    """The instance ids of the operators whom the report names as taken by “门”."""
    named = (key.split(",") for key in events)
    return [fields[1] for fields in named if len(fields) == 3 and fields[0] == "SIMPLE" and fields[2] == event_id]


def last_deployed(events):
    """The instance id of the operator whom the report names as deployed last, None without one."""
    named = (key.split(",") for key in events)
    return next((fields[1] for fields in named if fields[0] == "SIMPLE" and fields[-1] == _LAST_DEPLOYED), None)


class BattleExpeditionMixin:
    """What a run of rogue_4 does for the relic and for the enemy."""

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
            current, won = self.player_data["rlv2"]["current"], reward["state"] == 0
            # The enemy removes its operator in the battle, so it goes first.
            self.send_through_door(current, won=won)
            self.send_last_deployed(current, won=won)

    def send_through_door(self, current, *, won):
        """The operators whom a beaten “门” took are away from now on, as the feature of the theme rules."""
        theme = roguelike_theme(self.theme_id)
        rule = next(
            {field["key"]: field for _, field in buff["blackboard"]}
            for _, buff in theme["relics"][DOOR]["buffs"] if buff["key"] == _TRAVEL
        )
        events = report_events(
            self.player_data, self.request_json, self.node_stage(self.get_current_node()), won,
        )
        sendable = sendable_operators(current["troop"])
        taken = [inst for inst in taken_by_door(events, rule["event_id"]["valueStr"]) if inst in sendable]
        if not (taken := taken[:int(rule["limit"]["value"])]):
            return
        troop = current["troop"]
        if "expeditionDetails" not in troop:
            troop["expeditionDetails"] = {}
        for inst in taken:
            EXPEDITION_NODES.send(self, current, inst)
            # Torappu.PlayerRoguelikeV2.CurrentData.Troop.ExpedType; the return page reads it too.
            troop["expeditionDetails"][inst] = "TRAVEL"
        push(self.response, message("rlv2Travel", {"charList": taken, "type": "TRAVEL"}))

    def rlv2_confirmHostedExpeditionReturn(self):
        super().rlv2_confirmHostedExpeditionReturn()
        troop = self.player_data["rlv2"]["current"]["troop"]
        if "expeditionDetails" in troop:
            away = set(troop["expedition"].copy())
            for inst in [inst for inst in troop["expeditionDetails"].copy() if inst not in away]:
                del troop["expeditionDetails"][inst]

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
