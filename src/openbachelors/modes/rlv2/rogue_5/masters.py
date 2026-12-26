"""rogue_5 岁的界园志异: what the MASTER nodes (特勤培训) of 电弧 give a run, by the items rogue_5_somaster_*."""
from ....special_operator.in_run import reached_items
from ..game import roguelike_theme
from ..relic_gifts import FLOOR_ENTERED, zone_rows


RADIAN = "char_4195_radian"
# master -> the number of its item at each level; the table links them by the texts of the items only.
HELD = {"master_radian_1": (14, 15), "master_radian_3": (1, 2, 3), "master_radian_5": (7, 8, 9)}
ON_RECRUIT = {"master_radian_4": (4, 5, 6)}


class MasterRoute:
    """The items of 电弧: held from the squad on, gained on a new floor or brought by her."""

    def squad_chosen(self, current):
        super().squad_chosen(current)
        for item_id in reached_items(self.player_data, RADIAN, HELD):
            self.add_run_relic(item_id)
        self.gain_recruit_items(current)

    def recruited(self, current, promoted):
        super().recruited(current, promoted)
        self.gain_recruit_items(current)

    def gain_recruit_items(self, current):
        if any(char["charId"] == RADIAN for _, char in current["troop"]["chars"]):
            for item_id in reached_items(self.player_data, RADIAN, ON_RECRUIT):
                if not self.has_relic(item_id):
                    self.add_run_relic(item_id)

    def rlv2_finishEvent(self):
        entered = super().rlv2_finishEvent()
        if entered:
            self.gain_floor_items(self.player_data["rlv2"]["current"])
        return entered

    def floor_entered(self, current):
        super().floor_entered(current)
        self.gain_floor_items(current)

    def gain_floor_items(self, current):
        """What her summons gain with each floor, whether she is recruited or not."""
        zone_id = current["map"]["zones"][str(current["player"]["cursor"]["zone"])]["id"]
        theme = roguelike_theme(self.theme_id)
        for item_id, _ in list(zone_rows(theme, current["inventory"], FLOOR_ENTERED, zone_id, types=("FEATURE",))):
            self.add_run_relic(item_id)
