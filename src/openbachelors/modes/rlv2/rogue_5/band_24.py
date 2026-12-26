"""代理人分队 (rogue_5_band_24): the extra choice of non-battle nodes and the scenes behind it.

Scenes and options are keyed by their garden (spband) number; the sky series (spband1) numbers them differently.
"""

from random import Random

from ..game import (
    RUN_PROGRESS,
    roguelike_pending,
    roguelike_theme,
    record_roguelike_fact,
)
from ..expedition import EXPEDITION_NODES, EXPEDITION_RUN
from ..items import available_run_relics
from ..nodes import NODE_CONTENT
from ..recruit import candle_recruit_delta
from ..sacrifice import SACRIFICE_NODES
from ..scene import client_reward_preview
from .coin_gain import exchanged_coins
from .copper import change_coin, copper_data, initialize_squad_copper, divination
from .nodes import HOSTED_DRAW
from .squads import squad_fields
from .stash import stash_use_event


THEME = "rogue_5"
# Run progress, set when the squad is picked: {"used": [fixed option numbers]}, plus "send" while choosing a char.
AGENT = "yanAgent"
AGENT_THROW = "AGENT"
ADD_BUFF = "force_add_choice"
ENTRY_SERIES = {"choice_ro5_toband1_1": "spband", "choice_ro5_toband1_2": "spband1"}
LEAVE = "choice_leave"
RELIC, TICKET = "relic", "ticket"
TICKET_POOL = "pool_recruit_1"
HARVEST_GROUP = "rogue_5_copper_R_01"

# Garden number to sky number; a number missing here does not exist in the sky series.
SKY_CHOICES = {
    1: 1, 2: 2, 4: 3, 5: 4, 6: 5, 7: 6, 8: 7, 9: 8, 10: 9, 11: 10, 12: 11, 13: 12, 14: 13, 15: 14, 16: 15, 17: 16,
    18: 17, 19: 18, 20: 19, 21: 20, 22: 21, 25: 22, 26: 23, 30: 24, 31: 25, 32: 26, 33: 27, 34: 28, 35: 29,
    36: 30, 37: 31, 38: 32, 39: 33, 46: 34, 47: 35, 48: 36, 49: 37, 50: 38, 52: 39, 59: 40, 60: 41, 61: 42,
    62: 43, 63: 44,
}
SKY_SCENES = {5: 4, 6: 5, 7: 6, 8: 7, 9: 8, 10: 9, 11: 10, 12: 11, 13: 12, 14: 13, 18: 17, 22: 20, 30: 26,
              32: 28, 35: 30}

FIXED = (1, 2, 48)
# Equal weights, so 宝盒 8 (9 and 30) counts twice as on PRTS.
POOL = (3, 4, 5, 6, 7, 8, 9, 26, 27, 30, 31, 32, 33, 34, 35, 39, 40, 53, 56, 58)
CANDLES = (3, 27, 40)
ALL_OPEN = 43  # drawn only by a run with 岁兽残识, whose nodes it opens
# In such a run these options hand out the items of the table, and the scenes behind them lead into the zone.
SKY_EFFECTS = {
    3: ((), (("rogue_5_feature_ap_portal1", 1),)),
    27: ((), (("rogue_5_feature_ap_portal2", 1),)),
    40: ((), (("rogue_5_feature_ap_res4_1", 1),)),
    ALL_OPEN: ((), (("rogue_5_relic_spband_1", 1),)),
}
SKY_WAYS = {2: (23, 24, 25), 20: (28, 29), 27: (41, 42), 28: (44, 45)}
# A scene missing here only offers choice_leave.
SCENES = {
    2: (24,), 5: (10, 11), 6: (12,), 7: (13,), 8: (14,), 9: (15,), 10: (16,), 11: (17,), 12: (18,), 13: (19,),
    14: (20, 21, 22), 18: (46, 25), 20: (29,), 21: (51,), 27: (42,), 30: (47,), 32: (49, 50),
}
# Option: (costs, rewards) as (item id, count); RELIC and TICKET are drawn when the option is taken.
EFFECTS = {
    1: ((), ((RELIC, 1),)),
    2: ((), ((TICKET, 1),)),
    3: ((), (("rogue_5_sky_ap", 3),)),
    9: ((), (("rogue_5_gold", 8),)),
    10: ((), ((TICKET, 1),)),
    15: ((), (("rogue_5_recruit_ticket_temp_6_up", 1),)),
    16: ((), ((TICKET, 1), ("rogue_5_gold", 4))),
    20: ((), (("rogue_5_hpmax", 3),)),
    21: ((), (("rogue_5_hp", 5),)),
    22: ((), (("rogue_5_hpmax", 3), ("rogue_5_hp", 5))),
    27: ((), (("rogue_5_sky_ap", 5),)),
    30: ((), (("rogue_5_gold", 8),)),
    32: ((("rogue_5_gold", 16),), ()),
    35: ((("rogue_5_hp", 5),), ()),
    36: ((), (("rogue_5_gold", 888),)),
    37: ((), (("rogue_5_gold", 32),)),
    38: ((), (("rogue_5_gold", 1),)),
    39: ((), (("rogue_5_divinationkit", 3),)),
    40: ((), (("rogue_5_sky_ap", 1),)),
    47: ((), (("rogue_5_gold", 8),)),
    49: ((), (("rogue_5_divinationkit", 3), ("rogue_5_population", 3), (RELIC, 3))),
    51: ((), (("rogue_5_gold", 8),)),
    52: ((), (("rogue_5_gold", 1),)),
    54: ((), (("rogue_5_divinationkit", 6),)),
    55: ((), (("rogue_5_gold", 1),)),
    57: ((), ((RELIC, 3),)),
    59: ((), (("rogue_5_gold", 4),)),
    60: ((), (("rogue_5_gold", 12),)),
    61: ((), (("rogue_5_gold", 16),)),
    62: ((), (("rogue_5_gold", 24),)),
    63: ((), (("rogue_5_gold", 99),)),
    64: ((), (("rogue_5_population", 1),)),
    65: ((), (("rogue_5_population", 2),)),
    66: ((), (("rogue_5_population", 5),)),
    67: ((), (("rogue_5_population", 8),)),
}
# Drawn box amounts: (option shown, PRTS weight).
BOX_DRAWS = {
    31: ((52, 7.19), (59, 21.23), (60, 42.81), (61, 16.44), (62, 11.30), (63, 1.03)),
    58: ((64, 8.57), (65, 18.57), (66, 50.00), (67, 22.86)),
}
BOX_SCENE = 35
THROWS = (7, 11, 32, 48, 53, 56)


def agent_number(choice_id):
    """(series, garden number) of an option of the squad."""
    series = "spband1" if choice_id.startswith("choice_ro5_spband1_") else "spband"
    number = int(choice_id.rpartition("_")[2])
    if series == "spband1":
        number = next(garden for garden, sky in SKY_CHOICES.items() if sky == number)
    return series, number


def agent_choice(series, number):
    return f"choice_ro5_{series}_{SKY_CHOICES[number] if series == 'spband1' else number}"


def agent_scene(series, number):
    return f"scene_ro5_{series}_{SKY_SCENES[number] if series == 'spband1' else number}"


def agent_parse(scene_id):
    """(series, "enter" or garden number) of a squad scene, else None; a sky scene without options gives 0."""
    if not scene_id.startswith("scene_ro5_spband"):
        return None
    series, _, tail = scene_id.removeprefix("scene_ro5_").rpartition("_")
    if tail == "enter":
        return series, tail
    number = int(tail)
    if series == "spband1":
        number = next((garden for garden, sky in SKY_SCENES.items() if sky == number), 0)
    return series, number


def agent_draw(series, embers, rng, *, all_open=False):
    """The one random option of an entry scene."""
    return rng.choice([
        number for number in (*POOL, *((ALL_OPEN,) if all_open and series == "spband" else ()))
        if (series == "spband" or number in SKY_CHOICES) and (embers or number not in CANDLES)
    ])


def throw_outcome(series, number, levels):
    """(divination shown, next scene number, option it offers, won) of a coin throw."""
    same = levels[0] if len(set(levels)) == 1 else None
    if number == 7:
        won = levels.count("LOW") >= 3
        return (111 if won else 112) + (2 if series == "spband1" else 0), 13, None, won
    if number == 11:
        divine, scene = {"HIGH": (115, 7), "LOW": (116, 9), None: (117, 10), "MID": (117, 10)}[same]
        return divine, scene, None, True
    if number == 32:
        # LOCAL: the table pays 32 in three cases; three 衡钱 and the pairs are taken for them.
        pair = next((level for level in ("MID", "HIGH", "LOW") if levels.count(level) == 2), None)
        divine, offer = {
            "HIGH": (118, 36), "LOW": (119, 36), "MID": (120, 37),
        }.get(same) or {"MID": (120, 37), "HIGH": (121, 37), "LOW": (122, 37), None: (123, 38)}[pair]
        return divine, 22, offer, True
    if number == 48:
        return 124, 32, None, True
    first, scene, prize = (125, 37, 54) if number == 53 else (129, 40, 57)
    divine = first + ("HIGH", "MID", "LOW").index(same) if same else first + 3
    return divine, scene, prize if same else 55, bool(same)


class AgentRoute:
    """Theme manager side of the squad: add the choice to listed scenes and run the scenes behind it."""

    def rlv2_chooseInitialRelic(self):
        current = self.player_data["rlv2"]["current"]
        picking = (
            self.procedural_seed() is not None
            and roguelike_pending(current, "GAME_INIT_RELIC") is not None
        )
        super().rlv2_chooseInitialRelic()
        if (
            picking and roguelike_pending(current, "GAME_INIT_RELIC") is None
            and any(squad_fields(current, ADD_BUFF))
        ):
            self.player_data.extra_save.save_obj[RUN_PROGRESS][AGENT] = {"used": []}

    def agent_state(self):
        if not self.player_data.is_opening:
            return None
        progress = self.player_data.extra_save.save_obj.get(RUN_PROGRESS, {})
        return progress[AGENT] if AGENT in progress else None

    def agent_added(self):
        """{choice id: scene ids it is added to}, from the held squad's buffs."""
        added = {}
        for fields in squad_fields(self.player_data["rlv2"]["current"], ADD_BUFF):
            added.setdefault(fields["choice_id"]["valueStr"], []).extend(fields["scene_ids"]["valueStr"].split(","))
        return added

    def agent_offer(self, pending):
        """The pending scene event with the squad's choice added when its scene is listed."""
        if self.agent_state() is None:
            return pending
        scene = pending["content"]["scene"]
        for choice, scene_ids in self.agent_added().items():
            if scene["id"] in scene_ids:
                scene["choices"][choice] = 1
                scene["choiceAdditional"][choice] = {"costs": [], "rewards": []}
        return pending

    def hosted_scene(self, content, scene_id):
        return self.agent_offer(super().hosted_scene(content, scene_id))

    def node_scene_event(self, scene_id):
        return self.agent_offer(super().node_scene_event(scene_id))

    def show_stash_scene(self, current):
        super().show_stash_scene(current)
        if self.agent_state() is not None:
            current["player"]["pending"] = [self.agent_offer(current["player"]["pending"].copy()[0])]

    def show_story_scene(self, scene_id):
        if self.agent_state() is None or agent_parse(scene_id) is None:
            return super().show_story_scene(scene_id)
        progress = self.player_data.extra_save.save_obj[RUN_PROGRESS]
        state = progress[HOSTED_DRAW] if HOSTED_DRAW in progress else {}
        drawn = (state["offer"],) if "offer" in state and state["scene"] == scene_id else ()
        self.agent_show(scene_id, drawn)

    def agent_harvest(self, current):
        """Whether a 庆丰收 coin is thrown."""
        if "copper" not in current["module"]:
            return False
        data = copper_data()
        return any(
            coin["isDrawn"] and data[coin["id"]]["groupId"] == HARVEST_GROUP
            for _, coin in current["module"]["copper"]["bag"]
        )

    def agent_lit(self):
        route = self.route_state()
        state = route["candle"] if route is not None and route.get("candle") is not None else self.stash_state()
        return set(state["litIds"]) if "litIds" in state else set()

    def agent_sendable(self, candle):
        lit = self.agent_lit() if candle else set()
        return [inst_id for inst_id in EXPEDITION_NODES.sendable(self) if inst_id not in lit]

    def agent_open(self, current, number):
        """Whether an option can be taken now."""
        prop = current["player"]["property"]
        if number == 4:
            self.ensure_stash()
            return bool(self.stash_entries(current))
        if number in (5, 26):
            # A char sent from the fifth floor on may never come back.
            return (
                self.floor_number() < 5 and (number == 26 or prop["hp"]["current"] >= 2)
                and bool(self.agent_sendable(number == 5))
            )
        if number == 32:
            return prop["gold"] >= 16
        if number == 35:
            return prop["hp"]["current"] > 5
        return True

    def agent_entry_offer(self, series):
        route = self.route_state()
        sky = self.run_has_sky()
        embers = sky or (
            route is not None and route["unlocked"] and not route["skyEntered"] and self.floor_number() <= 4
        )
        used = self.agent_state()["used"]
        rng = Random(f"{self.procedural_seed()}:agent:{self.node_record_key()}")
        drawn = agent_draw(series, embers, rng, all_open=sky)
        return [*(number for number in FIXED if number not in used), drawn]

    def agent_effect(self, number):
        effects = {**EFFECTS, **SKY_EFFECTS} if self.run_has_sky() else EFFECTS
        return effects.get(number, ((), ()))

    def agent_show(self, scene_id, drawn=()):
        """Make a squad scene the pending event; `drawn` replaces the options the scene has by number."""
        current = self.player_data["rlv2"]["current"]
        series, number = agent_parse(scene_id)
        theme = roguelike_theme(THEME)
        scenes = {**SCENES, **SKY_WAYS} if self.run_has_sky() and series == "spband" else SCENES
        numbers = self.agent_entry_offer(series) if number == "enter" else drawn or scenes.get(number, ())
        choices, additional = {}, {}
        for option in numbers:
            if option == 22 and not self.agent_harvest(current):
                continue
            choice = agent_choice(series, option)
            costs, rewards = self.agent_effect(option)
            if theme["choices"][choice]["type"] == "NEXT":
                rewards = ()
            choices[choice] = int(self.agent_open(current, option))
            additional[choice] = {
                "costs": [self.item_entry(item_id, count) for item_id, count in costs],
                "rewards": [
                    self.item_entry(item_id, count) for item_id, count in rewards if item_id not in (RELIC, TICKET)
                ],
            }
        if not any(choices.values()):
            choices[LEAVE], additional[LEAVE] = 1, {"costs": [], "rewards": []}
        current["player"]["state"] = "PENDING"
        current["player"]["pending"] = [client_reward_preview({
            "index": "e_7", "type": "SCENE",
            "content": {"scene": {"id": scene_id, "choices": choices, "choiceAdditional": additional}},
        })]

    def select_hosted_choice(self):
        current = self.player_data["rlv2"]["current"]
        # A ticket, throw or dispatch event opens above the scene it came from.
        events = current["player"]["pending"].copy() if self.agent_state() is not None else []
        pending = next((event for event in events if event["type"] == "SCENE"), None)
        if pending is None:
            return super().select_hosted_choice()
        scene = pending["content"]["scene"]
        choice = self.request_json.get("choice")
        if agent_parse(scene["id"]) is None and choice not in self.agent_added():
            return super().select_hosted_choice()
        if (
            choice not in scene["choices"] or not scene["choices"][choice]
            or events[0] is not pending and (choice, events[0]["type"]) != (LEAVE, "USE_STASHED_TICKET")
        ):
            self.refuse_node_choice()
        else:
            self.agent_select(current, scene["id"], choice)
        return True

    def agent_leave(self, current):
        progress = self.player_data.extra_save.save_obj[RUN_PROGRESS]
        if HOSTED_DRAW in progress:
            del progress[HOSTED_DRAW]
        kind = self.hosted_kind(self.get_current_node())
        if kind in NODE_CONTENT:
            self.on_node_finished(current, kind)
        self.finish_story_scene()

    def agent_select(self, current, scene_id, choice):
        self.response["items"] = []
        if choice in ENTRY_SERIES:
            self.record_node_fact("choice_resolve", sceneId=scene_id, choiceId=choice)
            return self.agent_show(f"scene_ro5_{ENTRY_SERIES[choice]}_enter")
        if choice == LEAVE:
            self.record_node_fact("choice_resolve", sceneId=scene_id, choiceId=choice)
            return self.agent_leave(current)
        series, number = agent_number(choice)
        if not self.agent_open(current, number):
            return self.refuse_node_choice()
        self.record_node_fact("choice_resolve", sceneId=scene_id, choiceId=choice)
        state = self.agent_state()
        if number in FIXED:
            state["used"] = [*state["used"], number]
        definition = roguelike_theme(THEME)["choices"][choice]
        key = f"{self.procedural_seed()}:agent:{self.node_record_key()}:{number}"
        costs, rewards = self.agent_effect(number)
        if definition["type"] == "TELEPORT":
            return self.enter_sky_zone(current)
        for item_id, count in costs:
            self.pay_node_cost(current, self.item_entry(item_id, count))
            self.record_item("item_spend", item_id, count, "scene")
        if number in THROWS:
            event = self.start_throw(AGENT_THROW, choice, key)
            current["player"]["pending"] = [event, *current["player"]["pending"].copy()]
            return
        if number in (5, 26):
            return self.agent_start_expedition(current, choice, candle=number == 5)
        if definition["type"] != "NEXT":
            self.agent_grant(current, rewards, key)
        if number == 13:
            self.node_effect("stash_top_up", key)
        elif number in (33, 34, 35):
            self.agent_reroll_coins(current, {33: None, 34: "HIGH", 35: "LOW"}[number], key)
            if number == 34:
                prop = current["player"]["property"]
                self.record_item("item_spend", "rogue_5_gold", prop["gold"], "scene")
                prop["gold"] = 0
        elif number == 46:
            self.agent_reroll_relics(current, key)

        next_scene = definition["nextSceneId"]
        if number in BOX_DRAWS:
            options, weights = zip(*BOX_DRAWS[number])
            return self.agent_show(agent_scene(series, BOX_SCENE), Random(key).choices(options, weights))
        if number == 19:
            draw = self.player_data.extra_save.save_obj[RUN_PROGRESS][HOSTED_DRAW]
            return self.agent_show(agent_scene(series, 18 if draw["won"] else 30))
        if next_scene is None:
            return self.agent_leave(current)
        self.agent_show(next_scene)
        if number == 4:
            event = stash_use_event(1, candle_recruit_delta(current, self.stash_entries(current)[0]))
            current["player"]["pending"] = [event, *current["player"]["pending"].copy()]

    def agent_grant(self, current, rewards, key):
        number = 0
        for token, count in rewards:
            if token not in (RELIC, TICKET):
                self.agent_give(current, token, count)
                continue
            for _ in range(count):
                number += 1
                item_id = (
                    self.agent_draw_relic(current, f"{key}:relic:{number}") if token == RELIC
                    else self.resolve_node_pool(TICKET_POOL, f"{key}:ticket:{number}")
                )
                if item_id is not None:
                    self.agent_give(current, item_id, 1)

    def agent_give(self, current, item_id, count):
        """Credit one reward, show it in the reply and record it."""
        reward = self.item_entry(item_id, count)
        if reward["type"] == "SPECIAL_ZONE_AP":
            self.route_state()["embers"] += count
        else:
            self.grant_node_reward(current, self.get_current_node(), reward, "agent")
        self.response["items"] = [*self.response["items"], reward]
        record_roguelike_fact(
            self.player_data, "item_gain", itemId=item_id, count=reward["count"], source="scene",
        )

    def agent_draw_relic(self, current, key, excluded=()):
        pool = [
            item_id for item_id, _ in available_run_relics(
                roguelike_theme(THEME), current["inventory"], grade=current["game"]["modeGrade"],
                run_progress=self.player_data.extra_save.save_obj[RUN_PROGRESS],
            )
            if item_id not in excluded
        ]
        return Random(key).choice(pool) if pool else None

    def agent_reroll_relics(self, current, key):
        """Give up every relic a node could take and draw as many others."""
        relics = current["inventory"]["relic"]
        lost = {
            slot: relic["id"] for slot, relic in relics
            if SACRIFICE_NODES.swappable(self, relic["id"]) is not None
        }
        for slot in lost:
            del relics[slot]
        for number in range(len(lost)):
            item_id = self.agent_draw_relic(current, f"{key}:{number}", set(lost.values()))
            if item_id is not None:
                self.agent_give(current, item_id, 1)
        self.ensure_stash()

    def agent_reroll_coins(self, current, level, key, *, locked=()):
        """Swap every coin of the bag for a random one, of one lucky level if given."""
        if "copper" not in current["module"]:
            initialize_squad_copper(current)
        bag = current["module"]["copper"]["bag"]
        levels = {coin_key: level for coin_key, _ in bag}
        for coin_key, coin_id in exchanged_coins(bag, levels, key, locked).items():
            change_coin(bag[coin_key], coin_id)
        self.box_changed(current)
        self.sync_redraw_cost(current)
        self.record_node_fact("copper_reroll", coinIds=[coin["id"] for _, coin in bag])

    def throw_divine(self, state, divine_id, levels):
        if state["kind"] != AGENT_THROW:
            return super().throw_divine(state, divine_id, levels)
        series, number = agent_number(state["choice"])
        # A mixed throw reads as 衡钱 on the draw screen.
        if number == 11 and len(set(levels)) > 1:
            levels = ["MID"]
        divine, scene, offer, won = throw_outcome(series, number, levels)
        state["next"], state["won"] = agent_scene(series, scene), won
        if offer is not None:
            state["offer"] = offer
        return f"rogue_5_copperEve_{divine}"

    def agent_start_expedition(self, current, choice, *, candle):
        self.agent_state()["send"] = choice
        current["player"]["pending"] = [{
            "index": "e_8", "type": "EXPEDITION", "content": {"expedition": {
                "type": "GUIDED" if candle else "NORMAL", "cost": int(candle),
                "priceId": "rogue_5_hp" if candle else None, "_choiceId": choice,
            }},
        }, *current["player"]["pending"].copy()]

    def hosted_expedition(self):
        state = self.agent_state()
        if state is not None and "send" in state:
            current = self.player_data["rlv2"]["current"]
            return roguelike_pending(current, "EXPEDITION") is not None
        return super().hosted_expedition()

    def rlv2_hostedExpeditionChoice(self):
        state = self.agent_state()
        if state is None or "send" not in state:
            return super().rlv2_hostedExpeditionChoice()
        current = self.player_data["rlv2"]["current"]
        player = current["player"]
        choice_id = state["send"]
        inst_id = self.request_json.get("choice")
        if self.request_json.get("leave") or inst_id in (None, ""):
            del state["send"]
            player["pending"] = player["pending"].copy()[1:]
            return
        series, number = agent_number(choice_id)
        candle = number == 5
        if inst_id not in self.agent_sendable(candle) or not self.agent_open(current, number):
            return self.refuse_node_choice()

        if candle:
            self.pay_node_cost(current, self.item_entry("rogue_5_hp", 1))
        troop = current["troop"]
        troop["expedition"] = [*troop["expedition"].copy(), inst_id]
        floor, node_id = self.node_record_key().split(":")
        run = self.player_data.extra_save.save_obj[RUN_PROGRESS].setdefault(EXPEDITION_RUN, {})
        sent = {"charInstId": inst_id, "floor": int(floor), "nodeId": node_id}
        if candle:
            sent["candle"] = True
        run["away"] = [*(run["away"] if "away" in run else ()), sent]
        del state["send"]
        self.record_node_fact("expedition_depart", charInstId=inst_id, hpCost=int(candle))
        self.agent_show(roguelike_theme(THEME)["choices"][choice_id]["nextSceneId"])
