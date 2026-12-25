"""A battle on the player's own node, such as one a scene option leads to, offered to the client until begun."""
from random import Random

from .game import RUN_PROGRESS, opening_roguelike_pending


NODE_BATTLE = "NODE_BATTLE"


def node_battle(stage_id):
    """What chosen or node_effect of a scene returns to start a battle instead of leaving the node."""
    return {"type": NODE_BATTLE, "stageId": stage_id}


def drawn_stage(spec, floor, key):
    """A stage of a row: an id, a tuple drawn from, or {floor: either of the two}."""
    if isinstance(spec, dict):
        spec = spec[floor]
    return spec if isinstance(spec, str) else Random(key).choice(spec)


def offer_node_battle(route, current, stage_id):
    """Open the battle page on the current node; the client reads the stage of the node under the player."""
    route.get_current_node()["stage"] = stage_id
    route.offer_battle(current, stage_id)


def start_offered_battle(route, current, stage_id):
    """The own cell was tapped: start the battle offered for it; False when none is."""
    event = opening_roguelike_pending(current, "BATTLE")
    battle = event["content"]["battle"] if event is not None else {}
    if "stageId" not in battle or (battle["state"], battle["stageId"]) != (0, stage_id):
        return False
    if route.node_stage(route.get_current_node()) != stage_id or not route.squad_may_fight(current, stage_id):
        return False
    route.start_battle_pending(bound_stage_id=stage_id)
    return True


class WaitingBattleRoute:
    """A theme whose client can start a battle on the player's own node only from an offer."""

    def rlv2_moveTo(self):
        if self.player_data.is_opening:
            current = self.player_data["rlv2"]["current"]
            player = current["player"]
            position = player["cursor"]["position"]
            if (
                position is not None and position.copy() == self.request_json["to"]
                and opening_roguelike_pending(current, "BATTLE") is not None
            ):
                self.replay_player_pending(player, self.request_json["to"])
                self.replay_entry_grants(current)
                return
        result = super().rlv2_moveTo()
        if self.replay_delta is None and self.response.get("result") != 1:
            self.offer_waiting_battle()
        return result

    def reopen_interrupted_battle(self):
        super().reopen_interrupted_battle()
        self.offer_waiting_battle()

    def offer_waiting_battle(self):
        """Offer the battle a move left waiting, or an older save still holds."""
        if self.procedural_seed() is None:
            return
        progress = self.player_data.extra_save.save_obj[RUN_PROGRESS]
        current = self.player_data["rlv2"]["current"]
        player = current["player"]
        if (
            "awaiting_battle" not in progress or player["state"] != "WAIT_MOVE" or len(player["pending"])
            or player["cursor"]["position"] is None
        ):
            return
        stage_id = self.node_stage(self.get_current_node())
        if stage_id is not None:
            del progress["awaiting_battle"]
            offer_node_battle(self, current, stage_id)
