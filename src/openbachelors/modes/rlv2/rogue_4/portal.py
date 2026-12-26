"""rogue_4 萨卡兹的无终奇语: 诡谲断章, entered by 思维边界 or by “拱门”与“呼救”."""
import re
from random import Random

from ....mission.missions import copy_mission_state
from ...run_economy import economy
from ..challenge_map import REST
from ..game import RUN_PROGRESS
from ..map import available_stages, stage_choices
from ..nodes import NODE_KINDS, node_scene, normal_run, register_host, register_node_content, talent_unlocked
from ..route import put_scene
from .ending_3 import IDEA
from .rules import spare_cell


THEME = "rogue_4"
TALENT = "rogue_4_outbuff_7"
LEAVE = "choice_leave"
PORTAL_RECORDS = "portalRecords"
PORTAL_PLACED = "portalPlaced"
PORTAL_TRIP = "portalTrip"
ZONE_BASE = 2000
# The zone a protecting relic opens has an index of its own: the floor may have had its 思维边界 already.
REVIVAL_BASE = 2100
REVIVAL_ZONE = "zone_portal_revival_"
# Run progress: the zone id a spent relic leads to, until the page of the lost battle is closed.
REVIVAL = "revivalZone"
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
        return enter_scene_of(floor) if floor in economy("portal.floors") and talent_unlocked(route, TALENT) else None

    def place(self, route, zone, floor):
        progress = route.player_data.extra_save.save_obj[RUN_PROGRESS]
        if (
            not self.content(route) or PORTAL_PLACED in progress or floor not in economy("portal.floors")
            or not route.draws_kinds(floor) or not talent_unlocked(route, TALENT)
            or floor < Random(f"{route.procedural_seed()}:portal-floor").choice(economy("portal.floors"))
        ):
            return []
        rng = Random(f"{route.procedural_seed()}:portal-cell:{floor}")
        battle = route.get_node_type_int(route.theme_id, route.NodeType.BATTLE)
        node = spare_cell(zone["nodes"], route.get_node_idx, floor, rng, kept=(battle,))
        if node is None:
            return []
        put_scene(node, NODE_KINDS["PORTAL"], enter_scene_of(floor))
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


def build_revival_zone(target, floor, seed, node_index, types, battles):
    """PRTS: 安全的角落, 诡意行商, two battles and 温暖余韵 in one lane. Returns the zone and {node id: hosted kind}."""
    rng = Random(f"{seed}:revival-zone:{floor}")
    stages = available_stages(battles, floor, "n")
    # Local: the source does not say whether one of the two is an emergency battle.
    first, second = rng.sample(stages, 2) if len(stages) > 1 else stages * 2
    layout = (
        (REST, {"realContent": {"scene": "scene_ro4_rest1_enter"}}, "REST"), (types["shop"], {}, None),
        (types["battle"], {"stage": first}, None), (types["battle"], {"stage": second}, None),
        (NODE_KINDS["INCIDENT"], {"realContent": {"scene": "scene_ro4_spring_enter"}}, "INCIDENT"),
    )
    nodes, hosts = {}, {}
    for x, (kind, content, host) in enumerate(layout):
        key = node_index(x, 0)
        following = [{"x": x + 1, "y": 0}] if x < len(layout) - 1 else []
        nodes[key] = {"index": key, "pos": {"x": x, "y": 0}, "type": kind, "next": following, **content}
        if host is not None:
            hosts[key] = host
    return {"id": target, "index": REVIVAL_BASE + floor, "variation": [], "nodes": nodes}, hosts


class RevivalMixin:
    """What a rogue_4 run does for “拱门”与“呼救”: after the lost battle a special 诡谲断章, then back to its node."""

    fail_protect_zones = True

    def enter_fail_protect_zone(self, current, zone_id):
        """Only where its hosted scenes open, and only to the zones built here; else the run goes on from its node."""
        if normal_run(self) and zone_id.startswith(REVIVAL_ZONE):
            self.player_data.extra_save.save_obj[RUN_PROGRESS][REVIVAL] = zone_id

    def in_revival_zone(self, current):
        trip = self.current_portal_trip()
        return (
            trip is not None and trip["phase"] == "in" and trip["zone"] >= REVIVAL_BASE
            and current["player"]["cursor"]["zone"] == trip["zone"]
        )

    def node_record_key(self):
        """A hosted node of the side floor has the index of one on the floor itself."""
        current = self.player_data["rlv2"]["current"]
        if self.in_revival_zone(current):
            return f"{current['player']['cursor']['zone']}:{self.get_current_node()['index']}"
        return super().node_record_key()

    def enter_revival_zone(self, current):
        """Closing the page of the battle a relic saved the run from; False for any other page."""
        progress = self.player_data.extra_save.save_obj.get(RUN_PROGRESS, {})
        if (target := progress.pop(REVIVAL, None)) is None:
            return False
        self.record_node_complete()
        cursor = current["player"]["cursor"]
        floor = self.logical_floor(cursor["zone"])
        types = {
            "shop": self.get_node_type_int(self.theme_id, self.NodeType.SHOP),
            "battle": self.get_node_type_int(self.theme_id, self.NodeType.BATTLE),
        }
        battles, _, _ = stage_choices(self.theme_id)
        zone, hosts = build_revival_zone(target, floor, self.procedural_seed(), self.get_node_idx, types, battles)
        for node_id, kind in hosts.items():
            register_host(progress, zone["index"], node_id, kind)
        progress[PORTAL_TRIP] = {
            "floor": floor, "zone": zone["index"], "phase": "in", "parentCursor": copy_mission_state(cursor),
        }
        self.stamp_node_refresh(zone)
        current["map"]["zones"][str(zone["index"])] = zone
        self.grant_secret_rewards(current)
        self.move_angel_cursor(current["player"], {"zone": zone["index"], "position": None})
        return True

    def leave_revival_zone(self, current):
        """Leaving its last cell brings the run back to the node of the lost battle."""
        if not self.in_revival_zone(current) or self.get_current_node()["next"]:
            return False
        progress = self.player_data.extra_save.save_obj[RUN_PROGRESS]
        trip = progress[PORTAL_TRIP]
        self.record_node_complete()
        progress[PORTAL_TRIP] = {**trip, "phase": "returned"}
        self.move_angel_cursor(current["player"], copy_mission_state(trip["parentCursor"]))
        return True
