"""act1arkhub 奇象巡展: lures, pheromones and the staff's shop."""

from dataclasses import dataclass
import random

from ...mission.missions import DAY_SECONDS, mission_day
from . import story
from .wire import OK, fields, message


LURE = "arkdex_change_creature"
SHORT, NOT_USABLE, NO_ROOM, WRONG_PLACE = 601, 603, 608, 609
SOLD_OUT, NOT_ON_SALE, EXPIRED = 605, 606, 607


@dataclass
class Effect:
    is_lure: bool
    uses: int
    # what it asks of the creatures: rarity, subspecies or traits as a mask
    rule: dict


def effect(number):
    row = story.dex()["itemEffectData"][str(number)]
    values = {value["key"]: value["valueStr"] or int(value["value"]) for _, value in row["blackboard"]}
    rule = story.rules()["pools"][values["id"]].copy() if "id" in values else {"traits": values["trait_mask"]}
    return Effect(row["buff"] == LURE, values.get("count", 1), rule)


def drop():
    return random.choice(story.rules()["itemDrops"].copy())


def use(progress, number, hall, now):
    """Use one item: a code, and the creature it brought out."""
    if progress["items"].get(str(number), 0) < 1:
        return SHORT, None
    what, unit = effect(number), None
    if what.is_lure:
        if progress["lure"]:
            return NOT_USABLE, None
        progress["lure"] = [number, what.uses]
    else:
        if hall.habitat is None:
            return WRONG_PLACE, None
        if not hall.has_room():
            return NO_ROOM, None
        unit = hall.bring_out(what.rule, now)
    progress["items"][str(number)] -= 1
    return OK, unit


def _goods(progress, now):
    """Today's goods, each with what is left; the staff share one stock."""
    day = mission_day(now)
    if progress["shop"].get("day") != day:
        shop = story.rules()["shop"]
        numbers = shop["always"].copy()
        for _, group in shop["drawn"]:
            numbers += sorted(random.sample(group.copy(), shop["draws"]))
        progress["shop"] = {"day": day, "goods": [[number, shop["goods"][str(number)][1]] for number in numbers]}
    return progress["shop"]["goods"]


def _price(number):
    return story.rules()["shop"]["goods"][str(number)][0]


def shop(progress, body, now):
    goods = [
        message(index, number, _price(number), left) for index, (number, left) in enumerate(_goods(progress, now), 1)
    ]
    refresh = (mission_day(now) + 1) * DAY_SECONDS - 4 * 3600
    return message(OK, fields(body).get(1, b""), message(refresh, goods))


def buy(progress, body, now):
    """The reply to a purchase: the stock and the coins that are left."""
    request = fields(body)
    index, count = request[1], request.get(2, 1)
    if progress["shop"].get("day") != mission_day(now):
        return message(EXPIRED), None
    goods = progress["shop"]["goods"]
    if not 0 < index <= len(goods):
        return message(NOT_ON_SALE), None
    row = goods[index - 1]
    price = _price(row[0])
    if row[1] < count:
        return message(SOLD_OUT), None
    if progress["coin"] < price * count:
        return message(SHORT), None
    row[1] -= count
    progress["coin"] -= price * count
    bought = story.grant(progress, {row[0]: count})
    return message(OK, index, row[0], row[1], price, progress["coin"]), bought
