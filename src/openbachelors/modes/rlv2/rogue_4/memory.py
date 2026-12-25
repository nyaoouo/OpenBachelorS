"""rogue_4 萨卡兹的无终奇语: 无主的回忆, the 思绪 a lost run leaves to the next one."""
from random import Random

from ..game import RUN_PROGRESS, roguelike_pending
from ..progress import ORDINARY_MODES


MEMORY_RELIC = "rogue_4_relic_res_2"
# Extra save: ids the last run left. Run progress: ids this run may still get.
LEFT_THOUGHTS = "sarkazLeftThoughts"
OFFERED_THOUGHTS = "sarkazOfferedThoughts"
# PRTS: left by a run which failed on floor IV or deeper, found from floor IV on, without 纯白花瓣 and 无字地契.
FROM_FLOOR = 4
NEVER_LEFT = ("rogue_4_fragment_D_01", "rogue_4_fragment_D_02")
MOST = 5
# Local: no source has the odds of the drop after a won battle.
DROP_CHANCE = 0.2


def left_thoughts(module):
    """The newest unused 思绪 of a bag, as many as the relic returns."""
    if "fragment" not in module:
        return []
    held = [piece["id"] for _, piece in module["fragment"]["fragments"] if not piece["used"]]
    return [item_id for item_id in held if item_id not in NEVER_LEFT][-MOST:]


class MemoryMixin:
    """What a rogue_4 run does for 无主的回忆."""

    def recall_last_run(self, game, progress):
        """A new ordinary run takes what the run before it left."""
        if game["mode"] in ORDINARY_MODES and not game["predefined"]:
            if left := self.player_data.extra_save.save_obj.pop(LEFT_THOUGHTS, None):
                progress[OFFERED_THOUGHTS] = left

    def leave_thoughts(self, current):
        game = current["game"]
        if (
            game["mode"] in ORDINARY_MODES and not game["predefined"] and len(current["map"]["zones"])
            and self.logical_floor(current["player"]["cursor"]["zone"]) >= FROM_FLOOR
        ):
            if left := left_thoughts(current["module"]):
                self.player_data.extra_save.save_obj[LEFT_THOUGHTS] = left

    def survive_defeat(self, current, stage):
        survived = super().survive_defeat(current, stage)
        if not survived:
            self.leave_thoughts(current)
        return survived

    def rlv2_giveUpGame(self):
        current = self.player_data["rlv2"]["current"]
        if self.player_data.is_opening and roguelike_pending(current, "GAME_SETTLE") is None:
            self.leave_thoughts(current)
        super().rlv2_giveUpGame()

    def battle_drops(self, current, stage_id):
        drops = tuple(super().battle_drops(current, stage_id))
        progress = self.player_data.extra_save.save_obj[RUN_PROGRESS]
        zone = current["player"]["cursor"]["zone"]
        if OFFERED_THOUGHTS not in progress or self.logical_floor(zone) < FROM_FLOOR:
            return drops
        place = f"{self.procedural_seed()}:memory:{zone}:{self.get_current_node()['index']}"
        return (*drops, (MEMORY_RELIC,)) if Random(place).random() < DROP_CHANCE else drops

    def add_run_relic(self, item_id):
        slot = super().add_run_relic(item_id)
        if self.player_data.is_opening and item_id == MEMORY_RELIC:
            left = self.player_data.extra_save.save_obj[RUN_PROGRESS].pop(OFFERED_THOUGHTS, [])
            self.pay_relic_items(self.player_data["rlv2"]["current"], [(thought, 1) for thought in left])
        return slot
