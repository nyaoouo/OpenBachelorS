"""误入奇境: the entry scene, the side floor under its 乌托邦 and the way back."""
from random import Random

from ..game import RUN_PROGRESS, roguelike_theme, record_roguelike_visit
from .duel import DUEL_NODE
from .employ import EMPLOY, EMPLOY_KIND, EMPLOY_NODES
from .rules import BLACKFLOW_PORTAL, PORTAL_ZONE_BASE
from .incidents import BLACKFLOW_INCIDENTS, draw_side_incidents, incident_family
from .grid_zone import BLACKFLOW_LAYOUTS, zone_start
from .portal_floor import PORTAL_SCENE, build_portal_zone
from .portal_tired import squad_has_tired
from .portal_utopia import UTOPIAS, utopia_buffs, utopias_met
from .scrap import drop_part, scrap_catalogue
from .weather import weather_module, write_weather
from ..map import GRID_EMPTY, INCIDENT, available_stages, grid_floor_states, stage_choices
from ..nodes import NODE_KINDS, node_scene, register_host


PORTAL_NODE = NODE_KINDS["PORTAL"]
# 育儿袋
PORTAL_TALENT = "rogue_6_outbuff_7"
_PARTS_OFFERED = 3

def portal_points(theme, zone_id):
    """The action points a side floor starts with."""
    for _, buff in theme["relics"]["rogue_6_feature_ap_1"]["buffs"]:
        fields = {item["key"]: item for _, item in buff["blackboard"]}
        if buff["key"] == "secret_into_reward" and fields["zone"]["valueStr"] == zone_id:
            return int(fields["count"]["value"])


class PortalMixin:
    """The side floor behind 误入奇境: its zone index is 2000 plus the floor it was entered from, see side_zone_index."""

    def logical_floor(self, zone_index):
        if zone_index > PORTAL_ZONE_BASE:
            return zone_index - PORTAL_ZONE_BASE
        return super().logical_floor(zone_index)

    def side_zone_index(self, index):
        """The zone index of the side floor about to be entered."""
        return index

    def node_type_name(self, node):
        return "PORTAL" if node["type"] == PORTAL_NODE else super().node_type_name(node)

    def current_portal(self, current):
        """The record of the side floor the player is in, else None."""
        record = self.player_data.extra_save.save_obj.get(RUN_PROGRESS, {}).get(BLACKFLOW_PORTAL)
        return record if record and current["player"]["cursor"]["zone"] == record["zone"] else None

    def current_utopia(self, current):
        """The 乌托邦 the player is under, else None."""
        record = self.current_portal(current)
        return UTOPIAS.get(record["variation"]) if record else None

    def get_unkeep_buff(self):
        buffs = super().get_unkeep_buff()
        if utopia := self.current_utopia(self.player_data["rlv2"]["current"]):
            buffs.extend(utopia_buffs(utopia))
        return buffs

    def squad_tired(self):
        """Whether the squad of a battle request names someone the 乌托邦 keeps out."""
        current = self.player_data["rlv2"]["current"]
        return bool(self.current_portal(current)) and squad_has_tired(current, self.request_json.get("squad"))

    def win_portal_battle(self, current):
        utopia = self.current_utopia(current)
        if utopia and utopia.battle_won:
            utopia.battle_won(self, current, self.get_current_node())

    def move_in_portal(self, current):
        utopia = self.current_utopia(current)
        if utopia and utopia.moved:
            utopia.moved(self, current)

    def finish_portal_node(self, current, node):
        """Before the cell of a left node is marked as finished."""
        utopia = self.current_utopia(current)
        if utopia and utopia.node_finished and not self.node_completed(node):
            utopia.node_finished(self, current, node)

    def portal_idle(self, current):
        player = current["player"]
        return (
            player["state"] == "WAIT_MOVE" and not len(player["pending"])
            and not self.player_data.extra_save.save_obj[RUN_PROGRESS].get("awaiting_battle")
        )

    def show_portal_scene(self, current, pending):
        current["player"]["state"] = "PENDING"
        current["player"]["pending"] = [pending]

    def open_portal(self, current, node):
        """Offer three of the held 加工品 as the way into the 黑潭."""
        scene_id = node["realContent"]["scene"]
        name = scene_id.removeprefix("scene_").removesuffix("_enter")
        inventory = current["module"]["scrap"]["inventory"]
        kinds = scrap_catalogue()["scrapItemToType"]
        slots = sorted(slot for slot, item in inventory if kinds[item["id"]] == "MOVE")
        rng = Random(f"{self.incident_seed(current)}:portal-parts")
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
        self.show_portal_scene(current, pending)

    def select_portal(self, current, pending, choice_id):
        """Answer a choice of the 黑潭; False for any other scene."""
        if pending is None or not pending["content"]["scene"]["id"].startswith(PORTAL_SCENE):
            return False
        scene = pending["content"]["scene"]
        if not isinstance(choice_id, str) or choice_id not in scene["choices"] or not scene["choices"][choice_id]:
            self.unavailable_theme_action()
            return True
        choice = roguelike_theme(self.theme_id)["choices"][choice_id]
        if choice["type"] == "SCRAP_PAY_SHOW":
            scrap = current["module"]["scrap"]
            slot = scene["choiceAdditional"][choice_id]["costs"][0]["instId"]
            # A part can be thrown away while the scene is open.
            if slot not in scrap["inventory"]:
                self.unavailable_theme_action()
                return True
            drop_part(scrap, slot)
        self.response["items"] = []
        self.record_node_fact("choice_resolve", sceneId=scene["id"], choiceId=choice_id)
        name = scene["id"].removeprefix("scene_").rsplit("_", 1)[0]
        if choice_id == "choice_leave":
            self.finish_story_scene()
        elif choice["type"] == "TELEPORT":
            self.enter_portal(current, name)
        else:
            following = choice["nextSceneId"]
            onward = f"choice_{name}_4" if following.endswith("_1") else "choice_leave"
            self.show_portal_scene(current, node_scene(self.theme_id, following, [onward]))
        return True

    def portal_draws(self, current, floor, standing):
        """What the cells of a side floor are drawn from; events of the standing nodes do not come up again."""
        battles, _, _ = stage_choices(self.theme_id)
        met = {
            *self.player_data.extra_save.save_obj[RUN_PROGRESS].get(BLACKFLOW_INCIDENTS, ()),
            *(incident_family(node["realContent"]["scene"]) for node in standing if "realContent" in node),
        }
        return {
            "types": {
                # The residents of the floor put the 据点 on this empty cell.
                "empty": GRID_EMPTY, "settlement": GRID_EMPTY, "incident": INCIDENT, "wish": NODE_KINDS["WISH"],
                "sacrifice": NODE_KINDS["SACRIFICE"], "duel": DUEL_NODE, "employ": EMPLOY,
                "shop": self.get_node_type_int(self.theme_id, self.NodeType.SHOP),
                "battle": self.get_node_type_int(self.theme_id, self.NodeType.BATTLE),
                "elite": self.get_node_type_int(self.theme_id, self.NodeType.ELITE_BATTLE),
            },
            "stages": {
                kind: [*available_stages(battles, floor, kind), *available_stages(battles, floor + 1, kind)]
                for kind in ("n", "e")
            },
            "incidents": lambda count, key: draw_side_incidents(floor, count, met, key),
        }

    def enter_portal(self, current, name):
        """Move into the side floor; the forest keeps its points, weather and cells for the return."""
        progress = self.player_data.extra_save.save_obj[RUN_PROGRESS]
        player, module = current["player"], current["module"]
        cursor, grid = player["cursor"], module["gridZone"]
        floor = self.logical_floor(cursor["zone"])
        parent = current["map"]["zones"][str(cursor["zone"])]
        zone, layout = build_portal_zone(
            int(name.removeprefix("ro6_portal")[0]), floor, self.procedural_seed(), node_index=self.get_node_idx,
            **self.portal_draws(current, floor, (node for _, node in parent["nodes"])),
        )
        self.set_entry_scenes(zone)
        index = zone["index"] = self.side_zone_index(zone["index"])
        for node_id in EMPLOY_NODES.place(self, zone, floor):
            register_host(progress, index, node_id, EMPLOY_KIND)
        grid["zones"][parent["id"]]["nodes"][self.get_current_node()["index"]]["state"] = 2
        record_roguelike_visit(self.player_data)
        previous = progress.get(BLACKFLOW_PORTAL, {})
        progress[BLACKFLOW_PORTAL] = {
            "zone": index, "zoneId": zone["id"], "floor": floor, "variation": zone["variation"][0],
            "back": {"zone": cursor["zone"], "position": cursor["position"].copy()},
            "steps": grid["stepRemain"], "passed": previous.get("passed", 0),
            "met": sorted({*utopias_met(previous), *zone["variation"]}),
        }
        progress.setdefault(BLACKFLOW_LAYOUTS, {})[str(index)] = layout
        utopia = UTOPIAS.get(zone["variation"][0])
        if utopia.floor_built:
            utopia.floor_built(self, zone)
        current["map"]["zones"][str(index)] = self.hide_floor(zone)
        grid["zones"][zone["id"]] = grid_floor_states(zone["nodes"], self.layout_start(index))
        grid["stepRemain"] = portal_points(roguelike_theme(self.theme_id), zone["id"])
        grid["needConfirmStepZero"] = False
        # Not synced: that would end the weather of the forest floor for good.
        if "weather" in module:
            write_weather(module, weather_module(None, module["weather"]["weatherStep"]))
        cursor["zone"] = index
        cursor["position"] = zone_start(progress, index)
        player["state"] = "WAIT_MOVE"
        player["pending"] = []
        if utopia.entered:
            utopia.entered(self, current)
        self.reveal_vision(current)

    def leave_portal(self, current):
        """Bring the player back to the node once the points of the side floor are gone."""
        grid = current["module"]["gridZone"]
        if grid["stepRemain"] or not self.portal_idle(current):
            return
        if (utopia := self.current_utopia(current)).left:
            utopia.left(self, current)
        record, cursor = self.current_portal(current), current["player"]["cursor"]
        cursor["zone"] = record["back"]["zone"]
        cursor["position"] = dict(record["back"]["position"])
        grid["stepRemain"] = record["steps"]
        # With none left the client asks again, and the pursuit follows that answer.
        grid["needConfirmStepZero"] = record["steps"] == 0
        record["passed"] += 1
        self.sync_weather(current)
        self.reveal_vision(current)
