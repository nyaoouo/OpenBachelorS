from ....util import run_random as random
from ...run_economy import economy
from .economy import add_balance


# SandboxV2RareAnimalType of the client. A messenger is a worker to escort, prey the animal a hunting rift is after.
RARE_DEAR, RARE_TURTLE, MESSENGER, PREY = range(4)
# Animal of an encounter effect: type for the client, enemy, raid group, meat of a beaten one and the caught animal.
_ANIMALS = {
    "event_effect_xbbird": (RARE_DEAR, "enemy_7007_xbbird", "deer_god", ("supermeat", 3), 26),
    "event_effect_xbtor": (RARE_TURTLE, "enemy_7020_xbtor", "turtle_god", ("ttlmeat", 2), 27),
}
_SOURCE = "opening-rare-animal"
_ROAMED_TYPES = {3, 4, 5, 6}  # Conflict, fortress, resource and hunting blocks.
_SHINY = 2
_FULL_HP = 10000


def rare_animal(kind, enemy, group, node, *, days, source, found, health=_FULL_HP):
    return {
        "rareAnimalType": kind, "enemyId": enemy, "enemyGroupKey": group, "day": days, "path": [node],
        "badge": 0, "src": {"type": 0, "id": source}, "extra": {"hpRatio": health, "found": found},
    }


def advance_rare_animals(theme):
    """Let the animals of yesterday's encounters appear and those that waited long enough leave."""
    main = theme["main"]
    animals = main["enemy"].setdefault("rareAnimal", {})
    for uid, row in list(animals.items()):
        if row["day"] > 1:
            row["day"] -= 1
        else:
            del animals[uid]
    nodes = main["map"]["node"]
    blocks = [key for key, node in nodes.items() if node["state"] >= 2 and node["type"] in _ROAMED_TYPES]
    for effect in main.get("event", {}).get("effect") or ():
        if effect["id"] not in _ANIMALS or not blocks:
            continue
        kind, enemy, group, _, _ = _ANIMALS[effect["id"]]
        taken = {row["path"][0] for row in animals.values()}
        node = random.choice([key for key in blocks if key not in taken] or blocks)
        number = main["game"]["day"]
        while f"ra_{number}" in animals:
            number += 1
        animals[f"ra_{number}"] = rare_animal(
            kind, enemy, group, node, days=economy("rare_animal.stay_days"), source=_SOURCE, found=False,
        )


def shiny_uni_enemy(dungeon, node_id):
    """The special-animal check takes an instance uid, unlike ordinary level wildlife."""
    chance = economy("wildlife.shiny_chance")
    enemy = dungeon["enemy"]
    return [
        uid for uid, row in (enemy["rareAnimal"] if "rareAnimal" in enemy else ())
        if row["path"][0] == node_id and row["rareAnimalType"] != MESSENGER
        and not row["enemyGroupKey"].endswith("_ally") and random.random() < chance
    ]


def keep_animal_health(dungeon, node_id, output):
    """Keep the health that the animals of a block have left after a battle; workers to escort start each one unhurt."""
    enemy = dungeon["enemy"]
    animals = enemy["rareAnimal"] if "rareAnimal" in enemy else {}
    reported = output.get("uniEnemyStatus") or {}
    for uid, row in animals.copy().items():
        health = (reported.get(uid) or {}).get("hpRatio")
        if row["rareAnimalType"] == MESSENGER:
            continue
        if row["path"][0] == node_id and type(health) is int and 0 < health <= _FULL_HP:
            animals[uid]["extra"]["hpRatio"] = health


def settle_rare_animals(theme, node_id, output, *, raid):
    """Remove the beaten and caught animals of a block and pay what the battle has not paid yet."""
    enemy = theme["main"]["enemy"]
    animals = enemy["rareAnimal"] if "rareAnimal" in enemy else {}
    beaten = output.get("huntedUniEnemies") or ()
    caught = {uid: kind for uid, kind in (output.get("uniEnemyDeathDetail") or {}).items() if kind in (1, _SHINY)}
    rewards = []
    for uid, row in list(animals.copy().items()):
        if row["path"][0] != node_id or (uid not in beaten and uid not in caught):
            continue
        del animals[uid]
        meat, number = next(reward for _, name, _, *reward in _ANIMALS.values() if name == row["enemyId"])
        if uid in caught:
            item = f"sandbox_1_animal_{number + 10 * (caught[uid] == _SHINY)}"
            add_balance(theme["build"]["animal"], item, 1)
            rewards.append({"id": item, "count": 1})
        elif raid:
            # An ordinary battle pays the meat with the other drops, a raid battle pays none of them.
            item, count = f"sandbox_1_{meat[0]}", meat[1]
            add_balance(theme["bag"]["material"], item, count)
            rewards.append({"id": item, "count": count})
    return rewards
