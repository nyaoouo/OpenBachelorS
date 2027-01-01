from collections import Counter

from ....util import run_random as random
from ....util.const_json_loader import const_json_loader


# One file per topic of this template; their level ids differ.
_LAYOUTS = ("data/opening_reclamation_v2_layouts.json", "data/act1sandbox_layouts.json")
# Refresh rules of the level files.
BATTLE, DAY, WEEK, SEASON = "A", "D", "W", "S"
_BREAKABLE = (
    "trap_414_vegetation", "trap_416_gtreasure", "trap_422_streasure", "trap_481_gtreasureb", "trap_441_xbmgbird",
)
# A block with random groups: without a layout there, the run comes from an older version.
_SAMPLE_NODE = "n35C1"
_FULL_HP = 10000
# The levels of these leaders carry their health from battle to battle.
_LEADERS = (
    "enemy_2003_rockman", "enemy_2008_flking", "enemy_1535_wlfmster",
    "enemy_7022_gatgod", "enemy_7024_clking", "enemy_7026_xbele", "enemy_7027_xbbtl", "enemy_7028_xbscp",
    "enemy_2005_axetro", "enemy_7009_mtmoun", "enemy_7010_bldrgn", "enemy_7011_paki", "enemy_1257_lydrty",
    "enemy_1511_mdrock", "enemy_1509_mousek", "enemy_1513_dekght", "enemy_1513_dekght_2",
)


def _level(stage):
    for path in _LAYOUTS:
        if stage["id"] in const_json_loader[path]:
            return const_json_loader[path][stage["id"]].copy()
    return None


def _rows(stage, key):
    return stage[key].copy() if key in stage and stage[key] else []


def _store(stage, key, rows):
    if rows != _rows(stage, key):
        stage[key] = rows


def _active(level, action):
    """Test whether an entry of the level takes part in the chosen layout."""
    packs = {
        (wave, fragment, pack) for wave, fragment, _, members in level["groups"]
        for index, _, pack in members if pack and [wave, fragment, index] in action
    }

    def test(source):
        if source is None:
            return True
        spot, pack, always = source
        return always or spot in action or (spot[0], spot[1], pack) in packs

    return test


def _refresh_prey(stage, level):
    """Rewrite the animal counts that the map shows."""
    active = _active(level, _rows(stage, "action"))
    killed = {tuple(row[:3]): row[3] for row in _rows(stage, "actionKill")}
    counts = {}
    for key, count, _, source in level["prey"]:
        if active(source):
            left, total = counts.get(key, (0, 0))
            counts[key] = (left + count - killed.get(tuple(source[0]), 0), total + count)
    _store(stage, "hunt", [{"key": key, "count": list(count)} for key, count in counts.items()])


def _place_leaders(stage, level, rules=()):
    """Give each leader of the layout a row: the client takes a block without one for beaten."""
    if "leaders" not in level:
        return
    # A leader that is due again leaves its old row, beaten or not, and stands where the new layout puts it.
    due = {key for key, _, rule, _ in level["leaders"] if rule in rules}
    rows = [row for row in _rows(stage, "cave") if row["key"] not in due]
    present = {row["key"] for row in rows}
    active = _active(level, _rows(stage, "action"))
    rows += [
        {"key": key, "pos": list(pos), "isDead": 0, "hpRatio": _FULL_HP, "extraParam": 0}
        for key, pos, _, source in level["leaders"] if key not in present and active(source)
    ]
    _store(stage, "cave", rows)


def roll_layout(stage, rules=()):
    """Choose a member for every random group that is due or has none yet."""
    level = _level(stage)
    if level is None:
        return
    current = _rows(stage, "action")
    action = []
    for wave, fragment, rule, members in level["groups"]:
        spots = [[wave, fragment, index] for index, _, _ in members]
        kept = next((spot for spot in spots if spot in current), None)
        if kept is None or rule in rules:
            weights = [weight for _, weight, _ in members]
            kept, = random.choices(spots, weights if sum(weights) else None)
        action.append(kept)
    if action != current:
        stage["action"] = action
        _refresh_prey(stage, level)
    _place_leaders(stage, level, rules)


def fill_layouts(dungeon):
    stages = dungeon["stage"]["node"]
    for node_id in stages.copy():
        roll_layout(stages[node_id])


def refresh_layouts(theme):
    """Give runs of older versions their layouts."""
    stages = theme["main"]["stage"]["node"]
    if _SAMPLE_NODE in stages and not _rows(stages[_SAMPLE_NODE], "action"):
        fill_layouts(theme["main"])
    for node_id in stages.copy():
        # Runs of older versions have no row for a leader that was never fought.
        if level := _level(stages[node_id]):
            _place_leaders(stages[node_id], level)
    if "rift" in theme and theme["rift"]:
        fill_layouts(theme["rift"])


def renew_blocks(dungeon, rules):
    """Bring back what is due again: resources, shrubs, chests, animals and the layout."""
    stages = dungeon["stage"]["node"]
    for node_id in stages.copy():
        stage = stages[node_id]
        level = _level(stage)
        if level is None:
            continue
        objects = {(key, *pos): rule for key, pos, rule, _ in level["objects"]}
        for name in ("collect", "trap"):
            if rows := _rows(stage, name):
                _store(stage, name, [row for row in rows if objects.get((row["key"], *row["pos"])) not in rules])
        if kills := _rows(stage, "actionKill"):
            due = [source[0] for _, _, rule, source in level["prey"] if rule in rules]
            _store(stage, "actionKill", [row for row in kills if row[:3] not in due])
            _refresh_prey(stage, level)
        roll_layout(stage, rules)


def is_broken(stage, entity):
    """Tell whether this shrub or chest was already gone before the battle."""
    pos = [entity["position"]["row"], entity["position"]["col"]]
    return any(row["key"] == entity["entityId"] and row["pos"] == pos for row in _rows(stage, "trap"))


def record_block(stage, output):
    """Keep what an exploration left of the resources, shrubs, chests and animals."""
    level = _level(stage)
    if level is None:
        return
    active = _active(level, _rows(stage, "action"))
    kinds = {key for key, *_ in level["objects"]}
    reported = {
        (row["key"]["entityId"], row["key"]["position"]["row"], row["key"]["position"]["col"]): row["value"]
        for row in output.get("entityStatus") or () if row["key"]["entityId"] in kinds
    }
    collect, broken = [], []
    for key, pos, rule, source in level["objects"]:
        value = reported.get((key, *pos))
        if rule == BATTLE or not active(source):
            continue
        if key in _BREAKABLE:
            if value and value["isDead"]:
                broken.append({"key": key, "pos": pos, "isDead": 1, "hpRatio": value["hpRatio"]})
        elif value and value.get("count"):
            # An empty tree starts at full health: otherwise the client lets it drop one more unit.
            left = value.get("extraParam") or 0
            empty = value["count"][0] <= left
            collect.append({
                "key": key, "pos": pos, "isDead": value["isDead"],
                "hpRatio": _FULL_HP if empty else max(1, value["hpRatio"]),
                "count": value["count"], "extraParam": left,
            })
    _store(stage, "collect", collect)
    _store(stage, "trap", broken)
    kills = {tuple(row[:3]): row[3] for row in _rows(stage, "actionKill")}
    fallen = {tuple(row[:3]): row[3] for row in output.get("killedEnemies") or ()}
    for _, count, rule, source in level["prey"]:
        spot = tuple(source[0])
        if rule != BATTLE and spot in fallen:
            kills[spot] = min(count, kills.get(spot, 0) + fallen[spot])
    _store(stage, "actionKill", [[*spot, count] for spot, count in kills.items()])
    _refresh_prey(stage, level)


def record_leaders(stage, output, *, settled):
    """Keep what the leaders of a block have left; a fall only counts in a battle that is settled."""
    reported = []
    for row in output.get("entityStatus") or ():
        key, value = row["key"], row["value"]
        health, spot = value.get("hpRatio"), key.get("position")
        if key["entityId"] not in _LEADERS or not spot or type(health) is not int or not 0 <= health <= _FULL_HP:
            continue
        # A leader that got through to the exit is reported as dead with health left.
        fallen = int(bool(value.get("isDead")) and not health)
        if fallen and not settled:
            continue
        reported.append({
            "key": key["entityId"], "pos": [spot["row"], spot["col"]], "isDead": fallen,
            "hpRatio": health if fallen else max(1, health), "extraParam": value.get("extraParam") or 0,
        })
    if reported:
        # The client reads the list of this name back, and draws the map's progress of the block from it.
        names = {row["key"] for row in reported}
        _store(stage, "cave", [row for row in _rows(stage, "cave") if row["key"] not in names] + reported)


def leaders_defeated(stage):
    rows = _rows(stage, "cave")
    if not rows or any(row["isDead"] != 1 or row["hpRatio"] != 0 for row in rows):
        return False
    level = _level(stage)
    if level is None:
        return False
    active = _active(level, _rows(stage, "action"))
    expected = Counter(key for key, _, _, source in level.get("leaders", ()) if active(source))
    # Older saves can omit a leader that has never been fought.
    observed = Counter(key for key, _ in {(row["key"], tuple(row["pos"])) for row in rows})
    return bool(expected) and expected <= observed


def heal_leaders(dungeon):
    """Give the leaders that still stand their full health back, where the block says so."""
    stages = dungeon["stage"]["node"]
    for node_id in stages.copy():
        stage = stages[node_id]
        level = _level(stage)
        if level is None or not level.get("healed"):
            continue
        rows = _rows(stage, "cave")
        _store(stage, "cave", [row if row["isDead"] else {**row, "hpRatio": _FULL_HP, "extraParam": 0} for row in rows])
