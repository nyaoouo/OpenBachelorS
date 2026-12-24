"""误入奇境: the entry scene, the side floor under its 乌托邦 and the way back."""
from random import Random

from ..game import RUN_PROGRESS, opening_roguelike_theme, record_opening_roguelike_visit
from .rules import BLACKFLOW_PORTAL, PORTAL_ZONE_BASE
from .incidents import BLACKFLOW_INCIDENTS, draw_incidents, incident_family
from .grid_zone import (
    BLACKFLOW_LAYOUTS, load_portal_layout, place_blackflow_stages, zone_start,
)
from .scrap import scrap_catalogue, walk_blackflow_vehicle
from .weather import _weather_buff, blackflow_weather_module, write_blackflow_weather
from ..map import GRID_EMPTY, INCIDENT, available_stages, opening_grid_floor, stage_choices
from ..nodes import NODE_KINDS, node_scene


PORTAL_NODE = NODE_KINDS["PORTAL"]
# 育儿袋
PORTAL_TALENT = "rogue_6_outbuff_7"
_ENTRY = "scene_ro6_portal"
_PARTS_OFFERED = 3
# Shape: layout, entrance floors in the order of the zone ids, cells as (kind, count or all, nearest, farthest).
_SHAPES = {
    1: ("treehole-01", (3,), (("elite", None, 3, 3), ("battle", None, 1, 2))),
    2: ("treehole-02", (4, 5), (("elite", 2, 3, 3), ("battle", None, 1, 3))),
    3: ("treehole-04", (3, 4), (
        ("wish", None, 4, 4), ("elite", None, 3, 3), ("battle", None, 2, 2), ("empty", None, 1, 1),
    )),
    4: ("treehole-03", (5,), (("incident", 2, 1, 2), ("battle", 3, 1, 2), ("elite", None, 1, 2))),
}
# Battle rows of 乌托邦 1 to 4; the client has their prefabs, the tables have no rows.
_UTOPIAS = {
    "variation_1": (
        ("char_attribute_mul", ("atk", 0.5)),
        ("char_ability_new", ("key", "rogue_6_wooden_weather_1"), ("range_id", "x-4"), ("damage_scale", 0.2)),
    ),
    "variation_2": (
        ("char_skill_cost_mul", ("scale", 0.6)),
        ("global_buff_normal", ("key", "rogue_6_wooden_weather_2"), ("cooldown", 3), ("scale", 1)),
    ),
    "variation_3": (
        ("global_buff_normal", ("key", "rogue_6_wooden_weather_3"), ("enemy_damage", 0.005), ("ally_damage", 0.03)),
    ),
    "variation_4": ((
        "char_ability_new", ("key", "rogue_6_wooden_weather_4"),
        ("rogue_6_wooden_weather_4[real].attack_speed", 30), ("rogue_6_wooden_weather_4[down].attack_speed", -50),
    ),),
}


def portal_scene(floor, seed):
    """The entry scene of the shape drawn for a floor."""
    shape = Random(f"{seed}:{floor}:portal").choice(
        [number for number, (_, floors, _) in _SHAPES.items() if floor in floors]
    )
    return f"{_ENTRY}{shape}{'abc'[_SHAPES[shape][1].index(floor)]}_enter"


def blackflow_utopia_buffs(variation):
    return [_weather_buff(key, *values) for key, *values in _UTOPIAS[variation]]


def portal_points(theme, zone_id):
    """The action points a side floor starts with."""
    for _, buff in theme["relics"]["rogue_6_feature_ap_1"]["buffs"]:
        fields = {item["key"]: item for _, item in buff["blackboard"]}
        if buff["key"] == "secret_into_reward" and fields["zone"]["valueStr"] == zone_id:
            return int(fields["count"]["value"])


def build_portal_zone(shape, floor, seed, *, node_index, types, stages, incidents):
    """The side floor of a shape and its layout record; incidents(count, seed) returns the entry scenes."""
    layout_id, floors, rows = _SHAPES[shape]
    layout, following, links, distances = load_portal_layout(layout_id)
    floor_seed = f"{seed}:{floor}:portal"
    start = tuple(layout["start"])
    placed = {start: "empty"}
    rng = Random(f"{floor_seed}:cells")
    for kind, count, nearest, farthest in rows:
        free = sorted(cell for cell in following if cell not in placed and nearest <= distances[cell] <= farthest)
        placed.update(dict.fromkeys(free if count is None else rng.sample(free, count), kind))
    plain = sorted(cell for cell, kind in placed.items() if kind == "incident")
    scenes = dict(zip(plain, incidents(len(plain), f"{floor_seed}:incidents")))
    placed.update(dict.fromkeys(plain[len(scenes):], "empty"))

    nodes = {}
    for x, y in sorted(following):
        nodes[x, y] = {
            "index": node_index(x, y), "pos": {"x": x, "y": y},
            "next": [{"x": a, "y": b} for a, b in following[x, y]], "type": types[placed[x, y]],
            **({"realContent": {"scene": scenes[x, y]}} if (x, y) in scenes else {}),
        }
    place_blackflow_stages(nodes, links, placed, floor_seed, stages)

    zone = {
        "id": f"zone_portal_normal_{shape}_{floors.index(floor) + 1}", "index": PORTAL_ZONE_BASE + floor,
        "nodes": {node["index"]: node for node in nodes.values()},
        "variation": [f"variation_{Random(f'{floor_seed}:variation').randrange(1, len(_UTOPIAS) + 1)}"],
    }
    return zone, {"layout": layout_id, "start": list(start), "island": None}


class BlackflowPortalMixin:
    """The side floor behind 误入奇境: its zone index is 2000 plus the floor it was entered from."""

    def logical_floor(self, zone_index):
        if zone_index > PORTAL_ZONE_BASE:
            return zone_index - PORTAL_ZONE_BASE
        return super().logical_floor(zone_index)

    def node_type_name(self, node):
        return "PORTAL" if node["type"] == PORTAL_NODE else super().node_type_name(node)

    def current_blackflow_portal(self, current):
        """The record of the side floor the player is in, else None."""
        record = self.player_data.extra_save.save_obj.get(RUN_PROGRESS, {}).get(BLACKFLOW_PORTAL)
        return record if record and current["player"]["cursor"]["zone"] == record["zone"] else None

    def get_unkeep_buff(self):
        buffs = super().get_unkeep_buff()
        if record := self.current_blackflow_portal(self.player_data["rlv2"]["current"]):
            buffs.extend(blackflow_utopia_buffs(record["variation"]))
        return buffs

    def blackflow_portal_idle(self, current):
        player = current["player"]
        return (
            player["state"] == "WAIT_MOVE" and not len(player["pending"])
            and not self.player_data.extra_save.save_obj[RUN_PROGRESS].get("awaiting_battle")
        )

    def show_blackflow_portal_scene(self, current, pending):
        current["player"]["state"] = "PENDING"
        current["player"]["pending"] = [pending]

    def open_blackflow_portal(self, current, node):
        """Offer three of the held 加工品 as the way into the 黑潭."""
        scene_id = node["realContent"]["scene"]
        name = scene_id.removeprefix("scene_").removesuffix("_enter")
        inventory = current["module"]["scrap"]["inventory"]
        kinds = scrap_catalogue()["scrapItemToType"]
        slots = sorted(slot for slot, item in inventory if kinds[item["id"]] == "MOVE")
        rng = Random(f"{self.blackflow_incident_seed(current)}:portal-parts")
        offers = {
            f"choice_{name}_{number}": slot
            for number, slot in enumerate(rng.sample(slots, min(_PARTS_OFFERED, len(slots))), 1)
        }
        choices = [*offers, f"choice_{name}_6"] if offers else [f"choice_{name}_5"]
        costs = {choice: [(inventory[slot]["id"], 1)] for choice, slot in offers.items()}
        pending = node_scene(self.theme_id, scene_id, choices, costs=costs)
        # The client draws the piece of a choice from its instance.
        for choice, slot in offers.items():
            pending["content"]["scene"]["choiceAdditional"][choice]["costs"][0]["instId"] = slot
        self.show_blackflow_portal_scene(current, pending)

    def select_blackflow_portal(self, current, pending, choice_id):
        """Answer a choice of the 黑潭; False for any other scene."""
        if pending is None or not pending["content"]["scene"]["id"].startswith(_ENTRY):
            return False
        scene = pending["content"]["scene"]
        if not isinstance(choice_id, str) or choice_id not in scene["choices"] or not scene["choices"][choice_id]:
            self.unavailable_theme_action()
            return True
        choice = opening_roguelike_theme(self.theme_id)["choices"][choice_id]
        if choice["type"] == "SCRAP_PAY_SHOW":
            scrap = current["module"]["scrap"]
            slot = scene["choiceAdditional"][choice_id]["costs"][0]["instId"]
            # A part can be thrown away while the scene is open.
            if slot not in scrap["inventory"]:
                self.unavailable_theme_action()
                return True
            del scrap["inventory"][slot]
            vehicle = scrap["activeVehicle"]
            if "instId" in vehicle and vehicle["instId"] == slot:
                walk_blackflow_vehicle(vehicle)
        self.response["items"] = []
        self.record_node_fact("choice_resolve", sceneId=scene["id"], choiceId=choice_id)
        name = scene["id"].removeprefix("scene_").rsplit("_", 1)[0]
        if choice_id == "choice_leave":
            self.finish_opening_scene()
        elif choice["type"] == "TELEPORT":
            self.enter_blackflow_portal(current, name)
        else:
            following = choice["nextSceneId"]
            onward = f"choice_{name}_4" if following.endswith("_1") else "choice_leave"
            self.show_blackflow_portal_scene(current, node_scene(self.theme_id, following, [onward]))
        return True

    def enter_blackflow_portal(self, current, name):
        """Move into the side floor; the forest keeps its points, weather and cells for the return."""
        progress = self.player_data.extra_save.save_obj[RUN_PROGRESS]
        player, module = current["player"], current["module"]
        cursor, grid = player["cursor"], module["gridZone"]
        floor = self.logical_floor(cursor["zone"])
        battles, _, _ = stage_choices(self.theme_id)
        # An event still standing in the forest must not come up inside as well.
        met = {
            *progress.get(BLACKFLOW_INCIDENTS, ()),
            *(incident_family(node["realContent"]["scene"])
              for _, node in current["map"]["zones"][str(cursor["zone"])]["nodes"] if "realContent" in node),
        }
        zone, layout = build_portal_zone(
            int(name.removeprefix("ro6_portal")[0]), floor, self.procedural_seed(),
            node_index=self.get_node_idx,
            types={
                "empty": GRID_EMPTY, "incident": INCIDENT, "wish": NODE_KINDS["WISH"],
                "battle": self.get_node_type_int(self.theme_id, self.NodeType.BATTLE),
                "elite": self.get_node_type_int(self.theme_id, self.NodeType.ELITE_BATTLE),
            },
            stages={
                kind: [*available_stages(battles, floor, kind), *available_stages(battles, floor + 1, kind)]
                for kind in ("n", "e")
            },
            incidents=lambda count, key: draw_incidents(floor, count, met, key),
        )
        self.set_blackflow_entry_scenes(zone)
        index = zone["index"]
        parent = current["map"]["zones"][str(cursor["zone"])]
        grid["zones"][parent["id"]]["nodes"][self.get_current_node()["index"]]["state"] = 2
        record_opening_roguelike_visit(self.player_data)
        previous = progress.get(BLACKFLOW_PORTAL, {})
        progress[BLACKFLOW_PORTAL] = {
            "zone": index, "zoneId": zone["id"], "floor": floor, "variation": zone["variation"][0],
            "back": {"zone": cursor["zone"], "position": cursor["position"].copy()},
            "steps": grid["stepRemain"], "passed": previous.get("passed", 0),
        }
        progress.setdefault(BLACKFLOW_LAYOUTS, {})[str(index)] = layout
        current["map"]["zones"][str(index)] = self.hide_blackflow_floor(zone)
        grid["zones"][zone["id"]] = opening_grid_floor(zone["nodes"], self.layout_start(index))
        grid["stepRemain"] = portal_points(opening_roguelike_theme(self.theme_id), zone["id"])
        grid["needConfirmStepZero"] = False
        # Not synced: that would end the weather of the forest floor for good.
        if "weather" in module:
            write_blackflow_weather(module, blackflow_weather_module(None, module["weather"]["weatherStep"]))
        cursor["zone"] = index
        cursor["position"] = zone_start(progress, index)
        player["state"] = "WAIT_MOVE"
        player["pending"] = []
        self.reveal_blackflow_vision(current)

    def leave_blackflow_portal(self, current):
        """Bring the player back to the node once the points of the side floor are gone."""
        grid = current["module"]["gridZone"]
        if grid["stepRemain"] or not self.blackflow_portal_idle(current):
            return
        record, cursor = self.current_blackflow_portal(current), current["player"]["cursor"]
        cursor["zone"] = record["back"]["zone"]
        cursor["position"] = dict(record["back"]["position"])
        grid["stepRemain"] = record["steps"]
        # With none left the client asks again, and the pursuit follows that answer.
        grid["needConfirmStepZero"] = record["steps"] == 0
        record["passed"] += 1
        self.sync_blackflow_weather(current)
        self.reveal_blackflow_vision(current)
