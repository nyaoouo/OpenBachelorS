"""rogue_5 岁的界园志异, module SKY 岁兽残识 (modules.rogue_5.sky): a run in the zone."""
from functools import partial
from random import Random

from ....push_message import message, push
from ...run_economy import economy
from .. import theme_of
from ..base import ThemeModule
from ..game import RUN_PROGRESS, record_roguelike_visit, roguelike_pending, roguelike_theme
from ..incident import IncidentNodes, event_of
from ..nodes import register_host
from ..recruit import candle_recruit_delta
from ..relic_draw import draw_relics
from ..relics import BATTLE_NODES, node_rewards
from ..route import theme_module
from .candle import YAN_CANDLE_BUFF
from .challenge import KEPT_CANDLES, SKY_SHAPES
from .coin_effects import SKY_CANDLES
from .relics import SKY_CANDLE, sky_candles
from .sky_gate import (
    GATE_NAME, GATE_NODE, GAZE_EFFECT, TICKET_EFFECT, place_gates, zone_behind,
)
from .sky_map import CLOSE, FINISH, LOCK, ORIGINS, UNLOCK, ZONE_INDEXES, build_sky
from .sky_nodes import SKY_NODES
from .stash import stash_use_event
from .wrath import nonbattle_loss


THEME = "rogue_5"
SKY = "sky"  # key of the run progress, of module and of the table; a run without the first has no Sky
SCENES = "SKY_SCENES"  # hosted kind of a gate and of the scenes in the zone
BATTLES = ("BATTLE", "BATTLE_HARD")
# Relics a scene may give by a pool -> their rarities, () for any; LOCAL: rarer reads as these two.
RANDOM_RELIC, RARER_RELIC, SMALL_RELIC = "pool_relic_rdm", "pool_relic_rarer", "pool_small_relic"
# LOCAL: no table defines 小玩意; read as a relic of the lowest rarity, as in rogue_3 and rogue_4.
SCENE_RELICS = {RANDOM_RELIC: (), RARER_RELIC: ("RARE", "SUPER_RARE"), SMALL_RELIC: ("NORMAL",)}
# Whether a new run gets a Sky. A run without one keeps the detours of rules.py to its end.
SKY_OPEN = True

ENTRY = ThemeModule(id="SKY")


def open_sky(progress):
    """Give a new run its Sky."""
    if SKY_OPEN:
        progress[SKY] = {
            "v": 1, "entries": 0, "finished": 0, "shops": [], "gates": 0, "done": [], "trip": None, "nodes": {},
        }


def has_sky(progress):
    """Whether the run of this RUN_PROGRESS has a Sky."""
    return SKY in progress


def in_sky(current):
    """Whether the cursor is in a zone of the Sky."""
    return current["player"]["cursor"]["zone"] in ZONE_INDEXES.values()


def module_zone(current):
    """The module.sky row of the zone the cursor is in."""
    return current["module"]["sky"]["zones"][str(current["player"]["cursor"]["zone"])]


def map_nodes(current):
    """A plain copy of the map nodes of the zone the cursor is in."""
    return current["map"]["zones"][str(current["player"]["cursor"]["zone"])]["nodes"].copy()


def sky_kind(node):
    """The SkyNode of a module.sky node."""
    return next(kind for kind in SKY_NODES if kind.type == node["type"])


def stays_open(kind):
    return theme_module(THEME, SKY)["nodeData"][kind.id]["isRepeatedly"]


def at_node(current, node_id):
    return current["player"]["cursor"]["position"].copy() == map_nodes(current)[node_id]["pos"]


def repeats(node):
    """Whether the node can be taken again from itself: it stays open, or is a battle or a trial not yet passed."""
    return node["state"] == UNLOCK or stays_open(sky_kind(node))


def candles(current):
    return module_zone(current)["ap"]


def spend_candles(current, count):
    """Take candles in the zone, down to none."""
    zone = module_zone(current)
    zone["ap"] = max(zone["ap"] - count, 0)


def gain_candles(route, current, count):
    """Add candles: to the zone while the run is in it, else to the pot of yanRoute."""
    if in_sky(current):
        module_zone(current)["ap"] += count
    else:
        route["embers"] += count


def enter_zone(sky, current, brought, *, seed, floor, node_index, zone_id="zone_sky_1", shape=None):
    """Move the run to the origin of a zone, built at the first entry; False when it is in the Sky already.

    brought: the candles it takes in; floor: the floor it leaves; shape: the row of SKY_SHAPES of an
    investigation. State and pending events are the caller's.
    """
    if in_sky(current):
        return False
    index = ZONE_INDEXES[zone_id]
    key = str(index)
    if key not in current["map"]["zones"]:
        shown = {
            record["scene"] for zone in sky["nodes"].values() for record in zone.values() if "scene" in record
        }
        map_zone, states, records = build_sky(
            zone_id, seed, current["game"]["modeGrade"], node_index, shown, **(shape or {}),
        )
        current["map"]["zones"][key] = map_zone
        if SKY not in current["module"]:
            current["module"][SKY] = {"zones": {}}
        current["module"][SKY]["zones"][key] = states
        sky["nodes"][key] = records
    cursor = current["player"]["cursor"]
    parent = {"zone": cursor["zone"], "position": cursor["position"].copy()}
    sky["trip"] = {"zone": index, "floor": floor, "parent": parent, "phase": "in", "last": None}
    sky["entries"] += 1
    x, y = ORIGINS[zone_id]
    cursor["zone"] = index
    cursor["position"] = {"x": x, "y": y}
    module_zone(current)["ap"] += brought
    return True


def may_step(current, node_id):
    """Whether the run in the Sky may step to this node, adjacent or not."""
    nodes = module_zone(current)["nodes"]
    if current["player"]["state"] != "WAIT_MOVE" or node_id not in nodes:
        return False
    if candles(current) < economy("sky.step_candles"):
        return False
    node = nodes[node_id]
    return node["state"] in (UNLOCK, FINISH) and (not at_node(current, node_id) or repeats(node))


def step_replayed(sky, current, node_id):
    """Whether this step was taken and left nothing pending, so that only its reply was lost."""
    return (
        current["player"]["state"] == "WAIT_MOVE" and sky["trip"]["last"] == node_id
        and at_node(current, node_id) and not repeats(module_zone(current)["nodes"][node_id])
    )


def take_step(sky, current, node_id):
    """Take the candle of an allowed step, before the cursor moves; returns how many it took."""
    kind = sky_kind(module_zone(current)["nodes"][node_id])
    retry = kind.id in BATTLES and at_node(current, node_id)
    cost = economy("sky.step_candles") if kind.pays_step and not retry else 0
    spend_candles(current, cost)
    sky["trip"]["last"] = node_id
    return cost


def mark_passed(sky, current, node_id):
    """Close a passed node, unless its kind stays open, and unlock its neighbours; returns the candles it took."""
    states = module_zone(current)["nodes"]
    node = states[node_id]
    if node["state"] != UNLOCK:
        return 0
    kind = sky_kind(node)
    cost = 0 if kind.pays_step else economy("sky.step_candles")
    spend_candles(current, cost)
    node["state"] = FINISH if stays_open(kind) else CLOSE
    nodes = map_nodes(current)
    here = nodes[node_id]
    for other_id, other in nodes.items():
        linked = other["pos"] in here["next"] or here["pos"] in other["next"]
        if linked and states[other_id]["state"] == LOCK:
            states[other_id]["state"] = UNLOCK
    sky["finished"] += 1
    return cost


def leave_zone(sky, current, *, keep_candles=False):
    """Put the cursor back where the run left its floor; False when it is not in the Sky.

    keep_candles: 挑战 09. State, pending events, coins and the throw are the caller's.
    """
    if not in_sky(current):
        return False
    if not keep_candles:
        module_zone(current)["ap"] = 0
    sky["trip"]["phase"] = "returned"
    parent = sky["trip"]["parent"]
    cursor = current["player"]["cursor"]
    cursor["zone"] = parent["zone"]
    cursor["position"] = parent["position"]
    return True


def sky_floors_passed(progress):
    """是非境 counts as one more floor passed once it was left."""
    if not has_sky(progress) or (trip := progress[SKY]["trip"]) is None:
        return 0
    return int(trip["phase"] == "returned" or progress[SKY]["entries"] > 1)


def sky_kind_matches(kind, listed):
    """Whether a node of this kind of the Sky is among those a node_sky field lists."""
    battle = kind in BATTLES
    return any(
        battle if name == "BAT" else not battle if name == "NOBAT"
        else not battle and kind != "TRIAL_GATE" if name == "NOBAT_EXCLUDE_TRAIL_GATE" else name == kind
        for name in listed.split(",")
    )


def _listed(kind, fields):
    return sky_kind_matches(kind, fields["node_sky" if "node_sky" in fields else "node"]["valueStr"])


class SkyScenes(IncidentNodes):
    """The scenes of the gates and of the nodes of the Sky, hosted like 不期而遇; each may come again."""

    kind = SCENES
    bucket = "skyGates"
    # The cover texts of these scenes name what "conditions" asks, never a gate.
    covers_gates = False

    def content(self, route):
        return theme_of(route.theme_id).nodes.incidents

    def mark_used(self, route, enter):
        pass

    def scene(self, route, scene_id, record):
        pending = super().scene(route, scene_id, record)
        current = route.player_data["rlv2"]["current"]
        row, scene = self.content(route)[event_of(scene_id)], pending["content"]["scene"]
        effects, conditions = row.get("effects", {}), row.get("conditions", {})
        for choice in list(scene["choices"]):
            definition = roguelike_theme(THEME)["choices"][choice]
            if effects.get(choice) == TICKET_EFFECT and not (route.ensure_stash() and route.stash_entries(current)):
                scene["choices"][choice] = 0
            # The drawn reward of these is shown before it is taken; a coin waits in the record.
            if definition["type"] == "TRADE_PROB_SHOW":
                drawn = self.rewards(route, scene_id, choice, record)
                if not drawn and "coin" in record:
                    drawn = [(record["coin"], 1)]
                scene["choiceAdditional"][choice]["rewards"] = [route.item_entry(*item) for item in drawn]
            # A row's "conditions": choice -> (route) -> whether it is open, None for a choice the run has no use for;
            # the table says if a closed one shows.
            if choice in conditions and not (open_ := conditions[choice](route)):
                if definition["lockedCoverDesc"] and open_ is not None:
                    scene["choices"][choice] = 0
                else:
                    del scene["choices"][choice], scene["choiceAdditional"][choice]
        return pending

    def chosen(self, route, record, scene_id, choice_id):
        # A row's "unpassed" choices end the event and leave the node open.
        if choice_id in self.content(route)[event_of(scene_id)].get("unpassed", ()):
            route.sky_unpassed = True
        return super().chosen(route, record, scene_id, choice_id)


SKY_SCENES = SkyScenes()


class SkyRoute:
    """岁兽残识 on a run of rogue_5; the first base of the run, so that nothing of a floor answers in the zone."""

    # Set within a request: the event leaves its node unpassed; the gate being left is on record already.
    sky_unpassed = False
    gate_recorded = False

    def sky_progress(self):
        return self.player_data.extra_save.save_obj[RUN_PROGRESS][SKY]

    def sky_trip(self):
        """The latest way into the Sky of this run, None without one."""
        if not self.player_data.is_opening:
            return None
        progress = self.player_data.extra_save.save_obj.get(RUN_PROGRESS, {})
        return progress[SKY]["trip"] if has_sky(progress) else None

    def start_run(self, rlv2_obj, progress, detail, recruit_groups):
        super().start_run(rlv2_obj, progress, detail, recruit_groups)
        open_sky(self.player_data.extra_save.save_obj[RUN_PROGRESS])

    def hosted_kinds(self, floor):
        kinds = super().hosted_kinds(floor)
        progress = self.player_data.extra_save.save_obj[RUN_PROGRESS]
        if kinds is None or not has_sky(progress) or floor not in economy("sky.gates"):
            return kinds
        # LOCAL: one at most among the random columns; the end of a floor holds what floor.end says.
        return {**kinds, "gate": (GATE_NODE, 1)}

    def place_floor_nodes(self, zone, floor):
        super().place_floor_nodes(zone, floor)
        progress = self.player_data.extra_save.save_obj[RUN_PROGRESS]
        if has_sky(progress):
            for node_id in place_gates(zone, floor, self.get_node_idx, economy("sky.gates")):
                register_host(progress, zone["index"], node_id, SCENES)

    def logical_floor(self, zone_index):
        if zone_index in ZONE_INDEXES.values() and (trip := self.sky_trip()) is not None:
            return trip["floor"]
        return super().logical_floor(zone_index)

    def redraw_zone(self, zone_index):
        """The zone whose redraw price applies: the Sky shares that of the floor it was entered from."""
        return self.sky_trip()["parent"]["zone"] if zone_index in ZONE_INDEXES.values() else zone_index

    def redraw_done(self, zone):
        return super().redraw_done(self.redraw_zone(zone))

    def node_type_name(self, node):
        if node["type"] == GATE_NODE:
            return GATE_NAME
        current = self.player_data["rlv2"]["current"]
        # Map nodes of the Sky have no type of their own.
        if node["type"] == 0 and in_sky(current):
            return f"SKY_{sky_kind(module_zone(current)['nodes'][node['index']]).id}"
        return super().node_type_name(node)

    def pay_relic_node_rewards(self, theme, current, node_type):
        if node_type not in BATTLE_NODES.values() and node_type.removeprefix("SKY_") not in BATTLES:
            nonbattle_loss(self, current)
        if not in_sky(current):
            return super().pay_relic_node_rewards(theme, current, node_type)
        player = current["player"]
        place = f"{self.procedural_seed()}:node-into:{player['cursor']['zone']}:{len(player['trace'])}"
        paid = list(node_rewards(
            theme, current, node_type, place, self.node_reward_condition_values,
            listed=partial(_listed, node_type.removeprefix("SKY_")),
        ))
        if paid:
            self.pay_relic_items(current, paid)

    def pay_coin(self, current, key, coin, trigger, zone="NORMAL"):
        return super().pay_coin(current, key, coin, trigger, "SPZONE" if in_sky(current) else zone)

    def hosted_content(self, scene_id):
        current = self.player_data["rlv2"]["current"]
        if (
            self.player_data.is_opening and current["player"]["cursor"]["position"] is not None
            and (in_sky(current) or self.get_current_node()["type"] == GATE_NODE)
        ):
            return SKY_SCENES if SKY_SCENES.owns(self, scene_id) else None
        return super().hosted_content(scene_id)

    def node_record(self, content, *, create=False):
        current = self.player_data["rlv2"]["current"]
        if content is SKY_SCENES and in_sky(current):
            zone = str(current["player"]["cursor"]["zone"])
            return self.sky_progress()["nodes"][zone][self.get_current_node()["index"]]
        return super().node_record(content, create=create)

    def select_hosted_scene(self, content, scene_id):
        current = self.player_data["rlv2"]["current"]
        choice_id = self.request_json.get("choice")
        if self.teleports(choice_id):
            choices = roguelike_pending(current, "SCENE")["content"]["scene"]["choices"]
            if choice_id in choices and choices[choice_id]:
                self.record_node_fact("choice_resolve", sceneId=scene_id, choiceId=choice_id)
                return self.enter_sky_zone(current, zone_behind(choice_id))
        return super().select_hosted_scene(content, scene_id)

    def teleports(self, choice_id):
        """Whether the choice is one which enters a zone of the Sky."""
        choices = roguelike_theme(THEME)["choices"]
        return isinstance(choice_id, str) and choice_id in choices and choices[choice_id]["type"] == "TELEPORT"

    def resolve_node_pool(self, pool_id, key):
        if pool_id not in SCENE_RELICS:
            return super().resolve_node_pool(pool_id, key)
        current, rarities = self.player_data["rlv2"]["current"], SCENE_RELICS[pool_id]
        found = self.sky_relics(current)
        pool = [relic for relic in found if relic[1] in rarities] or found
        # The picks of one option share a draw, so that they do not repeat.
        draw, _, number = key.rpartition(":")
        return draw_relics(Random(draw), pool, len(pool), economy("event.relic_rarity"))[int(number)][0]

    def node_effect(self, effect, key):
        current = self.player_data["rlv2"]["current"]
        if in_sky(current):
            effects = sky_kind(module_zone(current)["nodes"][self.get_current_node()["index"]]).effects
            if effect in effects:
                return effects[effect](self, key)
        if effect == GAZE_EFFECT:
            return self.face_memory()
        if effect != TICKET_EFFECT:
            return super().node_effect(effect, key)
        choice = roguelike_theme(THEME)["choices"][self.request_json["choice"]]
        # The next scene goes below the ticket window.
        self.show_story_scene(choice["nextSceneId"])
        return stash_use_event(1, candle_recruit_delta(current, self.stash_entries(current)[0]))

    def dismiss_gate_ticket(self):
        """Closing the ticket window of a gate shows its first scene again; False when none is open."""
        current = self.player_data["rlv2"]["current"]
        if (
            roguelike_pending(current, "USE_STASHED_TICKET") is None
            or current["player"]["cursor"]["position"] is None or self.get_current_node()["type"] != GATE_NODE
        ):
            return False
        self.show_story_scene(self.get_current_node()["realContent"]["scene"])
        return True

    def rlv2_useStashedTicket(self):
        if self.request_json.get("id") is None and self.dismiss_gate_ticket():
            return
        return super().rlv2_useStashedTicket()

    def rlv2_finishEvent(self):
        if self.dismiss_gate_ticket():
            return False
        return super().rlv2_finishEvent()

    def light_entry_candles(self, current, parent_zone_id):
        """The candles lit by the way in itself: coins, relics, squad and the talent."""
        lit = self.stash_state().pop(SKY_CANDLES, 0) + sky_candles(current, parent_zone_id)
        if not self.sky_progress()["entries"]:
            lit += self.sky_talent_candles()
        return lit

    def enter_sky_zone(self, current, zone_id="zone_sky_1"):
        """「睁开双眼」: from a gate to the origin of a zone and its throw."""
        sky, player = self.sky_progress(), current["player"]
        parent = player["cursor"]["zone"]
        node_id = self.get_current_node()["index"]
        parent_zone_id = current["map"]["zones"][str(parent)]["id"]
        self.record_node_complete()
        record_roguelike_visit(self.player_data)
        lit = self.light_entry_candles(current, parent_zone_id)
        route = self.route_state()
        pot = 0 if route is None else route["embers"]
        if pot:
            route["embers"] = 0
        enter_zone(
            sky, current, pot + lit, seed=self.procedural_seed(), floor=self.logical_floor(parent),
            node_index=self.get_node_idx, zone_id=zone_id, shape=SKY_SHAPES.get(current["game"]["predefined"]),
        )
        lit += self.light_once(current)
        self.record_node_fact("yan_sky_enter", zoneId=zone_id)
        self.response["items"] = []
        if lit:
            self.response["items"] = [self.item_entry(SKY_CANDLE, lit)]
            self.record_item("item_gain", SKY_CANDLE, lit, "yan_sky")
        place = f"sky:{sky['entries']}:{parent}:{node_id}"
        self.response["items"] += self.grant_squad_relics(current, "secret_into_reward", place)
        player["pending"] = [event for event in player["pending"].copy() if event["type"] != "SCENE"]
        self.show_throw(current, f"yan-sky:{sky['entries']}")

    def leave_sky_zone(self, current, *, burnt_out=False):
        """Back to the floor: the gate is left as a node, and a floor which stays throws anew."""
        sky = self.sky_progress()
        leave_zone(sky, current, keep_candles=current["game"]["predefined"] == KEPT_CANDLES)
        if burnt_out:
            push(self.response, message("rlv2LeaveSkyZone", {}))
        cursor = current["player"]["cursor"]
        zone = cursor["zone"]
        self.gate_recorded = True
        self.leave_node()
        if cursor["zone"] == zone:
            self.show_throw(current, f"yan-return:{sky['entries']}")

    def rlv2_leaveSkyZone(self):
        current = self.player_data["rlv2"]["current"]
        trip = self.sky_trip()
        if trip is not None and not in_sky(current):
            return self.replay_floor_arrival(current)
        if trip is None or current["player"]["state"] != "WAIT_MOVE":
            self.response.update(result=1, error="Unavailable way out of the zone")
            return
        self.leave_sky_zone(current)

    def record_node_complete(self):
        if not self.gate_recorded:
            super().record_node_complete()

    def can_move(self, position, stage_id=None):
        current = self.player_data["rlv2"]["current"]
        if not in_sky(current):
            return super().can_move(position, stage_id)
        node_id = self.get_node_idx(position["x"], position["y"])
        if not may_step(current, node_id):
            return self.movement_error()
        battle = sky_kind(module_zone(current)["nodes"][node_id]).id in BATTLES
        if stage_id is None:
            return not battle or self.movement_error()
        return (
            battle and self.node_stage(map_nodes(current)[node_id]) == stage_id
            and self.squad_may_fight(current, stage_id)
        ) or self.movement_error()

    def squad_may_fight(self, current, stage_id):
        """In the Sky only a squad of 伺烛客 fights, none of whom is away."""
        if not in_sky(current):
            return super().squad_may_fight(current, stage_id)
        chars = current["troop"]["chars"]
        squad, away = self.squad_ids(), current["troop"]["expedition"].copy()
        return bool(squad) and all(
            inst in chars and inst not in away
            and "charBuff" in chars[inst] and YAN_CANDLE_BUFF in chars[inst]["charBuff"].copy()
            for inst in squad
        )

    def move_cursor(self, position):
        current = self.player_data["rlv2"]["current"]
        if not in_sky(current):
            return super().move_cursor(position)
        cost = take_step(self.sky_progress(), current, self.get_node_idx(position["x"], position["y"]))
        moved = super().move_cursor(position)
        if cost:
            self.record_item("item_spend", SKY_CANDLE, cost, "yan_sky")
        return moved

    def replay_sky_step(self, current, to):
        """Answer a step whose reply was lost and left nothing to tell it by; False for a new one."""
        if (trip := self.sky_trip()) is None:
            return False
        node_id = self.get_node_idx(to["x"], to["y"])
        if in_sky(current):
            if not step_replayed(self.sky_progress(), current, node_id):
                return False
            self.replay_player_pending(current["player"], to)
            self.replay_entry_grants(current)
            return True
        # The last candle: its throw is still open on the floor.
        if trip["phase"] != "returned" or trip["last"] != node_id or roguelike_pending(current, "DRAW_COPPER") is None:
            return False
        self.replay_floor_arrival(current)
        return True

    def rlv2_moveTo(self):
        current = self.player_data["rlv2"]["current"]
        to = self.request_json["to"]
        if self.replay_sky_step(current, to):
            return
        if not in_sky(current):
            return super().rlv2_moveTo()
        player = current["player"]
        if player["cursor"]["position"].copy() == to and len(player["pending"]):
            self.replay_player_pending(player, to)
            self.replay_entry_grants(current)
            return
        if self.can_move(to):
            self.move_cursor(to)
            self.open_sky_node(current)

    def rlv2_moveAndBattleStart(self):
        to = self.request_json["to"]
        if to is not None and self.replay_sky_step(self.player_data["rlv2"]["current"], to):
            return
        return super().rlv2_moveAndBattleStart()

    def start_battle_pending(self, *, bound_stage_id=None):
        """A move in the Sky opens its node; the handler starts a battle by naming the stage."""
        current = self.player_data["rlv2"]["current"]
        if bound_stage_id is None and in_sky(current):
            return self.open_sky_node(current)
        super().start_battle_pending(bound_stage_id=bound_stage_id)

    def open_sky_node(self, current):
        """Run the handler of the node the run stepped on."""
        node_id = self.get_current_node()["index"]
        record = self.sky_progress()["nodes"][str(current["player"]["cursor"]["zone"])][node_id]
        sky_kind(module_zone(current)["nodes"][node_id]).opened(self, current, node_id, record)

    def rlv2_selectChoice(self):
        current = self.player_data["rlv2"]["current"]
        # A retried 「睁开双眼」: the run is in the zone and has not stepped yet.
        if (
            (trip := self.sky_trip()) is not None and trip["last"] is None and in_sky(current)
            and self.teleports(self.request_json.get("choice"))
        ):
            self.replay_floor_arrival(current)
            return self.movement_response()
        return super().rlv2_selectChoice()

    def pass_sky_node(self):
        """End the event of a node at once, as passed."""
        record_roguelike_visit(self.player_data)
        self.leave_node()

    def finish_story_scene(self):
        if not self.sky_unpassed:
            return super().finish_story_scene()
        # A trial left open took no candle: the settlement does not count it as a visit.
        player = self.player_data["rlv2"]["current"]["player"]
        player["state"] = "WAIT_MOVE"
        player["pending"] = []
        self.leave_node()

    def leave_node(self, *, advance_floor=False):
        current = self.player_data["rlv2"]["current"]
        if not in_sky(current):
            return super().leave_node(advance_floor=advance_floor)
        self.end_sky_node(current, passed=not self.sky_unpassed)

    def end_sky_node(self, current, *, passed=True):
        """The event of a node of the Sky is over; with no candle left the run leaves the zone.

        passed False: a trial left or a battle lost, the node stays open and its neighbours locked.
        """
        if passed:
            node_id = self.get_current_node()["index"]
            first = module_zone(current)["nodes"][node_id]["state"] == UNLOCK
            if cost := mark_passed(self.sky_progress(), current, node_id):
                self.record_item("item_spend", SKY_CANDLE, cost, "yan_sky")
            if first:
                self.record_node_complete()
            if self.takes_coins(current):
                self.finish_node_coins(current)
            self.pay_squad_node_cost(current)
            self.sky_node_passed(current, sky_kind(module_zone(current)["nodes"][node_id]).id)
        if not candles(current):
            self.leave_sky_zone(current, burnt_out=True)
