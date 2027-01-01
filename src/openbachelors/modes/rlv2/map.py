import random
import re
from itertools import cycle
from math import inf

from ...const.filepath import RLV2_DATA
from ...util.const_json_loader import const_json_loader
from ..run_economy import economy, floor_value
from . import theme_of
from .game import roguelike_boss_ending, roguelike_theme
from .scene import INCIDENT


GRID_EMPTY = 268435456
EXTRA_SCENE_ROW = 3


def stage_choices(theme):
    rollable = theme_of(theme).stage_rollable
    floors = const_json_loader[RLV2_DATA]["stage_floor"]
    battles, middle, endings = {}, [], {}
    stages = roguelike_theme(theme)["stages"]
    for stage_id, stage in stages:
        if rollable is not None and not rollable(stage_id, stage, stages):
            continue
        if re.fullmatch(r"ro\d*_b_\d+", stage_id) and stage["isBoss"]:
            ending = roguelike_boss_ending(theme, stage_id, None)
            if ending is not None:
                endings[stage_id] = floors[stage_id] if stage_id in floors else 5
            elif stage_id not in floors or floors[stage_id] == 3:
                middle.append(stage_id)
        if match := re.fullmatch(r"ro\d*_([ne])_(\d+)_\d+", stage_id):
            kind, floor = match.groups()
            battles.setdefault((int(floor), kind), []).append(stage_id)
    return battles, middle, endings


def draw_middle_forms(theme, zone, rng):
    """Give the leader of floor III its second form by chance, in all its cells."""
    _, middle, _ = stage_choices(theme)
    stages, chance = roguelike_theme(theme)["stages"], economy("floor.middle_form_chance")
    forms = {stage: f"{stage}_b" for stage in middle if f"{stage}_b" in stages and rng.random() < chance}
    for node in zone["nodes"].values():
        if "stage" in node and node["stage"] in forms:
            node["stage"] = forms[node["stage"]]


def available_stages(battles, floor, kind):
    return next(battles[level, kind] for level in range(floor, 0, -1) if (level, kind) in battles)


def link_columns(sources, targets, rng):
    """Link two columns in proportion, so every cell has a way in and out; equal columns of several may be crossed."""
    if len(sources) == len(targets) > 1 and rng.getrandbits(1):
        targets = targets[::-1]
    for number, source in enumerate(sources):
        reached = targets[number * len(targets) // len(sources):-(-(number + 1) * len(targets) // len(sources))]
        source["next"] = [target["pos"] for target in reached]


def link_branches(sources, targets, rng):
    """Link two columns with the most lines that do not cross, spread evenly; every cell has a way in and out."""
    source, target = 0, 0
    sources[0]["next"] = [targets[0]["pos"]]
    while source < len(sources) - 1 or target < len(targets) - 1:
        lead = target * (len(sources) - 1) - source * (len(targets) - 1)
        if source == len(sources) - 1 or target < len(targets) - 1 and (lead < 0 or lead == 0 and rng.getrandbits(1)):
            target += 1
            sources[source]["next"].append(targets[target]["pos"])
        else:
            source += 1
            sources[source]["next"] = [targets[target]["pos"]]


def draw_kinds(count, weights, room, rng):
    """Kinds of the cells of a column; a kind without room for one more cell on this floor gives way to another."""
    kinds = []
    for _ in range(count):
        left = {kind: weight for kind, weight in weights.items() if weight > 0 and room.get(kind, 0) > 0}
        kind = rng.choices(list(left), list(left.values()))[0] if left else "battle"
        room[kind] -= 1
        kinds.append(kind)
    return kinds


def random_columns(floor):
    """Numbers of the columns whose kinds are drawn, on a floor of `floor.length`."""
    return range(1, economy("floor.length")[floor - 1] - 1 - len(floor_value(economy("floor.before_end"), floor)))


def column_weights(floor):
    """Weights of the kinds of each random column of a floor of `floor.length`."""
    return [floor_value(economy("floor.kind_weights"), floor)] * len(random_columns(floor))


def draw_columns(floor, column_weights, room, rng, cells_weights=None):
    """Kinds of all columns before the end of a floor of drawn kinds; column_weights: those of its random ones."""
    factor = economy("floor.kind_factor")
    sizes = cells_weights or floor_value(economy("floor.cells_weights"), floor)
    fixed = [
        [draw_kinds(1, {kind: 1}, room, rng)[0] for kind in kinds]
        for kinds in floor_value(economy("floor.before_end"), floor)
    ]
    first = floor_value(economy("floor.first_cells"), floor)
    columns = [draw_kinds(first, floor_value(economy("floor.first_weights"), floor), room, rng)]
    for weights in column_weights:
        count = rng.choices(list(sizes), list(sizes.values()))[0]
        weights = {kind: weight * factor.get(kind, 1) for kind, weight in weights.items()}
        columns.append(draw_kinds(count, weights, room, rng))
    return [*columns, *fixed]


def draw_ends(floor, room):
    """Kinds of the end cells of a floor of drawn kinds; those which come once a run are taken from the room."""
    ends = []
    for kind in floor_value(economy("floor.end"), floor):
        if kind == "incident":
            kind = kind if room.get(kind, 0) > 0 else "shop"
            room[kind] -= 1
        ends.append(kind)
    return ends


def add_columns(columns, rng, stages, add, *, branching=False):
    """Add and link the columns before the end column; the order of its draws decides the floor."""
    lane = rng.choice((1, 2))
    used, built = set(), []
    for x, kinds in enumerate(columns, 0 if branching else 1):
        drawn = {}
        for kind in ("battle", "elite"):
            if count := kinds.count(kind):
                # A stage comes again on a floor only when no other is left.
                pool = [stage for stage in stages[kind] if stage not in used] or stages[kind]
                picks = rng.sample(pool, min(count, len(pool)))
                used.update(picks)
                drawn[kind] = cycle(picks)
        rows = (0, lane) if len(kinds) == 2 and not branching else range(len(kinds))
        column = [add(x, y, kind, stage=next(drawn[kind]) if kind in drawn else None) for y, kind in zip(rows, kinds)]
        if built:
            (link_branches if branching else link_columns)(built[-1], column, rng)
        built.append(column)
    return built


def replace_columns(zone, kinds, end, rng, stages, node_index, node_types):
    """Lay columns of these kinds in place of the cells before column `end`; it follows them with all behind it."""
    shift = len(kinds) - end
    nodes = {}

    def put(x, y, node):
        key = node_index(x, y)
        nodes[key] = {**node, "index": key, "pos": {"x": x, "y": y}}
        return nodes[key]

    def add(x, y, kind, *, stage=None):
        return put(x, y, {"next": [], "type": node_types[kind], **({} if stage is None else {"stage": stage})})

    columns = add_columns(kinds, rng, stages, add, branching=True)
    for node in zone["nodes"].values():
        if node["pos"]["x"] >= end:
            lines = [{**line, "x": line["x"] + shift} for line in node["next"]]
            put(node["pos"]["x"] + shift, node["pos"]["y"], {**node, "next": lines})
    last = sorted((node for node in nodes.values() if node["pos"]["x"] == len(kinds)), key=lambda node: node["pos"]["y"])
    if columns:
        link_branches(columns[-1], last, rng)
    zone["nodes"] = nodes


def build_map_floor(
    theme, index, floor, seed, node_index, types, *, finale=None, alternative_finales=(), extra_scene=None, route=None,
    hosted=None, random_weights=column_weights, cells_weights=None,
):
    """A new floor; with `hosted`, {kind: (node type, cells it can fill)}, its kinds are drawn and it has no entry.

    random_weights: (floor) -> the weights of the kinds of each random column.
    cells_weights: the weights of the cells of a random column, in place of `floor.cells_weights`.
    """
    battles, middle, endings = stage_choices(theme)
    drawn = hosted is not None
    rng = random.Random(f"{seed}:drawn-floor:{floor}" if drawn else f"{seed}:{floor}")
    nodes = {}
    node_types = {**types, "incident": INCIDENT}
    if drawn:
        node_types.update((kind, number) for kind, (number, _) in hosted.items())

    def add(x, y, kind, *, stage=None, end=False):
        key = node_index(x, y)
        entry = {"index": key, "pos": {"x": x, "y": y}, "next": [], "type": node_types[kind]}
        if stage is not None:
            entry["stage"] = stage
        if end:
            entry["zone_end"] = True
        nodes[key] = entry
        return entry

    stages = {"battle": available_stages(battles, floor, "n"), "elite": available_stages(battles, floor, "e")}
    ends = []
    if drawn:
        room = {**dict.fromkeys(types, inf), **{kind: cells for kind, (_, cells) in hosted.items()}}
        ends = draw_ends(floor, room)
        kinds = draw_columns(floor, random_weights(floor), room, rng, cells_weights)
        if route is not None and route.get("extra_scene"):
            kinds[-1] = kinds[-1][:EXTRA_SCENE_ROW]
        columns = add_columns(kinds, rng, stages, add, branching=True)
    else:
        entry = add(0, 0, "shop")
        columns = add_columns(floor_value(economy("floor.columns"), floor), rng, stages, add)
        entry["next"] = [node["pos"] for node in columns[0]]
        columns.insert(0, [entry])

    end_column = len(columns)
    ends = [kind if kind in node_types else "shop" for kind in ends] or ["shop"]
    used, end_stages = {node.get("stage") for node in nodes.values()}, {}
    for kind, pool in (*stages.items(), ("boss", middle)):
        if kind in ends:
            pool = [stage for stage in pool if stage not in used] or pool
            end_stages[kind] = cycle(rng.sample(pool, len(pool)))
    last = []

    def add_behind(scene_node):
        """The cell behind a scene in the end column: the battle which stands beside the scene, else an exit."""
        x, y, target = end_column + 1, scene_node["pos"]["y"], last[0]
        if "stage" in target:
            kind = next(kind for kind, number in types.items() if number == target["type"])
            return add(x, y, kind, stage=target["stage"], end="zone_end" in target)
        return add(x, y, "shop" if ends[0] == "incident" else ends[0], end=True)

    if floor == 3 and middle and not floor_value(economy("floor.end"), floor):
        boss = add(end_column, 0, "boss", stage=rng.choice(middle), end=drawn)
        if not drawn:
            boss["next"] = [add(end_column + 1, 0, "shop", end=True)["pos"]]
        last.append(boss)
    else:
        route_stages = route["stages"] if route is not None else None
        final_stages = (
            route_stages if route_stages is not None
            else [stage for stage, target in endings.items() if target == floor]
        )
        if route is None and finale is not None:
            final_stages = [
                stage for stage in final_stages
                if stage == finale or stage not in alternative_finales
            ]
        if route_stages is None:
            # Without a route the default ending of the floor is the only way on.
            final_stages = final_stages[:1]
        last.extend(add(end_column, y, "boss", stage=stage) for y, stage in enumerate(final_stages))
        if route is not None and route["extra_floor"]:
            for boss in last:
                if drawn:
                    boss["zone_end"] = True
                    continue
                exit_node = add(end_column + 1, boss["pos"]["y"], "shop", end=True)
                boss["next"] = [exit_node["pos"]]
        elif not final_stages:
            for kind in ends:
                stage = next(end_stages[kind]) if kind in end_stages else None
                last.append(add(end_column, len(last), kind, stage=stage, end=True))
        if route is None and extra_scene is not None:
            incident = add(end_column, len(last), "incident")
            incident["realContent"] = {"scene": extra_scene}
            incident["next"] = [add_behind(incident)["pos"]]
            last.append(incident)

    scenes = (route["scene"],) if route is not None else ()
    for scene in filter(None, scenes):
        incident = add(end_column, len(last), "incident")
        incident["realContent"] = {"scene": scene}
        following = add_behind(incident)
        if last[0]["next"]:
            exit_node = add(end_column + 2, incident["pos"]["y"], "shop", end=True)
            following["next"] = [exit_node["pos"]]
        incident["next"] = [following["pos"]]
        last.append(incident)

    side = None
    if route is not None and route.get("extra_scene"):
        side = add(end_column - 1, EXTRA_SCENE_ROW, "incident")
        side["realContent"] = {"scene": route["extra_scene"]}
        side["next"] = [last[0]["pos"], last[-1]["pos"]]

    if drawn:
        link_branches(columns[-1], last, rng)
    else:
        for node in columns[-1]:
            node["next"] = [target["pos"] for target in last]
    if side is not None:
        for source in columns[-2]:
            source["next"] = [*source["next"], side["pos"]]
    return {"id": f"zone_{floor}", "index": index, "nodes": nodes, "variation": []}


def grid_floor_states(node_ids, start=None):
    """Grid states of a new floor; the start cell of a layout counts as finished."""
    return {"nodes": {
        node_id: {"content": {}, "state": 2 if node_id == start else 0, "show": True} for node_id in node_ids
    }}
