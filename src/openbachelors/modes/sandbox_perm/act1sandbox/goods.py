"""act1sandbox 沙中之火: what a run owns, by item id of its table."""
from ....const.filepath import SANDBOX_PERM_TABLE
from ....util.const_json_loader import const_json_loader
from ..sandbox_1.economy import add_balance, add_food_stack
from .table import rules


PREFIX = "sandbox_0_"


def kind_of(item):
    return const_json_loader[SANDBOX_PERM_TABLE]["itemData"][item]["itemType"]


def _store(world, item):
    """The balance an item is counted in; dishes and keepsakes have none."""
    theme = world.theme
    return {
        "COIN": theme["bank"]["coin"], "BUILDINGMAT": theme["bag"]["material"], "FOODMAT": theme["bag"]["material"],
        "SPECIALMAT": theme["bag"]["material"], "BUILDING": theme["build"]["building"],
        "TACTICAL": theme["build"]["tactical"],
    }.get(kind_of(item))


def owned(world, item):
    store = _store(world, item)
    return store[item] if item in store else 0


def gain(world, items, *, gathered=False):
    """Add goods, {item: count}, and return them as rows of a reply; `gathered` ones count for the score."""
    rows = []
    for item, count in items.items():
        if count <= 0:
            continue
        kind = kind_of(item)
        count = min(count, rules()["goldMax"] - owned(world, item)) if kind == "COIN" else count
        if kind == "FOOD":
            add_food_stack(world.theme["cook"]["food"], item, [], count)
        elif kind == "STAMINAPOT":
            world.theme["cook"]["drink"] += count * world.detail["basicConst"]["drinkCostOnce"]
        elif kind == "CRAFT":
            crafts = world.theme["bag"]["craft"].copy()
            if item in crafts:
                continue
            world.theme["bag"]["craft"] = [*crafts, item]
            if item in world.detail["runeDatas"]:
                runes = world.theme["buff"]["rune"]
                runes["global"] = [*runes["global"].copy(), item]
        else:
            add_balance(_store(world, item), item, count)
        if gathered:
            tally = world.run["gathered"]
            tally[item] = tally.get(item, 0) + count
        rows.append({"id": item, "count": count})
    return rows


def affordable(world, costs):
    return all(owned(world, item) >= count for item, count in costs.items())


def pay(world, costs):
    for item, count in costs.items():
        store = _store(world, item)
        store[item] -= count
