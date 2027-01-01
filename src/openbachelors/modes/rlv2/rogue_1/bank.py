"""rogue_1 傀影与猩红孤钻: 前瞻性投资系统 appears at a 诡意行商 by chance and a deposit can break it down."""
from random import Random

from ..game import RUN_PROGRESS
from ..progress import ORDINARY_MODES
from ...run_economy import economy, economy_values


# Run progress: whether the bank has appeared; a run without the key has it from the start and never loses it.
BANK_SEEN = "bankSeen"


def bank_condition(player_data):
    """Whether the bank has appeared in this run, and whether it has broken down."""
    progress = player_data.extra_save.save_obj.get(RUN_PROGRESS, {})
    if BANK_SEEN not in progress:
        return True, False
    # Read by season: the bank is also refreshed outside a run's requests.
    chance = economy_values("rlv2", "rogue_1", progress.get("economyTier"))["bank.fault_chance"]
    deposits = player_data["rlv2"]["current"]["player"]["status"]["bankPut"]
    broken = any(
        Random(f"{progress['map_seed']}:bank-fault:{number}").random() < chance for number in range(1, deposits + 1)
    )
    return progress[BANK_SEEN], broken


class BankRoute:
    def move_to_shop(self):
        progress = self.player_data.extra_save.save_obj.get(RUN_PROGRESS, {})
        game = self.player_data["rlv2"]["current"]["game"]
        if BANK_SEEN in progress and not progress[BANK_SEEN] and game["mode"] in ORDINARY_MODES:
            rng = Random(f"{self.procedural_seed()}:bank:{self.node_record_key()}")
            progress[BANK_SEEN] = rng.random() < economy("bank.appear_chance")
        super().move_to_shop()
