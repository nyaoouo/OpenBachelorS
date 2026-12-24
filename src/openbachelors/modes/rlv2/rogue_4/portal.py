import re
from random import Random

from ..game import RUN_PROGRESS
from ..incident import place_second_column
from ..map import available_stages
from ..nodes import NODE_KINDS, node_scene, normal_run, register_node_content, talent_unlocked
from .ending_3 import IDEA


THEME = "rogue_4"
TALENT = "rogue_4_outbuff_7"
FLOORS = (3, 4, 5)
LEAVE = "choice_leave"
PORTAL_RECORDS = "portalRecords"
PORTAL_PLACED = "portalPlaced"
PORTAL_TRIP = "portalTrip"
ZONE_BASE = 2000
ACCEPT_COST = 2
DECLINE_REWARD = 1
SCENE = re.compile(r"scene_ro4_nportal(\d)_(enter|\d)")


def portal_zone_index(floor):
    return ZONE_BASE + floor


def enter_scene_of(floor):
    return f"scene_ro4_nportal{floor}_enter"


def choice_of(floor, number):
    return f"choice_ro4_nportal{floor}_{number}"


def parse_scene(scene_id):
    match = SCENE.fullmatch(scene_id)
    return (int(match[1]), match[2]) if match else (None, None)


def teleport_choice(scene_id):
    """The choice that leaves for the portal zone, shown only after the ideas were paid."""
    floor, part = parse_scene(scene_id)
    return choice_of(floor, 3) if part == "1" else None


def scene_choices(scene_id):
    floor, part = parse_scene(scene_id)
    return {
        "enter": (choice_of(floor, 1), choice_of(floor, 2)) if floor else (),
        "1": (choice_of(floor, 3),) if floor else (),
        "2": (choice_of(floor, 4),) if floor else (),
        "3": (LEAVE,),
    }.get(part, ())


class PortalNodes:
    """PORTAL content: at most one 思维边界 per run, a paid door into a side floor or a free idea."""

    kind = "PORTAL"
    bucket = PORTAL_RECORDS

    def content(self, route):
        return route.theme_id == THEME and normal_run(route)

    def owns(self, route, scene_id):
        return self.content(route) and parse_scene(scene_id)[0] is not None

    def enter_scene(self, route, rng):
        if not self.content(route):
            return None
        floor = route.logical_floor(route.player_data["rlv2"]["current"]["player"]["cursor"]["zone"])
        return enter_scene_of(floor) if floor in FLOORS and talent_unlocked(route, TALENT) else None

    def place(self, route, zone, floor):
        progress = route.player_data.extra_save.save_obj[RUN_PROGRESS]
        if (
            not self.content(route) or PORTAL_PLACED in progress or floor not in FLOORS
            or zone["id"] != f"zone_{floor}" or not talent_unlocked(route, TALENT)
            or floor < Random(f"{route.procedural_seed()}:portal-floor").choice(FLOORS)
        ):
            return []
        node = place_second_column(zone, route.get_node_idx, NODE_KINDS["PORTAL"], enter_scene_of(floor))
        if node is None:
            return []
        progress[PORTAL_PLACED] = True
        return [node["index"]]

    def scene(self, route, scene_id, record):
        floor, _ = parse_scene(scene_id)
        return node_scene(
            THEME, scene_id, scene_choices(scene_id),
            {choice_of(floor, 4): [(IDEA, DECLINE_REWARD)]}, {choice_of(floor, 1): [(IDEA, ACCEPT_COST)]},
        )

    def rewards(self, route, scene_id, choice_id, record):
        return [(IDEA, DECLINE_REWARD)] if choice_id == choice_of(parse_scene(scene_id)[0], 4) else []

    def costs(self, route, scene_id, choice_id, record):
        return [(IDEA, ACCEPT_COST)] if choice_id == choice_of(parse_scene(scene_id)[0], 1) else []

    def chosen(self, route, record, scene_id, choice_id):
        return None


PORTAL_NODES = PortalNodes()
register_node_content("PORTAL", PORTAL_NODES)


def build_portal_zone(floor, seed, node_index, types, battles):
    """A lane of three cells: the entrance shop, a normal fight and an elite fight of the parent floor."""
    rng = Random(f"{seed}:portal-zone:{floor}")
    layout = (
        ("shop", None),
        ("battle", rng.choice(available_stages(battles, floor, "n"))),
        ("elite", rng.choice(available_stages(battles, floor, "e"))),
    )
    nodes = {}
    for x, (kind, stage) in enumerate(layout):
        key = node_index(x, 0)
        nodes[key] = {
            "index": key, "pos": {"x": x, "y": 0}, "type": types[kind],
            "next": [{"x": x + 1, "y": 0}] if x < len(layout) - 1 else [],
        }
        if stage is not None:
            nodes[key]["stage"] = stage
    return {"id": f"zone_portal_normal_{floor}", "index": portal_zone_index(floor), "variation": [], "nodes": nodes}
