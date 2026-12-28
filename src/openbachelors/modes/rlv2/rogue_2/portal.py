"""rogue_2 水月与深蓝之树: 误入奇境 with its event 瞥视, and the side floor 绀碧摇篮 (zone_7) behind it.

Layout, battles, leaders, their pay and the way back: PRTS 水月与深蓝之树; options: the topic table.
"""
from math import inf

from ....mission.missions import copy_mission_state
from ....util.run_random import Random
from ...run_economy import economy
from ..course import zone_values
from ..expedition import EXPEDITION_NODES
from ..game import RUN_PROGRESS, record_roguelike_fact, record_roguelike_visit, roguelike_pending
from ..incident import IncidentNodes
from ..map import add_columns, draw_kinds, link_branches, stage_choices
from ..node_fog import FOG, cover_floor
from ..nodes import NODE_KINDS, DrawnNodes, node_unlocked, register_host, register_season_content
from ..route import put_scene
from ..side_route import route_item_count, spend_route_item
from ..wish import WISH_NODES
from .dice import new_floor_waits
from .events import CRADLE_CHOICE, CRADLE_ENTER, CRADLE_PAID, KEY_CHOICE
from .variation import ADAPTATION, current_variations, side_floor_variations


THEME = "rogue_2"
KIND = "PORTAL"
TALENT = "rogue_2_outbuff_5"
ZONE = "zone_7"
# The index of the side floor is this and the floor it was entered from.
ZONE_BASE = 2000
# The number of zone_7 among the floors of the season.
NUMBER = 7
# Run progress: the one 误入奇境 of a run stands on a floor (gameConst.onceNodeTypeList).
PLACED = "portalPlaced"
# Run progress: {"zone", "phase": "in" or "returned", "parentCursor", "fog": that of the floor left}.
TRIP = "portalTrip"
BATTLE_FLOORS = (5, 6)
LEADERS = ("ro2_b_8", "ro2_b_9", "ro2_b_10")


class PortalNodes(IncidentNodes):
    """PORTAL content: a way into 绀碧摇篮 for a key, or a relic; once a run."""

    kind = KIND
    bucket = "portalNodes"

    def enter_scene(self, route, rng):
        progress = route.player_data.extra_save.save_obj.get(RUN_PROGRESS, {})
        open_ = self.content(route) is not None and node_unlocked(route, TALENT) and PLACED not in progress
        return CRADLE_ENTER if open_ else None

    def room(self, route, floor):
        return int(self.enter_scene(route, None) is not None)

    def floor_scene(self, route, floor, rng):
        scene = DrawnNodes.floor_scene(self, route, floor, rng)
        route.player_data.extra_save.save_obj[RUN_PROGRESS][PLACED] = True
        return scene

    def place(self, route, zone, floor):
        return []


register_season_content(THEME, KIND, PortalNodes())


def cradles_passed(progress):
    return int(progress.get(TRIP, {}).get("phase") == "returned")


def build_cradle(run, floor):
    """Two 得偿所愿, two columns of two battles, and one of the three leaders; registers the hosted nodes."""
    index = ZONE_BASE + floor
    rng = Random(f"{run.procedural_seed()}:cradle:{floor}")
    battles, _, _ = stage_choices(THEME)
    stages = {
        kind: [stage for level in BATTLE_FLOORS for stage in battles[level, letter]]
        for kind, letter in (("battle", "n"), ("elite", "e"))
    }
    room = dict.fromkeys(stages, inf)
    columns = [["wish", "wish"], *(draw_kinds(2, economy("portal.battle_weights"), room, rng) for _ in range(2))]
    numbers = {
        "wish": NODE_KINDS["WISH"], "battle": run.get_node_type_int(THEME, run.NodeType.BATTLE),
        "elite": run.get_node_type_int(THEME, run.NodeType.ELITE_BATTLE),
        "boss": run.get_node_type_int(THEME, run.NodeType.BOSS_BATTLE),
    }
    nodes = {}

    def add(x, y, kind, *, stage=None):
        key = run.get_node_idx(x, y)
        node = nodes[key] = {"index": key, "pos": {"x": x, "y": y}, "next": [], "type": numbers[kind]}
        if stage is not None:
            node["stage"] = stage
        else:
            put_scene(node, numbers[kind], WISH_NODES.enter_scene(run, rng))
            register_host(run.player_data.extra_save.save_obj[RUN_PROGRESS], index, key, WISH_NODES.kind)
        return node

    built = add_columns(columns, rng, stages, add, branching=True)
    link_branches(built[-1], [add(len(columns), 0, "boss", stage=rng.choice(LEADERS))], rng)
    return {"id": ZONE, "index": index, "variation": side_floor_variations(run, floor), "nodes": nodes}


class CradleRoute:
    """What a run of rogue_2 does for 绀碧摇篮: the way in, its floor, and back to the 误入奇境."""

    theme_cost_types = frozenset({"KEY_POINT"})

    def cradle_trip(self):
        if not self.player_data.is_opening:
            return None
        return self.player_data.extra_save.save_obj.get(RUN_PROGRESS, {}).get(TRIP)

    def in_cradle(self, current):
        return current["player"]["cursor"]["zone"] >= ZONE_BASE

    def logical_floor(self, zone_index):
        return zone_index - ZONE_BASE if zone_index >= ZONE_BASE else super().logical_floor(zone_index)

    def get_stage_floor(self, stage_id):
        """PRTS: the enemies are as strong as on the floor the player came from."""
        current = self.player_data["rlv2"]["current"]
        if self.in_cradle(current):
            return self.logical_floor(current["player"]["cursor"]["zone"])
        return super().get_stage_floor(stage_id)

    def node_record_key(self):
        """A node of the side floor has the index of one on the floor itself."""
        current = self.player_data["rlv2"]["current"]
        if not self.in_cradle(current):
            return super().node_record_key()
        zone = current["player"]["cursor"]["zone"]
        return f"{self.logical_floor(zone)}:{zone}-{self.get_current_node()['index']}"

    def can_pay(self, current, cost):
        if cost["type"] == "KEY_POINT":
            return route_item_count(self.theme_id, current, cost["id"]) >= cost["count"]
        return super().can_pay(current, cost)

    def pay_theme_cost(self, current, cost):
        spend_route_item(self.theme_id, current, cost["id"], cost["count"])
        record_roguelike_fact(
            self.player_data, "item_cost", itemId=cost["id"], count=cost["count"], source="scene",
        )

    def select_hosted_scene(self, content, scene_id):
        if content.kind == KIND and scene_id == CRADLE_PAID and self.request_json.get("choice") == CRADLE_CHOICE:
            return self.enter_cradle(scene_id)
        return super().select_hosted_scene(content, scene_id)

    def enter_cradle(self, scene_id):
        """The side floor counts as a new floor: with its die, its 回响 and the return of 紧急运输."""
        current = self.player_data["rlv2"]["current"]
        player, progress = current["player"], self.player_data.extra_save.save_obj[RUN_PROGRESS]
        self.record_node_fact("choice_resolve", sceneId=scene_id, choiceId=CRADLE_CHOICE)
        record_roguelike_visit(self.player_data)
        self.record_node_complete()
        cursor = player["cursor"]
        zone = build_cradle(self, self.logical_floor(cursor["zone"]))
        progress[TRIP] = {"zone": zone["index"], "phase": "in", "parentCursor": copy_mission_state(cursor)}
        if FOG in progress:
            progress[TRIP]["fog"] = progress.pop(FOG)
        if zone["variation"]:
            record_roguelike_fact(self.player_data, "floor_variation", floor=NUMBER)
        if ADAPTATION in zone["variation"]:
            progress[FOG] = cover_floor(zone["nodes"], self.get_node_idx)
        current["map"]["zones"][str(zone["index"])] = zone
        player["cursor"] = {"zone": zone["index"], "position": None}
        player["state"] = "WAIT_MOVE"
        player["pending"] = []
        self.response["items"] = []
        self.pay_floor_dice(current)
        self.floor_entered(current)
        EXPEDITION_NODES.return_expeditions(self, current, everyone=True)
        self.begin_floor(current, zone["variation"])

    def leave_node(self, *, advance_floor=False):
        super().leave_node(advance_floor=advance_floor)
        current = self.player_data["rlv2"]["current"]
        if self.procedural_seed() is not None and self.in_cradle(current) and not self.get_current_node()["next"]:
            self.leave_cradle(current)

    def leave_cradle(self, current):
        """Behind the leader the player stands on the 误入奇境 again."""
        progress, trip = self.player_data.extra_save.save_obj[RUN_PROGRESS], self.cradle_trip().copy()
        record_roguelike_fact(self.player_data, "zone_exit", zoneId=ZONE, **zone_values(self.theme_id, current))
        self.end_floor(current)
        progress.pop(FOG, None)
        if "fog" in trip:
            progress[FOG] = trip.pop("fog")
        progress[TRIP] = {**trip, "phase": "returned"}
        current["player"]["cursor"] = copy_mission_state(trip["parentCursor"])
        self.begin_floor(current, current_variations(current))

    def key_paid_already(self):
        """The choice which paid the key is sent again while its next scene is still shown."""
        pending = roguelike_pending(self.player_data["rlv2"]["current"], "SCENE")
        return (
            pending is not None and pending["content"]["scene"]["id"] == CRADLE_PAID
            and self.request_json.get("choice") == KEY_CHOICE
        )

    def entered_already(self):
        """The choice which opened the side floor is sent again before the first move on it."""
        trip = self.cradle_trip()
        if trip is None or trip["phase"] != "in" or self.request_json.get("choice") != CRADLE_CHOICE:
            return False
        current = self.player_data["rlv2"]["current"]
        cursor = current["player"]["cursor"]
        return cursor["zone"] == trip["zone"] and cursor["position"] is None and new_floor_waits(current)

    def select_hosted_choice(self):
        return False if self.key_paid_already() else super().select_hosted_choice()

    def rlv2_selectChoice(self):
        """A way in which was sent again gets the scene or the side floor it already led to."""
        if not self.entered_already() and not self.key_paid_already():
            return super().rlv2_selectChoice()
        self.response["items"] = []
        self.replay_floor_arrival(self.player_data["rlv2"]["current"])
        return self.movement_response()

    def rlv2_finishBattleReward(self):
        if self.replay_cradle_exit(self.player_data["rlv2"]["current"]):
            return None
        return super().rlv2_finishBattleReward()

    def replay_cradle_exit(self, current):
        """A retried exit finds the player on the 误入奇境 already."""
        player, trip = current["player"], self.cradle_trip()
        if (
            trip is None or trip["phase"] != "returned" or player["state"] != "WAIT_MOVE" or len(player["pending"])
            or copy_mission_state(player["cursor"]) != copy_mission_state(trip["parentCursor"])
        ):
            return False
        self.replay_floor_arrival(current)
        return True
