"""act1sandbox 沙中之火: 体力 of the operators.

The pages have no gauge for it. An operator who can neither spend 体力 nor get a drink is shown as used today.
"""
from ....const.filepath import CHARACTER_TABLE
from ....util import run_random as random
from ....util.const_json_loader import const_json_loader
from ...run_economy import economy
from .map import base_attacked
from .parts import Part
from .table import rules


def limit(char):
    """The highest 体力 of a roster row, by rarity, elite rank and level."""
    rarity = const_json_loader[CHARACTER_TABLE][char["charId"]]["rarity"]
    rarity = int(rarity[-1]) - 1 if isinstance(rarity, str) else rarity
    rows = rules()["charStaminaMapping"][str(rarity)][str(char["evolvePhase"])]
    return next(row["staminaUpperLimit"] for _, row in rows if char["level"] <= row["levelUpperLimit"])


def _bottle(world):
    return world.detail["basicConst"]["drinkCostOnce"]


def left(world, inst_id):
    return world.run["stamina"].get(str(inst_id), 0)


def restore(world, inst_id, amount=None):
    """Give an operator 体力, all of it without an amount."""
    most = limit(world.player_data["troop"]["chars"][str(inst_id)])
    world.run["stamina"][str(inst_id)] = most if amount is None else min(most, left(world, inst_id) + amount)


def drinks_available(world):
    return world.theme["cook"]["drink"] // _bottle(world) if world.run.get("autoDrink") else 0


def show(world):
    """List those who cannot act today; call it after every change of 体力 or drinks."""
    drinks = drinks_available(world)
    # Whoever is tired may still defend the base, and nothing else can be fought while it is attacked.
    used = [] if base_attacked(world) else [
        int(key) for key, _ in world.player_data["troop"]["chars"]
        if not left(world, key) and not (drinks and int(key) not in world.run["drunk"]) and not _first_meal(world)
    ]
    if world.theme["troop"]["usedChar"].copy() != used:
        world.theme["troop"]["usedChar"] = used


def _first_meal(world):
    return not world.run["fed"]


def spend(world, operators, amount=1):
    """Let these act and return those who can: from their 体力, or with a drink once a day."""
    if _first_meal(world):
        world.run["fed"] = True
        for inst_id in operators[:economy("stamina.first_meal")]:
            restore(world, inst_id)
    acting = []
    for inst_id in operators:
        cook, drunk = world.theme["cook"], world.run["drunk"]
        if left(world, inst_id) + 1 == amount and inst_id not in drunk and drinks_available(world):
            cook["drink"] -= _bottle(world)
            world.run["poured"] = world.run.get("poured", 0) + _bottle(world)
            drunk.append(inst_id)
            restore(world, inst_id, 1)
        if left(world, inst_id) >= amount:
            world.run["stamina"][str(inst_id)] = left(world, inst_id) - amount
            acting.append(inst_id)
    show(world)
    return acting


def tire(world, operators, amount):
    """Take 体力 from those who have it; all of these act, as the base must be defended."""
    for inst_id in operators:
        if left(world, inst_id) >= amount:
            world.run["stamina"][str(inst_id)] = left(world, inst_id) - amount
    show(world)
    return operators


def _created(world):
    world.run.update({"stamina": {}, "drunk": [], "fed": False})
    world.theme["cook"]["drink"] = economy("start.drinks") * _bottle(world)


def _day_started(world):
    world.run["drunk"] = []
    weights = economy("stamina.night_weights")
    count, = random.choices(range(len(weights)), weights)
    tired = sorted(int(key) for key, _ in world.player_data["troop"]["chars"] if not left(world, key))
    for inst_id in random.sample(tired, min(count, len(tired))):
        restore(world, inst_id)
    show(world)


ENTRY = Part(id="stamina", created=_created, day_started=_day_started)
