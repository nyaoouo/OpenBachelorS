"""act12d6 刻俄柏的灰蕈迷境: its relic rows, and `change_stage`, which turns one stage of a map into another."""
from ..effects import Relic, RelicEffect
from ..game import roguelike_theme
from ..relics import relic_fields


GOOD_GUY, KEY = "act12d6_relic_178", "act12d6_relic_170"
# 欢乐云游 starts with the one, the floor III boss hands out the other, also once the account has unlocked it.
RELICS = (Relic(id=GOOD_GUY, handed_out=True), Relic(id=KEY, handed_out=True))
# `StageChange` applies it, so the relic is not one of the random pool.
EFFECTS = (RelicEffect(id="change_stage", pooled=False),)


class StageChange:
    def change_stages(self, current, nodes):
        theme = roguelike_theme(self.theme_id)
        changes = {
            fields["from"]["valueStr"]: fields["to"]["valueStr"]
            for fields in relic_fields(theme, current["inventory"], "change_stage")
        }
        for node in nodes:
            if "stage" in node and node["stage"] in changes:
                node["stage"] = changes[node["stage"]]

    def prepare_procedural_floor(self, zone, floor, types):
        zone = super().prepare_procedural_floor(zone, floor, types)
        self.change_stages(self.player_data["rlv2"]["current"], zone["nodes"].values())
        return zone

    def add_run_relic(self, item_id):
        slot = super().add_run_relic(item_id)
        if self.player_data.is_opening:
            # The floor of the replaced stage may be on the map already.
            current = self.player_data["rlv2"]["current"]
            for _, zone in current["map"]["zones"]:
                self.change_stages(current, (node for _, node in zone["nodes"]))
        return slot
