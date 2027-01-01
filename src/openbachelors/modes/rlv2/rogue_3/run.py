"""The run of a rogue_3 game."""
from copy import deepcopy
from math import ceil
from random import Random

from ....const.json_const import true, false
from ....util.faketime import faketime
from ..game import (
    NORMAL_ENDING_TIMES,
    RUN_PROGRESS,
    roguelike_pending,
    roguelike_theme,
    queue_roguelike_settlement,
    record_roguelike_fact,
)
from ..challenge import challenge_variant
from ..challenge_map import REST
from .challenge import (
    SAMI_GUARD,
    SAMI_GUARD_BOSS,
    SAMI_INVESTIGATION_ENDING,
    SAMI_TRAVELER,
    SAMI_TRAVELER_START_GROUP,
    SAMI_TRAVELER_TICKET,
)
from ..items import (
    apply_run_resource,
    life_after_battle,
    battle_rewards,
)
from . import explore
from . import rules as sami_route
from . import chaos as collapse_rules
from . import predict as foresight_rules
from . import totem_buff as totem_rules
from .first_step import lay_last_zone
from .paradigm import mark_paradigm_run, mark_up_goods, paradigm_buffs
from . import talents as talent_rules
from .rest import STATIONS_OPEN
# Imported for the content they register.
from . import sacrifice as _sacrifice
from .relics import collapse_experience, extra_totems, pay_change, pay_move
from .shop import add_theme_goods, buy_theme_good
from .sight import raise_sight, refresh_sight, stock_surveyed
from .talks import place_talk
from .portal import KIND as PORTAL, MazeRoute
from .vision import VISION, lose_vision, note_vision, pay_floor_cost
from . import ending_4 as eternity_route
from ..rogue_4 import refresh as refresh_route
from .ending_3 import (
    abyss_after_urgent,
    abyss_choice,
    abyss_choices,
    abyss_eligible,
    abyss_floor,
    abyss_ready,
    abyss_roadnet_group,
)
from .boss_forms import base_form, swap_boss_forms
from .events import resolve_event_pool
from .endings import (
    SAMI_LATE_ENDINGS,
    ending_destination,
    eternity_eligible,
)
from ....mission.missions import copy_mission_state
from ..map import available_stages, stage_choices
from ..incident import INCIDENT_NODES
from ..node_scenes import NodeSceneRoute
from ..relic_gifts import RelicGifts
from ..event_battle import WaitingBattleRoute, offer_node_battle
from ..merchant_battle import MerchantBattleRoute
from ..nodes import (
    NODE_HOSTS, NODE_KINDS, host_kind, node_contents, node_scene, normal_run, retype_zone_node, show_closed,
)
from ..progress import ordinary_map, season_rules
from ..route import STORY, put_scene
from ..route import has_route_relic
from ..side_route import route_toll
from ....util.run_random import choice
from ...run_economy import economy
from ..run import Rlv2BasicManager


def guard_floor(theme, floor, seed, node_index, types):
    rest = "scene_ro3_rest1_enter"
    if floor in (1, 3):
        layout = ((REST, rest), (REST, rest), (types["shop"], None))
    elif floor in (2, 4):
        _, bosses, _ = stage_choices(theme)
        rng = Random(f"{seed}:sami-investigation-guard:{floor}")
        layout = tuple((types["battle"], stage) for stage in rng.sample(bosses, 3))
    else:
        layout = ((types["shop"], None), (REST, rest), (types["boss"], SAMI_GUARD_BOSS))

    nodes = {}
    for x, (kind, content) in enumerate(((types["shop"], None), *layout)):
        key = node_index(x, 0)
        node = {"index": key, "pos": {"x": x, "y": 0}, "type": kind, "next": []}
        if x < len(layout):
            node["next"] = [{"x": x + 1, "y": 0}]
        elif kind != types["boss"]:
            node["zone_end"] = True
        if kind == REST:
            node["realContent"] = {"scene": content}
        elif kind != types["shop"]:
            node["stage"] = content
        nodes[key] = node
    return nodes


class Rlv2Theme3BasicManager(
    MerchantBattleRoute, MazeRoute, WaitingBattleRoute, RelicGifts, NodeSceneRoute, Rlv2BasicManager,
):
    theme_route = sami_route

    def node_reward_condition_values(self, module):
        return {"rogue_3_vision": module["vision"]["value"] if "vision" in module else 0}

    def theme_route_open(self, outer):
        if self.request_json["mode"] == "CHALLENGE":
            return False  # floor V is the last one of every investigation
        available = super().theme_route_open(outer)
        talents = outer["buff"]["unlocked"]
        return available and sami_route.TALENT in talents and bool(talents[sami_route.TALENT])

    def start_run(self, rlv2_obj, progress, detail):
        mark_paradigm_run(progress)
        progress[STATIONS_OPEN] = True

    def investigation_started(self, current, preset):
        explore.add_tool_page(current)
        sami_route.initialize(current)
        explore.add_start_totems(self, current, hosted=normal_run(self))

    def rlv2_chooseInitialExploreTool(self):
        current = self.player_data["rlv2"]["current"]
        if roguelike_pending(current, explore.TOOL_PAGE) is None:
            return
        pages = current["player"]["pending"].copy()
        offered = pages[0]["content"]["initExploreTool"]["items"]
        select = str(self.request_json["select"])
        if select not in offered:
            return self.unavailable_theme_action()
        explore.add_tool(current, offered[select]["id"])
        current["player"]["pending"] = pages[1:]

    def rlv2_finishEvent(self):
        current = self.player_data["rlv2"]["current"]
        if not self.player_data.is_opening:
            return super().rlv2_finishEvent()
        exploring = explore.exploring(current)
        if exploring and roguelike_pending(current, explore.TOOL_PAGE) is not None:
            self.unavailable_theme_action()
            return False
        started = super().rlv2_finishEvent()
        if started:
            if exploring:
                self.change_collapse(economy("explore.first_collapse"), "start")
            refresh_sight(self)
        return started

    def initial_tickets(self, current, group, progress):
        if group == SAMI_TRAVELER_START_GROUP and challenge_variant(current["game"]) == SAMI_TRAVELER:
            return SAMI_TRAVELER_TICKET, SAMI_TRAVELER_TICKET
        return super().initial_tickets(current, group, progress)

    def apply_investigation_floor(self, zone, floor, seed, types, preset):
        if floor > 5:
            return
        if preset == SAMI_GUARD:
            zone["nodes"] = guard_floor(self.theme_id, floor, seed, self.get_node_idx, types)
        else:
            explore.shape_floor(self, zone, floor, seed, types)

    def investigation_may_retreat(self, preset, stage):
        return preset is not None and explore.may_retreat(self)

    def investigation_battle_experience(self, preset, battle_type, killed):
        return explore.battle_experience(self, battle_type)

    def investigation_battle_ending(self, current, preset, stage_id, ending):
        if preset is None:
            return ending
        # Floor V is the last one, and its 险路恶敌 always leads to the same ending.
        node = self.get_current_node()
        return SAMI_INVESTIGATION_ENDING if (
            self.logical_floor(current["player"]["cursor"]["zone"]) == 5
            and self.node_type_name(node) == "BATTLE_BOSS"
        ) else None

    def investigation_node_rewards(self, theme, current, node_type):
        count = economy("explore.portal_vision") if node_type == PORTAL else 0
        return ((VISION, count),) if count else ()

    def take_node_item(self, current, kind, item_id, count):
        if kind == "VISION":
            self.grant_theme_reward(current, {"id": item_id, "type": kind, "count": count})
        else:
            super().take_node_item(current, kind, item_id, count)

    def pay_story_cost(self, current, prop, cost):
        if cost["type"] != "CHAOS" or self.active_theme_route() is None:
            return super().pay_story_cost(current, prop, cost)
        if sami_route.add_collapse(current, cost["count"]) > 0:
            pay_change(self, current, "rogue_3_chaos_purify")
        change = current["module"]["chaos"]["deltaChaos"].copy()
        paradigms = change["dChaos"] if change["afterLevel"] > change["preLevel"] else []
        self.record_node_fact("chaos_gain", count=cost["count"], paradigms=paradigms)

    def grant_story_reward(self, current, prop, reward):
        if reward["type"] != "TOTEM" or self.active_theme_route() is None:
            return super().grant_story_reward(current, prop, reward)
        reward["instId"] = sami_route.add_sigil(self, current, reward["id"], int(faketime()))

    def rlv2_chooseInitialRelic(self):
        if not self.player_data.is_opening:
            return super().rlv2_chooseInitialRelic()
        extra = self.player_data.extra_save.save_obj
        before = extra.get(RUN_PROGRESS, {}).get("band")
        super().rlv2_chooseInitialRelic()
        if self.response.get("result") == 1:
            return
        band = extra.get(RUN_PROGRESS, {}).get("band")
        if band and band != before:
            current = self.player_data["rlv2"]["current"]
            sami_route.grant_squad_start(
                self, roguelike_theme(self.theme_id), current, band, int(faketime()), normal_run(self),
            )
            note_vision(self, current)

    def leave_node(self, *, advance_floor=False):
        if self.procedural_seed() is None:
            return super().leave_node(advance_floor=advance_floor)
        current = self.player_data["rlv2"]["current"]
        cursor = current["player"]["cursor"]
        before = cursor["zone"]
        self.pay_totem_passage(current)
        facts_before = len(self.player_data.extra_save.save_obj[RUN_PROGRESS].get("facts", ()))
        super().leave_node(advance_floor=advance_floor)
        talent_rules.pay_expedition_gold(self, current, facts_before)
        if cursor["zone"] != before:
            self.enter_floor(current)
        self.leave_maze(current)
        refresh_sight(self)

    def pay_relic_node_rewards(self, theme, current, node_type):
        super().pay_relic_node_rewards(theme, current, node_type)
        talent_rules.enter_node(self, current, node_type)

    def pay_relic_battle(self, current, earn, *, perfect, squad=True):
        life = current["player"]["property"]["hp"]["current"]
        super().pay_relic_battle(current, earn, perfect=perfect, squad=squad)
        if perfect:
            talent_rules.after_perfect_battle(self, current, earn, life)

    def shop_relic_slots(self):
        current = self.player_data["rlv2"]["current"]
        if explore.exploring(current):
            return explore.shop_relic_slots(self, current)
        return super().shop_relic_slots() + talent_rules.extra_shop_slots(self, current)

    def shop_theme_slots(self, current):
        return super().shop_theme_slots(current) if season_rules(current["game"]) else 0

    def refresh_site(self, current):
        return talent_rules.shop_refresh_site(self, current)

    theme_reward_types = frozenset({"VISION", "TOTEM", "CHAOS_PURIFY"})
    theme_cost_types = frozenset({"CHAOS", "CHAOS_PURIFY", "VISION", "SHIELD", "HPMAX"})

    def grant_theme_reward(self, current, reward):
        if reward["type"] == "VISION":
            sami_route.add_vision(current, reward["count"])
            note_vision(self, current)
        elif reward["type"] == "CHAOS_PURIFY":
            self.change_collapse(-reward["count"], "relic")
        else:
            sami_route.initialize(current)
            reward["instId"] = sami_route.add_sigil(self, current, reward["id"], int(faketime()))

    def pay_theme_cost(self, current, cost):
        if cost["type"] == "VISION":
            return lose_vision(self, current, cost["count"])
        if cost["type"] in ("SHIELD", "HPMAX"):
            return apply_run_resource(current["player"]["property"], cost["type"], -cost["count"])
        self.change_collapse(cost["count"], "scene")
        self.record_node_fact("chaos_gain", count=cost["count"])

    def scale_node_gain(self, current, node, item_id, count):
        if "attach" not in node:
            return count
        theme = roguelike_theme(self.theme_id)
        scaled = totem_rules.scaled_gain(theme, node["attach"].copy(), item_id, count)
        if scaled != count and theme["items"][item_id]["type"] == "HP":
            hp = current["player"]["property"]["hp"]
            scaled = min(scaled, max(count, hp["max"] - hp["current"]))
        return scaled

    def on_node_finished(self, current, kind):
        seed = self.player_data.extra_save.save_obj[RUN_PROGRESS]["map_seed"]
        rng = Random(f"{seed}:event-drop:{self.node_record_key()}")
        theme = roguelike_theme(self.theme_id)
        item_id = totem_rules.event_drop(theme, sami_route.totem_definitions(), rng)
        if item_id is None:
            return
        sami_route.initialize(current)
        sami_route.add_sigil(self, current, item_id, int(faketime()))
        record_roguelike_fact(self.player_data, "item_gain", itemId=item_id, count=1, source="event")
        self.response["items"] = [*self.response["items"], {"id": item_id, "count": 1, "type": "TOTEM"}]

    def resolve_node_pool(self, pool_id, key):
        return resolve_event_pool(self, pool_id, key)

    def select_hosted_scene(self, content, scene_id):
        known = self.recruit_slots()
        super().select_hosted_scene(content, scene_id)
        self.surface_new_tickets(known, "SCENE")

    def change_collapse(self, delta, source, *, rng=None):
        """Change the collapse value once, migrating an old save first; returns the applied change."""
        current = self.player_data["rlv2"]["current"]
        sami_route.initialize(current)
        chaos = current["module"]["chaos"]
        rule = collapse_rules.rule_name(current["game"])
        collapse_rules.migrate_collapse(chaos, self.player_data.extra_save.save_obj[RUN_PROGRESS], rule)
        before = collapse_rules.read_chaos(chaos)
        result = collapse_rules.change_collapse(before, delta, rule=rule, rng=rng)
        change = result["deltaChaos"]["dValue"]
        if change:
            collapse_rules.store_collapse(chaos, result)
            self.record_node_fact(
                "chaos_change", source=source, delta=delta, preValue=before["value"],
                value=result["value"], preLevel=before["level"], afterLevel=result["level"],
                gained=result["gained"], lost=result["lost"], paradigms=result["deltaChaos"]["dChaos"],
            )
        if change > 0:
            pay_change(self, current, "rogue_3_chaos_purify")
        return change

    def named_node_types(self):
        return {
            name: self.get_node_type_int(self.theme_id, kind)
            for name, kind in (
                ("shop", self.NodeType.SHOP), ("battle", self.NodeType.BATTLE),
                ("elite", self.NodeType.ELITE_BATTLE), ("boss", self.NodeType.BOSS_BATTLE),
            )
        }

    def pay_totem_passage(self, current):
        cursor = current["player"]["cursor"]
        if cursor["position"] is None:
            return
        node = self.get_current_node()
        if "attach" not in node:
            return
        theme = roguelike_theme(self.theme_id)
        paid = self.player_data.extra_save.save_obj[RUN_PROGRESS].setdefault(totem_rules.PAID_MARKER, [])
        prop = current["player"]["property"]
        for index, badge in enumerate(node["attach"].copy()):
            key = f"{cursor['zone']}:{node['index']}:{index}"
            if key in paid:
                continue
            paid.append(key)
            for buff in totem_rules.badge_buffs(theme, [badge], totem_rules.REWARD_BUFFS):
                fields = {field["key"]: field for field in buff["blackboard"]}
                item_id, count = fields["id"]["valueStr"], int(fields["count"]["value"])
                if item_id == "rogue_3_vision":
                    sami_route.add_vision(current, count)
                    note_vision(self, current)
                elif item_id == "pool_battle_only":
                    item_id = self.resolve_node_pool(item_id, f"{self.procedural_seed()}:totem:{key}:0")
                    if item_id is None:
                        continue
                    self.add_run_relic(item_id)
                elif item_id in theme["items"]:
                    apply_run_resource(prop, theme["items"][item_id]["type"], count)
                else:
                    continue
                record_roguelike_fact(
                    self.player_data, "item_gain", itemId=item_id, count=count, source="totem",
                )

    def enter_floor(self, current):
        """Floor-entry sequence: foreseen tablet, interlayer collapse, squad vision, foresight."""
        cursor = current["player"]["cursor"]
        zone = current["map"]["zones"][str(cursor["zone"])]
        progress = self.player_data.extra_save.save_obj[RUN_PROGRESS]
        theme = roguelike_theme(self.theme_id)
        game = current["game"]
        accumulates = season_rules(game)
        if accumulates:
            sami_route.initialize(current)
        module = current["module"]
        if "totem" in module and module["totem"]["predictTotemId"]:
            item_id = module["totem"]["predictTotemId"]
            sami_route.add_sigil(self, current, item_id, int(faketime()))
            module["totem"]["predictTotemId"] = None
            record_roguelike_fact(
                self.player_data, "item_gain", itemId=item_id, count=1, source="predict",
            )
        if accumulates and zone["id"] in collapse_rules.INTERLAYER_ZONES:
            growth = 3
            if game["mode"] == "NORMAL" and game["modeGrade"] >= 15:
                growth += sum(
                    1 for fact in progress.get("facts", ())
                    if fact["kind"] == "chaos_change" and fact["source"] == "floor"
                )
            self.change_collapse(growth, "floor")
        band = progress.get("band")
        if band:
            sami_route.grant_squad_floor(theme, current, band, zone["id"])
            note_vision(self, current)
        if accumulates:
            self.roll_foresight(current, theme, band)

    def roll_foresight(self, current, theme, band):
        progress = self.player_data.extra_save.save_obj[RUN_PROGRESS]
        floor = self.logical_floor(current["player"]["cursor"]["zone"])
        division = foresight_rules.default_division(theme)
        for fields in sami_route.squad_effects(theme, band, "predict_totem_or_chaos"):
            division = int(fields["division"]["value"])
        pool = totem_rules.supported_pool(theme, sami_route.totem_definitions(), normal_run(self))
        found = foresight_rules.roll_foresight(
            collapse_rules.read_chaos(current["module"]["chaos"]), division, pool,
            Random(f"{progress['map_seed']}:predict:{floor}"),
        )
        if found is None:
            return
        if found["kind"] == "totem":
            current["module"]["totem"]["predictTotemId"] = found["itemId"]
        else:
            current["module"]["chaos"]["predict"] = found["itemId"]
        record_roguelike_fact(
            self.player_data, "sami_predict", floor=floor, predicted=found["kind"], itemId=found["itemId"],
        )
        player = current["player"]
        player["state"] = "PENDING"
        player["pending"] = [deepcopy(foresight_rules.PREDICT_PENDING)]

    def rlv2_confirmPredict(self):
        if not self.player_data.is_opening or self.procedural_seed() is None:
            return self.unavailable_theme_action()
        current = self.player_data["rlv2"]["current"]
        player = current["player"]
        if roguelike_pending(current, "PREDICT") is None:
            position = player["cursor"]["position"]
            self.replay_player_pending(player, position.copy() if position is not None else None)
            return
        player["state"] = "WAIT_MOVE"
        player["pending"] = []
        record_roguelike_fact(
            self.player_data, "sami_predict_confirm", floor=self.logical_floor(player["cursor"]["zone"]),
        )

    def rlv2_battleFinish(self):
        if not self.player_data.is_opening:
            return super().rlv2_battleFinish()
        current = self.player_data["rlv2"]["current"]
        progress = self.player_data.extra_save.save_obj.get(RUN_PROGRESS, {})
        if roguelike_pending(current, "BATTLE") is None:
            return super().rlv2_battleFinish()
        hp_before = current["player"]["property"]["hp"]["current"]
        facts_before = len(progress.get("facts", ()))
        super().rlv2_battleFinish()
        accepted = next(
            (fact for fact in progress.get("facts", ())[facts_before:] if fact["kind"] == "battle_finish"), None,
        )
        game = current["game"]
        if accepted is None or not season_rules(game):
            return
        delta = 0
        if not accepted["won"] or accepted["remainingLife"] is not None:
            perfect = accepted["won"] and accepted["remainingLife"] >= hp_before
            if not perfect:
                delta = 1 + int(game["mode"] == "NORMAL" and game["modeGrade"] >= 3)
            if progress.get("band"):
                delta += sami_route.squad_collapse_delta(
                    roguelike_theme(self.theme_id), progress["band"], perfect,
                )
        change = self.change_collapse(delta, "battle")
        current["module"]["chaos"]["lastBattleGain"] = change

    def rlv2_createGame(self):
        super().rlv2_createGame()
        if not self.player_data.is_opening:
            return
        current = self.player_data["rlv2"]["current"]
        game = current["game"]
        progress = self.player_data.extra_save.save_obj[RUN_PROGRESS]
        progress[collapse_rules.MODEL_MARKER] = collapse_rules.MODEL
        if not ordinary_map(game) or game["mode"] == "CHALLENGE":
            return
        outer = self.player_data["rlv2"]["outer"][self.theme_id]
        talents = outer["buff"]["unlocked"]
        abyss = abyss_eligible(
            game, outer["record"],
            has_talent=sami_route.ABYSS_TALENT in talents and bool(talents[sami_route.ABYSS_TALENT]),
        )
        extra = self.player_data.extra_save.save_obj
        times = extra.get(NORMAL_ENDING_TIMES, {}).get(self.theme_id, {})
        theme = roguelike_theme(self.theme_id)
        eternity = eternity_eligible(times, enroll_time=theme["enrolls"]["rogue_3_enroll_2"]["enrollTime"])
        extra[RUN_PROGRESS][SAMI_LATE_ENDINGS] = {
            "abyssEligible": abyss, "abyss": {"phase": "offered"} if abyss else None,
            "eternityEligible": eternity, "eternity": {"phase": "offered"} if eternity else None,
        }

    def rlv2_useTotem(self):
        current = self.player_data["rlv2"]["current"]
        indices = self.request_json.get("totemIndex") or []
        requested = self.request_json.get("nodeIndex") or []
        if (
            not self.player_data.is_opening or self.procedural_seed() is None
            or "totem" not in current["module"] or len(indices) != 2 or len(set(indices)) != 2
        ):
            return self.unavailable_theme_action()
        replay = self.replay_totem_use(current, indices, requested)
        if replay is not None or self.response.get("result") == 1:
            return replay
        player = current["player"]
        progress = self.player_data.extra_save.save_obj[RUN_PROGRESS]
        if player["state"] != "WAIT_MOVE" or len(player["pending"]):
            return self.unavailable_theme_action()
        pieces = current["module"]["totem"]["totemPiece"].copy()
        chosen = [piece for piece in pieces if piece["index"] in indices]
        if len(chosen) != 2 or any(piece["used"] for piece in chosen):
            return self.unavailable_theme_action()
        if {piece["id"] for piece in chosen} == set(sami_route.SIGILS):
            return self.use_ending_totems(current, pieces, chosen, indices, requested)
        definitions = sami_route.totem_definitions()
        slots = {definitions[piece["id"]]["pos"]: piece for piece in chosen if piece["id"] in definitions}
        if set(slots) != {"LOCATION", "EFFECT"}:
            return self.unavailable_theme_action()
        layout = totem_rules.short_id(slots["LOCATION"]["id"])
        effect = totem_rules.short_id(slots["EFFECT"]["id"])
        if layout not in totem_rules.LAYOUTS or effect not in totem_rules.EFFECTS:
            return self.unavailable_theme_action()

        cursor = player["cursor"]
        zone_key = str(cursor["zone"])
        nodes = copy_mission_state(current["map"]["zones"][zone_key]["nodes"])
        types = self.named_node_types()
        hosts = progress[NODE_HOSTS][zone_key] if NODE_HOSTS in progress and zone_key in progress[NODE_HOSTS] else {}
        kinds = {key: totem_rules.node_kind(node, types, hosts.get(key)) for key, node in nodes.items()}
        position = cursor["position"].copy() if cursor["position"] is not None else None
        passed = {
            (step["position"]["x"], step["position"]["y"]) for step in player["trace"].copy()
            if step["zone"] == cursor["zone"]
        }
        maze = self.maze(current)[0] is not None
        pool = totem_rules.candidates(
            layout, effect, nodes, kinds, totem_rules.origin_node(nodes, position), passed,
            maze=maze,
        )
        floor = self.logical_floor(cursor["zone"])
        rng = Random(f"{progress['map_seed']}:totem:{floor}:{len(progress.get('facts', ()))}")
        targets = totem_rules.pick_targets(layout, pool, requested, rng, nodes) if pool else None
        if targets is None:
            return self.unavailable_theme_action()

        affixes = [piece["affix"] for piece in chosen if piece.get("affix")]
        extra = affixes.count(totem_rules.EXTEND)
        base_targets = targets
        if extra:
            targets = totem_rules.extend_targets(pool, targets, extra, progress["map_seed"], indices)
        plan = totem_rules.effect_plan(layout, effect, targets, maze)
        hosted_kind = plan["retype"] if plan["retype"] in NODE_KINDS else None
        if hosted_kind is not None and not self.can_retype_targets(cursor["zone"], targets, hosted_kind):
            return self.unavailable_theme_action()
        totem_rules.spend_pair(chosen)
        current["module"]["totem"]["totemPiece"] = pieces
        live_nodes = current["map"]["zones"][zone_key]["nodes"]
        prop = player["property"]
        for key in targets:
            node = live_nodes[key]
            if key in plan["attach"]:
                node["attach"] = (node["attach"].copy() if "attach" in node else []) + plan["attach"][key]
            if plan["retype"] and refresh_route.forget_host(self, cursor["zone"], node) is not None:
                # The client only forgets a scene which the reply names as deleted.
                del node["realContent"]["scene"]
            if hosted_kind is not None:
                if not self.retype_node(cursor["zone"], key, hosted_kind):
                    return self.unavailable_theme_action()
            elif plan["retype"]:
                stage_rng = rng if key in base_targets else Random(f"{progress['map_seed']}:totem-stage:{zone_key}:{key}")
                self.retype_totem_node(node, plan["retype"], self.stage_floor(current), stage_rng)
            for kind, count in plan["node"]:
                apply_run_resource(prop, kind, count)
        for kind, count in plan["once"]:
            apply_run_resource(prop, kind, count)
        cycle_rng = None
        if plan["synergy"]:
            for _ in range(affixes.count(totem_rules.RESTORE)):
                apply_run_resource(prop, "HP", ceil(prop["hp"]["max"] / 4))
            if totem_rules.CYCLE in affixes:
                plan["collapse"] -= affixes.count(totem_rules.CYCLE)
                # Crossing a level can remove a random paradigm.
                cycle_rng = Random(f"{progress['map_seed']}:totem-cycle:{':'.join(sorted(indices))}")
        change = self.change_collapse(plan["collapse"], "totem", rng=cycle_rng)
        self.record_node_fact(
            "totem_use", totemIds=[slots["LOCATION"]["id"], slots["EFFECT"]["id"]], instIds=indices,
            targetNodeId=targets[0], targetNodeIds=targets, requestedNodeIds=requested,
            synergy=plan["synergy"], chaosDelta=change,
            **({"affixIds": affixes} if affixes else {}),
        )
        if plan["retype"]:
            raise_sight(self, cursor["zone"], targets)
        refresh_sight(self)
        self.response["nodeIndex"] = targets

    def use_ending_totems(self, current, pieces, chosen, indices, requested):
        player = current["player"]
        cursor = player["cursor"]
        if (
            self.active_theme_route() is not sami_route or cursor["position"] is None
            or len(requested) != 1
        ):
            return self.unavailable_theme_action()
        nodes = current["map"]["zones"][str(cursor["zone"])]["nodes"]
        target_id = requested[0]
        if target_id not in nodes:
            return self.unavailable_theme_action()
        source = self.get_current_node()
        target = nodes[target_id]
        node_type = self.node_type_name(target)
        if node_type == "SHOP":
            node_type = "BATTLE_SHOP"
        hosted = self.hosted_kind(target) is not None
        # Without the boss that ends the run it would have no end.
        last_boss = not target["next"] and "zone_end" not in target
        if (
            last_boss or "realContent" in target and "scene" in target["realContent"] and not hosted
            or not sami_route.valid_target(source, target, node_type)
        ):
            return self.unavailable_theme_action()
        refresh_route.release_host(self, cursor["zone"], target)
        for piece in chosen:
            piece["used"] = True
        current["module"]["totem"]["totemPiece"] = pieces
        put_scene(target, STORY, sami_route.PREMONITION)
        change = self.change_collapse(-1, "totem")
        self.record_node_fact(
            "totem_use", totemIds=list(sami_route.SIGILS), instIds=indices, targetNodeId=target_id,
            targetNodeIds=[target_id], requestedNodeIds=requested, synergy=False, chaosDelta=change,
        )
        refresh_sight(self)
        self.response["nodeIndex"] = [target_id]

    def can_retype_targets(self, zone_index, targets, kind):
        """Whether the node host can turn every target into `kind`; checked before anything is spent."""
        content = node_contents(self.theme_id).get(kind)
        if content is None or content.enter_scene(self, Random(0)) is None:
            return False
        current = self.player_data["rlv2"]["current"]
        zone = copy_mission_state(current["map"]["zones"][str(zone_index)])
        trace = current["player"]["trace"].copy()
        boss = self.get_node_type_int(self.theme_id, self.NodeType.BOSS_BATTLE)
        progress = self.player_data.extra_save.save_obj[RUN_PROGRESS]
        for key in targets:
            if host_kind(progress, zone_index, key) is not None:
                zone["nodes"][key].pop("realContent", None)
        return all(
            not any(step["zone"] == zone_index and step["position"] == zone["nodes"][key]["pos"] for step in trace)
            and retype_zone_node(zone, key, NODE_KINDS[kind], "", protected=(boss,))
            for key in targets
        )

    def retype_totem_node(self, node, kind, floor, rng):
        types = self.named_node_types()
        if kind == "shop":
            node["type"] = types["shop"]
            if "stage" in node:
                del node["stage"]
        elif node["type"] != types["elite"]:
            battles, _, _ = stage_choices(self.theme_id)
            node["type"] = types["elite"]
            node["stage"] = rng.choice(available_stages(battles, floor, "e"))

    def replay_totem_use(self, current, indices, requested):
        """Answer a repeated declaration from its recorded result; None when it was not made."""
        fact = next((
            fact for fact in reversed(self.player_data.extra_save.save_obj[RUN_PROGRESS].get("facts", ()))
            if fact["kind"] == "totem_use" and "instIds" in fact and sorted(fact["instIds"]) == sorted(indices)
        ), None)
        if fact is None:
            return None
        layout = totem_rules.short_id(fact["totemIds"][0])
        if (layout not in totem_rules.LAYOUTS or totem_rules.LAYOUTS[layout]["manual"]) and (
            requested != fact["requestedNodeIds"]
        ):
            return self.unavailable_theme_action()
        zones = current["map"]["zones"]
        zone_key = str(fact.get("zoneIndex", self.get_zone_idx(fact["floor"] - 1)))
        delta = {
            "module": {
                "totem": {"totemPiece": current["module"]["totem"]["totemPiece"].copy()},
                "chaos": copy_mission_state(current["module"]["chaos"]),
            },
            "player": {"property": copy_mission_state(current["player"]["property"])},
        }
        deleted = None
        if zone_key in zones:
            nodes = zones[zone_key]["nodes"]
            delta["map"] = {"zones": {zone_key: {"nodes": {
                key: copy_mission_state(nodes[key]) for key in fact["targetNodeIds"]
            }}}}
            gone = {
                key: [name for name in ("stage", "realContent") if name not in nodes[key]]
                for key in fact["targetNodeIds"]
            }
            gone = {key: names for key, names in gone.items() if names}
            if gone:
                deleted = {"rlv2": {"current": {"map": {"zones": {zone_key: {"nodes": gone}}}}}}
        self.replay_delta = {"rlv2": {"current": delta}}
        self.response["nodeIndex"] = fact["targetNodeIds"]
        return self.movement_response(deleted=deleted)

    def current_endings(self):
        return self.player_data.extra_save.save_obj.get(RUN_PROGRESS, {}).get(SAMI_LATE_ENDINGS)

    def eternity_invitation_offer(self, current):
        endings = self.current_endings()
        route = endings.get("eternity") if endings is not None else None
        if route is None:
            return None
        cursor = current["player"]["cursor"]
        if cursor["position"] is None:
            return None
        node = self.get_current_node()
        if node["type"] != self.get_node_type_int(self.theme_id, self.NodeType.SHOP):
            return None
        zone = current["map"]["zones"][str(cursor["zone"])]
        return eternity_route.offer_eternity_invitation(
            route, node={
                "role": "shop", "nodeId": node["index"], "floor": self.logical_floor(cursor["zone"]),
                "zoneId": zone["id"],
            },
            relic_ids=(item["id"] for _, item in current["inventory"]["relic"]),
        )

    def ticket_temp_relic_ids(self, current):
        relic_ids = super().ticket_temp_relic_ids(current)
        if current["player"]["cursor"]["position"] is not None:
            node = self.get_current_node()
            if "attach" in node:
                relic_ids += node["attach"].copy()
        return relic_ids

    def add_shop_goods(self, current, theme, goods):
        add_theme_goods(self, current, theme, goods)
        mark_up_goods(self, goods)

    def shop_good_bought(self, current, item_id, order):
        buy_theme_good(self, current, item_id)
        super().shop_good_bought(current, item_id, order)

    def get_good_lst(self):
        goods = super().get_good_lst()
        if self.player_data.is_opening:
            current = self.player_data["rlv2"]["current"]
            if current["player"]["cursor"]["position"] is not None:
                node = self.get_current_node()
                if "attach" in node and "node_effect_G_E2_a" in node["attach"].copy():
                    for good in goods:
                        good["priceCount"] = int(good["origCost"] * 0.5)
                        good["displayPriceChg"] = true
                self.lower_maze_prices(current, goods)
            if offer := self.eternity_invitation_offer(current):
                gold_id = roguelike_theme(self.theme_id)["gameConst"]["goldItemId"]
                goods.append({
                    "index": str(len(goods)), "itemId": offer["itemId"], "count": offer["count"],
                    "priceId": gold_id, "priceCount": offer["priceCount"], "origCost": offer["origCost"],
                    "displayPriceChg": false, "_retainDiscount": 1,
                })
        return goods

    def accept_shop_goods(self, current, goods):
        if not any(good["itemId"] == eternity_route.ETERNITY_INVITATION for good in goods):
            return super().accept_shop_goods(current, goods)
        if (offer := self.eternity_invitation_offer(current)) is None:
            self.unavailable_theme_action()
            return False
        self.current_endings()["eternity"] = offer["routeOnPurchase"]
        return True

    def place_floor_nodes(self, zone, floor):
        place_talk(self, zone, floor)
        super().place_floor_nodes(zone, floor)

    def floor_built(self, current, zone, index, floor, seed):
        pay_floor_cost(self, current, zone["id"])
        talent_rules.enter_floor(self, current, zone["id"])
        swap_boss_forms(self, current, index)

    def prepare_procedural_floor(self, zone, floor, types):
        endings = self.current_endings()
        if endings is None:
            return zone
        current = self.player_data["rlv2"]["current"]
        destination = endings.get("destination")
        destination_floor = destination is not None and destination["floor"] == floor
        if destination_floor:
            zone["id"] = destination["zoneId"]
        eternity = eternity_route.eternity_floor(
            endings.get("eternity"), floor=floor, zone_id=zone["id"], destination=destination,
            relic_ids=(item["id"] for _, item in current["inventory"]["relic"]),
        )
        if destination_floor:
            if eternity and "stageId" in eternity:
                progress = self.player_data.extra_save.save_obj[RUN_PROGRESS]
                lay_last_zone(self, zone, progress, types, destination["stageId"])
            else:
                sami_route.put_route_finale(zone, self.get_node_idx, types["boss"], None, destination["stageId"])
        if eternity and "stageId" not in eternity:
            sami_route.add_side_story(zone, self.get_node_idx, types["boss"], eternity["scene"])
        if destination_floor:
            return zone
        route = endings["abyss"]
        plan = abyss_floor(
            route, floor=floor, relic_ids=(item["id"] for _, item in current["inventory"]["relic"]),
        )
        if plan is None:
            return zone
        if not plan.get("requiresUrgent"):
            sami_route.add_side_story(zone, self.get_node_idx, types["boss"], plan["scene"])
        else:
            self.hold_urgent_battle(zone, floor, types)
        return zone

    def hold_urgent_battle(self, zone, floor, types):
        """The route needs an emergency battle on this floor: turn a cell before the end into one if none was drawn."""
        if any(node["type"] == types["elite"] for node in zone["nodes"].values()):
            return
        end = sami_route.end_column(zone["nodes"], types["boss"])
        node = max(
            (node for node in zone["nodes"].values() if 0 < node["pos"]["x"] < end),
            key=lambda node: ("stage" in node, node["pos"]["x"]),
        )
        battles, _, _ = stage_choices(self.theme_id)
        rng = Random(f"{self.procedural_seed()}:abyss-urgent:{floor}")
        node.update(type=types["elite"], stage=rng.choice(available_stages(battles, floor, "e")))

    def move_cursor(self, position):
        current = self.player_data["rlv2"]["current"]
        source = current["player"]["cursor"]["position"]
        source = source.copy() if source is not None else None
        if not super().move_cursor(position):
            return False
        self.bind_urgent_battle()
        if self.player_data.is_opening and self.procedural_seed() is not None:
            pay_move(self, current, vertical=source is not None and source["x"] == position["x"])
            self.pay_maze_step(current)
            refresh_sight(self)
        return True

    def replay_player_pending(self, player, position):
        super().replay_player_pending(player, position)
        if position is None:
            return
        # The lost reply also changed how the floor shows.
        current, zone = self.player_data["rlv2"]["current"], str(player["cursor"]["zone"])
        self.replay_delta["rlv2"]["current"]["map"] = {
            "zones": {zone: {"nodes": copy_mission_state(current["map"]["zones"][zone]["nodes"])}},
        }

    def settle_shop_shelf(self, current, theme, relics, shelf):
        shelf = super().settle_shop_shelf(current, theme, relics, shelf)
        return stock_surveyed(self, current, relics, shelf)

    def pay_route(self, current):
        _, need = route_toll(self.theme_id, current)
        lose_vision(self, current, need)

    def bind_urgent_battle(self):
        """With the 路网 any emergency battle of the floor may lead to the captive: bind the one just entered."""
        endings = self.current_endings()
        route = endings["abyss"] if endings is not None else None
        if route is None or route["phase"] != "roadnet":
            return
        current = self.player_data["rlv2"]["current"]
        if self.maze(current)[0] is not None:
            return
        stage_id = self.node_stage(self.get_current_node())
        if abyss_roadnet_group(
            floor=self.logical_floor(current["player"]["cursor"]["zone"]), stage_id=stage_id,
            has_roadnet=has_route_relic(current, sami_route.ABYSS_ROADNET),
        ):
            route["urgent"] = {"nodeId": self.get_current_node()["index"], "stageId": stage_id}

    def abyss_scene_choices(self, scene_id):
        endings = self.current_endings()
        if endings is not None and endings["abyss"] is not None:
            return abyss_choices(endings["abyss"], scene_id)

    def eternity_scene_context(self, current, scene_id):
        if scene_id not in sami_route.ETERNITY_SCENES:
            return None
        endings = self.current_endings()
        if endings is None or not endings.get("eternity"):
            return None
        cursor = current["player"]["cursor"]
        if cursor["position"] is None:
            return None
        node = self.get_current_node()
        if "realContent" not in node:
            return None
        origin = node["realContent"]["scene"]
        if origin == eternity_route.ETERNITY_CHANGE:
            role = "change"
        elif origin == eternity_route.ETERNITY_RECONSTRUCTION:
            role = "reconstruction"
        else:
            return None
        return {
            "node": {
                "role": role, "nodeId": node["index"], "floor": self.logical_floor(cursor["zone"]),
                "zoneId": current["map"]["zones"][str(cursor["zone"])]["id"],
            },
            "scene_id": scene_id, "destination": endings.get("destination"),
            "relic_ids": {item["id"] for _, item in current["inventory"]["relic"]},
        }

    def eternity_scene(self, current, scene_id):
        if (context := self.eternity_scene_context(current, scene_id)) is None:
            return None
        route = self.current_endings()["eternity"]
        if (choices := eternity_route.eternity_choices(route, **context)) is None:
            return None
        effects = {
            choice: eternity_route.eternity_choice(route, choice_id=choice, **context) for choice in choices
        }
        offered = {
            choice: effect for choice, effect in effects.items()
            if INCIDENT_NODES.gate_open(self, effect.get("gate"))
        }
        pending = node_scene(
            self.theme_id, scene_id, offered,
            {choice: effect.get("rewards", ()) for choice, effect in offered.items()},
            {choice: effect.get("costs", ()) for choice, effect in offered.items()},
        )
        self.close_unpayable(current, pending)
        return show_closed(self.theme_id, pending, list(effects))

    def is_story_scene(self, scene_id):
        if scene_id in sami_route.ETERNITY_SCENES:
            current = self.player_data["rlv2"]["current"]
            pending = roguelike_pending(current, "SCENE")
            if pending is not None and pending["content"]["scene"]["id"] == scene_id:
                return self.eternity_scene_context(current, scene_id) is not None
            return self.eternity_scene(current, scene_id) is not None
        return self.abyss_scene_choices(scene_id) is not None or super().is_story_scene(scene_id)

    def story_scene(self, scene_id):
        if scene_id in sami_route.ETERNITY_SCENES:
            current = self.player_data["rlv2"]["current"]
            if pending := self.eternity_scene(current, scene_id):
                return pending
        choices = self.abyss_scene_choices(scene_id)
        if choices is not None:
            return sami_route.abyss_scene(scene_id, choices)
        return super().story_scene(scene_id)

    def select_story_scene(self, scene_id):
        current = self.player_data["rlv2"]["current"]
        if scene_id in sami_route.ETERNITY_SCENES:
            return self.select_eternity_scene(current, scene_id)
        if self.abyss_scene_choices(scene_id) is None:
            self.select_collapsing_scene(current, scene_id)
            # A story choice may have put another boss on the floor.
            swap_boss_forms(self, current, current["player"]["cursor"]["zone"])
            return
        route = self.current_endings()["abyss"]
        choice_id = self.request_json.get("choice")
        pending = roguelike_pending(current, "SCENE")["content"]["scene"]["choices"]
        effect = abyss_choice(route, scene_id=scene_id, choice_id=choice_id)
        if effect is None or choice_id not in pending or not pending[choice_id]:
            self.response.update(result=1, error="Unavailable Integrated Strategies choice")
            return

        route["phase"] = effect["phase"]
        items = []
        if item_id := effect["relicId"]:
            self.add_run_relic(item_id)
            items.append({"id": item_id, "count": 1, "type": "RELIC"})
            record_roguelike_fact(
                self.player_data, "item_gain", itemId=item_id, count=1, source="scene",
            )
        change = effect["chaosDelta"]
        if change:
            self.change_collapse(change, "scene")
        if change > 0:
            self.record_node_fact("chaos_gain", count=change)

        self.record_node_fact("choice_resolve", sceneId=scene_id, choiceId=choice_id)
        self.response["items"] = items
        next_scene = roguelike_theme(self.theme_id)["choices"][choice_id]["nextSceneId"]
        if next_scene:
            self.show_story_scene(next_scene)
        else:
            self.finish_story_scene()

    def select_collapsing_scene(self, current, scene_id):
        """Run a base scene choice, recording any collapse change its costs made."""
        if "chaos" not in current["module"] or self.procedural_seed() is None:
            return super().select_story_scene(scene_id)
        self.change_collapse(0, "scene")
        chaos = current["module"]["chaos"]
        before = collapse_rules.read_chaos(chaos)
        super().select_story_scene(scene_id)
        if chaos["value"] != before["value"]:
            self.record_node_fact(
                "chaos_change", source="scene", delta=chaos["value"] - before["value"],
                preValue=before["value"], value=chaos["value"], preLevel=before["level"],
                afterLevel=chaos["level"], gained=max(0, chaos["level"] - before["level"]),
                lost=max(0, before["level"] - chaos["level"]),
            )

    def select_eternity_scene(self, current, scene_id):
        choice = self.request_json.get("choice")
        pending = roguelike_pending(current, "SCENE")["content"]["scene"]["choices"]
        shown = self.eternity_scene(current, scene_id)
        open_now = shown["content"]["scene"]["choices"] if shown else {}
        if choice not in pending or not pending[choice] or not open_now.get(choice):
            return self.unavailable_theme_action()
        endings = self.current_endings()
        effect = eternity_route.eternity_choice(
            endings["eternity"], choice_id=choice, **self.eternity_scene_context(current, scene_id),
        )
        if "route" in effect:
            endings["eternity"] = effect["route"]
        player = current["player"]
        items = []
        costs = self.node_items(effect.get("costs", ()))
        paid = {}
        lost = [
            slot for cost in costs if cost["type"] == "RELIC"
            for slot in self.relic_slots(current, cost["id"])[: cost["count"]]
        ]
        if lost:
            paid["lostRelics"] = lost
        if gold := sum(cost["count"] for cost in costs if cost["type"] == "GOLD"):
            paid["goldCost"] = gold
        for cost in costs:
            self.pay_node_cost(current, cost)
        for item_id, count in effect.get("rewards", ()):
            self.add_run_relic(item_id)
            items.append({"id": item_id, "count": count, "type": "RELIC"})
            record_roguelike_fact(
                self.player_data, "item_gain", itemId=item_id, count=count, source="scene",
            )
        if delta := effect.get("resourceDelta"):
            apply_run_resource(player["property"], delta["kind"], delta["count"])
        self.record_node_fact("choice_resolve", sceneId=scene_id, choiceId=choice, **paid)
        self.response["items"] = items
        if following := effect.get("sceneId"):
            self.show_story_scene(following)
        elif stage := effect.get("stageId"):
            node = self.get_current_node()
            node["type"] = self.get_node_type_int(self.theme_id, self.NodeType.BATTLE)
            del node["realContent"]
            offer_node_battle(self, current, stage)
        elif effect.get("leaveNode"):
            self.finish_story_scene()

    def rlv2_selectChoice(self):
        if self.procedural_seed() is not None:
            if replay := self.replay_maze_entry(self.player_data["rlv2"]["current"]):
                return replay
        endings = self.current_endings()
        if endings is not None and endings.get("eternity"):
            current = self.player_data["rlv2"]["current"]
            if replay := self.replay_eternity_choice(current):
                return replay
        return super().rlv2_selectChoice()

    def replay_eternity_choice(self, current):
        progress = self.player_data.extra_save.save_obj[RUN_PROGRESS]
        facts = progress.get("facts", ())
        cursor = current["player"]["cursor"]
        choice = self.request_json.get("choice")
        if not facts or cursor["position"] is None:
            return
        last = facts[-1]
        node = self.get_current_node()
        if (
            last["kind"] != "choice_resolve" or last["choiceId"] != choice or last["nodeId"] != node["index"]
            or last["floor"] != self.logical_floor(cursor["zone"]) or last["sceneId"] not in sami_route.ETERNITY_SCENES
        ):
            return
        player = current["player"]
        pending = roguelike_pending(current, "SCENE")
        expected = roguelike_theme(self.theme_id)["choices"][choice]["nextSceneId"]
        deleted = None
        if pending is not None:
            if pending["content"]["scene"]["id"] != expected:
                return
            self.replay_player_pending(player, cursor["position"].copy())
            if last["sceneId"].startswith("scene_ro3_ex2"):
                self.replay_entry_grants(current)
                if "lostRelics" in last:
                    deleted = {"rlv2": {"current": {"inventory": {"relic": list(last["lostRelics"])}}}}
        elif choice == "choice_ro3_ex1_3" and roguelike_pending(current, "BATTLE") is not None:
            zone_key, node_id = str(cursor["zone"]), node["index"]
            self.replay_player_pending(player, cursor["position"].copy())
            self.replay_delta["rlv2"]["current"]["map"] = {"zones": {
                zone_key: {"nodes": {node_id: copy_mission_state(node)}},
            }}
            deleted = {"rlv2": {"current": {"map": {"zones": {
                zone_key: {"nodes": {node_id: ["realContent"]}},
            }}}}}
        elif choice == "choice_leave" and player["state"] == "WAIT_MOVE" and not len(player["pending"]):
            self.replay_player_pending(player, cursor["position"].copy())
        if self.replay_delta is not None:
            self.response["items"] = []
            return self.movement_response(deleted=deleted)

    def read_battle_result(self, current, pending, stage_id):
        decoded, special = super().read_battle_result(current, pending, stage_id)
        endings = self.current_endings()
        if endings is None or not endings.get("eternity") or stage_id != eternity_route.ETERNITY_SPECIAL_STAGE:
            return decoded, special
        if decoded is None:
            return None, None
        floor = self.logical_floor(current["player"]["cursor"]["zone"])
        node_id = self.get_current_node()["index"]
        fact = {"floor": floor, "nodeId": node_id, "stageId": stage_id, "won": decoded[0]}
        plan = eternity_route.eternity_after_battle(
            endings["eternity"], floor=floor, node_id=node_id, stage_id=stage_id, accepted_battle=fact,
            relic_ids=(item["id"] for _, item in current["inventory"]["relic"]),
        )
        if plan is None:
            return None, None
        life, shield = life_after_battle(
            roguelike_theme(self.theme_id), current, pending["content"]["battle"], decoded[2],
        )
        return decoded, {**plan, "remainingLife": life, "shield": shield}

    def apply_special_battle(self, plan, reward):
        self.current_endings()["eternity"] = plan["route"]
        current = self.player_data["rlv2"]["current"]
        prop = current["player"]["property"]
        hp = prop["hp"]
        shield_lost = prop["shield"] - plan["shield"]
        prop["shield"] = plan["shield"]
        remaining_life = plan["remainingLife"]
        damage = max(0, hp["current"] - remaining_life) if remaining_life is not None else 0
        if remaining_life is not None:
            hp["current"] = min(remaining_life, hp["max"])
        item_id = plan["rewardRelicId"]
        if item_id is None:
            queue_roguelike_settlement(self.player_data)
            return
        reward = battle_rewards(
            self.player_data, roguelike_theme(self.theme_id), current, "cntBattleNormal",
            stage_id=eternity_route.ETERNITY_SPECIAL_STAGE, drops=[[item_id]],
            **self.battle_terms(current, eternity_route.ETERNITY_SPECIAL_STAGE),
        )
        reward["earn"]["damage"] = damage
        reward["earn"]["hp"] -= damage
        reward["earn"]["shield"] -= shield_lost
        reward["isPerfect"] = int(damage == 0)
        self.queue_battle_reward(reward)

    def more_chests(self, current):
        return super().more_chests(current) + economy("battle.more_chest_chance")

    def take_battle_item(self, current, kind, item_id, count):
        if kind == "EXPLORE_TOOL":
            explore.add_tool(current, item_id)
        else:
            super().take_battle_item(current, kind, item_id, count)

    def accepted_battle_route_reward(self, current, stage_id, result, reward):
        node = self.get_current_node()
        for group in reward["rewards"]:
            for item in group["items"]:
                item["count"] = self.scale_node_gain(current, node, item["id"], item["count"])
        if explore.exploring(current):
            explore.finish_reward(self, current, result[0], reward)
        if result[0] and season_rules(current["game"]):
            self.add_totem_drop(current, stage_id, reward)
        return super().accepted_battle_route_reward(current, stage_id, result, reward)

    def battle_kind(self, current, stage_id, node):
        """The node type a battle pays as; an investigation can put the stage of a boss on an ordinary node."""
        if explore.exploring(current):
            return self.node_type_name(node)
        stage = roguelike_theme(self.theme_id)["stages"][stage_id]
        return "BATTLE_BOSS" if stage["isBoss"] else "BATTLE_ELITE" if stage["isElite"] else "BATTLE_NORMAL"

    def get_stage_floor(self, stage_id):
        current = self.player_data["rlv2"]["current"]
        if explore.exploring(current) or self.maze(current)[0] is not None:
            # The enemies grow with the floors of the run, whichever stage is met; a 深埋迷境 is none.
            return self.logical_floor(current["player"]["cursor"]["zone"])
        return super().get_stage_floor(stage_id)

    def totem_offers(self, current, node, stage_id):
        """The 密文板 which the battle on this node drops besides its pay, one list for each choice."""
        theme = roguelike_theme(self.theme_id)
        seed = self.player_data.extra_save.save_obj[RUN_PROGRESS]["map_seed"]
        rng = Random(f"{seed}:drop:{self.node_record_key(node['index'])}")
        dropped = totem_rules.battle_drop(
            theme, sami_route.totem_definitions(), self.battle_kind(current, stage_id, node), rng,
            hosted=normal_run(self),
        )
        dropped = talent_rules.widen_totem_choice(self, current, dropped, rng)
        return [offered for offered in (dropped, *extra_totems(self, current, node)) if offered]

    def add_totem_drop(self, current, stage_id, reward):
        groups = reward["rewards"]
        for offered in self.totem_offers(current, self.get_current_node(), stage_id):
            groups.append({
                "index": len(groups), "done": False, "exDrop": False, "exDropSrc": "TOTEM_EXTRA",
                "items": [{"sub": sub, "id": item_id, "count": 1} for sub, item_id in enumerate(offered)],
            })

    def battle_terms(self, current, stage_id):
        terms = {**super().battle_terms(current, stage_id), **collapse_experience(self, current)}
        return {**terms, **explore.pay_terms()} if explore.exploring(current) else terms

    def rlv2_chooseBattleReward(self):
        current = self.player_data["rlv2"]["current"]
        if self.player_data.is_opening and roguelike_pending(current, "BATTLE_REWARD") is not None:
            pending = current["player"]["pending"].copy()
            group = next(
                (row for row in pending[0]["content"]["battleReward"]["rewards"]
                 if str(row["index"]) == str(self.request_json["index"])), None,
            )
            reward = None if group is None else next(
                (item for item in group["items"] if str(item["sub"]) == str(self.request_json["sub"])), None,
            )
            theme = roguelike_theme(self.theme_id)
            if (
                reward is not None and not group["done"] and reward["id"] in theme["items"]
                and theme["items"][reward["id"]]["type"] == "TOTEM"
            ):
                if not self.accept_battle_reward(current, reward):
                    return self.unavailable_theme_action()
                sami_route.initialize(current)
                sami_route.add_sigil(self, current, reward["id"], int(faketime()))
                group["done"] = true
                current["player"]["pending"] = pending
                record_roguelike_fact(
                    self.player_data, "item_gain", itemId=reward["id"], count=1, source="battle",
                )
                return
        return super().rlv2_chooseBattleReward()

    def accept_battle_reward(self, current, reward):
        endings = self.current_endings()
        route = endings.get("eternity") if endings is not None else None
        if route is None or reward["id"] != eternity_route.ETERNITY_FLUID:
            return super().accept_battle_reward(current, reward)
        node = self.get_current_node()
        claimed = eternity_route.eternity_after_claim(
            route, floor=self.logical_floor(current["player"]["cursor"]["zone"]),
            node_id=node["index"], stage_id=node["stage"], claimed_relic_id=reward["id"],
        )
        if claimed is None:
            return False
        endings["eternity"] = claimed
        return True

    def get_unkeep_buff(self):
        buffs = super().get_unkeep_buff()
        if self.player_data.is_opening:
            buffs.extend(paradigm_buffs(self))
            current = self.player_data["rlv2"]["current"]
            if explore.exploring(current):
                buffs.extend(explore.battle_buffs(roguelike_theme(self.theme_id), current))
            buffs.extend(self.maze_buffs(current, buffs))
        if self.player_data.is_opening and self.player_data["rlv2"]["current"]["player"]["cursor"]["position"] is not None:
            node = self.get_current_node()
            if "attach" in node:
                buffs.extend(totem_rules.badge_buffs(
                    roguelike_theme(self.theme_id), node["attach"].copy(), totem_rules.COMBAT_BUFFS,
                ))
        endings = self.current_endings()
        route = endings["abyss"] if endings is not None else None
        if route is None or not route.get("urgent"):
            return buffs
        node = self.get_current_node()
        urgent = route["urgent"]
        if node["index"] != urgent["nodeId"] or "stage" not in node or node["stage"] != urgent["stageId"]:
            return buffs
        current = self.player_data["rlv2"]["current"]
        floor = current["player"]["cursor"]["zone"] - self.get_zone_idx(0) + 1
        if abyss_roadnet_group(
            floor=floor, stage_id=node["stage"], has_roadnet=has_route_relic(current, sami_route.ABYSS_ROADNET),
        ):
            theme = roguelike_theme(self.theme_id)
            buffs.extend(
                buff.copy() for _, buff in theme["relics"][sami_route.ABYSS_ROADNET]["buffs"]
                if buff["key"] == "level_hidden_group_enable"
            )
        return buffs

    def rlv2_finishBattleReward(self):
        current = self.player_data["rlv2"]["current"]
        endings = self.current_endings()
        if self.player_data.is_opening and roguelike_pending(current, "BATTLE_REWARD") is None:
            if endings is not None:
                self.replay_continuation(current, endings)
            if self.replay_delta is None:
                self.replay_exit_arrival(current)
            return
        if endings is None:
            return super().rlv2_finishBattleReward()
        player = current["player"]

        node = self.get_current_node()
        cursor = player["cursor"]
        zone = current["map"]["zones"][str(cursor["zone"])]
        floor = cursor["zone"] - self.get_zone_idx(0) + 1
        progress = self.player_data.extra_save.save_obj[RUN_PROGRESS]
        accepted = next(
            (fact for fact in reversed(progress.get("facts", ())) if fact["kind"] == "battle_finish"), None,
        )
        battle = {"floor": floor, "node_id": node["index"], "stage_id": node["stage"], "accepted_battle": accepted}
        eternity = endings.get("eternity")
        previous_destination = endings.get("destination")
        if eternity and node["stage"] == eternity_route.ETERNITY_SPECIAL_STAGE:
            if eternity["phase"] == "reward_pending":
                if eternity["battle"] != {"floor": floor, "nodeId": node["index"], "stageId": node["stage"]}:
                    return self.unavailable_theme_action()
                endings["eternity"] = {"phase": "spent"}
            return super().rlv2_finishBattleReward()
        if eternity and base_form(node["stage"]) == eternity_route.ETERNITY_BOSS:
            if (
                eternity["phase"] != "reconstructed" or floor not in (6, 7)
                or previous_destination != {"floor": floor, "zoneId": "zone_7", "stageId": eternity_route.ETERNITY_BOSS}
                or zone["id"] != "zone_7" or not has_route_relic(current, eternity_route.ETERNITY_FLUID)
                or accepted is None or accepted["won"] is not True or accepted["floor"] != floor
                or accepted["nodeId"] != node["index"] or accepted["stageId"] != node["stage"]
            ):
                return self.unavailable_theme_action()
            return super().rlv2_finishBattleReward()

        route = endings["abyss"]
        if captive := abyss_after_urgent(
            route, **battle, has_roadnet=has_route_relic(current, sami_route.ABYSS_ROADNET),
        ):
            endings["abyss"] = captive
            self.show_story_scene(sami_route.ABYSS_CAPTIVE)
            return

        destination = self.next_ending(current, endings, battle)
        if destination is None:
            return super().rlv2_finishBattleReward()

        endings["destination"] = destination
        player["toEnding"] = "ro3_ending_4" if destination["stageId"] == eternity_route.ETERNITY_BOSS else "ro3_ending_3"
        player["chgEnding"] = true
        player["state"] = "WAIT_MOVE"
        player["pending"] = []
        self.leave_node(advance_floor=True)

    def next_ending(self, current, endings, battle):
        """The floor and boss which follow this accepted battle, or None."""
        relics = [item["id"] for _, item in current["inventory"]["relic"]]
        return ending_destination(
            **battle, zone_id=current["map"]["zones"][str(current["player"]["cursor"]["zone"])]["id"],
            abyss_ready=abyss_ready(endings["abyss"], relics),
            eternity_ready=(
                (battle["floor"] == 5 or endings.get("destination") == {
                    "floor": 6, "zoneId": "zone_6", "stageId": "ro3_b_6",
                }) and eternity_route.eternity_ready(endings.get("eternity"), relics)
            ),
        )

    def can_continue_ending(self, current, progress, stage_id):
        endings = self.current_endings()
        if endings is None or base_form(stage_id) == eternity_route.ETERNITY_BOSS:
            return False
        accepted = next(
            (fact for fact in reversed(progress.get("facts", ())) if fact["kind"] == "battle_finish"), None,
        )
        return self.next_ending(current, endings, {
            "floor": self.logical_floor(current["player"]["cursor"]["zone"]),
            "node_id": self.get_current_node()["index"], "stage_id": stage_id, "accepted_battle": accepted,
        }) is not None

    def replay_continuation(self, current, endings):
        player = current["player"]
        cursor = player["cursor"]
        position = cursor["position"]
        destination = endings.get("destination")
        captive = roguelike_pending(current, "SCENE")
        if position is not None and captive is not None and captive["content"]["scene"]["id"] == sami_route.ABYSS_CAPTIVE:
            self.replay_player_pending(player, position.copy())
            return
        trace = player["trace"]
        settled = player["state"] == "WAIT_MOVE" and not len(player["pending"])
        foreseen = len(player["pending"]) == 1 and roguelike_pending(current, "PREDICT") is not None
        if (
            destination is None or cursor["zone"] != self.get_zone_idx(destination["floor"] - 1)
            or position is not None or not (settled or foreseen)
            or not len(trace) or trace[-1]["zone"] != cursor["zone"] - 1
        ):
            return
        zone_key = str(cursor["zone"])
        zone = current["map"]["zones"][zone_key]
        if zone["id"] != destination["zoneId"]:
            return
        self.replay_player_pending(player, None)
        delta = self.replay_delta["rlv2"]["current"]
        delta["player"].update(toEnding=player["toEnding"], chgEnding=player["chgEnding"])
        delta["map"] = {"zones": {zone_key: copy_mission_state(zone)}}
        module = {
            key: copy_mission_state(current["module"][key])
            for key in ("vision", "totem", "chaos") if key in current["module"]
        }
        if module:
            delta["module"] = module
