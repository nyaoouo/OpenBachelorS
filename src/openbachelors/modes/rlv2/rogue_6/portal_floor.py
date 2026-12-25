"""未萌生的摇篮: the shapes of the side floor behind 误入奇境 and what stands on their cells."""
from random import Random

from .duel import duel_scene
from .grid_zone import load_portal_layout, place_stages
from .rules import PORTAL_ZONE_BASE
from ....util.run_random import weighted_sample


PORTAL_SCENE = "scene_ro6_portal"
# Shape: layout, entrance floors in the order of the zone ids, cells as (kind, count or all, nearest, farthest);
# a cell without a row is drawn.
_SHAPES = {
    1: ("treehole-01", (3,), (("elite", None, 3, 3), ("battle", None, 1, 2))),
    2: ("treehole-02", (4, 5), (("elite", 2, 3, 3), ("battle", None, 1, 3))),
    3: ("treehole-04", (3, 4), (
        ("wish", None, 4, 4), ("elite", None, 3, 3), ("battle", None, 2, 2), ("empty", None, 1, 1),
    )),
    4: ("treehole-03", (5,), (("incident", 2, 1, 2), ("battle", 3, 1, 2), ("elite", None, 1, 2))),
    5: ("treehole-05", (3, 4, 5), ()),
    6: ("treehole-06", (3, 4, 5), (
        ("shop", None, 8, 8), ("incident", 2, 1, 3), ("wish", 4, 1, 7), ("empty", None, 1, 7),
    )),
    7: ("treehole-07", (4, 5), (("shop", None, 6, 6), ("elite", 3, 2, 4), ("battle", None, 1, 5))),
    8: ("treehole-08", (4, 5), (("employ", None, 3, 3), ("duel", None, 1, 5))),
    9: ("treehole-09", (3,), (("wish", 1, 1, 1), ("sacrifice", None, 1, 3))),
}
# The shapes of the red mist share its four 乌托邦; every other shape has the one of its own number.
_RED_SHAPES = (1, 2, 3, 4)
_DRAWN_KINDS = {"battle": 5, "elite": 3, "shop": 1, "incident": 3, "wish": 2}
# observed counts, lubiao.wiki, not official weights: (搏杀, 共斗) of shape 8 by entrance floor.
_DUEL_WEIGHTS = {4: (710, 257), 5: (335, 1070)}
# The shape with a 据点, which only a run with “居民” gets.
_RESIDENT_SHAPE = 6
# The ids of this shape name no entrance floor.
_UNMARKED_SHAPE = 9


def portal_scene(floor, seed, *, residents):
    """The entry scene of the shape drawn for a floor; residents = the run has “居民”."""
    shape = Random(f"{seed}:{floor}:portal").choice([
        number for number, (_, floors, _) in _SHAPES.items()
        if floor in floors and (residents or number != _RESIDENT_SHAPE)
    ])
    mark = "" if shape == _UNMARKED_SHAPE else "abc"[_SHAPES[shape][1].index(floor)]
    return f"{PORTAL_SCENE}{shape}{mark}_enter"


def _zone_id(shape, floor):
    mark = "" if shape == _UNMARKED_SHAPE else f"_{_SHAPES[shape][1].index(floor) + 1}"
    return f"zone_portal_normal_{shape}{mark}"


def _variation(shape, seed):
    number = Random(f"{seed}:variation").choice(_RED_SHAPES) if shape in _RED_SHAPES else shape
    return f"variation_{number}"


def draw_portal_kinds(cells, seed):
    rng = Random(f"{seed}:kinds")
    return {cell: weighted_sample(rng, _DRAWN_KINDS)[0] for cell in cells}


def draw_portal_scenes(placed, seed, incidents):
    """The entry scene of each cell placed as 不期而遇."""
    plain = sorted(cell for cell, kind in placed.items() if kind == "incident")
    scenes = dict(zip(plain, incidents(len(plain), f"{seed}:incidents")))
    # A drawer out of events leaves the rest of the cells empty.
    placed.update(dict.fromkeys(plain[len(scenes):], "empty"))
    return scenes


def build_portal_zone(shape, floor, seed, *, node_index, types, stages, incidents):
    """The side floor of a shape and its layout record; incidents(count, seed) returns the entry scenes."""
    layout_id, _, rows = _SHAPES[shape]
    layout, following, links, distances = load_portal_layout(layout_id)
    floor_seed = f"{seed}:{floor}:portal"
    start = tuple(layout["start"])
    placed = {start: "empty", **{(x, y): kind for x, y, kind in layout.get("fixed", ())}}
    rng = Random(f"{floor_seed}:cells")
    for kind, count, nearest, farthest in rows:
        free = sorted(cell for cell in following if cell not in placed and nearest <= distances[cell] <= farthest)
        placed.update(dict.fromkeys(free if count is None else rng.sample(free, count), kind))
    placed.update(draw_portal_kinds(sorted(cell for cell in following if cell not in placed), floor_seed))
    scenes = draw_portal_scenes(placed, floor_seed, incidents)
    scenes.update({
        cell: duel_scene(floor, f"{floor_seed}:{node_index(*cell)}:duel", _DUEL_WEIGHTS)
        for cell, kind in placed.items() if kind == "duel"
    })

    nodes = {}
    for x, y in sorted(following):
        nodes[x, y] = {
            "index": node_index(x, y), "pos": {"x": x, "y": y},
            "next": [{"x": a, "y": b} for a, b in following[x, y]], "type": types[placed[x, y]],
            **({"realContent": {"scene": scenes[x, y]}} if (x, y) in scenes else {}),
        }
    place_stages(nodes, links, placed, floor_seed, stages)

    zone = {
        "id": _zone_id(shape, floor), "index": PORTAL_ZONE_BASE + floor,
        "nodes": {node["index"]: node for node in nodes.values()}, "variation": [_variation(shape, floor_seed)],
    }
    return zone, {"layout": layout_id, "start": list(start), "island": None}
