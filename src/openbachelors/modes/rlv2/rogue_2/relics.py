"""rogue_2 水月与深蓝之树: its relics with play of their own, and the effects only its relics have."""
from ..effects import Relic, RelicEffect
from ..game import roguelike_theme
from .dice import SPENT_GAIN, upgrade_die
from .ending_4 import HEART, MEMORIES, TREE
from .mutation import IMMEDIATE, ON_FLOOR
from .pills import GENE_SEED
from .san_check import BATTLE_LOSS
from .virtue import GIVES_VIRTUE


BETTER_DIE = "upgrade_dice"
KEEPSAKE, SCRIPTURE = "rogue_2_relic_grace_84", "rogue_2_relic_grace_60"


class UpgradeRoute:
    def add_run_relic(self, item_id):
        """鸭爵金砖 makes the die better when it is gained."""
        slot = super().add_run_relic(item_id)
        relics = roguelike_theme(self.theme_id)["relics"]
        if self.player_data.is_opening and item_id in relics and any(
            buff["key"] == BETTER_DIE for _, buff in relics[item_id]["buffs"]
        ):
            upgrade_die(self, self.player_data["rlv2"]["current"])
        return slot


EFFECTS = (
    RelicEffect(id=IMMEDIATE),
    RelicEffect(id=ON_FLOOR),
    RelicEffect(id=BETTER_DIE),
    RelicEffect(id=SPENT_GAIN),
    RelicEffect(id=BATTLE_LOSS),
    RelicEffect(id=GIVES_VIRTUE),
    # floor_route: the boss of floor V once the knight of ending 2 is dead
    RelicEffect(id="default_boss_set"),
)

RELICS = (
    *(Relic(id=item_id, own_route=True) for item_id in (TREE, HEART, MEMORIES)),
    # PRTS: 养育者基因种 comes with 难度 16 only, 退行的罗辛南特 from the death of the knight only,
    # 便携经书 from 医者之志 only.
    *(Relic(id=item_id, handed_out=True) for item_id in (GENE_SEED, KEEPSAKE, SCRIPTURE)),
)
