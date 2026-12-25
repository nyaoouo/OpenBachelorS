"""rogue_4 萨卡兹的无终奇语: 遗愿, what a wish does on a new floor and when it is lost; part of module FRAGMENT."""
from random import Random

from ....util.faketime import faketime
from ..game import RUN_PROGRESS, opening_roguelike_theme, record_opening_roguelike_fact
from ..items import apply_run_resource
from .rules import add_fragment


PREFIX = "rogue_4_fragment_D_"
# The item texts: what a held 遗愿 does when a new floor is entered.
VALUE_GAINS = {f"{PREFIX}03": 1, f"{PREFIX}05": 2}
RANDOM_VALUE = f"{PREFIX}04"
LIGHTENS = f"{PREFIX}06"
RETURNS = f"{PREFIX}07"
COPIES = f"{PREFIX}08"
PAYS_WHEN_LOST = f"{PREFIX}09"
LOST_GOLD = 3
# Local: the range of the new value of D_04, that of the table's 遗愿.
RANDOM_VALUES = (1, 4)
# Run progress: lost 遗愿 which come back on the next floor.
LOST_WISHES = "sarkazLost"


def enter_floor(current, *, seed, zone_index, returning, timestamp):
    """Apply the held 遗愿 to a new floor; returns the ids added to the bag."""
    fragment = current["module"]["fragment"]
    held = [(index, piece["id"]) for index, piece in fragment["fragments"] if not piece["used"]]
    for index, item_id in held:
        piece = fragment["fragments"][index]
        if item_id in VALUE_GAINS:
            piece["value"] += VALUE_GAINS[item_id]
        elif item_id == RANDOM_VALUE:
            piece["value"] = Random(f"{seed}:wish-value:{zone_index}:{index}").randint(*RANDOM_VALUES)
        elif item_id == LIGHTENS and piece["weight"] > 0:
            piece["weight"] -= 1
            fragment["totalWeight"] -= 1
    added = [*returning, *(item_id for _, item_id in held if item_id == COPIES)]
    for item_id in added:
        add_fragment(current, item_id, timestamp)
    return added


class WishMixin:
    """What a rogue_4 run does for 遗愿."""

    def apply_floor_wishes(self, current, zone_index):
        if "fragment" not in current["module"]:
            return
        progress = self.player_data.extra_save.save_obj[RUN_PROGRESS]
        added = enter_floor(
            current, seed=self.procedural_seed(), zone_index=zone_index,
            returning=progress.pop(LOST_WISHES, []), timestamp=int(faketime()),
        )
        for item_id in added:
            record_opening_roguelike_fact(self.player_data, "item_gain", itemId=item_id, count=1, source="wish")

    def lose_wish(self, item_id):
        """What a 遗愿 does when it leaves the bag, however it leaves."""
        if item_id == RETURNS:
            progress = self.player_data.extra_save.save_obj[RUN_PROGRESS]
            progress[LOST_WISHES] = [*progress.get(LOST_WISHES, []), item_id]
        elif item_id == PAYS_WHEN_LOST:
            current = self.player_data["rlv2"]["current"]
            gold_id = opening_roguelike_theme(self.theme_id)["gameConst"]["goldItemId"]
            apply_run_resource(current["player"]["property"], "GOLD", LOST_GOLD)
            record_opening_roguelike_fact(
                self.player_data, "item_gain", itemId=gold_id, count=LOST_GOLD, source="wish",
            )
