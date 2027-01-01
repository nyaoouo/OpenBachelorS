from collections import Counter
from copy import deepcopy

from ....util import run_random as random
from ...run_economy import economy


HOME = "nB32E"
HOME_STAGE = "sandbox_1_27"
PEN_KEY = "baseMothPen"
PEN = "sandbox_1_building_23"
LARGE_PEN = "sandbox_1_building_41"
CAGES = ("sandbox_1_tactical_20", "sandbox_1_tactical_27")

# Common wildlife in the main map's hunting stages, keyed by the regular captured item number.
_WILDLIFE = {
    "enemy_7004_xbdeer": 1, "enemy_7004_xbdeer_2": 2,
    "enemy_7005_xbbull": 3, "enemy_7005_xbbull_2": 4,
    "enemy_7006_xbcrab": 5, "enemy_7006_xbcrab_2": 6,
    "enemy_7015_xbcrab2": 7, "enemy_7021_xbmoth": 8,
    "enemy_7047_xbdit": 23, "enemy_7049_xbnum": 25,
    "enemy_7007_xbbird": 26, "enemy_7020_xbtor": 27,
}
_HUNTS = {
    "09": (8,), "10": (3, 4, 8), "11": (3, 5, 6, 7), "12": (1, 2, 3, 4, 5, 6, 7, 8),
    "13": (1, 2, 3, 8), "50": (5, 6, 7), "53": (1, 2), "54": (1, 2), "55": (1, 2, 5, 7),
    "56": (1, 2), "57": (3,), "58": (3, 4), "59": (3, 4, 5), "60": (3, 4, 5), "61": (2, 4, 6),
    "16": (4, 6, 7), "97": (6, 7, 25), "99": (3, 4, 23, 25), "101": (7, 23, 25), "102": (1, 7, 23, 25),
    "103": (3, 4, 27), "104": (1, 3, 25), "105": (7, 23, 25, 27), "106": (7, 8, 23, 25, 26, 27),
}
_PRODUCTS = {
    1: "venison", 2: "venison", 3: "beef", 4: "beef", 5: "crab", 6: "crab", 7: "crab", 8: "poultry",
    21: "beak", 22: "shell", 23: "water", 24: "drop", 25: "gold", 26: "supermeat", 27: "ttlmeat",
}


def _livestock(detail):
    return {
        item: row for _, row in detail["livestockProduceData"]
        for item in (row["livestockItemId"], row["shinyLivestockItemId"]) if item
    }


def has_wildlife(stage_id):
    return stage_id.removeprefix("sandbox_1_") in _HUNTS


def shiny_animals(stage):
    """The client distributes each species' shiny count over the level's spawn actions."""
    chance = economy("wildlife.shiny_chance")
    shiny = {}
    if "hunt" in stage:
        for _, row in stage["hunt"]:
            if row["key"] in _WILDLIFE:
                count = sum(random.random() < chance for _ in range(row["count"][0]))
                if count:
                    shiny[row["key"]] = count
    return shiny


def capture_items(detail, stage_id, output):
    allowed = _HUNTS.get(stage_id.removeprefix("sandbox_1_"), ())
    available = _livestock(detail)
    captured = {}
    rows = output.get("enemyDeathDetail")
    if isinstance(rows, dict):
        for kind in ("1", "2"):
            enemies = rows.get(kind, {})
            if not isinstance(enemies, dict):
                return {}
            for enemy, count in enemies.items():
                species = _WILDLIFE.get(enemy)
                if species in allowed and type(count) is int and count > 0:
                    item = f"sandbox_1_animal_{species}"
                    if item in available:
                        item = available[item]["shinyLivestockItemId"] if kind == "2" else item
                        captured[item] = count
    # Older local reports supplied the captured item directly. Never count both observations.
    drops = output.get("entityDroppedThisLevel")
    if not captured and isinstance(drops, dict):
        for species in allowed:
            item = f"sandbox_1_animal_{species}"
            if item in available and type(drops.get(item)) is int and drops[item] > 0:
                captured[item] = drops[item]
    return captured


def capture_costs(cages, placed, quantity):
    if not quantity:
        return
    carried = Counter(cages)
    deployed = Counter(row["key"]["itemId"] for row in placed if row["key"]["itemId"] in CAGES)
    if not deployed and len(carried) == 1:
        # Legacy single-cage reports omit tactical placements.
        deployed = Counter({next(iter(carried)): quantity})
    if sum(deployed.values()) == quantity and deployed <= carried:
        return deployed


def _melee_tile(row, col):
    # level_sandbox1_27, bottom-up game coordinates. Exclude the preplaced planter at (22, 11).
    if not 1 <= row <= 22 or not 1 <= col <= 27 or (row, col) == (22, 11):
        return False
    if row in (1, 22):
        return 2 <= col <= 4 or 11 <= col <= 17 or 24 <= col <= 26
    if row in (2, 21):
        return 2 <= col <= 5 or 11 <= col <= 17 or 23 <= col <= 26
    if row == 3:
        return col not in (9, 10, 18, 19)
    if 10 <= row <= 14:
        return 2 <= col <= 26 and not (11 <= row <= 13 and 13 <= col <= 15)
    return True


def _footprint(pos, key):
    row, col = pos
    if key == LARGE_PEN:
        return {(r, c) for r in range(row - 1, row + 2) for c in range(col - 1, col + 2)}
    return {(row, col)}


def placement_available(buildings, pos, key):
    cells = _footprint(pos, key)
    if key in (PEN, LARGE_PEN) and not all(_melee_tile(*cell) for cell in cells):
        return False
    return not any(cells & _footprint(row["pos"], row["key"]) for row in buildings)


def saved_livestock(extra):
    saved = extra.get(PEN_KEY, [])
    if saved is True:
        return [{"pos": [3, 5], "item": "sandbox_1_animal_8"}]
    return deepcopy(saved or [])


def place_animal(detail, buildings, occupants, stock, pos, item, occurrence, repeats):
    species = _livestock(detail).get(item)
    pen = next((row for row in buildings if row["pos"] == pos), None)
    if not species or not pen or pen["key"] not in (PEN, LARGE_PEN) or pen["hpRatio"] <= 0:
        return False
    if detail["itemTrapData"][pen["key"]]["trapId"] != species["targetFenceId"]:
        return False
    if not all(_melee_tile(*cell) for cell in _footprint(pos, pen["key"])):
        return False
    residents = [row["item"] for row in occupants if row["pos"] == pos]
    if residents.count(item) >= occurrence:
        if pen["key"] == LARGE_PEN:
            repeats.add((tuple(pos), item))
        return True
    limit = detail["basicConst"]["unitFenceLimit" if pen["key"] == PEN else "unitRareFenceLimit"]
    if len(residents) >= limit or stock.get(item, 0) < 1:
        return False
    stock[item] -= 1
    occupants.append({"pos": pos, "item": item})
    return True


def _occupied_rooms(detail, buildings, occupants):
    # Adjacent ordinary fences share a room. The position retains ownership for withdrawal and damage.
    species = _livestock(detail)
    remaining = {tuple(row["pos"]): row["key"] for row in buildings if row["key"] in (PEN, LARGE_PEN)}
    while remaining:
        first = min(remaining)
        group = {first}
        pending = [first] if remaining.pop(first) == PEN else []
        while pending:
            r, c = pending.pop()
            for neighbor in ((r - 1, c), (r + 1, c), (r, c - 1), (r, c + 1)):
                if remaining.get(neighbor) == PEN:
                    del remaining[neighbor]
                    group.add(neighbor)
                    pending.append(neighbor)
        animals = Counter(
            species[row["item"]]["livestockEnemyId"] for row in occupants if tuple(row["pos"]) in group
        )
        if animals:
            yield group, animals


def animal_rooms(detail, buildings, occupants):
    return [
        {"room": index, "enemy": [{"id": key, "count": n} for key, n in animals.items()]}
        for index, (_, animals) in enumerate(_occupied_rooms(detail, buildings, occupants))
    ]


def resolve_repeated_placements(detail, buildings, occupants, stock, repeats, reported):
    # Resolve second animals after the full batch establishes the occupied room order.
    if not isinstance(reported, dict):
        return False
    species = _livestock(detail)
    room_ids = {
        pos: (str(index), animals)
        for index, (group, animals) in enumerate(_occupied_rooms(detail, buildings, occupants))
        for pos in group
    }
    for pos, item in sorted(repeats):
        room, animals = room_ids[pos]
        target = reported.get(room)
        enemy = species[item]["livestockEnemyId"]
        if not isinstance(target, dict) or type(target.get(enemy)) is not int:
            return False
        if target[enemy] > animals[enemy]:
            if sum(animals.values()) >= detail["basicConst"]["unitRareFenceLimit"] or stock.get(item, 0) < 1:
                return False
            stock[item] -= 1
            occupants.append({"pos": list(pos), "item": item})
            animals[enemy] += 1
    return True


def reported_rooms_match(reported, rooms):
    if not reported:
        return True
    if not isinstance(reported, dict) or len(reported) != len(rooms):
        return False
    for room in rooms:
        value = reported.get(str(room["room"]))
        expected = {row["id"]: row["count"] for row in room["enemy"]}
        if value != expected or any(type(count) is not int for count in value.values()):
            return False
    return True


def save_livestock(extra, stage, occupants, rooms):
    stage["animal"] = rooms
    if occupants:
        extra[PEN_KEY] = occupants
    else:
        extra.pop(PEN_KEY, None)


def clear_destroyed_pens(world, stage):
    if not world.extra.get(PEN_KEY) or world.theme["status"]["isChallenge"]:
        return
    buildings = stage["building"].copy()
    pens = {tuple(row["pos"]) for row in buildings if row["key"] in (PEN, LARGE_PEN)}
    occupants = [row for row in saved_livestock(world.extra) if tuple(row["pos"]) in pens]
    rooms = animal_rooms(world.detail, buildings, occupants)
    save_livestock(world.extra, stage, occupants, rooms)


def livestock_products(world, detail, stage, *, double=0):
    occupants = saved_livestock(world)
    if not occupants or animal_rooms(detail, stage["building"], occupants) != stage.get("animal", []):
        return {}
    species = _livestock(detail)
    products = Counter()
    # Shiny variants give as much as the others.
    daily = economy("facility.animal_output")
    for resident in occupants:
        info = species[resident["item"]]
        pen = next((row for row in stage["building"] if row["pos"] == resident["pos"]), None)
        if pen and pen["hpRatio"] > 0 and detail["itemTrapData"][pen["key"]]["trapId"] == info["targetFenceId"]:
            number = int(info["livestockItemId"].rsplit("_", 1)[1])
            if number in _PRODUCTS:
                products["sandbox_1_" + _PRODUCTS[number]] += daily * (2 if random.random() * 100 < double else 1)
    return products
