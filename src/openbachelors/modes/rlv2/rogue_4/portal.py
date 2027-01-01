"""rogue_4 萨卡兹的无终奇语: 诡谲断章, entered by 思维边界, 变幻之城 or a relic which saves the run from a lost battle."""
import re
from random import Random

from ....mission.missions import copy_mission_state
from ...run_economy import economy, floor_value
from ..challenge_map import REST
from ..event_battle import offer_node_battle
from ..game import RUN_PROGRESS, queue_roguelike_settlement, record_roguelike_fact, roguelike_pending
from ..incident import INCIDENT_DRAWN
from ..map import available_stages, stage_choices
from ..nodes import NODE_KINDS, node_scene, node_unlocked, normal_run, register_host, register_node_content
from ..route import put_scene, route_scene
from .ending_3 import IDEA
from .rules import STORY, spare_cell


THEME = "rogue_4"
TALENT = "rogue_4_outbuff_7"
LEAVE = "choice_leave"
PORTAL_RECORDS = "portalRecords"
PORTAL_PLACED = "portalPlaced"
PORTAL_TRIP = "portalTrip"
# Run progress: how often a 诡谲断章 was left behind.
PASSED = "portalZonesPassed"
ZONE_BASE = 2000
# The one 变幻之城 leads to. PRTS: a floor IV without side routes of its own; behind it comes floor V.
TRAVEL_BASE = 2050
TRAVEL_ZONE = "zone_portal_travel_1"
TRAVEL_SCENE, TRAVEL_PAID, TRAVEL_CHOICE = "scene_ro4_normal8_1", "choice_ro4_normal8_1", "choice_ro4_normal8_3"
# The zone a protecting relic opens has an index of its own: the floor may have had its 思维边界 already.
REVIVAL_BASE = 2100
# PRTS: the lanes of a 诡谲断章 entered by a door, the cells of a column to choose from.
LAYOUTS = {
    "duel": (("DUEL",), ("WISH",), ("elite",)),
    "pair": (("battle", "battle"), ("WISH",), ("elite",)),
    "single": (("battle",), ("WISH",), ("elite",)),
}
REVIVAL_ZONE = "zone_portal_revival_"
# 无终安息, where 终结的实相 leads. PRTS: three 不期而遇 and a 命运所指, whose choice starts a battle nobody can win.
VOID_BASE = 2200
VOID_ZONE = "zone_portal_end_3"
VOID_STAGE = "ro4_b_9"
VOID_SCENES = {
    "scene_ro4_egg1_enter": "choice_ro4_egg1_1", "scene_ro4_egg2_enter": "choice_ro4_egg2_1",
    "scene_ro4_egg3_enter": "choice_ro4_egg3_1", "scene_ro4_end3_enter": "choice_ro4_end3_1",
}
# Run progress: the zone id a spent relic leads to, until the page of the lost battle is closed.
REVIVAL = "revivalZone"
ACCEPT_COST = 2
DECLINE_REWARD = 1
SCENE = re.compile(r"scene_ro4_nportal(\d)_(enter|\d)")


def portals_passed(progress):
    return progress.get(PASSED, 0)


def count_portal(progress):
    progress[PASSED] = portals_passed(progress) + 1


def portal_zone_index(floor):
    return ZONE_BASE + floor


def enter_scene_of(floor):
    return f"scene_ro4_nportal{floor}_enter"


def choice_of(floor, number):
    return f"choice_ro4_nportal{floor}_{number}"


def parse_scene(scene_id):
    match = SCENE.fullmatch(scene_id)
    return (int(match[1]), match[2]) if match else (None, None)


def door(scene_id):
    """(the choice that paid for the scene, the one that leaves for the portal zone), or Nones for any other scene."""
    if scene_id == TRAVEL_SCENE:
        return TRAVEL_PAID, TRAVEL_CHOICE
    floor, part = parse_scene(scene_id)
    return (choice_of(floor, 1), choice_of(floor, 3)) if part == "1" else (None, None)


def entry_choice(trip):
    """The choice that led into the side floor of 思维边界 or 变幻之城."""
    return TRAVEL_CHOICE if is_travel(trip["zone"]) else choice_of(trip["floor"], 3)


def is_travel(zone_index):
    return TRAVEL_BASE <= zone_index < REVIVAL_BASE


def draw_name(zone, floor):
    """What a floor is called in the seeds of its draws."""
    return zone["index"] if is_travel(zone["index"]) else floor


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
        return enter_scene_of(floor) if floor in economy("portal.floors") and node_unlocked(route, TALENT) else None

    def place(self, route, zone, floor):
        progress = route.player_data.extra_save.save_obj[RUN_PROGRESS]
        if (
            not self.content(route) or PORTAL_PLACED in progress or zone["id"] != f"zone_{floor}"
            or floor not in economy("portal.floors")
            or not route.draws_kinds(floor) or not node_unlocked(route, TALENT)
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


def stage_floors(floor):
    """The floors whose battles a 诡谲断章 entered from `floor` holds."""
    return floor_value(economy("portal.stage_floors"), floor)


def floor_stages(battles, floors, letter):
    return [stage for floor in floors for stage in available_stages(battles, floor, letter)]


def build_portal_zone(floor, seed, node_index, types, battles, scene_of):
    """The lane behind a door, drawn from the three; returns the zone and {node id: hosted kind}."""
    rng = Random(f"{seed}:portal-zone:{floor}")
    weights = economy("portal.layout_weights")
    layout = LAYOUTS[rng.choices(list(weights), list(weights.values()))[0]]
    nodes, hosts = {}, {}
    for x, column in enumerate(layout):
        stages = {
            kind: rng.sample(floor_stages(battles, stage_floors(floor), letter), column.count(kind))
            for kind, letter in (("battle", "n"), ("elite", "e")) if kind in column
        }
        following = range(len(layout[x + 1])) if x < len(layout) - 1 else ()
        for y, kind in enumerate(column):
            key = node_index(x, y)
            node = {"index": key, "pos": {"x": x, "y": y}, "next": [{"x": x + 1, "y": row} for row in following]}
            if kind in stages:
                node.update(type=types[kind], stage=stages[kind].pop())
            else:
                node.update(type=NODE_KINDS[kind], realContent={"scene": scene_of(kind, rng)})
                hosts[key] = kind
            nodes[key] = node
    zone = {"id": f"zone_portal_normal_{floor}", "index": portal_zone_index(floor), "variation": [], "nodes": nodes}
    return zone, hosts


def build_revival_zone(target, floor, seed, node_index, types, battles):
    """PRTS: 安全的角落, 诡意行商, two battles and 温暖余韵 in one lane. Returns the zone and {node id: hosted kind}."""
    rng = Random(f"{seed}:revival-zone:{floor}")
    stages = floor_stages(battles, stage_floors(floor), "n")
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


def build_void_zone(floor, node_index):
    nodes = {}
    for x, scene in enumerate(VOID_SCENES):
        key, last = node_index(x, 0), x == len(VOID_SCENES) - 1
        nodes[key] = {
            "index": key, "pos": {"x": x, "y": 0}, "next": [] if last else [{"x": x + 1, "y": 0}],
            "type": STORY if last else NODE_KINDS["INCIDENT"], "realContent": {"scene": scene},
        }
    return {"id": VOID_ZONE, "index": VOID_BASE + floor, "variation": [], "nodes": nodes}


class TravelMixin:
    """What a rogue_4 run does for 变幻之城: a floor like the one it leaves, built and left as an ordinary one."""

    def build_travel_zone(self, floor):
        current = self.player_data["rlv2"]["current"]
        # The events of the floor left behind are free again.
        self.player_data.extra_save.save_obj[RUN_PROGRESS].pop(INCIDENT_DRAWN, None)
        index = TRAVEL_BASE + floor
        self.add_procedural_floor(floor, f"{self.procedural_seed()}:travel", index)
        return current["map"]["zones"][str(index)].copy()

    def build_floor(self, index, floor, seed, types, *, finale, route):
        zone = super().build_floor(index, floor, seed, types, finale=finale, route=route)
        if is_travel(index):
            zone["id"] = TRAVEL_ZONE
        return zone

    def node_record_key(self):
        zone = self.player_data["rlv2"]["current"]["player"]["cursor"]["zone"]
        if is_travel(zone):
            return f"{self.logical_floor(zone)}:{zone}-{self.get_current_node()['index']}"
        return super().node_record_key()

    def next_zone(self, zone_index):
        if is_travel(zone_index):
            zone_index = self.get_zone_idx(self.logical_floor(zone_index) - 1)
        return super().next_zone(zone_index)

    def floor_entered(self, current):
        super().floor_entered(current)
        progress = self.player_data.extra_save.save_obj[RUN_PROGRESS]
        trip = self.current_portal_trip()
        if trip is None or trip["phase"] != "in" or not is_travel(trip["zone"]):
            return
        progress[PORTAL_TRIP] = {**trip, "phase": "returned"}
        count_portal(progress)
        # The floor it stands for is passed with it.
        record_roguelike_fact(self.player_data, "zone_exit", zoneId=f"zone_{trip['floor']}")
        self.sync_riddles(current)


class RevivalMixin:
    """What a rogue_4 run does for a relic which saved it: a special 诡谲断章 after the lost battle.

    From that of “拱门”与“呼救” the run comes back to its node, in that of 终结的实相 it ends.
    """

    fail_protect_zones = True

    def enter_fail_protect_zone(self, current, zone_id):
        """Only where its hosted scenes open, and only to the zones built here; else the run goes on from its node."""
        if normal_run(self) and (zone_id.startswith(REVIVAL_ZONE) or zone_id == VOID_ZONE):
            self.player_data.extra_save.save_obj[RUN_PROGRESS][REVIVAL] = zone_id

    def in_side_zone(self, current):
        """On the floor behind a door or a relic; that of 变幻之城 is a floor of its own."""
        trip = self.current_portal_trip()
        return (
            trip is not None and trip["phase"] == "in" and not is_travel(trip["zone"])
            and current["player"]["cursor"]["zone"] == trip["zone"]
        )

    def in_revival_zone(self, current):
        return self.in_side_zone(current) and self.current_portal_trip()["zone"] >= REVIVAL_BASE

    def node_record_key(self):
        """A hosted node of the side floor has the index of one on the floor itself."""
        current = self.player_data["rlv2"]["current"]
        if self.in_side_zone(current):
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
        if target == VOID_ZONE:
            zone, hosts = build_void_zone(floor, self.get_node_idx), {}
        else:
            zone, hosts = build_revival_zone(target, floor, self.procedural_seed(), self.get_node_idx, types, battles)
        for node_id, kind in hosts.items():
            register_host(progress, zone["index"], node_id, kind)
        progress[PORTAL_TRIP] = {
            "floor": floor, "zone": zone["index"], "phase": "in", "parentCursor": copy_mission_state(cursor),
        }
        if target != VOID_ZONE:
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
        count_portal(progress)
        self.move_angel_cursor(current["player"], copy_mission_state(trip["parentCursor"]))
        return True

    def is_story_scene(self, scene_id):
        return scene_id in VOID_SCENES or super().is_story_scene(scene_id)

    def story_scene(self, scene_id):
        if scene_id in VOID_SCENES:
            return route_scene(self.theme_id, scene_id, (VOID_SCENES[scene_id],), {})
        return super().story_scene(scene_id)

    def survive_defeat(self, current, stage):
        """PRTS: no relic protects the last battle of a side floor."""
        trip = self.current_portal_trip()
        if (
            trip is not None and trip["phase"] == "in" and current["player"]["cursor"]["zone"] == trip["zone"]
            and not self.get_current_node()["next"]
        ):
            return False
        return super().survive_defeat(current, stage)

    def finish_story_scene(self):
        current = self.player_data["rlv2"]["current"]
        node = self.get_current_node()
        if current["player"]["cursor"]["zone"] < VOID_BASE or node["next"]:
            return super().finish_story_scene()
        node["type"] = self.get_node_type_int(self.theme_id, self.NodeType.BOSS_BATTLE)
        del node["realContent"]
        offer_node_battle(self, current, VOID_STAGE)

    def close_last_battle(self):
        """The run ends with the battle of 无终安息, also when it is reported won."""
        current = self.player_data["rlv2"]["current"]
        if (
            self.player_data.is_opening and current["player"]["cursor"]["zone"] >= VOID_BASE
            and roguelike_pending(current, "BATTLE_REWARD") is not None
        ):
            queue_roguelike_settlement(self.player_data)
        else:
            super().close_last_battle()
