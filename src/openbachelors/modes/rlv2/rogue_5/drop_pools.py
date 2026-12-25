"""rogue_5 岁的界园志异: the pools which its extra drops name."""
from .stash import POOL_TICKETS, TICKET_PREFIX


DROP_POOLS = {"pool_recruit_1": lambda rng: TICKET_PREFIX + rng.choice(POOL_TICKETS["pool_recruit_1"])}
