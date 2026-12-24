from collections import deque

from ....util import run_random as random
from .upgrades import block_upgrades


NATURAL_SOURCE = "opening-natural"
BANDIT_SOURCE = "opening-bandit"
EVENT_SOURCE = "opening-event"
INHERITED_SOURCE = "opening-challenge-inherited"
CHALLENGE_D31_SOURCE = "opening-challenge-d31"
CHALLENGE_D34_SOURCE = "opening-challenge-d34"
CHALLENGE_D40_SOURCE = "opening-challenge-d40"
CHALLENGE_D43_SOURCE = "opening-challenge-d43"
REST_MODE = 2

_CHALLENGE_MAP = "sandbox_1_main_0"
_CHALLENGE_WAVES = {
    31: (CHALLENGE_D31_SOURCE, "wilder_group", ("n3259", "nB32E")),
    34: (CHALLENGE_D34_SOURCE, "pilot_group", ("n35C1", "n3259", "nB32E")),
    40: (CHALLENGE_D40_SOURCE, "dva_group", ("nCFA1", "n35C1", "n3259", "nB32E")),
    43: (CHALLENGE_D43_SOURCE, "ghking_group", ("n3259", "nB32E")),
}
CRAB_QUEST = "bonus_crzcrabs_2"
_CHALLENGE_SOURCES = {source for source, _, _ in _CHALLENGE_WAVES.values()}
# Raids of fixed days: group and days to arrive, or the official path (PRTS 沙洲遗闻/敌袭记录).
_SCHEDULE = {
    3: ("NORMAL", "normal_guide1", 3),
    5: ("NORMAL", "normal_guide2", 3),
    10: ("NORMAL", "normal_guide3", 4),
    15: ("NORMAL", "normal_guide4", 5),
    25: ("BOSS", "wilder_group", ("n97C7", "n20CB", "n2259", "n88A8", "n8340", "nB32E")),
    60: ("BOSS", "dva_group", 4),
    100: ("BOSS", "slwazd_group", 7),
}
_LAST_GUIDE_DAY = 15
_FOREST = "z_1_1"
_ELITE = 1
_LEADER = 2
_BANDIT = 3
_BANDIT_CHANCE = 15
_BANDIT_DISTANCE = 3
_BOAR_GROUP, _BOAR_LAIR = "event_2", "nF586"
# Effects of 战争与和平: "slightly more likely" and "slightly fewer enemies".
_RAIDS_MORE_LIKELY, _FEWER_ENEMIES = "event_effect_rushup", "event_effect_rushscale"
_ADDED_CHANCE = 10
_ENEMY_SHARE = 80
_IMPASSABLE = {1, 12, 13}  # The home camp, story gates and the camp's rear.


def _paths_to(nodes, target, open_gates=()):
    """Return the shortest path to the target from every discovered block around it."""
    paths = {target: [target]}
    queue = deque([target])
    while queue:
        node = queue.popleft()
        for near in nodes[node]["relate"]["adj"]:
            if near not in paths and nodes[near]["state"] >= 2 and (
                nodes[near]["type"] not in _IMPASSABLE or near in open_gates
            ):
                paths[near] = [near, *paths[node]]
                queue.append(near)
    return paths


def _raid_path(nodes, home, days=None):
    """Lead a raid from a discovered block of the forest, two or more blocks away, to the home camp."""
    paths = [path for path in _paths_to(nodes, home).values() if len(path) > 2 and nodes[path[0]]["zone"] == _FOREST]
    if days:
        reach = max((len(path) for path in paths if len(path) <= days + 1), default=0)
        paths = [path for path in paths if len(path) == reach]
    return random.choice(paths) if paths else [nodes[home]["relate"]["adj"][0], home]


def _destroy_weak_raid(raid, main, detail):
    """An upgraded block finishes off a passing raid that has less than a tenth of its enemies left."""
    node = raid["path"][0]
    left, total = (sum(row[index] for row in raid["enemy"]) for index in (0, 1))
    if raid["enemyRushType"] != _LEADER and left * 10 < total and "node_upgrade_battle" in block_upgrades(
        detail, main["map"]["node"][node], main["stage"]["node"][node],
    ):
        raid["enemy"] = [[0, row[1]] for row in raid["enemy"]]
        raid["state"] = 1


def march(raid, main, detail):
    """Move a raid by one block; the block that it leaves and the next one may finish it off."""
    _destroy_weak_raid(raid, main, detail)
    if not raid["state"] and len(raid["path"]) > 1:
        raid["path"] = raid["path"][1:]
        _destroy_weak_raid(raid, main, detail)


def _has_effect(main, effect):
    event = main["event"] if "event" in main else {}
    return any(row["id"] == effect for row in (event["effect"].copy() if "effect" in event else ()))


def raid_happens(main, chance):
    chance += _ADDED_CHANCE if _has_effect(main, _RAIDS_MORE_LIKELY) else 0
    return random.random() * 100 < chance


def new_raid_share(main, count):
    return max(1, count * _ENEMY_SHARE // 100) if _has_effect(main, _FEWER_ENEMIES) else count


def thin_raid(main, raid):
    counts = [new_raid_share(main, row[1]) for row in raid["enemy"].copy()]
    raid["enemy"] = [[count, count] for count in counts]


def _boar_path(nodes, home):
    return _paths_to(nodes, home).get(_BOAR_LAIR)


def boars_can_come(main, detail):
    return _boar_path(main["map"]["node"].copy(), detail["mapData"][main["game"]["mapId"]]["centerNodeId"]) is not None


def spawn_event_raid(main, detail, group_key):
    """Send the raid of an encounter: boars leave their lair, the others appear at an outpost."""
    nodes = main["map"]["node"].copy()
    home = detail["mapData"][main["game"]["mapId"]]["centerNodeId"]
    path = _boar_path(nodes, home) if group_key == _BOAR_GROUP else None
    if path is None:
        path = random.choice([route for route in _paths_to(nodes, home).values() if len(route) == 2])
    group = next(
        row for _, row in detail["rushEnemyData"]["rushEnemyGroupConfigs"]["ELITE"] if row["enemyGroupKey"] == group_key
    )
    raids = main["enemy"]["enemyRush"]
    thin_raid(main, raids[_append_raid(raids, group, main["game"]["day"], path, EVENT_SOURCE, _ELITE)])


def _spawn_bandits(world, raids, detail):
    """Send bandits to retake a captured town."""
    from .missions import _town_day
    from .town_mission import TOWNS

    active = any(
        raid["enemyRushType"] == _BANDIT and any(row[0] > 0 for row in raid["enemy"]) for raid in raids.values()
    )
    main = world["main"]
    if active or not raid_happens(main, _BANDIT_CHANCE):
        return
    nodes = main["map"]["node"]
    routes = [
        path for town in TOWNS if _town_day(world, town) is not None
        for start, path in _paths_to(nodes, town).items()
        if len(path) == _BANDIT_DISTANCE + 1 and nodes[start]["zone"] == nodes[town]["zone"]
    ]
    if routes:
        _, group = random.choice(list(detail["rushEnemyData"]["rushEnemyGroupConfigs"]["BANDIT"]))
        _append_raid(raids, group, main["game"]["day"], random.choice(routes), BANDIT_SOURCE, _BANDIT)


def advance_reclamation_raids(world, detail):
    main = world["main"]
    if not main["map"].get("node"):
        return
    raids = main.setdefault("enemy", {}).setdefault("enemyRush", {})
    known = set(raids)
    _advance_raids(world, detail, raids)
    if not world["status"].get("isChallenge"):
        for uid in raids.keys() - known:
            thin_raid(main, raids[uid])


def _advance_raids(world, detail, raids):
    main = world["main"]
    nodes = main["map"]["node"]
    game, status = main["game"], world["status"]
    day = game["day"]
    natural_active = False
    for raid in raids.values():
        source = raid.get("src", {}).get("id")
        if (
            (source not in (NATURAL_SOURCE, INHERITED_SOURCE, BANDIT_SOURCE, EVENT_SOURCE, CRAB_QUEST) and source not in _CHALLENGE_SOURCES)
            or not any(row[0] > 0 for row in raid["enemy"])
        ):
            continue
        if source == INHERITED_SOURCE or day > raid["day"]:
            march(raid, main, detail)
        if source == NATURAL_SOURCE and not raid["state"]:
            natural_active = True

    if status["mode"] == REST_MODE:
        return
    if not status.get("isChallenge"):
        _spawn_bandits(world, raids, detail)
    wave = _CHALLENGE_WAVES.get(day)
    if wave and status.get("isChallenge") and game["mapId"] == _CHALLENGE_MAP:
        source, group_key, path = wave
        home = detail["mapData"][_CHALLENGE_MAP]["centerNodeId"]
        if (
            home == path[-1] and all(node in nodes for node in path)
            and all(
                target in nodes[origin]["relate"]["adj"] and origin in nodes[target]["relate"]["adj"]
                for origin, target in zip(path, path[1:])
            )
        ):
            # A defeated wave still owns its challenge day.
            if not any(
                raid.get("src", {}).get("id") == source and raid["day"] == day
                for raid in raids.values()
            ):
                groups = detail["rushEnemyData"]["rushEnemyGroupConfigs"]["BOSS"]
                group = next(row for _, row in groups if row["enemyGroupKey"] == group_key)
                _append_raid(raids, group, day, list(path), source, 2)
            return

    home = detail["mapData"][game["mapId"]]["centerNodeId"]
    if home not in nodes or not nodes[home]["relate"]["adj"]:
        return
    if not status.get("isChallenge") and day in _SCHEDULE:
        kind, group_key, route = _SCHEDULE[day]
        path = _raid_path(nodes, home, route) if type(route) is int else list(route)
        group = next(
            row for _, row in detail["rushEnemyData"]["rushEnemyGroupConfigs"][kind] if row["enemyGroupKey"] == group_key
        )
        _append_raid(raids, group, day, path, NATURAL_SOURCE, _LEADER if kind == "BOSS" else 0)
        return
    const = detail["gameConst"]
    due = (day - 1) % const["daysBetweenAssessment"] == 0
    if not status.get("isChallenge"):
        more = _has_effect(main, _RAIDS_MORE_LIKELY) and random.random() * 100 < _ADDED_CHANCE
        due = not natural_active and (due or more)
    if not due:
        return
    if any(raid.get("src", {}).get("id") == NATURAL_SOURCE and raid["day"] == day for raid in raids.values()):
        return
    if not status.get("isChallenge") and day <= _LAST_GUIDE_DAY:
        return
    groups = [
        group for _, group in detail["rushEnemyData"]["rushEnemyGroupConfigs"]["NORMAL"]
        if group["enemyGroupKey"].startswith("normal_group")
    ]
    # Keep the original first wave and rotate only fixed, non-event enemy rosters.
    cycle = max(0, (day - 1) // const["daysBetweenAssessment"] - int(not status.get("isChallenge")))
    group = groups[cycle % len(groups)]
    path = [nodes[home]["relate"]["adj"][0], home] if status.get("isChallenge") else _raid_path(nodes, home)
    _append_raid(raids, group, day, path, NATURAL_SOURCE, 0)


def _append_raid(raids, group, day, path, source, raid_type):
    suffix = day
    while f"er_{suffix}" in raids:
        suffix += 1
    # The cadence is local. The group and wire projection use the shipped configuration.
    uid = f"er_{suffix}"
    raids[uid] = {
        "enemyRushType": raid_type,
        "groupKey": group["enemyGroupKey"],
        "state": 0,
        "day": day,
        "path": path,
        "enemy": [[unit["count"], unit["count"]] for _, unit in group["enemy"]],
        "badge": 0,
        "src": {"type": 0, "id": source},
    }
    return uid


def active_raids(main, node_id):
    raids = main["enemy"]["enemyRush"]
    found = []
    for uid, raid in raids:
        route = raid["path"]
        if len(route) and route[0] == node_id and any(row[0] > 0 for _, row in raid["enemy"]):
            found.append(uid)
    return found


def _remaining_raid(original, supplied):
    if not isinstance(supplied, list):
        return original
    updates = {}
    for offset, unit in enumerate(supplied):
        if type(unit) is int and len(supplied) == len(original):
            index, count = offset, unit
        elif isinstance(unit, dict):
            index, count = unit.get("enemyIndex"), unit.get("count")
        else:
            return original
        if (
            type(index) is not int or not 0 <= index < len(original) or index in updates
            or type(count) is not int or not 0 <= count <= original[index][0]
        ):
            return original
        updates[index] = count
    for index, count in updates.items():
        original[index][0] = count
    return original


def settle_raids(raid_map, raid_ids, reported, won):
    before, after, defeated = 0, 0, []
    for uid in raid_ids:
        raid = raid_map[uid]
        old = raid["enemy"].copy()
        before += sum(pair[0] for pair in old)
        new = ([[0, total] for _, total in old] if won and not reported
               else _remaining_raid(old, reported.get(uid)))
        survivors = sum(pair[0] for pair in new)
        after += survivors
        if survivors:
            raid["enemy"] = new
        else:
            defeated.append(raid["enemyRushType"])
            raid["enemy"] = new
            raid["state"] = 1
    return [before, after], defeated
