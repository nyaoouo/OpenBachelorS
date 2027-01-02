"""The run of an Integrated Strategies game, for what no theme changes."""
import logging
from enum import Enum
from copy import deepcopy
from functools import partial
from random import Random

from fastapi.responses import JSONResponse

from ...const.json_const import true, false, null
from ...const.filepath import ROGUELIKE_TOPIC_TABLE, CHARACTER_TABLE, CHAR_PATCH_TABLE, RLV2_DATA
from ...util.const_json_loader import const_json_loader, ConstJson
from ...util.player_data import char_id_lst, player_data_template
from ...util.faketime import faketime
from .game import (
    RUN_PROGRESS,
    roguelike_battle_result,
    roguelike_boss_ending,
    roguelike_pending,
    roguelike_theme,
    queue_roguelike_settlement,
    record_roguelike_fact,
    record_roguelike_visit,
)
from .medals import roguelike_medal_squad
from .shop import ACTIVE_TOOL_SHELVES, active_tool_count, as_battle_shop, is_shop_event, shelf_ticket, shop_content
from .shop_refresh import shop_refresh_fields, shop_refresh_goods, shop_refresh_quote
from .chests import ChestRoute
from .challenge import (
    investigation_rules,
    challenge_experience,
    challenge_init,
    predefined_levels,
    challenge_variant,
)
from .challenge_map import (
    REST,
    SACRIFICE,
    investigation_scene,
    investigation_scene_choices,
)
from .items import (
    FRONTLINE,
    RANDOM_RECRUIT_GROUP,
    RANGED,
    STARTING_PROFESSIONS,
    apply_immediate_relic,
    apply_run_resource,
    available_run_relics,
    gold_relic,
    immediate_reward_tickets,
    life_after_battle,
    extra_battle_relic,
    battle_rewards,
    run_relic_buffs,
    starting_roguelike_property,
)
from .squad_unlock import roguelike_band_unlocked
from .battle_pay import ticket_changes
from .relic_draw import draw_relics
from .recruit import (
    VISITOR_TYPES,
    char_form_professions,
    extra_temp_rarities,
    mark_relic_spent,
    extra_shop_goods,
    initial_recruit,
    is_obtainable,
    may_visit,
    owned_local_operators,
    recruit_char_buffs,
    squad_buffs,
    squad_direct_rules,
    squad_initial_tickets,
    squad_random_direct_rules,
    veteran_ticket_rules,
    squad_shop_ticket,
    ticket_traits,
    troop_promotion_slot,
    troop_promotions,
    quote_recruits,
    raised_temp_rarity,
    refresh_recruit_quotes,
    roll_squad_random_direct,
    spend_recruit_once_relics,
    visitor_type,
)
from ...mission.missions import copy_mission_state
from ..run_economy import bind_economy, economy, floor_value
from ..run_economy_choice import new_run_tier
from . import theme_of
from .map import GRID_EMPTY, build_map_floor, column_weights, draw_middle_forms
from .nodes import normal_run
from .battle_report import common_battle_facts, reported_counter
from .endbook import won_chapters
from ...special_operator.in_run import (
    record_masters, run_masters, set_own_masters, squad_source, untrained_buffs,
)
from . import course, extra_drop, relic_unlock
from .fail_protect import survive_by_relic
from .init_support import InitSupportRoute
from .assist import AssistRoute
from .floor_window import FloorWindowRoute
from .event_battle import start_offered_battle
from .relics import (
    add_relic_layers, count_battle_layers, discount_goods, listed_relics, node_rewards, sync_relic_layers,
    won_battle_rewards,
)
from .side_route import (
    move_edge,
    route_cost_delta,
    route_item_count,
    route_toll,
    spend_route_item,
)
from .route import STORY, THEME_ROUTE, theme_floor_route
from .scene import (
    INCIDENT,
    build_story_scene,
    client_reward_preview,
    is_configured_scene,
)
from .month_team import (
    MONTH_TEAM,
    install_month_team_chars,
    month_team_init,
    month_team_pending,
    month_team_promotion_slot,
    month_team_promotions,
    month_team_tickets,
    record_month_team_battle,
)
from .meta import (
    apply_roguelike_talents,
    has_roguelike_talents,
    roguelike_shop_bank,
    roguelike_talent_buffs,
)
from .progress import ORDINARY_MODES, explored, ordinary_map, roguelike_band, roguelike_init
from .seed_mode import start_typed_run
from ...util.helper import get_char_num_id
from ...util.assist_ext import profession_lst
from ...util import run_random
from ...util.run_random import bind_run, choice, new_run_seed, randint, sample


logger = logging.getLogger(__name__)
BATTLE_ID = "00000000-0000-0000-0000-000000000000"
LEFT_BATTLE = "leftBattle"


def build_profession_char_id_lst_dict():
    profession_char_id_lst_dict = {}

    for i, profession in profession_lst:
        profession_char_id_lst_dict[profession] = []

    character_table = const_json_loader[CHARACTER_TABLE]

    for i, char_id in char_id_lst:
        profession = character_table[char_id]["profession"]

        profession_char_id_lst_dict[profession].append(char_id)

    return ConstJson(profession_char_id_lst_dict)


profession_char_id_lst_dict = build_profession_char_id_lst_dict()
TICKET_PENDINGS = ("GAME_INIT_RECRUIT", "SHOP", "BATTLE_SHOP", "BATTLE_REWARD")


def _of_relic(ticket):
    return "from" in ticket and ticket["from"] == "relic"


class Rlv2BasicManager(InitSupportRoute, AssistRoute, ChestRoute, FloorWindowRoute):
    # The side route of the theme: a module with DEFAULT_ENDING, SCENES, ALT_CHOICE, initialize(), scene(),
    # shape_floor() and the other names the run asks of an active route.
    theme_route = None
    # Whether a reward may not raise life above its maximum.
    life_capped = True
    # Scene ids which an opening run answers itself without a side route.
    # Whether the theme can take a run to the zone a protecting relic leads to (enter_fail_protect_zone).
    fail_protect_zones = False

    def __init__(self, player_data, theme_id, request_json, response):
        self.player_data = player_data
        self.theme_id = theme_id
        self.request_json = request_json
        self.response = response
        self.grid_path = ()
        self.replay_delta = None
        bind_run(self.run_draw_place)
        bind_economy("rlv2", theme_id, self.run_tier, self.run_preset)
        relic_unlock.bind_run_relics(player_data)

    def run_tier(self):
        """The tier of numbers the current run took at its start, None for a run without one."""
        progress = self.player_data.extra_save.save_obj.get(RUN_PROGRESS) if self.player_data.is_opening else None
        return progress.get("economyTier") if progress else None

    def run_preset(self):
        """The investigation whose rows hold in the current run, None in another run."""
        game = self.player_data["rlv2"]["current"]["game"] if self.player_data.is_opening else None
        return game["predefined"] if game is not None and "mode" in game and game["mode"] == "CHALLENGE" else None

    def run_draw_place(self):
        """The progress that holds the seed of the current run and the player's place in it."""
        progress = self.player_data.extra_save.save_obj.get(RUN_PROGRESS) if self.player_data.is_opening else None
        if not progress or "map_seed" not in progress:
            return None
        player = self.player_data["rlv2"]["current"]["player"]
        if player is None:
            return None
        cursor = player["cursor"]
        position = cursor["position"]
        return progress, f"{cursor['zone']}:" + ("" if position is None else f"{position['x']},{position['y']}")

    def rlv2_createGame(self):
        mode = self.request_json["mode"]
        mode_grade = self.request_json["modeGrade"]

        detail = roguelike_theme(self.theme_id)
        predefined_id = self.request_json.get("predefinedId") or None
        team = None
        if self.player_data.is_opening:
            if mode == MONTH_TEAM:
                team = detail["monthSquad"][predefined_id]
                init_obj = month_team_init(detail, predefined_id, mode_grade)
            elif mode == "CHALLENGE":
                init_obj = challenge_init(detail, mode_grade, predefined_id)
                bind_economy("rlv2", self.theme_id, self.run_tier, lambda: predefined_id)
            else:
                init_obj = roguelike_init(detail, mode, mode_grade)
        else:
            init_obj = next(
                (row for _, row in detail["init"]
                 if row["modeId"] == mode and row["modeGrade"] == mode_grade),
                detail["init"][0],
            )

        init_band_relic_lst = init_obj["initialBandRelic"].copy()
        init_band_relic_dict = {}

        for i, init_band_relic in enumerate(init_band_relic_lst):
            locked = self.player_data.is_opening and self.band_is_locked(init_band_relic, mode)
            init_band_relic_dict[str(i)] = {"id": init_band_relic, "count": 0 if locked else 1}

        init_groups = init_obj["initialRecruitGroup"]
        init_recruit_group_lst = init_groups.copy() if init_groups is not None else []
        if (
            self.player_data.is_opening and mode in ORDINARY_MODES and RANDOM_RECRUIT_GROUP in init_recruit_group_lst
            and len(init_recruit_group_lst) > 1
            and not explored(detail, self.player_data["rlv2"]["outer"][self.theme_id])
        ):
            init_recruit_group_lst.remove(RANDOM_RECRUIT_GROUP)

        ending_id = next(key for key, _ in detail["endings"])

        rlv2_obj = {
            "player": {
                "state": "INIT",
                "property": {
                    "exp": 0,
                    "level": 10,
                    "maxLevel": 10,
                    "hp": {"current": 1, "max": 1},
                    "gold": 99999,
                    "shield": 99999,
                    "capacity": 13,
                    "population": {"cost": 0, "max": 99999},
                    "conPerfectBattle": 0,
                    "hpShowState": "NORMAL",
                },
                "cursor": {"zone": 0, "position": null},
                "trace": [],
                "pending": [
                    {
                        "index": "e_0",
                        "type": "GAME_INIT_RELIC",
                        "content": {
                            "initRelic": {
                                "step": [1, 3],
                                "items": init_band_relic_dict,
                            }
                        },
                    },
                    {
                        "index": "e_1",
                        "type": "GAME_INIT_RECRUIT_SET",
                        "content": {
                            "initRecruitSet": {
                                "step": [2, 3],
                                "option": init_recruit_group_lst,
                            }
                        },
                    },
                    {
                        "index": "e_2",
                        "type": "GAME_INIT_RECRUIT",
                        "content": {
                            "initRecruit": {
                                "step": [3, 3],
                                "tickets": [],
                                "showChar": [],
                                "team": null,
                            }
                        },
                    },
                ],
                "status": {"bankPut": 0},
                "toEnding": ending_id,
                "chgEnding": false,
            },
            "map": {"zones": {}},
            "troop": {
                "chars": {},
                "expedition": [],
                "expeditionDetails": {},
                "expeditionReturn": null,
                "hasExpeditionReturn": false,
            },
            "inventory": {
                "relic": {},
                "recruit": {},
                "trap": null,
                "consumable": {},
                "exploreTool": {},
            },
            "game": {
                "mode": mode,
                "predefined": null,
                "outer": {"support": false},
                "start": 1700000000,
                "modeGrade": mode_grade,
                "equivalentGrade": mode_grade,
            },
            "buff": {"tmpHP": 99999, "capsule": null, "squadBuff": []},
            "record": {"brief": null},
            "module": {},
        }

        if self.player_data.is_opening:
            rlv2_obj["game"]["start"] = int(faketime())
            game = rlv2_obj["game"]
            game["predefined"] = predefined_id
            progress = self.player_data.extra_save.save_obj.setdefault(RUN_PROGRESS, {})
            progress["economyTier"] = new_run_tier("rlv2")
            levels = predefined_levels(detail, game)
            rules = investigation_rules(game)
            # The common table also holds the levels which only a squad opens.
            rlv2_obj["player"]["property"] = starting_roguelike_property(init_obj, len(levels) if levels else 10)
            rlv2_obj["buff"]["tmpHP"] = 0
            apply_roguelike_talents(self.player_data, self.theme_id, rlv2_obj)
            if activity_id := self.request_json.get("activityId"):
                game["activity"] = activity_id
                seed = start_typed_run(self.player_data, self.theme_id, activity_id)
            else:
                seed = new_run_seed()
            if mode == "CHALLENGE":
                seed = f"{seed}:{predefined_id}:{init_obj['predefinedStyle'] or ''}"
            progress["map_seed"] = seed
            bind_run(lambda: (progress, "start"))
            if team is not None:
                rlv2_obj["player"]["pending"] = month_team_pending(
                    self.theme_id, team, init_obj, init_band_relic_dict
                )
            if rules is not None and (rules.operators or init_groups is None):
                first = rlv2_obj["player"]["pending"][0]
                first["content"]["initRelic"]["step"] = [1, 1]
                rlv2_obj["player"]["pending"] = [first]
            if self.theme_route is not None and ordinary_map(game):
                outer = self.player_data["rlv2"]["outer"][self.theme_id]
                progress[THEME_ROUTE] = self.theme_route_open(outer)
                self.theme_route.initialize(rlv2_obj)
            relic_unlock.run_started(
                self.player_data, self.theme_id, detail, progress, game,
            )
            record_masters(self.player_data, progress)
            self.start_run(rlv2_obj, progress, detail)
            self.add_init_support(rlv2_obj, progress)

        self.player_data["rlv2"]["current"] = rlv2_obj
        if self.player_data.is_opening and mode == "CHALLENGE":
            current = self.player_data["rlv2"]["current"]
            for relic_id in rules.starting_relics:
                self.add_run_relic(relic_id)
            if rules.random_relics:
                self.add_run_relic(Random(f"{seed}:start-relic").choice(rules.random_relics))
            self.add_operators(rules.operators)
            self.investigation_started(current, predefined_id)

    def investigation_started(self, current, preset):
        """After the new investigation's current run, starting relics and operators are stored."""

    def start_run(self, rlv2_obj, progress, detail):
        """Once in an opening createGame, before the new run is stored.

        progress is its run record, detail the theme's table.
        """

    def theme_route_open(self, outer):
        """Whether a new run on the ordinary map gets the side route; outer is the theme's archive."""
        record = outer["record"]
        endings = record["endingCnt"] if "endingCnt" in record else {}
        normal = endings["NORMAL"] if "NORMAL" in endings else {}
        ending = self.theme_route.DEFAULT_ENDING
        return ending in normal and normal[ending] > 0

    def rlv2_giveUpGame(self):
        if self.player_data.is_opening:
            queue_roguelike_settlement(self.player_data)
            return

        self.player_data["rlv2"]["current"] = {
            "player": null,
            "map": null,
            "troop": null,
            "inventory": null,
            "game": null,
            "buff": null,
            "module": null,
            "record": null,
        }

    def band_is_locked(self, band_id, mode=None):
        if mode is None:
            mode = self.player_data["rlv2"]["current"]["game"]["mode"]
        if mode not in ("NORMAL", "EASY"):
            return False
        return not roguelike_band_unlocked(
            self.player_data, self.theme_id, roguelike_theme(self.theme_id), band_id,
        )

    def rlv2_chooseInitialRelic(self):
        init_band_relic_idx = str(self.request_json["select"])

        pending_lst = self.player_data["rlv2"]["current"]["player"]["pending"].copy()
        if self.player_data.is_opening and (
            not pending_lst or pending_lst[0]["type"] != "GAME_INIT_RELIC"
            or init_band_relic_idx not in pending_lst[0]["content"]["initRelic"]["items"]
        ):
            return
        init_band_relic = pending_lst[0]["content"]["initRelic"]["items"][
            init_band_relic_idx
        ]["id"]
        if self.player_data.is_opening and self.band_is_locked(init_band_relic):
            self.response.update(result=1, error="Integrated Strategies squad is locked")
            return
        self.add_run_relic(init_band_relic)
        if self.player_data.is_opening:
            progress = self.player_data.extra_save.save_obj.setdefault(RUN_PROGRESS, {})
            theme = roguelike_theme(self.theme_id)
            progress["band"] = roguelike_band(theme, init_band_relic)
            self.add_squad_characters(theme, init_band_relic)

        pending_lst.pop(0)
        current = self.player_data["rlv2"]["current"]
        if self.player_data.is_opening and current["game"]["mode"] == MONTH_TEAM and pending_lst:
            extra = squad_initial_tickets(theme, (init_band_relic,))
            pending_lst[0]["content"]["initRecruit"]["tickets"] = [
                self.add_run_ticket(ticket, "initial")
                for ticket in (*month_team_tickets(self.theme_id, current["game"]["predefined"]), *extra)
            ]
        current["player"]["pending"] = pending_lst
        if self.player_data.is_opening:
            self.squad_chosen(current)
            if not pending_lst:
                # Without recruit pages the client asks for nothing before it shows the map.
                self.rlv2_finishEvent()

    def squad_chosen(self, current):
        """After an opening run has its squad and the operators it brings, before the first tickets."""

    def initial_tickets(self, current, group, progress):
        """When an initial recruit set is chosen: its tickets where they are not the ordinary ones, else None."""
        if group != RANDOM_RECRUIT_GROUP:
            return None
        suffix = theme_of(self.theme_id).random_set_ticket
        kinds = f"{choice(FRONTLINE + RANGED)}_{suffix}", choice(FRONTLINE), choice(RANGED)
        return tuple(f"{self.theme_id}_recruit_ticket_{kind}" for kind in kinds)

    def rlv2_chooseInitialRecruitSet(self):
        init_recruit_group = self.request_json["select"]

        pending_lst = self.player_data["rlv2"]["current"]["player"]["pending"].copy()
        if self.player_data.is_opening:
            if not pending_lst or pending_lst[0]["type"] != "GAME_INIT_RECRUIT_SET":
                return
            groups = pending_lst[0]["content"]["initRecruitSet"]["option"]
            key = str(init_recruit_group)
            if key.isdecimal() and int(key) < len(groups):
                key = groups[int(key)]
            if key not in groups:
                self.response.update(result=1, error="Unknown initial recruit set")
                return
            current = self.player_data["rlv2"]["current"]
            progress = self.player_data.extra_save.save_obj.setdefault(RUN_PROGRESS, {})
            progress[course.START_GROUP] = key
            if (tickets := self.initial_tickets(current, key, progress)) is None:
                professions = STARTING_PROFESSIONS.get(key)
                if professions is None:
                    valid = [profession.lower() for _, profession in profession_lst]
                    professions = sample(valid, 2 if key.startswith("recruit_group_m") else 3)
                tickets = tuple(f"{self.theme_id}_recruit_ticket_{profession}" for profession in professions)
            theme = roguelike_theme(self.theme_id)
            held = (item["id"] for _, item in current["inventory"]["relic"])
            extra = squad_initial_tickets(theme, held)
            pending_lst[1]["content"]["initRecruit"]["tickets"] = [
                self.add_run_ticket(ticket_id, "initial") for ticket_id in (*tickets, *extra)
            ]

        pending_lst.pop(0)
        self.player_data["rlv2"]["current"]["player"]["pending"] = pending_lst

    def sell_scrap(self, recycle):
        """rlv2_shopAction with recycle: the theme's reply, None when nothing here can be sold."""
        return None

    class NodeType(Enum):
        BATTLE = 1
        ELITE_BATTLE = 2
        BOSS_BATTLE = 4
        SHOP = 8
        DUEL = 262144

    def get_node_type_int(self, theme_id, node_type):
        return theme_of(theme_id).node_types.get(node_type.name, -1)

    MAX_NODE_POS_X = 10
    MAX_NODE_POS_Y = 4

    def get_zone_idx(self, zone_num_idx):
        return 1000 + zone_num_idx

    def get_node_idx(self, node_pos_x, node_pos_y):
        if not node_pos_x:
            return f"{node_pos_y}"
        return f"{node_pos_x}0{node_pos_y}"

    def create_simple_zone_obj(self, zone_num_idx):
        zone_obj = {
            "id": f"zone_{zone_num_idx + 1}",
            "index": self.get_zone_idx(zone_num_idx),
            "nodes": {},
            "variation": [],
        }

        node_type_int = self.get_node_type_int(self.theme_id, self.NodeType.SHOP)

        first_node_pos_x, first_node_pos_y = 0, 0
        first_node_idx = self.get_node_idx(first_node_pos_x, first_node_pos_y)
        first_node_obj = {
            "index": first_node_idx,
            "pos": {"x": first_node_pos_x, "y": first_node_pos_y},
            "next": [],
            "type": node_type_int,
        }
        zone_obj["nodes"][first_node_idx] = first_node_obj

        node_pos_x, node_pos_y = 1, 0
        node_idx = self.get_node_idx(node_pos_x, node_pos_y)
        node_obj = {
            "index": node_idx,
            "pos": {"x": node_pos_x, "y": node_pos_y},
            "next": [],
            "type": node_type_int,
        }
        zone_obj["nodes"][node_idx] = node_obj

        zone_obj["nodes"][first_node_idx]["next"].append(
            {"x": node_pos_x, "y": node_pos_y}
        )

        return zone_obj

    def add_zone_obj_last_node(self, zone_obj, last_node_pos_x):
        node_type_int = self.get_node_type_int(self.theme_id, self.NodeType.SHOP)

        last_node_pos_y = 0
        last_node_idx = self.get_node_idx(last_node_pos_x, last_node_pos_y)
        last_node_obj = {
            "index": last_node_idx,
            "pos": {"x": last_node_pos_x, "y": last_node_pos_y},
            "next": [],
            "type": node_type_int,
            "zone_end": true,
        }
        zone_obj["nodes"][last_node_idx] = last_node_obj

        first_node_pos_x, first_node_pos_y = 0, 0
        first_node_idx = self.get_node_idx(first_node_pos_x, first_node_pos_y)
        zone_obj["nodes"][first_node_idx]["next"].append(
            {"x": last_node_pos_x, "y": last_node_pos_y}
        )

    def create_simple_map(self):
        zone_dict = {}

        first_node_pos_x, first_node_pos_y = 0, 0
        first_node_idx = self.get_node_idx(first_node_pos_x, first_node_pos_y)

        zone_num_idx = 0
        zone_idx = self.get_zone_idx(zone_num_idx)
        zone_obj = self.create_simple_zone_obj(zone_num_idx)

        node_pos_x, node_pos_y = 1, 1

        for stage_id, stage_obj in roguelike_theme(self.theme_id)["stages"]:
            if node_pos_y >= self.MAX_NODE_POS_Y:
                node_pos_y = 0
                node_pos_x += 1
            if node_pos_x >= self.MAX_NODE_POS_X - 1:
                self.add_zone_obj_last_node(zone_obj, node_pos_x)
                zone_dict[str(zone_idx)] = zone_obj

                zone_num_idx += 1
                zone_idx = self.get_zone_idx(zone_num_idx)
                zone_obj = self.create_simple_zone_obj(zone_num_idx)

                node_pos_x, node_pos_y = 1, 1

            node_type = self.NodeType.BATTLE
            if stage_obj["isElite"]:
                node_type = self.NodeType.ELITE_BATTLE
            if stage_obj["isBoss"]:
                node_type = self.NodeType.BOSS_BATTLE
            if "_duel_" in stage_id:
                node_type = self.NodeType.DUEL

            node_type_int = self.get_node_type_int(self.theme_id, node_type)

            node_idx = self.get_node_idx(node_pos_x, node_pos_y)
            node_obj = {
                "index": node_idx,
                "pos": {"x": node_pos_x, "y": node_pos_y},
                "next": [],
                "type": node_type_int,
                "stage": stage_id,
            }
            zone_obj["nodes"][node_idx] = node_obj

            zone_obj["nodes"][first_node_idx]["next"].append(
                {"x": node_pos_x, "y": node_pos_y}
            )

            node_pos_y += 1

        self.add_zone_obj_last_node(zone_obj, node_pos_x + 1)
        zone_dict[str(zone_idx)] = zone_obj

        return zone_dict

    def procedural_seed(self):
        if self.player_data.is_opening:
            return self.player_data.extra_save.save_obj.get(RUN_PROGRESS, {}).get("map_seed")

    def active_theme_route(self):
        if self.procedural_seed() is not None:
            progress = self.player_data.extra_save.save_obj[RUN_PROGRESS]
            if THEME_ROUTE in progress:
                return self.theme_route

    def next_zone(self, zone_index):
        """On leaving a zone of a procedural map for good: the index and the floor of the zone behind it."""
        return zone_index + 1, zone_index + 2 - self.get_zone_idx(0)

    def add_procedural_floor(self, floor, seed, index=None):
        if index is None:
            index = self.get_zone_idx(floor - 1)
        current = self.player_data["rlv2"]["current"]
        types = {
            name: self.get_node_type_int(self.theme_id, kind)
            for name, kind in (
                ("shop", self.NodeType.SHOP), ("battle", self.NodeType.BATTLE),
                ("elite", self.NodeType.ELITE_BATTLE), ("boss", self.NodeType.BOSS_BATTLE),
            )
        }
        progress = self.player_data.extra_save.save_obj[RUN_PROGRESS]
        finale = self.floor_finale(current, progress)
        floor_route = theme_floor_route(current, progress, floor, finale)
        zone = self.build_floor(index, floor, seed, types, finale=finale, route=floor_route)
        if floor_route and "zoneId" in floor_route:
            zone["id"] = floor_route["zoneId"]
        if route := self.active_theme_route():
            route.shape_floor(zone, floor, self.get_node_idx, types["boss"], progress[THEME_ROUTE])
        if current["game"]["mode"] == "CHALLENGE":
            types["empty"] = GRID_EMPTY
            preset = challenge_variant(current["game"])
            self.apply_investigation_floor(zone, floor, seed, types, preset)
        zone = self.prepare_procedural_floor(zone, floor, types)
        self.lay_last_floor(zone, floor, types)
        # The texts of 深入调查 name their leaders.
        if current["game"]["mode"] != "CHALLENGE":
            draw_middle_forms(self.theme_id, zone, Random(f"{seed}:middle-form:{floor}"))
        self.place_floor_nodes(zone, floor)
        if variations := self.floor_variations(current, floor):
            zone["variation"] = variations
            record_roguelike_fact(self.player_data, "floor_variation", floor=floor)
        if delta := route_cost_delta(current["game"], self.theme_id):
            current["map"]["verticalCostDelta"] = delta
        current["map"]["zones"][str(index)] = zone
        self.floor_built(current, zone, index, floor, seed)

    def floor_variations(self, current, floor):
        """When a floor is built: the ids for the `variation` of its zone."""
        return ()

    def floor_built(self, current, zone, index, floor, seed):
        """After a procedural floor is on the map, as the zone of that index."""

    def draws_kinds(self, floor):
        """Whether a new floor has drawn kinds; else it is a short one."""
        return False

    def hosted_kinds(self, floor):
        """Before a floor with drawn cells is built: the `hosted` of build_map_floor."""
        return {}

    def column_weights(self, floor):
        """When a floor of drawn kinds is built: the weights of the kinds of each of its random columns."""
        return column_weights(floor)

    def build_floor(self, index, floor, seed, types, *, finale, route):
        return build_map_floor(
            self.theme_id, index, floor, seed, self.get_node_idx, types, finale=finale, route=route,
            hosted=self.hosted_kinds(floor) if self.draws_kinds(floor) else None, random_weights=self.column_weights,
        )

    def apply_investigation_floor(self, zone, floor, seed, types, preset):
        """Before procedural floor preparation, let an investigation reshape the generated zone in place."""

    def prepare_procedural_floor(self, zone, floor, types):
        return zone

    def lay_last_floor(self, zone, floor, types):
        """When a floor has its zone and its end: give a last floor the columns of `floor.last`."""

    def place_floor_nodes(self, zone, floor):
        pass

    def rlv2_finishEvent(self):
        current = self.player_data["rlv2"]["current"]
        if self.player_data.is_opening and len(current["map"]["zones"]):
            return False
        if (
            self.player_data.is_opening and current["game"]["mode"] == MONTH_TEAM
            and not self.finish_month_team_setup(current)
        ):
            return False
        if self.player_data.is_opening and current["game"]["mode"] == "CHALLENGE":
            pending = current["player"]["pending"]
            if len(pending) and pending[0]["type"] in ("GAME_INIT_RELIC", "GAME_INIT_RECRUIT_SET"):
                self.response.update(result=1, error="Finish the investigation setup first")
                return False
        if seed := self.procedural_seed():
            relics = listed_relics(roguelike_theme(self.theme_id), current["inventory"])
            course.record_start(self.player_data.extra_save.save_obj[RUN_PROGRESS], relics)
            self.enter_map(current, self.player_data.extra_save.save_obj[RUN_PROGRESS])
            self.add_procedural_floor(1, seed)
        else:
            current["map"]["zones"] = self.create_simple_map()

        current["player"]["state"] = "WAIT_MOVE"
        current["player"]["pending"] = []
        current["player"]["cursor"]["zone"] = self.get_zone_idx(0)
        if self.player_data.is_opening:
            record_roguelike_fact(self.player_data, "floor_enter", floor=1)
        return True

    def enter_map(self, current, progress):
        """Before the first floor of a procedural map is built."""

    def floor_finale(self, current, progress):
        """Before a procedural floor is built, choose a finale stage if the run has one."""
        return None

    def finish_month_team_setup(self, current):
        if len(current["map"]["zones"]):
            return False
        pending = current["player"]["pending"].copy()
        if not pending or pending[0]["type"] == "GAME_INIT_RECRUIT":
            return True
        head = pending[0]
        if head["type"] == "GAME_INIT_TEAM":
            install_month_team_chars(
                current, player_data_template["troop"]["chars"],
                head["content"]["initTeam"]["chars"], self.degrade_char_obj_if_necessary,
            )
        elif head["type"] == "GAME_INIT_MODE_RELIC":
            for item_id in head["content"]["initModeRelic"]["items"]:
                self.add_run_relic(item_id)
        else:
            return False
        current["player"]["pending"] = pending[1:]
        return False

    def add_shop_relics(self, current, theme, relics):
        """Before the relic shelf of a shop is drawn: offers only play adds, as (item id, rarity)."""

    def shop_relic_slots(self):
        """When the relic shelf of a shop is drawn: its places beside the tickets, before those which others take."""
        floor = self.logical_floor(self.player_data["rlv2"]["current"]["player"]["cursor"]["zone"])
        return floor_value(economy("shop.relic_slots"), floor)

    def shelf_rarity(self, current):
        """When the relic shelf of a shop is drawn: the weights of the rarities."""
        return economy("shop.relic_rarity")

    def shop_theme_slots(self, current):
        """When the relic shelf of a shop is drawn: how many of its places the goods of the season take."""
        return economy("shop.theme_slots")

    def shelf_tools(self, current, theme, progress, floor):
        """The 支援道具 of a merchant on the ordinary map, drawn at the first visit and kept for the node."""
        game, cursor = current["game"], current["player"]["cursor"]
        if (
            not ordinary_map(game) or game["mode"] == "EASY" or cursor["position"] is None
            or self.node_type_name(self.get_current_node()) != "SHOP"
        ):
            return []
        key = f"{cursor['zone']}:{self.get_current_node()['index']}"
        shelves = progress.setdefault(ACTIVE_TOOL_SHELVES, {})
        if key not in shelves:
            trap = current["inventory"]["trap"]
            held = trap["id"] if trap is not None and "id" in trap else None
            rng = Random(f"{self.procedural_seed()}:shelf-tools:{key}")
            tools = [item_id for item_id, item in theme["items"] if item["type"] == "ACTIVE_TOOL" and item_id != held]
            shelves[key] = rng.sample(tools, active_tool_count(floor, rng.random))
        return list(shelves[key])

    def settle_shop_shelf(self, current, theme, relics, shelf):
        """After the relic shelf is drawn from `relics`: the shelf to sell."""
        return shelf

    def add_shop_offers(self, current, offers):
        """After the relics: append (item id, price) offers; return the positions of those already bought."""
        return ()

    def add_shop_goods(self, current, theme, goods):
        """After the offers became goods, before discounts: append further goods."""

    def shop_relic_pool(self, current, floor):
        """The relics which a shelf of that floor can offer, as (item id, rarity)."""
        theme = roguelike_theme(self.theme_id)
        relics = available_run_relics(
            theme, current["inventory"], troop=current["troop"],
            grade=current["game"]["modeGrade"],
            first_floor_shop=floor == 1,
            run_progress=self.player_data.extra_save.save_obj.get(RUN_PROGRESS, {}),
        )
        return [row for row in relics if not gold_relic(theme, row[0])]

    def get_good_lst(self):
        if self.player_data.is_opening:
            current = self.player_data["rlv2"]["current"]
            theme = roguelike_theme(self.theme_id)
            progress = self.player_data.extra_save.save_obj.get(RUN_PROGRESS, {})
            floor = self.logical_floor(current["player"]["cursor"]["zone"])
            relics = self.shop_relic_pool(current, floor)
            characters = const_json_loader[CHARACTER_TABLE]
            recruited = {char["charId"] for _, char in current["troop"]["chars"]}
            available_professions = {
                characters[char["charId"]]["profession"].lower()
                for _, char in self.player_data["troop"]["chars"] if char["charId"] not in recruited
            }
            # A renewed shelf drops what was bought at this node, so its tickets are drawn without them.
            bought = self.shop_bought_items(current) if current["player"]["cursor"]["position"] is not None else ()
            classes = floor_value(economy("shop.ticket_classes"), floor)
            tickets = [
                ticket for profession in sorted(available_professions.intersection(classes) or available_professions)
                if (ticket := shelf_ticket(theme, f"{self.theme_id}_recruit_ticket_{profession}"))[0] not in bought
            ]
            ticket_slots = floor_value(economy("shop.ticket_slots"), floor)
            offers = sample(tickets, min(ticket_slots, len(tickets)))
            template = player_data_template["troop"]["chars"]
            temporary_available = any(
                characters[char_id]["rarity"] == "TIER_6" and char_id not in recruited
                and is_obtainable(char_id) and str(get_char_num_id(char_id)) in template
                for _, char_id in char_id_lst
            )
            squad_ticket = squad_shop_ticket(
                theme, current["inventory"], len(offers), available_professions,
                [*bought, *(item_id for index, (item_id, _) in enumerate(offers) if index != 1)],
                temporary_available=temporary_available,
            )
            if squad_ticket is not None:
                # On a shelf with a single ticket the one of the squad takes the place of a relic.
                offers[1:2] = [shelf_ticket(theme, squad_ticket)]
            changes = ticket_changes(theme, current["inventory"], "shop")
            offers = [(changes.get(item_id, item_id), price) for item_id, price in offers]
            outer = self.player_data["rlv2"]["outer"][self.theme_id]
            challenge = current["game"]["mode"] == "CHALLENGE"  # without the bank and what it opened
            banked = "bank" in outer and not challenge
            extra = extra_shop_goods(self.player_data, theme, outer["bank"]) if banked else 0
            tools = [item_id for item_id in self.shelf_tools(current, theme, progress, floor) if item_id not in bought]
            slots = self.shop_relic_slots() + extra + ticket_slots - len(offers)
            slots -= len(tools) + self.shop_theme_slots(current)
            self.add_shop_relics(current, theme, relics)
            shelf = draw_relics(run_random, relics, slots, self.shelf_rarity(current))
            shelf = self.settle_shop_shelf(current, theme, relics, shelf)
            special_prices, relic_price = economy("shop.special_prices"), economy("shop.relic_price")
            offers += [
                (item_id, special_prices.get(item_id, relic_price[rarity])) for item_id, rarity in shelf
            ]
            sold = self.add_shop_offers(current, offers)
            offers += [(item_id, economy("shop.tool_price")) for item_id in tools]
            goods = [
                {
                    "index": str(index), "itemId": item_id, "count": 1,
                    "priceId": theme["gameConst"]["goldItemId"], "priceCount": price,
                    "origCost": price, "displayPriceChg": false, "_retainDiscount": 1,
                }
                for index, (item_id, price) in enumerate(offers)
            ]
            for position in sold:
                goods[position].update(count=0, _sold=true)
            self.add_shop_goods(current, theme, goods)
            discount_goods(theme, current["inventory"], goods)
            return goods
        good_lst = []
        good_idx = 0

        roguelike_topic_table = const_json_loader[ROGUELIKE_TOPIC_TABLE]

        gold_id = roguelike_topic_table["details"][self.theme_id]["gameConst"][
            "goldItemId"
        ]

        for i, profession in profession_lst:
            profession = profession.lower()

            item_id_lst = [
                f"{self.theme_id}_recruit_ticket_{profession}",
                f"{self.theme_id}_recruit_ticket_{profession}_sp",
            ]

            for item_id in item_id_lst:
                good_lst.append(
                    {
                        "index": str(good_idx),
                        "itemId": item_id,
                        "count": 1,
                        "priceId": gold_id,
                        "priceCount": 0,
                        "origCost": 0,
                        "displayPriceChg": false,
                        "_retainDiscount": 1,
                    }
                )

                good_idx += 1

        for item_id, item_obj in roguelike_topic_table["details"][self.theme_id][
            "items"
        ]:
            item_type = item_obj["type"]
            if item_type != "RELIC" and item_type != "ACTIVE_TOOL":
                continue

            good_lst.append(
                {
                    "index": str(good_idx),
                    "itemId": item_id,
                    "count": 1,
                    "priceId": gold_id,
                    "priceCount": 0,
                    "origCost": 0,
                    "displayPriceChg": false,
                    "_retainDiscount": 1,
                }
            )

            good_idx += 1

        return good_lst

    def get_current_node(self):
        cursor_obj = self.player_data["rlv2"]["current"]["player"]["cursor"]

        node_pos_x = cursor_obj["position"]["x"]
        node_pos_y = cursor_obj["position"]["y"]

        node_idx = self.get_node_idx(node_pos_x, node_pos_y)

        zone_idx = cursor_obj["zone"]

        return self.player_data["rlv2"]["current"]["map"]["zones"][str(zone_idx)][
            "nodes"
        ][node_idx]

    def record_node_fact(self, kind, **values):
        cursor = self.player_data["rlv2"]["current"]["player"]["cursor"]
        position = cursor["position"]
        node_id = self.get_node_idx(position["x"], position["y"]) if position is not None else "0"
        record_roguelike_fact(
            self.player_data, kind, floor=self.logical_floor(cursor["zone"]),
            zoneIndex=cursor["zone"], nodeId=node_id, **values,
        )

    def logical_floor(self, zone_index):
        return zone_index - self.get_zone_idx(0) + 1

    def route_node_name(self, node):
        """While a side route is active: the name of a node type only the route has, else None."""
        return "STORY" if node["type"] == STORY else None

    def node_type_name(self, node):
        if node["type"] == GRID_EMPTY:
            return "EMPTY"
        if node["type"] == INCIDENT:
            return "INCIDENT"
        if node["type"] == REST:
            return "REST"
        if node["type"] == SACRIFICE:
            return "SACRIFICE"
        if self.active_theme_route() is not None and (name := self.route_node_name(node)):
            return name
        for kind, name in (
            (self.NodeType.BATTLE, "BATTLE_NORMAL"),
            (self.NodeType.ELITE_BATTLE, "BATTLE_ELITE"),
            (self.NodeType.BOSS_BATTLE, "BATTLE_BOSS"),
            (self.NodeType.DUEL, "DUEL"),
            (self.NodeType.SHOP, "SHOP"),
        ):
            if node["type"] == self.get_node_type_int(self.theme_id, kind):
                return name
        return "UNKNOWN"

    def movement_error(self):
        self.response.update(result=1, error="Integrated Strategies node is not reachable")
        return False

    def movement_response(self, *, deleted=None):
        if self.replay_delta is not None or self.response.get("result") == 1:
            # An explicit response bypasses the decorator's save.
            return JSONResponse({
                **self.response,
                "playerDataDelta": {"modified": self.replay_delta or {}, "deleted": deleted or {}},
            })
        return self.response

    def replay_player_pending(self, player, position):
        self.replay_delta = {"rlv2": {"current": {"player": {
            "cursor": {"zone": player["cursor"]["zone"], "position": position},
            "state": player["state"],
            "pending": player["pending"].copy(),
        }}}}

    def replay_entry_grants(self, current):
        """Add what entering a node granted, so a replayed first response still delivers it."""
        delta = self.replay_delta["rlv2"]["current"]
        delta["player"]["property"] = copy_mission_state(current["player"]["property"])
        delta["inventory"] = copy_mission_state(current["inventory"])
        delta["module"] = copy_mission_state(current["module"])

    def node_stage(self, node):
        return node["stage"] if "stage" in node else None

    def node_requires_battle(self, node):
        return self.node_stage(node) is not None

    def move_line(self, current, position):
        """The line a move travels, or None; entering a floor at its first column travels none."""
        cursor = current["player"]["cursor"]
        source = cursor["position"]
        if source is None and position["x"] == 0:
            return None
        nodes = current["map"]["zones"][str(cursor["zone"])]["nodes"]
        return move_edge(nodes, self.get_node_idx, source.copy() if source is not None else {"x": 0, "y": 0}, position)

    def can_move(self, position, stage_id=None):
        if self.procedural_seed() is None:
            return True
        current = self.player_data["rlv2"]["current"]
        player = current["player"]
        cursor = player["cursor"]
        if player["state"] != "WAIT_MOVE" or position is None:
            return self.movement_error()
        zones = current["map"]["zones"]
        zone_id = str(cursor["zone"])
        if zone_id not in zones:
            return self.movement_error()
        nodes = zones[zone_id]["nodes"]
        target = self.get_node_idx(position["x"], position["y"])
        if target not in nodes:
            return self.movement_error()
        node = nodes[target]
        if stage_id is not None and (not self.node_requires_battle(node) or self.node_stage(node) != stage_id):
            return self.movement_error()
        source = cursor["position"].copy() if cursor["position"] is not None else {"x": 0, "y": 0}
        if self.player_data.extra_save.save_obj[RUN_PROGRESS].get("awaiting_battle"):
            return position == source or self.movement_error()
        if position == source:
            return cursor["position"] is None or self.movement_error()
        if self.grid_path:
            return True
        edge = self.move_line(current, position)
        if edge is None:
            # A floor may be entered at any cell of its first column.
            return (cursor["position"] is None and position["x"] == 0) or self.movement_error()
        if any(
            step["zone"] == cursor["zone"] and step["position"] == {"x": position["x"], "y": position["y"]}
            for step in player["trace"].copy()
        ):
            return self.movement_error()
        if edge.get("key") and not self.can_pay_route(current):
            return self.movement_error()
        return True

    def can_pay_route(self, current):
        """Whether the player holds what crossing a key edge costs; a theme with its own payment overrides it."""
        item_id, need = route_toll(self.theme_id, current)
        return need <= 0 or route_item_count(self.theme_id, current, item_id) >= need

    def pay_route(self, current):
        item_id, need = route_toll(self.theme_id, current)
        if need > 0:
            spend_route_item(self.theme_id, current, item_id, need)

    def entered_node_type(self):
        return self.node_type_name(self.get_current_node())

    def node_reward_condition_values(self, module):
        """After unconditional node rewards: resource id to the value of each supported condition."""
        return {}

    def pay_relic_node_rewards(self, theme, current, node_type):
        """On entering a node in an opening run: what held relics pay for it."""
        zone = current["player"]["cursor"]["zone"]
        place = f"{self.procedural_seed()}:node-into:{zone}:{self.get_current_node()['index']}"
        if paid := list(node_rewards(theme, current, node_type, place, self.node_reward_condition_values)):
            self.pay_relic_items(current, paid)

    def take_node_item(self, current, kind, item_id, count):
        """For each item an investigation pays on entering a node; kind is the item's type."""
        apply_run_resource(current["player"]["property"], kind, count)

    def path_walked(self, current):
        """While a move on a procedural map is made, before the cursor takes the new position."""

    def move_cursor(self, position):
        current = self.player_data["rlv2"]["current"]
        player = current["player"]
        cursor = player["cursor"]
        source = cursor["position"]
        moved = source is None or source.copy() != position
        if self.procedural_seed() is not None:
            if not moved:
                return False
            if not self.grid_path:
                edge = self.move_line(current, position)
                if edge is not None and edge.get("key"):
                    self.pay_route(current)
                    item_id, count = route_toll(self.theme_id, current)
                    record_roguelike_fact(
                        self.player_data, "item_cost", itemId=item_id, count=count, source="route",
                    )
            trace = player["trace"].copy()
            trace.append({"zone": cursor["zone"], "position": position})
            player["trace"] = trace
            self.path_walked(current)
        cursor["position"] = position
        if self.player_data.is_opening and moved:
            node_type = self.entered_node_type()
            self.record_node_fact("node_enter", nodeType=node_type)
            theme = roguelike_theme(self.theme_id)
            self.pay_relic_node_rewards(theme, current, node_type)
            if current["game"]["mode"] == "CHALLENGE":
                for item_id, count in self.investigation_node_rewards(theme, current, node_type):
                    resource = theme["items"][item_id]["type"]
                    self.take_node_item(current, resource, item_id, count)
                    record_roguelike_fact(
                        self.player_data, "item_gain", itemId=item_id, count=count, source="scene",
                    )
        return True

    def investigation_node_rewards(self, theme, current, node_type):
        """After relic rewards on entering an investigation node, give its extra item and count pairs."""
        return ()

    def move_to_shop(self):
        good_lst = self.get_good_lst()
        bank = (
            roguelike_shop_bank(self.player_data, self.theme_id)
            if self.player_data.is_opening else
            {"open": true, "canPut": true, "canWithdraw": true, "withdraw": 0, "cost": 1}
        )

        self.player_data["rlv2"]["current"]["player"]["state"] = "PENDING"
        self.player_data["rlv2"]["current"]["player"]["pending"] = [
            {
                "index": "e_3",
                "type": "SHOP",
                "content": {
                    "shop": {
                        "bank": bank,
                        "id": "zone_1_shop",
                        "goods": good_lst,
                        "_done": false,
                    }
                },
            }
        ]
        if self.player_data.is_opening:
            self.mark_refreshable_shop(self.player_data["rlv2"]["current"])

    def get_theme_num_id(self):
        return int(self.theme_id.rpartition("_")[-1])

    def move_to_duel(self):
        theme_num_id = self.get_theme_num_id()

        self.player_data["rlv2"]["current"]["player"]["state"] = "PENDING"
        self.player_data["rlv2"]["current"]["player"]["pending"] = [
            {
                "index": "e_7",
                "type": "SCENE",
                "content": {
                    "scene": {
                        "id": f"scene_ro{theme_num_id}_sala1_enter",
                        "choices": {
                            f"choice_ro{theme_num_id}_sala1_1": 1,
                        },
                        "choiceAdditional": {
                            f"choice_ro{theme_num_id}_sala1_1": {
                                "rewards": [],
                                "costs": [],
                            },
                        },
                    }
                },
            }
        ]

    def open_route_node(self, node_type_int):
        """On entering a node which is no shop and no scene; True when a node of the side route opened itself."""
        return False

    def rlv2_moveTo(self):
        cursor_pos = self.request_json["to"]
        if self.player_data.is_opening:
            current = self.player_data["rlv2"]["current"]
            player = current["player"]
            position = player["cursor"]["position"]
            if position is not None and position.copy() == cursor_pos and any(
                event["type"] in (
                    "SCENE", "SHOP", "BATTLE_SHOP", "ALCHEMY", "ALCHEMY_REWARD", "SACRIFICE", "EXPEDITION",
                )
                for event in player["pending"].copy()
            ):
                self.replay_player_pending(player, cursor_pos)
                self.replay_entry_grants(current)
                return
        if not self.can_move(cursor_pos):
            return
        if not self.move_cursor(cursor_pos):
            self.replay_delta = {}
            return

        node = self.get_current_node()
        node_type_int = node["type"]
        if node_type_int == self.get_node_type_int(self.theme_id, self.NodeType.SHOP):
            self.move_to_shop()
        elif (
            "realContent" in node and "scene" in node["realContent"]
            and (
                self.hosted_content(node["realContent"]["scene"]) is not None
                or self.is_story_scene(node["realContent"]["scene"])
            )
        ):
            self.show_story_scene(node["realContent"]["scene"])
        elif self.open_route_node(node_type_int):
            return
        elif node_type_int == self.get_node_type_int(self.theme_id, self.NodeType.DUEL):
            self.move_to_duel()
        elif self.procedural_seed() is not None:
            if self.node_requires_battle(node):
                self.player_data.extra_save.save_obj[RUN_PROGRESS]["awaiting_battle"] = True
            elif node_type_int == GRID_EMPTY:
                self.leave_node()

    def rlv2_selectChoice(self):
        current = self.player_data["rlv2"]["current"]
        if self.player_data.is_opening:
            pending = roguelike_pending(current, "SCENE")
            if pending is not None:
                scene = pending["content"]["scene"]
                if (content := self.hosted_content(scene["id"])) is not None:
                    self.select_hosted_scene(content, scene["id"])
                    return
                if self.is_story_scene(scene["id"]):
                    self.select_story_scene(scene["id"])
                    return
            elif self.procedural_seed() is not None:
                return

        self.player_data["rlv2"]["current"]["player"]["pending"] = [
            {
                "index": "e_8",
                "type": "BATTLE",
                "content": {
                    "battle": {
                        "state": 0,
                    },
                },
            }
        ]

    def owns_extra_story_scene(self, current, scene_id):
        """Before generic scene ownership, whether a theme-specific story scene is active."""
        return False

    def is_story_scene(self, scene_id):
        route = self.active_theme_route()
        if self.player_data.is_opening:
            current = self.player_data["rlv2"]["current"]
            # A run with a side route plays the ordinary scenes.
            if route is None and investigation_scene_choices(current["game"], scene_id) is not None:
                return True
            if self.owns_extra_story_scene(current, scene_id):
                return True
        if route:
            return scene_id in route.SCENES
        return self.player_data.is_opening and is_configured_scene(self.theme_id, scene_id)

    def story_scene(self, scene_id):
        current = self.player_data["rlv2"]["current"]
        theme = roguelike_theme(self.theme_id)
        if route := self.active_theme_route():
            return route.scene(current, scene_id)
        counts = investigation_scene_choices(current["game"], scene_id)
        if counts is not None:
            return investigation_scene(theme, scene_id, counts)
        population = current["player"]["property"]["population"]
        module = current["module"]
        lamp = module["san"]["sanity"] if "san" in module else 0
        special = self.extra_story_scene(current, scene_id, lamp)
        if special is not None:
            return special
        pending = build_story_scene(theme, scene_id, population["max"] - population["cost"], lamp)
        self.extend_story_scene(current, scene_id, lamp, pending)
        return pending

    def extra_story_scene(self, current, scene_id, lamp):
        """After dedicated route lookup, return a theme-specific story scene if it has one."""
        return None

    def extend_story_scene(self, current, scene_id, lamp, pending):
        """After building a normal story scene, add this theme's extra choices in wire order."""

    def hosted_content(self, scene_id):
        return None

    def show_story_scene(self, scene_id):
        current = self.player_data["rlv2"]["current"]
        content = self.hosted_content(scene_id)
        current["player"]["state"] = "PENDING"
        current["player"]["pending"] = [client_reward_preview(
            self.story_scene(scene_id) if content is None else self.hosted_scene(content, scene_id)
        )]

    def pay_story_cost(self, current, prop, cost):
        """For each cost of the chosen option of a story scene."""
        if cost["type"] == "SAN_POINT":
            self.adjust_run_lamp(current, -cost["count"])
        else:
            apply_run_resource(prop, cost["type"], -cost["count"])

    def grant_story_reward(self, current, prop, reward):
        """For each reward of the chosen option of a story scene; what is written into `reward` is answered."""
        if reward["type"] == "RELIC":
            self.add_run_relic(reward["id"])
            self.story_relic_received(current, reward["id"])
        elif reward["type"] == "SAN_POINT":
            reward["count"] = self.adjust_run_lamp(current, reward["count"])
        elif reward["type"] == "UPGRADE_TICKET":
            self.add_run_tickets([reward["id"]] * reward["count"], "scene")
        else:
            apply_run_resource(prop, reward["type"], reward["count"], hp_cap=self.life_capped)

    def adjust_run_lamp(self, current, amount):
        """When a scene pays or charges lamp value, return the actual change."""
        return 0

    def story_relic_received(self, current, item_id):
        """After granting each story relic, apply its theme's additional effects."""

    def story_choice_phase(self, choice_id):
        """Before a choice is validated, return its theme-specific route phase if any."""
        return None

    def apply_story_choice_phase(self, player, phase):
        """After applying the story choice rewards, record its route phase."""

    def select_story_scene(self, scene_id):
        choice_id = self.request_json.get("choice")
        current = self.player_data["rlv2"]["current"]
        scene = self.story_scene(scene_id)["content"]["scene"]
        route_phase = self.story_choice_phase(choice_id)
        allowed = scene["choices"].get(choice_id)
        if allowed and route_phase:
            pending_choices = roguelike_pending(current, "SCENE")["content"]["scene"]["choices"]
            allowed = choice_id in pending_choices and pending_choices[choice_id]
        if not allowed:
            self.response.update(result=1, error="Unavailable Integrated Strategies choice")
            return

        player = current["player"]
        # Read even when nothing changes it: the reply delta lists every part that was read.
        prop = player["property"]
        theme = roguelike_theme(self.theme_id)
        choice = theme["choices"][choice_id]
        additional = scene["choiceAdditional"][choice_id]
        route = self.active_theme_route()
        for item in additional["costs"]:
            self.pay_story_cost(current, prop, item)
        for item in additional["rewards"]:
            self.grant_story_reward(current, prop, item)
            record_roguelike_fact(
                self.player_data, "item_gain", itemId=item["id"], count=item["count"], source="scene",
            )
        if route_phase:
            self.apply_story_choice_phase(player, route_phase)
        if (
            not self.apply_scene_ending_choice(player, choice_id)
            and route is not None
            and choice_id == route.ALT_CHOICE
        ):
            story = self.get_current_node()
            pos = story["next"][0]
            zone = current["map"]["zones"][str(player["cursor"]["zone"])]
            zone["nodes"][self.get_node_idx(pos["x"], pos["y"])]["stage"] = route.ALTERNATE_STAGE
            player["toEnding"] = route.ALTERNATE_ENDING
            player["chgEnding"] = true
        self.record_node_fact("choice_resolve", sceneId=scene_id, choiceId=choice_id)
        self.response["items"] = additional["rewards"]
        if choice["nextSceneId"] is not None:
            self.show_story_scene(choice["nextSceneId"])
            return

        self.finish_story_scene()

    def apply_scene_ending_choice(self, player, choice_id):
        """After a story choice's rewards, return whether it set the run ending."""
        return False

    def finish_story_scene(self):
        player = self.player_data["rlv2"]["current"]["player"]
        player["state"] = "WAIT_MOVE"
        player["pending"] = []
        record_roguelike_visit(self.player_data)
        self.leave_node()

    def wish_dice_sides(self, current):
        """The number of faces to roll when a hosted wish asks for a die."""
        return 6

    def hosted_dice(self):
        return False

    def rlv2_diceChoice(self):
        current = self.player_data["rlv2"]["current"]
        pending = roguelike_pending(current, "DICE")
        if pending is None or self.hosted_dice():
            return
        self.resolve_story_dice(current, pending)

    def resolve_story_dice(self, current, pending):
        """For a pending dice choice that a hosted node did not handle."""

    def rlv2_useTotem(self):
        return self.unavailable_theme_action()

    def rlv2_confirmPredict(self):
        return self.unavailable_theme_action()

    def unavailable_theme_action(self):
        self.response.update(result=1, error="Unavailable Integrated Strategies theme action")

    def rlv2_shopBattleStart(self):
        return self.unavailable_theme_action()

    def rlv2_alchemy(self):
        return self.unavailable_theme_action()

    def rlv2_alchemyReward(self):
        return self.unavailable_theme_action()

    def rlv2_sacrificeChoice(self):
        """Refuse sacrifice selection in runs without a sacrifice route."""
        return {"result": 1, "error": "Unavailable Integrated Strategies sacrifice"}

    def expedition_choice(self):
        """Dispatch an expedition choice to the run's route unless a hosted node handles it first."""
        return self.rlv2_expeditionChoice()

    def rlv2_expeditionChoice(self):
        """Refuse expedition selection in runs without a legacy expedition route."""
        return {"result": 1, "error": "Unavailable Integrated Strategies expedition"}

    def confirm_expedition_return(self):
        """Dispatch a return confirmation unless a hosted node handles it first."""
        return self.rlv2_confirmExpeditonReturn()

    def rlv2_confirmExpeditonReturn(self):
        """Refuse return confirmation in runs without a legacy expedition route."""
        return {"result": 1, "error": "Unavailable Integrated Strategies expedition"}

    def rlv2_stashRecruitTicket(self):
        """Refuse to stash a ticket in runs without recruit stashes."""
        self.response.update(result=1, error="Unavailable Integrated Strategies recruit stash")

    def rlv2_useStashedTicket(self):
        """Refuse to use a stashed ticket in runs without recruit stashes."""
        self.response.update(result=1, error="Unavailable Integrated Strategies recruit stash")

    def floor_entered(self, current):
        """After leaving a node built the next procedural floor and moved the run there."""

    def record_node_complete(self):
        """First when a node of an opening run is left: the record of it as finished."""
        node = self.get_current_node()
        if node["type"] != GRID_EMPTY and not self.node_requires_battle(node):
            self.record_node_fact("node_complete")

    def node_left(self, current, node):
        """When a node of a procedural map is left, before a further floor is built."""

    def reenter_floor(self, current):
        """Return true after replaying a floor instead of recording its exit and advancing."""
        return False

    def leave_node(self, *, advance_floor=False):
        if self.player_data.is_opening:
            self.record_node_complete()
        if seed := self.procedural_seed():
            current = self.player_data["rlv2"]["current"]
            cursor = current["player"]["cursor"]
            node = self.get_current_node()
            self.node_left(current, node)
            if advance_floor or "zone_end" in node:
                if self.reenter_floor(current):
                    return
                zone_id = current["map"]["zones"][str(cursor["zone"])]["id"]
                zone_index, floor = self.next_zone(cursor["zone"])
                self.add_procedural_floor(floor, seed, zone_index)
                cursor["zone"] = zone_index
                cursor["position"] = null
                self.drop_windows(current)
                record_roguelike_fact(
                    self.player_data, "zone_exit", zoneId=zone_id, **course.zone_values(self.theme_id, current),
                )
                record_roguelike_fact(self.player_data, "floor_enter", floor=floor)
                relic_unlock.floor_left(self.player_data, self.theme_id, current, floor - 1)
                self.floor_entered(current)
            return

        zone_idx = self.player_data["rlv2"]["current"]["player"]["cursor"]["zone"]
        cursor_pos = self.player_data["rlv2"]["current"]["player"]["cursor"][
            "position"
        ].copy()

        node_pos_x, node_pos_y = cursor_pos["x"], cursor_pos["y"]
        node_idx = self.get_node_idx(node_pos_x, node_pos_y)

        zone = self.player_data["rlv2"]["current"]["map"]["zones"][str(zone_idx)]
        if "zone_end" in zone["nodes"][node_idx]:
            zone_idx += 1
            if str(zone_idx) not in self.player_data["rlv2"]["current"]["map"]["zones"]:
                zone_idx = self.get_zone_idx(0)
            self.player_data["rlv2"]["current"]["player"]["cursor"]["zone"] = zone_idx
            self.player_data["rlv2"]["current"]["player"]["cursor"]["position"] = null
            if self.player_data.is_opening:
                record_roguelike_fact(self.player_data, "zone_exit", zoneId=zone["id"])
                record_roguelike_fact(
                    self.player_data, "floor_enter", floor=zone_idx - self.get_zone_idx(0) + 1,
                )
        else:
            self.player_data["rlv2"]["current"]["player"]["cursor"]["position"] = {
                "x": 0,
                "y": 0,
            }

    def get_next_relic_id(self):
        """No number twice in a run: the client keeps the picture and the counter of a relic by it."""
        relics = self.player_data["rlv2"]["current"]["inventory"]["relic"]
        progress = self.player_data.extra_save.save_obj.setdefault(RUN_PROGRESS, {})
        number = progress.get("nextRelic", 0)
        while f"r_{number}" in relics:
            number += 1
        progress["nextRelic"] = number + 1
        return f"r_{number}"

    def get_next_ticket_id(self):
        ticket_idx = 1
        while True:
            ticket_id = f"t_{ticket_idx}"
            if (
                ticket_id
                not in self.player_data["rlv2"]["current"]["inventory"]["recruit"]
            ):
                break
            ticket_idx += 1
        return ticket_id

    def add_run_relic(self, item_id):
        current = self.player_data["rlv2"]["current"]
        slot = self.get_next_relic_id() if self.player_data.is_opening else "r_0"
        current["inventory"]["relic"][slot] = {
            "index": slot, "id": item_id, "count": 1,
            "ts": int(faketime()) if self.player_data.is_opening else 1700000000,
        }
        if self.player_data.is_opening:
            theme = roguelike_theme(self.theme_id)
            sync_relic_layers(theme, current)
            granted_relics = apply_immediate_relic(theme, current["player"]["property"], item_id)
            for relic_id in granted_relics:
                self.add_run_relic(relic_id)
            self.add_run_tickets(immediate_reward_tickets(theme, item_id), "relic")
            refresh_recruit_quotes(self.player_data)
        return slot

    def add_run_tickets(self, ticket_ids, source):
        for ticket_id in ticket_ids:
            self.add_run_ticket(ticket_id, source)

    def add_run_ticket(self, item_id, source):
        ticket = self.get_next_ticket_id()
        self.player_data["rlv2"]["current"]["inventory"]["recruit"][ticket] = {
            "index": ticket, "id": item_id, "state": 0, "list": [],
            "result": null, "ts": int(faketime()), "from": source,
            "mustExtra": 0, "needAssist": false,
        }
        return ticket

    def rlv2_activeRecruitTicket(self):
        ticket_id = str(self.request_json["id"])
        current = self.player_data["rlv2"]["current"]
        player = current["player"]
        pending = player["pending"].copy()
        tickets = current["inventory"]["recruit"]
        on_map = not pending and player["state"] == "WAIT_MOVE"
        if (
            not on_map and (not pending or pending[0]["type"] not in TICKET_PENDINGS)
            or ticket_id not in tickets or tickets[ticket_id]["state"] != 0
        ):
            return
        if on_map:
            player["state"] = "PENDING"
        player["pending"] = [self.open_run_ticket(ticket_id), *pending]

    def open_run_ticket(self, ticket_id):
        current = self.player_data["rlv2"]["current"]
        ticket = current["inventory"]["recruit"][ticket_id]
        options = self.get_ticket_char_obj_lst(ticket["id"], ticket_id=ticket_id)
        ticket["list"] = quote_recruits(
            roguelike_theme(self.theme_id), current, options, ticket["id"],
            initial=initial_recruit(current, ticket),
        )
        ticket["state"] = 1
        self.offer_initial_support(current, ticket)
        return {
            "index": f"recruit_{ticket_id}", "type": "RECRUIT",
            "content": {"recruit": {"ticket": ticket_id}},
        }

    def recruit_slots(self):
        return {slot for slot, _ in self.player_data["rlv2"]["current"]["inventory"]["recruit"]}

    def new_ticket_events(self, known):
        """Open every ticket added since `known` and return their RECRUIT events."""
        tickets = self.player_data["rlv2"]["current"]["inventory"]["recruit"]
        fresh = [slot for slot, ticket in tickets if slot not in known and ticket["state"] == 0]
        return [self.open_run_ticket(slot) for slot in fresh]

    def surface_new_tickets(self, known, host):
        """Put an activated RECRUIT above the `host` event for each ticket granted since `known`.

        The client opens a mid-run ticket only from a RECRUIT at pending[0], and not in the reply to a move or on a
        floor just entered: a ticket which a relic gave there waits for the next page.
        """
        current = self.player_data["rlv2"]["current"]
        if not self.player_data.is_opening:
            return
        tickets = current["inventory"]["recruit"]
        fresh = [slot for slot, ticket in tickets if ticket["state"] == 0 and (slot not in known or _of_relic(ticket))]
        if roguelike_pending(current, host) is None:
            if stranded := [slot for slot in fresh if slot not in known]:
                logger.warning("Tickets %s were granted without a %s pending on top", stranded, host)
            return
        events = [self.open_run_ticket(slot) for slot in fresh]
        if events:
            current["player"]["pending"] = [*events, *current["player"]["pending"].copy()]

    def get_ticket_info(self, ticket_item_id):
        sp_suffix = "_sp"
        if ticket_item_id.endswith(sp_suffix):
            upgrade_limited = False
            ticket_item_id = ticket_item_id[: -len(sp_suffix)]
        else:
            upgrade_limited = True
        profession = ticket_item_id.rpartition("_")[-1].upper()
        return profession, upgrade_limited

    def get_degraded_char_max_level(self, char_id):
        character_table = const_json_loader[CHARACTER_TABLE]

        char_rarity = character_table[char_id]["rarity"]

        if char_rarity == "TIER_6":
            return 80

        if char_rarity == "TIER_5":
            return 70

        return 60

    def degrade_char_obj_if_necessary(self, char_obj):
        if char_obj["evolvePhase"] < 2:
            return

        char_obj["evolvePhase"] = 1

        char_id = char_obj["charId"]
        degraded_char_max_level = self.get_degraded_char_max_level(char_id)
        char_obj["level"] = degraded_char_max_level

        if "tmpl" in char_obj:
            for tmpl_id in char_obj["tmpl"]:
                tmpl_obj = char_obj["tmpl"][tmpl_id]
                if tmpl_obj["defaultSkillIndex"] == 2:
                    tmpl_obj["defaultSkillIndex"] = 1
                if len(tmpl_obj["skills"]) == 3:
                    tmpl_obj["skills"][2]["unlock"] = 0
                for skill_obj in tmpl_obj["skills"]:
                    skill_obj["specializeLevel"] = 0
        else:
            if char_obj["defaultSkillIndex"] == 2:
                char_obj["defaultSkillIndex"] = 1
            if len(char_obj["skills"]) == 3:
                char_obj["skills"][2]["unlock"] = 0
            for skill_obj in char_obj["skills"]:
                skill_obj["specializeLevel"] = 0

    def run_recruit_option(self, char, option_id, *, limited):
        if limited:
            self.degrade_char_obj_if_necessary(char)
        set_own_masters(self.player_data, char)
        char.update(
            instId=option_id, type="NORMAL", upgradeLimited=limited, upgradePhase=int(not limited),
            isUpgrade=false, isCure=false, population=0, charBuff=[], troopInstId="0",
        )
        return char

    def elite_support(self, current, rng, operators):
        """One of these operators whom the run does not have, for the `tmpChar` of a battle; none when it has all."""
        held = {char["charId"] for _, char in current["troop"]["chars"]}
        pool = [char_id for char_id in operators if char_id not in held]
        if not pool:
            return []
        inst_id = self.get_next_char_inst_id()
        source = player_data_template["troop"]["chars"][str(get_char_num_id(rng.choice(pool)))].copy()
        char = self.run_recruit_option(source, inst_id, limited=False)
        char.update(type="FREE", troopInstId=inst_id)
        return [char]

    def add_operators(self, char_ids):
        """The elite operators an investigation starts with, fully promoted."""
        troop = self.player_data["rlv2"]["current"]["troop"]["chars"]
        presets = const_json_loader[ROGUELIKE_TOPIC_TABLE]["constant"]["predefinedChars"]
        for char_id in char_ids:
            inst_id = self.get_next_char_inst_id()
            source = player_data_template["troop"]["chars"][str(get_char_num_id(char_id))].copy()
            char = self.run_recruit_option(source, inst_id, limited=False)
            char.update(type=presets[char_id]["recruitType"], troopInstId=inst_id)
            troop[inst_id] = char

    def add_squad_characters(self, theme, band_id):
        troop = self.player_data["rlv2"]["current"]["troop"]["chars"]
        recruited = {char["charId"] for _, char in troop}
        template = player_data_template["troop"]["chars"]
        for _, _, _, values in squad_buffs(theme, (band_id,), ("immediate_recruit",), kinds=("BAND", "RELIC")):
            for char_id in values["char_list"].split(","):
                if char_id in recruited:
                    continue
                inst_id = self.get_next_char_inst_id()
                source = squad_source(self.player_data, char_id, template)
                char = self.run_recruit_option(source, inst_id, limited=True)
                char["troopInstId"] = inst_id
                troop[inst_id] = char
                recruited.add(char_id)

    def temporary_option(self, char_id, option_id, professions, *, limited):
        """Free temporary recruit option for `char_id`, in the form matching the ticket's professions."""
        source = player_data_template["troop"]["chars"][str(get_char_num_id(char_id))].copy()
        if "tmpl" in source:
            source["currentTmpl"] = self.ticket_form(char_id, source, professions)
        option = self.run_recruit_option(source, option_id, limited=limited)
        option.update(isFree=1, isAddition=1, type=visitor_type(char_id))
        return option

    def ticket_temp_relic_ids(self, current):
        """Item IDs whose `recruit_extra_temp_prob` buffs apply to a ticket opened now."""
        return []

    def get_ticket_char_obj_lst(self, ticket_item_id, *, ticket_id=None):
        profession, upgrade_limited = self.get_ticket_info(ticket_item_id)
        ticket_char_obj_lst = []
        recruited = set()
        professions = (profession,)
        temporary_only = False
        if self.player_data.is_opening:
            current = self.player_data["rlv2"]["current"]
            progress = self.player_data.extra_save.save_obj.get(RUN_PROGRESS)
            theme = roguelike_theme(self.theme_id)
            ticket_defs = theme["recruitTickets"]
            if ticket_item_id in theme["upgradeTickets"]:
                options = []
                self.append_promotions(options, theme, current, theme["upgradeTickets"][ticket_item_id])
                return options
            if ticket_item_id not in ticket_defs:
                return []
            ticket = ticket_defs[ticket_item_id]
            recruited = {char["charId"] for _, char in current["troop"]["chars"]}
            professions = ticket["professionList"].copy()
            _, temporary_only, direct = ticket_traits(theme, ticket_item_id)
            upgrade_limited = not direct
        candidates = [
            char_id for category in professions
            for _, char_id in profession_char_id_lst_dict[category]
        ]
        roster = self.player_data["troop"]["chars"]
        if self.player_data.is_opening:
            characters = const_json_loader[CHARACTER_TABLE]
            candidates += self.multiform_candidates(roster, professions, candidates)
            candidates += owned_local_operators(roster, professions)
            rarities = ticket["rarityList"].copy()
            candidates = [
                char_id for char_id in candidates
                if char_id not in recruited and characters[char_id]["rarity"] in rarities
            ]
            free_rarities = rarities if temporary_only else ticket["extraFreeRarity"].copy()
            direct_rules = tuple(squad_direct_rules(self.theme_id, theme, current["inventory"]))
            template = player_data_template["troop"]["chars"]
            elites = [char_id for char_id in economy("recruit.elite_operators") if char_id not in recruited]
            for chosen in sample(elites, min(ticket["extraEliteNum"], len(elites))):
                candidates = [char_id for char_id in candidates if char_id != chosen]
                ticket_char_obj_lst.append(self.temporary_option(
                    chosen, str(len(ticket_char_obj_lst)), professions, limited=upgrade_limited,
                ))
            free_candidates = [
                char_id for char_id in candidates if characters[char_id]["rarity"] in free_rarities
                and str(get_char_num_id(char_id)) in template and may_visit(char_id)
            ]
            if free_candidates:
                chosen, = sample(free_candidates, 1)
                ticket_char_obj_lst.append(self.temporary_option(
                    chosen, str(len(ticket_char_obj_lst)), professions, limited=upgrade_limited,
                ))
                candidates.remove(chosen)
            extra_tiers = [] if temporary_only else extra_temp_rarities(theme, self.ticket_temp_relic_ids(current))
            if not temporary_only and not extra_tiers and (
                raised := raised_temp_rarity(theme, current["inventory"], rarities)
            ):
                extra_tiers = [raised]
            extra_pools = {
                tier: [
                    char_id for char_id in candidates if characters[char_id]["rarity"] == tier
                    and str(get_char_num_id(char_id)) in template and may_visit(char_id)
                ]
                for tier in extra_tiers
            }
            extra_pools = {tier: pool for tier, pool in extra_pools.items() if pool}
            if extra_pools:
                tier, = sample(list(extra_pools), 1)
                chosen, = sample(extra_pools[tier], 1)
                ticket_char_obj_lst.append(self.temporary_option(
                    chosen, str(len(ticket_char_obj_lst)), professions, limited=upgrade_limited,
                ))
                candidates.remove(chosen)
        if temporary_only:
            return ticket_char_obj_lst

        promoted = set()
        if self.player_data.is_opening:
            candidates = [char_id for char_id in candidates if str(get_char_num_id(char_id)) in roster]
            promoted = self.roll_random_direct_upgrades(theme, current, candidates, roster, ticket)
        for char_id in candidates:
            char_inst_id = str(get_char_num_id(char_id))
            source = roster[char_inst_id].copy()
            forms = source["tmpl"] if "tmpl" in source else (None,)
            if self.player_data.is_opening and "tmpl" in source:
                forms = (self.ticket_form(char_id, source, professions),)
            for form in forms:
                char = deepcopy(source)
                if form:
                    char["currentTmpl"] = form
                limited = upgrade_limited
                option_id = str(len(ticket_char_obj_lst))
                if self.player_data.is_opening and self.offer_squad_direct_upgrade(
                    direct_rules, progress, ticket_id, option_id, char, limited=limited,
                ):
                    limited = False
                elif (
                    self.player_data.is_opening and limited and char_id in promoted
                    and char["evolvePhase"] == 2
                ):
                    limited = False
                char = self.run_recruit_option(char, option_id, limited=limited)
                ticket_char_obj_lst.append(char)

        if self.player_data.is_opening:
            self.append_promotions(ticket_char_obj_lst, theme, current, ticket)
            for _, reserve in ticket["extraCharIds"]:
                ticket_char_obj_lst.append(self.temporary_option(
                    reserve, str(len(ticket_char_obj_lst)), professions, limited=True,
                ))
        return ticket_char_obj_lst

    def multiform_candidates(self, roster, professions, listed):
        """Operators with several forms count toward every profession a form has."""
        infos = const_json_loader[CHAR_PATCH_TABLE]["infos"]
        extra = []
        for char_id, _ in infos:
            inst_id = str(get_char_num_id(char_id))
            if char_id in listed or inst_id not in roster or "tmpl" not in roster[inst_id]:
                continue
            if set(char_form_professions(char_id, roster[inst_id].copy()).values()).intersection(professions):
                extra.append(char_id)
        return extra

    def ticket_form(self, char_id, source, professions):
        matching = [
            form for form, kind in char_form_professions(char_id, source).items() if kind in professions
        ] or list(source["tmpl"].copy())
        current_form = source["currentTmpl"] if "currentTmpl" in source else None
        return current_form if current_form in matching else matching[0]

    def roll_random_direct_upgrades(self, theme, current, candidates, roster, ticket):
        held, own = tuple(squad_random_direct_rules(theme, current["inventory"])), veteran_ticket_rules(ticket)
        if not held and not own:
            return set()
        characters = const_json_loader[CHARACTER_TABLE]

        def population(char_ids):
            return [
                (char_id, characters[char_id]["rarity"],
                 set(char_form_professions(char_id, roster[str(get_char_num_id(char_id))].copy()).values()))
                for char_id in char_ids
            ]

        promoted = roll_squad_random_direct(held, population(candidates))
        # The ticket picks among those it can promote, which the published chances of squads do not ask for.
        ready = [
            char_id for char_id in candidates
            if char_id not in promoted and roster[str(get_char_num_id(char_id))]["evolvePhase"] == 2
        ]
        return promoted | roll_squad_random_direct(own, population(ready))

    def append_promotions(self, options, theme, current, ticket):
        template = player_data_template["troop"]["chars"]
        characters = const_json_loader[CHARACTER_TABLE]
        rarities = ticket["rarityList"].copy()
        # A run from before the record keeps the promotion it was offered.
        promotions = troop_promotions(
            theme, current, self.player_data["troop"]["chars"], template, ticket,
            own_special=run_masters(self.player_data) is not None,
        )
        for category in ticket["professionList"].copy():
            promotions += [
                promotion for promotion in month_team_promotions(current, template, category)
                if characters[promotion["charId"]]["rarity"] in rarities
            ]
        for promotion in promotions:
            promotion["instId"] = str(len(options))
            set_own_masters(self.player_data, promotion)
            options.append(promotion)

    def promote_returned(self, current, inst_id):
        """Promote an operator who is back from 先行一步; whether there was a promotion left for him."""
        theme, options = roguelike_theme(self.theme_id), []
        self.append_promotions(options, theme, current, theme["upgradeTickets"][f"{self.theme_id}_upgrade_ticket_all"])
        promoted = next((option for option in options if option["troopInstId"] == inst_id), None)
        if promoted is None:
            return False
        chars = current["troop"]["chars"]
        chars[inst_id] = {**promoted, "instId": inst_id, "population": chars[inst_id]["population"]}
        self.recruited(current, True)
        return True

    def offer_squad_direct_upgrade(self, rules, progress, ticket_id, option_id, char, *, limited):
        if not rules:
            return False
        definition = const_json_loader[CHARACTER_TABLE][char["charId"]]
        kinds = set(char_form_professions(char["charId"], char).values())
        changes_offer = limited and char["evolvePhase"] == 2
        for rule, rarities, professions, limit in rules:
            if definition["rarity"] not in rarities or kinds.isdisjoint(professions):
                continue
            if not limit:
                return changes_offer
            if ticket_id is not None and progress.get("squadDirectRecruitUses", {}).get(rule, 0) < limit:
                offers = progress.setdefault("squadDirectRecruitOffers", {}).setdefault(ticket_id, {})
                offers[option_id] = (rule, limit, changes_offer)
                return changes_offer
        return False

    def commit_squad_direct_upgrade(self, current, ticket_id, option_id):
        progress = self.player_data.extra_save.save_obj.get(RUN_PROGRESS, {})
        offers = progress.get("squadDirectRecruitOffers", {})
        selection = offers.pop(ticket_id, {}).get(option_id)
        if selection is None:
            return
        rule, limit, _ = selection
        uses = progress.setdefault("squadDirectRecruitUses", {})
        uses[rule] = uses.get(rule, 0) + 1
        if uses[rule] < limit:
            return
        tickets = current["inventory"]["recruit"]
        for active_id, active_offers in offers.items():
            active = tickets[active_id]
            if active["state"] != 1:
                continue
            options = active["list"].copy()
            changed = False
            for option in options:
                match = active_offers.get(option["instId"])
                if match is not None and match[0] == rule:
                    if match[2]:
                        self.degrade_char_obj_if_necessary(option)
                        option.update(upgradeLimited=True, upgradePhase=0)
                        changed = True
                    del active_offers[option["instId"]]
            if changed:
                active["list"] = options

    def visit_counted(self):
        """Whether the node of the shop being left already counted as visited, by a battle on it."""
        return False

    def rlv2_shopAction(self):
        if self.request_json["leave"]:
            if self.player_data.is_opening:
                current = self.player_data["rlv2"]["current"]
                if roguelike_pending(current, "SHOP") is None:
                    self.replay_exit_arrival(current)
                    return
                record_roguelike_visit(self.player_data, arrived=not self.visit_counted())
            self.player_data["rlv2"]["current"]["player"]["state"] = "WAIT_MOVE"
            self.player_data["rlv2"]["current"]["player"]["pending"] = []

            self.leave_node()
            return

        if self.player_data.is_opening:
            self.buy_goods()
            return

        roguelike_topic_table = const_json_loader[ROGUELIKE_TOPIC_TABLE]

        for good_idx in self.request_json["buy"]:
            good_idx = int(good_idx)

            good_id = self.player_data["rlv2"]["current"]["player"]["pending"][0][
                "content"
            ]["shop"]["goods"][good_idx]["itemId"]

            good_type = roguelike_topic_table["details"][self.theme_id]["items"][
                good_id
            ]["type"]
            if good_type == "RECRUIT_TICKET":
                ticket_id = self.get_next_ticket_id()

                ticket_char_obj_lst = self.get_ticket_char_obj_lst(good_id)

                self.player_data["rlv2"]["current"]["inventory"]["recruit"][
                    ticket_id
                ] = {
                    "index": ticket_id,
                    "id": good_id,
                    "state": 1,
                    "list": ticket_char_obj_lst,
                    "result": null,
                    "ts": 1700000000,
                    "from": "shop",
                    "mustExtra": 0,
                    "needAssist": false,
                }

                pending_lst = self.player_data["rlv2"]["current"]["player"][
                    "pending"
                ].copy()

                pending_lst.insert(
                    0,
                    {
                        "index": "e_6",
                        "type": "RECRUIT",
                        "content": {"recruit": {"ticket": ticket_id}},
                    },
                )

                self.player_data["rlv2"]["current"]["player"]["pending"] = pending_lst
            elif good_type == "RELIC":
                relic_id = self.get_next_relic_id()
                self.player_data["rlv2"]["current"]["inventory"]["relic"][relic_id] = {
                    "index": relic_id,
                    "id": good_id,
                    "count": 1,
                    "ts": 1700000000,
                }

            elif good_type == "ACTIVE_TOOL":
                self.player_data["rlv2"]["current"]["inventory"]["trap"] = {
                    "index": good_id,
                    "id": good_id,
                    "count": 1,
                    "ts": 1700000000,
                }

    def replay_exit_arrival(self, current):
        """Answer a retried exit with the floor it already led to, without building anything."""
        player = current["player"]
        trace = player["trace"]
        if self.procedural_seed() is not None and len(trace) and trace[-1]["zone"] == player["cursor"]["zone"] - 1:
            self.replay_floor_arrival(current)

    def replay_floor_arrival(self, current):
        self.replay_delta = {"rlv2": {"current": current.copy()}}

    def refresh_site(self, current):
        """The open shelf under the cursor when it may refresh: key, state_key, rule, regenerate, bought, funds, pay."""
        return None

    def shop_bought_items(self, current):
        cursor = current["player"]["cursor"]
        node = self.get_current_node()
        floor = self.logical_floor(cursor["zone"])
        facts = self.player_data.extra_save.save_obj[RUN_PROGRESS].get("facts", ())
        return {
            fact["itemId"] for fact in facts
            if fact["kind"] == "shop_purchase" and fact["floor"] == floor and fact["nodeId"] == node["index"]
            and ("zoneIndex" not in fact or fact["zoneIndex"] == cursor["zone"])
        }

    def refresh_state(self, site):
        nodes = self.player_data.extra_save.save_obj[RUN_PROGRESS].get(site["state_key"], {}).get("nodes", {})
        return nodes[site["key"]] if site["key"] in nodes else {"done": 0}

    def mark_refreshable_shop(self, current):
        """Send a refreshable shelf as BATTLE_SHOP, the only shop event the client's refresh button works on."""
        site = self.refresh_site(current)
        if site is None:
            return
        pending = current["player"]["pending"].copy()
        shop_content(pending[0]).update(shop_refresh_fields(self.refresh_state(site)["done"], **site["rule"]))
        pending[0] = as_battle_shop(pending[0])
        current["player"]["pending"] = pending

    def rlv2_refreshShop(self):
        current = self.player_data["rlv2"]["current"]
        player = current["player"]
        site = self.refresh_site(current) if self.player_data.is_opening else None
        if site is None:
            self.response.update(result=1, error="Unavailable shop refresh")
            return
        state = self.refresh_state(site)
        cost = shop_refresh_quote(state["done"], funds=site["funds"](), **site["rule"])
        if cost is None:
            self.response.update(result=1, error="Unavailable shop refresh")
            return
        site["pay"](cost)
        state = {"done": state["done"] + 1}
        run = self.player_data.extra_save.save_obj[RUN_PROGRESS]
        run.setdefault(site["state_key"], {"version": 1, "nodes": {}})["nodes"][site["key"]] = state
        pending = player["pending"].copy()
        shop = shop_content(pending[0])
        shop["goods"] = shop_refresh_goods(site["bought"], site["regenerate"]())
        shop.update(shop_refresh_fields(state["done"], **site["rule"]))
        player["pending"] = pending
        self.record_node_fact("shop_refresh", cost=cost, count=state["done"])

    def accept_shop_goods(self, current, goods):
        return True

    def prepare_shop_purchase(self, current, shop, goods):
        """Before the chosen goods of a shop are paid: what shop_good_bought needs, or None after refusing."""
        return {}

    def shop_good_bought(self, current, item_id, order):
        """For each bought good, after what its item type gives and before it is marked sold."""

    def save_shop(self, current, event, shop):
        """After a purchase: `shop` is the content of the shop event `event`."""
        shop["bank"] = roguelike_shop_bank(self.player_data, self.theme_id, shop=shop)

    def buy_goods(self):
        current = self.player_data["rlv2"]["current"]
        pending = current["player"]["pending"].copy()
        if not pending or not is_shop_event(pending[0]):
            return
        shop = shop_content(pending[0])
        selected = {str(index) for index in self.request_json.get("buy", ())}
        goods = [
            good for good in shop["goods"]
            if good["index"] in selected and good["count"] > 0 and not good.get("_sold")
        ]
        if not goods:
            return
        prop = current["player"]["property"]
        price = sum(good["priceCount"] for good in goods)
        if price > prop["gold"]:
            self.response.update(result=1, error="Not enough Originium Ingots")
            return
        order = self.prepare_shop_purchase(current, shop, goods)
        if order is None:
            return
        theme = roguelike_theme(self.theme_id)
        if not self.accept_shop_goods(current, goods):
            return
        prop["gold"] -= price
        known = self.recruit_slots()
        recruit_events = []
        for good in goods:
            item_id = good["itemId"]
            kind = theme["items"][item_id]["type"]
            if kind in ("RECRUIT_TICKET", "UPGRADE_TICKET"):
                ticket = self.add_run_ticket(item_id, "shop")
                recruit_events.append(self.open_run_ticket(ticket))
            elif kind == "RELIC":
                self.add_run_relic(item_id)
            elif kind == "ACTIVE_TOOL":
                current["inventory"]["trap"] = {
                    "index": item_id, "id": item_id, "count": 1, "ts": int(faketime()),
                }
            self.shop_good_bought(current, item_id, order)
            good["count"] = 0
            good["_sold"] = true
            self.record_node_fact("shop_purchase", itemId=item_id, count=1, goldCost=good["priceCount"])
            record_roguelike_fact(
                self.player_data, "item_gain", itemId=item_id, count=1, source="shop",
            )
        # A relic just bought lowers the prices of what is left.
        discount_goods(theme, current["inventory"], [good for good in shop["goods"] if good["count"] > 0])
        self.save_shop(current, pending[0], shop)
        current["player"]["pending"] = recruit_events + self.new_ticket_events(known) + pending

    def get_floor_difficulty(self, mode, mode_grade):
        roguelike_topic_table = const_json_loader[ROGUELIKE_TOPIC_TABLE]

        floor_difficulty = 0

        for i, difficulty_obj in roguelike_topic_table["details"][self.theme_id][
            "difficulties"
        ]:
            if (
                difficulty_obj["modeDifficulty"] == mode
                and difficulty_obj["grade"] == mode_grade
            ):
                floor_difficulty = difficulty_obj["bossValue"]
                break

        return floor_difficulty

    def get_stage_floor(self, stage_id):
        """How many floors the enemies of a battle have grown by: those of the run, whichever stage is met."""
        if normal_run(self):
            return self.logical_floor(self.player_data["rlv2"]["current"]["player"]["cursor"]["zone"])
        floors = const_json_loader[RLV2_DATA]["stage_floor"]
        return floors[stage_id] if stage_id in floors else 5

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
                    ],
                },
            ]
        return stage_buff_lst

    def get_difficulty_buff_lst(self, mode_grade):
        difficulty_buff_lst = []

        rlv2_data = const_json_loader[RLV2_DATA]

        if self.theme_id in rlv2_data["difficulty_buff_lst"]:
            while (
                str(mode_grade) not in rlv2_data["difficulty_buff_lst"][self.theme_id]
            ):
                mode_grade -= 1
            for i, child_mode_grade in rlv2_data["difficulty_buff_lst"][self.theme_id][
                str(mode_grade)
            ]["child_mode_grade_lst"]:
                difficulty_buff_lst += rlv2_data["difficulty_buff_lst"][self.theme_id][
                    str(child_mode_grade)
                ]["buff_lst"].copy()
            difficulty_buff_lst += rlv2_data["difficulty_buff_lst"][self.theme_id][
                str(mode_grade)
            ]["buff_lst"].copy()

        return difficulty_buff_lst

    def get_unkeep_buff(self):
        unkeep_buff = []
        use_talents = self.player_data.is_opening and has_roguelike_talents(self.player_data)

        mode = self.player_data["rlv2"]["current"]["game"]["mode"]
        mode_grade = self.player_data["rlv2"]["current"]["game"]["modeGrade"]

        roguelike_topic_table = const_json_loader[ROGUELIKE_TOPIC_TABLE]

        rlv2_data = const_json_loader[RLV2_DATA]

        if self.theme_id in rlv2_data["init_buff_lst"]:
            init_buff_lst = rlv2_data["init_buff_lst"][self.theme_id].copy()
            if use_talents:
                init_buff_lst = [
                    buff for buff in init_buff_lst
                    if buff["key"] not in ("char_attribute_mul", "level_char_limit_add", "level_life_point_add")
                ]
                unkeep_buff += roguelike_talent_buffs(self.player_data, self.theme_id)
            if self.player_data.is_opening:
                init_buff_lst = untrained_buffs(self.theme_id, init_buff_lst)
            unkeep_buff += init_buff_lst

        if not use_talents and self.theme_id in rlv2_data["conditional_init_buff_lst"]:
            for src_mode_grade, src_obj in rlv2_data["conditional_init_buff_lst"][
                self.theme_id
            ]:
                if mode_grade >= int(src_mode_grade):
                    conditional_init_buff_lst = src_obj.copy()
                    unkeep_buff += conditional_init_buff_lst

        if self.player_data.is_opening:
            inventory = self.player_data["rlv2"]["current"]["inventory"]
            unkeep_buff += run_relic_buffs(roguelike_theme(self.theme_id), inventory)

        if self.player_data["rlv2"]["current"]["inventory"]["trap"] is not None:
            active_tool_id = self.player_data["rlv2"]["current"]["inventory"]["trap"][
                "id"
            ]
            active_tool_buff_lst = roguelike_topic_table["details"][self.theme_id][
                "relics"
            ][active_tool_id]["buffs"].copy()
            unkeep_buff += active_tool_buff_lst

        if mode != "CHALLENGE" or theme_of(self.theme_id).investigation_difficulty:
            unkeep_buff += self.get_difficulty_buff_lst(mode_grade)

        rules = investigation_rules(self.player_data["rlv2"]["current"]["game"])
        floor_difficulty = rules.enemy_grade if rules is not None else 0
        floor_difficulty = floor_difficulty or self.get_floor_difficulty(mode, mode_grade)
        if floor_difficulty:
            stage_buff_lst = self.get_stage_buff_lst(floor_difficulty)
            unkeep_buff += stage_buff_lst
        if rules is not None:
            unkeep_buff += deepcopy(list(rules.battle_buffs))

        return unkeep_buff

    def rlv2_moveAndBattleStart(self):
        cursor_pos = self.request_json["to"]
        stage_id = self.request_json.get("stageId") or ""
        if self.player_data.is_opening:
            current = self.player_data["rlv2"]["current"]
            player = current["player"]
            cursor = player["cursor"]
            source = cursor["position"]
            if source is not None and (cursor_pos is None or cursor_pos == source.copy()):
                cursor_pos = source.copy()
                if self.return_to_left_battle(current, stage_id):
                    self.response["battleId"] = BATTLE_ID
                    return
                battle = roguelike_pending(current, "BATTLE")
                if battle is not None and battle["content"]["battle"]["state"] == 1:
                    active = battle["content"]["battle"]
                    if "stageId" in active:
                        current_stage = active["stageId"]
                    else:
                        current_stage = self.node_stage(self.get_current_node())
                    if stage_id == current_stage:
                        self.response["battleId"] = BATTLE_ID
                        self.replay_player_pending(player, cursor_pos)
                        return
                if start_offered_battle(self, current, stage_id):
                    return
        if not self.can_move(cursor_pos, stage_id):
            return
        if cursor_pos is not None:
            self.move_cursor(cursor_pos)
        self.start_battle_pending()

    def offer_battle(self, current, stage_id):
        current["player"]["state"] = "PENDING"
        current["player"]["pending"] = [{"index": "e_4", "type": "BATTLE", "content": {
            "battle": {"state": 0, "stageId": stage_id},
        }}]

    def reopen_interrupted_battle(self):
        """Offer a battle again that was left before its end; the client cannot go on from a started one."""
        current = self.player_data["rlv2"]["current"]
        event = roguelike_pending(current, "BATTLE")
        if event is None or event["content"]["battle"]["state"] != 1:
            return
        battle = event["content"]["battle"].copy()
        stage_id = battle.get("stageId") or self.node_stage(self.get_current_node())
        if stage_id is not None:
            self.player_data.extra_save.save_obj.setdefault(RUN_PROGRESS, {})[LEFT_BATTLE] = battle
            self.offer_battle(current, stage_id)

    def squad_may_fight(self, current, stage_id):
        """Whether the theme lets the squad of the request fight on the player's cell."""
        return True

    def return_to_left_battle(self, current, stage_id):
        """Put the left battle back as it was, so that its draws and what its start did stay."""
        progress = self.player_data.extra_save.save_obj.get(RUN_PROGRESS, {})
        event = roguelike_pending(current, "BATTLE")
        battle = event["content"]["battle"] if event is not None else {}
        if LEFT_BATTLE not in progress or "stageId" not in battle or (battle["state"], battle["stageId"]) != (0, stage_id):
            return False
        if not self.squad_may_fight(current, stage_id):
            return False
        current["player"]["pending"] = [
            {"index": "e_4", "type": "BATTLE", "content": {"battle": progress.pop(LEFT_BATTLE)}},
        ]
        return True

    def investigation_battle_dice_sides(self, current, preset):
        """At battle entry, choose the sides of the base battle dice for this investigation."""
        return 6

    def start_battle_pending(self, *, bound_stage_id=None):
        self.response["battleId"] = BATTLE_ID
        current = self.player_data["rlv2"]["current"]
        if self.player_data.is_opening:
            sync_relic_layers(roguelike_theme(self.theme_id), current)
        roguelike_topic_table = const_json_loader[ROGUELIKE_TOPIC_TABLE]

        box_info = {}
        bad_box_id = roguelike_topic_table["details"][self.theme_id]["gameConst"][
            "badBoxTrapId"
        ]
        if bad_box_id is not None:
            box_info[bad_box_id] = 999

        dice_roll_lst = [12] * 99
        battle_seed = 0
        if self.player_data.is_opening:
            sides = self.investigation_battle_dice_sides(current, challenge_variant(current["game"]))
            dice_roll_lst = [randint(1, sides) for _ in dice_roll_lst]
            battle_seed = randint(1, 2**31 - 1)

        unkeep_buff = self.get_unkeep_buff()
        module = current["module"]
        sanity = module["san"]["sanity"] if "san" in module else 0

        if self.procedural_seed() is not None:
            self.player_data.extra_save.save_obj[RUN_PROGRESS].pop("awaiting_battle", None)
        battle = {
            "state": 1, "chestCnt": 999, "goldTrapCnt": 999, "diceRoll": dice_roll_lst,
            "boxInfo": box_info, "tmpChar": [], "sanity": sanity, "unKeepBuff": unkeep_buff,
            "seed": battle_seed, "enemyHpInfo": {},
        }
        if self.player_data.is_opening:
            stage_id = bound_stage_id or self.node_stage(self.get_current_node())
            if stage_id is not None:
                battle.update(self.place_chests(current, stage_id), chestCnt=self.place_guests(current, stage_id))
        if bound_stage_id is not None:
            battle["stageId"] = bound_stage_id
        player = current["player"]
        player["state"] = "PENDING"
        player["pending"] = [{"index": "e_4", "type": "BATTLE", "content": {"battle": battle}}]

    def read_battle_result(self, current, pending, stage_id):
        return roguelike_battle_result(self.player_data, self.request_json, stage_id), None

    def accepted_battle_route_reward(self, current, stage_id, result, reward):
        return None

    def battle_drops(self, current, stage_id):
        """Reward groups of a won battle besides the ordinary ones, as lists of item ids."""
        return ()

    def battle_terms(self, current, stage_id):
        """What the route changes about the ordinary pay, as keywords of battle_rewards."""
        return {}

    def count_life_loss(self, current):
        theme = roguelike_theme(self.theme_id)
        add_relic_layers(theme, current, "layer_item_cost", item_id=f"{self.theme_id}_hp")

    def count_relic_battle(self, current, battle_type, *, won, perfect):
        count_battle_layers(
            roguelike_theme(self.theme_id), current, battle_type, won=won, perfect=perfect,
            counted=partial(reported_counter, self.player_data, self.request_json),
        )

    def pay_relic_battle(self, current, earn, *, perfect, squad=True):
        """Pay what the held relics and the squad give after a won battle and show it in the battle report."""
        paid = list(won_battle_rewards(
            roguelike_theme(self.theme_id), current["inventory"], perfect=perfect, squad=squad,
        ))
        if not paid:
            return
        prop = current["player"]["property"]
        life, shield, hope = prop["hp"]["current"], prop["shield"], prop["population"]["max"]
        self.pay_relic_items(current, paid)
        # A heal paid in the same battle must not hide the life another relic takes.
        left, lost = life, False
        for item_id, count in paid:
            if item_id == f"{self.theme_id}_hp":
                lost = lost or count < 0 and left > 1
                left = max(1, left + count)
        if lost:
            self.count_life_loss(current)
        earn["hp"] += prop["hp"]["current"] - life
        earn["shield"] += prop["shield"] - shield
        earn["populationMax"] += prop["population"]["max"] - hope

    def battle_facts(self, current, progress, stage_id, *, won, remaining_hp, report_id):
        """When a battle report is accepted, before life is lost: more fields of its battle_finish record."""
        before = current["player"]["property"]["hp"]["current"]
        facts = common_battle_facts(
            self.player_data, self.request_json, stage_id, won=won,
            damage=None if remaining_hp is None else max(0, before - remaining_hp),
        )
        detail = roguelike_theme(self.theme_id)
        if won and (chapters := won_chapters(
            self.player_data, self.request_json, self.theme_id, detail, stage_id, facts,
        )):
            facts["endbook"] = chapters
        return facts

    def before_battle_reward(self, current, progress):
        """After a won battle, before its reward is drawn."""

    def pay_squad_battle(self, current, progress, earn):
        """After the relics paid a won battle: what the squad pays on its own, added to `earn`."""

    def investigation_battle_life(self, current, preset, remaining_hp):
        """After accepting a battle report and before recording facts, adjust the investigation's remaining life."""
        return remaining_hp

    def investigation_may_retreat(self, preset, stage):
        """Before ending a lost battle, check if the investigation permits continuing on this stage."""
        return False

    def investigation_battle_experience(self, preset, battle_type, killed):
        """Before drawing battle rewards, compute the investigation's experience for its reported kills."""
        return challenge_experience(battle_type, killed)

    def rlv2_battleFinish(self):
        reward = {
            "earn": {
                "damage": 0, "hp": 0, "shield": 0, "exp": 0, "populationMax": 0,
                "squadCapacity": 0, "maxHpUp": 0,
            },
            "rewards": [], "show": "1", "state": 0, "isPerfect": 1,
        }
        if self.player_data.is_opening:
            current = self.player_data["rlv2"]["current"]
            pending = roguelike_pending(current, "BATTLE")
            if pending is None or pending["content"]["battle"]["state"] != 1:
                return
            stage_id = self.node_stage(self.get_current_node())
            if stage_id is None:
                self.response.update(result=1, error="Invalid Integrated Strategies battle result")
                return
            result, special = self.read_battle_result(current, pending, stage_id)
            if result is None:
                self.response.update(result=1, error="Invalid Integrated Strategies battle result")
                return
            won, killed, remaining_hp, report_id, _ = result
            remaining_hp, shield = life_after_battle(
                roguelike_theme(self.theme_id), current, pending["content"]["battle"], remaining_hp,
            )
            shield_lost = current["player"]["property"]["shield"] - shield
            progress = self.player_data.extra_save.save_obj.setdefault(RUN_PROGRESS, {})
            reports = progress.setdefault("acceptedBattleReports", [])
            if report_id in reports:
                self.response.update(result=1, error="Integrated Strategies battle report already used")
                return
            reports.append(report_id)
            preset = challenge_variant(current["game"])
            remaining_hp = self.investigation_battle_life(current, preset, remaining_hp)
            theme = roguelike_theme(self.theme_id)
            stage = theme["stages"][stage_id]
            battle_type = "cntBattleNormal"
            if stage["isBoss"]:
                battle_type = "cntBattleBoss"
            elif stage["isElite"]:
                battle_type = "cntBattleElite"
            record_roguelike_visit(self.player_data, battle_type, killed)
            squad = roguelike_medal_squad(current, self.request_json) if won else []
            facts = self.battle_facts(
                current, progress, stage_id, won=won, remaining_hp=remaining_hp, report_id=report_id,
            )
            self.record_node_fact(
                "battle_finish", stageId=stage_id, won=won, kills=killed, remainingLife=remaining_hp,
                squad=squad, **facts,
            )
            relic_unlock.battle_reported(
                self.player_data, self.request_json, self.theme_id, theme, current, progress, stage_id, won=won,
                remaining_hp=remaining_hp, squad=roguelike_medal_squad(current, self.request_json),
            )
            hp = current["player"]["property"]["hp"]
            perfect = won and remaining_hp is not None and remaining_hp >= hp["current"]
            self.count_relic_battle(current, battle_type, won=won, perfect=perfect)
            if current["game"]["mode"] == MONTH_TEAM:
                record_month_team_battle(current, theme, progress, stage_id, self.request_json)
            if special is not None:
                if won:
                    cleared = progress.setdefault("clearedStages", {})
                    cleared[stage_id] = cleared.get(stage_id, 0) + 1
                else:
                    reward.update(state=1, isPerfect=0)
                self.apply_special_battle(special, reward)
                return
            self.apply_route_battle_life(current, won, hp, remaining_hp)
            life_before = hp["current"]
            damage = max(0, hp["current"] - remaining_hp) if remaining_hp is not None else 0
            if remaining_hp is not None:
                hp["current"] = min(remaining_hp, hp["max"])
            if shield_lost:
                current["player"]["property"]["shield"] = shield
            if damage:
                self.count_life_loss(current)
            retreat_can_continue = self.investigation_may_retreat(preset, stage)
            if not won and not retreat_can_continue:
                if not self.survive_defeat(current, stage):
                    queue_roguelike_settlement(self.player_data)
                    return
                reward["earn"].update(damage=damage, hp=hp["current"] - life_before, shield=-shield_lost)
                reward.update(state=1, isPerfect=0)
                self.queue_battle_reward(reward)
                return
            if won:
                cleared = progress.setdefault("clearedStages", {})
                cleared[stage_id] = cleared.get(stage_id, 0) + 1
            else:
                hp["max"] = max(1, hp["max"] - 2)
                hp["current"] = hp["max"]
            life_change = hp["current"] - life_before
            if won:
                self.before_battle_reward(current, progress)
            challenge_levels = predefined_levels(theme, current["game"])
            experience = (
                self.investigation_battle_experience(preset, battle_type, killed)
                if challenge_levels else None
            )
            reward = battle_rewards(
                self.player_data, theme, current, battle_type,
                levels=challenge_levels, experience=experience, stage_id=stage_id,
                drops=self.battle_drops(current, stage_id), **self.battle_terms(current, stage_id),
            )
            if not won:
                # The page of the client is titled by it: 0 won, else retreated.
                reward.update(state=1, rewards=[])
            else:
                self.pay_chests(current, stage_id, pending["content"]["battle"], reward)
                self.pay_guests(current, stage_id, reward)
            route_reward = self.accepted_battle_route_reward(current, stage_id, result, reward)
            if route_reward is not None:
                reward["rewards"].append({
                    "index": len(reward["rewards"]), "done": False,
                    "items": [{"sub": 0, "id": route_reward, "count": 1}],
                })
            reward["earn"]["damage"] = damage
            reward["earn"]["hp"] += life_change
            reward["earn"]["shield"] -= shield_lost
            if won:
                self.pay_relic_battle(current, reward["earn"], perfect=perfect)
                self.pay_squad_battle(current, progress, reward["earn"])
                self.add_extra_drops(current, reward, stage_id, perfect=damage == 0)
            reward["isPerfect"] = int(damage == 0)

        self.queue_battle_reward(reward)

    def extra_drop_rows(self, current):
        """A battle is won: the blackboard rows of `battle_extra_drop` which apply; a theme adds its own."""
        return extra_drop.held_rows(roguelike_theme(self.theme_id), current["inventory"])

    def active_inspiration(self):
        """A battle is won: {"id"} of the inspiration used in it, None in a theme without them."""
        return None

    def add_extra_drops(self, current, reward, stage_id, *, perfect):
        """A won battle: put the extra drops on its reward."""
        extra_drop.add_drops(self, current, reward, stage_id, perfect=perfect)

    def apply_route_battle_life(self, current, won, hp, remaining_hp):
        """After accepting a battle report and before writing the surviving HP."""

    def can_continue_ending(self, current, progress, stage_id):
        """Whether a resolved ending boss leads to another floor."""
        return False

    def add_extra_battle_relic(self, theme, current, reward):
        """Offer the extra relic of a squad with a drop pool."""
        if relic_id := extra_battle_relic(theme, current, reward["rewards"]):
            reward["rewards"].append({
                "index": len(reward["rewards"]), "done": False,
                "items": [{"sub": 0, "id": relic_id, "count": 1}],
            })

    def queue_battle_reward(self, reward):
        self.player_data["rlv2"]["current"]["player"]["pending"] = [
            {
                "index": "e_5",
                "type": "BATTLE_REWARD",
                "content": {"battleReward": reward},
            }
        ]

    def accept_battle_reward(self, current, reward):
        return True

    def survive_defeat(self, current, stage):
        """Whether the run goes on after a lost battle which would end it."""
        return survive_by_relic(self, current, stage)

    def enter_fail_protect_zone(self, current, zone_id):
        """A protecting relic was spent and leads to this zone; only with fail_protect_zones."""

    def take_battle_item(self, current, kind, item_id, count):
        """For a claimed battle reward which is no relic and no ticket; kind is the item's type."""
        apply_run_resource(current["player"]["property"], kind, count)

    def rlv2_chooseBattleReward(self):
        current = self.player_data["rlv2"]["current"]
        if roguelike_pending(current, "BATTLE_REWARD") is None:
            return
        pending = current["player"]["pending"].copy()
        groups = pending[0]["content"]["battleReward"]["rewards"]
        index = str(self.request_json["index"])
        group = next((row for row in groups if str(row["index"]) == index), None)
        if group is None or group["done"]:
            return
        selected = str(self.request_json["sub"])
        reward = next((item for item in group["items"] if str(item["sub"]) == selected), None)
        if reward is None:
            self.response.update(result=1, error="Unknown battle reward")
            return
        if not self.accept_battle_reward(current, reward):
            return self.unavailable_theme_action()
        theme = roguelike_theme(self.theme_id)
        kind = theme["items"][reward["id"]]["type"]
        count = reward["count"]
        if kind == "RELIC":
            self.add_run_relic(reward["id"])
        elif kind in ("UPGRADE_TICKET", "RECRUIT_TICKET"):
            self.add_run_tickets([reward["id"]] * reward["count"], "battle")
        elif kind == "GOLD":
            # An effect of the season may add ingots.
            before = current["player"]["property"]["gold"]
            self.take_battle_item(current, kind, reward["id"], count)
            count = current["player"]["property"]["gold"] - before
        else:
            self.take_battle_item(current, kind, reward["id"], count)
        group["done"] = true
        current["player"]["pending"] = pending
        record_roguelike_fact(
            self.player_data, "item_gain", itemId=reward["id"], count=count, source="battle",
        )

    def investigation_battle_ending(self, current, preset, stage_id, ending):
        """When leaving a battle reward, adjust the ending the cleared stage can grant."""
        return ending

    def won_ending(self, current):
        """The ending behind the battle just won; None while the run goes on."""
        stage_id = self.node_stage(self.get_current_node())
        if stage_id is None:
            return None
        ending = roguelike_boss_ending(self.theme_id, stage_id, current["player"]["toEnding"])
        progress = self.player_data.extra_save.save_obj.get(RUN_PROGRESS, {})
        preset = challenge_variant(current["game"])
        ending = self.investigation_battle_ending(current, preset, stage_id, ending)
        if ending and not self.can_continue_ending(current, progress, stage_id):
            return ending
        return None

    def close_last_battle(self):
        """After a battle report: a battle won before the ending has no reward page.

        The client opens an ending only on its way back from a battle or after a login.
        """
        if not self.player_data.is_opening or self.response.get("result") == 1:
            return
        current = self.player_data["rlv2"]["current"]
        pending = roguelike_pending(current, "BATTLE_REWARD")
        if pending is None or pending["content"]["battleReward"]["state"] != 0:
            return
        if self.won_ending(current):
            self.rlv2_finishBattleReward()
            # A refusal here must not undo the accepted win: it is saved and its reward page stays open.
            if self.response.pop("result", None) == 1:
                logger.warning("Settlement after the last battle refused: %s", self.response.pop("error"))

    def rlv2_finishBattleReward(self):
        if self.player_data.is_opening:
            current = self.player_data["rlv2"]["current"]
            if roguelike_pending(current, "BATTLE_REWARD") is None:
                return
            stage_id = self.node_stage(self.get_current_node())
            if stage_id is None:
                return self.movement_error()
            if ending := self.won_ending(current):
                queue_roguelike_settlement(self.player_data, ending)
                return

            if self.battle_page_closed(current):
                return

        self.player_data["rlv2"]["current"]["player"]["state"] = "WAIT_MOVE"
        self.player_data["rlv2"]["current"]["player"]["pending"] = []

        self.leave_node()

    def battle_page_closed(self, current):
        """The reward page of a battle which ends no run is closed: whether another page of the node comes now."""
        return False

    def get_next_char_inst_id(self):
        char_inst_id = 1

        while True:
            if (
                str(char_inst_id)
                not in self.player_data["rlv2"]["current"]["troop"]["chars"]
            ):
                break
            char_inst_id += 1

        return str(char_inst_id)

    def rlv2_recruitChar(self):
        ticket_id = str(self.request_json["ticketIndex"])
        char_idx = int(self.request_json["optionId"])

        current = self.player_data["rlv2"]["current"]
        if self.player_data.is_opening:
            tickets = current["inventory"]["recruit"]
            if ticket_id not in tickets:
                return
            ticket = tickets[ticket_id]
            if ticket["state"] == 2 and ticket["result"] is not None:
                self.response["chars"] = [ticket["result"].copy()]
                return
            pending = roguelike_pending(current, "RECRUIT")
            if pending is None or pending["content"]["recruit"]["ticket"] != ticket_id:
                return
            if ticket["state"] != 1 or not 0 <= char_idx < len(ticket["list"]):
                self.response.update(result=1, error="Unavailable recruit option")
                return
        char_obj = self.player_data["rlv2"]["current"]["inventory"]["recruit"][
            ticket_id
        ]["list"][char_idx].copy()
        self.finish_recruit(current, ticket_id, char_obj, option_id=str(char_idx))

    def recruited(self, current, promoted):
        """After a recruit or promotion of an opening run is recorded."""

    def finish_recruit(self, current, ticket_id, char_obj, *, option_id=None):
        promotion_slot = None
        if self.player_data.is_opening:
            ticket = current["inventory"]["recruit"][ticket_id]
            quote_recruits(
                roguelike_theme(self.theme_id), current, [char_obj], ticket["id"],
                initial=initial_recruit(current, ticket),
            )
            promotion_slot = (
                month_team_promotion_slot(current, char_obj)
                or troop_promotion_slot(current, char_obj)
            )
            if char_obj["isUpgrade"] and promotion_slot is None:
                self.response.update(result=1, error="Unavailable upgrade option")
                return
            # PRTS: a 预备干员 can be recruited again and again.
            if promotion_slot is None and char_obj["type"] != "THIRD_LOW" and any(
                owned["charId"] == char_obj["charId"] for _, owned in current["troop"]["chars"]
            ):
                self.response.update(result=1, error="Operator already recruited this run")
                return
            pop = current["player"]["property"]["population"]
            if pop["cost"] + char_obj["population"] > pop["max"]:
                self.response.update(result=1, error="Not enough Hope")
                return
            pop["cost"] += char_obj["population"]
            if promotion_slot is None and not char_obj.get("isFree"):
                spend_recruit_once_relics(roguelike_theme(self.theme_id), current)
                refresh_recruit_quotes(self.player_data)
            buffs, spent_relic = recruit_char_buffs(
                roguelike_theme(self.theme_id), current, ticket["id"], upgrade=promotion_slot is not None,
            )
            char_obj["charBuff"] = [*char_obj["charBuff"], *buffs]
            if spent_relic is not None:
                mark_relic_spent(current, spent_relic)
            if option_id is not None:
                self.commit_squad_direct_upgrade(current, ticket_id, option_id)

        char_inst_id = promotion_slot or self.get_next_char_inst_id()
        if self.player_data.is_opening:
            char_obj["instId"] = char_inst_id
            char_obj["troopInstId"] = char_inst_id
        self.player_data["rlv2"]["current"]["inventory"]["recruit"][ticket_id][
            "state"
        ] = 2
        self.player_data["rlv2"]["current"]["inventory"]["recruit"][ticket_id][
            "list"
        ] = []
        self.player_data["rlv2"]["current"]["inventory"]["recruit"][ticket_id][
            "result"
        ] = char_obj
        if self.player_data.is_opening:
            self.close_initial_support_offer(ticket)

        if promotion_slot is not None:
            current["troop"]["chars"][char_inst_id] = {
                **char_obj, "population": current["troop"]["chars"][char_inst_id]["population"],
            }
        else:
            current["troop"]["chars"][char_inst_id] = char_obj
        self.player_data["rlv2"]["current"]["troop"]["chars"][char_inst_id][
            "instId"
        ] = char_inst_id

        pending_lst = self.player_data["rlv2"]["current"]["player"]["pending"].copy()
        pending_lst.pop(0)
        self.player_data["rlv2"]["current"]["player"]["pending"] = pending_lst
        if self.player_data.is_opening and not pending_lst:
            self.player_data["rlv2"]["current"]["player"]["state"] = "WAIT_MOVE"
        if promotion_slot is not None and pending_lst and pending_lst[0]["type"] == "RECRUIT":
            following = pending_lst[0]["content"]["recruit"]["ticket"]
            upgrades = roguelike_theme(self.theme_id)["upgradeTickets"]
            if current["inventory"]["recruit"][following]["id"] in upgrades:
                # Two promotion tickets open together: the second must not offer the operator just promoted.
                self.open_run_ticket(following)

        if self.player_data.is_opening:
            promoted = promotion_slot is not None
            record_roguelike_fact(
                self.player_data, "recruit", ticketId=ticket_id, charId=char_obj["charId"],
                isUpgrade=promoted, hopeCost=char_obj["population"], charType=char_obj["type"],
                isTemporary=char_obj["type"] in VISITOR_TYPES,
                **({"isAssist": True} if char_obj["type"] == "ASSIST" and not promoted else {}),
            )
            self.recruited(current, promoted)
        self.response.update({"chars": [char_obj]})

    def rlv2_closeRecruitTicket(self):
        ticket_id = str(self.request_json["id"])
        if self.player_data.is_opening:
            current = self.player_data["rlv2"]["current"]
            active = roguelike_pending(current, "RECRUIT")
            tickets = current["inventory"]["recruit"]
            if active is None:
                if (roguelike_pending(current, "GAME_INIT_RECRUIT") is not None
                        and ticket_id in tickets and tickets[ticket_id]["state"] == 0):
                    tickets[ticket_id]["state"] = 2
                return
            if active["content"]["recruit"]["ticket"] != ticket_id:
                return

        self.player_data["rlv2"]["current"]["inventory"]["recruit"][ticket_id][
            "state"
        ] = 2
        self.player_data["rlv2"]["current"]["inventory"]["recruit"][ticket_id][
            "list"
        ] = []

        if self.player_data.is_opening:
            self.close_initial_support_offer(tickets[ticket_id])
        pending_lst = self.player_data["rlv2"]["current"]["player"]["pending"].copy()
        pending_lst.pop(0)
        self.player_data["rlv2"]["current"]["player"]["pending"] = pending_lst
        if self.player_data.is_opening and not pending_lst:
            self.player_data["rlv2"]["current"]["player"]["state"] = "WAIT_MOVE"

    def convert_gridZone_req(self, *, battle=False):
        current = self.player_data["rlv2"]["current"]
        cursor = current["player"]["cursor"]
        route = self.request_json.get("route")
        procedural = self.procedural_seed() is not None
        zones = current["map"]["zones"]
        zone_id = str(cursor["zone"])
        if procedural and (zone_id not in zones or not route):
            return self.movement_error()
        zone = zones[zone_id]
        nodes = zone["nodes"]
        if procedural:
            route = [str(node_id) for node_id in route]
            if any(node_id not in nodes for node_id in route):
                return self.movement_error()
            source = cursor["position"]
            origin = self.get_node_idx(source["x"], source["y"]) if source is not None else "0"
            moving = route[-1] != origin
            if moving and route[0] != origin:
                route.insert(0, origin)
            for before, after in zip(route, route[1:]):
                if not self.grid_step(nodes, before, after):
                    return self.movement_error()
            if moving:
                grid = current["module"]
                grid_nodes = grid["gridZone"]["zones"][zone["id"]]["nodes"] if "gridZone" in grid else {}
                for intermediate in route[1:-1]:
                    node = nodes[intermediate]
                    if (node["type"] != GRID_EMPTY or self.node_requires_battle(node)) and (
                        intermediate not in grid_nodes or grid_nodes[intermediate]["state"] not in (1, 2)
                    ):
                        return self.movement_error()
                self.grid_path = route[1:]

        destination = nodes[route[-1]]
        self.request_json["to"] = destination["pos"].copy()
        if battle and not self.request_json.get("stageId") and (stage_id := self.node_stage(destination)) is not None:
            self.request_json["stageId"] = stage_id
        return True

    def grid_step(self, nodes, before, after):
        """Whether one step of a grid walk may go from `before` to `after`."""
        return nodes[after]["pos"].copy() in nodes[before]["next"].copy()

    def rlv2_gridZone_moveAndBattleStart(self):
        if self.convert_gridZone_req(battle=True):
            self.rlv2_moveAndBattleStart()

    def rlv2_gridZone_moveTo(self):
        if self.convert_gridZone_req():
            self.rlv2_moveTo()
