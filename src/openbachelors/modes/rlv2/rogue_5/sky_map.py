"""rogue_5 岁的界园志异, module SKY: how a zone of 岁兽残识 is drawn."""
from random import Random

from .sky_nodes import SKY_NODES


# States of a node of module.sky.
LOCK, UNLOCK, FINISH, CLOSE = range(4)

# Sources: [P] PRTS 岁的界园志异 458419, [S] player model (lubiao.wiki garden.js), [B] rogue_5 buff rows of
# data/rlv2_data.json, [LOCAL] our value. The row order of the counts is part of the draw.
ZONE_INDEXES = {"zone_sky_1": 2001, "zone_sky_2": 2002}  # zone of the map, any free number [LOCAL]
ORIGINS = {"zone_sky_1": (3, 2), "zone_sky_2": (0, 2)}  # [P]
CENTRE_COLUMNS = {"zone_sky_1": range(1, 6), "zone_sky_2": range(5)}  # the 5 x 5 which is always full [P]
ROWS = range(5)  # [P]
MAP_PADS = {"zone_sky_1": 0, "zone_sky_2": 1}  # mapExPad on each side, of the 7 columns the client draws [LOCAL]
# 是非境: kind, fewest and most among the 24 centre cells besides the origin [S, limits P]
COUNTS = (
    ("BATTLE", 5, 9), ("INCIDENT", 4, 6), ("TRIAL_GATE", 3, 6), ("TREASURE", 1, 4), ("SHOP", 2, 4),
    ("ENTERTAINMENT", 1, 3), ("SACRIFICE", 1, 1), ("MARKET", 1, 1), ("INCIDENT_BOSS_ONLY", 1, 1),
)
FILL_KINDS = ("BATTLE", "INCIDENT", "TRIAL_GATE", "SHOP")  # raised while the drawn counts are short [S]
MORE_BATTLES_GRADE = 9  # from this 难度 on at least one more BATTLE [B delta_battle_nodes_surround_ftt]
HARD_BATTLES = (1, 2)  # how many of the BATTLE count are the special BATTLE_HARD [P]
BOSS_INCIDENTS = 1  # how many of the INCIDENT count are INCIDENT_BOSS [P]
NEAR_ORIGIN = ("INCIDENT", "TREASURE", "SHOP")  # the only kinds beside its origin [B origin_adjacent_no_battle, P]
# 今昔境: kind and count [P]
PAST_COUNTS = (("TRIAL_GATE", 12), ("BATTLE", 7), ("MARKET", 1), ("INCIDENT", 2), ("SACRIFICE", 1), ("SHOP", 1))
PAST_ALL_GATES_CHANCE = 0.1098  # of three TRIAL_GATE and no MARKET beside its origin [S]
CENTRE_LINES = 27  # lines between centre cells [S, for 今昔境 LOCAL]
MORE_LINE_CHANCE = 0.03  # of one line more [S]
LINES_EACH_WAY = 10  # fewest horizontal and fewest vertical centre lines [S]
OUTER_COLUMNS = {0: 1, 6: 5}  # 是非境 only: a column of 拾遗 -> the centre column beside it [P]
OUTER_CHANCE = 0.6  # of each cell of those columns [S]
OUTER_COUNT = (2, 6)  # fewest and most of them [S]
OUTER_LINK_CHANCE = 0.5  # of a line between two of them, one above the other [S]


def _adjacent(a, b):
    return abs(a[0] - b[0]) + abs(a[1] - b[1]) == 1


def _listed(counts):
    return [kind for kind, count in counts for _ in range(count)]


def _sky_kinds(rng, grade, near_cells, cells, without):
    """是非境: the kinds beside the origin and those of the other centre cells."""
    low = {kind: fewest for kind, fewest, _ in COUNTS if kind not in without}
    high = {kind: most for kind, _, most in COUNTS}
    low["BATTLE"] += grade >= MORE_BATTLES_GRADE
    counts = {kind: rng.randint(low[kind], high[kind]) for kind in low}
    while sum(counts.values()) > cells:
        counts[max((kind for kind in counts if counts[kind] > low[kind]), key=counts.get)] -= 1
    while sum(counts.values()) < cells:
        counts[rng.choice([kind for kind in FILL_KINDS if counts[kind] < high[kind]])] += 1
    hard = rng.randint(*HARD_BATTLES)
    counts["BATTLE"] -= hard
    counts["INCIDENT"] -= BOSS_INCIDENTS
    bag = _listed([*counts.items(), ("BATTLE_HARD", hard), ("INCIDENT_BOSS", BOSS_INCIDENTS)])
    near = rng.sample([index for index, kind in enumerate(bag) if kind in NEAR_ORIGIN], near_cells)
    rest = [kind for index, kind in enumerate(bag) if index not in near]
    rng.shuffle(rest)
    return [bag[index] for index in near], rest


def _past_kinds(rng):
    """今昔境: the kinds beside the origin and those of the other cells."""
    all_gates = rng.random() < PAST_ALL_GATES_CHANCE
    near = ["TRIAL_GATE" if all_gates else "MARKET", "TRIAL_GATE", "TRIAL_GATE"]
    rng.shuffle(near)
    rest = _listed(PAST_COUNTS)
    for kind in near:
        rest.remove(kind)
    rng.shuffle(rest)
    return near, rest


def _centre_lines(rng, cells, origin):
    """Lines of the centre: all of the origin's, a tree over every cell, then more."""
    pairs = [(a, b) for a in cells for b in cells if a < b and _adjacent(a, b)]
    total = CENTRE_LINES + (rng.random() < MORE_LINE_CHANCE)
    while True:
        rng.shuffle(pairs)
        group = {cell: cell for cell in cells}
        lines = []
        for a, b in [*(pair for pair in pairs if origin in pair), *pairs]:
            if group[a] != group[b]:
                joined = group[b]
                group = {cell: group[a] if root == joined else root for cell, root in group.items()}
                lines.append((a, b))
        lines += [pair for pair in pairs if pair not in lines][:total - len(lines)]
        if LINES_EACH_WAY <= sum(a[1] == b[1] for a, b in lines) <= total - LINES_EACH_WAY:
            return lines


def _outer_cells(rng, full):
    """The 拾遗 outside the centre of 是非境 and their lines."""
    spots = [(x, y) for x in OUTER_COLUMNS for y in ROWS]
    picked = [spot for spot in spots if rng.random() < OUTER_CHANCE]
    fewest, most = OUTER_COUNT
    if full:
        picked = spots
    elif len(picked) > most:
        picked = rng.sample(picked, most)
    elif len(picked) < fewest:
        picked += rng.sample([spot for spot in spots if spot not in picked], fewest - len(picked))
    picked.sort()
    lines = [tuple(sorted(((x, y), (OUTER_COLUMNS[x], y)))) for x, y in picked]
    lines += [((x, y), (x, y + 1)) for x, y in picked if (x, y + 1) in picked and rng.random() < OUTER_LINK_CHANCE]
    return picked, lines


def build_sky(zone_id, seed, grade, node_index, shown=(), *, without=(), full=False):
    """A zone as (its map.zones row, its module.sky row, the saved record of each node); grade is the 难度.

    shown: the enter scenes of the run's other zone, whose events do not come again.
    An investigation may leave kinds out of 是非境 or fill its outer columns.
    """
    rng = Random(f"{seed}:yan-sky-map:{zone_id}")
    past = zone_id == "zone_sky_2"
    origin = ORIGINS[zone_id]
    cells = [(x, y) for x in CENTRE_COLUMNS[zone_id] for y in ROWS]
    beside = [cell for cell in cells if _adjacent(cell, origin)]
    others = [cell for cell in cells if cell != origin and cell not in beside]
    near, rest = _past_kinds(rng) if past else _sky_kinds(rng, grade, len(beside), len(cells) - 1, without)
    kinds = {origin: "ORIGIN", **dict(zip(beside, near)), **dict(zip(others, rest))}
    lines = _centre_lines(rng, cells, origin)
    if not past:
        outer, outer_lines = _outer_cells(rng, full)
        kinds.update(dict.fromkeys(outer, "TREASURE"))
        lines += outer_lines

    ids = {cell: node_index(*cell) for cell in sorted(kinds)}
    nodes = {ids[x, y]: {"index": ids[x, y], "pos": {"x": x, "y": y}, "next": [], "type": 0} for x, y in ids}
    for (x, y), (to_x, to_y) in lines:
        nodes[ids[x, y]]["next"].append({"x": to_x, "y": to_y})
    states, records = {}, {}
    taken = {scene.removeprefix("scene_ro5_").removesuffix("_enter") for scene in shown}
    for cell, node_id in ids.items():
        kind = SKY_NODES.get(kinds[cell])
        fields, records[node_id] = kind.drawn(rng, zone_id, grade, taken) if kind.drawn is not None else ({}, {})
        if "stage" in records[node_id]:
            nodes[node_id]["stage"] = records[node_id]["stage"]
        state = FINISH if cell == origin else UNLOCK if cell in beside else LOCK
        states[node_id] = {"state": state, "type": kind.type, "sceneSubType": 0, **fields}
    pad = MAP_PADS[zone_id]
    return (
        {"id": zone_id, "index": ZONE_INDEXES[zone_id], "type": "SP", "variation": [], "nodes": nodes},
        {"id": zone_id, "ap": 0, "mapExPad": {"left": pad, "right": pad}, "nodes": states},
        records,
    )
