from random import Random

from .opening_roguelike import opening_roguelike_pending, opening_roguelike_theme, record_opening_roguelike_fact
from .opening_roguelike_items import available_run_relics
from .opening_roguelike_nodes import (
    NODE_KINDS,
    node_scene,
    normal_run,
    place_variable_cell,
    talent_unlocked,
    variable_cell_kind,
)


SACRIFICE_RECORDS = "sacrificeNodes"
LEAVE = "choice_leave"
# A relic's rarity picks the result scene; curses always count as low (PRTS 水月 风雨际会).
TIER_OF_RARITY = {"NORMAL": "low", "RARE": "mid", "SUPER_RARE": "high"}
RARITY_OF_TIER = {value: key for key, value in TIER_OF_RARITY.items()}
SWAPPABLE_TYPES = ("RELIC", "FEATURE")
FLOORS = (2, 3, 4)
CHAOS_GATE = 3


def relic(tier):
    return ("relic", tier)


def item(item_id, count):
    return ("item", item_id, count)


def roll(item_id, outcomes):
    """Outcome count -> weight; a count of 0 is a miss."""
    return ("roll", item_id, outcomes)


def offer(number, prefix, *specs, gate=None):
    return (f"{prefix}{number}", specs, gate)


# Each event: its theme, the talent that unlocks it, the pay choice, the other enter choices with their rewards
# (a gate of "chaos" needs Sami collapse level 3), the result scene and offers of each rarity tier, the swaps
# of single relics, and every scene that belongs to it. Offer lists and tiers follow the V079 choice tables;
# the tier of a scene follows the PRTS 事件一览 pages (水月 风雨际会, 萨米 低地市集 / 雪与木的笆篱, 萨卡兹 原初异途,
# 界园 会友). The table has no scene -> choices map, so the pairing of choices and result scenes is
# a reading of both pages (see N-N12).
MIZUKI = "choice_ro2_sacrifice_"
SAMI = "choice_ro3_sacrifice1_"
SAMI_A = "choice_ro3_sacrifice1a_"
SARKAZ = "choice_ro4_sacrifice1_"
YAN = "choice_ro5_sacrifice1_"
MIZUKI_MID = (offer(5, MIZUKI, relic("mid")), offer(6, MIZUKI, relic("mid")))
MIZUKI_HIGH = (offer(3, MIZUKI, relic("high")), offer(4, MIZUKI, relic("high")))
SARKAZ_SWAPS = {
    "rogue_4_relic_explore_4": ("scene_ro4_sacrifice1_12", (offer(10, SARKAZ, relic("any"), relic("any")),)),
    "rogue_4_relic_explore_9": (
        "scene_ro4_sacrifice1_17", (offer(13, SARKAZ, item("rogue_4_population", 8), relic("any")),),
    ),
    "rogue_4_relic_explore_2": (
        "scene_ro4_sacrifice1_6", (offer(7, SARKAZ, item("rogue_4_relic_explore_3", 1)),),
    ),
    "rogue_4_relic_explore_3": (
        "scene_ro4_sacrifice1_6", (offer(8, SARKAZ, item("rogue_4_relic_explore_2", 1)),),
    ),
    "rogue_4_relic_explore_6": (
        "scene_ro4_sacrifice1_6", (
            offer(7, SARKAZ, item("rogue_4_relic_explore_3", 1)), offer(8, SARKAZ, item("rogue_4_relic_explore_2", 1)),
        ),
    ),
}
YAN_SWAPS = {
    "rogue_5_relic_legacy_120": ("scene_ro5_sacrifice1_6", (offer(6, YAN, relic("any"), relic("any")),)),
}
EVENTS = {
    "scene_ro2_sacrifice_enter": {
        "theme": "rogue_2", "talent": "rogue_2_outbuff_3", "pay": MIZUKI + "1",
        "enter": {MIZUKI + "2": (item("rogue_2_hp", 4),)},
        "tiers": {
            "low": ("scene_ro2_sacrifice_2", MIZUKI_MID), "mid": ("scene_ro2_sacrifice_2", MIZUKI_MID),
            "high": ("scene_ro2_sacrifice_1", MIZUKI_HIGH),
        },
        "swaps": {},
        "scenes": tuple(f"scene_ro2_sacrifice_{number}" for number in range(1, 6)),
    },
    "scene_ro3_sacrifice1_enter": {
        "theme": "rogue_3", "talent": "rogue_3_outbuff_5", "pay": SAMI + "1", "enter": {SAMI + "5": ()},
        "tiers": {
            "low": ("scene_ro3_sacrifice1_1", (
                offer(2, SAMI, relic("low")), offer(3, SAMI, item("rogue_3_hp", 4), gate="chaos"),
                offer(4, SAMI, item("rogue_3_gold", 6), gate="chaos"),
            )),
            "mid": ("scene_ro3_sacrifice1_2", (
                offer(6, SAMI, relic("mid")), offer(7, SAMI, item("rogue_3_hp", 6), gate="chaos"),
                offer(8, SAMI, item("rogue_3_gold", 8), gate="chaos"),
            )),
            "high": ("scene_ro3_sacrifice1_3", (
                offer(9, SAMI, relic("high")), offer(10, SAMI, item("rogue_3_hp", 8), gate="chaos"),
                offer(11, SAMI, item("rogue_3_gold", 12), gate="chaos"),
            )),
        },
        "swaps": {},
        "scenes": ("scene_ro3_sacrifice1_enter", *(f"scene_ro3_sacrifice1_{number}" for number in (1, 2, 3, 4, 5))),
    },
    "scene_ro3_sacrifice1a_enter": {
        "theme": "rogue_3", "talent": "rogue_3_outbuff_5", "pay": SAMI_A + "1", "enter": {SAMI_A + "5": ()},
        "tiers": {
            "low": ("scene_ro3_sacrifice1a_1", (
                offer(2, SAMI_A, relic("low")),
                offer(3, SAMI_A, roll("rogue_3_hp", ((3, 1), (5, 1))), gate="chaos"),
                offer(4, SAMI_A, roll("rogue_3_gold", ((9, 7), (0, 3))), gate="chaos"),
            )),
            "mid": ("scene_ro3_sacrifice1a_2", (
                offer(6, SAMI_A, relic("mid")),
                offer(7, SAMI_A, roll("rogue_3_hp", ((4, 1), (8, 1))), gate="chaos"),
                offer(8, SAMI_A, roll("rogue_3_gold", ((16, 1), (0, 1))), gate="chaos"),
            )),
            "high": ("scene_ro3_sacrifice1a_3", (
                offer(9, SAMI_A, relic("high")),
                offer(10, SAMI_A, roll("rogue_3_hp", ((1, 1), (12, 1))), gate="chaos"),
                offer(11, SAMI_A, roll("rogue_3_gold", ((30, 15), (0, 85))), gate="chaos"),
            )),
        },
        "swaps": {},
        "scenes": (
            "scene_ro3_sacrifice1a_enter", *(f"scene_ro3_sacrifice1a_{number}" for number in (1, 2, 3, 4, 5)),
        ),
    },
    "scene_ro4_sacrifice1_enter": {
        "theme": "rogue_4", "talent": "rogue_4_outbuff_9", "pay": SARKAZ + "1", "enter": {SARKAZ + "3": ()},
        "tiers": {
            "low": ("scene_ro4_sacrifice1_1", (offer(4, SARKAZ, relic("low")),)),
            "mid": ("scene_ro4_sacrifice1_2", (offer(5, SARKAZ, relic("mid")),)),
            "high": ("scene_ro4_sacrifice1_3", (offer(6, SARKAZ, relic("high")),)),
        },
        "swaps": SARKAZ_SWAPS,
        "scenes": (
            "scene_ro4_sacrifice1_enter",
            *(f"scene_ro4_sacrifice1_{number}" for number in (1, 2, 3, 4, 6, 7, 8, 11, 12, 13, 17, 18)),
        ),
    },
    "scene_ro5_sacrifice1_enter": {
        "theme": "rogue_5", "talent": None, "pay": YAN + "1", "enter": {YAN + "5": ()},
        "tiers": {
            "low": ("scene_ro5_sacrifice1_2", (offer(2, YAN, relic("low")),)),
            "mid": ("scene_ro5_sacrifice1_3", (offer(3, YAN, relic("mid")),)),
            "high": ("scene_ro5_sacrifice1_4", (offer(4, YAN, relic("high")),)),
        },
        "swaps": YAN_SWAPS,
        "scenes": (
            "scene_ro5_sacrifice1_enter", *(f"scene_ro5_sacrifice1_{number}" for number in (1, 2, 3, 4, 5, 6, 8)),
        ),
    },
}
SCENE_EVENTS = {scene: enter for enter, event in EVENTS.items() for scene in (enter, *event["scenes"])}
THEME_EVENTS = {}
for enter_scene_id, definition in EVENTS.items():
    THEME_EVENTS.setdefault(definition["theme"], []).append(enter_scene_id)


def fixed_items(specs):
    return [(spec[1], spec[2]) for spec in specs if spec[0] == "item"]


def collapse_level(current):
    module = current["module"]
    return module["chaos"]["level"] if "chaos" in module else 0


def gate_open(current, gate):
    return gate is None or collapse_level(current) >= CHAOS_GATE


class SacrificeNodes:
    """SACRIFICE content: hand over one relic through /rlv2/sacrificeChoice and take a reward by its rarity."""

    kind = "SACRIFICE"
    bucket = SACRIFICE_RECORDS

    def content(self, route):
        if route.theme_id not in THEME_EVENTS or not normal_run(route):
            return None
        return route.theme_id

    def offers(self, route, floor):
        theme = self.content(route)
        if theme is None or floor not in FLOORS:
            return False
        talent = EVENTS[THEME_EVENTS[theme][0]]["talent"]
        return talent is None or talent_unlocked(route, talent)

    def fixed(self, route, floor):
        return route.theme_id == "rogue_4" and floor == 3

    def event(self, route, scene_id):
        return EVENTS[SCENE_EVENTS[scene_id]]

    def owns(self, route, scene_id):
        theme = self.content(route)
        return theme is not None and scene_id in SCENE_EVENTS and EVENTS[SCENE_EVENTS[scene_id]]["theme"] == theme

    def enter_scene(self, route, rng):
        theme = self.content(route)
        return rng.choice(THEME_EVENTS[theme]) if theme is not None else None

    def place(self, route, zone, floor):
        drawn = variable_cell_kind(route, floor) == self.kind
        if self.content(route) is None or zone["id"] != f"zone_{floor}" or not drawn:
            return []
        scene = self.enter_scene(route, Random(f"{route.procedural_seed()}:sacrifice-scene:{floor}"))
        node = place_variable_cell(zone, route.get_node_idx, NODE_KINDS[self.kind], scene)
        return [node["index"]] if node is not None else []

    def scene(self, route, scene_id, record):
        current = route.player_data["rlv2"]["current"]
        event = self.event(route, scene_id)
        if scene_id == SCENE_EVENTS[scene_id]:
            leaves = list(event["enter"])
            choices = [event["pay"], *leaves]
            previews = {choice: fixed_items(event["enter"][choice]) for choice in leaves}
        elif "result" in record and scene_id == record["result"]:
            choices = list(record["offers"])
            previews = {choice: self.picked(record, choice, False) for choice in choices}
        else:
            choices, previews = [LEAVE], {}
        return node_scene(route.theme_id, scene_id, choices, previews)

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
        if scene_id == SCENE_EVENTS[scene_id]:
            return fixed_items(event["enter"][choice_id]) if choice_id in event["enter"] else []
        if "result" in record and scene_id == record["result"] and choice_id in record["offers"]:
            return self.picked(record, choice_id, True)
        return []

    def costs(self, route, scene_id, choice_id, record):
        return []

    def chosen(self, route, record, scene_id, choice_id):
        event = self.event(route, scene_id)
        if scene_id != SCENE_EVENTS[scene_id] or choice_id != event["pay"]:
            return None
        return {
            "index": "e_8", "type": "SACRIFICE",
            "content": {"sacrifice": {"type": "RELIC", "cost": 0, "priceId": None, "_choiceId": choice_id}},
        }

    def swappable(self, route, relic_id):
        items = opening_roguelike_theme(route.theme_id)["items"]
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
        if enter not in EVENTS or content["type"] != "RELIC":
            return route.refuse_node_choice()
        event = EVENTS[enter]
        if leave or choice in (None, ""):
            route.show_opening_scene(enter)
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
        del relics[choice]
        picks, available = self.build_picks(route, current, offers, tier, given, rng)
        if not available and given in event["swaps"]:
            scene_id, offers = event["tiers"][tier]
            picks, available = self.build_picks(route, current, offers, tier, given, rng)
        record.update(given=given, tier=tier, result=scene_id, offers=available, picks=picks)
        record_opening_roguelike_fact(route.player_data, "sacrifice", floor=int(floor), itemId=given, tier=tier)
        route.show_opening_scene(scene_id)
        return None

    def build_picks(self, route, current, offers, tier, given, rng):
        theme = opening_roguelike_theme(route.theme_id)
        pool = [
            (item_id, rarity) for item_id, rarity in available_run_relics(
                theme, current["inventory"], grade=current["game"]["modeGrade"],
            )
            if item_id != given
        ]
        owned = {entry["id"] for _, entry in current["inventory"]["relic"]}
        picks, available, taken = {}, [], set()
        for choice, specs, gate in offers:
            if not gate_open(current, gate):
                continue
            entry = {"shown": [], "roll": None}
            complete = True
            for spec in specs:
                if spec[0] == "relic":
                    wanted = RARITY_OF_TIER.get(spec[1])
                    candidates = [item_id for item_id, rarity in pool if item_id not in taken and rarity == wanted]
                    candidates = candidates or [item_id for item_id, _ in pool if item_id not in taken]
                    if not candidates:
                        complete = False
                        break
                    picked = rng.choice(candidates)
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
