from functools import cache
from random import Random

from ..run_economy import economy
from . import THEMES, theme_of
from .event_battle import drawn_stage, node_battle
from .game import RUN_PROGRESS, roguelike_theme
from .incident_events import ALL, POOL_PREFIX, WISH_POOL, option
from .items import DIRECT_RESOURCES
from .nodes import (
    NODE_KINDS,
    DrawnNodes,
    node_scene,
    normal_run,
    place_node,
    place_variable_cell,
    show_closed,
    variable_cell_kind,
)
from .relics import relic_fields


INCIDENT_RECORDS = "incidentNodes"
# Run progress: enter scenes already placed or entered; only an event whose row `repeats` shows again.
INCIDENT_USED = "incidentUsed"
# Run progress: [floor, enter scenes] of the newest floor of drawn kinds, whose events are used only once entered.
INCIDENT_DRAWN = "incidentDrawn"
LEAVE = "choice_leave"
NEXT_SCENE = "NEXT_SCENE"


@cache
def _incident_prefixes():
    return {enter.rpartition("_")[0] + "_": enter for theme in THEMES for enter in theme.nodes.incidents}


def next_scene(scene_id):
    """What chosen of a scene returns to go on in another scene than the table's, shown once the option is paid."""
    return {"type": NEXT_SCENE, "sceneId": scene_id}


def event_of(scene_id):
    return _incident_prefixes().get(scene_id.rpartition("_")[0] + "_")


def event_row(theme_id, scene_id):
    """The row of the event of a scene; two themes may use the same scene ids."""
    return theme_of(theme_id).nodes.incidents[event_of(scene_id)]


def held_amount(current, theme, item_id):
    """How much of a resource the run has, or how often it holds an item."""
    prop, module = current["player"]["property"], current["module"]
    kind = theme["items"][item_id]["type"]
    if kind == "POPULATION":
        return prop["population"]["max"] - prop["population"]["cost"]
    if kind in ("HP", "HPMAX"):
        return prop["hp"]["current" if kind == "HP" else "max"]
    if kind in DIRECT_RESOURCES:
        return prop[DIRECT_RESOURCES[kind]]
    if kind == "SAN_POINT":
        return module["san"]["sanity"] if "san" in module else 0
    if kind == "DICE_POINT":
        return module["dice"]["count"] if "dice" in module else 0
    inventory = current["inventory"]
    consumable = inventory["consumable"] if "consumable" in inventory else {}
    if item_id in consumable:
        return consumable[item_id]
    return sum(relic["id"] == item_id for _, relic in inventory["relic"])


def affordable(current, theme, costs):
    """A drawn loss takes what is there at most and leaves one life."""
    taken = []
    for item_id, count in costs:
        held = held_amount(current, theme, item_id) - (theme["items"][item_id]["type"] == "HP")
        if (count := min(count, held)) > 0:
            taken.append((item_id, count))
    return taken


def place_second_column(zone, node_index, node_type, scene):
    """Add a node in column 2 on its first free row, reached from the first battle lane."""
    nodes = zone["nodes"]
    lanes = [node for node in nodes.values() if node["pos"]["x"] == 1 and "stage" in node]
    siblings = sorted(
        (node for node in nodes.values() if node["pos"]["x"] == 2 and node["next"]), key=lambda node: node["pos"]["y"],
    )
    row = next((y for y in range(1, 4) if node_index(2, y) not in nodes), None)
    first = nodes[node_index(1, 0)] if node_index(1, 0) in nodes else None
    if len(lanes) != 2 or not siblings or row is None or first is None:
        return None
    return place_node(zone, node_index, 2, row, node_type, scene, first, siblings[0])


class IncidentNodes(DrawnNodes):
    """INCIDENT content: the events of INCIDENT_EVENTS, each at most once per run unless its row repeats."""

    kind = "INCIDENT"
    bucket = INCIDENT_RECORDS
    # Whether the cover text of an option names its gate, so that the option shows closed until the gate is met.
    covers_gates = True

    def content(self, route):
        incidents = theme_of(route.theme_id).nodes.incidents
        return incidents if incidents and normal_run(route) else None

    def used(self, route):
        progress = route.player_data.extra_save.save_obj.get(RUN_PROGRESS, {})
        return progress[INCIDENT_USED] if INCIDENT_USED in progress else []

    def mark_used(self, route, enter):
        progress = route.player_data.extra_save.save_obj[RUN_PROGRESS]
        used = progress[INCIDENT_USED] if INCIDENT_USED in progress else []
        if enter not in used:
            progress[INCIDENT_USED] = [*used, enter]

    def drawn(self, route, floor):
        """Events which stand on the newest floor of drawn kinds, none if that is not `floor`."""
        progress = route.player_data.extra_save.save_obj.get(RUN_PROGRESS, {})
        number, scenes = progress[INCIDENT_DRAWN] if INCIDENT_DRAWN in progress else (None, [])
        return scenes if floor in (None, number) else []

    def room(self, route, floor):
        return len(self.candidates(route, floor)) if self.content(route) is not None else 0

    def floor_scene(self, route, floor, rng):
        pool = self.candidates(route, floor)
        scene = rng.choices(pool, [self.weight(route, enter) for enter in pool])[0]
        route.player_data.extra_save.save_obj[RUN_PROGRESS][INCIDENT_DRAWN] = [
            floor, [*self.drawn(route, floor), scene],
        ]
        return scene

    def weight(self, route, enter):
        """How likely a drawn floor takes this event beside the others."""
        return economy("incident.event_weights").get(enter, 1)

    def candidates(self, route, floor):
        incidents = self.content(route)
        used, drawn = self.used(route), self.drawn(route, floor)
        return [
            enter for enter, row in incidents.items()
            if enter not in drawn and ("repeats" in row or enter not in used)
            and (floor in row["floors"] if floor is not None else row["floors"])
            and ("when" not in row or self.gate_open(route, row["when"]))
        ]

    def offers(self, route, floor):
        incidents = self.content(route)
        return incidents is not None and floor in economy("floor.variable") and any(
            floor in row["floors"] for row in incidents.values()
        )

    def fixed(self, route, floor):
        return False

    def owns(self, route, scene_id):
        enter = event_of(scene_id)
        return enter is not None and (incidents := self.content(route)) is not None and enter in incidents

    def enter_scene(self, route, rng):
        incidents = self.content(route)
        if incidents is None:
            return None
        pool = self.candidates(route, None) or [enter for enter, row in incidents.items() if row["floors"]]
        return rng.choice(pool)

    def place(self, route, zone, floor):
        if self.content(route) is None or zone["id"] != f"zone_{floor}":
            return []
        slots = [place_second_column] if floor in economy("incident.floors") else []
        if variable_cell_kind(route, floor) == self.kind:
            slots.append(place_variable_cell)
        placed = []
        for number, put in enumerate(slots):
            pool = self.candidates(route, floor)
            if not pool:
                break
            scene = Random(f"{route.procedural_seed()}:incident:{floor}:{number}").choice(pool)
            node = put(zone, route.get_node_idx, NODE_KINDS[self.kind], scene)
            if node is not None:
                self.mark_used(route, scene)
                placed.append(node["index"])
        return placed

    def options(self, route, scene_id, record):
        event = event_row(route.theme_id, scene_id)
        if scene_id == event_of(scene_id) and "subset" in event:
            return self.exchange_offer(route, record, theme_of(route.theme_id).nodes.incident_exchange)
        if "settled" in record and scene_id in record["settled"]:
            return (option(event["settled"][scene_id]),)
        return event["scenes"][scene_id] if scene_id in event["scenes"] else ()

    def exchange_offer(self, route, record, exchange):
        if "offer" not in record:
            floor, node_id = route.node_record_key().split(":")
            rng = Random(f"{route.procedural_seed()}:incident-offer:{floor}:{node_id}")
            offer = sorted(rng.choice(group) for group in exchange.groups)
            route.node_record(self, create=True)["offer"] = offer
        return [
            option(f"{exchange.choice_prefix}{number}", exchange.trades[number - 1][1], exchange.trades[number - 1][0])
            for number in route.node_record(self)["offer"]
        ] + [option(exchange.exit_choice)]

    def gate_open(self, route, gate):
        if gate is None:
            return True
        current = route.player_data["rlv2"]["current"]
        module = current["module"]
        kind, *wanted = gate
        if kind in ("all", "any"):
            return (all if kind == "all" else any)(self.gate_open(route, each) for each in wanted)
        if kind in ("at_least", "at_most"):
            item_id, bound = wanted
            held = held_amount(current, roguelike_theme(route.theme_id), item_id)
            return held >= bound if kind == "at_least" else held <= bound
        wanted, = wanted
        if kind in ("lamp>=", "lamp<"):
            lamp = module["san"]["sanity"] if "san" in module else 0
            return lamp >= wanted if kind == "lamp>=" else lamp < wanted
        if kind == "vision>":
            return "vision" in module and module["vision"]["value"] > wanted
        if kind == "vision=":
            return "vision" in module and module["vision"]["value"] == wanted
        if kind == "met":
            return wanted in self.used(route)
        if kind == "relic":
            return any(relic["id"] == wanted for _, relic in current["inventory"]["relic"])
        if kind == "param":
            theme = roguelike_theme(route.theme_id)
            held = relic_fields(theme, current["inventory"], "set_choice_dynamic_param", types=("RELIC", "FEATURE"))
            return any(fields["key"]["valueStr"] == wanted for fields in held)
        return any(char["charId"] == wanted for _, char in current["troop"]["chars"])

    def available(self, route, scene_id, record):
        return [entry for entry in self.options(route, scene_id, record) if self.gate_open(route, entry[3])]

    def resolve(self, route, specs, key):
        """(item id, count) pairs of an option; pool and heal-all entries are settled here."""
        current = route.player_data["rlv2"]["current"]
        resolved = []
        for item_id, count in specs:
            if item_id == WISH_POOL:
                picks = Random(key).sample(route.incident_wish_pool(), count)
                resolved.extend((pick, 1) for pick in picks)
            elif item_id.startswith(POOL_PREFIX):
                resolved.extend((route.resolve_node_pool(item_id, f"{key}:{number}"), 1) for number in range(count))
            elif count == ALL:
                hp = current["player"]["property"]["hp"]
                if hp["max"] > hp["current"]:
                    resolved.append((item_id, hp["max"] - hp["current"]))
            else:
                resolved.append((item_id, count))
        return resolved

    def scene(self, route, scene_id, record):
        enter = event_of(scene_id)
        if scene_id == enter:
            self.mark_used(route, enter)
        entries = self.available(route, scene_id, record)
        choices = [entry[0] for entry in entries] or [LEAVE]
        rewards = {
            entry[0]: [
                (item, count) for item, count in entry[2]
                if item != WISH_POOL and count != ALL and not item.startswith(POOL_PREFIX)
            ]
            for entry in entries
        }
        costs = {entry[0]: list(entry[1]) for entry in entries}
        pending = node_scene(route.theme_id, scene_id, choices, rewards, costs)
        if not self.covers_gates:
            return pending
        return show_closed(route.theme_id, pending, [entry[0] for entry in self.options(route, scene_id, record)])

    def outcome(self, route, scene_id, choice_id, record):
        """The drawn result of an option with weighted results; {} for any other option."""
        event = event_row(route.theme_id, scene_id)
        weighted = event.get("outcomes", {}).get(choice_id)
        if weighted is None:
            return {}
        floor, node_id = route.node_record_key().split(":")
        tries = record["tries"] if "tries" in record else 0
        rng = Random(f"{route.procedural_seed()}:incident-outcome:{floor}:{node_id}:{choice_id}:{tries}")
        return rng.choices([result for _, result in weighted], weights=[weight for weight, _ in weighted])[0]

    def entry(self, route, scene_id, choice_id, record):
        return next((entry for entry in self.available(route, scene_id, record) if entry[0] == choice_id), None)

    def rewards(self, route, scene_id, choice_id, record):
        entry = self.entry(route, scene_id, choice_id, record)
        if entry is None:
            return []
        floor, node_id = route.node_record_key().split(":")
        specs = (*entry[2], *self.outcome(route, scene_id, choice_id, record).get("rewards", ()))
        key = f"{route.procedural_seed()}:incident-pool:{floor}:{node_id}:{choice_id}"
        if "tries" in record:
            key += f":{record['tries']}"
        return self.resolve(route, specs, key)

    def costs(self, route, scene_id, choice_id, record):
        entry = self.entry(route, scene_id, choice_id, record)
        if entry is None:
            return []
        if not (lost := self.outcome(route, scene_id, choice_id, record).get("costs")):
            return list(entry[1])
        current = route.player_data["rlv2"]["current"]
        return [*entry[1], *affordable(current, roguelike_theme(route.theme_id), lost)]

    def chosen(self, route, record, scene_id, choice_id):
        event = event_row(route.theme_id, scene_id)
        if "settled" in event and event["settled"].get(scene_id) == choice_id:
            if "settled" in record and scene_id in record["settled"]:
                return None
            record["settled"] = [*(record["settled"] if "settled" in record else ()), scene_id]
            return self.scene(route, scene_id, record)
        if self.entry(route, scene_id, choice_id, record) is None:
            return None
        floor, node_id = route.node_record_key().split(":")
        outcome = self.outcome(route, scene_id, choice_id, record)
        if outcome:
            record["tries"] = (record["tries"] if "tries" in record else 0) + 1
        if stages := outcome.get("battle") or event.get("battle", {}).get(choice_id):
            key = f"{route.procedural_seed()}:incident-battle:{floor}:{node_id}:{choice_id}"
            return node_battle(drawn_stage(stages, int(floor), key))
        if effect := outcome.get("effect") or event.get("effects", {}).get(choice_id):
            key = f"{route.procedural_seed()}:incident-effect:{floor}:{node_id}:{choice_id}"
            if follow := route.node_effect(effect, key):
                return follow
        return next_scene(outcome["next"]) if "next" in outcome else None


class OwnEventNodes(IncidentNodes):
    """A kind which draws from its own `events`, each as often as it comes; their rows stand among the incidents."""

    events = ()
    room = DrawnNodes.room
    floor_scene = DrawnNodes.floor_scene

    def enter_scene(self, route, rng):
        return rng.choice(self.events) if self.content(route) is not None else None

    def place(self, route, zone, floor):
        return []


INCIDENT_NODES = IncidentNodes()
