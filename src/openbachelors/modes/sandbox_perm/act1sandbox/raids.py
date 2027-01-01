"""act1sandbox 沙中之火: normal, elite and boss raids: birth, way, days, arrival, health, the base under attack."""
from ....util import run_random as random
from ....util.const_json_loader import const_json_loader
from ...run_economy import economy
from ..sandbox_1.battle import _keep_leader_health, _record_base_condition
from ..sandbox_1.raids import active_raids, march, settle_raids
from ..sandbox_1.upgrades import block_upgrades
from .goods import PREFIX, gain, kind_of
from .map import HOME, MARKET, NEST, around, base_attacked, home_node, nodes_of, raid_starts, unveil, way_home
from .parts import Part
from .stamina import show
from .table import rules


# The client numbers its raid kinds in this order; the score has a line for each.
KINDS = ("NORMAL", "ELITE", "BOSS")
LINES = ("normalRaids", "eliteRaids", "bossRaids")
_TOWER = "trap_412_redtower"
_BANNER = PREFIX + "craft_3"  # 埋沙旗帜: new raids bring fewer enemies.
_SCOUT_POST = "node_upgrade_scout"
_LAYOUTS = "data/act1sandbox_layouts.json"
# Crab legs cooked or pressed since the last 愤怒的岩壳蟹, kept for the account.
_CRABS = "opening_act1sandbox_crabs"
_DEER, _CRAB_RUSH = "deer_god", "crazy_crabs"
# Pictures of the raid groups that the later edition does not have, by group or else by kind.
_PICTURES = {
    "NORMAL": "img_rush_normal", "ELITE": "img_rush_elite", "deer_god": "img_xbbird",
    "ending_a_group": "img_enemy_slwazd", "ending_b_group": "img_enemy_dva",
}


def add_pictures(detail):
    """Give every raid group of the client's table a picture row; one without shows as a white square."""
    icons = detail["floatIconData"]
    for kind, groups in detail["rushEnemyData"]["rushEnemyGroupConfigs"].items():
        for group in groups:
            key = group["enemyGroupKey"]
            if key not in icons:
                icons[key] = {"picId": _PICTURES.get(key) or _PICTURES[kind], "picName": None}


def _starts(world):
    """The blocks of `map.raid_starts` that no raid holds, farthest first."""
    return [key for key in raid_starts(world) if not active_raids(world.main, key)]


def _depth(world, node_id):
    return world.main["map"]["node"][node_id]["relate"]["depth"]


def spawn(world, group_key, node_id=None):
    """Put a raid of the table on a block, or on one of the blocks farthest from the base."""
    configs = world.detail["rushEnemyData"]["rushEnemyGroupConfigs"].copy()
    kind, group = next(
        (kind, row) for kind, rows in configs.items() for row in rows if row["enemyGroupKey"] == group_key
    )
    if node_id is None:
        starts = _starts(world)
        node_id = random.choice([key for key in starts if _depth(world, key) == _depth(world, starts[0])])
    counts = [unit["count"] for unit in group["enemy"]]
    if _BANNER in world.theme["bag"]["craft"].copy():
        counts = [count and max(1, count * economy("raid.banner_percent") // 100) for count in counts]
    world.run["raid"]["born"] += 1
    world.main["enemy"]["enemyRush"][f"er_{world.run['raid']['born']}"] = {
        "enemyRushType": KINDS.index(kind), "groupKey": group_key, "state": 0, "day": world.day,
        "path": way_home(world, node_id),
        "enemy": [[count, count] for count in counts], "badge": 0, "src": {"type": 0, "id": "opening-natural"},
    }
    unveil(world, [node_id])


def answer_calls(world):
    """Send the raids that encounters and visitors asked for: rows {node, kind} of kind ambush or elite."""
    notes = world.run.get("encounters")  # written by encounters.py and visitors.py
    if not notes or not notes["raids"] or world.refused():
        return
    for call in notes["raids"]:
        group = call["group"] if "group" in call else _group(world, "ELITE")
        node_id = call["node"]
        # A raid of the base or the market sets out from afar instead.
        if node_id and world.main["map"]["node"][node_id]["type"] in (HOME, MARKET):
            node_id = None
        spawn(world, group, node_id)
    notes["raids"] = []


def refresh_upgrades(world, node_id):
    """Store the battle runes of a block's 营垒 and 岗哨; a 岗哨 shows the blocks two steps around it."""
    nodes = world.main["map"]["node"]
    upgrades = block_upgrades(world.detail, nodes[node_id], world.main["stage"]["node"][node_id])
    runes = world.theme["buff"]["rune"]["node"]
    previous = runes[node_id].copy() if node_id in runes else []
    current = [rune for rune in previous if rune not in world.detail["nodeUpgradeData"]] + upgrades
    if current != previous:
        runes[node_id] = current
    if _SCOUT_POST in upgrades:
        unveil(world, around(world, node_id, 2))


def _standing(raid):
    return not raid["state"] and any(row[0] > 0 for row in raid["enemy"].copy())


def _check_base(world):
    if any(base["isDead"] for _, base in world.main["stage"]["node"][home_node(world)]["base"]):
        world.run["raid"]["lost"] = True


def _assault(world):
    """A raid that stood at the base through a day takes a share of it."""
    stage = world.main["stage"]["node"][home_node(world)]
    bases = stage["base"].copy()
    for base in bases:
        base["hpRatio"] = max(0, base["hpRatio"] - economy("raid.assault"))
        base["isDead"] = int(not base["hpRatio"])
    stage["base"] = bases
    _check_base(world)


def _group(world, kind):
    """Choose an ordinary group of a kind; groups of events and endings have other names."""
    prefix = kind.lower() + "_group"
    groups = world.detail["rushEnemyData"]["rushEnemyGroupConfigs"][kind].copy()
    return random.choice([row["enemyGroupKey"] for row in groups if row["enemyGroupKey"].startswith(prefix)])


def consumed(world, items):
    """Count the crab legs that were eaten up, which the crabs come for."""
    crab = PREFIX + "crab"
    if crab in items:
        store = world.player_data.extra_save.save_obj
        store[_CRABS] = store.get(_CRABS, 0) + items[crab]


def _deer(world):
    """落沙晶蹄兽 appears on a block and stays there."""
    outer = [key for key in _starts(world) if _depth(world, key) <= economy("raid.reach")]
    if not outer:
        return
    node_id = random.choice(outer)
    spawn(world, _DEER, node_id)
    world.main["enemy"]["enemyRush"][f"er_{world.run['raid']['born']}"]["path"] = [node_id]
    world.run["raid"]["deer"] = True


def _births(world):
    day = world.day
    if day >= economy("run.last_day"):
        return  # Only the boss comes now (endings.py).
    if day == economy("raid.crab_day") and world.run["raid"]["crabs"]:
        spawn(world, _CRAB_RUSH)
    if day >= economy("raid.deer_from") and not world.run["raid"]["deer"] and (
        random.random() * 100 < economy("raid.deer_percent")
    ):
        _deer(world)
    if day in economy("raid.normal_days"):
        outer = [key for key in _starts(world) if _depth(world, key) <= economy("raid.reach")]
        if outer:
            spawn(world, _group(world, "NORMAL"), random.choice(outer))
    if day < economy("raid.tower_from") or any(
        raid["enemyRushType"] == KINDS.index("ELITE") and _standing(raid)
        for _, raid in world.main["enemy"]["enemyRush"]
    ):
        return
    towers = [
        key for key in nodes_of(world, NEST)
        if key not in world.run["raid"]["taken"] and not active_raids(world.main, key)
    ]
    if towers and random.random() * 100 < economy("raid.tower_percent"):
        spawn(world, _group(world, "ELITE"), random.choice(towers))


def _created(world):
    store = world.player_data.extra_save.save_obj
    crabs = store.get(_CRABS, 0) >= economy("raid.crab_legs")
    if crabs:
        store[_CRABS] = 0
    notes = {"born": 0, "taken": [], "lost": False, "crabs": crabs, "deer": False}
    world.run.update({"raid": notes, "beaten": dict.fromkeys(LINES, 0)})


def _day_started(world):
    main = world.main.copy()  # the march of sandbox_1 reads plain rows
    home = home_node(world)
    for uid, raid in main["enemy"]["enemyRush"].items():
        # A raid whose way does not end at the base stays where it is.
        if not _standing(raid) or raid["path"][-1] != home:
            continue
        if len(raid["path"]) == 1:
            _assault(world)
            continue
        march(raid, main, world.detail)
        world.main["enemy"]["enemyRush"][uid] = raid
        if raid["state"]:  # a 营垒 on the way finished it off
            world.run["beaten"][LINES[raid["enemyRushType"]]] += 1
        else:
            unveil(world, [raid["path"][0]])
    _births(world)
    show(world)


def _battle_refused(world, node_id):
    # Official tip: 驻扎地遭遇敌袭是紧急事态，必须优先应战.
    if node_id != home_node(world) and base_attacked(world):
        return "驻扎地遭遇敌袭，必须优先应战。"


def _clear_nest(world, node_id):
    """A taken 关隘 has neither tower nor enemies from then on."""
    stage = world.main["stage"]["node"][node_id]
    level = const_json_loader[_LAYOUTS][stage["id"]]
    # The client takes these counts off the spawns of the level.
    stage["actionKill"] = level["spawns"].copy()
    rows = [row for row in (stage["trap"].copy() if "trap" in stage else []) if row["key"] != _TOWER]
    stage["trap"] = rows + [{"key": _TOWER, "pos": pos, "isDead": 1, "hpRatio": 0} for pos in level["towers"].copy()]


def _battle_started(world, attempt, _response):
    refresh_upgrades(world, attempt["node"])
    if attempt["node"] in world.run["raid"]["taken"]:
        _clear_nest(world, attempt["node"])


def _take_tower(world, node_id, output, outcome):
    """A 关隘 whose towers fell sends no more raids; taking it pays once."""
    towers = [row for row in output.get("entityStatus") or () if row["key"]["entityId"] == _TOWER]
    fallen = all(row["value"].get("isDead") for row in towers) if towers else outcome["won"]
    if not fallen or node_id in world.run["raid"]["taken"]:
        return
    world.run["raid"]["taken"].append(node_id)
    _clear_nest(world, node_id)
    pay = economy("raid.tower_pay")
    outcome["rewards"].extend(gain(world, {PREFIX + key: count for key, count in pay.items()}))


def _pay(world, raid):
    rows = rules()["rushRewardDict"]
    if raid["groupKey"] not in rows:
        return []
    amounts = economy("raid.pay")[KINDS[raid["enemyRushType"]]]
    return gain(world, {
        row["rewardItem"]: amounts.get(kind_of(row["rewardItem"]), 1) for row in rows[raid["groupKey"]].copy()
    })


def _battle_finished(world, attempt, output, outcome):
    node_id = attempt["node"]
    if not attempt["raids"]:
        settled = outcome["won"] or outcome["retreat"]
        if settled and not attempt["visit"] and world.main["map"]["node"][node_id]["type"] == NEST:
            _take_tower(world, node_id, output, outcome)
        return
    raid_map = world.main["enemy"]["enemyRush"]
    reported = {
        uid: rows for uid, rows in (output.get("rushEnemies") or {}).items() if uid in attempt["raids"]
    }
    outcome["counts"], _ = settle_raids(raid_map, attempt["raids"], reported, outcome["won"])
    _keep_leader_health(raid_map, attempt["raids"], output.get("bossStatus") or {})
    if node_id == home_node(world):
        trap = world.detail["gameConst"]["baseTrapId"]
        _record_base_condition(world.main["stage"]["node"][node_id], trap, output.get("entityStatus") or [])
        _check_base(world)
        if world.run["raid"]["lost"]:
            outcome["won"] = False
    attempt["beaten"] = []
    for uid in attempt["raids"]:
        raid = raid_map[uid]
        if not raid["state"]:
            continue
        attempt["beaten"].append(raid["groupKey"])
        world.run["beaten"][LINES[raid["enemyRushType"]]] += 1
        outcome["rewards"].extend(_pay(world, raid))
    show(world)


def _score(world):
    points = economy("raid.score")
    return {line: world.run["beaten"][line] * points[n] for n, line in enumerate(LINES) if world.run["beaten"][line]}


ENTRY = Part(
    id="raids", created=_created, day_started=_day_started, battle_refused=_battle_refused,
    battle_started=_battle_started, battle_finished=_battle_finished, score=_score,
)
