from functools import cache
from random import Random

from ..run_economy import economy
from . import THEMES, theme_of
from .game import roguelike_theme, record_roguelike_fact
from .items import available_run_relics
from .nodes import (
    NODE_KINDS,
    DrawnNodes,
    node_scene,
    normal_run,
    place_variable_cell,
    node_unlocked,
    show_closed,
    variable_cell_kind,
)
from .relic_draw import draw_relics


SACRIFICE_RECORDS = "sacrificeNodes"
LEAVE = "choice_leave"
# A relic's rarity picks the result scene. Curses always count as low.
TIER_OF_RARITY = {"NORMAL": "low", "RARE": "mid", "SUPER_RARE": "high"}
RARITY_OF_TIER = {value: key for key, value in TIER_OF_RARITY.items()}
SWAPPABLE_TYPES = ("RELIC", "FEATURE")


def sacrifice_task_open(talent):
    """The task_open of a theme whose month task of SACRIFICE nodes waits for the talent which places them."""
    def task_open(row, progress, route_tasks):
        if row["template"] != "PassNodeType" or row["paramList"][1] != "SACRIFICE":
            return True
        unlocked = progress["buff"]["unlocked"]
        return talent in unlocked and bool(unlocked[talent])
    return task_open


def relic(tier):
    return ("relic", tier)


def item(item_id, count):
    return ("item", item_id, count)


def roll(item_id, outcomes):
    """Outcome count -> weight; a count of 0 is a miss."""
    return ("roll", item_id, outcomes)


def offer(number, prefix, *specs, gate=None):
    return (f"{prefix}{number}", specs, gate)


@cache
def _events():
    # An existing node can refer to any registered enter or result scene.
    events = {enter: (theme, event) for theme in THEMES for enter, event in theme.nodes.sacrifice.events.items()}
    scene_events = {scene: enter for enter, (_, event) in events.items() for scene in (enter, *event["scenes"])}
    return events, scene_events


def _enter(scene_id):
    _, scene_events = _events()
    return scene_events[scene_id]


def fixed_items(specs):
    return [(spec[1], spec[2]) for spec in specs if spec[0] == "item"]


def collapse_level(current):
    module = current["module"]
    return module["chaos"]["level"] if "chaos" in module else 0


def gate_open(current, gate, collapse_gate):
    return gate is None or collapse_level(current) >= collapse_gate


class SacrificeNodes(DrawnNodes):
    """SACRIFICE content: hand over one relic through /rlv2/sacrificeChoice and take a reward by its rarity."""

    kind = "SACRIFICE"
    bucket = SACRIFICE_RECORDS

    def content(self, route):
        if not theme_of(route.theme_id).nodes.sacrifice.events or not normal_run(route):
            return None
        return route.theme_id

    def unlocked(self, route, theme):
        talent = next(iter(theme_of(theme).nodes.sacrifice.events.values()))["talent"]
        return talent is None or node_unlocked(route, talent)

    def room(self, route, floor):
        theme = self.content(route)
        return super().room(route, floor) if theme is not None and self.unlocked(route, theme) else 0

    def offers(self, route, floor):
        theme = self.content(route)
        if theme is None or floor not in economy("sacrifice.floors"):
            return False
        return self.unlocked(route, theme)

    def fixed(self, route, floor):
        return floor in economy("sacrifice.fixed_floors")

    def event(self, route, scene_id):
        events, _ = _events()
        return events[_enter(scene_id)][1]

    def owns(self, route, scene_id):
        theme = self.content(route)
        events, scene_events = _events()
        return theme is not None and scene_id in scene_events and events[scene_events[scene_id]][0].id == theme

    def enter_scene(self, route, rng):
        theme = self.content(route)
        return rng.choice(list(theme_of(theme).nodes.sacrifice.events)) if theme is not None else None

    def place(self, route, zone, floor):
        drawn = variable_cell_kind(route, floor) == self.kind
        if self.content(route) is None or zone["id"] != f"zone_{floor}" or not drawn:
            return []
        scene = self.enter_scene(route, Random(f"{route.procedural_seed()}:sacrifice-scene:{floor}"))
        node = place_variable_cell(zone, route.get_node_idx, NODE_KINDS[self.kind], scene)
        return [node["index"]] if node is not None else []

    def scene(self, route, scene_id, record):
        event = self.event(route, scene_id)
        if scene_id == _enter(scene_id):
            leaves = list(event["enter"])
            choices = [event["pay"], *leaves]
            previews = {choice: fixed_items(event["enter"][choice]) for choice in leaves}
        elif "result" in record and scene_id == record["result"]:
            choices = list(record["offers"]) or [LEAVE]
            previews = {choice: self.picked(record, choice, False) for choice in record["offers"]}
        else:
            choices, previews = [LEAVE], {}
        return show_closed(
            route.theme_id, node_scene(route.theme_id, scene_id, choices, previews),
            self.listed(route, event, scene_id, choices),
        )

    @staticmethod
    def listed(route, event, scene_id, offered):
        """The options of a result page: those offered, and those whose collapse gate is not met."""
        current = route.player_data["rlv2"]["current"]
        collapse_gate = theme_of(route.theme_id).nodes.sacrifice.collapse_gate
        results = (*event["swaps"].values(), *event["tiers"].values())
        offers = next((offers for result, offers in results if result == scene_id), ())
        return [
            choice for choice, _, gate in offers
            if choice in offered or not gate_open(current, gate, collapse_gate)
        ]

    @staticmethod
    def picked(record, choice, with_rolls):
        """(item id, count) pairs of a result choice; rolls only count once the player has taken the choice."""
        entry = record["picks"][choice]
        rewards = [tuple(pair) for pair in entry["shown"]]
        if with_rolls and entry["roll"] is not None and entry["roll"][1] > 0:
            rewards.append(tuple(entry["roll"]))
        return rewards

    def rewards(self, route, scene_id, choice_id, record):
        event = self.event(route, scene_id)
        if scene_id == _enter(scene_id):
            return fixed_items(event["enter"][choice_id]) if choice_id in event["enter"] else []
        if "result" in record and scene_id == record["result"] and choice_id in record["offers"]:
            return self.picked(record, choice_id, True)
        return []

    def costs(self, route, scene_id, choice_id, record):
        return []

    def chosen(self, route, record, scene_id, choice_id):
        event = self.event(route, scene_id)
        if scene_id != _enter(scene_id) or choice_id != event["pay"]:
            return None
        return {
            "index": "e_8", "type": "SACRIFICE",
            "content": {"sacrifice": {"type": "RELIC", "cost": 0, "priceId": None, "_choiceId": choice_id}},
        }

    def swappable(self, route, relic_id):
        items = roguelike_theme(route.theme_id)["items"]
        if relic_id not in items:
            return None
        entry = items[relic_id]
        if not entry["canSacrifice"] or entry["type"] not in SWAPPABLE_TYPES:
            return None
        return "low" if entry["subType"] == "CURSE" else TIER_OF_RARITY.get(entry["rarity"])

    def sacrifice(self, route, pending, choice, leave):
        """Resolve /rlv2/sacrificeChoice: leave goes back to the first scene, a relic key is handed over."""
        current = route.player_data["rlv2"]["current"]
        content = pending["content"]["sacrifice"]
        node = route.get_current_node()
        enter = node["realContent"]["scene"] if "realContent" in node else None
        events, _ = _events()
        if enter not in events or content["type"] != "RELIC":
            return route.refuse_node_choice()
        owner, event = events[enter]
        if leave or choice in (None, ""):
            route.show_story_scene(enter)
            return None
        relics = current["inventory"]["relic"]
        if not isinstance(choice, str) or choice not in relics:
            return route.refuse_node_choice()
        given = relics[choice]["id"]
        tier = self.swappable(route, given)
        if tier is None:
            return route.refuse_node_choice()

        floor, node_id = route.node_record_key().split(":")
        rng = Random(f"{route.procedural_seed()}:sacrifice:{floor}:{node_id}:{given}")
        scene_id, offers = event["swaps"][given] if given in event["swaps"] else event["tiers"][tier]
        record = route.node_record(self, create=True)
        collapse_gate = owner.nodes.sacrifice.collapse_gate
        del relics[choice]
        picks, available = self.build_picks(route, current, offers, tier, given, rng, collapse_gate)
        if not available and given in event["swaps"]:
            scene_id, offers = event["tiers"][tier]
            picks, available = self.build_picks(route, current, offers, tier, given, rng, collapse_gate)
        record.update(given=given, tier=tier, result=scene_id, offers=available, picks=picks)
        record_roguelike_fact(route.player_data, "sacrifice", floor=int(floor), itemId=given, tier=tier)
        route.relic_sacrificed(current, given)
        route.show_story_scene(scene_id)
        return None

    def build_picks(self, route, current, offers, tier, given, rng, collapse_gate):
        theme = roguelike_theme(route.theme_id)
        pool = [
            (item_id, rarity) for item_id, rarity in available_run_relics(
                theme, current["inventory"], grade=current["game"]["modeGrade"],
            )
            if item_id != given
        ]
        owned = {entry["id"] for _, entry in current["inventory"]["relic"]}
        picks, available, taken = {}, [], set()
        for choice, specs, gate in offers:
            if not gate_open(current, gate, collapse_gate):
                continue
            entry = {"shown": [], "roll": None}
            complete = True
            for spec in specs:
                if spec[0] == "relic":
                    wanted = RARITY_OF_TIER.get(spec[1])
                    left = [pair for pair in pool if pair[0] not in taken]
                    candidates = [pair for pair in left if pair[1] == wanted] or left
                    if not candidates:
                        complete = False
                        break
                    picked = draw_relics(rng, candidates, 1, economy("event.relic_rarity"))[0][0]
                    taken.add(picked)
                    entry["shown"].append([picked, 1])
                elif spec[0] == "item":
                    if theme["items"][spec[1]]["type"] == "RELIC" and spec[1] in owned:
                        complete = False
                        break
                    entry["shown"].append([spec[1], spec[2]])
                else:
                    counts, weights = zip(*spec[2])
                    entry["roll"] = [spec[1], rng.choices(counts, weights)[0]]
            if complete:
                picks[choice] = entry
                available.append(choice)
        return picks, available


SACRIFICE_NODES = SacrificeNodes()
