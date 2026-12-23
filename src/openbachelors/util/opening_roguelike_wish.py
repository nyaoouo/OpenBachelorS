from random import Random

from ..const.filepath import ROGUELIKE_TOPIC_TABLE
from .const_json_loader import const_json_loader
from .opening_roguelike import (
    RUN_PROGRESS,
    opening_roguelike_pending,
    opening_roguelike_theme,
    record_opening_roguelike_fact,
)
from .opening_roguelike_items import available_run_relics
from .opening_roguelike_nodes import HOSTED_DICE, NODE_KINDS, node_scene, normal_run, place_end_column_node, place_node
from .opening_roguelike_theme_routes import water_dice_definition
from .run_random import randint


WISH_RECORDS = "wishNodes"
DICE_GROUP = "rogue_2_dicegroup_8"
INSIGHT_TALENT = "rogue_2_outbuff_45"
MIZUKI_EXTRA_BANDS = frozenset(f"rogue_2_band_{number}" for number in range(15, 19))
LEAVE = "choice_leave"
# Every option of a wish scene, in table order; a pick is fixed for all of them when the scene is first built.
ENTER = {"rogue_2": "scene_ro2_wish_enter", "rogue_3": "scene_ro3_chest_enter", "rogue_4": "scene_ro4_chest_enter"}
RESULT = {"rogue_2": "scene_ro2_wish_1", "rogue_3": "scene_ro3_chest_1", "rogue_4": "scene_ro4_chest_1"}
OPTIONS = {
    "rogue_2": ("choice_ro2_wish_1", "choice_ro2_wish_2", "choice_ro2_wish_4"),
    "rogue_3": tuple(f"choice_ro3_chest_{number}" for number in range(1, 5)),
    "rogue_4": tuple(f"choice_ro4_chest_{number}" for number in range(1, 5)),
}
# PRTS 事件一览 (消失的习俗): the first option is a rare relic; the third needs a 物尽其用 squad.
RARE_OPTION = "choice_ro2_wish_1"
CLOVER = {"rogue_3": "rogue_3_relic_legacy_60", "rogue_4": "rogue_4_relic_legacy_55"}
BELL = "rogue_4_relic_explore_5"
FLOORS = {"rogue_2": (2, 4), "rogue_3": (2, 4), "rogue_4": (4,)}
# Handlers of themes whose wish scenes are a chain of their own; each provides the content methods below.
THEME_WISH = {}


def owned_relics(current):
    return {item["id"] for _, item in current["inventory"]["relic"]}


def wish_event(roll):
    rows = const_json_loader[ROGUELIKE_TOPIC_TABLE]["modules"]["rogue_2"]["dice"]["diceEvents"]
    return min(
        (row for _, row in rows if row["diceGroupId"] == DICE_GROUP and row["dicePointMax"] >= roll),
        key=lambda row: row["dicePointMax"],
    )


class WishNodes:
    """WISH content: Mizuki rolls a dice for the wished relic, Sami and Sarkaz hand it over directly."""

    kind = "WISH"
    bucket = WISH_RECORDS

    def content(self, route):
        if route.theme_id not in ENTER or not normal_run(route):
            return None
        if route.theme_id == "rogue_2" and "dice" not in route.player_data["rlv2"]["current"]["module"]:
            return None
        return route.theme_id

    def owns(self, route, scene_id):
        handler = THEME_WISH.get(route.theme_id)
        if handler is not None:
            return handler.owns(route, scene_id)
        theme = self.content(route)
        return theme is not None and scene_id in (ENTER[theme], RESULT[theme])

    def enter_scene(self, route, rng):
        handler = THEME_WISH.get(route.theme_id)
        if handler is not None:
            return handler.enter_scene(route, rng)
        theme = self.content(route)
        return ENTER[theme] if theme is not None else None

    def place(self, route, zone, floor):
        handler = THEME_WISH.get(route.theme_id)
        if handler is not None:
            return handler.place(route, zone, floor)
        theme = self.content(route)
        if theme is None or floor not in FLOORS[theme] or zone["id"] != f"zone_{floor}":
            return []
        scene, wish = ENTER[theme], NODE_KINDS["WISH"]
        if theme != "rogue_4":
            node = place_end_column_node(zone, route.get_node_idx, wish, scene)
            return [node["index"]] if node is not None else []
        nodes = zone["nodes"]
        column = [node for node in nodes.values() if node["pos"]["x"] == 2 and node["next"]]
        feeders = sorted((node for node in nodes.values() if node["pos"]["x"] == 1), key=lambda node: node["pos"]["y"])
        taken = {node["pos"]["y"] for node in nodes.values() if node["pos"]["x"] == 2}
        row = next((y for y in range(4) if y not in taken), None)
        if not column or not feeders or row is None:
            return []
        node = place_node(zone, route.get_node_idx, 2, row, wish, scene, feeders[0], column[0])
        return [node["index"]] if node is not None else []

    def picks(self, route, record):
        """The relic behind each option, fixed when the scene is first built and kept in the node record."""
        if "picks" in record:
            return record["picks"]
        theme = route.theme_id
        current = route.player_data["rlv2"]["current"]
        floor, node_id = route.node_record_key().split(":")
        rng = Random(f"{route.procedural_seed()}:wish:{floor}:{node_id}")
        pool = available_run_relics(
            opening_roguelike_theme(theme), current["inventory"], grade=current["game"]["modeGrade"],
        )
        picks = {}
        for choice in OPTIONS[theme]:
            candidates = [item for item, rarity in pool if choice != RARE_OPTION or rarity != "NORMAL"]
            if candidates:
                picks[choice] = rng.choice(candidates)
                pool = [(item, rarity) for item, rarity in pool if item != picks[choice]]
        route.node_record(self, create=True)["picks"] = picks
        return picks

    def offer(self, route, picks):
        theme = route.theme_id
        current = route.player_data["rlv2"]["current"]
        owned = owned_relics(current)
        module = current["module"]
        vision = module["vision"]["value"] if "vision" in module else 0
        gates = {
            "rogue_2": {"choice_ro2_wish_4": not MIZUKI_EXTRA_BANDS.isdisjoint(owned)},
            "rogue_3": {
                "choice_ro3_chest_2": vision > 1, "choice_ro3_chest_3": vision > 3,
                "choice_ro3_chest_4": CLOVER["rogue_3"] in owned,
            },
            "rogue_4": {
                "choice_ro4_chest_2": CLOVER["rogue_4"] in owned, "choice_ro4_chest_3": BELL in owned,
            },
        }[theme]
        return [choice for choice in OPTIONS[theme] if choice in picks and gates.get(choice, True)]

    def scene(self, route, scene_id, record):
        handler = THEME_WISH.get(route.theme_id)
        if handler is not None:
            return handler.scene(route, scene_id, record)
        theme = route.theme_id
        picks = self.picks(route, record) if scene_id == ENTER[theme] else {}
        choices = (self.offer(route, picks) or [LEAVE]) if scene_id == ENTER[theme] else [LEAVE]
        previews = {choice: [(picks[choice], 1)] for choice in choices if choice in picks}
        return node_scene(theme, scene_id, choices, previews)

    def rewards(self, route, scene_id, choice_id, record):
        handler = THEME_WISH.get(route.theme_id)
        if handler is not None:
            return handler.rewards(route, scene_id, choice_id, record)
        if route.theme_id == "rogue_2" or scene_id != ENTER[route.theme_id] or choice_id not in record["picks"]:
            return []
        return [(record["picks"][choice_id], 1)]

    def costs(self, route, scene_id, choice_id, record):
        return []

    def chosen(self, route, record, scene_id, choice_id):
        handler = THEME_WISH.get(route.theme_id)
        if handler is not None:
            return handler.chosen(route, record, scene_id, choice_id)
        if route.theme_id != "rogue_2" or scene_id != ENTER["rogue_2"] or choice_id not in record["picks"]:
            return None
        progress = route.player_data.extra_save.save_obj[RUN_PROGRESS]
        state = {"kind": self.kind, "key": route.node_record_key(), "choice": choice_id, "rerolled": False}
        progress[HOSTED_DICE] = state
        return self.dice_pending(route, state)

    def dice_pending(self, route, state):
        current = route.player_data["rlv2"]["current"]
        roll = randint(1, water_dice_definition(current)["diceFaceCount"])
        event = wish_event(roll)
        unlocked = route.player_data["rlv2"]["outer"]["rogue_2"]["buff"]["unlocked"]
        can_reroll = (
            event["canReroll"] and not state["rerolled"] and INSIGHT_TALENT in unlocked and unlocked[INSIGHT_TALENT]
            and current["module"]["dice"]["count"] > 0
        )
        result = {"diceRoll": roll, "diceEventId": event["diceEventId"], "diceRuleGroupId": DICE_GROUP}
        return {
            "index": "e_10", "type": "DICE",
            "content": {"dice": {"result": result, "rerollCount": int(can_reroll)}},
        }

    def dice(self, route, state, action):
        """Resolve the pending wish dice: REROLL once (costs one die) or LEAVE with the result."""
        current = route.player_data["rlv2"]["current"]
        player = current["player"]
        pending = opening_roguelike_pending(current, "DICE")["content"]["dice"]
        if action == "REROLL":
            if not pending["rerollCount"] or current["module"]["dice"]["count"] < 1:
                return route.response.update(result=1, error="Unavailable Integrated Strategies reroll")
            current["module"]["dice"]["count"] -= 1
            state["rerolled"] = True
            player["pending"] = [self.dice_pending(route, state), *player["pending"].copy()[1:]]
            return None
        if action != "LEAVE":
            return route.response.update(result=1, error="Unknown Integrated Strategies dice action")

        result = pending["result"]
        event = wish_event(result["diceRoll"])
        record = route.node_record(self, create=True)
        wished = record["picks"][state["choice"]]
        floor, node_id = state["key"].split(":")
        rng = Random(f"{route.procedural_seed()}:wish-roll:{floor}:{node_id}:{result['diceRoll']}")
        pool = [item for item, _ in available_run_relics(
            opening_roguelike_theme(route.theme_id), current["inventory"], grade=current["game"]["modeGrade"],
        )]
        extra = [item for item in pool if item != wished]
        gained = []
        if event["diceResultClass"] == "BAD":
            gained = [rng.choice(extra)] if extra else []
        else:
            gained = [wished]
            if event["diceResultClass"] == "BEST" and extra:
                gained.append(rng.choice(extra))
        for relic in gained:
            route.add_run_relic(relic)
            record_opening_roguelike_fact(route.player_data, "item_gain", itemId=relic, count=1, source="scene")
        record_opening_roguelike_fact(
            route.player_data, "dice_resolve", floor=int(floor), roll=result["diceRoll"],
            groupId=DICE_GROUP, eventId=result["diceEventId"],
        )
        del route.player_data.extra_save.save_obj[RUN_PROGRESS][HOSTED_DICE]
        route.show_opening_scene(RESULT[route.theme_id])
        return None


WISH_NODES = WishNodes()
