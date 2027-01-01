from random import Random

from ...const.filepath import ROGUELIKE_TOPIC_TABLE
from ...util.const_json_loader import const_json_loader
from ..run_economy import economy
from . import theme_of
from .game import (
    RUN_PROGRESS,
    roguelike_pending,
    roguelike_theme,
    record_roguelike_fact,
)
from .items import available_run_relics
from .nodes import HOSTED_DICE, NODE_KINDS, DrawnNodes, node_scene, normal_run, show_closed
from .relic_draw import draw_relics
from ...util.run_random import randint


WISH_RECORDS = "wishNodes"
LEAVE = "choice_leave"


def owned_relics(current):
    return {item["id"] for _, item in current["inventory"]["relic"]}


def wish_event(roll, theme_id, dice_group):
    rows = const_json_loader[ROGUELIKE_TOPIC_TABLE]["modules"][theme_id]["dice"]["diceEvents"]
    return min(
        (row for _, row in rows if row["diceGroupId"] == dice_group and row["dicePointMax"] >= roll),
        key=lambda row: row["dicePointMax"],
    )


class WishNodes(DrawnNodes):
    """WISH content: grant the chosen relic immediately or roll for it."""

    kind = "WISH"
    bucket = WISH_RECORDS

    def content(self, route):
        wish = theme_of(route.theme_id).nodes.wish
        if wish.enter is None or not normal_run(route):
            return None
        if wish.dice is not None and "dice" not in route.player_data["rlv2"]["current"]["module"]:
            return None
        return wish

    def owns(self, route, scene_id):
        wish = theme_of(route.theme_id).nodes.wish
        handler = wish.handler
        if handler is not None:
            return handler.owns(route, scene_id)
        content = self.content(route)
        return content is not None and scene_id in (content.enter, content.result)

    def enter_scene(self, route, rng):
        wish = theme_of(route.theme_id).nodes.wish
        handler = wish.handler
        if handler is not None:
            return handler.enter_scene(route, rng)
        content = self.content(route)
        return content.enter if content is not None else None

    def place(self, route, zone, floor):
        wish = theme_of(route.theme_id).nodes.wish
        handler = wish.handler
        if handler is not None:
            return handler.place(route, zone, floor)
        content = self.content(route)
        if content is None or floor not in economy("wish.floors") or zone["id"] != f"zone_{floor}":
            return []
        node = route.place_wish_node(zone, NODE_KINDS["WISH"], content.enter)
        return [node["index"]] if node is not None else []

    def picks(self, route, record):
        """The relic behind each option, fixed when the scene is first built and kept in the node record."""
        if "picks" in record:
            return record["picks"]
        picks = self.draw_picks(route, route.node_record_key())
        route.node_record(self, create=True)["picks"] = picks
        return picks

    def draw_picks(self, route, key):
        """The relic behind each option of the node with this record key."""
        theme = route.theme_id
        current = route.player_data["rlv2"]["current"]
        floor, node_id = key.split(":")
        rng = Random(f"{route.procedural_seed()}:wish:{floor}:{node_id}")
        pool = available_run_relics(
            roguelike_theme(theme), current["inventory"], grade=current["game"]["modeGrade"],
        )
        picks = {}
        wish = theme_of(theme).nodes.wish
        for choice in wish.options:
            candidates = [pair for pair in pool if choice != wish.rare_option or pair[1] != "NORMAL"]
            if candidates:
                picks[choice] = draw_relics(rng, candidates, 1, economy("wish.rarity"))[0][0]
                pool = [(item, rarity) for item, rarity in pool if item != picks[choice]]
        return picks

    def offer(self, route, picks):
        theme = route.theme_id
        current = route.player_data["rlv2"]["current"]
        owned = owned_relics(current)
        module = current["module"]
        vision = module["vision"]["value"] if "vision" in module else 0
        wish = theme_of(theme).nodes.wish
        gates = {choice: vision > value for choice, value in wish.vision_gates.items()}
        gates.update((choice, not relics.isdisjoint(owned)) for choice, relics in wish.relic_gates.items())
        return [choice for choice in wish.options if choice in picks and gates.get(choice, True)]

    def scene(self, route, scene_id, record):
        wish = theme_of(route.theme_id).nodes.wish
        handler = wish.handler
        if handler is not None:
            return handler.scene(route, scene_id, record)
        theme = route.theme_id
        picks = self.picks(route, record) if scene_id == wish.enter else {}
        choices = (self.offer(route, picks) or [LEAVE]) if scene_id == wish.enter else [LEAVE]
        previews = {choice: [(picks[choice], 1)] for choice in choices if choice in picks}
        return show_closed(theme, node_scene(theme, scene_id, choices, previews), [
            choice for choice in wish.options if choice in picks
        ])

    def rewards(self, route, scene_id, choice_id, record):
        wish = theme_of(route.theme_id).nodes.wish
        handler = wish.handler
        if handler is not None:
            return handler.rewards(route, scene_id, choice_id, record)
        if wish.dice is not None or scene_id != wish.enter or choice_id not in record["picks"]:
            return []
        return [(record["picks"][choice_id], 1)]

    def costs(self, route, scene_id, choice_id, record):
        return []

    def chosen(self, route, record, scene_id, choice_id):
        wish = theme_of(route.theme_id).nodes.wish
        handler = wish.handler
        if handler is not None:
            return handler.chosen(route, record, scene_id, choice_id)
        if wish.dice is None or scene_id != wish.enter or choice_id not in record["picks"]:
            return None
        progress = route.player_data.extra_save.save_obj[RUN_PROGRESS]
        state = {"kind": self.kind, "key": route.node_record_key(), "choice": choice_id, "rerolled": False}
        progress[HOSTED_DICE] = state
        return self.dice_pending(route, state)

    def dice_pending(self, route, state):
        current = route.player_data["rlv2"]["current"]
        roll = randint(1, route.wish_dice_sides(current))
        dice = theme_of(route.theme_id).nodes.wish.dice
        event = wish_event(roll, route.theme_id, dice.group)
        unlocked = route.player_data["rlv2"]["outer"][route.theme_id]["buff"]["unlocked"]
        can_reroll = (
            event["canReroll"] and not state["rerolled"] and dice.reroll_talent in unlocked
            and unlocked[dice.reroll_talent]
            and current["module"]["dice"]["count"] > 0
        )
        result = {"diceRoll": roll, "diceEventId": event["diceEventId"], "diceRuleGroupId": dice.group}
        return {
            "index": "e_10", "type": "DICE",
            "content": {"dice": {"result": result, "rerollCount": int(can_reroll)}},
        }

    def dice(self, route, state, action):
        """Resolve the pending wish dice: REROLL once (costs one die) or LEAVE with the result."""
        current = route.player_data["rlv2"]["current"]
        player = current["player"]
        pending = roguelike_pending(current, "DICE")["content"]["dice"]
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
        wish = theme_of(route.theme_id).nodes.wish
        event = wish_event(result["diceRoll"], route.theme_id, wish.dice.group)
        record = route.node_record(self, create=True)
        wished = record["picks"][state["choice"]]
        floor, node_id = state["key"].split(":")
        rng = Random(f"{route.procedural_seed()}:wish-roll:{floor}:{node_id}:{result['diceRoll']}")
        pool = available_run_relics(
            roguelike_theme(route.theme_id), current["inventory"], grade=current["game"]["modeGrade"],
        )
        extra = [pair for pair in pool if pair[0] != wished]
        weights = economy("wish.rarity")
        gained = []
        if event["diceResultClass"] == "BAD":
            gained = [item for item, _ in draw_relics(rng, extra, 1, weights)]
        else:
            gained = [wished]
            if event["diceResultClass"] == "BEST":
                gained += [item for item, _ in draw_relics(rng, extra, 1, weights)]
        for relic in gained:
            route.add_run_relic(relic)
            record_roguelike_fact(route.player_data, "item_gain", itemId=relic, count=1, source="scene")
        record_roguelike_fact(
            route.player_data, "dice_resolve", floor=int(floor), roll=result["diceRoll"],
            groupId=wish.dice.group, eventId=result["diceEventId"],
        )
        del route.player_data.extra_save.save_obj[RUN_PROGRESS][HOSTED_DICE]
        route.show_story_scene(wish.result)
        return None


WISH_NODES = WishNodes()
