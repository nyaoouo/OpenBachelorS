"""The scenes of the private ARK_HUB hall and the local player's state in them."""

from math import dist
import random

from ...util.faketime import faketime
from . import bag, capture, pictures, story
from .wire import fields, int32, message


UNIT_ID = 1
SCENE_TYPES = {"TOWN": 1, "CAPTURE": 2}
CAPTURE_AREA = 6
DUEL_MASK = 2048
GUIDE_OVER = 2


class Hall:
    def __init__(self, uid, player, progress):
        self.uid = uid
        self.player = player
        self.progress = progress
        self.duel = self.encounter = self.last_reply = None
        self.units, self.last_unit = {}, UNIT_ID
        self._go(next(key for key, kind in story.dex()["sceneTypeMap"] if kind == "TOWN"))

    def _go(self, key):
        scene = story.table()["sceneDataMap"][key]
        self.map_id = scene["sceneIdHash"]
        self.scene_type = SCENE_TYPES[story.dex()["sceneTypeMap"][key]]
        spawn = scene["spawnPos"]
        self.position = message(*(float(spawn[axis]) for axis in ("x", "y", "z")))
        self.status = self.shrink = self.move_time = 0
        self.habitats, self.habitat, self.encounter = capture.habitats(self.map_id), None, None

    def change(self, body):
        """The reply to a request for another scene, None for one the hall does not have."""
        key = str(int32(fields(body).get(2, 0)))
        if key in story.table()["sceneDataMap"]:
            self._go(key)
            return self.enter()

    def back(self):
        """The player at the spawn point of the scene again."""
        self._go(str(self.map_id))
        return message(self.position, 0.0)

    def enter(self):
        player = self.player
        name = player["name"]
        options = message("LOCAL1", False, self.uid, name)
        hall = message(1, self.map_id, self.scene_type, 1, 0, 100, options)
        look = player["charId"], player["skinId"], player["skinSp"]
        identity = message(self.uid, name, player["discriminator"], player["level"], 0, *look)
        avatar = message("ASSISTANT", "", *look)
        sync = message(identity, avatar, *self._documents())
        brief = message(UNIT_ID, self.position, 0.0)
        return message(hall, sync, brief)

    def reconnect(self):
        return message(message(self.mask(), *self._documents()), None, self.duel.number if self.duel else 0)

    def mask(self):
        return DUEL_MASK if self.duel else 0

    def card(self):
        """The player as a duel shows it, without the squad."""
        player = self.player
        look = player["charId"], player["skinId"], player["skinSp"]
        avatar = message("ASSISTANT", "", *look)
        return (
            self.uid, player["name"], player["discriminator"], avatar, player["cardSkin"], 0, 0, player["level"],
            message(*look),
        )

    def _documents(self):
        """Task, attribute, creature, item, pixel, buff and feature documents."""
        progress = self.progress
        tasks = message(pairs(progress["vars"]), progress["dailyTs"])
        attributes = message([self._area(), *pairs(progress["settings"])])
        pixels = pictures.document(progress, int(faketime()))
        lure = message([message(*progress["lure"])] if progress["lure"] else [])
        functions = message(pairs(progress["functions"]))
        return tasks, attributes, bag.document(progress), message(*self._items()), pixels, lure, functions

    def _area(self):
        return message(CAPTURE_AREA, self.habitat.area if self.habitat else 0)

    def _items(self):
        return self.progress["coin"], pairs({key: count for key, count in self.progress["items"].items() if count})

    def alter(self, change):
        """The message about what changed. The client takes the state and the numbers of coins and items as totals."""
        items = lure = None
        if "items" in change:
            items = message(*self._items(), [int(key) for key, count in self.progress["items"].items() if not count])
        if "lure" in change:
            left = self.progress["lure"]
            lure = message([message(*left)]) if left else message(None, [change["lure"]])
        daily = message(change["dailyTs"], True) if "dailyTs" in change else None
        tasks = message(pairs(change.get("vars", {})), None, daily)
        functions = message(pairs(change["functions"])) if "functions" in change else None
        area = message([self._area()]) if "area" in change else None
        return message(self.mask(), items, lure, None, tasks, functions, area)

    def move(self, body):
        move = fields(body)
        self.status = move.get(1, 0)
        self.shrink = move.get(2, 0)
        before, self.position = self.place(), move.get(3, self.position)
        self.move_time = move.get(4, 0)
        return dist(before, self.place())

    def place(self):
        place = fields(self.position)
        return tuple(place.get(axis, 0.0) for axis in (1, 2, 3))

    def grass(self):
        """Whether the player came to another habitat or left one."""
        x, _, z = self.place()
        before, self.habitat = self.habitat, next((each for each in self.habitats if each.holds(x, z)), None)
        return self.habitat != before

    def meets(self, walked):
        """Start an encounter by chance on the way through the grass."""
        if (
            self.habitat is None or self.encounter or self.progress["vars"].get(capture.GUIDE_DONE, 0) < GUIDE_OVER
            or random.random() * story.rules()["encounter"]["distance"] >= walked
        ):
            return False
        self.encounter = capture.meet(self.progress, self.map_id, self.habitat)
        return True

    def has_room(self):
        here = [unit for unit in self.units.values() if unit.habitat == self.habitat]
        return len(here) < story.rules()["summoned"]["perHabitat"]

    def bring_out(self, rule, now):
        self.last_unit += 1
        unit = capture.bring_out(self.last_unit, self.map_id, self.habitat, self.place(), rule, now)
        self.units[unit.id] = unit
        return unit

    def standing(self):
        """The creatures that items brought out in this scene."""
        return [unit.appearance() for unit in self.units.values() if unit.map_id == self.map_id]

    def step(self):
        unit = message(UNIT_ID, self.mask() | self.status, self.shrink, self.position, self.move_time)
        return message(unit)


def pairs(values):
    return [message(int(key) if str(key).isdigit() else key, value) for key, value in values.items()]
