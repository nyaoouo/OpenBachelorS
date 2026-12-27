"""rogue_4 萨卡兹的无终奇语: the pools which its extra drops and its relics name."""
from ..relic_gifts import small_relic
from .rules import IDEA, inspiration_items


DROP_POOLS = {"pool_fragment_3": lambda rng: rng.choice(inspiration_items())}
# Local: 4 is read as 遗愿, so that the three pools of 无名图腾 are the three kinds its text promises.
GIFT_POOLS = {
    "pool_small_gift": small_relic,
    "pool_fragment_3": lambda run, rng: rng.choice(inspiration_items()),
    "pool_fragment_4": lambda run, rng: rng.choice(run.incident_wish_pool()),
    "pool_fragment_5": lambda run, rng: IDEA,
}
