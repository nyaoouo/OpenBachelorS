from . import run_random as random
from .const_json_loader import const_json_loader


_LAYOUTS = "data/opening_reclamation_v2_layouts.json"
# Refresh rules of the level files.
BATTLE, DAY, WEEK, SEASON = "A", "D", "W", "S"
_BREAKABLE = (
    "trap_414_vegetation", "trap_416_gtreasure", "trap_422_streasure", "trap_481_gtreasureb", "trap_441_xbmgbird",
)
# A block with random groups: without a layout there, the run comes from an older version.
_SAMPLE_NODE = "n35C1"
_FULL_HP = 10000


def _level(stage):
    levels = const_json_loader[_LAYOUTS]
    return levels[stage["id"]].copy() if stage["id"] in levels else None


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


def fill_layouts(dungeon):
    stages = dungeon["stage"]["node"]
    for node_id in stages.copy():
        roll_layout(stages[node_id])


def refresh_layouts(theme):
    """Give runs of older versions their layouts."""
    stages = theme["main"]["stage"]["node"]
    if _SAMPLE_NODE in stages and not _rows(stages[_SAMPLE_NODE], "action"):
        fill_layouts(theme["main"])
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
