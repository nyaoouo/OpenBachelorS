from random import Random

from ..const.json_const import null, true
from .opening_roguelike import (
    RUN_PROGRESS,
    opening_roguelike_pending,
    opening_roguelike_theme,
    record_opening_roguelike_visit,
)
from .opening_roguelike_blackflow import BLACKFLOW_DOOR, BLACKFLOW_EVACUATE, BLACKFLOW_FINAL, SUN_PRAYER_CHOICES
from .opening_roguelike_blackflow_map import BLACKFLOW_LAYOUTS
from .opening_roguelike_blackflow_scrap import blackflow_weights
from .opening_roguelike_blackflow_sun import PRAYER_COST, PRAYER_RELIC, blackflow_sun_choices
from .opening_roguelike_meta import has_opening_blackflow_life_game_node
from .opening_roguelike_nodes import node_scene
from .opening_roguelike_yan_stash import STASH_KEY, STASH_LIMIT_KEY, yan_stash_entry, yan_stash_use_event
from .run_random import weighted_sample


BLACKFLOW_EXITS = (BLACKFLOW_FINAL, BLACKFLOW_EVACUATE)
# Nodes which stay after a visit and can be entered again, also from their own cell.
BLACKFLOW_PASSAGES = (*BLACKFLOW_EXITS, BLACKFLOW_DOOR)
BLACKFLOW_STASHED = "blackflowStashed"
BLACKFLOW_HOPE = "rogue_6_population"
# PRTS: three tickets at first, which the init buff of the theme grants; nothing raises it here.
STASH_LIMIT = 3
NO_PART_GRADE = 16
EVACUATE_SCENES = tuple(f"scene_ro6_{name}_enter" for name in ("evacuate", "evacuate2", "evacuate3"))
_POND = "scene_ro6_final1_"
# The pond before and after the stashed tickets and the explorer; the table has a stash choice for two of them.
_SHORE = tuple(_POND + part for part in ("enter", "1", "4", "5", "6"))
_STASH_CHOICES = {_POND + "enter": "choice_ro6_final1_2", _POND + "4": "choice_ro6_final1_9"}
_EXIT_SCENES = {
    _POND + "2": ("choice_leave",),
    _POND + "3": ("choice_ro6_final1_3",),
    **{f"scene_ro6_{name}_1": (f"choice_ro6_{name}_4",) for name in ("evacuate", "evacuate2", "evacuate3")},
    **{f"scene_ro6_{name}_2": ("choice_leave",) for name in ("evacuate", "evacuate2", "evacuate3")},
}
_PART_CHOICES = {
    "choice_ro6_final1_1", "choice_ro6_final1_5",
    *(f"choice_ro6_{name}_{number}" for name in ("evacuate", "evacuate2", "evacuate3") for number in (1, 3)),
}


class BlackflowExitMixin:
    """险路尽头, 险路小径, 曲折密道 and the recruit tickets stashed for 险路尽头."""

    def enter_blackflow_passage(self, current, node):
        if node["type"] == BLACKFLOW_DOOR:
            return self.pass_blackflow_door(current, node)
        scene = node["realContent"]["scene"] if node["type"] == BLACKFLOW_EVACUATE else _POND + "enter"
        self.show_blackflow_exit(current, scene)

    def pass_blackflow_door(self, current, node):
        """Put the player on the other 曲折密道; only entering costs a point."""
        player, cursor = current["player"], current["player"]["cursor"]
        nodes = current["map"]["zones"][str(cursor["zone"])]["nodes"]
        position = next(
            twin["pos"].copy() for key, twin in nodes if twin["type"] == BLACKFLOW_DOOR and key != node["index"]
        )
        cursor["position"] = position
        # A pursuit starts only where the trace ends.
        player["trace"] = [*player["trace"].copy(), {"zone": cursor["zone"], "position": position}]
        self.reveal_blackflow_vision(current)

    def show_blackflow_exit(self, current, scene_id):
        progress = self.player_data.extra_save.save_obj[RUN_PROGRESS]
        life = has_opening_blackflow_life_game_node(progress, "rogue_6_difficulty_3")
        rewards, costs, locked = {}, {}, []
        if scene_id in _SHORE:
            if current["game"]["modeGrade"] >= NO_PART_GRADE:
                choices = [f"choice_ro6_final1_{7 if life else 6}"]
            else:
                choices = [f"choice_ro6_final1_{5 if life else 1}"]
            if stash := _STASH_CHOICES.get(scene_id):
                choices.append(stash)
                if not len(current["inventory"][STASH_KEY]):
                    locked.append(stash)
            sun = self.current_blackflow_sun()
            if sun is not None and (context := self.blackflow_sun_scene_context(current, scene_id)) is not None:
                for choice, allowed in (blackflow_sun_choices(sun, **context) or {}).items():
                    if choice not in SUN_PRAYER_CHOICES:
                        continue
                    choices.append(choice)
                    rewards[choice], costs[choice] = ((PRAYER_RELIC, 1),), (("rogue_6_gold", PRAYER_COST),)
                    if not allowed:
                        locked.append(choice)
            choices.append("choice_ro6_final1_4")
        elif scene_id in _EXIT_SCENES:
            choices = _EXIT_SCENES[scene_id]
        else:
            name = scene_id.removeprefix("scene_").removesuffix("_enter")
            choices = [f"choice_{name}_{3 if life else 1}", f"choice_{name}_2"]
        pending = node_scene(self.theme_id, scene_id, choices, rewards, costs)
        pending["content"]["scene"]["choices"].update(dict.fromkeys(locked, 0))
        current["player"]["state"] = "PENDING"
        current["player"]["pending"] = [pending]

    def select_blackflow_exit(self, current, pending, choice_id):
        """Answer a choice of an exit; the explorer's prayer stays with the sun route."""
        player = current["player"]
        if pending is None or player["cursor"]["position"] is None:
            return False
        node = self.get_current_node()
        scene = pending["content"]["scene"]
        if node["type"] not in BLACKFLOW_EXITS:
            return False
        if not isinstance(choice_id, str) or choice_id not in scene["choices"] or not scene["choices"][choice_id]:
            self.unavailable_theme_action()
            return True
        if choice_id in SUN_PRAYER_CHOICES:
            return False
        self.response["items"] = []
        self.record_node_fact("choice_resolve", sceneId=scene["id"], choiceId=choice_id)
        if choice_id == "choice_leave":
            self.stay_at_blackflow_exit(current, node)
            return True
        choice = opening_roguelike_theme(self.theme_id)["choices"][choice_id]
        if choice["type"] == "ZONE_END":
            self.take_blackflow_exit(current, node)
            return True
        if choice_id in _PART_CHOICES:
            self.grant_blackflow_exit_part(current, node)
        self.show_blackflow_exit(current, choice["nextSceneId"])
        if choice["type"] == "USE_STASHED_TICKET":
            event = yan_stash_use_event(len(current["inventory"][STASH_KEY]), 0)
            player["pending"] = [event, *player["pending"].copy()]
        return True

    def grant_blackflow_exit_part(self, current, node):
        draw = "final" if node["type"] == BLACKFLOW_FINAL else "evacuate"
        rng = Random(f"{self.blackflow_incident_seed(current)}:{draw}")
        item_id = weighted_sample(rng, blackflow_weights(draw, current["game"]["start"]))[0]
        self.response["items"].append(self.grant_blackflow_event_reward(current, item_id, 1))

    def take_blackflow_exit(self, current, node):
        current["player"]["state"] = "WAIT_MOVE"
        current["player"]["pending"] = []
        record_opening_roguelike_visit(self.player_data)
        if node["type"] == BLACKFLOW_FINAL:
            self.leave_node()
            return
        # 险路小径 takes the points along instead of turning them into hope.
        carried = current["module"]["gridZone"]["stepRemain"]
        self.leave_node(advance_floor=True, via_exit=True)
        current["module"]["gridZone"]["stepRemain"] += carried

    def convertible_blackflow_points(self, current):
        """The points left on this floor; floors built before the real exits keep theirs."""
        records = self.player_data.extra_save.save_obj[RUN_PROGRESS].get(BLACKFLOW_LAYOUTS, {})
        zone = str(current["player"]["cursor"]["zone"])
        return current["module"]["gridZone"]["stepRemain"] if zone in records and "hope" in records[zone] else 0

    def convert_blackflow_points(self, current):
        points = self.convertible_blackflow_points(current)
        if not points:
            return
        receipt = self.grant_blackflow_event_reward(current, BLACKFLOW_HOPE, points)
        if "items" in self.response:
            self.response["items"].append(receipt)
        current["module"]["gridZone"]["stepRemain"] = 0

    def stay_at_blackflow_exit(self, current, node):
        """Back on the map; the exit can be passed and entered again."""
        zone = current["map"]["zones"][str(current["player"]["cursor"]["zone"])]
        current["module"]["gridZone"]["zones"][zone["id"]]["nodes"][node["index"]]["state"] = 1
        current["player"]["state"] = "WAIT_MOVE"
        current["player"]["pending"] = []
        self.queue_blackflow_hunt(current)

    def reenter_blackflow_passage(self):
        """Enter the exit or door under the cursor again, for one point like any step."""
        if not self.has_blackflow_route():
            return False
        current = self.player_data["rlv2"]["current"]
        player = current["player"]
        position = player["cursor"]["position"]
        if (
            player["state"] != "WAIT_MOVE" or len(player["pending"]) or position is None
            or position.copy() != self.request_json["to"]
            or self.player_data.extra_save.save_obj[RUN_PROGRESS].get("awaiting_battle")
        ):
            return False
        node = self.get_current_node()
        if node["type"] not in BLACKFLOW_PASSAGES:
            return False
        grid = current["module"]["gridZone"]
        if grid["stepRemain"] < 1:
            self.movement_error()
            return True
        grid["stepRemain"] -= 1
        if grid["stepRemain"] == 0:
            grid["needConfirmStepZero"] = true
        self.enter_blackflow_passage(current, node)
        return True

    def open_blackflow_stash(self, current):
        inventory = current["inventory"]
        if STASH_KEY not in inventory:
            inventory[STASH_KEY] = []
            inventory[STASH_LIMIT_KEY] = STASH_LIMIT

    def rlv2_stashRecruitTicket(self):
        current = self.player_data["rlv2"]["current"]
        player, inventory = current["player"], current["inventory"]
        progress = self.player_data.extra_save.save_obj.get(RUN_PROGRESS, {})
        tickets = inventory["recruit"]
        ticket_id = str(self.request_json.get("index"))
        if ticket_id in progress.get(BLACKFLOW_STASHED, ()) and tickets[ticket_id]["state"] == 2:
            return
        pending = opening_roguelike_pending(current, "RECRUIT")
        if (
            STASH_KEY not in inventory or ticket_id not in tickets
            or pending is None or pending["content"]["recruit"]["ticket"] != ticket_id
        ):
            return self.unavailable_theme_action()
        ticket = tickets[ticket_id]
        stored = yan_stash_entry(opening_roguelike_theme(self.theme_id), ticket)
        entries = [*inventory[STASH_KEY].copy()]
        if (
            stored is None or ticket["state"] != 1 or ticket["from"] == "initial"
            or opening_roguelike_pending(current, "GAME_INIT_RECRUIT") is not None
            or len(entries) >= inventory[STASH_LIMIT_KEY]
        ):
            return self.unavailable_theme_action()
        ticket["state"] = 2
        ticket["list"] = []
        ticket["result"] = null
        inventory[STASH_KEY] = [*entries, stored]
        player["pending"] = player["pending"].copy()[1:]
        if not len(player["pending"]):
            player["state"] = "WAIT_MOVE"
        progress.setdefault(BLACKFLOW_STASHED, []).append(ticket_id)
        self.record_node_fact("stash_recruit", ticketId=ticket_id, stashId=stored)

    def rlv2_useStashedTicket(self):
        current = self.player_data["rlv2"]["current"]
        player, inventory = current["player"], current["inventory"]
        events = player["pending"].copy()
        requested = self.request_json.get("id")
        if not events or events[0]["type"] != "USE_STASHED_TICKET":
            # A resent request: the view is closed already, or the ticket it opened is still on top.
            opened = events and events[0]["type"] == "RECRUIT" and (
                inventory["recruit"][events[0]["content"]["recruit"]["ticket"]]["from"] == "stash"
            )
            if not (requested is None or opened):
                self.unavailable_theme_action()
            return
        if requested is None:
            player["pending"] = events[1:]
            return
        entries = [*inventory[STASH_KEY].copy()]
        use = events[0]["content"]["useStashedTicket"]
        if requested not in entries or use["count"] <= 0:
            return self.unavailable_theme_action()
        ticket_id = self.add_run_ticket(requested, "stash")
        head = [self.open_run_ticket(ticket_id)]
        entries.remove(requested)
        inventory[STASH_KEY] = entries
        if use["count"] > 1 and entries:
            events[0]["content"]["useStashedTicket"]["count"] = use["count"] - 1
            head.append(events[0])
        player["pending"] = [*head, *events[1:]]
        self.record_node_fact("stash_use", ticketId=ticket_id, stashId=requested)
