"""rogue_2 水月与深蓝之树: what its 不期而遇 have beyond the shared engine: conditions, drawn options and dice."""
from random import Random

from ....const.filepath import CHARACTER_TABLE
from ....util.const_json_loader import const_json_loader
from ..game import RUN_PROGRESS, record_roguelike_fact, roguelike_pending
from ..incident import IncidentNodes, event_of
from ..nodes import HOSTED_DICE, register_host, register_season_content
from ..route import has_route_relic, put_scene
from ..scene import INCIDENT
from .battle import DICE_ITEM
from .dice import dice_spent, dice_table, die_event, roll_die
from .ending_4 import HEART
from .scene import WATER_HEART_SCENE


HYMN_SCENE = "scene_ro2_bossb3_enter"


class WaterIncidentNodes(IncidentNodes):
    """INCIDENT content; for the keys "when", "offers" and "checks" of a row see events.py."""

    def event(self, route, scene_id):
        return self.content(route)[event_of(scene_id)]

    def candidates(self, route, floor):
        incidents = self.content(route)
        return [
            enter for enter in super().candidates(route, floor)
            if "when" not in incidents[enter] or self.gate_open(route, incidents[enter]["when"])
        ]

    def gate_open(self, route, gate):
        if gate is not None and gate[0] == "any":
            return any(self.gate_open(route, each) for each in gate[1:])
        if gate is not None and gate[0] == "cannot_pay":
            current = route.player_data["rlv2"]["current"]
            return not all(route.can_pay(current, cost) for cost in route.node_items(gate[1]))
        if gate is not None and gate[0] == "unpromoted":
            characters = const_json_loader[CHARACTER_TABLE]
            chars = route.player_data["rlv2"]["current"]["troop"]["chars"]
            # Operators without a second promotion keep `upgradeLimited`.
            return gate[1] == any(
                char["upgradeLimited"] and len(characters[char["charId"]]["phases"]) >= 3 for _, char in chars
            )
        return super().gate_open(route, gate)

    def options(self, route, scene_id, record):
        entries = super().options(route, scene_id, record)
        offers = self.event(route, scene_id).get("offers", {})
        if scene_id not in offers:
            return entries
        least, most, always = offers[scene_id]
        tries = record["tries"] if "tries" in record else 0
        rng = Random(f"{route.procedural_seed()}:incident-shown:{route.node_record_key()}:{scene_id}:{tries}")
        drawn = [entry[0] for entry in entries if entry[0] not in always]
        shown = {*always, *rng.sample(drawn, rng.randint(least, most))}
        return tuple(entry for entry in entries if entry[0] in shown)

    def chosen(self, route, record, scene_id, choice_id):
        if choice_id not in self.event(route, scene_id).get("checks", {}):
            return super().chosen(route, record, scene_id, choice_id)
        current = route.player_data["rlv2"]["current"]
        group = dice_table()["diceChoices"][choice_id]
        roll, event = roll_die(current, group)
        paid = any(item_id == DICE_ITEM for item_id, _ in self.costs(route, scene_id, choice_id, record))
        route.player_data.extra_save.save_obj[RUN_PROGRESS][HOSTED_DICE] = {
            "kind": self.kind, "scene": scene_id, "choice": choice_id, "paid": paid,
        }
        return die_event({"diceRoll": roll, "diceEventId": event["diceEventId"], "diceRuleGroupId": group})

    def dice(self, route, state, action):
        """Resolve the die of a check, which cannot be thrown again."""
        if action != "LEAVE":
            return route.response.update(result=1, error="Unknown Integrated Strategies dice action")
        current, choice_id = route.player_data["rlv2"]["current"], state["choice"]
        result = roguelike_pending(current, "DICE")["content"]["dice"]["result"]
        good = dice_table()["diceEvents"][result["diceEventId"]]["diceResultClass"] == "GOOD"
        outcome = self.event(route, state["scene"])["checks"][choice_id][not good]
        record = route.node_record(self, create=True)
        record["tries"] = (record["tries"] if "tries" in record else 0) + 1
        key = f"{route.procedural_seed()}:incident-check:{route.node_record_key()}:{choice_id}:{record['tries']}"
        node, floor = route.get_current_node(), route.logical_floor(current["player"]["cursor"]["zone"])
        rewards = route.node_items(self.resolve(route, outcome.get("rewards", ()), key))
        for reward in rewards:
            route.grant_node_reward(current, node, reward, "incident")
            record_roguelike_fact(
                route.player_data, "item_gain", itemId=reward["id"], count=reward["count"], source="scene",
            )
        record_roguelike_fact(
            route.player_data, "dice_resolve", floor=floor, roll=result["diceRoll"],
            groupId=result["diceRuleGroupId"], eventId=result["diceEventId"], paid=state["paid"],
        )
        del route.player_data.extra_save.save_obj[RUN_PROGRESS][HOSTED_DICE]
        route.response["items"] = rewards
        return route.show_story_scene(outcome["next"])


INCIDENTS = WaterIncidentNodes()
register_season_content("rogue_2", INCIDENTS.kind, INCIDENTS)


def _shows(node, scene_id):
    return node.copy().get("realContent", {}).get("scene") == scene_id


def place_hymn(route, zone):
    """Host 深蓝之心 and put 赞歌 between it and the boss behind it.

    LOCAL: PRTS has it before the boss of floor V for whoever holds 深蓝之心, which our map gives only there.
    """
    nodes = zone["nodes"]
    heart = next((node for node in nodes.values() if _shows(node, WATER_HEART_SCENE)), None)
    if heart is None:
        return
    chain, line = [], heart["next"][0]
    while line is not None:
        chain.append(nodes.pop(route.get_node_idx(line["x"], line["y"])))
        line = chain[-1]["next"][0] if chain[-1]["next"] else None
    hymn_pos = dict(chain[0]["pos"])
    for node in chain:
        x, y = node["pos"]["x"] + 1, node["pos"]["y"]
        node.update(
            index=route.get_node_idx(x, y), pos={"x": x, "y": y},
            next=[{"x": step["x"] + 1, "y": step["y"]} for step in node["next"]],
        )
        nodes[node["index"]] = node
    index = route.get_node_idx(hymn_pos["x"], hymn_pos["y"])
    nodes[index] = {"index": index, "pos": hymn_pos, "next": [dict(chain[0]["pos"])]}
    put_scene(nodes[index], INCIDENT, HYMN_SCENE)
    for key in (heart["index"], index):
        register_host(route.player_data.extra_save.save_obj[RUN_PROGRESS], zone["index"], key, INCIDENTS.kind)


def replace_hymn(route, current, heart):
    """Whoever left 深蓝之心 alone finds another 不期而遇 of the floor in the place of 赞歌."""
    zone = current["player"]["cursor"]["zone"]
    place = heart["next"][0]
    node = current["map"]["zones"][str(zone)]["nodes"][route.get_node_idx(place["x"], place["y"])]
    pool = INCIDENTS.candidates(route, route.logical_floor(zone))
    if _shows(node, HYMN_SCENE) and pool:
        scene = Random(f"{route.procedural_seed()}:hymn-cell:{zone}").choice(pool)
        node["realContent"] = {"scene": scene}


class EventRoute:
    """What a run of rogue_2 does for these events."""

    def node_left(self, current, node):
        super().node_left(current, node)
        if _shows(node, WATER_HEART_SCENE) and not has_route_relic(current, HEART):
            replace_hymn(self, current, node)

    def place_floor_nodes(self, zone, floor):
        super().place_floor_nodes(zone, floor)
        place_hymn(self, zone)

    def hosted_dice(self):
        progress = self.player_data.extra_save.save_obj.get(RUN_PROGRESS, {})
        if HOSTED_DICE not in progress or progress[HOSTED_DICE]["kind"] != INCIDENTS.kind:
            return super().hosted_dice()
        INCIDENTS.dice(self, progress[HOSTED_DICE], self.request_json.get("choice"))
        return True

    def pay_node_cost(self, current, cost):
        super().pay_node_cost(current, cost)
        if cost["type"] == "DICE_POINT":
            dice_spent(self, current, cost["count"], "scene")

    def select_hosted_scene(self, content, scene_id):
        known = self.recruit_slots()
        super().select_hosted_scene(content, scene_id)
        self.surface_new_tickets(known, "SCENE")
