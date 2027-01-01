"""act1sandbox 沙中之火: ecologies of the zones and the weather of the blocks."""
from ....util import run_random as random
from ...run_economy import economy
from .map import HOME, MARKET
from .parts import Part


# SandboxV2WeatherType of the client; a zone of the first kind stays clear.
_TYPES = {"NORMAL": 0, "RAINFOREST": 1, "VOLCANO": 2, "DESERT": 3}
_WORST = 3
_SHELTERED = (HOME, MARKET)


def _weights(day):
    return [weights for first, weights in economy("weather.level_weights") if day >= first][-1]


def _worsen(world, chance):
    """Draw new levels for some blocks; the weather does not get better by itself."""
    region, weights = world.main["map"], _weights(world.day)
    zones = region["zone"].copy()
    for key, node in region["node"].copy().items():
        if node["type"] in _SHELTERED or not zones[node["zone"]]["weather"] or random.random() >= chance:
            continue
        level, = random.choices(range(_WORST + 1), weights)
        if level > node["weatherLv"]:
            region["node"][key]["weatherLv"] = level


def _created(world):
    region = world.main["map"]
    home = next(node["zone"] for _, node in region["node"] if node["type"] == HOME)
    outer = sorted(zone for zone in region["zone"].copy() if zone != home)
    # Every ecology appears; the zones beyond four repeat some of them.
    kinds = list(_TYPES.values())
    kinds += random.sample(kinds, len(outer) - len(kinds))
    for zone, kind in zip(outer, random.sample(kinds, len(kinds))):
        region["zone"][zone]["weather"] = kind
    _worsen(world, 1)


def _day_started(world):
    _worsen(world, economy("weather.change_chance"))


def _shifted(world, node_id, levels):
    """{node: new level} of the blocks of this zone that the shift would change."""
    region = world.main["map"]
    nodes, zone = region["node"].copy(), region["node"][node_id]["zone"]
    if not region["zone"][zone]["weather"]:
        return {}
    return {
        key: level for key, node in nodes.items()
        if node["zone"] == zone and node["type"] not in _SHELTERED
        and (level := min(_WORST, max(0, node["weatherLv"] + levels))) != node["weatherLv"]
    }


def can_shift(world, node_id, levels):
    return bool(_shifted(world, node_id, levels))


def shift_weather(world, node_id, levels):
    """Make the weather of the whole zone of this block worse (+) or better (-)."""
    for key, level in _shifted(world, node_id, levels).items():
        world.main["map"]["node"][key]["weatherLv"] = level


def _battle_started(world, attempt, response):
    region = world.main["map"]
    node = region["node"][attempt["node"]]
    pair = region["zone"][node["zone"]]["weather"], node["weatherLv"]
    response["extraRunes"].extend(
        row["buffId"] for _, row in world.detail["weatherData"]
        if (_TYPES[row["weatherType"]], row["weatherLevel"]) == pair and row["buffId"]
    )


ENTRY = Part(id="weather", created=_created, day_started=_day_started, battle_started=_battle_started)
