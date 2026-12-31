"""rogue_1 傀影与猩红孤钻: 无主的财富, which pays when it is still there at the end of a battle."""
from random import Random

from ..battle_report import report_stats, unit_deaths
from ..chests import ChestRoute, logged_ends
from ..game import roguelike_theme
from ..items import _battle_seed


# Ingots of one left at the end, by the text of its skill sktok_vultres.
CHEST_GOLD = 1
# Run fact: how many of them a won battle kept.
CHEST_KEPT = "chest_kept"


def chest_places(stage):
    """How many a battle can have; the levels hold one random group for each chance of the table."""
    return len(stage["vutresProb"])


class KeptChestRoute(ChestRoute):
    """The client places `goldTrapCnt` of them; an enemy which touches one makes it vanish."""

    def place_chests(self, current, stage_id):
        rng = Random(f"{_battle_seed(self.player_data, current, stage_id)}:chests")
        chances = roguelike_theme(self.theme_id)["stages"][stage_id]["vutresProb"]
        return {"goldTrapCnt": sum(rng.random() < chance for _, chance in chances)}

    def chest_gains(self, current, stage_id, battle):
        theme = roguelike_theme(self.theme_id)
        stats = report_stats(self.player_data, self.request_json, stage_id, True)
        if not stats:
            return [], 0
        # A battle begun before the server drew them holds 999.
        placed = min(battle["goldTrapCnt"], chest_places(theme["stages"][stage_id]))
        unit = theme["gameConst"]["goldChestTrapId"]
        kept = max(0, placed - max(unit_deaths(stats, unit), logged_ends(stats, unit)))
        if kept:
            self.record_node_fact(CHEST_KEPT, count=kept)
        return [self.floor_gain(current, "GOLD", CHEST_GOLD)] * kept, 0
