"""前瞻性投资系统: what its rewards do for a run.

https://prts.wiki/w/傀影与猩红孤钻#诡意行商
"""
# Run progress: the rewards which this run unlocked; PRTS: 在本次探索结算后于后续探索生效.
BANK_FRESH = "bankFreshRewards"


def bank_reward_works(player_data, bank, reward_id):
    """Whether an unlocked reward of the bank holds in this run; one unlocked by it holds from the next run on."""
    # That module imports the users of this one.
    from .game import RUN_PROGRESS

    fresh = player_data.extra_save.save_obj.get(RUN_PROGRESS, {}).get(BANK_FRESH, ())
    return reward_id in bank["reward"] and bool(bank["reward"][reward_id]) and reward_id not in fresh
