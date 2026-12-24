from random import Random

from .opening_roguelike import (
    RUN_PROGRESS,
    opening_roguelike_pending,
    opening_roguelike_theme,
    record_opening_roguelike_fact,
)
from .opening_roguelike_nodes import (
    NODE_KINDS,
    node_scene,
    normal_run,
    place_variable_cell,
    talent_unlocked,
    variable_cell_kind,
)
from .opening_roguelike_route import theme_module


EXPEDITION_RECORDS = "expeditionNodes"
# Run progress: the char being sent from a hosted node, and the dispatched chars with their floor and node.
HOSTED_EXPEDITION = "hostedExpedition"
EXPEDITION_RUN = "expedition"
EXPEDITION_UNCONFIRMED = "expeditionUnconfirmed"
LEAVE = "choice_leave"
FLOORS = (2, 3, 4)
# The client reads the returned chars from troop.expeditionReturn.char.
RETURN_CHARS = "char"
SENDABLE_TYPES = ("NORMAL", "FREE")
# Table choices of the scout scenes; the Sami and Yan scenes have more options that belong to their routes.
EVENTS = {
    "rogue_2": {
        "enter": "scene_ro2_expedition_enter", "talent": "rogue_2_outbuff_4",
        "depart": "choice_ro2_expedition_1", "stay": ("choice_ro2_expedition_2", "rogue_2_population", 3),
        "scenes": ("scene_ro2_expedition_enter", "scene_ro2_expedition_1", "scene_ro2_expedition_2"),
    },
    "rogue_3": {
        "enter": "scene_ro3_scout_enter", "talent": "rogue_3_outbuff_7",
        "depart": "choice_ro3_scout_1", "stay": ("choice_ro3_scout_2", "rogue_3_population", 2),
        "scenes": ("scene_ro3_scout_enter", "scene_ro3_scout_2", "scene_ro3_scout_3"),
    },
    "rogue_4": {
        "enter": "scene_ro4_scout_enter", "talent": "rogue_4_outbuff_8",
        "depart": "choice_ro4_scout_1", "stay": ("choice_ro4_scout_2", "rogue_4_population", 2),
        "scenes": ("scene_ro4_scout_enter", "scene_ro4_scout_1", "scene_ro4_scout_2"),
    },
    "rogue_5": {
        "enter": "scene_ro5_scout_enter", "talent": "rogue_5_outbuff_7",
        "depart": "choice_ro5_scout_1", "stay": ("choice_ro5_scout_2", "rogue_5_population", 2),
        "scenes": ("scene_ro5_scout_enter", "scene_ro5_scout_1", "scene_ro5_scout_2"),
    },
}
SCENE_THEMES = {scene: theme for theme, event in EVENTS.items() for scene in event["scenes"]}
# Sarkaz: 先行一步节点派遣的队员可以带回1个构想 (rogue_4_outbuff_23)
IDEA_TALENT = "rogue_4_outbuff_23"
IDEA = "rogue_4_fragment_I_1"
# Return rewards per sent char (PRTS 水月/萨米/萨卡兹/界园 事件节点: 酬劳, +1 抗干扰指数, 思绪, 源石锭和票券);
# only the Sami one has a printed amount, the others are local defaults (O4).
RETURN_FIXED = {
    "rogue_2": (("rogue_2_gold", 10),),
    "rogue_3": (("rogue_3_vision", 1),),
    "rogue_4": (),
    "rogue_5": (("rogue_5_gold", 6), ("rogue_5_divinationkit", 1)),
}


def thought_pool():
    """Plain thoughts (non-alchemy fragments of the wish and inspiration types) a Sarkaz expedition may bring."""
    items = opening_roguelike_theme("rogue_4")["items"]
    data = theme_module("rogue_4", "fragment")["fragmentData"]
    return sorted(
        key for key, entry in data if entry["type"] in ("WISH", "INSPIRATION") and items[key]["rarity"] == "NORMAL"
    )


def return_report_chars(report):
    """The char entries of a return report, also for one stored under the old key."""
    return report[RETURN_CHARS] if RETURN_CHARS in report else report["charList"]


def merged_return_report(report, entries, rewards):
    """A return report holding the pending one, if any, plus the new char entries and rewards."""
    chars, owed = [], []
    if report is not None:
        chars = [
            {key: entry[key] for key in ("instId", "isUpgrade", "isCure", "isCandle")}
            for entry in return_report_chars(report).copy()
        ]
        owed = [{key: entry[key] for key in ("id", "count", "instId")} for entry in report["rewards"].copy()]
    return {RETURN_CHARS: [*chars, *entries], "rewards": [*owed, *rewards]}


class ExpeditionNodes:
    """EXPEDITION content: send one recruited char ahead and take the return at the start of the next floor."""

    kind = "EXPEDITION"
    bucket = EXPEDITION_RECORDS

    def content(self, route):
        if route.theme_id not in EVENTS or not normal_run(route):
            return None
        return EVENTS[route.theme_id]

    def offers(self, route, floor):
        event = self.content(route)
        return event is not None and floor in FLOORS and talent_unlocked(route, event["talent"])

    def fixed(self, route, floor):
        return False

    def owns(self, route, scene_id):
        return SCENE_THEMES.get(scene_id) == route.theme_id and self.content(route) is not None

    def enter_scene(self, route, rng):
        event = self.content(route)
        return event["enter"] if event is not None else None

    def place(self, route, zone, floor):
        drawn = variable_cell_kind(route, floor) == self.kind
        if self.content(route) is None or zone["id"] != f"zone_{floor}" or not drawn:
            return []
        node = place_variable_cell(zone, route.get_node_idx, NODE_KINDS[self.kind], self.enter_scene(route, None))
        return [node["index"]] if node is not None else []

    def sendable(self, route):
        troop = route.player_data["rlv2"]["current"]["troop"]
        away = set(troop["expedition"].copy())
        return [inst for inst, char in troop["chars"] if char["type"] in SENDABLE_TYPES and inst not in away]

    def scene(self, route, scene_id, record):
        event = self.content(route)
        if scene_id != event["enter"]:
            return node_scene(route.theme_id, scene_id, [LEAVE])
        choices = [event["stay"][0]]
        if self.sendable(route):
            choices.insert(0, event["depart"])
        return node_scene(route.theme_id, scene_id, choices, {event["stay"][0]: [event["stay"][1:]]})

    def rewards(self, route, scene_id, choice_id, record):
        event = self.content(route)
        return [event["stay"][1:]] if scene_id == event["enter"] and choice_id == event["stay"][0] else []

    def costs(self, route, scene_id, choice_id, record):
        return []

    def chosen(self, route, record, scene_id, choice_id):
        event = self.content(route)
        if scene_id != event["enter"] or choice_id != event["depart"]:
            return None
        route.player_data.extra_save.save_obj[RUN_PROGRESS][HOSTED_EXPEDITION] = {
            "key": route.node_record_key(), "choice": choice_id,
        }
        return {
            "index": "e_8", "type": "EXPEDITION",
            "content": {"expedition": {"type": "NORMAL", "cost": 0, "priceId": None, "_choiceId": choice_id}},
        }

    def depart(self, route, choice, leave):
        """Resolve /rlv2/expeditionChoice of a hosted node: leave goes back to the first scene, an instId sends it."""
        current = route.player_data["rlv2"]["current"]
        progress = route.player_data.extra_save.save_obj[RUN_PROGRESS]
        state = progress[HOSTED_EXPEDITION]
        event = self.content(route)
        pending = opening_roguelike_pending(current, "EXPEDITION")
        if (
            event is None or pending is None or state["key"] != route.node_record_key()
            or pending["content"]["expedition"]["_choiceId"] != state["choice"]
        ):
            return route.refuse_node_choice()
        if leave or choice in (None, ""):
            del progress[HOSTED_EXPEDITION]
            route.show_opening_scene(event["enter"])
            return None
        if not isinstance(choice, str) or choice not in self.sendable(route):
            return route.refuse_node_choice()

        troop = current["troop"]
        floor, node_id = state["key"].split(":")
        troop["expedition"] = [*troop["expedition"].copy(), choice]
        progress.setdefault(EXPEDITION_RUN, {}).setdefault("away", [])
        progress[EXPEDITION_RUN]["away"] = [
            *progress[EXPEDITION_RUN]["away"], {"charInstId": choice, "floor": int(floor), "nodeId": node_id},
        ]
        route.node_record(self, create=True)["sent"] = choice
        route.record_node_fact("expedition_depart", charInstId=choice)
        del progress[HOSTED_EXPEDITION]
        route.show_opening_scene(opening_roguelike_theme(route.theme_id)["choices"][state["choice"]]["nextSceneId"])
        return None

    def return_rewards(self, route, current, inst_id, floor):
        theme = route.theme_id
        items = opening_roguelike_theme(theme)["items"]
        wanted = [list(pair) for pair in RETURN_FIXED[theme]]
        if theme == "rogue_4":
            rng = Random(f"{route.procedural_seed()}:expedition-return:{floor}:{inst_id}")
            wanted.append([rng.choice(thought_pool()), 1])
            if talent_unlocked(route, IDEA_TALENT):
                wanted.append([IDEA, 1])
        return [{"id": item_id, "count": count, "type": items[item_id]["type"]} for item_id, count in wanted]

    def return_expeditions(self, route, current):
        """At the start of a new floor, bring back the chars sent on an earlier one with their rewards."""
        progress = route.player_data.extra_save.save_obj[RUN_PROGRESS]
        if EXPEDITION_RUN not in progress:
            return
        floor = route.logical_floor(current["player"]["cursor"]["zone"])
        away = progress[EXPEDITION_RUN]["away"].copy()
        due = [entry for entry in away if floor > entry["floor"]]
        if not due:
            return
        troop = current["troop"]
        returned = {entry["charInstId"] for entry in due}
        troop["expedition"] = [inst for inst in troop["expedition"].copy() if inst not in returned]
        progress[EXPEDITION_RUN]["away"] = [entry for entry in away if entry["floor"] >= floor]
        char_list, rewards = [], []
        for entry in due:
            inst_id = entry["charInstId"]
            # A char the Yan agent squad sent to be lit comes back with the candle instead of the pay.
            candle = "candle" in entry
            char_list.append({"instId": inst_id, "isUpgrade": False, "isCure": False, "isCandle": candle})
            if candle:
                route.yan_light_candle(current, inst_id, "scout_return")
            for reward in () if candle else self.return_rewards(route, current, inst_id, entry["floor"]):
                route.credit_node_reward(current, reward, "expedition")
                inst = reward["instId"] if "instId" in reward else ""
                rewards.append({"id": reward["id"], "count": reward["count"], "instId": inst})
                record_opening_roguelike_fact(
                    route.player_data, "item_gain", itemId=reward["id"], count=reward["count"], source="expedition",
                )
            record_opening_roguelike_fact(route.player_data, "expedition_return", floor=floor, charInstId=inst_id)
        troop["expeditionReturn"] = merged_return_report(troop["expeditionReturn"], char_list, rewards)
        troop["hasExpeditionReturn"] = True
        progress[EXPEDITION_UNCONFIRMED] = True


EXPEDITION_NODES = ExpeditionNodes()
