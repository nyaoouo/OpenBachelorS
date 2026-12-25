"""rogue_4 萨卡兹的无终奇语: the pools which its extra drops and its relics name."""
from ..game import roguelike_theme
from ..items import available_run_relics
from .rules import IDEA, inspiration_items


def _small_relic(run, rng):
    """Local: the table does not define 小玩意; read as an ordinary relic the run may still get."""
    current = run.player_data["rlv2"]["current"]
    theme = roguelike_theme(run.theme_id)
    relics = available_run_relics(theme, current["inventory"], grade=current["game"]["modeGrade"])
    pool = [item_id for item_id, rarity in relics if rarity == "NORMAL"]
    return rng.choice(pool) if pool else None


DROP_POOLS = {"pool_fragment_3": lambda rng: rng.choice(inspiration_items())}
# Local: 4 is read as 遗愿, so that the three pools of 无名图腾 are the three kinds its text promises.
GIFT_POOLS = {
    "pool_small_gift": _small_relic,
    "pool_fragment_3": lambda run, rng: rng.choice(inspiration_items()),
    "pool_fragment_4": lambda run, rng: rng.choice(run.incident_wish_pool()),
    "pool_fragment_5": lambda run, rng: IDEA,
}
