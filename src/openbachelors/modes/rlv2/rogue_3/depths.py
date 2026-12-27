"""rogue_3 探索者的银凇止境: 深渊入口, a 命运所指 of 访谈对象 缪尔赛思 and a 兴致盎然.

Both have the same option and scene numbers. Amounts from the choice descriptions of the topic table; the course of
the event from PRTS 事件一览.
"""
from random import Random

from ...run_economy import economy
from ..incident_events import option


GOLD, LIFE, HOPE, VISION = "rogue_3_gold", "rogue_3_hp", "rogue_3_population", "rogue_3_vision"
NO_VISION = ("vision=", 0)
_FIRST, _SAMPLE, _REFUSE, _RELIC, _AGAIN, _DEEPER = 1, 2, 3, 8, 15, 16
_OVERHEATED, _DUG_UP = 7, 8
# scene of a result -> what it gives, the options (the device works on, it overheats) and, once overheated, those of
# (a find, nothing)
_RESULTS = {
    3: ((), (4, 5), (7, 6)), 4: (((GOLD, 3),), (17, 18), (9, 12)), 5: (((LIFE, 1),), (19, 20), (10, 13)),
    6: (((HOPE, 1),), (21, 22), (11, 14)),
}


class Depths:
    """The event under one name of the table; `purpose` names its draws."""

    def __init__(self, name, purpose, others=()):
        self.name, self.purpose = name, purpose
        first, sample, refuse, again, deeper = map(self.choice, (_FIRST, _SAMPLE, _REFUSE, _AGAIN, _DEEPER))
        self.sample, self.descents = sample, (first, again, deeper)
        self.event = {
            "floors": (),
            "scenes": {
                f"scene_ro3_{name}_enter": (
                    option(first, gate=("vision>", 0)), option(sample, gate=NO_VISION), option(refuse), *others,
                ),
                self.scene(9): (option(again, costs=((VISION, 1),), gate=("vision>", 0)), option(refuse)),
                self.scene(10): (option(deeper),),
            },
        }

    def choice(self, number):
        return f"choice_ro3_{self.name}_{number}"

    def scene(self, number):
        return f"scene_ro3_{self.name}_{number}"

    def draws(self, route, purpose, tries):
        return Random(f"{route.procedural_seed()}:{self.purpose}-{purpose}:{route.node_record_key()}:{tries}")

    def descend(self, route, tries):
        """The number of the scene which descent number `tries` of this visit leads to."""
        weights = economy("talk.descent_weights")
        scene = self.draws(route, "descent", tries).choices(list(weights), list(weights.values()))[0]
        return int(scene.rpartition("_")[2])

    def options(self, route, scene_id, tries):
        """The options of a scene which draws them, None for another scene."""
        for number, (gains, after, _) in _RESULTS.items():
            if scene_id == self.scene(number):
                works = self.draws(route, "device", tries).random() < economy("talk.device_chance")
                return (option(self.choice(after[0 if works else 1]), gains),)
        if scene_id == self.scene(_OVERHEATED):
            _, _, (found, nothing) = _RESULTS[self.descend(route, tries - 1)]
            lucky = self.draws(route, "find", tries).random() < economy("talk.find_chance")
            return (option(self.choice(found if lucky else nothing)),)
        if scene_id == self.scene(_DUG_UP):
            # The page shows the relic before it is taken.
            key = f"{route.procedural_seed()}:{self.purpose}-relic:{route.node_record_key()}:{tries}:0"
            return (option(self.choice(_RELIC), ((route.resolve_node_pool("pool_relic", key), 1),)),)
        return None

    def outcome(self, route, choice_id, tries):
        """What a descent or a sample leads to, None for another option."""
        if choice_id in self.descents:
            return {"next": self.scene(self.descend(route, tries))}
        if choice_id == self.sample:
            return {"rewards": ((GOLD, economy("talk.sampling_gold")),)}
        return None
