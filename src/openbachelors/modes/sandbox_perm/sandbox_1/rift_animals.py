"""The targets of rifts which the client draws, spawns and reports as rare animals."""
from .fixed_dungeon_1 import TURTLE_PREY
from .fixed_dungeon_4 import FIXED_RIFT4_RAID_GROUP
from .hunt_dungeon_1 import HUNT_PREY
from .rare_animals import MESSENGER, PREY, RARE_TURTLE, rare_animal


# Raid group in which a rift is laid out -> the client type of the animal and its enemy.
_ANIMALS = {
    **{group: (PREY, enemy) for group, (enemy, _) in HUNT_PREY.items()},
    **{group: (RARE_TURTLE, enemy) for group, (enemy, _) in TURTLE_PREY.items()},
    FIXED_RIFT4_RAID_GROUP: (MESSENGER, "enemy_7034_xbmsn"),
}


def place_rift_animals(dungeon):
    """Turn such a raid into one animal for each of its enemies: an animal is a single enemy in the battle."""
    raids = dungeon["enemy"]["enemyRush"]
    for raid_id, raid in raids.copy().items():
        if raid["groupKey"] not in _ANIMALS:
            continue
        kind, enemy = _ANIMALS[raid["groupKey"]]
        leaders = raid["boss"] if "boss" in raid else {}
        left = leaders[enemy]["hpRatio"] if enemy in leaders else 0
        health = {"health": left} if left else {}
        if "rareAnimal" not in dungeon["enemy"]:
            dungeon["enemy"]["rareAnimal"] = {}
        for number in range(raid["enemy"][0][0]):
            dungeon["enemy"]["rareAnimal"][f"{raid_id}_{number + 1}" if number else raid_id] = rare_animal(
                kind, enemy, raid["groupKey"], raid["path"][0], days=dungeon["map"]["season"]["remain"],
                source=raid["src"]["id"], found=True, **health,
            )
        del raids[raid_id]


def rift_animals(dungeon, node_id):
    """{uid: animal} of those which wait on this block."""
    enemy = dungeon["enemy"]
    animals = enemy["rareAnimal"].copy() if "rareAnimal" in enemy else {}
    return {uid: animal for uid, animal in animals.items() if animal["path"][0] == node_id}
