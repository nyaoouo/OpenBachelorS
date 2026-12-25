"""What a choice of a 不期而遇 costs: whether the run can pay it, and the payment."""
from .incidents import GOLD, LIFE, STEPS
from .scrap import PART_KINDS, drop_part, scrap_catalogue


def _slots(current, item):
    """The slots of the held parts of a kind, or of the held relics of an id."""
    if item in PART_KINDS:
        kinds = scrap_catalogue()["scrapItemToType"]
        return sorted(slot for slot, part in current["module"]["scrap"]["inventory"] if kinds[part["id"]] == item)
    return sorted(slot for slot, relic in current["inventory"]["relic"] if relic["id"] == item)


def can_pay(current, item, count):
    prop = current["player"]["property"]
    if item == LIFE:
        return 0 < count < prop["hp"]["current"]
    if item == GOLD:
        return count <= prop["gold"]
    if item == STEPS:
        return count <= current["module"]["gridZone"]["stepRemain"]
    return count <= len(_slots(current, item))


def pay(current, item, count, rng):
    """Take the price, parts at random, and return the facts to record."""
    prop = current["player"]["property"]
    if item == LIFE:
        prop["hp"]["current"] -= count
    elif item == GOLD:
        prop["gold"] -= count
        return {"goldCost": count}
    elif item == STEPS:
        grid = current["module"]["gridZone"]
        grid["stepRemain"] -= count
        grid["needConfirmStepZero"] = grid["stepRemain"] == 0
    else:
        for slot in rng.sample(_slots(current, item), count):
            if item in PART_KINDS:
                drop_part(current["module"]["scrap"], slot)
            else:
                del current["inventory"]["relic"][slot]
    return {}
