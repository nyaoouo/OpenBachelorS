"""The run of a rogue_4 game."""
from random import Random

from ....const.json_const import true
from ....const.filepath import CHARACTER_TABLE
from ....push_message import message, push
from ....util.const_json_loader import const_json_loader
from ....util.faketime import faketime
from ...run_economy import economy, floor_value
from ..game import (
    NORMAL_ENDING_TIMES,
    RUN_PROGRESS,
    roguelike_boss_ending,
    roguelike_pending,
    roguelike_theme,
    queue_roguelike_settlement,
    record_roguelike_fact,
    record_roguelike_visit,
)
from ..challenge import BATTLE_NODES, challenge_variant, investigation_rules
from ..challenge_map import SACRIFICE
from .challenge import INVESTIGATIONS, RECRUIT_GROUPS, SARKAZ_CURSES
from ..items import (
    apply_run_resource,
    available_run_relics,
)
from . import rules as sarkaz_route
from ..battle_report import report_events
from .alchemy import AlchemyMixin
from .difficulty import floor_gifts
from .disaster import DisasterMixin
from .battle_expedition import BattleExpeditionMixin
from .incidents import IncidentsMixin
from .memory import MemoryMixin
from .node_upgrade import NodeUpgradeMixin
from .riddles import RiddleMixin
from .shop import ShopMixin
from .trader import TraderMixin
from .weights import WeightMixin
from .wishes import WishMixin
from .thoughts import ThoughtMixin
from .duel import DUEL, DUEL_NODES, DuelMixin
from .talents import TalentMixin
from .nodes import thought_pool
from . import ending_3 as angel_route
from . import ending_5 as impeccable_route
from . import inspiration as inspiration_route
from . import ending_4 as lotus_route
from . import refresh as refresh_route
from . import thorn as thorn_route
from ....mission.missions import copy_mission_state
from ..map import available_stages, stage_choices
from ..relic_gifts import RelicGifts
from ..relics import add_relic_layers
from ..node_scenes import NodeSceneRoute
from ..event_battle import WaitingBattleRoute, offer_node_battle
from ..merchant_battle import MerchantBattleRoute
from ..nodes import NODE_CONTENT, NODE_KINDS, node_contents, register_host
from ..side_route import route_toll, unused_fragments
# Imported after the shared contents so that they take their placement rows first.
from . import portal as portal_route
from . import sacrifice as _sacrifice
from . import wish as _wish
from ..route import STORY, put_scene, route_scene
from ..route import has_route_relic
from .endings import SARKAZ_ANGEL, SARKAZ_IMPECCABLE, SARKAZ_LOTUS
from ..meta import RUN_TALENTS, roguelike_talent_ids
from functools import reduce
from itertools import cycle
from ....util import run_random
from ....util.run_random import choice
from ..relic_draw import draw_relics
from ..run import LEFT_BATTLE, Rlv2BasicManager


class Rlv2Theme4BasicManager(
    MerchantBattleRoute, WaitingBattleRoute, DuelMixin, AlchemyMixin, IncidentsMixin, NodeUpgradeMixin, ShopMixin,
    WishMixin, MemoryMixin,
    ThoughtMixin, TalentMixin, inspiration_route.HungryRelicMixin, RiddleMixin, TraderMixin, portal_route.RevivalMixin,
    portal_route.TravelMixin, DisasterMixin, WeightMixin, BattleExpeditionMixin, RelicGifts, NodeSceneRoute,
    Rlv2BasicManager,
):
    theme_route = sarkaz_route

    def __init__(self, player_data, theme_id, request_json, response):
        super().__init__(player_data, theme_id, request_json, response)
        self.shadow_result = None
        self.step_status = None

    def incident_wish_pool(self):
        return thought_pool(("WISH",))

    def expedition_thought_pool(self):
        return thought_pool(("WISH", "INSPIRATION"))

    def start_run(self, rlv2_obj, progress, detail):
        self.init_fragment_module(rlv2_obj)
        self.restore_disaster_module(rlv2_obj)
        self.grant_start_talent_ideas(rlv2_obj)
        self.start_node_upgrade(rlv2_obj, progress)
        self.recall_last_run(rlv2_obj["game"], progress)

    def investigation_started(self, current, preset):
        rules, theme = INVESTIGATIONS[preset], roguelike_theme(self.theme_id)
        for thought in rules.thoughts:
            self.grant_band_item(current, theme, thought, 1)
        if rules.more_limit:
            self.grant_band_item(current, theme, "rogue_4_max_weight", rules.more_limit)

    def initial_tickets(self, current, group, progress):
        if group in RECRUIT_GROUPS:
            return tuple(f"{self.theme_id}_recruit_ticket_{kind}" for kind in RECRUIT_GROUPS[group])
        return super().initial_tickets(current, group, progress)

    def more_chests(self, current):
        return super().more_chests(current) + economy("battle.more_chest_chance")

    def investigation_node_rewards(self, theme, current, node_type):
        if node_type == "SACRIFICE" and challenge_variant(current["game"]) == SARKAZ_CURSES:
            yield theme["gameConst"]["populationItemId"], 3
            yield theme["gameConst"]["goldItemId"], 2
            yield theme["gameConst"]["keyItemId"], 1

    def pay_relic_node_rewards(self, theme, current, node_type):
        """Paid with the squad rewards instead, in grant_node_rewards."""

    def take_node_item(self, current, kind, item_id, count):
        if kind != "FRAGMENT":
            return super().take_node_item(current, kind, item_id, count)
        sarkaz_route.add_fragment(current, item_id, int(faketime()))

    def battle_terms(self, current, stage_id):
        terms = super().battle_terms(current, stage_id)
        progress = self.player_data.extra_save.save_obj[RUN_PROGRESS]
        # The pay of 轻舟共渡 in its row already counts the half of 片瓣.
        lotus = (
            SARKAZ_LOTUS in progress and has_route_relic(current, lotus_route.PETAL)
            and stage_id != lotus_route.DUEL_STAGE
        )
        rules = [rule for rule in (
            lotus_route.prepare_lotus_battle_earn if lotus else None,
            inspiration_route.prepare_battle_earn(progress.get("inspirationBattle")),
            self.riddle_earn(current),
        ) if rule is not None]
        if not rules:
            return terms

        def prepare_earn(game, inventory, stage_id):
            adjusts = [rule(game, inventory, stage_id) for rule in rules]
            return lambda experience, gold: reduce(lambda pay, adjust: adjust(*pay), adjusts, (experience, gold))

        return {**terms, "prepare_earn": prepare_earn}

    def grant_story_reward(self, current, prop, reward):
        if reward["type"] != "FRAGMENT" or self.active_theme_route() is None:
            return super().grant_story_reward(current, prop, reward)
        reward["instId"] = sarkaz_route.add_fragment(current, reward["id"], int(faketime()))

    def restore_modules(self):
        """Runs saved before every grade had 思绪, or before there were 年代, get the empty modules and today's 更换."""
        current = self.player_data["rlv2"]["current"]
        module = current["module"]
        if not self.player_data.is_opening or module is None:
            return
        if "fragment" not in module:
            self.init_fragment_module(current)
        self.restore_disaster_module(current)
        self.reconcile_carry(current)
        self.restamp_refresh()

    def initial_weight_limit(self, current):
        values = self.player_data.extra_save.save_obj.get(RUN_TALENTS, {})
        return sarkaz_route.initial_limit(current["player"]["property"]["level"], values.get("display_bur", 0))

    def init_fragment_module(self, current):
        sarkaz_route.initialize(current, self.initial_weight_limit(current))
        progress = self.player_data.extra_save.save_obj.setdefault(RUN_PROGRESS, {})
        progress[sarkaz_route.LIMIT_MODEL] = 2

    def carry_bonuses(self, current):
        talents = roguelike_talent_ids(self.player_data, self.theme_id, current["game"])
        return {
            "bonus_45": int(sarkaz_route.CARRY_TALENT_45 in talents),
            "bonus_456": int(sarkaz_route.CARRY_TALENT_456 in talents),
        }

    def reconcile_carry(self, current):
        """Recompute troopWeights from the troop and move the 临界点 by the change in carried weight.

        Returns the fresh weights and whether anything stored changed.
        """
        fragment = current["module"]["fragment"]
        old = sarkaz_route.carry_sum(fragment)
        table = const_json_loader[CHARACTER_TABLE]
        weights = sarkaz_route.troop_weights(
            current["troop"]["chars"], lambda char_id: table[char_id]["rarity"] if char_id in table else None,
            **self.carry_bonuses(current),
        )
        changed = False
        if weights != fragment["troopWeights"].copy():
            # Assigning over an overlay dict merges, so drop the old one first.
            del fragment["troopWeights"]
            fragment["troopWeights"] = weights
            changed = True
        carry = [inst_id for inst_id in fragment["troopCarry"].copy() if str(inst_id) in weights]
        if carry != fragment["troopCarry"].copy():
            fragment["troopCarry"] = carry
            changed = True
        if shift := sarkaz_route.carry_sum(fragment) - old:
            fragment["limitWeight"] += shift
            changed = True
        return weights, sarkaz_route.sync_over(fragment) or changed

    def rlv2_createGame(self):
        super().rlv2_createGame()
        if not self.player_data.is_opening:
            return
        current = self.player_data["rlv2"]["current"]
        outer = self.player_data["rlv2"]["outer"][self.theme_id]
        record = outer["record"]["endingCnt"]
        normal = record["NORMAL"] if "NORMAL" in record else {}
        talents = outer["buff"]["unlocked"]
        route = angel_route.offer_angel_route(
            current["game"],
            cleared_default=sarkaz_route.DEFAULT_ENDING in normal and normal[sarkaz_route.DEFAULT_ENDING] > 0,
            has_reality=sarkaz_route.ANGEL_TALENT in talents and bool(talents[sarkaz_route.ANGEL_TALENT]),
        )
        if route is not None:
            self.save_angel_route(route)
        extra = self.player_data.extra_save.save_obj
        times = extra.get(NORMAL_ENDING_TIMES, {}).get(self.theme_id, {})
        lotus = lotus_route.offer_lotus_route(
            current["game"], successful_ending_ts=max(times.values(), default=None),
            has_reality=sarkaz_route.ANGEL_TALENT in talents and bool(talents[sarkaz_route.ANGEL_TALENT]),
        )
        if lotus is not None:
            self.save_lotus_route(lotus)
        if impeccable := impeccable_route.offer_impeccable_route(
            current["game"], successful_ending_ts=max(times.values(), default=None),
        ):
            self.save_impeccable_route(impeccable)

    def rlv2_chooseInitialRelic(self):
        if not self.player_data.is_opening:
            return super().rlv2_chooseInitialRelic()
        current = self.player_data["rlv2"]["current"]
        pending = current["player"]["pending"].copy()
        band_id = None
        if pending and pending[0]["type"] == "GAME_INIT_RELIC":
            bands = pending[0]["content"]["initRelic"]["items"]
            selected = bands.get(str(self.request_json["select"]))
            if selected is not None:
                band_id = selected["id"]
        super().rlv2_chooseInitialRelic()
        if self.response.get("result") == 1:
            return
        if band_id is not None:
            theme = roguelike_theme(self.theme_id)
            if sarkaz_route.is_remix_band(theme, band_id):
                band_id = self.replace_remix_band(current, theme, band_id)
            for item_id, count in sarkaz_route.band_rewards(theme, band_id, "immediate_reward"):
                if item_id in theme["items"] and theme["items"][item_id]["type"] in ("FRAGMENT", "MAX_WEIGHT"):
                    self.grant_band_item(current, theme, item_id, count)
        if "fragment" in current["module"]:
            self.reconcile_carry(current)

    def replace_remix_band(self, current, theme, band_id):
        variant = sarkaz_route.remix_band(theme, sarkaz_route.random)
        relics = current["inventory"]["relic"]
        del relics[next(slot for slot, relic in relics if relic["id"] == band_id)]
        self.add_run_relic(variant)
        return variant

    def grant_band_item(self, current, theme, item_id, count):
        kind = theme["items"][item_id]["type"]
        if kind in ("FRAGMENT", "MAX_WEIGHT") and "fragment" not in current["module"]:
            self.init_fragment_module(current)
        if kind == "FRAGMENT":
            timestamp = int(faketime())
            for _ in range(count):
                sarkaz_route.add_fragment(current, item_id, timestamp)
        elif kind == "MAX_WEIGHT":
            fragment = current["module"]["fragment"]
            fragment["limitWeight"] += count
            sarkaz_route.sync_over(fragment)
        else:
            apply_run_resource(current["player"]["property"], kind, count)

    theme_reward_types = frozenset({"FRAGMENT", "MAX_WEIGHT"})
    theme_cost_types = frozenset({"FRAGMENT"})

    def idea_payment(self, current, count):
        fragment = current["module"]["fragment"] if "fragment" in current["module"] else None
        if fragment is None:
            return None
        return angel_route._spend_ideas(copy_mission_state(fragment["fragments"]), count)

    def held_thoughts(self):
        """{item id: index of its first unused piece} of the 思绪 in the bag."""
        module = self.player_data["rlv2"]["current"]["module"]
        held = {}
        pieces = copy_mission_state(module["fragment"]["fragments"]) if "fragment" in module else {}
        for index, piece in pieces.items():
            if not piece["used"]:
                held.setdefault(piece["id"], index)
        return held

    def thought_payment(self, current, cost):
        """The pieces which pay a price in 构想, or the one 思绪 a price names; None when the bag lacks them."""
        if cost["id"] == angel_route.IDEA:
            return self.idea_payment(current, cost["count"])
        index = self.held_thoughts().get(cost["id"])
        pieces = copy_mission_state(current["module"]["fragment"]["fragments"])
        return None if index is None else sarkaz_route.drop_order(pieces, index)

    def can_pay(self, current, cost):
        if cost["type"] == "FRAGMENT":
            return self.thought_payment(current, cost) is not None
        return super().can_pay(current, cost)

    def pay_theme_cost(self, current, cost):
        self.spend_fragments(current["module"]["fragment"], self.thought_payment(current, cost))

    def grant_theme_reward(self, current, reward):
        theme = roguelike_theme(self.theme_id)
        self.grant_band_item(current, theme, reward["id"], reward["count"])
        if reward["type"] == "FRAGMENT":
            reward["instId"] = f"f_{len(current['module']['fragment']['fragments'])}"

    def leave_node(self, *, advance_floor=False):
        if self.procedural_seed() is None:
            return super().leave_node(advance_floor=advance_floor)
        current = self.player_data["rlv2"]["current"]
        cursor = current["player"]["cursor"]
        previous_zone = cursor["zone"]
        if self.leave_revival_zone(current):
            return
        super().leave_node(advance_floor=advance_floor)
        if cursor["zone"] != previous_zone:
            zone_id = current["map"]["zones"][str(cursor["zone"])]["id"]
            # What the leaving merchant gives has a window of its own.
            self.trader_leaves(current, zone_id, self.pay_floor_gifts(current, zone_id))
            with self.shown_on_arrival(current):
                self.grant_floor_rewards(current, cursor["zone"])

    def window_stock(self, current):
        stock = super().window_stock(current)
        if "fragment" in current["module"]:
            stock["FRAGMENT"] = {index: piece["id"] for index, piece in current["module"]["fragment"]["fragments"]}
        return stock

    def grant_floor_rewards(self, current, zone_index):
        theme = roguelike_theme(self.theme_id)
        zone_id = current["map"]["zones"][str(zone_index)]["id"]
        held = [relic["id"] for _, relic in current["inventory"]["relic"]]
        for band_id in held:
            for item_id, count in sarkaz_route.band_rewards(theme, band_id, "zone_into_reward", zone_id):
                self.grant_squad_reward(current, theme, item_id, count, "squad_floor")
        for item_id, count in floor_gifts(self, current, zone_id):
            self.grant_squad_reward(current, theme, item_id, count, "difficulty_floor")
        self.apply_floor_wishes(current, zone_index)

    def grant_secret_rewards(self, current):
        with self.shown_on_arrival(current):
            self.pay_secret_rewards(current)

    def pay_secret_rewards(self, current):
        self.grant_riddle(current)
        theme = roguelike_theme(self.theme_id)
        held = [relic["id"] for _, relic in current["inventory"]["relic"]]
        for band_id in held:
            for item_id, count in sarkaz_route.band_rewards(theme, band_id, "secret_into_reward"):
                self.grant_squad_reward(current, theme, item_id, count, "squad_secret")

    def grant_squad_reward(self, current, theme, item_id, count, source):
        def record(gained, amount):
            record_roguelike_fact(
                self.player_data, "item_gain", itemId=gained, count=amount, source=source,
            )

        if item_id.startswith("pool_"):
            for _ in range(count):
                relics = ()
                if item_id in sarkaz_route.SACRIFICE_POOLS:
                    relics = available_run_relics(theme, current["inventory"], grade=current["game"]["modeGrade"])
                elif item_id == sarkaz_route.CURSE_POOL:
                    relics = sarkaz_route.cursed_relics(theme, current["inventory"])
                picked = sarkaz_route.squad_pool_pick(item_id, sarkaz_route.random, relics=relics)
                if picked is None:
                    continue
                if theme["items"][picked]["type"] == "RELIC":
                    self.add_run_relic(picked)
                else:
                    self.grant_band_item(current, theme, picked, 1)
                record(picked, 1)
        elif item_id in theme["items"] and theme["items"][item_id]["type"] in ("GOLD", "MAX_WEIGHT", "SHIELD"):
            self.grant_band_item(current, theme, item_id, count)
            if theme["items"][item_id]["type"] == "GOLD":
                record(item_id, count)

    def bag_status(self, current, toll_weight=0):
        if "fragment" not in current["module"]:
            return None
        fragment = current["module"]["fragment"]
        return sarkaz_route.bag_status({
            "totalWeight": fragment["totalWeight"] - toll_weight,
            "limitWeight": fragment["limitWeight"], "overWeight": fragment["overWeight"],
        })

    def toll_weight(self, current):
        item_id, need = route_toll(self.theme_id, current)
        if need <= 0 or "fragment" not in current["module"]:
            return 0
        pieces = current["module"]["fragment"]["fragments"]
        return sum(pieces[index]["weight"] for index in unused_fragments(current["module"], item_id)[:need])

    def can_move(self, position, stage_id=None):
        if not super().can_move(position, stage_id):
            return False
        if self.procedural_seed() is None:
            return True
        current = self.player_data["rlv2"]["current"]
        cursor = current["player"]["cursor"]
        source = cursor["position"]
        if source is not None and source.copy() == position:
            return True
        edge = self.move_line(current, position)
        toll = self.toll_weight(current) if edge is not None and edge.get("key") else 0
        if self.bag_status(current, toll) == "OVERWEIGHT":
            return self.movement_error()
        return True

    def pay_route(self, current):
        super().pay_route(current)
        self.step_status = self.bag_status(current)

    def move_cursor(self, position):
        current = self.player_data["rlv2"]["current"]
        self.step_status = self.bag_status(current)
        moved = super().move_cursor(position)
        if moved and self.procedural_seed() is not None:
            if self.step_status == "LIMIT":
                apply_run_resource(current["player"]["property"], "HP", -1)
            self.grant_node_rewards(current)
        return moved

    def grant_node_rewards(self, current):
        theme = roguelike_theme(self.theme_id)
        inventory = current["inventory"]
        node = self.get_current_node()
        weight = current["module"]["fragment"]["totalWeight"] if "fragment" in current["module"] else 0
        rewards = []
        if node["type"] == self.get_node_type_int(self.theme_id, self.NodeType.SHOP):
            rewards.extend(sarkaz_route.node_into_rewards(theme, inventory, "BATTLE_SHOP"))
        if self.node_type_name(node) not in BATTLE_NODES:
            rewards.extend(sarkaz_route.node_into_rewards(theme, inventory, "NOBAT"))
            rewards.extend(sarkaz_route.weight_node_rewards(theme, inventory, weight))
        for item_id, count in rewards:
            self.grant_squad_reward(current, theme, item_id, count, "squad_node")
        self.grant_talent_node_rewards(current, theme, node)
        self.grant_step_gifts(current, theme, node)

    def current_impeccable_route(self):
        return self.player_data.extra_save.save_obj.get(RUN_PROGRESS, {}).get(SARKAZ_IMPECCABLE)

    def save_impeccable_route(self, route):
        """Set the state of the road; what was forged stays with it."""
        old = self.current_impeccable_route() or {}
        kept = {field: copy_mission_state(old[field]) for field in ("forged", "keyInstId") if field in old}
        self.player_data.extra_save.save_obj[RUN_PROGRESS][SARKAZ_IMPECCABLE] = {**kept, **route}

    def current_lotus_route(self):
        return self.player_data.extra_save.save_obj.get(RUN_PROGRESS, {}).get(SARKAZ_LOTUS)

    def save_lotus_route(self, route):
        self.player_data.extra_save.save_obj[RUN_PROGRESS][SARKAZ_LOTUS] = route

    def current_angel_route(self):
        return self.player_data.extra_save.save_obj.get(RUN_PROGRESS, {}).get(SARKAZ_ANGEL)

    def save_angel_route(self, route):
        self.player_data.extra_save.save_obj[RUN_PROGRESS][SARKAZ_ANGEL] = route
        self.restamp_refresh()

    def logical_floor(self, zone_index):
        portal = angel_route.angel_portal_context(self.current_angel_route(), zone_index=zone_index)
        if portal is not None:
            return portal["floor"]
        trip = self.current_portal_trip()
        return trip["floor"] if trip is not None and zone_index == trip["zone"] else super().logical_floor(zone_index)

    def current_portal_trip(self):
        return self.player_data.extra_save.save_obj.get(RUN_PROGRESS, {}).get(portal_route.PORTAL_TRIP)

    def select_hosted_scene(self, content, scene_id):
        choice = self.request_json.get("choice")
        _, teleport = portal_route.door(scene_id)
        if teleport is not None and choice == teleport:
            return self.enter_portal_zone(scene_id, choice)
        return super().select_hosted_scene(content, scene_id)

    def enter_portal_zone(self, scene_id, choice):
        current = self.player_data["rlv2"]["current"]
        player = current["player"]
        cursor = player["cursor"]
        scene = roguelike_pending(current, "SCENE")["content"]["scene"]
        if choice not in scene["choices"] or not scene["choices"][choice]:
            return self.refuse_node_choice()
        floor = self.logical_floor(cursor["zone"])
        progress = self.player_data.extra_save.save_obj[RUN_PROGRESS]
        if scene_id == portal_route.TRAVEL_SCENE:
            zone = self.build_travel_zone(floor)
        else:
            types = {
                name: self.get_node_type_int(self.theme_id, kind)
                for name, kind in (("battle", self.NodeType.BATTLE), ("elite", self.NodeType.ELITE_BATTLE))
            }
            battles, _, _ = stage_choices(self.theme_id)
            contents = node_contents(self.theme_id)
            zone, hosts = portal_route.build_portal_zone(
                floor, self.procedural_seed(), self.get_node_idx, types, battles,
                lambda kind, rng: contents[kind].enter_scene(self, rng),
            )
            for node_id, kind in hosts.items():
                register_host(progress, zone["index"], node_id, kind)
        progress[portal_route.PORTAL_TRIP] = {
            "floor": floor, "zone": zone["index"], "phase": "in", "parentCursor": copy_mission_state(cursor),
        }
        self.record_node_fact("choice_resolve", sceneId=scene_id, choiceId=choice)
        self.record_node_fact("node_complete")
        record_roguelike_visit(self.player_data)
        self.response["items"] = []
        self.stamp_node_refresh(zone)
        current["map"]["zones"][str(zone["index"])] = zone
        self.grant_secret_rewards(current)
        self.move_angel_cursor(player, {"zone": zone["index"], "position": None})

    def finish_portal_reward(self, current, trip):
        """Leave the side floor after its last fight, or replay that exit; False for any other reward."""
        player = current["player"]
        cursor = player["cursor"]
        if trip["phase"] == "returned":
            if (
                player["state"] == "WAIT_MOVE" and not len(player["pending"])
                and copy_mission_state(cursor) == trip["parentCursor"]
            ):
                self.replay_angel_zone(current)
                return True
            return False
        node = self.get_current_node() if cursor["zone"] == trip["zone"] and cursor["position"] is not None else None
        if node is None or node["next"] or "zone_end" in node or roguelike_pending(current, "BATTLE_REWARD") is None:
            return False
        progress = self.player_data.extra_save.save_obj[RUN_PROGRESS]
        progress[portal_route.PORTAL_TRIP] = {**trip, "phase": "returned"}
        portal_route.count_portal(progress)
        self.move_angel_cursor(player, copy_mission_state(trip["parentCursor"]))
        return True

    def prepare_procedural_floor(self, zone, floor, types):
        angel, lotus = self.current_angel_route(), self.current_lotus_route()
        impeccable = self.current_impeccable_route()
        if impeccable and impeccable["phase"] == "finale" and impeccable["floor"] == floor:
            zone["id"] = "zone_8"
            sarkaz_route.put_route_finale(zone, self.get_node_idx, types["boss"], None, impeccable_route.FINALE_STAGE)
            return zone
        if floor == 3 and (angel or lotus):
            sarkaz_route.add_angel_sources(zone, self.get_node_idx)
        elif floor == 5 and (lotus_route.petal_open(lotus) or lotus and lotus["phase"] == "awarded"):
            current = self.player_data["rlv2"]["current"]
            if has_route_relic(current, lotus_route.PETAL):
                if not any(node["type"] == STORY for node in zone["nodes"].values()):
                    sarkaz_route.put_epilogue(zone, self.get_node_idx, types["boss"], sarkaz_route.EPILOGUE)
                if lotus["phase"] != "awarded":
                    sarkaz_route.add_lotus_duel(zone, self.get_node_idx, DUEL)
        elif floor == 6:
            if lotus and lotus["phase"] == "finale":
                zone["id"] = "zone_7"
                sarkaz_route.put_route_finale(zone, self.get_node_idx, types["boss"], None, lotus_route.FINALE_STAGE)
            elif angel and angel["phase"] == "finale":
                sarkaz_route.put_route_finale(zone, self.get_node_idx, types["boss"], None, angel_route.FINALE_BOSS)
        # A floor of fixed columns is laid after this, so its cell comes with the placed nodes.
        if impeccable and floor < 6:
            self.add_impeccable_cells(zone, floor, impeccable)
        self.stamp_node_refresh(zone)
        return zone

    def add_impeccable_cells(self, zone, floor, route):
        """PRTS: 空无前兆 on floors II to V, 孤注一掷 on IV to VI; how often is local."""
        def falls(name, chances):
            rng = Random(f"{self.procedural_seed()}:{name}:{floor}")
            return rng.random() < floor_value(chances, floor)

        offered = floor in impeccable_route.OMEN_FLOORS and route["phase"] == "offered"
        if offered and falls("omen", economy("impeccable.omen_chance")):
            sarkaz_route.add_impeccable_omen(zone, floor, self.get_node_idx)
        if floor not in impeccable_route.FORGE_FLOORS:
            return
        module = self.player_data["rlv2"]["current"]["module"]
        pieces = copy_mission_state(module["fragment"]["fragments"]) if "fragment" in module else {}
        held = impeccable_route.forge_thought(pieces, self.forged_thoughts(route))
        # The thought may still come on floor V itself; on floor VI no battle stands before the cell.
        coming = floor == 5 and route["phase"] in ("prophecy", "despair")
        if (held is not None or coming) and falls("forge", economy("impeccable.forge_chance")):
            sarkaz_route.add_impeccable_forge(zone, floor, self.get_node_idx)

    @staticmethod
    def forged_thoughts(route):
        return tuple(copy_mission_state(route["forged"])) if "forged" in route else ()

    def horn_forces_reroll(self, theme, inventory, zone_id):
        return (
            refresh_route.force_reroll_type(theme, inventory) is not None
            and zone_id not in theme["gameConst"]["portalZones"].copy()
        )

    def refresh_limits(self, theme, inventory, zone_id):
        """Cells the server always refuses must not advertise a refresh."""
        forced = self.horn_forces_reroll(theme, inventory, zone_id)
        return {
            "refused": forced and self.current_angel_route() is None,
            # The angel branch charges the cost sequence, never the zone's free refresh.
            "zone_override": not forced,
        }

    def restamp_refresh(self):
        """Rewrite the visible zone's refresh fields after the refresh rules changed."""
        current = self.player_data["rlv2"]["current"]
        zone_key = str(current["player"]["cursor"]["zone"])
        zones = current["map"]["zones"]
        if zone_key not in zones:
            return
        progress = self.player_data.extra_save.save_obj.get(RUN_PROGRESS, {})
        theme = roguelike_theme(self.theme_id)
        zone, inventory = zones[zone_key], current["inventory"]
        refresh_route.stamp_refresh(
            theme, inventory, [node for _, node in zone["nodes"]],
            used=progress.get(refresh_route.LEDGER, {}).get(zone_key, {}),
            zone_used=zone_key in progress.get(refresh_route.ZONE_FREE, ()),
            hosted=refresh_route.refresh_hosts(self, zone_key),
            **self.refresh_limits(theme, inventory, zone["id"]),
        )

    def add_run_relic(self, item_id):
        slot = super().add_run_relic(item_id)
        theme = roguelike_theme(self.theme_id)
        if self.player_data.is_opening and refresh_route.changes_refresh(theme, item_id):
            self.restamp_refresh()
        return slot

    def stamp_node_refresh(self, zone):
        theme = roguelike_theme(self.theme_id)
        inventory = self.player_data["rlv2"]["current"]["inventory"]
        refresh_route.stamp_refresh(
            theme, inventory, zone["nodes"].values(), hosted=refresh_route.refresh_hosts(self, zone["index"]),
            **self.refresh_limits(theme, inventory, zone["id"]),
        )

    def place_floor_nodes(self, zone, floor):
        if self.draws_kinds(floor) and floor in economy("sacrifice.fixed_floors"):
            self.hold_sacrifice(zone, floor)
        if self.draws_kinds(floor):
            kept = (SACRIFICE, self.get_node_type_int(self.theme_id, self.NodeType.BATTLE))
            self.hold_duel(zone, floor, kept=kept)
            self.hold_entertainment(zone, floor, kept=(*kept, DUEL))
        super().place_floor_nodes(zone, floor)
        impeccable = self.current_impeccable_route()
        if impeccable and floor >= 6 and impeccable["phase"] != "finale":
            self.add_impeccable_cells(zone, floor, impeccable)
        self.stamp_node_refresh(zone)

    def hold_sacrifice(self, zone, floor):
        """Add a 失与得 to a floor on which none was drawn; its scene is drawn with those of the other cells."""
        nodes = zone["nodes"]
        if NODE_CONTENT["SACRIFICE"].room(self, floor) and all(node["type"] != SACRIFICE for node in nodes.values()):
            rng = Random(f"{self.procedural_seed()}:fixed-sacrifice:{floor}")
            node = sarkaz_route.spare_cell(nodes, self.get_node_idx, floor, rng)
            node.pop("stage", None)
            node["type"] = SACRIFICE

    def hold_duel(self, zone, floor, kept):
        """Add a 狭路相逢 to a floor on which none was drawn, with the chance of the floor."""
        nodes = zone["nodes"]
        rng = Random(f"{self.procedural_seed()}:floor-duel:{portal_route.draw_name(zone, floor)}")
        if (
            DUEL_NODES.room(self, floor) and all(node["type"] != DUEL for node in nodes.values())
            and rng.random() < floor_value(economy("duel.floor_chance"), floor)
            and (node := sarkaz_route.spare_cell(nodes, self.get_node_idx, floor, rng, kept=kept)) is not None
        ):
            node.pop("stage", None)
            node["type"] = DUEL

    def hold_entertainment(self, zone, floor, kept):
        """Add a 兴致盎然 to a floor, with the chance of the floor."""
        rng = Random(f"{self.procedural_seed()}:floor-entertainment:{portal_route.draw_name(zone, floor)}")
        if (
            rng.random() < floor_value(economy("entertainment.floor_chance"), floor)
            and (node := sarkaz_route.spare_cell(zone["nodes"], self.get_node_idx, floor, rng, kept=kept)) is not None
        ):
            node.pop("stage", None)
            node["type"] = NODE_KINDS["ENTERTAINMENT"]

    def apply_investigation_floor(self, zone, floor, seed, types, preset):
        """Give the battles of a floor the stages of the floor which its rows name."""
        source = self.stage_source(floor)
        if source == floor:
            return
        battles, _, _ = stage_choices(self.theme_id)
        rng = Random(f"{seed}:stages-of-floor:{floor}")
        for kind, letter in (("battle", "n"), ("elite", "e")):
            stages = available_stages(battles, source, letter)
            stages = cycle(rng.sample(stages, len(stages)))
            for node in zone["nodes"].values():
                if node["type"] == types[kind]:
                    node["stage"] = next(stages)

    def stage_source(self, floor):
        return floor_value(economy("battle.stage_floors"), floor)

    def lotus_tail_context(self, current, scene_id):
        progress = self.player_data.extra_save.save_obj[RUN_PROGRESS]
        facts = progress.get("facts", ())
        oath = sarkaz_route.formula()["rewardId"]
        crown = any(
            fact["kind"] == "choice_resolve" and fact["floor"] == 2 and fact["choiceId"] == sarkaz_route.CROWN_CHOICE
            for fact in facts
        )
        alchemy = any(
            fact["kind"] == "item_gain" and fact.get("source") == "alchemy" and fact["itemId"] == oath
            for fact in facts
        )
        return {
            "floor": self.logical_floor(current["player"]["cursor"]["zone"]), "scene_id": scene_id,
            "has_lotus": has_route_relic(current, lotus_route.LOTUS), "oath_confirmed": crown and alchemy,
            "has_oath": has_route_relic(current, oath),
            "ancestor": has_route_relic(current, sarkaz_route.ANCESTOR),
        }

    def lotus_scene_choices(self, current, scene_id):
        lotus = self.current_lotus_route()
        if lotus is None:
            return None
        if scene_id == sarkaz_route.ANGEL_INPUT_SCENES[1]:
            progress = self.player_data.extra_save.save_obj[RUN_PROGRESS]
            choices = ["choice_leave"]
            if not progress.get(sarkaz_route.SACRIFICE_COMMIT):
                if self.current_angel_route() is not None:
                    choices.insert(0, "choice_ro4_sacrifice1_2")
                if lotus["phase"] == "offered":
                    choices.insert(0, "choice_ro4_sacrifice1_11")
            return choices
        if scene_id == sarkaz_route.LOTUS_DUEL_SCENE:
            return (
                ("choice_ro4_sala1_4", "choice_leave")
                if lotus["phase"] == "petal" and has_route_relic(current, lotus_route.PETAL)
                else ("choice_leave",)
            )
        if scene_id == lotus_route.EPILOGUE:
            return lotus_route.lotus_tail_choices(lotus, **self.lotus_tail_context(current, scene_id)) or None
        return sarkaz_route.LOTUS_SCENES.get(scene_id)

    def uses_angel_scene(self, scene_id):
        return (
            self.current_angel_route() is not None and scene_id in angel_route.SCENE_CHOICES
            or self.current_lotus_route() is not None and scene_id in ("scene_ro4_res5_enter", "scene_ro4_res5_1")
        )

    def is_story_scene(self, scene_id):
        current = self.player_data["rlv2"]["current"]
        return (
            self.current_impeccable_route() is not None and scene_id in sarkaz_route.IMPECCABLE_SCENES
            or self.uses_angel_scene(scene_id) or self.lotus_scene_choices(current, scene_id) is not None
            or super().is_story_scene(scene_id)
        )

    def story_scene(self, scene_id):
        current = self.player_data["rlv2"]["current"]
        if self.current_impeccable_route() is not None and scene_id in sarkaz_route.IMPECCABLE_SCENES:
            return self.impeccable_scene(current, scene_id)
        if choices := self.lotus_scene_choices(current, scene_id):
            return route_scene(
                self.theme_id, scene_id, choices, {"choice_ro4_sacrifice1_12": ((lotus_route.PETAL, 1),)},
                costs={"choice_ro4_sala1_4": ((lotus_route.IDEA, 2),)},
            )
        if self.uses_angel_scene(scene_id):
            route = self.current_angel_route()
            pending = angel_route.angel_pending(scene_id, route["phase"] if route else None)
            self.close_unpayable(current, pending)
            return pending
        return super().story_scene(scene_id)

    def show_story_scene(self, scene_id):
        if scene_id == impeccable_route.FORGE and self.current_impeccable_route() is not None:
            bag = self.player_data["rlv2"]["current"]["module"]["fragment"]["fragments"]
            forged = self.forged_thoughts(self.current_impeccable_route())
            scene_id = impeccable_route.forge_scene(copy_mission_state(bag), forged)
        super().show_story_scene(scene_id)

    def impeccable_location(self, current):
        cursor = current["player"]["cursor"]
        zone = current["map"]["zones"][str(cursor["zone"])]
        return self.logical_floor(cursor["zone"]), zone["id"]

    def impeccable_scene(self, current, scene_id):
        rewards, costs = {}, {}
        if scene_id == sarkaz_route.IMPECCABLE_OMEN:
            choices = ("choice_ro4_fin3_1", "choice_ro4_fin3_2")
            rewards[choices[0]] = ((impeccable_route.PROPHECY, 1),)
        elif scene_id.endswith("_enter"):
            route = self.current_impeccable_route()
            forge = scene_id.removesuffix("_enter")
            forge, stop, leave = (impeccable_route.forge_choice(forge, number) for number in (1, 2, 3))
            plan = self.impeccable_forge_plan(current, scene_id, forge)
            choices = (leave,)
            if plan is not None:
                choices = (forge, stop, leave)
                costs = {choice: ((plan["thought"], 1),) for choice in (forge, stop)}
                rewards[forge] = tuple((item_id, 1) for item_id in plan["relicIds"])
        else:
            choices = ("choice_leave",)
        return route_scene(self.theme_id, scene_id, choices, rewards, costs=costs)

    def impeccable_forge_plan(self, current, scene_id, choice_id):
        floor, _ = self.impeccable_location(current)
        return impeccable_route.impeccable_forge(
            copy_mission_state(self.current_impeccable_route()), floor=floor, scene_id=scene_id, choice_id=choice_id,
            fragments=copy_mission_state(current["module"]["fragment"]["fragments"]),
            held_relics=[relic["id"] for _, relic in current["inventory"]["relic"]],
        )

    def select_impeccable_scene(self, current, scene_id):
        choice = self.request_json.get("choice")
        pending = roguelike_pending(current, "SCENE")["content"]["scene"]["choices"]
        if choice not in pending or not pending[choice]:
            return self.unavailable_theme_action()
        route = self.current_impeccable_route()
        node = self.get_current_node()
        expected = sarkaz_route.IMPECCABLE_OMEN if scene_id.startswith("scene_ro4_fin3") else impeccable_route.FORGE
        if "realContent" not in node or node["realContent"]["scene"] != expected:
            return self.unavailable_theme_action()

        fragment = current["module"]["fragment"]
        if choice in ("choice_leave", *impeccable_route.FORGE_LEAVES):
            self.record_node_fact("choice_resolve", sceneId=scene_id, choiceId=choice)
            self.response["items"] = []
            return self.finish_story_scene()
        if scene_id == sarkaz_route.IMPECCABLE_OMEN:
            floor, _ = self.impeccable_location(current)
            plan = impeccable_route.impeccable_omen(route, floor=floor, scene_id=scene_id, choice_id=choice)
        else:
            plan = self.impeccable_forge_plan(current, scene_id, choice)
        if plan is None:
            return self.unavailable_theme_action()
        if plan.get("usedIds"):
            self.spend_fragments(fragment, plan)
        state = copy_mission_state(plan["state"])
        relic_ids = plan.get("relicIds", [])
        if plan.get("relicId"):
            relic_ids = [plan["relicId"]]
        if plan["randomRelic"]:
            theme = roguelike_theme(self.theme_id)
            candidates = available_run_relics(theme, current["inventory"], grade=current["game"]["modeGrade"])
            if candidates:
                relic_ids = [draw_relics(run_random, candidates, 1, economy("event.relic_rarity"))[0][0]]

        items = []
        for item_id in relic_ids:
            slot = self.add_run_relic(item_id)
            if item_id == impeccable_route.PROPHECY:
                state["prophecyInstId"] = slot
            elif item_id == impeccable_route.FINAL_KEY:
                state["keyInstId"] = slot
            items.append({"id": item_id, "count": 1, "type": "RELIC"})
            record_roguelike_fact(
                self.player_data, "item_gain", itemId=item_id, count=1, source="scene",
            )
        self.save_impeccable_route(state)
        self.record_node_fact("choice_resolve", sceneId=scene_id, choiceId=choice)
        self.response["items"] = items
        self.show_story_scene(plan["sceneId"])

    def replay_impeccable_choice(self, current):
        choice = self.request_json.get("choice")
        if choice not in ("choice_ro4_fin3_1", "choice_ro4_fin3_2", *impeccable_route.FORGE_CHOICES):
            return
        facts = self.player_data.extra_save.save_obj[RUN_PROGRESS].get("facts", ())
        player = current["player"]
        position = player["cursor"]["position"]
        if not facts or position is None:
            return
        last = facts[-1]
        floor = self.logical_floor(player["cursor"]["zone"])
        pending = roguelike_pending(current, "SCENE")
        expected = roguelike_theme(self.theme_id)["choices"][choice]["nextSceneId"]
        if (
            last["kind"] != "choice_resolve" or last["choiceId"] != choice or last["floor"] != floor
            or last["nodeId"] != self.get_current_node()["index"]
            or pending is None or pending["content"]["scene"]["id"] != expected
        ):
            return
        self.replay_player_pending(player, position.copy())
        delta = self.replay_delta["rlv2"]["current"]
        delta["inventory"] = {"relic": copy_mission_state(current["inventory"]["relic"])}
        if choice in impeccable_route.FORGE_CHOICES:
            delta["module"] = {"fragment": copy_mission_state(current["module"]["fragment"])}
        self.response["items"] = []
        return self.movement_response()

    def spend_fragments(self, fragment, order):
        for index in order["usedIds"]:
            piece = fragment["fragments"][index]
            piece["used"] = True
            self.lose_wish(piece["id"])
        fragment["totalWeight"] -= order["spentWeight"]
        self.show_merchant(self.player_data["rlv2"]["current"])

    def rlv2_rerollNode(self):
        current = self.player_data["rlv2"]["current"]
        cursor = current["player"]["cursor"]
        node_id = str(self.request_json.get("nodeIndex", ""))
        theme = roguelike_theme(self.theme_id)
        zone_key = str(cursor["zone"])
        zones = current["map"]["zones"]
        if zone_key not in zones or node_id not in zones[zone_key]["nodes"]:
            return self.unavailable_theme_action()
        target = zones[zone_key]["nodes"][node_id]
        if "realContent" in target and target["realContent"]["scene"] == angel_route.PORTAL_SCENE:
            return self.replay_horn_reroll(current, zone_key, node_id)
        if self.horn_forces_reroll(theme, current["inventory"], zones[zone_key]["id"]):
            return self.reroll_angel_node(current, theme, zone_key, node_id)
        return self.reroll_ordinary_node(current, theme, zone_key, node_id)

    def commit_node_refresh(self, current, theme, zone_key, node_id, *, zone_free=False):
        progress = self.player_data.extra_save.save_obj[RUN_PROGRESS]
        ledger = progress.setdefault(refresh_route.LEDGER, {}).setdefault(zone_key, {})
        ledger[node_id] = ledger.get(node_id, 0) + 1
        if zone_free:
            progress.setdefault(refresh_route.ZONE_FREE, []).append(zone_key)
        self.restamp_refresh()

    def replay_horn_reroll(self, current, zone_key, node_id):
        """The horn's refresh sent again: the cell already shows what it made."""
        fragment = current["module"]["fragment"]
        node = copy_mission_state(current["map"]["zones"][zone_key]["nodes"][node_id])
        self.replay_delta = {"rlv2": {"current": {
            "map": {"zones": {zone_key: {"nodes": {node_id: node}}}},
            "module": {"fragment": {
                "totalWeight": fragment["totalWeight"],
                "fragments": copy_mission_state(fragment["fragments"]),
            }},
        }}}
        lost = [field for field in ("stage", "refresh") if field not in node]
        return self.movement_response(deleted={"rlv2": {"current": {
            "map": {"zones": {zone_key: {"nodes": {node_id: lost}}}},
        }}})

    def rerollable_nodes(self, current, zone_key):
        """Ids of the cells of this zone which 更换 can still take."""
        player = current["player"]
        cursor = player["cursor"]
        zone = copy_mission_state(current["map"]["zones"][zone_key])
        visited = {
            (step["position"]["x"], step["position"]["y"])
            for _, step in player["trace"] if step["zone"] == cursor["zone"]
        }
        origin = cursor["position"].copy() if cursor["position"] is not None else None
        hosted = refresh_route.refresh_hosts(self, cursor["zone"])
        return refresh_route.refresh_targets(zone["nodes"], origin, visited, hosted=hosted)

    def reroll_angel_node(self, current, theme, zone_key, node_id):
        """PRTS: with 先知长角 every refresh outside 诡谲断章 brings the 命运所指 of 待诉说的真相."""
        player = current["player"]
        cursor = player["cursor"]
        if (
            player["state"] != "WAIT_MOVE" or len(player["pending"])
            or node_id not in self.rerollable_nodes(current, zone_key)
        ):
            return self.unavailable_theme_action()
        progress = self.player_data.extra_save.save_obj[RUN_PROGRESS]
        used = progress.get(refresh_route.LEDGER, {}).get(zone_key, {}).get(node_id, 0)
        if used >= refresh_route.refresh_capacity(theme, current["inventory"]):
            return self.unavailable_theme_action()
        fragment = current["module"]["fragment"]
        order = angel_route.angel_reroll(
            self.current_angel_route(),
            has_horn=has_route_relic(current, angel_route.HORN),
            fragments=copy_mission_state(fragment["fragments"]),
            cost=refresh_route.refresh_cost(theme, current["inventory"], used),
        )
        if order is None:
            return self.unavailable_theme_action()
        self.spend_fragments(fragment, order)
        self.save_angel_route(order["state"])
        target = current["map"]["zones"][zone_key]["nodes"][node_id]
        refresh_route.release_host(self, cursor["zone"], target)
        # The source table labels this STORY_HIDDEN. The local scene uses the existing story node.
        put_scene(target, STORY, order["sceneId"])
        self.commit_node_refresh(current, theme, zone_key, node_id)
        self.record_node_fact("node_reroll", targetNodeId=node_id, fragmentIds=order["usedIds"])

    def reroll_ordinary_node(self, current, theme, zone_key, node_id):
        player = current["player"]
        cursor = player["cursor"]
        progress = self.player_data.extra_save.save_obj[RUN_PROGRESS]
        if player["state"] != "WAIT_MOVE" or len(player["pending"]):
            return self.unavailable_theme_action()
        zone = copy_mission_state(current["map"]["zones"][zone_key])
        nodes = zone["nodes"]
        hosted = refresh_route.refresh_hosts(self, cursor["zone"])
        if node_id not in self.rerollable_nodes(current, zone_key):
            return self.unavailable_theme_action()

        battles, _, _ = stage_choices(self.theme_id)
        floor = self.logical_floor(cursor["zone"])
        if cursor["zone"] == angel_route.PORTAL_INDEX:
            floors = angel_route.PORTAL_REFRESH_FLOORS
        elif cursor["zone"] >= portal_route.ZONE_BASE and not portal_route.is_travel(cursor["zone"]):
            floors = portal_route.stage_floors(floor)
        else:
            floors = (self.stage_source(floor),)
        taken = {node["stage"] for node in nodes.values() if "stage" in node}
        pools = {}
        for kind, letter in (("BATTLE_NORMAL", "n"), ("BATTLE_ELITE", "e")):
            stages = portal_route.floor_stages(battles, floors, letter)
            # A stage comes again on a floor only when no other is left.
            pools[kind] = [stage for stage in stages if stage not in taken] or stages
        # Runs saved before every run had the fragment module lack it until restored; without one nothing can be paid.
        fragment = current["module"]["fragment"] if "fragment" in current["module"] else None
        ledger = progress.get(refresh_route.LEDGER, {}).get(zone_key, {})
        plan = refresh_route.plan_node_refresh(
            theme, current["inventory"], zone_id=zone["id"],
            from_kind=refresh_route.node_kind(nodes[node_id], hosted), used=ledger.get(node_id, 0),
            zone_used=zone_key in progress.get(refresh_route.ZONE_FREE, ()),
            fragments=copy_mission_state(fragment["fragments"]) if fragment is not None else {}, stage_pools=pools,
            seed=f"{self.procedural_seed()}:{zone_key}:{node_id}:refresh",
            offered=refresh_route.hostable_kinds(self, theme, cursor["zone"], zone["id"], node_id),
        )
        if plan is None:
            return self.unavailable_theme_action()

        target = current["map"]["zones"][zone_key]["nodes"][node_id]
        if plan["toKind"] in refresh_route.HOSTED_KINDS:
            if not refresh_route.host_rerolled_node(self, cursor["zone"], target, plan["toKind"]):
                return self.unavailable_theme_action()
        else:
            refresh_route.release_host(self, cursor["zone"], target)
            target["type"] = refresh_route.NODE_TYPES[plan["toKind"]]
            if plan["stageId"] is not None:
                target["stage"] = plan["stageId"]
            elif "stage" in target:
                del target["stage"]
        if plan["usedIds"]:
            self.spend_fragments(fragment, plan)
        self.commit_node_refresh(current, theme, zone_key, node_id, zone_free=plan["free"] == "zone")
        self.corner_rolled(current, plan["toKind"])
        self.record_node_fact(
            "node_reroll", targetNodeId=node_id, fromType=plan["fromKind"], toType=plan["toKind"],
            cost=plan["cost"], fragmentIds=plan["usedIds"], free=plan["free"],
        )

    def rlv2_selectChoice(self):
        current = self.player_data["rlv2"]["current"]
        if self.current_impeccable_route() is not None and (replay := self.replay_impeccable_choice(current)):
            return replay
        if self.current_lotus_route() is not None and (replay := self.replay_lotus_choice(current)):
            return replay
        if replay := self.replay_portal_entry(current, self.current_portal_trip()):
            return replay
        route = self.current_angel_route()
        if route is not None:
            current = self.player_data["rlv2"]["current"]
            player = current["player"]
            cursor = player["cursor"]
            choice = self.request_json.get("choice")
            pending = roguelike_pending(current, "SCENE")
            if (
                choice == "choice_ro4_eportal1_1" and route["phase"] == "paid" and pending is not None
                and pending["content"]["scene"]["id"] == "scene_ro4_eportal1_1"
                and cursor["position"] is not None and self.get_current_node()["index"] == route["nodeId"]
            ):
                self.response["items"] = []
                self.replay_player_pending(player, cursor["position"].copy())
                delta = self.replay_delta["rlv2"]["current"]
                delta["module"] = {"fragment": copy_mission_state(current["module"]["fragment"])}
                return self.movement_response()
            if (
                choice == "choice_ro4_eportal1_3" and route["phase"] == "in_portal"
                and cursor["zone"] == angel_route.PORTAL_INDEX and cursor["position"] is None
                and player["state"] == "WAIT_MOVE" and not len(player["pending"])
            ):
                self.response["items"] = []
                self.replay_angel_zone(current)
                delta = self.replay_delta["rlv2"]["current"]
                delta["module"] = {"fragment": copy_mission_state(current["module"]["fragment"])}
                delta["player"]["property"] = {"gold": player["property"]["gold"]}
                delta["inventory"] = {"relic": copy_mission_state(current["inventory"]["relic"])}
                return self.movement_response()
        return super().rlv2_selectChoice()

    def paid_portal_retry(self, current):
        """The choice that paid for the door is sent again while its follow-up scene is still pending."""
        pending = roguelike_pending(current, "SCENE")
        if pending is None or current["player"]["cursor"]["position"] is None:
            return False
        scene_id = pending["content"]["scene"]["id"]
        paid, _ = portal_route.door(scene_id)
        return (
            paid is not None and self.request_json.get("choice") == paid
            and self.hosted_content(scene_id) is not None
        )

    def select_hosted_choice(self):
        if self.player_data.is_opening and self.paid_portal_retry(self.player_data["rlv2"]["current"]):
            return False
        return super().select_hosted_choice()

    def replay_portal_entry(self, current, trip):
        player = current["player"]
        cursor = player["cursor"]
        if self.paid_portal_retry(current):
            self.response["items"] = []
            self.replay_player_pending(player, cursor["position"].copy())
            delta = self.replay_delta["rlv2"]["current"]
            delta["module"] = {"fragment": copy_mission_state(current["module"]["fragment"])}
            return self.movement_response()
        if trip is None or not (
            trip["phase"] == "in" and self.request_json.get("choice") == portal_route.entry_choice(trip)
            and cursor["zone"] == trip["zone"] and cursor["position"] is None
            and player["state"] == "WAIT_MOVE" and not len(player["pending"])
        ):
            return None
        self.response["items"] = []
        self.replay_angel_zone(current)
        delta = self.replay_delta["rlv2"]["current"]
        delta["module"] = {"fragment": copy_mission_state(current["module"]["fragment"])}
        delta["player"]["property"] = {"gold": player["property"]["gold"]}
        delta["inventory"] = {"relic": copy_mission_state(current["inventory"]["relic"])}
        return self.movement_response()

    def apply_scene_ending_choice(self, player, choice_id):
        if choice_id not in sarkaz_route.ANCESTOR_TAIL:
            return super().apply_scene_ending_choice(player, choice_id)
        current = self.player_data["rlv2"]["current"]
        zone = current["map"]["zones"][str(player["cursor"]["zone"])]
        pos = self.get_current_node()["next"][0]
        stage, _ = sarkaz_route.ANCESTOR_TAIL[choice_id]
        zone["nodes"][self.get_node_idx(pos["x"], pos["y"])]["stage"] = stage
        if choice_id == "choice_ro4_end1_3":
            player["toEnding"] = sarkaz_route.ALTERNATE_ENDING
            player["chgEnding"] = true
        return True

    def select_story_scene(self, scene_id):
        current = self.player_data["rlv2"]["current"]
        if self.current_impeccable_route() is not None and scene_id in sarkaz_route.IMPECCABLE_SCENES:
            return self.select_impeccable_scene(current, scene_id)
        if self.lotus_scene_choices(current, scene_id) is not None:
            return self.select_lotus_scene(current, scene_id)
        if not self.uses_angel_scene(scene_id):
            return super().select_story_scene(scene_id)
        route = self.current_angel_route()
        player = current["player"]
        cursor = player["cursor"]
        choice = self.request_json.get("choice")
        scene = roguelike_pending(current, "SCENE")["content"]["scene"]
        if choice not in scene["choices"] or not scene["choices"][choice]:
            return self.unavailable_theme_action()
        floor = self.logical_floor(cursor["zone"])
        node_id = self.get_current_node()["index"]
        fragment = current["module"]["fragment"]
        if choice == "choice_ro4_eportal1_1":
            order = angel_route.angel_pay_portal(
                route, node_id=node_id, choice=choice, fragments=copy_mission_state(fragment["fragments"]),
            )
            if order is None:
                return self.unavailable_theme_action()
            self.spend_fragments(fragment, order)
            self.save_angel_route(order["state"])
        elif choice == "choice_ro4_eportal1_3":
            node_types = {
                "elite": self.get_node_type_int(self.theme_id, self.NodeType.ELITE_BATTLE),
                "boss": self.get_node_type_int(self.theme_id, self.NodeType.BOSS_BATTLE),
                "story": STORY,
            }
            battles, _, _ = stage_choices(self.theme_id)
            emergency = available_stages(battles, angel_route.PORTAL_STAGE_FLOOR, "e")
            plan = angel_route.angel_enter_portal(
                route, floor=floor, node_id=node_id, choice=choice,
                parent_cursor=copy_mission_state(cursor), node_types=node_types, node_index=self.get_node_idx,
                stages=Random(f"{self.procedural_seed()}:angel-zone").sample(emergency, 2),
            )
            if plan is None:
                return self.unavailable_theme_action()
            self.record_node_fact("choice_resolve", sceneId=scene_id, choiceId=choice)
            self.response["items"] = []
            self.save_angel_route(plan["state"])
            self.stamp_node_refresh(plan["zone"])
            current["map"]["zones"][str(angel_route.PORTAL_INDEX)] = plan["zone"]
            self.grant_secret_rewards(current)
            self.move_angel_cursor(player, plan["cursor"])
            return
        elif scene_id == "scene_ro4_end2_2" and choice == "choice_leave":
            plan = angel_route.angel_exit_portal(route, zone_index=cursor["zone"], declined=True)
            if plan is None:
                return self.unavailable_theme_action()
            self.record_node_fact("choice_resolve", sceneId=scene_id, choiceId=choice)
            self.response["items"] = []
            record_roguelike_visit(self.player_data)
            self.return_from_angel_portal(player, plan)
            return

        additional = angel_route.angel_pending(scene_id)["content"]["scene"]["choiceAdditional"]
        # The page of an older save may offer to leave where the scene no longer does.
        items = additional[choice]["rewards"] if choice in additional else []
        for item in items:
            if item["type"] == "FRAGMENT":
                for _ in range(item["count"]):
                    sarkaz_route.add_fragment(current, item["id"], int(faketime()))
            else:
                self.add_run_relic(item["id"])
            record_roguelike_fact(
                self.player_data, "item_gain", itemId=item["id"], count=item["count"], source="scene",
            )
        self.record_node_fact("choice_resolve", sceneId=scene_id, choiceId=choice)
        self.response["items"] = items
        if next_scene := roguelike_theme(self.theme_id)["choices"][choice]["nextSceneId"]:
            self.show_story_scene(next_scene)
        else:
            self.finish_story_scene()

    def select_lotus_scene(self, current, scene_id):
        choice = self.request_json.get("choice")
        player = current["player"]
        cursor = player["cursor"]
        pending = roguelike_pending(current, "SCENE")["content"]["scene"]["choices"]
        if choice not in pending or not pending[choice]:
            return self.unavailable_theme_action()
        progress = self.player_data.extra_save.save_obj[RUN_PROGRESS]
        route = progress[SARKAZ_LOTUS]
        floor = self.logical_floor(cursor["zone"])
        node = self.get_current_node()
        next_scene = roguelike_theme(self.theme_id)["choices"][choice]["nextSceneId"]
        items = []
        if choice == "choice_ro4_sacrifice1_2":
            if progress.get(sarkaz_route.SACRIFICE_COMMIT) is not None:
                return self.unavailable_theme_action()
            progress[sarkaz_route.SACRIFICE_COMMIT] = "angel"
        elif choice in ("choice_ro4_sacrifice1_11", "choice_ro4_sacrifice1_12"):
            prop = player["property"]
            plan = lotus_route.lotus_petal(
                route, scene_id=scene_id, choice=choice,
                committed=progress.get(sarkaz_route.SACRIFICE_COMMIT), gold=prop["gold"],
            )
            if plan is None:
                return self.unavailable_theme_action()
            progress[sarkaz_route.SACRIFICE_COMMIT] = "lotus"
            self.save_lotus_route(plan["state"])
            prop["gold"] -= plan["goldCost"]
            if plan["goldCost"]:
                self.record_node_fact(
                    "item_spend", itemId=f"{self.theme_id}_gold", count=plan["goldCost"], source="scene",
                )
            if item_id := plan["relicId"]:
                self.add_run_relic(item_id)
                items.append({"id": item_id, "count": 1, "type": "RELIC"})
        elif choice == "choice_ro4_sala1_4":
            fragment = current["module"]["fragment"]
            plan = lotus_route.lotus_pay_duel(
                route, floor=floor, scene_id=scene_id, node_id=node["index"], choice=choice,
                has_petal=has_route_relic(current, lotus_route.PETAL), fragments=copy_mission_state(fragment["fragments"]),
            )
            if plan is None:
                return self.unavailable_theme_action()
            self.spend_fragments(fragment, plan)
            self.save_lotus_route(plan["state"])
        elif choice == "choice_ro4_sala1_5":
            plan = lotus_route.lotus_open_duel(
                route, floor=floor, scene_id=scene_id, node_id=node["index"], choice=choice,
                has_petal=has_route_relic(current, lotus_route.PETAL),
            )
            if plan is None:
                return self.unavailable_theme_action()
            self.save_lotus_route(plan["state"])
            node["type"] = self.get_node_type_int(self.theme_id, self.NodeType.DUEL)
            del node["realContent"]
            offer_node_battle(self, current, plan["stageId"])
        elif choice in lotus_route.HARD_TAIL:
            zone = current["map"]["zones"][str(cursor["zone"])]
            following = node["next"][0]
            boss = zone["nodes"][self.get_node_idx(following["x"], following["y"])]
            plan = lotus_route.lotus_choose_tail(
                route, choice=choice, boss_stage_id=boss["stage"], **self.lotus_tail_context(current, scene_id),
            )
            if plan is None:
                return self.unavailable_theme_action()
            self.save_lotus_route(plan["state"])
            boss["stage"] = plan["stageId"]
            items.append({"id": plan["featureId"], "count": 1, "type": "FEATURE"})

        for item in items:
            record_roguelike_fact(
                self.player_data, "item_gain", itemId=item["id"], count=item["count"], source="scene",
            )
        self.record_node_fact("choice_resolve", sceneId=scene_id, choiceId=choice)
        self.response["items"] = items
        if choice == "choice_ro4_sala1_5":
            return
        if next_scene:
            self.show_story_scene(next_scene)
        else:
            self.finish_story_scene()

    def replay_lotus_choice(self, current):
        choice = self.request_json.get("choice")
        next_scene = sarkaz_route.LOTUS_CHOICE_FOLLOWUP.get(choice)
        if next_scene is None and choice not in lotus_route.BOAT_CHOICES:
            return
        player = current["player"]
        cursor = player["cursor"]
        progress = self.player_data.extra_save.save_obj[RUN_PROGRESS]
        facts = progress.get("facts", ())
        if not facts or cursor["position"] is None:
            return
        node = self.get_current_node()
        last = facts[-1]
        if (
            last["kind"] != "choice_resolve" or last["choiceId"] != choice
            or last["floor"] != self.logical_floor(cursor["zone"]) or last["nodeId"] != node["index"]
        ):
            return
        deleted = None
        if next_scene:
            pending = roguelike_pending(current, "SCENE")
            if pending is None or pending["content"]["scene"]["id"] != next_scene:
                return
        else:
            if (
                roguelike_pending(current, "BATTLE") is None
                or "stage" not in node or node["stage"] != lotus_route.DUEL_STAGE
            ):
                return
            if "realContent" not in node:
                deleted = {"rlv2": {"current": {"map": {"zones": {
                    str(cursor["zone"]): {"nodes": {node["index"]: ["realContent"]}},
                }}}}}
        self.replay_angel_zone(current)
        delta = self.replay_delta["rlv2"]["current"]
        if choice == "choice_ro4_sacrifice1_12":
            delta["player"]["property"] = {"gold": player["property"]["gold"]}
            delta["inventory"] = {"relic": copy_mission_state(current["inventory"]["relic"])}
        elif choice in lotus_route.PETAL_CHOICES:
            delta["module"] = {"fragment": copy_mission_state(current["module"]["fragment"])}
        self.response["items"] = []
        return self.movement_response(deleted=deleted)

    def impeccable_battle_context(self, current, stage_id):
        floor, zone_id = self.impeccable_location(current)
        return {"floor": floor, "zoneId": zone_id, "nodeId": self.get_current_node()["index"], "stageId": stage_id}

    def rlv2_moveAndBattleStart(self):
        super().rlv2_moveAndBattleStart()
        route = self.current_impeccable_route()
        if route is None or self.replay_delta is not None or "battleId" not in self.response:
            return
        current = self.player_data["rlv2"]["current"]
        stage_id = self.get_current_node()["stage"]
        context = self.impeccable_battle_context(current, stage_id)
        projection = impeccable_route.impeccable_shadow_start(
            route, floor=context["floor"], zone_id=context["zoneId"], node_id=context["nodeId"], stage_id=stage_id,
            relics=copy_mission_state(current["inventory"]["relic"]),
        )
        if projection is None:
            return
        pending = current["player"]["pending"].copy()
        battle = pending[0]["content"]["battle"]
        if len(battle["enemyHpInfo"]):
            return
        binding = projection["binding"]
        battle["enemyHpInfo"] = impeccable_route.shadow_life(binding)
        theme = roguelike_theme(self.theme_id)
        battle["unKeepBuff"].extend(
            buff.copy() for _, buff in theme["relics"][impeccable_route.PROPHECY]["buffs"]
            if buff["key"] == "level_hidden_group_enable"
        )
        route["battle"] = binding
        current["player"]["pending"] = pending

    def active_inspiration(self):
        module = self.player_data["rlv2"]["current"]["module"]
        if module is None or "fragment" not in module or "currInspiration" not in module["fragment"]:
            return None
        return module["fragment"]["currInspiration"]

    def rlv2_useInspiration(self):
        current = self.player_data["rlv2"]["current"]
        if not self.fragment_actions_open(current):
            return self.unavailable_theme_action()
        fragment = current["module"]["fragment"]
        index = str(self.request_json.get("fragmentIndex", ""))
        active = self.active_inspiration()
        if active is not None and active["instId"] == index:
            self.replay_delta = {"rlv2": {"current": {
                "module": {"fragment": copy_mission_state(fragment)},
                "inventory": {"relic": copy_mission_state(current["inventory"]["relic"])},
                "player": {"property": copy_mission_state(current["player"]["property"])},
            }}}
            return
        if LEFT_BATTLE in self.player_data.extra_save.save_obj[RUN_PROGRESS]:
            # That battle comes back as it was started, with the effect it had then.
            push(self.response, message("buildingUnlockWorkshopFormula", {
                "alert": [{"text": "请先完成上次中断的战斗，本次未使用灵感。", "param": []}],
            }))
            return self.unavailable_theme_action()
        order = inspiration_route.use_inspiration(copy_mission_state(fragment["fragments"]), index)
        if order is None:
            return self.unavailable_theme_action()
        self.spend_fragments(fragment, order)
        fragment["currInspiration"] = order["inspiration"]
        theme = roguelike_theme(self.theme_id)
        add_relic_layers(theme, current, "layer_inspiration")
        for fields in sarkaz_route.held_fields(theme, current["inventory"], "inspiration_extra_reward"):
            self.grant_squad_reward(
                current, theme, fields["id"]["valueStr"], int(fields["count"]["value"]), "squad_inspiration",
            )
        self.record_node_fact(
            "inspiration_use", fragmentInstId=order["inspiration"]["instId"], fragmentId=order["inspiration"]["id"],
        )

    def replay_player_pending(self, player, position):
        super().replay_player_pending(player, position)
        self.replay_delta["rlv2"]["current"]["player"]["property"] = copy_mission_state(player["property"])

    def fragment_actions_open(self, current):
        """Not in a battle; the page of an offered one, also one that was left, still opens the thoughts."""
        if "fragment" not in current["module"]:
            return False
        return not any(
            event["type"] == "GAME_SETTLE" or event["type"] == "BATTLE" and event["content"]["battle"]["state"] == 1
            for _, event in current["player"]["pending"]
        )

    def rlv2_loseFragment(self):
        current = self.player_data["rlv2"]["current"]
        if not self.fragment_actions_open(current):
            return self.unavailable_theme_action()
        fragment = current["module"]["fragment"]
        index = str(self.request_json.get("fragmentIndex", ""))
        progress = self.player_data.extra_save.save_obj[RUN_PROGRESS]
        if index in progress.get(sarkaz_route.DROPPED, []):
            self.replay_delta = {"rlv2": {"current": {"module": {"fragment": copy_mission_state(fragment)}}}}
            return
        order = sarkaz_route.drop_order(copy_mission_state(fragment["fragments"]), index)
        if order is None:
            return self.unavailable_theme_action()
        piece = fragment["fragments"][index].copy()
        self.spend_fragments(fragment, order)
        fragment["totalWeight"] = max(0, fragment["totalWeight"])
        progress[sarkaz_route.DROPPED] = [*progress.get(sarkaz_route.DROPPED, []), index]
        self.record_node_fact("fragment_drop", fragmentInstId=index, fragmentId=piece["id"], weight=piece["weight"])

    def rlv2_setTroopCarry(self):
        current = self.player_data["rlv2"]["current"]
        if not self.fragment_actions_open(current):
            return self.unavailable_theme_action()
        weights, reconciled = self.reconcile_carry(current)
        fragment = current["module"]["fragment"]
        new = sarkaz_route.carry_order(weights, self.request_json.get("troopCarry"), sarkaz_route.carry_slots())
        if new is None:
            return self.unavailable_theme_action()
        if new == fragment["troopCarry"].copy():
            if reconciled:
                return
            self.replay_delta = {"rlv2": {"current": {"module": {"fragment": {
                key: copy_mission_state(fragment[key])
                for key in ("troopCarry", "troopWeights", "limitWeight", "overWeight")
            }}}}}
            return
        old = sarkaz_route.carry_sum(fragment)
        fragment["troopCarry"] = new
        fragment["limitWeight"] += sarkaz_route.carry_sum(fragment) - old
        sarkaz_route.sync_over(fragment)
        self.record_node_fact("troop_carry", troopCarry=new, limitWeight=fragment["limitWeight"])

    def start_battle_pending(self, *, bound_stage_id=None):
        super().start_battle_pending(bound_stage_id=bound_stage_id)
        if not self.player_data.is_opening:
            return
        progress = self.player_data.extra_save.save_obj[RUN_PROGRESS]
        active = self.active_inspiration()
        progress.pop("inspirationBattle", None)
        if active is not None:
            progress["inspirationBattle"] = active["id"]

    def rlv2_battleFinish(self):
        current = self.player_data["rlv2"]["current"]
        fighting = self.player_data.is_opening and roguelike_pending(current, "BATTLE") is not None
        level_before = current["player"]["property"]["level"] if fighting else 0
        super().rlv2_battleFinish()
        if (
            fighting and self.response.get("result") != 1
            and roguelike_pending(current, "BATTLE") is None
            and self.active_inspiration() is not None
        ):
            current["module"]["fragment"]["currInspiration"] = None
        if fighting and self.response.get("result") != 1:
            self.raise_limit_for_level(current, level_before)

    def raise_limit_for_level(self, current, level_before):
        if "fragment" not in current["module"]:
            return
        up = sarkaz_route.level_weight_up(level_before, current["player"]["property"]["level"])
        if up <= 0:
            return
        fragment = current["module"]["fragment"]
        fragment["limitWeight"] += up
        sarkaz_route.sync_over(fragment)
        push(self.response, message("rlv2LevelUpMaxWeight", {"count": up}))

    def recruited(self, current, promoted):
        super().recruited(current, promoted)
        if "fragment" in current["module"]:
            self.reconcile_carry(current)

    def settle_battle_inspiration(self, current, reward, won):
        progress = self.player_data.extra_save.save_obj[RUN_PROGRESS]
        item_id = progress.pop("inspirationBattle", None)
        if item_id is None or not won:
            return
        theme = roguelike_theme(self.theme_id)
        gold_id = theme["gameConst"]["goldItemId"]
        if bonus := inspiration_route.gold_bonus(item_id):
            for group in reward["rewards"]:
                for item in group["items"]:
                    if item["id"] == gold_id:
                        item["count"] += int(item["count"] * bonus)
        if inspiration_route.gives_extra_inspiration(item_id):
            self.grant_squad_reward(current, theme, "pool_fragment_3", 1, "squad_inspiration")

    def get_unkeep_buff(self):
        buffs = super().get_unkeep_buff()
        if (active := self.active_inspiration()) is not None:
            buffs.extend(inspiration_route.inspiration_buffs(active["id"]))
        route = self.current_impeccable_route()
        if route and route["phase"] == "finale" and self.request_json.get("stageId") == impeccable_route.FINALE_STAGE:
            current = self.player_data["rlv2"]["current"]
            theme = roguelike_theme(self.theme_id)
            buffs.extend(
                buff.copy() for relic_id in impeccable_route.FORGED_RELICS if has_route_relic(current, relic_id)
                for _, buff in theme["relics"][relic_id]["buffs"] if buff["key"] == "level_hidden_group_enable"
            )
        return buffs

    def read_shadow(self, current, stage_id, won):
        """What the report says of 终曲合声 when it was in this battle."""
        route = self.current_impeccable_route()
        binding = route.get("battle") if route is not None else None
        context = self.impeccable_battle_context(current, stage_id)
        if not binding or any(binding[key] != value for key, value in context.items()):
            return None
        return impeccable_route.impeccable_shadow_result(
            route, binding=binding, won=won,
            events=report_events(self.player_data, self.request_json, stage_id, won),
            relics=copy_mission_state(current["inventory"]["relic"]),
        )

    def read_battle_result(self, current, pending, stage_id):
        decoded, special = super().read_battle_result(current, pending, stage_id)
        if decoded is not None:
            self.shadow_result = self.read_shadow(current, stage_id, decoded[0])
        return decoded, special

    def add_thorn_drops(self, current, reward, won):
        if not self.player_data.is_opening or not won:
            return
        thorns, weeping = thorn_route.thorns_destroyed(self.player_data, self.request_json)
        theme = roguelike_theme(self.theme_id)
        reward["rewards"].extend(thorn_route.thorn_drop_groups(
            theme, current["inventory"], thorns, weeping, len(reward["rewards"]),
        ))

    def accepted_battle_route_reward(self, current, stage_id, result, reward):
        self.settle_battle_inspiration(current, reward, result[0])
        self.add_thorn_drops(current, reward, result[0])
        if result[0]:
            self.add_extra_battle_relic(roguelike_theme(self.theme_id), current, reward)
        plan = self.settle_shadow(stage_id)
        if plan is None:
            return None
        if plan["kind"] == "defeated":
            del current["inventory"]["relic"][plan["removeRelicInstId"]]
            return plan["rewardItemId"]
        return self.escape_relic(current, reward) if plan["kind"] == "escaped" else None

    def settle_shadow(self, stage_id):
        """Close the battle with 终曲合声 and keep what it changed."""
        route = self.current_impeccable_route()
        if route is not None and route.get("battle") and route["phase"] == "prophecy":
            if route["battle"]["stageId"] == stage_id:
                route.pop("battle")
        if self.shadow_result is not None:
            self.save_impeccable_route(self.shadow_result["state"])
        return self.shadow_result

    def survive_defeat(self, current, stage):
        survived = super().survive_defeat(current, stage)
        if survived:
            self.settle_shadow(self.node_stage(self.get_current_node()))
        return survived

    def escape_relic(self, current, reward):
        """PRTS: one of these relics when 终曲合声 reached its end."""
        theme = roguelike_theme(self.theme_id)
        shown = {item["id"] for group in reward["rewards"] for item in group["items"]}
        listed = {
            f"{self.theme_id}_relic_{group}_{number}"
            for group, numbers in economy("impeccable.escape_relics").items() for number in numbers
        }
        pool = [
            relic for relic in available_run_relics(theme, current["inventory"], grade=current["game"]["modeGrade"])
            if relic[0] in listed and relic[0] not in shown
        ]
        picked = draw_relics(run_random, pool, weights=economy("free.relic_rarity"))
        return picked[0][0] if picked else None

    def accept_battle_reward(self, current, reward):
        theme = roguelike_theme(self.theme_id)
        if (
            self.player_data.is_opening and reward["id"] != impeccable_route.DESPAIR
            and theme["items"][reward["id"]]["type"] == "FRAGMENT"
        ):
            self.grant_band_item(current, theme, reward["id"], reward["count"])
            return True
        impeccable = self.current_impeccable_route()
        if impeccable is not None and reward["id"] == impeccable_route.DESPAIR:
            node = self.get_current_node()
            battle = self.impeccable_battle_context(current, node["stage"])
            if impeccable["phase"] != "reward_pending" or impeccable["battle"] != battle:
                return False
            instance = sarkaz_route.add_fragment(current, reward["id"], int(faketime()))
            fragment = current["module"]["fragment"]["fragments"][instance].copy()
            claim = impeccable_route.impeccable_claim(impeccable, battle=battle, fragment=fragment)
            if claim is None:
                raise RuntimeError("Sarkaz shadow reward lost its accepted fragment")
            self.save_impeccable_route(claim)
            self.record_node_fact("shadow_despair_claim", stageId=node["stage"], fragmentInstId=instance)
            return True

        route = self.current_lotus_route()
        if route is None or reward["id"] != lotus_route.LOTUS:
            return super().accept_battle_reward(current, reward)
        node = self.get_current_node()
        if "stage" not in node or node["stage"] != lotus_route.DUEL_STAGE:
            return False
        claimed = lotus_route.lotus_claim_duel(route, node_id=node["index"], reward_id=reward["id"])
        if claimed is None:
            return False
        self.save_lotus_route(claimed)
        return True

    def move_angel_cursor(self, player, cursor):
        self.pass_disaster_step(self.player_data["rlv2"]["current"], cursor["zone"])
        player["cursor"] = cursor
        player["state"] = "WAIT_MOVE"
        player["pending"] = []
        self.sync_riddles(self.player_data["rlv2"]["current"])

    def return_from_angel_portal(self, player, plan):
        # The step out of the zone counts on its floor, which only the open route knows.
        self.move_angel_cursor(player, plan["cursor"])
        self.save_angel_route({**plan["state"], "parentCursor": plan["cursor"]})
        portal_route.count_portal(self.player_data.extra_save.save_obj[RUN_PROGRESS])

    def replay_angel_zone(self, current):
        player = current["player"]
        cursor = player["cursor"]
        position = cursor["position"]
        self.replay_player_pending(player, position.copy() if position is not None else None)
        zone_key = str(cursor["zone"])
        delta = self.replay_delta["rlv2"]["current"]
        delta["player"].update(toEnding=player["toEnding"], chgEnding=player["chgEnding"])
        delta["map"] = {"zones": {zone_key: copy_mission_state(current["map"]["zones"][zone_key])}}

    def replay_angel_reward(self, current, route):
        player = current["player"]
        cursor = player["cursor"]
        if player["state"] != "WAIT_MOVE" or len(player["pending"]):
            return
        if (
            route["phase"] == "returned" and copy_mission_state(cursor) == route.get("parentCursor")
            or route["phase"] == "finale" and cursor["zone"] == self.get_zone_idx(5) and cursor["position"] is None
        ):
            self.replay_angel_zone(current)

    def rlv2_finishBattleReward(self):
        current = self.player_data["rlv2"]["current"]
        if self.enter_revival_zone(current):
            return
        if (trip := self.current_portal_trip()) is not None and self.finish_portal_reward(current, trip):
            return
        if (impeccable := self.current_impeccable_route()) is not None:
            if self.finish_impeccable_reward(current, impeccable):
                return
        if (lotus := self.current_lotus_route()) is not None and self.finish_lotus_reward(current, lotus):
            return
        route = self.current_angel_route()
        if route is None:
            return super().rlv2_finishBattleReward()
        if roguelike_pending(current, "BATTLE_REWARD") is None:
            return self.replay_angel_reward(current, route)

        player = current["player"]
        cursor = player["cursor"]
        node = self.get_current_node()
        floor = self.logical_floor(cursor["zone"])
        stage_id = node["stage"]
        won = self.accepted_win(floor, node)
        if cursor["zone"] == angel_route.PORTAL_INDEX and stage_id == angel_route.PORTAL_BOSS:
            returned = angel_route.angel_exit_portal(
                route, zone_index=cursor["zone"], stage_id=stage_id, accepted_win=won,
            )
            if returned is None:
                return self.unavailable_theme_action()
            self.return_from_angel_portal(player, returned)
            return

        marked_finale = route["phase"] == "finale" and stage_id == angel_route.FINALE_BOSS
        if marked_finale:
            zone = current["map"]["zones"][str(cursor["zone"])]
            if floor != 6 or zone["id"] != "zone_6" or not won:
                return self.unavailable_theme_action()
        plan = self.angel_boss_plan(current, route)
        if plan is None:
            if not marked_finale:
                return super().rlv2_finishBattleReward()
            if not route.get("fallbackEnding"):
                return self.unavailable_theme_action()
            queue_roguelike_settlement(self.player_data, route["fallbackEnding"])
            return
        if plan["kind"] == "settle":
            queue_roguelike_settlement(self.player_data, plan["endingId"])
            return

        fallback = roguelike_boss_ending(self.theme_id, stage_id, player["toEnding"])
        self.save_angel_route({**plan["state"], "fallbackEnding": fallback})
        player["toEnding"] = plan["endingId"]
        player["chgEnding"] = true
        player["state"] = "WAIT_MOVE"
        player["pending"] = []
        self.leave_node(advance_floor=True)

    def angel_boss_plan(self, current, route):
        node = self.get_current_node()
        floor = self.logical_floor(current["player"]["cursor"]["zone"])
        return angel_route.angel_boss_advance(
            route, floor=floor, stage_id=node["stage"], accepted_win=self.accepted_win(floor, node),
            has_time_and_light=has_route_relic(current, angel_route.TIME_AND_LIGHT),
            has_final_key=has_route_relic(current, sarkaz_route.ANGEL_FINAL_KEY),
        )

    def can_continue_ending(self, current, progress, stage_id):
        plans = []
        if (route := self.current_impeccable_route()) is not None:
            plans.append(self.impeccable_boss_plan(current, route)[0])
        if (route := self.current_lotus_route()) is not None:
            plans.append(self.lotus_boss_plan(current, route))
        if (route := self.current_angel_route()) is not None:
            plans.append(self.angel_boss_plan(current, route))
        return any(plan is not None and plan["kind"] in ("advance", "intermediate") for plan in plans)

    def accepted_battle(self):
        facts = self.player_data.extra_save.save_obj[RUN_PROGRESS].get("facts", ())
        return next((fact for fact in reversed(facts) if fact["kind"] == "battle_finish"), None)

    def accepted_win(self, floor, node):
        latest = self.accepted_battle()
        return bool(
            latest is not None and latest["won"] is True and latest["floor"] == floor
            and latest["nodeId"] == node["index"] and latest["stageId"] == node["stage"]
        )

    def impeccable_predecessor(self, current, floor, zone_id, node, won):
        if floor != 5 or not won:
            return None, None
        stage_id = node["stage"]
        lotus = lotus_route.lotus_boss_advance(
            self.current_lotus_route(), floor=floor, zone_id=zone_id, stage_id=stage_id,
            accepted_win=won, reward_confirmed=True, has_lotus=has_route_relic(current, lotus_route.LOTUS),
            has_final_key=False,
        )
        if lotus and lotus["kind"] == "advance":
            return {"route": "lotus", "stageId": stage_id}, lotus
        if zone_id != "zone_5":
            return None, None
        angel = angel_route.angel_boss_advance(
            self.current_angel_route(), floor=floor, stage_id=stage_id, accepted_win=won,
            has_time_and_light=has_route_relic(current, angel_route.TIME_AND_LIGHT), has_final_key=False,
        )
        if angel and angel["kind"] == "advance":
            return {"route": "angel", "stageId": stage_id}, angel
        return None, None

    def impeccable_boss_plan(self, current, route):
        """What follows the accepted battle on this route, and the plan of the route it passes through."""
        node = self.get_current_node()
        floor, zone_id = self.impeccable_location(current)
        relics = current["inventory"]["relic"]
        key_slot = route.get("keyInstId")
        key_held = key_slot is not None and key_slot in relics and relics[key_slot]["id"] == impeccable_route.FINAL_KEY
        predecessor, branch = None, None
        if impeccable_route.key_forged(route) and key_held:
            predecessor, branch = self.impeccable_predecessor(
                current, floor, zone_id, node, self.accepted_win(floor, node),
            )
        return impeccable_route.impeccable_boss_advance(
            route, floor=floor, zone_id=zone_id, node_id=node["index"], stage_id=node["stage"],
            accepted_battle=self.accepted_battle(), reward_confirmed=True,
            has_final_key=key_held, predecessor=predecessor,
        ), branch

    def finish_impeccable_reward(self, current, route):
        player = current["player"]
        cursor = player["cursor"]
        pending = roguelike_pending(current, "BATTLE_REWARD")
        if pending is None and route["phase"] not in ("intermediate", "finale"):
            return False
        _, zone_id = self.impeccable_location(current)
        if pending is None:
            trace = player["trace"]
            expected_zone = route.get("zoneId") if route["phase"] == "intermediate" else "zone_8"
            if (
                route["phase"] in ("intermediate", "finale") and zone_id == expected_zone
                and cursor["position"] is None and player["state"] == "WAIT_MOVE" and not len(player["pending"])
                and len(trace) and trace[-1]["zone"] == cursor["zone"] - 1
            ):
                self.replay_angel_zone(current)
                return True
            return False

        node = self.get_current_node()
        stage_id = node["stage"]
        if route["phase"] == "reward_pending" and route["battle"] == self.impeccable_battle_context(current, stage_id):
            self.save_impeccable_route({"phase": "spent"})
            return False
        plan, branch = self.impeccable_boss_plan(current, route)
        if plan is None:
            return False
        if plan["kind"] == "blocked":
            self.unavailable_theme_action()
        elif plan["kind"] == "settle":
            queue_roguelike_settlement(self.player_data, plan["endingId"])
        else:
            self.save_impeccable_route(plan["state"])
            ending = impeccable_route.ENDING
            if plan["kind"] == "intermediate":
                ending = branch["endingId"]
                if plan["predecessor"] == "angel":
                    fallback = roguelike_boss_ending(self.theme_id, stage_id, player["toEnding"])
                    self.save_angel_route({**branch["state"], "fallbackEnding": fallback})
                else:
                    self.save_lotus_route(branch["state"])
            player["toEnding"] = ending
            player["chgEnding"] = true
            player["state"] = "WAIT_MOVE"
            player["pending"] = []
            self.leave_node(advance_floor=True)
        return True

    def lotus_boss_plan(self, current, route):
        node = self.get_current_node()
        cursor = current["player"]["cursor"]
        floor = self.logical_floor(cursor["zone"])
        return lotus_route.lotus_boss_advance(
            route, floor=floor, zone_id=current["map"]["zones"][str(cursor["zone"])]["id"], stage_id=node["stage"],
            accepted_win=self.accepted_win(floor, node), reward_confirmed=True,
            has_lotus=has_route_relic(current, lotus_route.LOTUS),
            has_final_key=has_route_relic(current, sarkaz_route.ANGEL_FINAL_KEY),
        )

    def finish_lotus_reward(self, current, route):
        player = current["player"]
        cursor = player["cursor"]
        floor = self.logical_floor(cursor["zone"])
        if roguelike_pending(current, "BATTLE_REWARD") is None:
            if (
                route["phase"] == "finale" and floor == 6 and cursor["position"] is None
                and player["state"] == "WAIT_MOVE" and not len(player["pending"])
                and current["map"]["zones"][str(cursor["zone"])]["id"] == "zone_7"
            ):
                self.replay_angel_zone(current)
                return True
            return False

        node = self.get_current_node()
        stage_id = node["stage"]
        if (
            stage_id == lotus_route.DUEL_STAGE and route.get("nodeId") == node["index"]
            and route["phase"] in ("duel_done", "duel_reward", "awarded")
        ):
            if route["phase"] == "duel_reward":
                self.save_lotus_route({"phase": "duel_done", "nodeId": node["index"]})
            player["state"] = "WAIT_MOVE"
            player["pending"] = []
            self.leave_node()
            return True

        plan = self.lotus_boss_plan(current, route)
        if plan is None:
            if route["phase"] == "finale" and stage_id == lotus_route.FINALE_STAGE:
                self.unavailable_theme_action()
                return True
            return False
        if plan["kind"] == "blocked":
            self.unavailable_theme_action()
        elif plan["kind"] == "settle":
            queue_roguelike_settlement(self.player_data, plan["endingId"])
        else:
            self.save_lotus_route(plan["state"])
            player["toEnding"] = plan["endingId"]
            player["chgEnding"] = true
            player["state"] = "WAIT_MOVE"
            player["pending"] = []
            self.leave_node(advance_floor=True)
        return True

    def growing_enemies(self):
        """The rules of an investigation whose enemies grow with the floors of the run, else None."""
        rules = investigation_rules(self.player_data["rlv2"]["current"]["game"])
        return rules if rules is not None and rules.enemy_grade else None

    def get_stage_floor(self, stage_id):
        if self.growing_enemies() is not None:
            return self.logical_floor(self.player_data["rlv2"]["current"]["player"]["cursor"]["zone"])
        return super().get_stage_floor(stage_id)

    def get_stage_buff_lst(self, floor_difficulty):
        stage_id = self.request_json["stageId"]

        stage_floor = self.get_stage_floor(stage_id)

        stage_buff_lst = []

        floor_difficulty_rate = 1 + 0.01 * floor_difficulty

        stage_buff_lst += [
            {
                "key": "zone_into_buff",
                "blackboard": [
                    {"key": "buff", "valueStr": "global_buff_normal"},
                    {"key": "key", "valueStr": "enemy_atk_down"},
                    {"key": "atk", "value": floor_difficulty_rate},
                ],
            },
            {
                "key": "zone_into_buff",
                "blackboard": [
                    {"key": "buff", "valueStr": "global_buff_normal"},
                    {"key": "key", "valueStr": "enemy_max_hp_down"},
                    {"key": "max_hp", "value": floor_difficulty_rate},
                    {
                        "key": "selector.enemy_exclude",
                        "valueStr": "enemy_1196_msfyin_2|enemy_1200_msfjin_2|enemy_1202_msfzhi_2|enemy_1208_msfji_2|enemy_1210_msfden_2|enemy_1198_msfshu_2",
                    },
                    {"key": "selector.profession", "valueStr": "none"},
                ],
            },
        ]

        for i in range(stage_floor):
            stage_buff_lst += [
                {
                    "key": "global_buff_normal",
                    "blackboard": [
                        {"key": "key", "valueStr": "enemy_atk_down"},
                        {"key": "atk", "value": floor_difficulty_rate},
                    ],
                },
                {
                    "key": "global_buff_normal",
                    "blackboard": [
                        {"key": "key", "valueStr": "enemy_max_hp_down"},
                        {"key": "max_hp", "value": floor_difficulty_rate},
                        {
                            "key": "selector.enemy_exclude",
                            "valueStr": "enemy_1196_msfyin_2|enemy_1200_msfjin_2|enemy_1202_msfzhi_2|enemy_1208_msfji_2|enemy_1210_msfden_2|enemy_1198_msfshu_2",
                        },
                        {"key": "selector.profession", "valueStr": "none"},
                    ],
                },
            ]
        if (rules := self.growing_enemies()) is not None and rules.defence_grade:
            defence = {"key": "def", "value": 1 + 0.01 * rules.defence_grade}
            stage_buff_lst += [
                {
                    "key": "zone_into_buff",
                    "blackboard": [
                        {"key": "buff", "valueStr": "global_buff_normal"},
                        {"key": "key", "valueStr": "enemy_def_down"}, dict(defence),
                    ],
                },
                *(
                    {
                        "key": "global_buff_normal",
                        "blackboard": [{"key": "key", "valueStr": "enemy_def_down"}, dict(defence)],
                    }
                    for _ in range(stage_floor)
                ),
            ]
        return stage_buff_lst
