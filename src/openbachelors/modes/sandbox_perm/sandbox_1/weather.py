from ....util import run_random as random
from ...run_economy import economy


_NONE, _DRY, _RAINY, _CHALLENGE = range(4)
_RAIN, _HEAT, _SAND = 1, 2, 3
WORST_LEVEL = 3
# Climate of the regions by season (PRTS 沙洲遗闻); the other regions are always clear.
_CLIMATES = {
    "z_1_1": {_DRY: _SAND, _RAINY: _RAIN},
    "z_1_2": {_NONE: _SAND, _DRY: _SAND, _RAINY: _SAND},
    "z_1_3": {_DRY: _HEAT, _RAINY: _RAIN},
    "z_1_4": {_NONE: _SAND, _DRY: _HEAT, _RAINY: _RAIN},
}
_RIFT_CLIMATES = {"sandbox_1_climate_01": _RAIN, "sandbox_1_climate_02": _SAND, "sandbox_1_climate_03": _HEAT}
_SEASON_RUNE = "season_rainy"
_CALM = {1, 2, 13, 14}  # The camps and their rear.


def refresh_weather(main, *, renew=False):
    """Give every region the climate of the season and draw new levels when it changes."""
    region = main["map"]
    season = region["season"]["type"]
    zones, drawn = region["zone"], set()
    for zone, row in zones.items():
        # The challenge has the effects of the rainy season.
        kind = _CLIMATES.get(zone, {}).get(_RAINY if season == _CHALLENGE else season, 0)
        if renew or row.get("weather") != kind:
            row["weather"] = kind
            drawn.add(zone)
    for node in region["node"].values():
        zone = node["zone"]
        if zone in drawn:
            calm = not zones[zone]["weather"] or node["type"] in _CALM
            node["weatherLv"] = 0 if calm else WORST_LEVEL if season == _CHALLENGE else random.randint(*economy("weather.levels"))


def set_rift_weather(dungeon, climate, home):
    """Give the blocks of a new rift the weather that its order names."""
    region = dungeon["map"]
    for row in region["zone"].values():
        row["weather"] = _RIFT_CLIMATES[climate]
    for key, node in region["node"].items():
        node["weatherLv"] = 0 if key == home or node["type"] in _CALM else random.randint(*economy("weather.levels"))


def month_weather(detail, month):
    return next(row for _, row in detail["weatherData"] if row["weatherId"] == month["weatherId"])


def month_runes(detail, month):
    """Return the runes of a monthly battle: its weather and its own conditions."""
    weather = month_weather(detail, month)["buffId"]
    return [*([weather] if weather else []), month["conditionGroup"].removeprefix("server_")]


def can_improve_weather(region, node_id):
    zone = region["node"][node_id]["zone"]
    return any(node["zone"] == zone and node["weatherLv"] for node in region["node"].copy().values())


def improve_weather(region, node_id):
    """Lower the level of the whole region."""
    nodes = region["node"]
    zone = nodes[node_id]["zone"]
    for key, node in nodes.copy().items():
        if node["zone"] == zone and node["weatherLv"]:
            nodes[key]["weatherLv"] = max(0, node["weatherLv"] - economy("weather.wish_levels"))


def weather_runes(detail, main, node_id):
    """Return the battle runes of the weather and the season; the client adds none by itself."""
    region = main["map"]
    node = region["node"][node_id]
    pair = region["zone"][node["zone"]]["weather"], node["weatherLv"]
    names = {"NORMAL": 0, "RAINFOREST": _RAIN, "VOLCANO": _HEAT, "DESERT": _SAND}
    runes = [
        row["buffId"] for _, row in detail["weatherData"]
        if (names[row["weatherType"]], row["weatherLevel"]) == pair and row["buffId"]
    ]
    return runes + ([_SEASON_RUNE] if region["season"]["type"] == _RAINY else [])
