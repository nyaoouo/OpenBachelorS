"""rogue_4 萨卡兹的无终奇语: its relics with play of their own, and the effects only its relics have."""
from ..effects import Relic, RelicEffect
from .battle_expedition import OPERATORS, SENT_AHEAD
from .disaster import RATE
from .ending_4 import PETAL
from .inspiration import HUNGRY
from .memory import MEMORY_RELIC
from .trader import LEAVING
from .weights import KEY as WEIGHT_CHANGE


INTERPRETED = "alchemy_extra_reward"
RELICS = (Relic(id=PETAL, own_route=True), Relic(id=MEMORY_RELIC, handed_out=True))
EFFECTS = (
    RelicEffect(id="upgrade_cost"),
    RelicEffect(id=INTERPRETED),
    RelicEffect(id=WEIGHT_CHANGE),
    RelicEffect(id=HUNGRY, counted=True),
    RelicEffect(id=LEAVING),
    # only 罗德之门 has these, which an event hands out
    RelicEffect(id=OPERATORS, pooled=False),
    RelicEffect(id=SENT_AHEAD, pooled=False),
    # only 时与光 has it, which its route hands out
    RelicEffect(id=RATE, pooled=False),
)
