from random import Random

from ..run_economy import economy
from . import theme_of
from .game import (
    RUN_PROGRESS,
    roguelike_pending,
    roguelike_theme,
    record_roguelike_fact,
)
from .nodes import (
    NODE_KINDS,
    DrawnNodes,
    node_scene,
    normal_run,
    place_variable_cell,
    node_unlocked,
    talent_unlocked,
    variable_cell_kind,
)


EXPEDITION_RECORDS = "expeditionNodes"
# Run progress: the char being sent from a hosted node, and the dispatched chars with their floor and node.
HOSTED_EXPEDITION = "hostedExpedition"
EXPEDITION_RUN = "expedition"
EXPEDITION_UNCONFIRMED = "expeditionUnconfirmed"
LEAVE = "choice_leave"
# The client reads the returned chars from troop.expeditionReturn.char.
RETURN_CHARS = "char"
HIRED_TYPE = "MERCENARY"


def sendable_operators(troop):
    """The operators the client lets the player send ahead: all but the hired ones and those away."""
    away = set(troop["expedition"].copy())
    return [inst for inst, char in troop["chars"] if char["type"] != HIRED_TYPE and inst not in away]


def return_report_chars(report):
    """The char entries of a return report, also for one stored under the old key."""
    return report[RETURN_CHARS] if RETURN_CHARS in report else report["charList"]


def merged_return_report(report, entries, rewards):
    """A return report holding the pending one, if any, plus the new char entries and rewards.

    The instId of a reward is the operator who brought it; the client names it on that operator's page only.
    """
    chars, owed = [], []
    if report is not None:
        chars = [
            {key: entry[key] for key in ("instId", "isUpgrade", "isCure", "isCandle")}
            for entry in return_report_chars(report).copy()
        ]
        owed = [{key: entry[key] for key in ("id", "count", "instId")} for entry in report["rewards"].copy()]
    return {RETURN_CHARS: [*chars, *entries], "rewards": [*owed, *rewards]}


class ExpeditionNodes(DrawnNodes):
    """EXPEDITION content: send one recruited char ahead and take the return at the start of the next floor."""

    kind = "EXPEDITION"
    bucket = EXPEDITION_RECORDS

    def content(self, route):
        event = theme_of(route.theme_id).nodes.expedition
        return event if event is not None and normal_run(route) else None

    def room(self, route, floor):
        event = self.content(route)
        return super().room(route, floor) if event is not None and node_unlocked(route, event["talent"]) else 0

    def offers(self, route, floor):
        event = self.content(route)
        return event is not None and floor in economy("scout.floors") and node_unlocked(route, event["talent"])

    def fixed(self, route, floor):
        return False

    def owns(self, route, scene_id):
        event = theme_of(route.theme_id).nodes.expedition
        return event is not None and scene_id in event["scenes"] and normal_run(route)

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
        return sendable_operators(route.player_data["rlv2"]["current"]["troop"])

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
        pending = roguelike_pending(current, "EXPEDITION")
        if (
            event is None or pending is None or state["key"] != route.node_record_key()
            or pending["content"]["expedition"]["_choiceId"] != state["choice"]
        ):
            return route.refuse_node_choice()
        if leave or choice in (None, ""):
            del progress[HOSTED_EXPEDITION]
            route.show_story_scene(event["enter"])
            return None
        if not isinstance(choice, str) or choice not in self.sendable(route):
            return route.refuse_node_choice()

        route.node_record(self, create=True)["sent"] = choice
        self.send(route, current, choice)
        del progress[HOSTED_EXPEDITION]
        route.show_story_scene(roguelike_theme(route.theme_id)["choices"][state["choice"]]["nextSceneId"])
        return None

    def send(self, route, current, inst_id):
        """The operator leaves the node the player is on, to be back at the start of the next floor."""
        troop, progress = current["troop"], route.player_data.extra_save.save_obj[RUN_PROGRESS]
        # A side floor has a number of its own, but the return counts the floors.
        floor = route.logical_floor(current["player"]["cursor"]["zone"])
        node_id = route.node_record_key().split(":")[1]
        troop["expedition"] = [*troop["expedition"].copy(), inst_id]
        progress.setdefault(EXPEDITION_RUN, {}).setdefault("away", [])
        progress[EXPEDITION_RUN]["away"] = [
            *progress[EXPEDITION_RUN]["away"], {"charInstId": inst_id, "floor": floor, "nodeId": node_id},
        ]
        route.record_node_fact("expedition_depart", charInstId=inst_id)

    def return_rewards(self, route, current, inst_id, floor):
        theme = route.theme_id
        items = roguelike_theme(theme)["items"]
        event = theme_of(theme).nodes.expedition
        if event is None:
            raise KeyError(theme)
        wanted = [list(pair) for pair in (*economy("scout.return").items(), *event["return_fixed"])]
        if "thought_return" in event:
            rng = Random(f"{route.procedural_seed()}:expedition-return:{floor}:{inst_id}")
            wanted.append([rng.choice(route.expedition_thought_pool()), 1])
            talent, bonus = event["thought_return"]
            if talent_unlocked(route, talent):
                wanted.append(list(bonus))
        wanted.extend(route.scout_extras(current, floor, inst_id))
        return [{"id": item_id, "count": count, "type": items[item_id]["type"]} for item_id, count in wanted]

    def return_expeditions(self, route, current, *, everyone=False):
        """At the start of a new floor, bring back the chars sent on an earlier one with their rewards.

        everyone: those sent on this floor too.
        """
        progress = route.player_data.extra_save.save_obj[RUN_PROGRESS]
        if EXPEDITION_RUN not in progress:
            return
        floor = route.logical_floor(current["player"]["cursor"]["zone"])
        away = progress[EXPEDITION_RUN]["away"].copy()
        due = [entry for entry in away if everyone or floor > entry["floor"]]
        if not due:
            return
        troop = current["troop"]
        returned = {entry["charInstId"] for entry in due}
        troop["expedition"] = [inst for inst in troop["expedition"].copy() if inst not in returned]
        progress[EXPEDITION_RUN]["away"] = [entry for entry in away if entry not in due]
        char_list, rewards = [], []
        for entry in due:
            inst_id = entry["charInstId"]
            # A saved candle return applies the theme's expedition effect.
            candle = "candle" in entry
            char_list.append({
                "instId": inst_id, "isUpgrade": route.promote_returned(current, inst_id),
                "isCure": route.cure_returned(current, inst_id), "isCandle": candle,
            })
            if candle:
                route.return_expedition_candle(current, inst_id)
            for reward in () if candle else self.return_rewards(route, current, inst_id, entry["floor"]):
                route.credit_node_reward(current, reward, "expedition")
                rewards.append({"id": reward["id"], "count": reward["count"], "instId": inst_id})
                record_roguelike_fact(
                    route.player_data, "item_gain", itemId=reward["id"], count=reward["count"], source="expedition",
                )
            record_roguelike_fact(route.player_data, "expedition_return", floor=floor, charInstId=inst_id)
        troop["expeditionReturn"] = merged_return_report(troop["expeditionReturn"], char_list, rewards)
        troop["hasExpeditionReturn"] = True
        progress[EXPEDITION_UNCONFIRMED] = True


EXPEDITION_NODES = ExpeditionNodes()
