"""act1arkhub 奇象巡展: the creatures the player owns, their collection and the squads for duels."""

from . import story
from .wire import fields, lists, message, numbers


def add(progress, caught, now):
    """Put (template, persona) pairs into the bag; returns their new ids."""
    ids = []
    for template, persona in caught:
        progress["lastCreature"] += 1
        ids.append(progress["lastCreature"])
        progress["creatures"][str(ids[-1])] = [template, persona, 0, now]
        entry = progress["collection"].setdefault(str(template), [0, 0, 0])
        entry[0] |= persona
        entry[1] += 1
    return ids


def is_full(progress):
    return len(progress["creatures"]) >= story.dex()["dexConstData"]["arkdexCreatureBagMaxNum"]


def briefs(progress, ids):
    return [message(number, *progress["creatures"][str(number)][:2]) for number in ids]


def document(progress):
    return message(
        _creatures(progress, progress["creatures"]), _collection(progress, progress["collection"]),
        _squads(progress, progress["squads"]), progress["following"], *progress["offer"],
    )


def change(progress, creatures=(), deleted=(), templates=(), squads=()):
    """The message about changed rows. The client takes the following creature and the offer as totals each time."""
    return message(
        _creatures(progress, creatures), list(deleted), _collection(progress, templates),
        _squads(progress, squads), progress["following"], *progress["offer"],
    )


def like(progress, body):
    request = fields(body)
    key = str(request[1])
    if key in progress["creatures"]:
        progress["creatures"][key][2] = request.get(2, 0)
        return change(progress, creatures=[key])


def follow(progress, body):
    number = fields(body).get(1, 0)
    if number == 0 or str(number) in progress["creatures"]:
        progress["following"] = number
        return change(progress)


def delete(progress, body):
    gone = [number for number in numbers(body, 1) if str(number) in progress["creatures"]]
    return change(progress, deleted=gone, squads=take(progress, gone))


def take(progress, gone):
    """Remove creatures of the bag; returns the squads they left."""
    for number in gone:
        progress["creatures"].pop(str(number), None)
    if progress["following"] in gone:
        progress["following"] = 0
    if progress["offer"][1] in gone:
        progress["offer"] = [0, 0]
    touched = [key for key, squad in progress["squads"].items() if set(squad.values()) & set(gone)]
    for key in touched:
        squad = progress["squads"][key]
        progress["squads"][key] = {slot: number for slot, number in squad.items() if number not in gone}
    return touched


def set_squads(progress, body):
    touched = []
    for squad in map(lists, lists(body).get(1, ())):
        slots = {str(slot.get(1, 0)): slot.get(2, 0) for slot in map(fields, squad.get(2, ()))}
        touched.append(str(squad.get(1, [0])[0]))
        progress["squads"][touched[-1]] = {
            slot: number for slot, number in slots.items() if str(number) in progress["creatures"]
        }
    return change(progress, squads=touched)


def _creatures(progress, keys):
    return [message(int(key), *progress["creatures"][key]) for key in keys]


def _collection(progress, templates):
    return [message(int(key), *progress["collection"][str(key)]) for key in templates]


def _squads(progress, keys):
    return [
        message(int(key), [message(int(slot), number) for slot, number in progress["squads"][key].items()])
        for key in keys
    ]
