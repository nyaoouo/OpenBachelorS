from collections import Counter, deque
from random import Random

from ....const.filepath import OPENING_BLACKFLOW_LAYOUTS
from ....util.const_json_loader import const_json_loader
from ...run_economy import economy
from ..base import ThemeModule
from .rules import BLACKFLOW_STEPS
from .ending_4 import on_island
from .ending_3 import CEREMONY_SCENE


BLACKFLOW_LAYOUTS = "blackflowLayouts"
_ANY = 99


def _layouts(section, floor):
    return const_json_loader[OPENING_BLACKFLOW_LAYOUTS][section][str(floor)].copy()


def load_portal_layout(layout_id):
    """A side floor layout, the lines from and the neighbours of each cell, and its steps from the start."""
    layouts = const_json_loader[OPENING_BLACKFLOW_LAYOUTS]["portals"].copy()
    layout = next(row for row in layouts if row["id"] == layout_id)
    following, links = {}, {}
    _add_lines(layout["links"], following, links)
    return layout, following, links, _distances(links, tuple(layout["start"]))


def draw_layout(floor, seed, *, zone_id=None):
    """The layout of a floor; on floor VI the zone decides it."""
    layouts = _layouts("floors", floor)
    if floor == 6:
        return layouts[zone_id == "zone_7"]
    return Random(f"{seed}:{floor}:layout").choice(layouts)


def grid_links(nodes):
    """Node id to the sorted ids of its neighbours, reading every line both ways."""
    nodes = nodes.copy()
    ids = {(node["pos"]["x"], node["pos"]["y"]): node_id for node_id, node in nodes.items()}
    links = {node_id: set() for node_id in nodes}
    for node_id, node in nodes.items():
        for pos in node["next"]:
            other = ids[pos["x"], pos["y"]]
            links[node_id].add(other)
            links[other].add(node_id)
    return {node_id: sorted(others) for node_id, others in links.items()}


def zone_start(progress, zone_index):
    """The start cell of a floor; floors built before the layouts began at the origin."""
    records = progress.get(BLACKFLOW_LAYOUTS, {})
    x, y = records[str(zone_index)]["start"] if str(zone_index) in records else (0, 0)
    return {"x": x, "y": y}


def is_island_cell(progress, zone_index, position):
    """Whether a cell belongs to the island of 熄日余径."""
    records = progress.get(BLACKFLOW_LAYOUTS, {})
    if str(zone_index) not in records:
        return on_island(position)
    column = records[str(zone_index)]["island"]
    return column is not None and position["x"] >= column


def _add_lines(rows, following, links, column=0, row=0):
    for x1, y1, x2, y2 in rows:
        source, target = (x1 + column, y1 + row), (x2 + column, y2 + row)
        following.setdefault(source, []).append(target)
        following.setdefault(target, [])
        links.setdefault(source, []).append(target)
        links.setdefault(target, []).append(source)


def _distances(links, start, stop=()):
    distances, queue = {start: 0}, deque([start])
    while queue:
        cell = queue.popleft()
        if cell in stop:
            continue
        for other in links[cell]:
            if other not in distances:
                distances[other] = distances[cell] + 1
                queue.append(other)
    return distances


def _in_band(rule, distance):
    if rule is None:
        return True
    _, nearest, farthest, *left_out = rule
    return nearest <= distance <= farthest and distance not in left_out


def _place_wanted(wanted, table, floor_seed, free, distances, placed, contents, near):
    rng = Random(f"{floor_seed}:cells:wanted")
    for row in wanted:
        cells = [cell for cell in free if cell not in placed]
        cells = [cell for cell in cells if cell in near] or cells
        rule = economy("grid.nodes").get(row["kind"], {}).get(table)
        cells = [cell for cell in cells if _in_band(rule, distances[cell])] or cells
        if not cells:
            continue
        cell = rng.choice(cells)
        placed[cell] = row["kind"]
        contents[cell] = {key: value for key, value in row.items() if key != "kind"}


def _place_kinds(table, floor_seed, cells, distances, placed, wanted):
    taken, factor = Counter(row["kind"] for row in wanted), economy("floor.kind_factor")
    for kind, floors in economy("grid.nodes").items():
        if table not in floors:
            continue
        rule = floors[table]
        rng = Random(f"{floor_seed}:cells:{kind}")
        if kind == "door":
            # A pair or none.
            count = 2 * (rng.random() < rule[0] / 2)
        else:
            mean = rule[0] * factor.get(kind, 1)
            count = int(mean) + (rng.random() < mean % 1)
        free = [cell for cell in cells if cell not in placed and _in_band(rule, distances[cell])]
        for cell in rng.sample(free, min(max(count - taken[kind], 0), len(free))):
            placed[cell] = kind


def place_stages(nodes, links, placed, floor_seed, stages, island=None, column=None):
    rng = Random(f"{floor_seed}:stages")
    used = Counter(node["stage"] for node in nodes.values() if "stage" in node)
    for cell, node in nodes.items():
        if placed[cell] not in ("battle", "elite") or "stage" in node:
            continue
        pools = island["stages"] if column is not None and cell[0] >= column else stages
        pool = pools["n" if placed[cell] == "battle" else "e"]
        # Without a route a battle request finds its node by the stage, so two ways from a cell must differ.
        near = {
            nodes[other]["stage"]
            for middle in links[cell] for other in links[middle] if other != cell and "stage" in nodes[other]
        }
        choices = [stage for stage in pool if stage not in near] or pool
        least = min(used[stage] for stage in choices)
        node["stage"] = rng.choice([stage for stage in choices if used[stage] == least])
        used[node["stage"]] += 1


def build_grid_floor(
    floor, seed, *, index, zone_id, node_index, types, kinds, incidents, wanted=(), stages, boss, island=None,
):
    """A floor and its layout record; incidents(count, seed, kinds) returns the entry scenes of the 不期而遇."""
    layout = draw_layout(floor, seed, zone_id=zone_id)
    table = 7 if zone_id == "zone_7" else floor
    floor_seed = f"{seed}:{floor}"
    start = tuple(layout["start"])
    following, links, contents = {}, {}, {}
    _add_lines(layout["links"], following, links)
    main = sorted(following)
    placed = {start: "empty"}
    exits = [tuple(cell) for cell in layout["exits"]]
    placed.update(dict.fromkeys(exits, "shop" if boss is None else "boss"))
    for x, y, kind in layout["fixed"]:
        placed[x, y] = kind
        if kind == "story":
            contents[x, y] = {"realContent": {"scene": CEREMONY_SCENE}}
    if floor < 3:
        for cell in links[start]:
            placed.setdefault(cell, "battle")

    distances = _distances(links, start)
    # Exits cannot be walked past, so no wanted row goes behind one.
    on_foot = _distances(links, start, stop=exits)
    reachable = [cell for cell in main if cell in on_foot]
    near = {cell for cell in reachable if on_foot[cell] <= BLACKFLOW_STEPS.get(floor, _ANY)}
    _place_wanted(wanted, table, floor_seed, reachable, distances, placed, contents, near)
    _place_kinds(table, floor_seed, reachable if floor == 6 else main, distances, placed, wanted)

    column = None
    if island is not None:
        column = max(x for x, _ in main) + 2
        rng = Random(f"{floor_seed}:sunset")
        template = rng.choice(_layouts("islands", floor))
        row = rng.randrange(3)
        _add_lines(template["links"], following, links, column, row)
        fate = (template["fate"][0] + column, template["fate"][1] + row)
        placed[fate] = "story"
        contents[fate] = {"realContent": {"scene": island["scene"]}}
        others = sorted(cell for cell in following if cell[0] >= column and cell != fate)
        kinds_there = economy("grid.island_nodes")[floor]
        placed.update(zip(rng.sample(others, len(kinds_there)), kinds_there))
        if island["incident"]:
            cell = next(cell for cell in others if placed.get(cell) == "incident")
            contents[cell] = {"realContent": {"scene": island["incident"]}}

    cells = sorted(following)
    for cell in cells:
        if cell not in placed or (cell not in exits and placed[cell] not in kinds):
            placed[cell] = "empty"
            contents.pop(cell, None)
    plain = [cell for cell in cells if placed[cell] == "incident" and "realContent" not in contents.get(cell, {})]
    scenes = incidents(len(plain), f"{floor_seed}:incidents", set(placed.values()))
    for cell, scene in zip(plain, scenes):
        contents.setdefault(cell, {})["realContent"] = {"scene": scene}
    # A drawer out of families leaves the rest of the cells empty.
    placed.update(dict.fromkeys(plain[len(scenes):], "empty"))

    nodes = {}
    for cell in cells:
        x, y = cell
        node = {
            "index": node_index(x, y), "pos": {"x": x, "y": y},
            "next": [{"x": a, "y": b} for a, b in following[cell]], "type": types[placed[cell]],
            **contents.get(cell, {}),
        }
        if cell in exits:
            if boss is not None:
                node["stage"] = boss
            if boss is None or floor == 3:
                node["zone_end"] = True
        nodes[cell] = node
    place_stages(nodes, links, placed, floor_seed, stages, island, column)

    zone = {"id": zone_id, "index": index, "nodes": {node["index"]: node for node in nodes.values()}, "variation": []}
    return zone, {"layout": layout["id"], "start": list(start), "island": column}


ENTRY = ThemeModule(id="GRID_ZONE")
