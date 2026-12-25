"""rogue_4 萨卡兹的无终奇语: the pools which its extra drops name."""
from .rules import inspiration_items


DROP_POOLS = {"pool_fragment_3": lambda rng: rng.choice(inspiration_items())}
