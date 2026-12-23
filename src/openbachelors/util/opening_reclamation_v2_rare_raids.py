from . import run_random as random
from .opening_reclamation_v2_raids import (
    CRAB_QUEST, EVENT_SOURCE, REST_MODE, _append_raid, _paths_to, _raid_path, march, new_raid_share, raid_happens, thin_raid,
)
from .opening_reclamation_v2_story import STORY_KEY


FORTRESS = 4
CRABS = "opening_reclamation_v2_crabs"
_CRAB_GROUP, _CRAB_BLOCK, _CRAB_LIMIT = "crazy_crabs", "n9EF3", 100
_CRAB_KINDS = ("enemy_7006_xbcrab", "enemy_7006_xbcrab_2")
FORTRESS_WINS = "opening_reclamation_v2_fortress_wins"
THIEVES_SEEN = "opening_reclamation_v2_thieves"
_ELITE, RALLY, THIEF = 1, 4, 5
RALLY_SOURCE, THIEF_SOURCE = "opening-rally", "opening-thief"
_FIRST_DAY = 16
_ELITE_CHANCE = _RALLY_CHANCE = 10
_OUTPOST = 2
_ESCAPE_DAYS = 3
# Gold that calls the thieves for the first time, and what they take (PRTS 沙洲遗闻/敌袭记录).
_THIEVES = {"thief_group1": (1000, 233), "thief_group2": (2000, 666)}
# Part of the enemies that has gathered, by the days left until they set out.
_GATHERED = {2: 40, 1: 80, 0: 100}


def _alive(raid):
    return not raid["state"] and any(row[0] for row in raid["enemy"])


def _groups(detail, kind):
    return [group for _, group in detail["rushEnemyData"]["rushEnemyGroupConfigs"][kind]]


def _escape_path(nodes, home):
    """Lead thieves from a discovered outpost away from the home camp."""
    distance = {node: len(path) for node, path in _paths_to(nodes, home).items()}
    starts = [node for node in distance if nodes[node]["type"] == _OUTPOST]
    if not starts:
        return None
    path = [random.choice(starts)]
    while len(path) < _ESCAPE_DAYS:
        onward = [node for node in nodes[path[-1]]["relate"]["adj"] if distance.get(node, 0) > distance[path[-1]]]
        if not onward:
            break
        path.append(random.choice(onward))
    return path


def _send_thieves(world, raids, detail, home):
    gold = detail["basicConst"]["goldItemId"]
    coins = world["bank"]["coin"]
    seen = world.setdefault(THIEVES_SEEN, [])
    for group_key, (limit, loot) in _THIEVES.items():
        path = _escape_path(world["main"]["map"]["node"], home)
        if group_key in seen or coins.get(gold, 0) < limit or not path:
            continue
        coins[gold] -= loot
        seen.append(group_key)
        group = next(group for group in _groups(detail, "THIEF") if group["enemyGroupKey"] == group_key)
        thin_raid(world["main"], raids[_append_raid(raids, group, world["main"]["game"]["day"], path, THIEF_SOURCE, THIEF)])
        return


def _living_crabs(main):
    return any(raid["groupKey"] == _CRAB_GROUP and any(row[0] for row in raid["enemy"]) for raid in main["enemy"]["enemyRush"].copy().values())


def count_crabs(world, output):
    """Count the beaten and caught 岩壳蟹; the client reports a beaten one by its single drop."""
    if _living_crabs(world.theme["main"]):
        return
    caught = output.get("enemyDeathDetail") or {}
    rows = [output.get("entityDroppedThisLevel"), caught.get("1"), caught.get("2")]
    counts = [row.get(crab) for row in rows if isinstance(row, dict) for crab in _CRAB_KINDS]
    beaten = sum(count for count in counts if type(count) is int and count > 0)
    if beaten:
        world.extra[CRABS] = world.extra.get(CRABS, 0) + beaten


def _send_crabs(world, raids, detail, home):
    if world.get(CRABS, 0) < _CRAB_LIMIT:
        return
    world[CRABS] = 0
    main = world["main"]
    nodes = main["map"]["node"]
    group = next(group for group in _groups(detail, "NORMAL") if group["enemyGroupKey"] == _CRAB_GROUP)
    path = _paths_to(nodes, home).get(_CRAB_BLOCK) or _raid_path(nodes, home)
    raid = raids[_append_raid(raids, group, main["game"]["day"], path, CRAB_QUEST, 0)]
    raid["src"]["type"] = raid["badge"] = 1
    thin_raid(main, raid)


def refresh_crab_quest(theme):
    """Track the raid of the crabs as a quest while it lasts."""
    quest = theme["quest"]
    pending = quest["pending"].copy()
    others = [row for row in pending if row["id"] != CRAB_QUEST]
    alive = _living_crabs(theme["main"])
    if alive == (len(others) == len(pending)):
        quest["pending"] = [*others, *([{"id": CRAB_QUEST, "state": False, "progress": []}] if alive else [])]
        if not alive:
            quest["complete"] = list(dict.fromkeys([*quest["complete"].copy(), CRAB_QUEST.rpartition("_")[0]]))


def _send_elite(world, raids, detail, home):
    main = world["main"]
    nodes, season = main["map"]["node"], main["map"]["season"]
    season_start = main["game"]["day"] - (season["total"] - season["remain"])
    wins = world.get(FORTRESS_WINS, {})
    # The fortress behind 炎岩关 is reached only through that gate.
    gates = world.get(STORY_KEY, {}).get("clearedGates", ())
    paths = [
        path for start, path in _paths_to(nodes, home, gates).items()
        if nodes[start]["type"] == FORTRESS and nodes[start]["zone"] in ("z_1_1", "z_1_4") and wins.get(start, 0) < season_start
    ]
    if paths and raid_happens(main, _ELITE_CHANCE):
        group = random.choice(_groups(detail, "ELITE")[:10])
        thin_raid(main, raids[_append_raid(raids, group, main["game"]["day"], random.choice(paths), EVENT_SOURCE, _ELITE)])


def _gather(raid, days):
    """Let more enemies join; those that were beaten stay away."""
    raid["wait"] = days
    rows = []
    for (left, present), total in zip(raid["enemy"], raid["full"]):
        grown = max(present, -(-total * _GATHERED[days] // 100))
        rows.append([left + grown - present, grown])
    raid["enemy"] = rows


def _send_rally(world, raids, detail, home):
    main = world["main"]
    if not raid_happens(main, _RALLY_CHANCE):
        return
    group = random.choice(_groups(detail, "RALLY"))
    raid = raids[_append_raid(raids, group, main["game"]["day"], _raid_path(main["map"]["node"], home), RALLY_SOURCE, RALLY)]
    raid["full"] = [new_raid_share(main, row[1]) for row in raid["enemy"]]
    raid["enemy"] = [[0, 0] for _ in raid["full"]]
    _gather(raid, max(_GATHERED))


def advance_rare_raids(world, detail):
    """Move the thieves and gathering raids of a new day and send new ones."""
    main = world["main"]
    raids = main["enemy"]["enemyRush"]
    for uid, raid in list(raids.items()):
        if not _alive(raid):
            continue
        if raid["enemyRushType"] == THIEF:
            if len(raid["path"]) > 1:
                march(raid, main, detail)
            else:
                del raids[uid]
        elif raid["enemyRushType"] == RALLY:
            if raid.get("wait"):
                _gather(raid, raid["wait"] - 1)
            else:
                march(raid, main, detail)
    home = detail["mapData"][main["game"]["mapId"]]["centerNodeId"]
    if home not in main["map"]["node"]:
        return
    _send_crabs(world, raids, detail, home)
    refresh_crab_quest(world)
    if world["status"]["mode"] == REST_MODE:
        return
    kinds = {raid["enemyRushType"] for raid in raids.values() if _alive(raid)}
    if THIEF not in kinds:
        _send_thieves(world, raids, detail, home)
    if main["game"]["day"] < _FIRST_DAY:
        return
    if _ELITE not in kinds:
        _send_elite(world, raids, detail, home)
    if RALLY not in kinds:
        _send_rally(world, raids, detail, home)


def record_fortress_win(world, node_id):
    """A beaten fortress sends no raid for the rest of the season."""
    world.extra.setdefault(FORTRESS_WINS, {})[node_id] = world._game()["day"]
