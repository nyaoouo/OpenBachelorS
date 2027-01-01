"""不期而遇 events whose options are resource trades, plain exits and held-item checks.

Each event lists the options of every scene that has any; a scene without options only offers choice_leave.
Choice numbers, next scenes and the amounts follow the V079 choice table (the amount printed in its description
wins where the PRTS 事件一览 page differs); the floors are the `floor=` values of PRTS 事件一览.
Item entries are (item id, count); a count of "all" heals to full, ("@wish", n) is n random 遗愿 fragments and an id
starting with "pool_" is n items the route's resolve_node_pool draws. An event with "bespoke" set has options that
need route code: its "effects" map a choice to the node_effect the route runs when the choice is taken.
Two more keys of an event row map a choice to what it starts: "battle" to a stage of event_battle.drawn_stage, and
"outcomes" to ((weight, result), ...), one drawn each time; a result may have "rewards", "costs" (a loss, taken as far
as the run holds it), "next" (a scene in place of the table's), "battle" and "effect".
The key "when" is the gate of the whole event as a floor is built.
An event with "repeats" set can come again in a run, though not twice on one floor.
Gates: ("lamp>=", n), ("lamp<", n), ("vision>", n), ("vision=", n), ("relic", item id), ("char", char id),
("met", enter scene) of an event which the run has seen,
("param", key) which a held item sets by `set_choice_dynamic_param`,
("at_least" or "at_most", item id, n) of a resource or held item, and ("all" or "any", gate, ...).
An option whose gate is not met is left out, or shown closed where the table has a text for that (lockedCoverDesc).
"""

WISH_POOL = "@wish"
POOL_PREFIX = "pool_"
ALL = "all"


class DrawnResults:
    """The scenes an option may lead to in the form of a row's "outcomes".

    weights: () -> {scene: weight}, asked at each draw, so that they are those of the run.
    """

    def __init__(self, weights):
        self.weights = weights

    def __iter__(self):
        return ((weight, {"next": scene_id}) for scene_id, weight in self.weights().items())


def option(choice, rewards=(), costs=(), gate=None):
    return (choice, tuple(costs), tuple(rewards), gate)
