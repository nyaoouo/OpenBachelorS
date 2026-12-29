"""act1arkhub 奇象巡展: encounters with creatures in the habitats and what a scan brings."""

from dataclasses import dataclass, field
import random

from . import bag, item, story
from .wire import fields, message, numbers


GUIDE_ACTOR, GUIDE_OPERATION, GUIDE_DONE = "arkhub_capture1_mmkabi_auto", "capture", "capture_catch_guide_02"
WILD = 1


@dataclass
class Habitat:
    id: str
    area: int
    guarded: bool
    x: float
    z: float
    width: float
    depth: float

    def holds(self, x, z):
        return abs(x - self.x) * 2 <= self.width and abs(z - self.z) * 2 <= self.depth

    def near(self, x, z):
        """A point close to the player, still inside."""
        return (
            min(max(x + random.uniform(-2, 2), self.x - self.width / 2), self.x + self.width / 2),
            min(max(z + random.uniform(-1, 1), self.z - self.depth / 2), self.z + self.depth / 2),
        )


def habitats(map_id):
    """The grass of a scene; the table gives each rectangle for its sound."""
    rows = story.rules()["habitats"]
    found = []
    for _, sound in story.table()["sceneAudioMap"][str(map_id)]:
        if sound["id"] in rows:
            row, size = rows[sound["id"]], sound["effectiveRange"]["bounds"]
            found.append(Habitat(
                sound["id"], row["area"], "guarded" in row, sound["positionX"], sound["positionZ"], size["x"], size["z"],
            ))
    return found


@dataclass
class Encounter:
    stage: str
    creatures: list[tuple[int, int]]
    guide: bool = False
    # the scene unit an item brought out
    unit: int = 0
    battle_id: str = ""

    def info(self):
        briefs = [message(number, *creature) for number, creature in enumerate(self.creatures, 1)]
        return message(briefs, self.stage, WILD)


def _persona(traits=None):
    bits = [mask for mask, _ in story.dex()["traitData"] if traits is None or traits >> int(mask) & 1]
    return 1 << int(random.choice(bits))


def _pick(map_id, guarded, rule):
    """A species of the scene: the rarity first, unless the item asks for one."""
    settings = story.rules()["encounter"]
    place = story.table()["sceneDataMap"][str(map_id)]["sceneName"]
    table = story.dex()["creatureData"]
    local = {int(key): row for key, row in table if row["obtainApproach"].endswith(place)}
    variants = {row["alterNumId"] for row in local.values() if row["alterNumId"]}
    if "subspecies" in rule:
        return random.choice(sorted(variants))
    chances = settings["guarded" if guarded else "open"]["rarity"].copy()
    rarity = rule.get("rarity") or int(random.choices(list(chances), list(chances.values()))[0])
    plain = [key for key, row in local.items() if row["rarity"] == rarity and key not in variants]
    weights = [settings["special"] if local[key]["specialRarity"] else 1 for key in plain]
    template = random.choices(plain, weights)[0]
    variant = local[template]["alterNumId"]
    return variant if variant and random.random() < settings["subspecies"] else template


def guide():
    row = story.rules()["guide"]
    return Encounter(row["stage"], [(template, _persona()) for template in row["creatures"].copy()], guide=True)


def meet(progress, map_id, habitat):
    """The creatures of an encounter in the grass; an active lure narrows them."""
    settings = story.rules()["encounter"]
    rule = item.effect(progress["lure"][0]).rule if progress["lure"] else {}
    count = random.randint(*settings["guarded" if habitat.guarded else "open"]["size"].copy())
    if random.random() < settings["oneKind"]:
        species = [_pick(map_id, habitat.guarded, rule)] * count
    else:
        species = [_pick(map_id, habitat.guarded, rule) for _ in range(count)]
    return Encounter(_stage(map_id, habitat.guarded, rule), [(each, _persona(rule.get("traits"))) for each in species])


def _stage(map_id, guarded, rule):
    stages = story.rules()["stages"]
    return stages["subspecies" if "subspecies" in rule else "guarded" if guarded else str(map_id)]


@dataclass
class Unit:
    """A creature an item brought out, standing in the scene for a while."""

    id: int
    map_id: int
    habitat: Habitat
    creature: tuple[int, int]
    stage: str
    position: tuple[float, float, float]
    until: int

    # official attribute id of the time a creature disappears
    DISAPPEAR, KIND = 2, 101

    def appearance(self):
        until = message(self.DISAPPEAR, self.until)
        return message(self.id, self.KIND, self.creature[0], 0, 0.0, message(*self.position), None, [until])

    def encounter(self):
        return Encounter(self.stage, [self.creature], unit=self.id)


def bring_out(number, map_id, habitat, position, rule, now):
    template = _pick(map_id, habitat.guarded, rule)
    x, z = habitat.near(position[0], position[2])
    return Unit(
        number, map_id, habitat, (template, _persona(rule.get("traits"))), _stage(map_id, habitat.guarded, rule),
        (x, position[1], z), now + story.rules()["summoned"]["seconds"],
    )


@dataclass
class Result:
    """The reply to the end of a scan and what it changed."""

    reply: bytes
    creatures: list[int] = field(default_factory=list)
    templates: list[int] = field(default_factory=list)
    change: dict = field(default_factory=dict)


def finish(progress, encounter, body, now):
    """Settle a scan or the refusal on its page. The client needs an end time to leave the page in either case."""
    caught = [encounter.creatures[place] for place in numbers(fields(body).get(2, b""), 2)]
    if not caught:
        return Result(message(message(0, now)))
    result = Result(b"", bag.add(progress, caught, now), sorted({template for template, _ in caught}))
    reward = {story.COIN: story.rules()["reward"]["coin"]}
    if encounter.guide:
        result.change["vars"] = story.advance(progress, GUIDE_ACTOR, GUIDE_OPERATION)
        result.change["functions"] = dict.fromkeys(map(str, story.rules()["guide"]["functions"].copy()), 1)
        progress["functions"].update(result.change["functions"])
    elif random.random() < story.rules()["reward"]["itemChance"]:
        reward[item.drop()] = 1
    if encounter.unit:
        progress["counts"]["broughtOut"] += 1
    elif progress["lure"] and not encounter.guide:
        progress["lure"][1] -= 1
        result.change["lure"] = progress["lure"][0]
        if not progress["lure"][1]:
            progress["lure"] = []
    result.change["items"] = story.grant(progress, reward)
    rewards = [message(number, count) for number, count in reward.items()]
    result.reply = message(message(1, now, bag.briefs(progress, result.creatures), rewards))
    return result
