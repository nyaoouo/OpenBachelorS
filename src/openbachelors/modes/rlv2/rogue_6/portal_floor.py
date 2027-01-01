"""未萌生的摇篮: the shapes of the side floor behind 误入奇境 and what stands on their cells."""
from random import Random

from ...run_economy import economy
from .duel import duel_scene
from .grid_zone import load_portal_layout, place_stages
from .rules import PORTAL_ZONE_BASE
from ....util.run_random import weighted_sample


PORTAL_SCENE = "scene_ro6_portal"
# The layout of each shape. `portal.shape_floors` holds its entrance floors and `portal.shape_nodes` its cells.
_SHAPES = {
    1: "treehole-01", 2: "treehole-02", 3: "treehole-04", 4: "treehole-03", 5: "treehole-05",
    6: "treehole-06", 7: "treehole-07", 8: "treehole-08", 9: "treehole-09",
}
# The shapes of the red mist share its four 乌托邦; every other shape has the one of its own number.
_RED_SHAPES = (1, 2, 3, 4)
# The shape with a 据点, which only a run with “居民” gets.
_RESIDENT_SHAPE = 6
# The ids of this shape name no entrance floor.
_UNMARKED_SHAPE = 9


def portal_scene(floor, seed, *, residents, walked):
    """The entry scene of the shape drawn for a floor; residents = the run has “居民”, walked = zone ids of the run."""
    floors = economy("portal.shape_floors")
    # A zone id holds the cells of one side floor, so a walked one is not drawn again.
    shape = Random(f"{seed}:{floor}:portal").choice([
        number for number in _SHAPES if floor in floors[number] and _zone_id(number, floor) not in walked
        and (residents or number != _RESIDENT_SHAPE)
    ])
    mark = "" if shape == _UNMARKED_SHAPE else "abc"[floors[shape].index(floor)]
    return f"{PORTAL_SCENE}{shape}{mark}_enter"


def _zone_id(shape, floor):
    mark = "" if shape == _UNMARKED_SHAPE else f"_{economy('portal.shape_floors')[shape].index(floor) + 1}"
    return f"zone_portal_normal_{shape}{mark}"


def _variation(shape, seed):
    number = Random(f"{seed}:variation").choice(_RED_SHAPES) if shape in _RED_SHAPES else shape
    return f"variation_{number}"


def draw_portal_kinds(cells, seed):
    rng = Random(f"{seed}:kinds")
    return {cell: weighted_sample(rng, economy("portal.kind_weights"))[0] for cell in cells}


def draw_portal_scenes(placed, seed, incidents):
    """The entry scene of each cell placed as 不期而遇."""
    plain = sorted(cell for cell, kind in placed.items() if kind == "incident")
    scenes = dict(zip(plain, incidents(len(plain), f"{seed}:incidents")))
    # A drawer out of events leaves the rest of the cells empty.
    placed.update(dict.fromkeys(plain[len(scenes):], "empty"))
    return scenes


def build_portal_zone(shape, floor, seed, *, node_index, types, stages, incidents):
    """The side floor of a shape and its layout record; incidents(count, seed) returns the entry scenes."""
    layout_id = _SHAPES[shape]
    layout, following, links, distances = load_portal_layout(layout_id)
    floor_seed = f"{seed}:{floor}:portal"
    start = tuple(layout["start"])
    placed = {start: "empty", **{(x, y): kind for x, y, kind in layout.get("fixed", ())}}
    rng = Random(f"{floor_seed}:cells")
    for kind, count, nearest, farthest in economy("portal.shape_nodes")[shape]:
        free = sorted(cell for cell in following if cell not in placed and nearest <= distances[cell] <= farthest)
        placed.update(dict.fromkeys(free if count == "all" else rng.sample(free, count), kind))
    placed.update(draw_portal_kinds(sorted(cell for cell in following if cell not in placed), floor_seed))
    scenes = draw_portal_scenes(placed, floor_seed, incidents)
    scenes.update({
        cell: duel_scene(floor, f"{floor_seed}:{node_index(*cell)}:duel", economy("portal.duel_weights"))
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
