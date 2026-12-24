"""不期而遇 events whose options are resource trades, plain exits and held-item checks.

Each event lists the options of every scene that has any; a scene without options only offers choice_leave.
Choice numbers, next scenes and the amounts follow the V079 choice table (the amount printed in its description
wins where the PRTS 事件一览 page differs); the floors are the `floor=` values of PRTS 事件一览.
Item entries are (item id, count); a count of "all" heals to full, ("@wish", n) is n random 遗愿 fragments and an id
starting with "pool_" is n items the route's resolve_node_pool draws. An event with "bespoke" set has options that
need route code: its "effects" map a choice to the node_effect the route runs when the choice is taken.
Gates: ("lamp>=", n), ("lamp<", n), ("vision>", n), ("relic", item id), ("char", char id).
"""

WISH_POOL = "@wish"
POOL_PREFIX = "pool_"
ALL = "all"


def option(choice, rewards=(), costs=(), gate=None):
    return (choice, tuple(costs), tuple(rewards), gate)
