"""rogue_2 水月与深蓝之树: relics which take the 排异反应 from one operator when they are gained."""
from ....util.run_random import Random
from ..game import RUN_PROGRESS, opening_roguelike_theme
from .mutation import affected_chars, suppress


PURIFY_TICKET = "rogue_2_custom_ticket_purify"


def purifies(theme, relic_id):
    if relic_id not in theme["relics"]:
        return False
    rows = (row for _, buff in theme["relics"][relic_id]["buffs"] for _, row in buff["blackboard"])
    return any(row["valueStr"] == PURIFY_TICKET for row in rows)


class PurifyRoute:
    def add_run_relic(self, item_id):
        """LOCAL: the operator is drawn; the official page for choosing one is not built."""
        slot = super().add_run_relic(item_id)
        if self.procedural_seed() is None or not purifies(opening_roguelike_theme(self.theme_id), item_id):
            return slot
        current = self.player_data["rlv2"]["current"]
        if affected := affected_chars(current):
            seed = self.player_data.extra_save.save_obj[RUN_PROGRESS]["map_seed"]
            suppress(current, Random(f"{seed}:purify:{slot}").choice(affected))
        return slot
