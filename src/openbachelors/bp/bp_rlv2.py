import logging
from enum import Enum
from copy import deepcopy
from random import Random, choice, randint, random, sample
from uuid import uuid4

from fastapi import APIRouter
from fastapi import Request, Response
from fastapi.responses import JSONResponse

from ..const.json_const import true, false, null
from ..const.filepath import (
    CONFIG_JSON,
    VERSION_JSON,
    ROGUELIKE_TOPIC_TABLE,
    CHARACTER_TABLE,
    CHAR_PATCH_TABLE,
    RLV2_DATA,
)
from ..util.const_json_loader import const_json_loader, ConstJson
from ..util.player_data import player_data_decorator, char_id_lst, player_data_template
from ..util.faketime import faketime
from ..util.opening_modes import initialize_opening_roguelike, opening_roguelike_available
from ..util.opening_roguelike import (
    NORMAL_ENDING_TIMES,
    RUN_PROGRESS,
    SAMI_LATE_ENDINGS,
    SARKAZ_ANGEL,
    SARKAZ_IMPECCABLE,
    SARKAZ_LOTUS,
    begin_opening_roguelike_progress,
    claim_opening_roguelike_rewards,
    opening_roguelike_battle_result,
    opening_roguelike_boss_ending,
    opening_roguelike_pending,
    opening_roguelike_theme,
    queue_opening_roguelike_settlement,
    record_opening_roguelike_fact,
    record_opening_roguelike_visit,
    settle_opening_roguelike,
)
from ..util.opening_roguelike_blackflow_hunt import (
    blackflow_hunt_after_battle,
    blackflow_hunt_after_reward,
    blackflow_hunt_offer,
    blackflow_hunt_start,
)
from ..util.opening_roguelike_blackflow_events import BLACKFLOW_SACRIFICE_CONTINUATION, BlackflowEventMixin
from ..util.opening_roguelike_blackflow_treasure import (
    BLACKFLOW_TREASURE, BLACKFLOW_TREASURE_MARK, BLACKFLOW_TREASURE_PRICE, BLACKFLOW_TREASURE_RELIC,
    blackflow_treasure_enabled, place_blackflow_treasure,
)
from ..util.opening_roguelike_blackflow_report import blackflow_battle_facts, blackflow_frostcrystal_defeat
from ..util.opening_roguelike_blackflow_passive_scrap import (
    passive_battle_reward, passive_landing, passive_sale,
)
from ..util.opening_roguelike_blackflow_seeds import (
    BLACKFLOW_SCRAP_SHOP, apply_blackflow_goods, consume_blackflow_legacy, place_blackflow_scrap_shop,
)
from ..util.opening_roguelike_blackflow_shop import (
    blackflow_scrap_shop_event, identify_at_blackflow_scrap_shop, save_blackflow_scrap_shop,
)
from ..util.opening_roguelike_blackflow_scrap import (
    BLACKFLOW_INFORMANT_POOL,
    BLACKFLOW_SCRAP,
    BLACKFLOW_MOSS_BALL,
    BLACKFLOW_STARTING_SCRAP,
    BLACKFLOW_SUPPORTED_SCRAPS,
    BLACKFLOW_TRADE_CAPACITY,
    BLACKFLOW_TRADE_GIFT_BANDS,
    BLACKFLOW_WHEEL,
    BLACKFLOW_WHEEL_PRICE,
    PIONEER_BANDS,
    PIONEER_START_ITEMS,
    PIONEER_START_POOLS,
    PIONEER_ZONE_POOL,
    add_blackflow_scrap,
    blackflow_scrap_capacity,
    blackflow_scrap_progress,
    blackflow_selected_band,
    can_add_blackflow_scraps,
    change_blackflow_vehicle,
    current_blackflow_scrap,
    discard_blackflow_scrap,
    expire_zone_vehicles,
    informant_scrap_draw,
    migrate_blackflow_use_counts,
    new_blackflow_scrap,
    pioneer_scrap_draw,
    walk_blackflow_vehicle,
)
from ..util.opening_roguelike_blackflow_scrap_sale import (
    blackflow_scrap_sale_price,
    blackflow_trade_bonus,
    quote_blackflow_scrap_sale,
)
from ..util.opening_roguelike_blackflow_refresh import (
    BLACKFLOW_REFRESH,
    BLACKFLOW_REFRESH_RULE,
    blackflow_merchant_surcharge,
)
from ..util.opening_roguelike_medals import opening_roguelike_medal_squad
from ..util.opening_roguelike_shop_event import as_battle_shop, is_shop_event, shop_content
from ..util.opening_roguelike_shop_refresh import shop_refresh_fields, shop_refresh_goods, shop_refresh_quote
from ..util.opening_roguelike_blackflow_vehicle import (
    blackflow_vehicle_landing,
    blackflow_vehicle_spend,
)
from ..util.opening_roguelike_blackflow_vision import (
    BLACKFLOW_FOG,
    FOG_BAND,
    FOG_RELIC,
    blackflow_fog_reward,
    blackflow_natural_reveal,
    blackflow_random_reveal,
    hide_blackflow_floor,
)
from ..util.opening_roguelike_blackflow_weather import (
    BLACKFLOW_NEW_LAND_VERSION,
    BLACKFLOW_WEATHER,
    WEATHER_CLEAR_RELICS,
    WEATHER_CLEAR_STEPS,
    WEATHER_FOG,
    WEATHER_MIN_GRADE,
    WEATHER_STORAGE,
    apply_blackflow_weather_step,
    blackflow_weather_clear,
    blackflow_weather_effect,
    blackflow_weather_module,
    blackflow_weather_plan,
    blackflow_weather_reveal,
    blackflow_weather_victory,
    restore_blackflow_weather_visibility,
    blackflow_weather_relics,
    blackflow_weather_sale_site,
    warehouse_sale_quote,
    warehouse_shop_effect,
    warehouse_shop_stock,
)
from ..util.opening_roguelike_blackflow_expedition import (
    EXPEDITION_CHOICE,
    EXPEDITION_FLOOR,
    EXPEDITION_RELIC,
    blackflow_expedition_depart,
    blackflow_expedition_pending,
    blackflow_expedition_return,
    blackflow_expedition_route,
)
from ..util import opening_roguelike_blackflow_sun as sun_route
from ..util.opening_roguelike_blackflow import (
    BLACKFLOW_ALT_CHOICE,
    BLACKFLOW_ALT_ENDING,
    BLACKFLOW_ALT_STAGE,
    BLACKFLOW_BETA,
    BLACKFLOW_CHOICES,
    BLACKFLOW_DEFAULT_ENDING,
    BLACKFLOW_DEFAULT_STAGE,
    BLACKFLOW_ALPHA,
    BLACKFLOW_EXPEDITION,
    BLACKFLOW_FACT_VERSION,
    BLACKFLOW_LIGHT,
    BLACKFLOW_RULES,
    BLACKFLOW_SCENE,
    BLACKFLOW_SCENES,
    BLACKFLOW_SCOUT,
    BLACKFLOW_SCOUT_CHOICES,
    BLACKFLOW_SCOUT_CLOSE,
    BLACKFLOW_SCOUT_REST,
    BLACKFLOW_STEPS,
    BLACKFLOW_STORY,
    BLACKFLOW_STORY_HIDDEN,
    SUN_BUTTON_SCENES,
    SUN_FINAL_SCENES,
    SUN_PRAYER_CHOICES,
    add_blackflow_scout,
    blackflow_fact_version,
    purchase_batch,
    add_blackflow_extras,
    add_blackflow_sun_exit,
    add_blackflow_sun_island,
    blackflow_choice_pending,
    blackflow_light_nodes,
    client_choice_preview,
    blackflow_route_unlocked,
    blackflow_truth_marked,
    has_blackflow_beta,
    mark_blackflow_truth,
    prepare_blackflow_floor,
)
from ..util.opening_roguelike_challenge import (
    BATTLE_NODES,
    CHALLENGE_STARTING_RELICS,
    PHANTOM_ENCOUNTERS,
    SAMI_GUARD,
    SAMI_INVESTIGATION_MARKERS,
    SAMI_MERCHANT,
    SAMI_MERCHANT_GOBLET,
    SAMI_MERCHANT_LANCE,
    SAMI_TRAVELER,
    WATER_PERCEPTION,
    YAN_COPPERS,
    opening_challenge_experience,
    opening_challenge_init,
    opening_challenge_is_unlocked,
    opening_challenge_levels,
    opening_challenge_node_rewards,
    opening_challenge_variant,
)
from ..util.opening_roguelike_challenge_map import (
    REST,
    SACRIFICE,
    SAMI_GUARD_BOSS,
    SAMI_INVESTIGATION_ENDING,
    apply_investigation_floor,
    investigation_scene,
    investigation_scene_choices,
)
from ..util.opening_roguelike_items import (
    BLACKFLOW_BAND_RELICS_UNLOCKED,
    BLACKFLOW_BANK_CUP,
    BLACKFLOW_BANK_CUP_UNLOCKED,
    BLACKFLOW_GROUND_ARMOR_UNLOCKED,
    BLACKFLOW_SILVER_SEAL_UNLOCKED,
    BLACKFLOW_SMALL_GIFT,
    BLACKFLOW_SMALL_GIFT_DRAW_COUNT,
    BLACKFLOW_SMALL_GIFT_POOL,
    BLACKFLOW_SMALL_GIFT_PRICE,
    BLACKFLOW_SMALL_GIFT_UNLOCKED,
    STARTING_PROFESSIONS,
    apply_immediate_relic,
    apply_run_resource,
    available_run_relics,
    blackflow_band_relics_eligible,
    blackflow_ground_armor_eligible,
    blackflow_small_gift_candidates,
    blackflow_small_gift_unlock,
    immediate_reward_tickets,
    life_after_battle,
    opening_battle_rewards,
    run_relic_buffs,
    starting_roguelike_property,
)
from ..util.opening_roguelike_band_unlock import opening_roguelike_band_unlocked, silver_seal_recorded
from ..util.opening_roguelike_recruit import (
    char_form_professions,
    extra_temp_rarities,
    mark_relic_spent,
    opening_extra_shop_pools,
    opening_initial_recruit,
    opening_obtainable,
    opening_recruit_char_buffs,
    opening_squad_buffs,
    opening_squad_direct_rules,
    opening_squad_initial_tickets,
    opening_squad_random_direct_rules,
    opening_squad_shop_ticket,
    opening_ticket_traits,
    opening_troop_promotion_slot,
    opening_troop_promotions,
    quote_opening_recruits,
    refresh_opening_recruit_quotes,
    roll_squad_random_direct,
    spend_recruit_once_relics,
)
from ..util import opening_roguelike_sami as sami_route
from ..util import opening_roguelike_sami_collapse as collapse_rules
from ..util import opening_roguelike_sami_foresight as foresight_rules
from ..util import opening_roguelike_sami_totem as totem_rules
from ..util.opening_roguelike_sami_merchant import (
    SAMI_MERCHANT_WISH,
    sami_merchant_chest_gold,
    sami_merchant_wish_relic,
)
from ..util.opening_roguelike_sami_traveler import SAMI_TRAVELER_START_GROUP, SAMI_TRAVELER_TICKET
from ..util import opening_roguelike_sami_eternity as eternity_route
from ..util import opening_roguelike_sarkaz as sarkaz_route
from ..util import opening_roguelike_sarkaz_angel as angel_route
from ..util import opening_roguelike_sarkaz_impeccable as impeccable_route
from ..util import opening_roguelike_sarkaz_inspiration as inspiration_route
from ..util import opening_roguelike_sarkaz_lotus as lotus_route
from ..util import opening_roguelike_sarkaz_refresh as refresh_route
from ..util import opening_roguelike_sarkaz_thorn as thorn_route
from ..util.opening_roguelike_sami_abyss import (
    sami_abyss_after_urgent,
    sami_abyss_choice,
    sami_abyss_choices,
    sami_abyss_eligible,
    sami_abyss_floor,
    sami_abyss_ready,
    sami_abyss_roadnet_group,
)
from ..util.opening_roguelike_sami_endings import sami_ending_destination, sami_eternity_eligible
from ..util.opening_roguelike_blackflow_endings import (
    BLACKFLOW_ENDINGS,
    BLACKFLOW_ENDING_DESTINATIONS,
    BLACKFLOW_ENDING_FLOOR,
    BLACKFLOW_ENDING_STEPS,
    blackflow_ending_destination,
    blackflow_ending_floor,
    select_blackflow_ending_marker,
)
from ..util.opening_mission import copy_mission_state
from ..util.opening_roguelike_map import (
    GRID_EMPTY,
    available_stages,
    build_opening_floor,
    opening_grid_floor,
    stage_choices,
)
from ..util.opening_roguelike_mizuki_endings import (
    MEMORIES,
    MIZUKI_ASCENSION,
    mizuki_ascension_continues,
    mizuki_ascension_effect,
    mizuki_ascension_floor,
    mizuki_ascension_lamp_gain,
    mizuki_ascension_route,
)
from ..util.opening_roguelike_mizuki_knight import (
    GRACE83,
    KNIGHT_JOIN_CHOICE,
    KNIGHT_JOIN_SCENE,
    KNIGHT_SCENE,
    MIZUKI_KNIGHT,
    mizuki_knight_acknowledge,
    mizuki_knight_activation,
    mizuki_knight_bind,
    mizuki_knight_choices,
    mizuki_knight_route,
)
from ..util.opening_roguelike_phantom_ending import (
    PHANTOM_SILENCE,
    PHANTOM_SILENCE_STAGE_FLOORS,
    phantom_silence_battle,
    phantom_silence_choices,
    phantom_silence_continues,
    phantom_silence_eligible,
    phantom_silence_floor,
    phantom_silence_reward,
)
from ..util.opening_roguelike_mizuki_battle import (
    DICE_ITEM,
    LAYER_BATTLES,
    battle_journal,
    battle_layer_buffs,
    count_layer_battle,
    extra_battle_relic,
    issued_battle_dice,
    spent_battle_dice,
)
from ..util.opening_roguelike_phantom_mizuki_squads import squad_buff_fields
from ..util.opening_roguelike_mizuki_mission import MissionRoute, install_mission_refresh
from ..util.opening_roguelike_blackflow_employ import DISCOUNT_KEY, EMPLOY, EmployRoute
from ..util.opening_roguelike_node_scenes import NodeSceneRoute
from ..util.opening_roguelike_nodes import (
    NODE_CONTENT, NODE_HOSTS, NODE_KINDS, host_kind, normal_run, retype_zone_node,
)
from ..util.opening_roguelike_side_route import (
    move_edge,
    route_cost_delta,
    route_item_count,
    route_toll,
    spend_route_item,
    unused_fragments,
)
# Imported after the shared contents so that they take their placement rows first.
from ..util import opening_roguelike_sarkaz_portal as portal_route
from ..util.opening_roguelike_route import STORY, THEME_ROUTE, put_scene, route_scene
from ..util.opening_roguelike_scene import (
    DOLL_CHOICE,
    INCIDENT,
    PHANTOM_DEFAULT_STAGE,
    PHANTOM_DOLL_STAGE,
    PHANTOM_FINALE,
    SCENE_CHOICES,
    build_opening_scene,
    client_reward_preview,
)
from ..util.opening_roguelike_month_team import (
    MONTH_TEAM,
    install_opening_month_team_chars,
    opening_month_team_init,
    opening_month_team_pending,
    opening_month_team_promotion_slot,
    opening_month_team_promotions,
    opening_month_team_relic,
    opening_month_team_tickets,
    record_opening_month_team_battle,
)
from ..util.opening_roguelike_theme_routes import (
    BISHOP,
    HEART,
    INVITATION,
    STAND_IN,
    THEME_ROUTES,
    WATER_ASCENSION_SCENES,
    WATER_RESEARCH_SCENE,
    WATER_REROLL_AVAILABLE,
    WATER_SELF_REVIEW,
    apply_water_mutation,
    build_mizuki_ascension_scene,
    can_continue_ending,
    change_water_lamp,
    has_route_relic,
    initialize_theme_route,
    initialize_water,
    mizuki_ascension_state,
    settle_water_perception_lamp,
    theme_floor_route,
    water_battle_dice_buffs,
    water_dice_definition,
    water_dice_result,
    water_mutation,
)
from ..util.opening_roguelike_meta import (
    BLACKFLOW_EYE,
    BLACKFLOW_FOREHEAD,
    BLACKFLOW_LIFE_GAME,
    BLACKFLOW_SPINE,
    BLACKFLOW_WINGS,
    RUN_TALENTS,
    apply_blackflow_squad_battle_reward,
    apply_blackflow_zone_change,
    apply_opening_roguelike_talents,
    blackflow_extra_shop_slots,
    blackflow_starting_seeds,
    has_opening_blackflow_life_game_node,
    has_opening_roguelike_talents,
    opening_blackflow_life_game_snapshot,
    opening_roguelike_shop_bank,
    opening_roguelike_talent_ids,
    opening_roguelike_talent_buffs,
)
from ..util.opening_roguelike_blackflow_residents import (
    BLACKFLOW_RESIDENTS,
    RESIDENT_STRONGHOLD_CLEAR,
    accept_resident_battle,
    blackflow_resident_replay_sources,
    finish_resident_reward,
    initialize_blackflow_residents,
    is_roaming_resident,
    migrate_blackflow_residents,
    pending_resident_reward,
    resident_battle_rewards,
    seed_blackflow_resident_entry,
    seed_blackflow_resident_floor_four,
    seed_blackflow_residents,
)
from ..util.opening_roguelike_month_mission import (
    BLACKFLOW_ACTIVE_TOOL_SHELF,
    start_opening_roguelike_month_missions,
)
from ..util.opening_roguelike_yan import SKY_SHOP, SMOKE, YanOpeningRoute
from ..util.opening_roguelike_yan_refresh import (
    YAN_REFRESH,
    YAN_REFRESH_RULE,
    YAN_REFRESH_TALENT,
    spend_yan_kit,
    yan_kit_count,
    yan_refresh_enabled,
    yan_refresh_surcharge,
)
from ..util.opening_roguelike_yan_copper import INVESTIGATION_BAG, initialize_yan_copper_bag
from ..util.opening_roguelike_yan_stash import STASH_STATE
from ..util.opening_roguelike_progress import (
    opening_roguelike_band,
    opening_roguelike_grade_available,
    opening_roguelike_init,
)
from ..util.helper import (
    get_char_num_id,
    get_friend_uid_from_assist_lst_idx,
)
from ..util.battle_log_logger import log_battle_log_if_necessary
from ..util.assist_ext import build_assist_char_obj, profession_assist_lst_dict, profession_lst

router = APIRouter()
logger = logging.getLogger(__name__)
BATTLE_ID = "00000000-0000-0000-0000-000000000000"
BLACKFLOW_STORAGE_WEATHER = "blackflowStorageWeather"
BLACKFLOW_HUNT = "blackflowHunt"
BLACKFLOW_SCRAP_REPLAY_SLOT_LIMIT = 4096
BLACKFLOW_P01_REPLAY_VEHICLES = {"rogue_6_scrap_M_01", "rogue_6_scrap_M_15"}
BLACKFLOW_RANDOM_RECRUIT_GROUP = "recruit_group_random"
BLACKFLOW_RANDOM_RECRUIT_POOLS = (
    ("pioneer", "warrior", "tank", "special"),
    ("sniper", "caster", "medic", "support"),
)
SAMI_MERCHANT_WISH_BINDING = "samiMerchantWish"
THEME_ROUTE_HANDLERS = {route.THEME: route for route in (sami_route, sarkaz_route)}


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
ACTIVE_TOOL_SHELVES = "activeToolShelves"
ACTIVE_TOOL_PRICE = 8
BLACKFLOW_SHOP_PRICES = "shopPrices"
BLACKFLOW_RELIC_PRICE = {"NORMAL": 8, "RARE": 12, "SUPER_RARE": 16}
# Local approximation of observed first-shelf averages: floor 1 holds one support item plus a second at this
# chance, floors 2-3 hold one at the other chance, deeper floors none.
ACTIVE_TOOL_SECOND_CHANCE = 0.16
ACTIVE_TOOL_SPARSE_CHANCE = 0.21
ACTIVE_TOOL_SPARSE_FLOORS = (2, 3)


def active_tool_count(floor, roll):
    """How many support items a merchant shelf of this floor holds; roll() returns a float in [0, 1)."""
    if floor == 1:
        return 1 + (roll() < ACTIVE_TOOL_SECOND_CHANCE)
    return int(floor in ACTIVE_TOOL_SPARSE_FLOORS and roll() < ACTIVE_TOOL_SPARSE_CHANCE)


class Rlv2BasicManager:
    def __init__(self, player_data, theme_id, request_json, response):
        self.player_data = player_data
        self.theme_id = theme_id
        self.request_json = request_json
        self.response = response
        self.grid_path = ()
        self.replay_delta = None

    def rlv2_createGame(self):
        mode = self.request_json["mode"]
        mode_grade = self.request_json["modeGrade"]

        roguelike_topic_table = const_json_loader[ROGUELIKE_TOPIC_TABLE]

        detail = roguelike_topic_table["details"][self.theme_id]
        predefined_id = self.request_json.get("predefinedId") or None
        team = None
        if self.player_data.is_opening:
            if mode == MONTH_TEAM:
                team = detail["monthSquad"][predefined_id]
                init_obj = opening_month_team_init(detail, predefined_id, mode_grade)
            elif mode == "CHALLENGE":
                init_obj = opening_challenge_init(detail, mode_grade, predefined_id)
            else:
                init_obj = opening_roguelike_init(detail, mode, mode_grade)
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

        for ending_id, ending_obj in roguelike_topic_table["details"][self.theme_id][
            "endings"
        ]:
            break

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
            if mode == "CHALLENGE" and predefined_id in (SAMI_MERCHANT, SAMI_TRAVELER):
                key, version = SAMI_INVESTIGATION_MARKERS[predefined_id]
                progress[key] = version
            levels = opening_challenge_levels(detail, {**game, "theme": self.theme_id}, progress)
            rlv2_obj["player"]["property"] = starting_roguelike_property(
                init_obj, levels or detail["detailConst"]["playerLevelTable"]
            )
            rlv2_obj["buff"]["tmpHP"] = 0
            apply_opening_roguelike_talents(self.player_data, self.theme_id, rlv2_obj)
            seed = uuid4().hex
            if mode == "CHALLENGE":
                seed = f"{seed}:{predefined_id}:{init_obj['predefinedStyle'] or ''}"
            progress["map_seed"] = seed
            if self.theme_id == "rogue_1":
                record = self.player_data["rlv2"]["outer"][self.theme_id]["record"]
                endings = record["endingCnt"]
                normal = {ending: count for ending, count in endings["NORMAL"]} if "NORMAL" in endings else {}
                history = {"endingCnt": {"NORMAL": normal}}
                if phantom_silence_eligible({**game, "theme": self.theme_id}, history):
                    progress[PHANTOM_SILENCE] = True
            if self.theme_id == "rogue_2":
                record = self.player_data["rlv2"]["outer"][self.theme_id]["record"]
                mode_config = {**game, "theme": self.theme_id}
                if ascension := mizuki_ascension_route(mode_config, record):
                    progress[MIZUKI_ASCENSION] = ascension
                if knight := mizuki_knight_route(mode_config, record):
                    progress[MIZUKI_KNIGHT] = knight
            if self.theme_id == "rogue_6" and mode == MONTH_TEAM:
                # Only new monthly runs get a finite grid. Keep existing saves on their previous layout.
                progress[BLACKFLOW_RULES] = {"betaUnlocked": False, "layoutVersion": 2}
                progress[BLACKFLOW_HUNT] = {"version": 2}
            if self.theme_id == "rogue_6" and mode == "NORMAL" and predefined_id is None:
                game["theme"] = self.theme_id
                progress[BLACKFLOW_RULES] = {
                    "layoutVersion": 2, "eventNodes": 1, "initialSupport": True, "eventFootVersion": 4,
                }
                progress[BLACKFLOW_RULES]["initialRecruitGroups"] = True
                progress[BLACKFLOW_RULES][BLACKFLOW_NEW_LAND_VERSION] = 1
                progress[BLACKFLOW_RULES][BLACKFLOW_SACRIFICE_CONTINUATION] = 1
                progress[BLACKFLOW_RULES][BLACKFLOW_TREASURE] = 1
                progress[BLACKFLOW_RULES][BLACKFLOW_INFORMANT_POOL] = 1
                initialize_blackflow_residents(progress, game, entry_version=1, floor_four_version=1)
                progress[BLACKFLOW_HUNT] = {"version": 2}
                progress[BLACKFLOW_RULES][BLACKFLOW_SHOP_PRICES] = 1
                if mode_grade == 2:
                    progress[BLACKFLOW_STORAGE_WEATHER] = {"version": 1}
                progress[BLACKFLOW_RULES][BLACKFLOW_ACTIVE_TOOL_SHELF] = 1
                progress[BLACKFLOW_RULES][BLACKFLOW_FACT_VERSION] = 1
                outer = self.player_data["rlv2"]["outer"][self.theme_id]
                history = outer["record"].copy()
                if blackflow_ground_armor_eligible(detail, history):
                    progress[BLACKFLOW_RULES][BLACKFLOW_GROUND_ARMOR_UNLOCKED] = True
                if band_relics := blackflow_band_relics_eligible(detail, history):
                    progress[BLACKFLOW_RULES][BLACKFLOW_BAND_RELICS_UNLOCKED] = band_relics
                if small_gift := blackflow_small_gift_unlock(detail, history):
                    progress[BLACKFLOW_RULES][BLACKFLOW_SMALL_GIFT_UNLOCKED] = small_gift
                bank_rewards = outer["bank"]["reward"] if "bank" in outer else {}
                if "bank_reward_4" in bank_rewards and bank_rewards["bank_reward_4"]:
                    progress[BLACKFLOW_BANK_CUP_UNLOCKED] = True
                progress[BLACKFLOW_RULES][BLACKFLOW_SILVER_SEAL_UNLOCKED] = silver_seal_recorded(
                    self.player_data.extra_save.save_obj, detail,
                )
                progress[BLACKFLOW_LIFE_GAME] = opening_blackflow_life_game_snapshot(
                    outer["buff"]["unlocked"], mode_grade,
                )
                record = outer["record"]
                mode_counts = record["modeCnt"] if "modeCnt" in record else {}
                endings = record["endingCnt"] if "endingCnt" in record else {}
                normal = endings["NORMAL"] if "NORMAL" in endings else {}
                # Older archives may only retain a completed ending as proof of exploration.
                explored = ("NORMAL" in mode_counts and mode_counts["NORMAL"] > 0) or any(
                    ending in normal and normal[ending] > 0 for ending, _ in detail["endings"]
                )
                if not explored and BLACKFLOW_RANDOM_RECRUIT_GROUP in init_recruit_group_lst:
                    init_recruit_group_lst.remove(BLACKFLOW_RANDOM_RECRUIT_GROUP)
                consume_blackflow_legacy(rlv2_obj, progress, record)
                cleared_default = BLACKFLOW_DEFAULT_ENDING in normal and normal[BLACKFLOW_DEFAULT_ENDING] > 0
                expedition = blackflow_expedition_route(
                    game, cleared_default=cleared_default,
                    has_eye=has_opening_blackflow_life_game_node(progress, BLACKFLOW_EYE),
                    blackflow_v2=True,
                )
                if expedition is not None:
                    progress[BLACKFLOW_EXPEDITION] = expedition
                times = self.player_data.extra_save.save_obj.get(NORMAL_ENDING_TIMES, {}).get(self.theme_id, {})
                sun = sun_route.blackflow_sun_route(
                    game, times,
                    enroll_time=detail["enrolls"]["rogue_6_enroll_1"]["enrollTime"],
                )
                if sun is not None:
                    progress[sun_route.BLACKFLOW_SUN] = sun
            if team is not None:
                rlv2_obj["player"]["pending"] = opening_month_team_pending(
                    self.theme_id, team, init_obj, init_band_relic_dict
                )
            if (
                self.theme_id in THEME_ROUTE_HANDLERS and mode == "NORMAL" and mode_grade == 0
                and not game["predefined"]
            ):
                route = THEME_ROUTE_HANDLERS[self.theme_id]
                outer = self.player_data["rlv2"]["outer"][self.theme_id]
                record = outer["record"]
                endings = record["endingCnt"] if "endingCnt" in record else {}
                normal = endings["NORMAL"] if "NORMAL" in endings else {}
                available = route.DEFAULT_ENDING in normal and normal[route.DEFAULT_ENDING] > 0
                if route is sami_route:
                    talents = outer["buff"]["unlocked"]
                    available = available and route.TALENT in talents and bool(talents[route.TALENT])
                progress[THEME_ROUTE] = available
                route.initialize(rlv2_obj)
            if self.theme_id == "rogue_4":
                self.init_fragment_module(rlv2_obj)

        self.player_data["rlv2"]["current"] = rlv2_obj
        if self.player_data.is_opening and mode == "CHALLENGE":
            current = self.player_data["rlv2"]["current"]
            for relic_id in CHALLENGE_STARTING_RELICS[predefined_id]:
                self.add_run_relic(relic_id)
            if predefined_id == YAN_COPPERS:
                initialize_yan_copper_bag(current, INVESTIGATION_BAG)

    def rlv2_giveUpGame(self):
        if self.player_data.is_opening:
            queue_opening_roguelike_settlement(self.player_data)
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
        return not opening_roguelike_band_unlocked(
            self.player_data, self.theme_id, opening_roguelike_theme(self.theme_id), band_id,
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
            theme = opening_roguelike_theme(self.theme_id)
            progress["band"] = opening_roguelike_band(theme, init_band_relic)
            self.add_opening_squad_characters(theme, init_band_relic)

        pending_lst.pop(0)
        current = self.player_data["rlv2"]["current"]
        if self.player_data.is_opening and current["game"]["mode"] == MONTH_TEAM and pending_lst:
            extra = opening_squad_initial_tickets(theme, (init_band_relic,))
            pending_lst[0]["content"]["initRecruit"]["tickets"] = [
                self.add_run_ticket(ticket, "initial")
                for ticket in (*opening_month_team_tickets(self.theme_id), *extra)
            ]
        current["player"]["pending"] = pending_lst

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
            progress = self.player_data.extra_save.save_obj.get(RUN_PROGRESS)
            if key == SAMI_TRAVELER_START_GROUP and opening_challenge_variant(current["game"], progress) == SAMI_TRAVELER:
                tickets = (SAMI_TRAVELER_TICKET, SAMI_TRAVELER_TICKET)
            elif (
                self.theme_id == "rogue_6" and key == BLACKFLOW_RANDOM_RECRUIT_GROUP
                and progress is not None and progress.get(BLACKFLOW_RULES, {}).get("initialRecruitGroups")
            ):
                frontline, ranged = BLACKFLOW_RANDOM_RECRUIT_POOLS
                tickets = (
                    f"rogue_6_recruit_ticket_{choice(frontline + ranged)}_vip",
                    f"rogue_6_recruit_ticket_{choice(frontline)}",
                    f"rogue_6_recruit_ticket_{choice(ranged)}",
                )
            else:
                professions = STARTING_PROFESSIONS.get(key)
                if professions is None:
                    valid = [profession.lower() for _, profession in profession_lst]
                    professions = sample(valid, 2 if key.startswith("recruit_group_m") else 3)
                tickets = tuple(f"{self.theme_id}_recruit_ticket_{profession}" for profession in professions)
            theme = opening_roguelike_theme(self.theme_id)
            held = (item["id"] for _, item in current["inventory"]["relic"])
            extra = opening_squad_initial_tickets(theme, held)
            pending_lst[1]["content"]["initRecruit"]["tickets"] = [
                self.add_run_ticket(ticket_id, "initial") for ticket_id in (*tickets, *extra)
            ]

        pending_lst.pop(0)
        self.player_data["rlv2"]["current"]["player"]["pending"] = pending_lst

    class NodeType(Enum):
        BATTLE = 1
        ELITE_BATTLE = 2
        BOSS_BATTLE = 4
        SHOP = 8
        DUEL = 262144

    theme_id_node_type_dict = ConstJson(
        {
            "rogue_1": {
                NodeType.BATTLE: 1,
                NodeType.ELITE_BATTLE: 2,
                NodeType.BOSS_BATTLE: 4,
                NodeType.SHOP: 8,
            },
            "rogue_2": {
                NodeType.BATTLE: 1,
                NodeType.ELITE_BATTLE: 2,
                NodeType.BOSS_BATTLE: 4,
                NodeType.SHOP: 4096,
            },
            "rogue_3": {
                NodeType.BATTLE: 1,
                NodeType.ELITE_BATTLE: 2,
                NodeType.BOSS_BATTLE: 4,
                NodeType.SHOP: 4096,
            },
            "rogue_4": {
                NodeType.BATTLE: 1,
                NodeType.ELITE_BATTLE: 2,
                NodeType.BOSS_BATTLE: 4,
                NodeType.SHOP: 4096,
                NodeType.DUEL: 262144,
            },
        }
    )

    def get_node_type_int(self, theme_id, node_type):
        if theme_id not in self.theme_id_node_type_dict:
            theme_id = "rogue_4"

        if node_type not in self.theme_id_node_type_dict[theme_id]:
            return -1

        return self.theme_id_node_type_dict[theme_id][node_type]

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

        roguelike_topic_table = const_json_loader[ROGUELIKE_TOPIC_TABLE]

        for stage_id, stage_obj in roguelike_topic_table["details"][self.theme_id][
            "stages"
        ]:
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
                return THEME_ROUTE_HANDLERS.get(self.theme_id)

    def add_procedural_floor(self, floor, seed):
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
        finale = self.phantom_finale(current) if PHANTOM_FINALE in progress else None
        floor_route = theme_floor_route(current, progress, floor, finale)
        zone = build_opening_floor(
            self.theme_id, index, floor, seed, self.get_node_idx, types,
            finale=finale, doll_scene=progress.get(PHANTOM_FINALE, False),
            route=floor_route,
            blackflow_v2=progress.get(BLACKFLOW_RULES, {}).get("layoutVersion") == 2,
        )
        if floor_route and "zoneId" in floor_route:
            zone["id"] = floor_route["zoneId"]
        if route := self.active_theme_route():
            route.shape_floor(zone, floor, self.get_node_idx, types["boss"], progress[THEME_ROUTE])
        if current["game"]["mode"] == "CHALLENGE":
            types["empty"] = GRID_EMPTY
            apply_investigation_floor(
                self.theme_id, current["game"], zone, floor, seed, self.get_node_idx, types, progress=progress,
            )
        zone = self.prepare_procedural_floor(zone, floor, types)
        self.place_floor_nodes(zone, floor)
        if delta := route_cost_delta(current["game"], self.theme_id):
            current["map"]["verticalCostDelta"] = delta
        current["map"]["zones"][str(index)] = zone
        if self.theme_id == "rogue_6" and "gridZone" in current["module"]:
            grid = current["module"]["gridZone"]
            grid["zones"][zone["id"]] = opening_grid_floor(zone["nodes"])
            if BLACKFLOW_RESIDENTS in progress:
                self.place_blackflow_residents(zone, floor, seed, progress, grid["zones"][zone["id"]]["nodes"])
            if BLACKFLOW_RULES in progress:
                if floor == BLACKFLOW_ENDING_FLOOR and blackflow_ending_destination(progress):
                    grid["stepRemain"] = BLACKFLOW_ENDING_STEPS
                else:
                    grid["stepRemain"] = BLACKFLOW_STEPS[floor]
                grid["needConfirmStepZero"] = false

    def prepare_procedural_floor(self, zone, floor, types):
        return zone

    def place_floor_nodes(self, zone, floor):
        pass

    def rlv2_finishEvent(self):
        current = self.player_data["rlv2"]["current"]
        if self.player_data.is_opening and len(current["map"]["zones"]):
            return False
        if (
            self.player_data.is_opening and current["game"]["mode"] == MONTH_TEAM
            and not self.finish_opening_month_team_setup(current)
        ):
            return False
        if self.player_data.is_opening and current["game"]["mode"] == "CHALLENGE":
            pending = current["player"]["pending"]
            if len(pending) and pending[0]["type"] in ("GAME_INIT_RELIC", "GAME_INIT_RECRUIT_SET"):
                self.response.update(result=1, error="Finish the investigation setup first")
                return False
        if seed := self.procedural_seed():
            if self.theme_id in ("rogue_1", "rogue_2"):
                progress = self.player_data.extra_save.save_obj[RUN_PROGRESS]
                record = self.player_data["rlv2"]["outer"][self.theme_id]["record"].copy()
                if self.theme_id == "rogue_1":
                    normal = record.get("endingCnt", {}).get("NORMAL", {})
                    progress[PHANTOM_FINALE] = (
                        opening_challenge_variant(current["game"]) != PHANTOM_ENCOUNTERS
                        and normal.get("ro_ending_1", 0) > 0
                    )
                initialize_theme_route(self.theme_id, current, record, progress)
            self.add_procedural_floor(1, seed)
        else:
            current["map"]["zones"] = self.create_simple_map()

        current["player"]["state"] = "WAIT_MOVE"
        current["player"]["pending"] = []
        current["player"]["cursor"]["zone"] = self.get_zone_idx(0)
        if self.player_data.is_opening:
            record_opening_roguelike_fact(self.player_data, "floor_enter", floor=1)
        return True

    def phantom_finale(self, current):
        if current["player"]["toEnding"] == "ro_ending_2":
            item_id = opening_roguelike_theme(self.theme_id)["choices"][DOLL_CHOICE][
                "displayData"
            ]["itemId"]
            if any(item["id"] == item_id for _, item in current["inventory"]["relic"]):
                return PHANTOM_DOLL_STAGE
        return PHANTOM_DEFAULT_STAGE

    def finish_opening_month_team_setup(self, current):
        if len(current["map"]["zones"]):
            return False
        pending = current["player"]["pending"].copy()
        if not pending or pending[0]["type"] == "GAME_INIT_RECRUIT":
            return True
        head = pending[0]
        if head["type"] == "GAME_INIT_TEAM":
            install_opening_month_team_chars(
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

    def get_good_lst(self):
        if self.player_data.is_opening:
            current = self.player_data["rlv2"]["current"]
            theme = opening_roguelike_theme(self.theme_id)
            progress = self.player_data.extra_save.save_obj.get(RUN_PROGRESS, {})
            rules = progress.get(BLACKFLOW_RULES, {})
            relics = available_run_relics(
                theme, current["inventory"], troop=current["troop"],
                grade=self.blackflow_relic_grade(current) if self.theme_id == "rogue_6" else None,
                bank_cup_unlocked=progress.get(BLACKFLOW_BANK_CUP_UNLOCKED, False),
                ground_armor_unlocked=rules.get(BLACKFLOW_GROUND_ARMOR_UNLOCKED, False),
                band_relics_unlocked=rules.get(BLACKFLOW_BAND_RELICS_UNLOCKED, ()),
                silver_seal_unlocked=rules.get(BLACKFLOW_SILVER_SEAL_UNLOCKED, False),
            )
            characters = const_json_loader[CHARACTER_TABLE]
            recruited = {char["charId"] for _, char in current["troop"]["chars"]}
            available_professions = {
                characters[char["charId"]]["profession"].lower()
                for _, char in self.player_data["troop"]["chars"] if char["charId"] not in recruited
            }
            tickets = [
                (f"{self.theme_id}_recruit_ticket_{profession}", 3)
                for profession in sorted(available_professions)
            ]
            repriced = self.theme_id == "rogue_6" and bool(rules.get(BLACKFLOW_SHOP_PRICES))
            relic_price = BLACKFLOW_RELIC_PRICE if repriced else {"NORMAL": 4, "RARE": 6, "SUPER_RARE": 8}
            offers = sample(tickets, min(3, len(tickets)))
            template = player_data_template["troop"]["chars"]
            temporary_available = any(
                characters[char_id]["rarity"] == "TIER_6" and char_id not in recruited
                and opening_obtainable(char_id) and str(get_char_num_id(char_id)) in template
                for _, char_id in char_id_lst
            )
            replaced = min(1, len(offers) - 1)
            shelf_args = (theme, current["inventory"], len(offers), available_professions)
            squad_ticket = opening_squad_shop_ticket(
                *shelf_args, [item_id for index, (item_id, _) in enumerate(offers) if index != replaced],
                temporary_available=temporary_available,
            )
            if squad_ticket is not None:
                offers[replaced] = (squad_ticket, 3)
            outer = self.player_data["rlv2"]["outer"][self.theme_id]
            default_extra = f"{self.theme_id}_upgrade_ticket_all"
            for pool in opening_extra_shop_pools(theme, outer["bank"]) if "bank" in outer else ():
                extra_ticket = opening_squad_shop_ticket(
                    theme, current["inventory"], 1, available_professions, [item_id for item_id, _ in offers],
                    temporary_available=temporary_available, pool=pool,
                )
                if extra_ticket is None and default_extra in theme["upgradeTickets"]:
                    extra_ticket = default_extra
                if extra_ticket is not None:
                    offers.append((extra_ticket, 3))
            if (
                self.theme_id == "rogue_6" and blackflow_treasure_enabled(current, progress)
                and self.node_type_name(self.get_current_node()) == "SHOP"
                and not has_route_relic(current, BLACKFLOW_TREASURE_RELIC)
            ):
                relics.append((BLACKFLOW_TREASURE_RELIC, "RARE"))
            if len(self.small_gift_shop_candidates(current, theme)) >= BLACKFLOW_SMALL_GIFT_DRAW_COUNT:
                relics.append((BLACKFLOW_SMALL_GIFT, theme["items"][BLACKFLOW_SMALL_GIFT]["rarity"]))
            relic_slots = 4
            if self.theme_id == "rogue_6":
                relic_slots += blackflow_extra_shop_slots(self.player_data.extra_save.save_obj[RUN_PROGRESS])
            special_prices = {
                BLACKFLOW_BANK_CUP: 16, BLACKFLOW_TREASURE_RELIC: BLACKFLOW_TREASURE_PRICE,
                BLACKFLOW_SMALL_GIFT: BLACKFLOW_SMALL_GIFT_PRICE,
            }
            shelf = sample(relics, min(relic_slots, len(relics)))
            if any(item_id == BLACKFLOW_SMALL_GIFT for item_id, _ in shelf):
                available = self.small_gift_shop_candidates(current, theme, excluded={item_id for item_id, _ in shelf})
                if len(available) < BLACKFLOW_SMALL_GIFT_DRAW_COUNT:
                    shelf = [(item_id, rarity) for item_id, rarity in shelf if item_id != BLACKFLOW_SMALL_GIFT]
                    remaining = [offer for offer in relics if offer not in shelf and offer[0] != BLACKFLOW_SMALL_GIFT]
                    shelf += sample(remaining, min(1, len(remaining)))
            offers += [(item_id, special_prices.get(item_id, relic_price[rarity])) for item_id, rarity in shelf]
            wheel_sold = False
            if self.theme_id == "rogue_6":
                progress = self.player_data.extra_save.save_obj.get(RUN_PROGRESS, {})
                floor = current["player"]["cursor"]["zone"] - self.get_zone_idx(0) + 1
                rules = progress.get(BLACKFLOW_RULES, {})
                if rules.get("betaUnlocked") and floor <= 3 and not has_blackflow_beta(
                    current["inventory"]
                ):
                    offers.append((BLACKFLOW_BETA, 1))
                cursor = current["player"]["cursor"]["position"]
                spare_wheel = (
                    floor == 3 and sun_route.BLACKFLOW_SUN in progress
                    and has_route_relic(current, sun_route.PRAYER_RELIC)
                    and not has_route_relic(current, sun_route.PACT_RELIC)
                )
                if (
                    blackflow_scrap_progress(self.player_data) is not None and (floor == 1 or spare_wheel)
                    and cursor is not None and cursor.copy() == {"x": 2, "y": 0}
                ):
                    offers.append((BLACKFLOW_WHEEL, BLACKFLOW_WHEEL_PRICE))
                    node_id = self.get_node_idx(cursor["x"], cursor["y"])
                    wheel_sold = any(
                        fact["kind"] == "shop_purchase" and fact["itemId"] == BLACKFLOW_WHEEL
                        and fact["floor"] == floor and fact["nodeId"] == node_id
                        for fact in progress.get("facts", ())
                    )
            goods = [
                {
                    "index": str(index), "itemId": item_id, "count": 1,
                    "priceId": theme["gameConst"]["goldItemId"], "priceCount": price,
                    "origCost": price, "displayPriceChg": false, "_retainDiscount": 1,
                }
                for index, (item_id, price) in enumerate(offers)
            ]
            if wheel_sold:
                goods[-1].update(count=0, _sold=true)
            if repriced:
                discounts = self.shop_discounts(current, theme)
                for good in goods:
                    item = theme["items"][good["itemId"]]
                    kind = (item["type"], item["rarity"])
                    ratios = [ratio for item_type, rarity, ratio in discounts if (item_type, rarity) == kind]
                    if ratios:
                        good["priceCount"] = int(good["origCost"] * min(ratios))
                        good["displayPriceChg"] = good["priceCount"] != good["origCost"]
            if self.active_tool_shelf_enabled(current):
                goods += self.active_tool_goods(current, theme, len(goods))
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
        record_opening_roguelike_fact(
            self.player_data, kind, floor=self.logical_floor(cursor["zone"]),
            zoneIndex=cursor["zone"], nodeId=node_id, **values,
        )

    def logical_floor(self, zone_index):
        return zone_index - self.get_zone_idx(0) + 1

    def node_type_name(self, node):
        if node["type"] == GRID_EMPTY:
            return "EMPTY"
        if node["type"] == INCIDENT:
            return "INCIDENT"
        if node["type"] == REST:
            return "REST"
        if node["type"] == SACRIFICE:
            return "SACRIFICE"
        if self.active_theme_route() is not None:
            special = {STORY: "STORY", sarkaz_route.ALCHEMY: "ALCHEMY"}
            if node["type"] in special:
                return special[node["type"]]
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
        edge = move_edge(nodes, self.get_node_idx, source, position)
        if edge is None:
            return self.movement_error()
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
                nodes = current["map"]["zones"][str(cursor["zone"])]["nodes"]
                origin = source.copy() if source is not None else {"x": 0, "y": 0}
                edge = move_edge(nodes, self.get_node_idx, origin, position)
                if edge is not None and edge.get("key"):
                    self.pay_route(current)
            trace = player["trace"].copy()
            trace.append({"zone": cursor["zone"], "position": position})
            player["trace"] = trace
            if self.theme_id == "rogue_6" and self.grid_path:
                zone = current["map"]["zones"][str(cursor["zone"])]
                grid_nodes = current["module"]["gridZone"]["zones"][zone["id"]]["nodes"]
                for node_id in self.grid_path[:-1]:
                    if zone["nodes"][node_id]["type"] == GRID_EMPTY:
                        grid_nodes[node_id]["state"] = 2
        cursor["position"] = position
        if self.player_data.is_opening and moved:
            node_type = self.node_type_name(self.get_current_node())
            self.record_node_fact("node_enter", nodeType=node_type)
            if current["game"]["mode"] == "CHALLENGE":
                theme = opening_roguelike_theme(self.theme_id)
                for item_id, count, source in opening_challenge_node_rewards(theme, current, node_type):
                    resource = theme["items"][item_id]["type"]
                    if resource == "FRAGMENT":
                        sarkaz_route.add_fragment(current, item_id, int(faketime()))
                    else:
                        apply_run_resource(player["property"], resource, count)
                    record_opening_roguelike_fact(
                        self.player_data, "item_gain", itemId=item_id, count=count, source=source,
                    )
        return True

    def move_to_shop(self):
        good_lst = self.get_good_lst()
        bank = (
            opening_roguelike_shop_bank(self.player_data, self.theme_id)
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
                or self.is_opening_scene(node["realContent"]["scene"])
            )
        ):
            self.show_opening_scene(node["realContent"]["scene"])
        elif self.active_theme_route() is sarkaz_route and node_type_int == sarkaz_route.ALCHEMY:
            current["player"]["state"] = "PENDING"
            current["player"]["pending"] = [sarkaz_route.alchemy_pending(current)]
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
            pending = opening_roguelike_pending(current, "SCENE")
            if pending is not None:
                scene = pending["content"]["scene"]
                progress = self.player_data.extra_save.save_obj.get(RUN_PROGRESS)
                if opening_challenge_variant(current["game"], progress) in (SAMI_MERCHANT, SAMI_TRAVELER):
                    node = self.get_current_node()
                    choice = self.request_json.get("choice")
                    if (
                        node["type"] != REST or "realContent" not in node
                        or node["realContent"]["scene"] != scene["id"]
                        or choice not in scene["choices"] or not scene["choices"][choice]
                    ):
                        self.unavailable_theme_action()
                        return
                if (content := self.hosted_content(scene["id"])) is not None:
                    self.select_hosted_scene(content, scene["id"])
                    return
                if self.is_opening_scene(scene["id"]):
                    self.select_opening_scene(scene["id"])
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

    def current_mizuki_ascension(self, current):
        if self.theme_id == "rogue_2":
            progress = self.player_data.extra_save.save_obj.get(RUN_PROGRESS, {})
            return mizuki_ascension_state(current, progress)

    def is_opening_scene(self, scene_id):
        if self.player_data.is_opening:
            current = self.player_data["rlv2"]["current"]
            progress = self.player_data.extra_save.save_obj.get(RUN_PROGRESS)
            if investigation_scene_choices(current["game"], scene_id, progress=progress) is not None:
                return True
            if scene_id in WATER_ASCENSION_SCENES and self.current_mizuki_ascension(current):
                return True
        if route := self.active_theme_route():
            return scene_id in route.SCENES
        return (
            self.player_data.is_opening and self.theme_id in ("rogue_1", "rogue_2")
            and scene_id in SCENE_CHOICES
        )

    def opening_scene(self, scene_id):
        current = self.player_data["rlv2"]["current"]
        theme = opening_roguelike_theme(self.theme_id)
        progress = self.player_data.extra_save.save_obj.get(RUN_PROGRESS)
        counts = investigation_scene_choices(current["game"], scene_id, progress=progress)
        if counts is not None:
            return investigation_scene(theme, scene_id, counts)
        if route := self.active_theme_route():
            return route.scene(current, scene_id)
        population = current["player"]["property"]["population"]
        module = current["module"]
        lamp = module["san"]["sanity"] if "san" in module else 0
        if scene_id in WATER_ASCENSION_SCENES:
            return build_mizuki_ascension_scene(scene_id, lamp, self.current_mizuki_ascension(current))
        pending = build_opening_scene(theme, scene_id, population["max"] - population["cost"], lamp)
        if scene_id == WATER_RESEARCH_SCENE and (ascension := self.current_mizuki_ascension(current)):
            extra = build_mizuki_ascension_scene(scene_id, lamp, ascension)["content"]["scene"]
            scene = pending["content"]["scene"]
            scene["choices"].update(extra["choices"])
            scene["choiceAdditional"].update(extra["choiceAdditional"])
        return pending

    def hosted_content(self, scene_id):
        return None

    def show_opening_scene(self, scene_id):
        current = self.player_data["rlv2"]["current"]
        content = self.hosted_content(scene_id)
        current["player"]["state"] = "PENDING"
        current["player"]["pending"] = [client_reward_preview(
            self.opening_scene(scene_id) if content is None else self.hosted_scene(content, scene_id)
        )]

    def select_opening_scene(self, scene_id):
        choice_id = self.request_json.get("choice")
        current = self.player_data["rlv2"]["current"]
        scene = self.opening_scene(scene_id)["content"]["scene"]
        _, _, ascension_phase = mizuki_ascension_effect(choice_id)
        allowed = scene["choices"].get(choice_id)
        if allowed and ascension_phase:
            pending_choices = opening_roguelike_pending(current, "SCENE")["content"]["scene"]["choices"]
            allowed = choice_id in pending_choices and pending_choices[choice_id]
        if not allowed:
            self.response.update(result=1, error="Unavailable Integrated Strategies choice")
            return

        player = current["player"]
        prop = player["property"]
        theme = opening_roguelike_theme(self.theme_id)
        choice = theme["choices"][choice_id]
        additional = scene["choiceAdditional"][choice_id]
        route = self.active_theme_route()
        for item in additional["costs"]:
            if route is sami_route and item["type"] == "CHAOS":
                sami_route.add_collapse(current, item["count"])
                self.record_node_fact("chaos_gain", count=item["count"])
            elif item["type"] == "SAN_POINT":
                change_water_lamp(current, -item["count"])
            else:
                apply_run_resource(prop, item["type"], -item["count"])
        for item in additional["rewards"]:
            if item["type"] == "RELIC":
                self.add_run_relic(item["id"])
                if item["id"] == HEART:
                    change_water_lamp(current, -50)
                if item["id"] in (HEART, MEMORIES):
                    apply_water_mutation(current, water_mutation(current, 1))
                if item["id"] == BISHOP:
                    self.player_data.extra_save.save_obj.get(RUN_PROGRESS, {}).pop(MIZUKI_ASCENSION, None)
            elif item["type"] == "SAN_POINT":
                item["count"] = change_water_lamp(current, item["count"])
            elif route is sami_route and item["type"] == "TOTEM":
                item["instId"] = sami_route.add_sigil(current, item["id"], int(faketime()))
            elif route is sarkaz_route and item["type"] == "FRAGMENT":
                item["instId"] = sarkaz_route.add_fragment(current, item["id"], int(faketime()))
            elif item["type"] == "UPGRADE_TICKET":
                self.add_run_tickets([item["id"]] * item["count"], "scene")
            else:
                apply_run_resource(prop, item["type"], item["count"], hp_cap=self.theme_id != "rogue_1")
            record_opening_roguelike_fact(
                self.player_data, "item_gain", itemId=item["id"], count=item["count"], source="scene",
            )
        if ascension_phase:
            self.player_data.extra_save.save_obj[RUN_PROGRESS][MIZUKI_ASCENSION]["phase"] = ascension_phase
            if ascension_phase == "ascended":
                player["toEnding"] = "ro2_ending_4"
                player["chgEnding"] = true
        if choice_id == DOLL_CHOICE:
            player["toEnding"] = "ro_ending_2"
            player["chgEnding"] = true
        elif route is not None and choice_id == route.ALT_CHOICE:
            story = self.get_current_node()
            pos = story["next"][0]
            zone = current["map"]["zones"][str(player["cursor"]["zone"])]
            zone["nodes"][self.get_node_idx(pos["x"], pos["y"])]["stage"] = route.ALTERNATE_STAGE
            player["toEnding"] = route.ALTERNATE_ENDING
            player["chgEnding"] = true
        self.record_node_fact("choice_resolve", sceneId=scene_id, choiceId=choice_id)
        self.response["items"] = additional["rewards"]
        if choice["nextSceneId"] is not None:
            self.show_opening_scene(choice["nextSceneId"])
            return

        self.finish_opening_scene()

    def finish_opening_scene(self):
        player = self.player_data["rlv2"]["current"]["player"]
        player["state"] = "WAIT_MOVE"
        player["pending"] = []
        record_opening_roguelike_visit(self.player_data)
        self.leave_node()

    def queue_water_dice(self, current):
        result, can_reroll = water_dice_result(current, opening_roguelike_theme(self.theme_id))
        progress = self.player_data.extra_save.save_obj[RUN_PROGRESS]
        available = (
            can_reroll and progress.get(WATER_REROLL_AVAILABLE, False)
            and current["module"]["dice"]["count"] > 0
        )
        current["player"]["state"] = "PENDING"
        current["player"]["pending"] = [{
            "index": "e_10", "type": "DICE",
            "content": {"dice": {"result": result, "rerollCount": int(available)}},
        }]

    def hosted_dice(self):
        return False

    def rlv2_diceChoice(self):
        current = self.player_data["rlv2"]["current"]
        pending = opening_roguelike_pending(current, "DICE")
        if pending is None or self.hosted_dice():
            return
        dice = pending["content"]["dice"]
        action = self.request_json.get("choice")
        if action == "REROLL":
            stash = current["module"]["dice"]
            progress = self.player_data.extra_save.save_obj[RUN_PROGRESS]
            if not dice["rerollCount"] or not stash["count"] or not progress.get(WATER_REROLL_AVAILABLE):
                self.response.update(result=1, error="Unavailable Integrated Strategies reroll")
                return
            stash["count"] -= 1
            progress[WATER_REROLL_AVAILABLE] = False
            self.queue_water_dice(current)
            return

        if action != "LEAVE":
            self.response.update(result=1, error="Unknown Integrated Strategies dice action")
            return

        result = dice["result"]
        if "mutation" in result:
            apply_water_mutation(current, result["mutation"])
        if "virtue" in result:
            buffs = current["buff"]["squadBuff"]
            current["buff"]["squadBuff"] = [
                *buffs.copy(), *({"buffId": buff_id} for _, buff_id in result["virtue"]),
            ]
        current["player"]["state"] = "WAIT_MOVE"
        current["player"]["pending"] = []
        cursor = current["player"]["cursor"]
        record_opening_roguelike_fact(
            self.player_data, "dice_resolve", floor=cursor["zone"] - self.get_zone_idx(0) + 1,
            roll=result["diceRoll"], groupId=result["diceRuleGroupId"], eventId=result["diceEventId"],
        )

    def rlv2_useTotem(self):
        return self.unavailable_theme_action()

    def rlv2_confirmPredict(self):
        return self.unavailable_theme_action()

    def unavailable_theme_action(self):
        self.response.update(result=1, error="Unavailable Integrated Strategies theme action")

    def rlv2_alchemy(self):
        current = self.player_data["rlv2"]["current"]
        if self.active_theme_route() is not sarkaz_route or opening_roguelike_pending(current, "ALCHEMY") is None:
            return self.unavailable_theme_action()
        if self.request_json.get("leave"):
            self.finish_opening_scene()
            return
        indices = self.request_json.get("fragmentIndex", [])
        selected = sarkaz_route.ingredients(current, indices)
        if selected is None:
            return self.unavailable_theme_action()
        fragment = current["module"]["fragment"]
        for piece in selected:
            piece["used"] = True
            fragment["totalWeight"] -= piece["weight"]
        current["player"]["pending"] = [
            sarkaz_route.alchemy_reward(), sarkaz_route.alchemy_pending(current),
        ]
        self.record_node_fact("alchemy", fragmentIds=[piece["id"] for piece in selected])

    def rlv2_alchemyReward(self):
        current = self.player_data["rlv2"]["current"]
        if (
            self.active_theme_route() is not sarkaz_route
            or opening_roguelike_pending(current, "ALCHEMY_REWARD") is None
            or self.request_json.get("index") != 0
        ):
            return self.unavailable_theme_action()
        recipe = sarkaz_route.formula()
        self.add_run_relic(recipe["rewardId"])
        current["player"]["pending"] = [sarkaz_route.alchemy_pending(current)]
        record_opening_roguelike_fact(
            self.player_data, "item_gain", itemId=recipe["rewardId"], count=recipe["rewardCount"],
            source="alchemy",
        )
        self.record_node_fact("alchemy_complete")

    def leave_node(self, *, advance_floor=False):
        if self.player_data.is_opening and self.theme_id != "rogue_6":
            node = self.get_current_node()
            if node["type"] != GRID_EMPTY and not self.node_requires_battle(node):
                self.record_node_fact("node_complete")
        if seed := self.procedural_seed():
            current = self.player_data["rlv2"]["current"]
            cursor = current["player"]["cursor"]
            node = self.get_current_node()
            if self.theme_id == "rogue_6":
                zone = current["map"]["zones"][str(cursor["zone"])]
                grid = current["module"]["gridZone"]["zones"][zone["id"]]
                grid["nodes"][node["index"]]["state"] = 2
            if advance_floor or "zone_end" in node:
                zone_id = current["map"]["zones"][str(cursor["zone"])]["id"]
                zone_index = cursor["zone"] + 1
                floor = zone_index - self.get_zone_idx(0) + 1
                self.add_procedural_floor(floor, seed)
                cursor["zone"] = zone_index
                cursor["position"] = null
                record_opening_roguelike_fact(self.player_data, "zone_exit", zoneId=zone_id)
                record_opening_roguelike_fact(self.player_data, "floor_enter", floor=floor)
                progress = self.player_data.extra_save.save_obj[RUN_PROGRESS]
                if (
                    self.theme_id == "rogue_2"
                    and (opening_challenge_variant(current["game"]) == WATER_PERCEPTION
                         or (progress.get(THEME_ROUTES) and has_route_relic(current, BISHOP)))
                ):
                    self.queue_water_dice(current)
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
                record_opening_roguelike_fact(self.player_data, "zone_exit", zoneId=zone["id"])
                record_opening_roguelike_fact(
                    self.player_data, "floor_enter", floor=zone_idx - self.get_zone_idx(0) + 1,
                )
        else:
            self.player_data["rlv2"]["current"]["player"]["cursor"]["position"] = {
                "x": 0,
                "y": 0,
            }

    def get_next_relic_id(self):
        relic_idx = 0
        while True:
            relic_id = f"r_{relic_idx}"
            if (
                relic_id
                not in self.player_data["rlv2"]["current"]["inventory"]["relic"]
            ):
                break
            relic_idx += 1
        return relic_id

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
            granted_relics = apply_immediate_relic(
                opening_roguelike_theme(self.theme_id), current["player"]["property"], item_id
            )
            for relic_id in granted_relics:
                self.add_run_relic(relic_id)
            self.add_run_tickets(immediate_reward_tickets(opening_roguelike_theme(self.theme_id), item_id), "relic")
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
        ticket["list"] = quote_opening_recruits(
            opening_roguelike_theme(self.theme_id), current, options, ticket["id"],
            initial=opening_initial_recruit(current, ticket),
        )
        ticket["state"] = 1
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

        The client opens a mid-run ticket only from a RECRUIT at pending[0].
        """
        current = self.player_data["rlv2"]["current"]
        if not self.player_data.is_opening:
            return
        if opening_roguelike_pending(current, host) is None:
            tickets = current["inventory"]["recruit"]
            stranded = [slot for slot, ticket in tickets if slot not in known and ticket["state"] == 0]
            if stranded:
                logger.warning("Tickets %s were granted without a %s pending on top", stranded, host)
            return
        events = self.new_ticket_events(known)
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
        char.update(
            instId=option_id, type="NORMAL", upgradeLimited=limited, upgradePhase=int(not limited),
            isUpgrade=false, isCure=false, population=0, charBuff=[], troopInstId="0",
        )
        return char

    def add_opening_squad_characters(self, theme, band_id):
        troop = self.player_data["rlv2"]["current"]["troop"]["chars"]
        recruited = {char["charId"] for _, char in troop}
        template = player_data_template["troop"]["chars"]
        for _, _, _, values in opening_squad_buffs(theme, (band_id,), ("immediate_recruit",)):
            for char_id in values["char_list"].split(","):
                if char_id in recruited:
                    continue
                inst_id = self.get_next_char_inst_id()
                char = self.run_recruit_option(template[str(get_char_num_id(char_id))].copy(), inst_id, limited=True)
                char["troopInstId"] = inst_id
                troop[inst_id] = char
                recruited.add(char_id)

    def temporary_option(self, char_id, option_id, professions, *, limited):
        """Free temporary recruit option for `char_id`, in the form matching the ticket's professions."""
        source = player_data_template["troop"]["chars"][str(get_char_num_id(char_id))].copy()
        if "tmpl" in source:
            source["currentTmpl"] = self.ticket_form(char_id, source, professions)
        option = self.run_recruit_option(source, option_id, limited=limited)
        option.update(isFree=1, isAddition=1, type="FREE")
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
            if ticket_item_id == SAMI_TRAVELER_TICKET and (
                opening_challenge_variant(current["game"], progress) != SAMI_TRAVELER
            ):
                return []
            theme = opening_roguelike_theme(self.theme_id)
            ticket_defs = theme["recruitTickets"]
            if ticket_item_id in theme["upgradeTickets"]:
                options = []
                self.append_opening_promotions(options, theme, current, theme["upgradeTickets"][ticket_item_id])
                return options
            if ticket_item_id not in ticket_defs:
                return []
            ticket = ticket_defs[ticket_item_id]
            recruited = {char["charId"] for _, char in current["troop"]["chars"]}
            professions = ticket["professionList"].copy()
            _, temporary_only, direct = opening_ticket_traits(theme, ticket_item_id)
            upgrade_limited = not direct
        candidates = [
            char_id for category in professions
            for _, char_id in profession_char_id_lst_dict[category]
        ]
        roster = self.player_data["troop"]["chars"]
        if self.player_data.is_opening:
            characters = const_json_loader[CHARACTER_TABLE]
            candidates += self.multiform_candidates(roster, professions, candidates)
            rarities = ticket["rarityList"].copy()
            candidates = [
                char_id for char_id in candidates
                if char_id not in recruited and characters[char_id]["rarity"] in rarities
            ]
            free_rarities = rarities if temporary_only else ticket["extraFreeRarity"].copy()
            direct_rules = tuple(opening_squad_direct_rules(theme, current["inventory"]))
            template = player_data_template["troop"]["chars"]
            free_candidates = [
                char_id for char_id in candidates if characters[char_id]["rarity"] in free_rarities
                and str(get_char_num_id(char_id)) in template and opening_obtainable(char_id)
            ]
            if free_candidates:
                chosen, = sample(free_candidates, 1)
                ticket_char_obj_lst.append(self.temporary_option(chosen, "0", professions, limited=upgrade_limited))
                candidates.remove(chosen)
            extra_tiers = [] if temporary_only else extra_temp_rarities(theme, self.ticket_temp_relic_ids(current))
            extra_pools = {
                tier: [
                    char_id for char_id in candidates if characters[char_id]["rarity"] == tier
                    and str(get_char_num_id(char_id)) in template and opening_obtainable(char_id)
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
            promoted = self.roll_random_direct_upgrades(theme, current, candidates, roster)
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
                if self.player_data.is_opening and self.offer_opening_squad_direct_upgrade(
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

        new_recruits = len(ticket_char_obj_lst)
        if self.player_data.is_opening:
            self.append_opening_promotions(ticket_char_obj_lst, theme, current, ticket)
        if self.player_data.is_opening and not new_recruits:
            for _, reserve in ticket["extraCharIds"]:
                if reserve in recruited:
                    continue
                inst_id = str(get_char_num_id(reserve))
                char_obj = self.run_recruit_option(
                    template[inst_id].copy(), str(len(ticket_char_obj_lst)), limited=True,
                )
                ticket_char_obj_lst.append(char_obj)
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

    def roll_random_direct_upgrades(self, theme, current, candidates, roster):
        rules = tuple(opening_squad_random_direct_rules(theme, current["inventory"]))
        if not rules:
            return set()
        characters = const_json_loader[CHARACTER_TABLE]
        population = [
            (char_id, characters[char_id]["rarity"],
             set(char_form_professions(char_id, roster[str(get_char_num_id(char_id))].copy()).values()))
            for char_id in candidates
        ]
        return roll_squad_random_direct(rules, population)

    def append_opening_promotions(self, options, theme, current, ticket):
        template = player_data_template["troop"]["chars"]
        characters = const_json_loader[CHARACTER_TABLE]
        rarities = ticket["rarityList"].copy()
        promotions = opening_troop_promotions(theme, current, self.player_data["troop"]["chars"], template, ticket)
        for category in ticket["professionList"].copy():
            promotions += [
                promotion for promotion in opening_month_team_promotions(current, template, category)
                if characters[promotion["charId"]]["rarity"] in rarities
            ]
        for promotion in promotions:
            promotion["instId"] = str(len(options))
            options.append(promotion)

    def offer_opening_squad_direct_upgrade(self, rules, progress, ticket_id, option_id, char, *, limited):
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

    def commit_opening_squad_direct_upgrade(self, current, ticket_id, option_id):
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

    def rlv2_shopAction(self):
        if self.request_json["leave"]:
            if self.player_data.is_opening:
                current = self.player_data["rlv2"]["current"]
                if opening_roguelike_pending(current, "SHOP") is None:
                    self.replay_exit_arrival(current)
                    return
                record_opening_roguelike_visit(self.player_data)
            self.player_data["rlv2"]["current"]["player"]["state"] = "WAIT_MOVE"
            self.player_data["rlv2"]["current"]["player"]["pending"] = []

            self.leave_node()
            return

        if self.player_data.is_opening:
            self.buy_opening_goods()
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

    def rlv2_refreshShop(self, seq=None):
        current = self.player_data["rlv2"]["current"]
        player = current["player"]
        site = self.refresh_site(current) if self.player_data.is_opening else None
        if site is None:
            self.response.update(result=1, error="Unavailable shop refresh")
            return
        state = self.refresh_state(site)
        if seq is not None and state["done"] and state.get("seq") == seq:
            self.replay_delta = {"rlv2": {"current": current.copy()}}
            return
        cost = shop_refresh_quote(state["done"], funds=site["funds"](), **site["rule"])
        if cost is None:
            self.response.update(result=1, error="Unavailable shop refresh")
            return
        site["pay"](cost)
        state = {"done": state["done"] + 1, "seq": seq}
        run = self.player_data.extra_save.save_obj[RUN_PROGRESS]
        run.setdefault(site["state_key"], {"version": 1, "nodes": {}})["nodes"][site["key"]] = state
        pending = player["pending"].copy()
        shop = shop_content(pending[0])
        shop["goods"] = shop_refresh_goods(site["bought"], site["regenerate"]())
        shop.update(shop_refresh_fields(state["done"], **site["rule"]))
        player["pending"] = pending
        self.record_node_fact("shop_refresh", cost=cost, count=state["done"])

    def small_gift_shop_candidates(self, current, theme, *, excluded=()):
        if self.theme_id != "rogue_6" or current["game"]["mode"] != "NORMAL":
            return ()
        run = self.player_data.extra_save.save_obj.get(RUN_PROGRESS, {})
        unlock = run.get(BLACKFLOW_RULES, {}).get(BLACKFLOW_SMALL_GIFT_UNLOCKED)
        if (
            unlock is None or current["game"]["predefined"] is not None
            or self.node_type_name(self.get_current_node()) != "SHOP"
            or has_route_relic(current, BLACKFLOW_SMALL_GIFT)
        ):
            return ()
        return blackflow_small_gift_candidates(theme, current["inventory"], unlock, excluded=excluded)

    def active_tool_shelf_enabled(self, current):
        game = current["game"]
        if self.theme_id != "rogue_6" or game["mode"] != "NORMAL" or game["predefined"] is not None:
            return False
        run = self.player_data.extra_save.save_obj.get(RUN_PROGRESS, {})
        return bool(
            run.get(BLACKFLOW_RULES, {}).get(BLACKFLOW_ACTIVE_TOOL_SHELF)
            and current["player"]["cursor"]["position"] is not None
            and self.node_type_name(self.get_current_node()) == "SHOP"
        )

    def shop_discounts(self, current, theme):
        """(item type, rarity, ratio) of every shop discount the held relics grant."""
        discounts = []
        for relic_id in dict.fromkeys(relic["id"] for _, relic in current["inventory"]["relic"]):
            if relic_id not in theme["relics"]:
                continue
            for _, buff in theme["relics"][relic_id]["buffs"]:
                fields = {field["key"]: field for _, field in buff["blackboard"]}
                if buff["key"] == DISCOUNT_KEY:
                    discounts.append(
                        (fields["type"]["valueStr"], fields["rarity"]["valueStr"], fields["ratio"]["value"]),
                    )
        return discounts

    def active_tool_goods(self, current, theme, start):
        """The support items of this merchant shelf, drawn on first generation and kept for the node."""
        run = self.player_data.extra_save.save_obj[RUN_PROGRESS]
        zone = current["player"]["cursor"]["zone"]
        key = f"{zone}:{self.get_current_node()['index']}"
        shelves = run.setdefault(ACTIVE_TOOL_SHELVES, {})
        if key not in shelves:
            trap = current["inventory"]["trap"]
            held = trap["id"] if trap is not None and "id" in trap else None
            count = active_tool_count(self.logical_floor(zone), random)
            shelves[key] = sample([
                item_id for item_id, item in theme["items"] if item["type"] == "ACTIVE_TOOL" and item_id != held
            ], count)
        ratios = [
            (rarity, ratio) for kind, rarity, ratio in self.shop_discounts(current, theme) if kind == "ACTIVE_TOOL"
        ]
        goods = []
        bought = self.shop_bought_items(current)
        unsold = [item_id for item_id in shelves[key] if item_id not in bought]
        for index, item_id in enumerate(unsold, start):
            rarity = theme["items"][item_id]["rarity"]
            discounts = [ratio for kind, ratio in ratios if kind == rarity]
            price = int(ACTIVE_TOOL_PRICE * min(discounts)) if discounts else ACTIVE_TOOL_PRICE
            goods.append({
                "index": str(index), "itemId": item_id, "count": 1, "priceId": theme["gameConst"]["goldItemId"],
                "priceCount": price, "origCost": ACTIVE_TOOL_PRICE, "displayPriceChg": price != ACTIVE_TOOL_PRICE,
                "_retainDiscount": 1,
            })
        return goods

    def accept_opening_shop_goods(self, current, goods):
        return True

    def buy_opening_goods(self):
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
        scrap_ids = [good["itemId"] for good in goods if good["itemId"].startswith("rogue_6_scrap_")]
        if scrap_ids:
            progress = blackflow_scrap_progress(self.player_data)
            if progress is None or "scrap" not in current["module"]:
                self.response.update(result=1, error="Unavailable Blackflow scrap")
                return
            scrap = current["module"]["scrap"]
            if not can_add_blackflow_scraps(scrap, scrap_ids):
                self.response.update(result=1, error="Blackflow scrap inventory is full")
                return
        theme = opening_roguelike_theme(self.theme_id)
        gift_relics = ()
        if any(good["itemId"] == BLACKFLOW_SMALL_GIFT for good in goods):
            candidates = self.small_gift_shop_candidates(
                current, theme, excluded={
                    good["itemId"] for good in shop["goods"] if good["count"] > 0 and not good.get("_sold")
                },
            )
            if len(candidates) < BLACKFLOW_SMALL_GIFT_DRAW_COUNT:
                self.response.update(result=1, error="Unavailable Blackflow small gifts")
                return
            route = current["player"]["cursor"]
            node = self.get_current_node()
            seed = f"small-gift:{self.procedural_seed()}:{route['zone']}:{node['index']}"
            # Use a shelf-specific draw so a save failure cannot reroll the same purchase.
            gift_relics = Random(seed).sample(candidates, BLACKFLOW_SMALL_GIFT_DRAW_COUNT)
        if not self.accept_opening_shop_goods(current, goods):
            return
        run = self.player_data.extra_save.save_obj.get(RUN_PROGRESS, {})
        batch = {"batch": len(self.request_json["buy"])} if blackflow_fact_version(run) >= 1 else {}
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
                if item_id == BLACKFLOW_SMALL_GIFT:
                    for relic in gift_relics:
                        self.add_run_relic(relic)
                        record_opening_roguelike_fact(
                            self.player_data, "item_gain", itemId=relic, count=1, source="shop",
                        )
            elif kind == "ACTIVE_TOOL":
                current["inventory"]["trap"] = {
                    "index": item_id, "id": item_id, "count": 1, "ts": int(faketime()),
                }
            elif item_id.startswith("rogue_6_scrap_"):
                add_blackflow_scrap(scrap, progress, item_id)
            good["count"] = 0
            good["_sold"] = true
            self.record_node_fact(
                "shop_purchase", itemId=item_id, count=1, goldCost=good["priceCount"], **batch,
            )
            record_opening_roguelike_fact(
                self.player_data, "item_gain", itemId=item_id, count=1, source="shop",
            )
        if self.theme_id == "rogue_6" and self.get_current_node()["type"] == BLACKFLOW_SCRAP_SHOP:
            save_blackflow_scrap_shop(
                self.player_data.extra_save.save_obj[RUN_PROGRESS], pending[0],
                zone=current["player"]["cursor"]["zone"], node_id=self.get_current_node()["index"],
            )
        else:
            shop["bank"] = opening_roguelike_shop_bank(self.player_data, self.theme_id)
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
        rlv2_data = const_json_loader[RLV2_DATA]

        if stage_id in rlv2_data["stage_floor"]:
            stage_floor = rlv2_data["stage_floor"][stage_id]
            return stage_floor

        return 5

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
        use_talents = self.player_data.is_opening and has_opening_roguelike_talents(self.player_data)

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
                unkeep_buff += opening_roguelike_talent_buffs(self.player_data, self.theme_id)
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
            unkeep_buff += run_relic_buffs(opening_roguelike_theme(self.theme_id), inventory)

        if self.player_data["rlv2"]["current"]["inventory"]["trap"] is not None:
            active_tool_id = self.player_data["rlv2"]["current"]["inventory"]["trap"][
                "id"
            ]
            active_tool_buff_lst = roguelike_topic_table["details"][self.theme_id][
                "relics"
            ][active_tool_id]["buffs"].copy()
            unkeep_buff += active_tool_buff_lst

        difficulty_buff_lst = self.get_difficulty_buff_lst(mode_grade)
        unkeep_buff += difficulty_buff_lst

        floor_difficulty = self.get_floor_difficulty(mode, mode_grade)
        if floor_difficulty:
            stage_buff_lst = self.get_stage_buff_lst(floor_difficulty)
            unkeep_buff += stage_buff_lst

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
                battle = opening_roguelike_pending(current, "BATTLE")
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
        if not self.can_move(cursor_pos, stage_id):
            return
        if cursor_pos is not None:
            self.move_cursor(cursor_pos)
        self.start_battle_pending()

    def start_battle_pending(self, *, bound_stage_id=None):
        self.response["battleId"] = BATTLE_ID
        current = self.player_data["rlv2"]["current"]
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
            sides = 6
            if opening_challenge_variant(current["game"]) == WATER_PERCEPTION:
                sides = water_dice_definition(current)["diceFaceCount"]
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
        if bound_stage_id is not None:
            battle["stageId"] = bound_stage_id
        player = current["player"]
        player["state"] = "PENDING"
        player["pending"] = [{"index": "e_4", "type": "BATTLE", "content": {"battle": battle}}]

    def read_opening_battle_result(self, current, pending, stage_id):
        return opening_roguelike_battle_result(self.player_data, self.request_json, stage_id), None

    def accepted_battle_route_reward(self, current, stage_id, result, reward):
        return None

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
            pending = opening_roguelike_pending(current, "BATTLE")
            if pending is None or pending["content"]["battle"]["state"] != 1:
                return
            stage_id = self.node_stage(self.get_current_node())
            if stage_id is None:
                self.response.update(result=1, error="Invalid Integrated Strategies battle result")
                return
            result, special = self.read_opening_battle_result(current, pending, stage_id)
            if result is None:
                self.response.update(result=1, error="Invalid Integrated Strategies battle result")
                return
            won, killed, remaining_hp, report_id, _ = result
            remaining_hp = life_after_battle(
                opening_roguelike_theme(self.theme_id), current, pending["content"]["battle"], remaining_hp,
            )
            progress = self.player_data.extra_save.save_obj.setdefault(RUN_PROGRESS, {})
            reports = progress.setdefault("acceptedBattleReports", [])
            if report_id in reports:
                self.response.update(result=1, error="Integrated Strategies battle report already used")
                return
            reports.append(report_id)
            preset = opening_challenge_variant(current["game"], progress)
            if preset == WATER_PERCEPTION:
                remaining_hp = settle_water_perception_lamp(current, remaining_hp)
            theme = opening_roguelike_theme(self.theme_id)
            stage = theme["stages"][stage_id]
            battle_type = "cntBattleNormal"
            if stage["isBoss"]:
                battle_type = "cntBattleBoss"
            elif stage["isElite"]:
                battle_type = "cntBattleElite"
            record_opening_roguelike_visit(self.player_data, battle_type, killed)
            squad = opening_roguelike_medal_squad(current, self.request_json) if won else []
            facts = {}
            if self.theme_id == "rogue_6":
                before = current["player"]["property"]["hp"]["current"]
                facts = blackflow_battle_facts(
                    self.player_data, self.request_json, stage_id, won=won, remaining_hp=remaining_hp,
                    damage=max(0, before - remaining_hp) if remaining_hp is not None else None,
                )
                facts["reportId"] = report_id
                apply_blackflow_goods(
                    current, progress, "battle", perfect=facts.get("perfect"),
                    frostcrystal_defeat=not won and blackflow_frostcrystal_defeat(self.request_json, stage_id),
                )
            self.record_node_fact(
                "battle_finish", stageId=stage_id, won=won, kills=killed, remainingLife=remaining_hp,
                squad=squad, **facts,
            )
            if special is not None:
                if won:
                    cleared = progress.setdefault("clearedStages", {})
                    cleared[stage_id] = cleared.get(stage_id, 0) + 1
                self.apply_special_opening_battle(special, reward)
                return
            if current["game"]["mode"] == MONTH_TEAM:
                progress = self.player_data.extra_save.save_obj[RUN_PROGRESS]
                record_opening_month_team_battle(current, theme, progress, stage_id, self.request_json)
            hp = current["player"]["property"]["hp"]
            if ascension := self.current_mizuki_ascension(current):
                if gain := mizuki_ascension_lamp_gain(
                    ascension, won=won, hp_before=hp["current"], remaining_hp=remaining_hp,
                ):
                    change_water_lamp(current, gain)
            life_before = hp["current"]
            damage = max(0, hp["current"] - remaining_hp) if remaining_hp is not None else 0
            if remaining_hp is not None:
                hp["current"] = min(remaining_hp, hp["max"])
            if (
                self.theme_id == "rogue_2" and progress.get(THEME_ROUTES)
                and has_route_relic(current, BISHOP)
            ):
                change_water_lamp(current, -5)
            guard = preset == SAMI_GUARD
            retreat_can_continue = preset in (SAMI_GUARD, SAMI_MERCHANT, SAMI_TRAVELER) and not stage["isBoss"]
            if not won and not retreat_can_continue:
                queue_opening_roguelike_settlement(self.player_data)
                return
            if won:
                cleared = progress.setdefault("clearedStages", {})
                cleared[stage_id] = cleared.get(stage_id, 0) + 1
            else:
                hp["max"] = max(1, hp["max"] - 2)
                hp["current"] = hp["max"]
            life_change = hp["current"] - life_before
            if self.theme_id == "rogue_6" and won:
                # Reserve the passive drop first, so the ordinary reward cannot offer it a second time.
                effects = self.blackflow_battle_passives(current)
                if effects:
                    scrap = progress[BLACKFLOW_SCRAP]
                    scrap.pop("battleEffect")
                    landing = scrap.get("lastLanding", {})
                    passive_report_id = None
                    if (
                        blackflow_fact_version(progress) >= 1
                        and self.node_type_name(self.get_current_node()) == "BATTLE_NORMAL"
                        and landing.get("itemId") in BLACKFLOW_P01_REPLAY_VEHICLES
                        and landing.get("directBattle") is True and landing.get("implicit") is False
                    ):
                        passive_report_id = report_id
                    self.grant_blackflow_relics(
                        current, progress, passive_battle_reward(effects, won=True), report_id=passive_report_id,
                    )
            challenge_levels = opening_challenge_levels(theme, current["game"], progress)
            experience = (
                opening_challenge_experience(battle_type, killed, guard_lane=guard)
                if challenge_levels else None
            )
            resident_rewards = None
            if self.theme_id == "rogue_6" and BLACKFLOW_RESIDENTS in progress:
                resident_rewards = resident_battle_rewards(progress, **self.blackflow_resident_location(current, stage_id))
            reward = opening_battle_rewards(
                self.player_data, theme, current, battle_type,
                levels=challenge_levels, experience=experience, stage_id=stage_id, resident_rewards=resident_rewards,
                lotus_petal=(
                    self.theme_id == "rogue_4" and SARKAZ_LOTUS in progress
                    and has_route_relic(current, lotus_route.PETAL)
                ),
            )
            if not won:
                reward["rewards"] = []
            route_reward = self.accepted_battle_route_reward(current, stage_id, result, reward)
            if (
                self.theme_id == "rogue_1" and progress.get(THEME_ROUTES)
                and battle_type == "cntBattleBoss" and current["player"]["cursor"]["zone"] == 1002
                and has_route_relic(current, INVITATION)
            ):
                route_reward = STAND_IN
            if self.theme_id == "rogue_1" and progress.get(PHANTOM_SILENCE):
                floor = current["player"]["cursor"]["zone"] - self.get_zone_idx(0) + 1
                relic_ids = (item["id"] for _, item in current["inventory"]["relic"])
                route_reward = phantom_silence_reward(stage_id, floor=floor, won=won, relic_ids=relic_ids) or route_reward
            if route_reward is not None:
                reward["rewards"].append({
                    "index": len(reward["rewards"]), "done": False,
                    "items": [{"sub": 0, "id": route_reward, "count": 1}],
                })
            reward["earn"]["damage"] = damage
            reward["earn"]["hp"] += life_change
            if won and self.theme_id == "rogue_6":
                apply_blackflow_squad_battle_reward(current, progress, reward["earn"])
            reward["isPerfect"] = int(damage == 0)

        self.queue_battle_reward(reward)

    def queue_battle_reward(self, reward):
        self.player_data["rlv2"]["current"]["player"]["pending"] = [
            {
                "index": "e_5",
                "type": "BATTLE_REWARD",
                "content": {"battleReward": reward},
            }
        ]

    def accept_opening_battle_reward(self, current, reward):
        return True

    def rlv2_chooseBattleReward(self):
        current = self.player_data["rlv2"]["current"]
        if opening_roguelike_pending(current, "BATTLE_REWARD") is None:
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
        if not self.accept_opening_battle_reward(current, reward):
            return self.unavailable_theme_action()
        theme = opening_roguelike_theme(self.theme_id)
        kind = theme["items"][reward["id"]]["type"]
        if kind == "RELIC":
            self.add_run_relic(reward["id"])
        elif kind == "UPGRADE_TICKET":
            self.add_run_tickets([reward["id"]] * reward["count"], "battle")
        else:
            apply_run_resource(current["player"]["property"], kind, reward["count"])
        group["done"] = true
        current["player"]["pending"] = pending
        record_opening_roguelike_fact(
            self.player_data, "item_gain", itemId=reward["id"], count=reward["count"], source="battle",
        )

    def rlv2_finishBattleReward(self):
        if self.player_data.is_opening:
            current = self.player_data["rlv2"]["current"]
            if opening_roguelike_pending(current, "BATTLE_REWARD") is None:
                return
            stage_id = self.node_stage(self.get_current_node())
            if stage_id is None:
                return self.movement_error()
            ending = opening_roguelike_boss_ending(
                self.theme_id, stage_id, current["player"]["toEnding"]
            )
            progress = self.player_data.extra_save.save_obj.get(RUN_PROGRESS, {})
            preset = opening_challenge_variant(current["game"], progress)
            if preset in (SAMI_MERCHANT, SAMI_TRAVELER):
                floor = self.logical_floor(current["player"]["cursor"]["zone"])
                stages = ("ro3_b_4",) if preset == SAMI_MERCHANT else ("ro3_b_4", "ro3_b_5")
                ending = SAMI_INVESTIGATION_ENDING if floor == 5 and stage_id in stages else None
            elif stage_id == SAMI_GUARD_BOSS and preset == SAMI_GUARD:
                ending = SAMI_INVESTIGATION_ENDING
            if ending and not can_continue_ending(current, progress, stage_id):
                queue_opening_roguelike_settlement(self.player_data, ending)
                return

        self.player_data["rlv2"]["current"]["player"]["state"] = "WAIT_MOVE"
        self.player_data["rlv2"]["current"]["player"]["pending"] = []

        self.leave_node()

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
            pending = opening_roguelike_pending(current, "RECRUIT")
            if pending is None or pending["content"]["recruit"]["ticket"] != ticket_id:
                return
            if ticket["state"] != 1 or not 0 <= char_idx < len(ticket["list"]):
                self.response.update(result=1, error="Unavailable recruit option")
                return
        char_obj = self.player_data["rlv2"]["current"]["inventory"]["recruit"][
            ticket_id
        ]["list"][char_idx].copy()
        self.finish_recruit(current, ticket_id, char_obj, option_id=str(char_idx))

    def finish_recruit(self, current, ticket_id, char_obj, *, option_id=None):
        promotion_slot = None
        if self.player_data.is_opening:
            ticket = current["inventory"]["recruit"][ticket_id]
            quote_opening_recruits(
                opening_roguelike_theme(self.theme_id), current, [char_obj], ticket["id"],
                initial=opening_initial_recruit(current, ticket),
            )
            promotion_slot = (
                opening_month_team_promotion_slot(current, char_obj)
                or opening_troop_promotion_slot(current, char_obj)
            )
            if char_obj["isUpgrade"] and promotion_slot is None:
                self.response.update(result=1, error="Unavailable upgrade option")
                return
            if promotion_slot is None and any(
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
                spend_recruit_once_relics(opening_roguelike_theme(self.theme_id), current)
                refresh_opening_recruit_quotes(self.player_data)
            buffs, spent_relic = opening_recruit_char_buffs(
                opening_roguelike_theme(self.theme_id), current, ticket["id"], upgrade=promotion_slot is not None,
            )
            char_obj["charBuff"] = [*char_obj["charBuff"], *buffs]
            if spent_relic is not None:
                mark_relic_spent(current, spent_relic)
            if option_id is not None:
                self.commit_opening_squad_direct_upgrade(current, ticket_id, option_id)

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
        if self.player_data.is_opening and self.theme_id == "rogue_6":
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

        if self.player_data.is_opening:
            blackflow_recruit = {}
            if self.theme_id == "rogue_6":
                blackflow_recruit["isTemporary"] = char_obj["type"] == "FREE"
                if char_obj["type"] == "ASSIST" and promotion_slot is None:
                    blackflow_recruit["isAssist"] = True
            record_opening_roguelike_fact(
                self.player_data, "recruit", ticketId=ticket_id, charId=char_obj["charId"],
                isUpgrade=promotion_slot is not None, hopeCost=char_obj["population"], **blackflow_recruit,
            )
            if self.theme_id == "rogue_6" and promotion_slot is None:
                apply_blackflow_goods(current, self.player_data.extra_save.save_obj[RUN_PROGRESS], "recruit")
        self.response.update({"chars": [char_obj]})

    @staticmethod
    def close_initial_support_offer(ticket):
        if "needAssist" not in ticket or not ticket["needAssist"]:
            return
        ticket["needAssist"] = False
        for key in ("assistList", "starFriendAssistList"):
            if key in ticket:
                del ticket[key]

    def rlv2_closeRecruitTicket(self):
        ticket_id = str(self.request_json["id"])
        if self.player_data.is_opening:
            current = self.player_data["rlv2"]["current"]
            active = opening_roguelike_pending(current, "RECRUIT")
            tickets = current["inventory"]["recruit"]
            if active is None:
                if (opening_roguelike_pending(current, "GAME_INIT_RECRUIT") is not None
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

        if self.player_data.is_opening and self.theme_id == "rogue_6":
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
                if nodes[after]["pos"].copy() not in nodes[before]["next"].copy():
                    return self.movement_error()
            if moving:
                grid = current["module"]
                grid_nodes = grid["gridZone"]["zones"][zone["id"]]["nodes"] if "gridZone" in grid else {}
                for intermediate in route[1:-1]:
                    node = nodes[intermediate]
                    if (node["type"] != GRID_EMPTY or self.node_requires_battle(node)) and (
                        intermediate not in grid_nodes or grid_nodes[intermediate]["state"] != 2
                    ):
                        return self.movement_error()
                self.grid_path = route[1:]

        destination = nodes[route[-1]]
        self.request_json["to"] = destination["pos"].copy()
        if battle and not self.request_json.get("stageId") and (stage_id := self.node_stage(destination)) is not None:
            self.request_json["stageId"] = stage_id
        return True

    def rlv2_gridZone_moveAndBattleStart(self):
        if self.convert_gridZone_req(battle=True):
            self.rlv2_moveAndBattleStart()

    def rlv2_gridZone_moveTo(self):
        if self.convert_gridZone_req():
            self.rlv2_moveTo()


class Rlv2Theme1BasicManager(NodeSceneRoute, Rlv2BasicManager):
    def has_phantom_silence(self):
        return self.procedural_seed() is not None and self.player_data.extra_save.save_obj[
            RUN_PROGRESS
        ].get(PHANTOM_SILENCE)

    def is_opening_scene(self, scene_id):
        if self.has_phantom_silence() and phantom_silence_choices(scene_id) is not None:
            return True
        return super().is_opening_scene(scene_id)

    def opening_scene(self, scene_id):
        if self.has_phantom_silence() and (choices := phantom_silence_choices(scene_id)):
            return route_scene(self.theme_id, scene_id, choices, {})
        return super().opening_scene(scene_id)

    def select_opening_scene(self, scene_id):
        if not self.has_phantom_silence() or phantom_silence_choices(scene_id) is None:
            return super().select_opening_scene(scene_id)

        current = self.player_data["rlv2"]["current"]
        player = current["player"]
        choice_id = self.request_json.get("choice")
        pending = opening_roguelike_pending(current, "SCENE")["content"]["scene"]
        if choice_id not in pending["choices"] or not pending["choices"][choice_id]:
            self.response.update(result=1, error="Unavailable Integrated Strategies choice")
            return

        choice = opening_roguelike_theme(self.theme_id)["choices"][choice_id]
        stage_id = None
        if choice["type"] == "TRADE":
            floor = player["cursor"]["zone"] - self.get_zone_idx(0) + 1
            relic_ids = (item["id"] for _, item in current["inventory"]["relic"])
            stage_id = phantom_silence_battle(scene_id, choice_id, floor=floor, relic_ids=relic_ids)
            if stage_id is None:
                self.response.update(result=1, error="Unavailable Integrated Strategies battle")
                return

        self.record_node_fact("choice_resolve", sceneId=scene_id, choiceId=choice_id)
        self.response["items"] = []
        if next_scene := choice["nextSceneId"]:
            self.show_opening_scene(next_scene)
        elif stage_id is not None:
            node = self.get_current_node()
            node["stage"] = stage_id
            node["type"] = self.get_node_type_int(self.theme_id, self.NodeType.BATTLE)
            del node["realContent"]
            player["state"] = "WAIT_MOVE"
            player["pending"] = []
            self.player_data.extra_save.save_obj[RUN_PROGRESS]["awaiting_battle"] = True
        else:
            self.finish_opening_scene()

    def replay_phantom_choice(self, choice_id):
        current = self.player_data["rlv2"]["current"]
        player = current["player"]
        cursor = player["cursor"]
        position = cursor["position"]
        progress = self.player_data.extra_save.save_obj[RUN_PROGRESS]
        facts = progress.get("facts", ())
        if position is None or not facts:
            return

        last = facts[-1]
        node = self.get_current_node()
        floor = cursor["zone"] - self.get_zone_idx(0) + 1
        if (
            last["kind"] != "choice_resolve" or last["choiceId"] != choice_id
            or phantom_silence_choices(last["sceneId"]) is None
            or last["floor"] != floor or last["nodeId"] != node["index"]
        ):
            return

        choice = opening_roguelike_theme(self.theme_id)["choices"][choice_id]
        pending = opening_roguelike_pending(current, "SCENE")
        if pending is not None and pending["content"]["scene"]["id"] == choice["nextSceneId"]:
            self.response["items"] = []
            self.replay_player_pending(player, position.copy())
            return self.movement_response()

        battle = opening_roguelike_pending(current, "BATTLE")
        if not (progress.get("awaiting_battle") or battle is not None):
            return
        relic_ids = (item["id"] for _, item in current["inventory"]["relic"])
        stage = phantom_silence_battle(last["sceneId"], choice_id, floor=floor, relic_ids=relic_ids)
        if stage is None or "stage" not in node or node["stage"] != stage:
            return

        self.response["items"] = []
        self.replay_player_pending(player, position.copy())
        zone, node_id = str(cursor["zone"]), node["index"]
        self.replay_delta["rlv2"]["current"]["map"] = {"zones": {zone: {"nodes": {node_id: copy_mission_state(node)}}}}
        return self.movement_response(deleted={"rlv2": {"current": {"map": {"zones": {
            zone: {"nodes": {node_id: ["realContent"]}},
        }}}}})

    def rlv2_selectChoice(self):
        if self.has_phantom_silence():
            replay = self.replay_phantom_choice(self.request_json.get("choice"))
            if replay is not None:
                return replay
        return super().rlv2_selectChoice()

    def rlv2_finishBattleReward(self):
        if not self.has_phantom_silence():
            return super().rlv2_finishBattleReward()

        current = self.player_data["rlv2"]["current"]
        player = current["player"]
        cursor = player["cursor"]
        floor = cursor["zone"] - self.get_zone_idx(0) + 1
        relic_ids = (item["id"] for _, item in current["inventory"]["relic"])
        if opening_roguelike_pending(current, "BATTLE_REWARD") is None:
            if (
                floor == 6 and cursor["position"] is None
                and player["state"] == "WAIT_MOVE" and not len(player["pending"])
                and (destination := phantom_silence_floor(floor, relic_ids))
            ):
                zone = current["map"]["zones"][str(cursor["zone"])]
                if any(node["stage"] in destination["stages"] for _, node in zone["nodes"] if "stage" in node):
                    self.replay_player_pending(player, None)
                    self.replay_delta["rlv2"]["current"]["map"] = {"zones": {str(cursor["zone"]): copy_mission_state(zone)}}
            return

        if floor == 5:
            node = self.get_current_node()
            progress = self.player_data.extra_save.save_obj[RUN_PROGRESS]
            battle = next(
                (fact for fact in reversed(progress.get("facts", ())) if fact["kind"] == "battle_finish"),
                None,
            )
            if (
                battle and battle["floor"] == floor and battle["nodeId"] == node["index"]
                and battle["stageId"] == node["stage"]
                and phantom_silence_continues(node["stage"], floor=floor, won=battle["won"], relic_ids=relic_ids)
            ):
                player["state"] = "WAIT_MOVE"
                player["pending"] = []
                self.leave_node(advance_floor=True)
                return

        return super().rlv2_finishBattleReward()

    def get_stage_floor(self, stage_id):
        if stage_id in PHANTOM_SILENCE_STAGE_FLOORS and self.has_phantom_silence():
            return PHANTOM_SILENCE_STAGE_FLOORS[stage_id]
        return super().get_stage_floor(stage_id)

    def get_floor_difficulty(self, mode, mode_grade):
        return 0


class Rlv2Theme2BasicManager(MissionRoute, NodeSceneRoute, Rlv2BasicManager):
    battle_dice_spent = 0

    def current_knight_route(self):
        return self.player_data.extra_save.save_obj.get(RUN_PROGRESS, {}).get(MIZUKI_KNIGHT)

    def is_opening_scene(self, scene_id):
        if self.player_data.is_opening and self.current_knight_route() and scene_id in (KNIGHT_SCENE, KNIGHT_JOIN_SCENE):
            return True
        return super().is_opening_scene(scene_id)

    def opening_scene(self, scene_id):
        if not self.current_knight_route() or scene_id not in (KNIGHT_SCENE, KNIGHT_JOIN_SCENE):
            return super().opening_scene(scene_id)

        current = self.player_data["rlv2"]["current"]
        population = current["player"]["property"]["population"]
        choices = mizuki_knight_choices(scene_id, population["max"] - population["cost"])
        pending = route_scene(
            self.theme_id, scene_id, choices, {KNIGHT_JOIN_CHOICE: [(GRACE83, 1)]},
            costs={KNIGHT_JOIN_CHOICE: [("rogue_2_population", 2)]},
        )
        pending["content"]["scene"]["choices"] = {choice: int(enabled) for choice, enabled in choices.items()}
        return pending

    def select_opening_scene(self, scene_id):
        if scene_id != KNIGHT_SCENE or self.request_json.get("choice") != KNIGHT_JOIN_CHOICE:
            return super().select_opening_scene(scene_id)

        current = self.player_data["rlv2"]["current"]
        player = current["player"]
        cursor = player["cursor"]
        pending = opening_roguelike_pending(current, "SCENE")["content"]["scene"]
        node = self.get_current_node()
        if (
            not pending["choices"][KNIGHT_JOIN_CHOICE] or cursor["zone"] != self.get_zone_idx(2)
            or "realContent" not in node or node["realContent"]["scene"] != KNIGHT_SCENE
            or len(node["next"]) != 1
        ):
            self.response.update(result=1, error="Unavailable Integrated Strategies choice")
            return

        position = node["next"][0]
        nodes = current["map"]["zones"][str(cursor["zone"])]["nodes"]
        successor = nodes[self.get_node_idx(position["x"], position["y"])]
        bound = mizuki_knight_bind(
            self.current_knight_route(), successor_node_id=successor["index"],
            successor_stage_id=successor["stage"] if "stage" in successor else None,
        )
        if bound is None:
            self.response.update(result=1, error="Unavailable knight escort")
            return

        super().select_opening_scene(scene_id)
        if self.response.get("result") != 1:
            self.player_data.extra_save.save_obj[RUN_PROGRESS][MIZUKI_KNIGHT] = bound

    def has_mizuki_squad_dice(self, current):
        return self.procedural_seed() is not None and "dice" in current["module"]

    def has_normal_squad_levels(self, current):
        game = current["game"]
        return self.has_mizuki_squad_dice(current) and game["mode"] in ("NORMAL", "EASY") and game["predefined"] is None

    def prepare_procedural_floor(self, zone, floor, types):
        current = self.player_data["rlv2"]["current"]
        if self.has_mizuki_squad_dice(current):
            theme = opening_roguelike_theme(self.theme_id)
            stash = current["module"]["dice"]
            self.apply_mizuki_squad_dice(theme, current)
            if floor > 1:
                stash["count"] += sum(
                    int(fields["count"]["value"])
                    for fields in squad_buff_fields(theme, current, "zone_into_reward")
                    if fields["id"]["valueStr"] == "rogue_2_dice"
                )
            elif self.has_normal_squad_levels(current):
                limit = next((
                    int(fields["up"]["value"])
                    for fields in squad_buff_fields(theme, current, "level_limitation_up")
                ), 0)
                # The level table also includes the extra level unlocked by the squad.
                current["player"]["property"]["maxLevel"] = 10 + limit
        return super().prepare_procedural_floor(zone, floor, types)

    def replay_player_pending(self, player, position):
        super().replay_player_pending(player, position)
        current = self.player_data["rlv2"]["current"]
        if self.has_mizuki_squad_dice(current):
            delta = self.replay_delta["rlv2"]["current"]
            delta["module"] = {"dice": current["module"]["dice"].copy()}

    def apply_mizuki_squad_dice(self, theme, current):
        stash = current["module"]["dice"]
        if stash["id"] == "rogue_2_dice_1":
            selected = next((
                fields["id"]["valueStr"] for fields in squad_buff_fields(theme, current, "set_dice")
            ), None)
            if selected and selected != stash["id"]:
                stash["id"] = selected

    def has_battle_dice(self, current):
        return self.player_data.is_opening and "dice" in current["module"]

    def start_battle_pending(self, *, bound_stage_id=None):
        super().start_battle_pending(bound_stage_id=bound_stage_id)
        current = self.player_data["rlv2"]["current"]
        if self.has_battle_dice(current) and opening_challenge_variant(current["game"]) != WATER_PERCEPTION:
            sides = water_dice_definition(current)["diceFaceCount"]
            if sides != 6:
                player = current["player"]
                pending = player["pending"].copy()
                battle = pending[0]["content"]["battle"]
                battle["diceRoll"] = [randint(1, sides) for _ in battle["diceRoll"]]
                player["pending"] = pending

    def read_opening_battle_result(self, current, pending, stage_id):
        result, special = super().read_opening_battle_result(current, pending, stage_id)
        self.battle_dice_spent = 0
        if result is not None and self.has_battle_dice(current) and (
            issued := issued_battle_dice(pending["content"]["battle"])
        ):
            token, cnt = issued
            spent = spent_battle_dice(self.request_json, token)
            self.battle_dice_spent = min(spent, cnt, current["module"]["dice"]["count"])
        return result, special

    def accepted_battle_route_reward(self, current, stage_id, result, reward):
        if result[0]:
            theme = opening_roguelike_theme(self.theme_id)
            amount = sum(
                int(fields["count"]["value"])
                for fields in squad_buff_fields(theme, current, "battle_extra_reward")
                if fields["id"]["valueStr"] == "rogue_2_hp"
            )
            if amount:
                hp = current["player"]["property"]["hp"]
                healed = min(amount, hp["max"] - hp["current"])
                hp["current"] += healed
                reward["earn"]["hp"] += healed
            if self.battle_dice_spent:
                current["module"]["dice"]["count"] -= self.battle_dice_spent
                record_opening_roguelike_fact(
                    self.player_data, "item_cost", itemId=DICE_ITEM, count=self.battle_dice_spent, source="battle",
                )
            self.record_mission_battle(current, self.battle_dice_spent)
            if relic_id := extra_battle_relic(theme, current, reward["rewards"]):
                reward["rewards"].append({
                    "index": len(reward["rewards"]), "done": False,
                    "items": [{"sub": 0, "id": relic_id, "count": 1}],
                })
            count_layer_battle(theme, current, self.player_data.extra_save.save_obj[RUN_PROGRESS])
        return super().accepted_battle_route_reward(current, stage_id, result, reward)

    def rlv2_diceChoice(self):
        module = self.player_data["rlv2"]["current"]["module"]
        before = module["dice"]["count"] if "dice" in module else 0
        super().rlv2_diceChoice()
        if (spent := before - (module["dice"]["count"] if "dice" in module else 0)) > 0:
            record_opening_roguelike_fact(
                self.player_data, "item_cost", itemId=DICE_ITEM, count=spent, source="reroll",
            )

    def knight_battle_context(self, current):
        node = self.get_current_node()
        return {
            "floor": current["player"]["cursor"]["zone"] - self.get_zone_idx(0) + 1,
            "node_id": node["index"], "stage_id": node["stage"], "has_relic": has_route_relic(current, GRACE83),
        }

    def rlv2_finishBattleReward(self):
        if not self.player_data.is_opening:
            return super().rlv2_finishBattleReward()

        current = self.player_data["rlv2"]["current"]
        if (knight := self.current_knight_route()) and opening_roguelike_pending(current, "BATTLE_REWARD") is not None:
            progress = self.player_data.extra_save.save_obj[RUN_PROGRESS]
            battle = next(
                (fact for fact in reversed(progress.get("facts", ())) if fact["kind"] == "battle_finish"),
                None,
            )
            if escorted := mizuki_knight_acknowledge(knight, battle=battle, **self.knight_battle_context(current)):
                progress[MIZUKI_KNIGHT] = escorted

        ascension = self.current_mizuki_ascension(current)
        if ascension is None:
            return super().rlv2_finishBattleReward()

        player = current["player"]
        cursor = player["cursor"]
        floor = cursor["zone"] - self.get_zone_idx(0) + 1
        if opening_roguelike_pending(current, "BATTLE_REWARD") is None:
            destination = mizuki_ascension_floor(ascension, floor)
            if (
                destination and "zoneId" in destination
                and player["state"] == "WAIT_MOVE" and not len(player["pending"])
                and cursor["position"] is None and cursor["zone"] == destination["index"]
            ):
                zone = current["map"]["zones"][str(cursor["zone"])]
                if zone["id"] == destination["zoneId"]:
                    self.replay_player_pending(player, None)
                    delta = self.replay_delta["rlv2"]["current"]
                    delta["player"].update(toEnding=player["toEnding"], chgEnding=player["chgEnding"])
                    delta["map"] = {"zones": {str(cursor["zone"]): zone.copy()}}
            return

        if floor == 5:
            node = self.get_current_node()
            if mizuki_ascension_continues(ascension, stage_id=node["stage"]):
                progress = self.player_data.extra_save.save_obj[RUN_PROGRESS]
                battle = next(
                    (fact for fact in reversed(progress.get("facts", ())) if fact["kind"] == "battle_finish"),
                    None,
                )
                if (
                    battle and battle["won"] and battle["floor"] == floor
                    and battle["nodeId"] == node["index"] and battle["stageId"] == node["stage"]
                ):
                    player["state"] = "WAIT_MOVE"
                    player["pending"] = []
                    self.leave_node(advance_floor=True)
                    return

        return super().rlv2_finishBattleReward()

    def rlv2_createGame(self):
        super().rlv2_createGame()
        if self.player_data.is_opening:
            talents = self.player_data["rlv2"]["outer"][self.theme_id]["buff"]["unlocked"]
            progress = self.player_data.extra_save.save_obj[RUN_PROGRESS]
            progress[WATER_REROLL_AVAILABLE] = (
                WATER_SELF_REVIEW in talents and bool(talents[WATER_SELF_REVIEW])
            )
            current = self.player_data["rlv2"]["current"]
            if opening_challenge_variant(current["game"]) == WATER_PERCEPTION:
                initialize_water(current, 70)

    def get_unkeep_buff(self):
        unkeep_buff = super().get_unkeep_buff()
        if self.player_data.is_opening:
            current = self.player_data["rlv2"]["current"]
            theme = opening_roguelike_theme(self.theme_id)
            if (knight := self.current_knight_route()) and mizuki_knight_activation(
                knight, **self.knight_battle_context(current),
            ):
                unkeep_buff.extend(
                    buff.copy() for _, buff in theme["relics"][GRACE83]["buffs"]
                    if buff["key"] == "level_hidden_group_enable"
                )
            for _, owned in current["buff"]["squadBuff"]:
                buff_id = owned["buffId"]
                if buff_id in theme["squadBuffData"]:
                    unkeep_buff.extend(theme["squadBuffData"][buff_id]["buffs"].copy())
            unkeep_buff.extend(battle_layer_buffs(
                theme, current, self.player_data.extra_save.save_obj.get(RUN_PROGRESS, {}).get(LAYER_BATTLES, {}),
            ))
            if self.has_battle_dice(current):
                if self.has_mizuki_squad_dice(current):
                    self.apply_mizuki_squad_dice(theme, current)
                limit = next((
                    int(fields["count"]["value"])
                    for fields in squad_buff_fields(theme, current, "battle_dice_up")
                ), 1)
                return unkeep_buff + water_battle_dice_buffs(current, theme, limit=limit)

        unkeep_buff.append(
            {
                "key": "misc_insert_token_card",
                "blackboard": [
                    {"key": "token_key", "valueStr": "trap_089_dice3"},
                    {"key": "level", "value": 1},
                    {"key": "skill", "value": 0},
                    {"key": "cnt", "value": 99},
                ],
            }
        )

        return unkeep_buff

    def get_stage_buff_lst(self, floor_difficulty):
        stage_id = self.request_json["stageId"]

        stage_floor = self.get_stage_floor(stage_id)

        stage_buff_lst = []

        if floor_difficulty == 16:
            atk_floor_difficulty_rate = 1 + 0.01 * 20
            hp_floor_difficulty_rate = 1 + 0.01 * 20
        elif floor_difficulty == 17:
            atk_floor_difficulty_rate = 1 + 0.01 * 20
            hp_floor_difficulty_rate = 1 + 0.01 * 25
        elif floor_difficulty == 18:
            atk_floor_difficulty_rate = 1 + 0.01 * 20
            hp_floor_difficulty_rate = 1 + 0.01 * 30
        else:
            atk_floor_difficulty_rate = 1 + 0.01 * floor_difficulty
            hp_floor_difficulty_rate = 1 + 0.01 * floor_difficulty

        stage_buff_lst += [
            {
                "key": "zone_into_buff",
                "blackboard": [
                    {"key": "buff", "valueStr": "global_buff_normal"},
                    {"key": "key", "valueStr": "enemy_atk_down"},
                    {"key": "atk", "value": atk_floor_difficulty_rate},
                ],
            },
            {
                "key": "zone_into_buff",
                "blackboard": [
                    {"key": "buff", "valueStr": "global_buff_normal"},
                    {"key": "key", "valueStr": "enemy_max_hp_down"},
                    {"key": "max_hp", "value": hp_floor_difficulty_rate},
                ],
            },
        ]

        for i in range(stage_floor):
            stage_buff_lst += [
                {
                    "key": "global_buff_normal",
                    "blackboard": [
                        {"key": "key", "valueStr": "enemy_atk_down"},
                        {"key": "atk", "value": atk_floor_difficulty_rate},
                    ],
                },
                {
                    "key": "global_buff_normal",
                    "blackboard": [
                        {"key": "key", "valueStr": "enemy_max_hp_down"},
                        {"key": "max_hp", "value": hp_floor_difficulty_rate},
                    ],
                },
            ]
        return stage_buff_lst


install_mission_refresh(Rlv2Theme2BasicManager)


class Rlv2Theme3BasicManager(NodeSceneRoute, Rlv2BasicManager):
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
                opening_roguelike_theme(self.theme_id), current, band, int(faketime()), normal_run(self),
            )

    def leave_node(self, *, advance_floor=False):
        if self.procedural_seed() is None:
            return super().leave_node(advance_floor=advance_floor)
        current = self.player_data["rlv2"]["current"]
        cursor = current["player"]["cursor"]
        before = cursor["zone"]
        self.pay_totem_passage(current)
        super().leave_node(advance_floor=advance_floor)
        if cursor["zone"] != before:
            self.enter_sami_floor(current)

    theme_reward_types = frozenset({"VISION", "TOTEM"})
    theme_cost_types = frozenset({"CHAOS"})

    def grant_theme_reward(self, current, reward):
        if reward["type"] == "VISION":
            sami_route.add_vision(current, reward["count"])
        else:
            sami_route.initialize(current)
            reward["instId"] = sami_route.add_sigil(current, reward["id"], int(faketime()))

    def pay_theme_cost(self, current, cost):
        self.sami_collapse(cost["count"], "scene")
        self.record_node_fact("chaos_gain", count=cost["count"])

    def scale_node_gain(self, current, node, item_id, count):
        if "attach" not in node:
            return count
        theme = opening_roguelike_theme(self.theme_id)
        scaled = totem_rules.scaled_gain(theme, node["attach"].copy(), item_id, count)
        if scaled != count and theme["items"][item_id]["type"] == "HP":
            hp = current["player"]["property"]["hp"]
            scaled = min(scaled, max(count, hp["max"] - hp["current"]))
        return scaled

    def on_node_finished(self, current, kind):
        node = self.get_current_node()
        seed = self.player_data.extra_save.save_obj[RUN_PROGRESS]["map_seed"]
        rng = Random(f"{seed}:event-drop:{self.logical_floor(current['player']['cursor']['zone'])}:{node['index']}")
        theme = opening_roguelike_theme(self.theme_id)
        item_id = totem_rules.event_drop(theme, sami_route.totem_definitions(), rng)
        if item_id is None:
            return
        sami_route.initialize(current)
        sami_route.add_sigil(current, item_id, int(faketime()))
        record_opening_roguelike_fact(self.player_data, "item_gain", itemId=item_id, count=1, source="event")
        self.response["items"] = [*self.response["items"], {"id": item_id, "count": 1, "type": "TOTEM"}]

    def resolve_node_pool(self, pool_id, key):
        if pool_id != "pool_all_totem":
            return pool_id
        pool = totem_rules.supported_pool(opening_roguelike_theme(self.theme_id), sami_route.totem_definitions())
        return Random(key).choice(pool)

    def sami_collapse(self, delta, source):
        """Change the collapse value once, migrating an old save first; returns the applied change."""
        current = self.player_data["rlv2"]["current"]
        sami_route.initialize(current)
        chaos = current["module"]["chaos"]
        rule = collapse_rules.rule_name(current["game"])
        collapse_rules.migrate_collapse(chaos, self.player_data.extra_save.save_obj[RUN_PROGRESS], rule)
        before = collapse_rules.read_chaos(chaos)
        result = collapse_rules.change_collapse(before, delta, rule=rule)
        change = result["deltaChaos"]["dValue"]
        if change:
            collapse_rules.store_collapse(chaos, result)
            self.record_node_fact(
                "chaos_change", source=source, delta=delta, preValue=before["value"],
                value=result["value"], preLevel=before["level"], afterLevel=result["level"],
                gained=result["gained"], lost=result["lost"],
            )
        return change

    def sami_node_types(self):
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
        theme = opening_roguelike_theme(self.theme_id)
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
                elif item_id in theme["items"]:
                    apply_run_resource(prop, theme["items"][item_id]["type"], count)
                else:
                    continue
                record_opening_roguelike_fact(
                    self.player_data, "item_gain", itemId=item_id, count=count, source="totem",
                )

    def enter_sami_floor(self, current):
        """Floor-entry sequence: foreseen tablet, interlayer collapse, squad vision, foresight."""
        cursor = current["player"]["cursor"]
        zone = current["map"]["zones"][str(cursor["zone"])]
        progress = self.player_data.extra_save.save_obj[RUN_PROGRESS]
        theme = opening_roguelike_theme(self.theme_id)
        game = current["game"]
        accumulates = collapse_rules.accumulates(game)
        if accumulates:
            sami_route.initialize(current)
        module = current["module"]
        if "totem" in module and module["totem"]["predictTotemId"]:
            item_id = module["totem"]["predictTotemId"]
            sami_route.add_sigil(current, item_id, int(faketime()))
            module["totem"]["predictTotemId"] = None
            record_opening_roguelike_fact(
                self.player_data, "item_gain", itemId=item_id, count=1, source="predict",
            )
        if accumulates and zone["id"] in collapse_rules.INTERLAYER_ZONES:
            growth = 3
            if game["mode"] == "NORMAL" and game["modeGrade"] >= 15:
                growth += sum(
                    1 for fact in progress.get("facts", ())
                    if fact["kind"] == "chaos_change" and fact["source"] == "floor"
                )
            self.sami_collapse(growth, "floor")
        band = progress.get("band")
        if band:
            sami_route.grant_squad_floor(theme, current, band, zone["id"])
        if accumulates:
            self.roll_sami_foresight(current, theme, band)

    def roll_sami_foresight(self, current, theme, band):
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
        record_opening_roguelike_fact(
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
        if opening_roguelike_pending(current, "PREDICT") is None:
            position = player["cursor"]["position"]
            self.replay_player_pending(player, position.copy() if position is not None else None)
            return
        player["state"] = "WAIT_MOVE"
        player["pending"] = []
        record_opening_roguelike_fact(
            self.player_data, "sami_predict_confirm", floor=self.logical_floor(player["cursor"]["zone"]),
        )

    def rlv2_battleFinish(self):
        if not self.player_data.is_opening:
            return super().rlv2_battleFinish()
        current = self.player_data["rlv2"]["current"]
        progress = self.player_data.extra_save.save_obj.get(RUN_PROGRESS, {})
        if opening_roguelike_pending(current, "BATTLE") is None:
            return super().rlv2_battleFinish()
        hp_before = current["player"]["property"]["hp"]["current"]
        facts_before = len(progress.get("facts", ()))
        super().rlv2_battleFinish()
        accepted = next(
            (fact for fact in progress.get("facts", ())[facts_before:] if fact["kind"] == "battle_finish"), None,
        )
        game = current["game"]
        if accepted is None or not collapse_rules.accumulates(game):
            return
        delta = 0
        if not accepted["won"] or accepted["remainingLife"] is not None:
            perfect = accepted["won"] and accepted["remainingLife"] >= hp_before
            if not perfect:
                delta = 1 + int(game["mode"] == "NORMAL" and game["modeGrade"] >= 3)
            if progress.get("band"):
                delta += sami_route.squad_collapse_delta(
                    opening_roguelike_theme(self.theme_id), progress["band"], perfect,
                )
        change = self.sami_collapse(delta, "battle")
        current["module"]["chaos"]["lastBattleGain"] = change

    def rlv2_createGame(self):
        super().rlv2_createGame()
        if not self.player_data.is_opening:
            return
        current = self.player_data["rlv2"]["current"]
        game = current["game"]
        progress = self.player_data.extra_save.save_obj[RUN_PROGRESS]
        progress[collapse_rules.MODEL_MARKER] = collapse_rules.MODEL
        if game["mode"] != "NORMAL" or game["modeGrade"] != 0 or game["predefined"]:
            return
        outer = self.player_data["rlv2"]["outer"][self.theme_id]
        talents = outer["buff"]["unlocked"]
        abyss = sami_abyss_eligible(
            game, outer["record"],
            has_talent=sami_route.ABYSS_TALENT in talents and bool(talents[sami_route.ABYSS_TALENT]),
        )
        extra = self.player_data.extra_save.save_obj
        times = extra.get(NORMAL_ENDING_TIMES, {}).get(self.theme_id, {})
        theme = opening_roguelike_theme(self.theme_id)
        eternity = sami_eternity_eligible(times, enroll_time=theme["enrolls"]["rogue_3_enroll_2"]["enrollTime"])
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
        if player["state"] != "WAIT_MOVE" or len(player["pending"]) or progress.get("awaiting_battle"):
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
        types = self.sami_node_types()
        hosts = progress[NODE_HOSTS][zone_key] if NODE_HOSTS in progress and zone_key in progress[NODE_HOSTS] else {}
        kinds = {key: totem_rules.node_kind(node, types, hosts.get(key)) for key, node in nodes.items()}
        position = cursor["position"].copy() if cursor["position"] is not None else None
        pool = totem_rules.candidates(
            layout, effect, nodes, kinds, totem_rules.origin_node(nodes, position),
        )
        floor = self.logical_floor(cursor["zone"])
        rng = Random(f"{progress['map_seed']}:totem:{floor}:{len(progress.get('facts', ()))}")
        targets = totem_rules.pick_targets(layout, pool, requested, rng) if pool else None
        if targets is None:
            return self.unavailable_theme_action()

        plan = totem_rules.effect_plan(layout, effect, targets)
        hosted_kind = plan["retype"] if plan["retype"] in NODE_KINDS else None
        if hosted_kind is not None and not self.can_retype_targets(cursor["zone"], targets, hosted_kind):
            return self.unavailable_theme_action()
        for piece in chosen:
            piece["used"] = True
        current["module"]["totem"]["totemPiece"] = pieces
        live_nodes = current["map"]["zones"][zone_key]["nodes"]
        prop = player["property"]
        for key in targets:
            node = live_nodes[key]
            if key in plan["attach"]:
                node["attach"] = (node["attach"].copy() if "attach" in node else []) + plan["attach"][key]
            if plan["retype"]:
                refresh_route.release_host(self, cursor["zone"], node)
            if hosted_kind is not None:
                if not self.retype_node(cursor["zone"], key, hosted_kind):
                    return self.unavailable_theme_action()
            elif plan["retype"]:
                self.retype_totem_node(node, plan["retype"], floor, rng)
            for kind, count in plan["node"]:
                apply_run_resource(prop, kind, count)
        for kind, count in plan["once"]:
            apply_run_resource(prop, kind, count)
        change = self.sami_collapse(plan["collapse"], "totem")
        self.record_node_fact(
            "totem_use", totemIds=[slots["LOCATION"]["id"], slots["EFFECT"]["id"]], instIds=indices,
            targetNodeId=targets[0], targetNodeIds=targets, requestedNodeIds=requested,
            synergy=plan["synergy"], chaosDelta=change,
        )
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
        if (
            "zone_end" in target or "realContent" in target
            or not sami_route.valid_target(source, target, node_type)
        ):
            return self.unavailable_theme_action()
        for piece in chosen:
            piece["used"] = True
        current["module"]["totem"]["totemPiece"] = pieces
        put_scene(target, STORY, sami_route.PREMONITION)
        change = self.sami_collapse(-1, "totem")
        self.record_node_fact(
            "totem_use", totemIds=list(sami_route.SIGILS), instIds=indices, targetNodeId=target_id,
            targetNodeIds=[target_id], requestedNodeIds=requested, synergy=False, chaosDelta=change,
        )
        self.response["nodeIndex"] = [target_id]

    def can_retype_targets(self, zone_index, targets, kind):
        """Whether the node host can turn every target into `kind`; checked before anything is spent."""
        content = NODE_CONTENT.get(kind)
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
        types = self.sami_node_types()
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
        zone_key = str(self.get_zone_idx(fact["floor"] - 1))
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

    def current_sami_endings(self):
        return self.player_data.extra_save.save_obj.get(RUN_PROGRESS, {}).get(SAMI_LATE_ENDINGS)

    def sami_merchant_wish_location(self, current):
        cursor = current["player"]["cursor"]
        if cursor["zone"] != self.get_zone_idx(0) or cursor["position"] is None:
            return None
        zone = current["map"]["zones"][str(cursor["zone"])]
        node = self.get_current_node()
        if (
            zone["id"] == "zone_1" and node["type"] == SAMI_MERCHANT_WISH
            and "zone_end" in node and "stage" not in node
        ):
            return {"zoneIndex": cursor["zone"], "nodeId": node["index"]}

    def rlv2_moveTo(self):
        if not self.player_data.is_opening:
            return super().rlv2_moveTo()
        current = self.player_data["rlv2"]["current"]
        progress = self.player_data.extra_save.save_obj.get(RUN_PROGRESS, {})
        if opening_challenge_variant(current["game"], progress) != SAMI_MERCHANT:
            return super().rlv2_moveTo()

        player = current["player"]
        position = player["cursor"]["position"]
        wish = progress.get(SAMI_MERCHANT_WISH_BINDING)
        if (
            wish is not None and position is not None and self.request_json["to"] == position.copy()
            and opening_roguelike_pending(current, "BATTLE_REWARD") is not None
            and self.sami_merchant_wish_location(current) == wish
        ):
            self.replay_player_pending(player, position.copy())
            return

        super().rlv2_moveTo()
        if self.replay_delta is not None or self.response.get("result") == 1:
            return
        if (wish := self.sami_merchant_wish_location(current)) is None:
            return
        theme = opening_roguelike_theme(self.theme_id)
        relic = sami_merchant_wish_relic(available_run_relics(theme, current["inventory"]))
        rewards = [] if relic is None else [
            {"index": 0, "done": False, "items": [{"sub": 0, "id": relic, "count": 1}]},
        ]
        progress[SAMI_MERCHANT_WISH_BINDING] = wish
        player["state"] = "PENDING"
        self.queue_battle_reward({
            "earn": {"damage": 0, "hp": 0, "shield": 0, "exp": 0,
                     "populationMax": 0, "squadCapacity": 0, "maxHpUp": 0},
            "rewards": rewards, "show": "1", "state": 0, "isPerfect": 1,
        })

    def eternity_invitation_offer(self, current):
        endings = self.current_sami_endings()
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
        return eternity_route.sami_eternity_invitation_offer(
            route, node={
                "role": "shop", "nodeId": node["index"], "floor": self.logical_floor(cursor["zone"]),
                "zoneId": zone["id"], "pos": node["pos"].copy(),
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
            if offer := self.eternity_invitation_offer(current):
                gold_id = opening_roguelike_theme(self.theme_id)["gameConst"]["goldItemId"]
                goods.append({
                    "index": str(len(goods)), "itemId": offer["itemId"], "count": offer["count"],
                    "priceId": gold_id, "priceCount": offer["priceCount"], "origCost": offer["origCost"],
                    "displayPriceChg": false, "_retainDiscount": 1,
                })
        return goods

    def accept_opening_shop_goods(self, current, goods):
        if not any(good["itemId"] == eternity_route.ETERNITY_INVITATION for good in goods):
            return super().accept_opening_shop_goods(current, goods)
        if (offer := self.eternity_invitation_offer(current)) is None:
            self.unavailable_theme_action()
            return False
        self.current_sami_endings()["eternity"] = offer["routeOnPurchase"]
        return True

    def prepare_procedural_floor(self, zone, floor, types):
        endings = self.current_sami_endings()
        if endings is None:
            return zone
        current = self.player_data["rlv2"]["current"]
        destination = endings.get("destination")
        destination_floor = destination is not None and destination["floor"] == floor
        if destination_floor:
            zone["id"] = destination["zoneId"]
        eternity = eternity_route.sami_eternity_floor(
            endings.get("eternity"), floor=floor, zone_id=zone["id"], destination=destination,
            relic_ids=(item["id"] for _, item in current["inventory"]["relic"]),
        )
        if destination_floor:
            finale_scene = eternity["scene"] if eternity and "stageId" in eternity else None
            sami_route.put_route_finale(zone, self.get_node_idx, types["boss"], finale_scene, destination["stageId"])
        if eternity and "pos" in eternity:
            sami_route.add_eternity_change(zone, self.get_node_idx, eternity)
        if destination_floor:
            return zone
        route = endings["abyss"]
        plan = sami_abyss_floor(
            route, floor=floor, relic_ids=(item["id"] for _, item in current["inventory"]["relic"]),
        )
        if plan is None:
            return zone
        if not plan.get("requiresUrgent"):
            sami_route.add_abyss_scout(zone, self.get_node_idx, plan["scene"])
        else:
            for node in zone["nodes"].values():
                if (
                    node["pos"]["x"] == 2 and node["pos"]["y"] > 0
                    and sami_abyss_roadnet_group(floor=floor, stage_id=node.get("stage"), has_roadnet=True)
                ):
                    route["urgent"] = {"nodeId": node["index"], "stageId": node["stage"]}
                    break
        return zone

    def abyss_scene_choices(self, scene_id):
        endings = self.current_sami_endings()
        if endings is not None and endings["abyss"] is not None:
            chaos = self.player_data["rlv2"]["current"]["module"]["chaos"]
            return sami_abyss_choices(endings["abyss"], scene_id, has_active_paradigms=bool(len(chaos["chaosList"])))

    def eternity_scene_context(self, current, scene_id):
        if scene_id not in sami_route.ETERNITY_SCENES:
            return None
        endings = self.current_sami_endings()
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
        route = self.current_sami_endings()["eternity"]
        if (choices := eternity_route.sami_eternity_choices(route, **context)) is None:
            return None
        rewards = {}
        for choice in choices:
            effect = eternity_route.sami_eternity_choice(route, choice_id=choice, **context)
            if item_id := effect.get("relicId"):
                rewards[choice] = ((item_id, 1),)
        return route_scene(self.theme_id, scene_id, choices, rewards)

    def is_opening_scene(self, scene_id):
        if scene_id in sami_route.ETERNITY_SCENES:
            current = self.player_data["rlv2"]["current"]
            pending = opening_roguelike_pending(current, "SCENE")
            if pending is not None and pending["content"]["scene"]["id"] == scene_id:
                return self.eternity_scene_context(current, scene_id) is not None
            return self.eternity_scene(current, scene_id) is not None
        return self.abyss_scene_choices(scene_id) is not None or super().is_opening_scene(scene_id)

    def opening_scene(self, scene_id):
        if scene_id in sami_route.ETERNITY_SCENES:
            current = self.player_data["rlv2"]["current"]
            if pending := self.eternity_scene(current, scene_id):
                return pending
        choices = self.abyss_scene_choices(scene_id)
        if choices is not None:
            return sami_route.abyss_scene(scene_id, choices)
        return super().opening_scene(scene_id)

    def select_opening_scene(self, scene_id):
        current = self.player_data["rlv2"]["current"]
        if scene_id in sami_route.ETERNITY_SCENES:
            return self.select_eternity_scene(current, scene_id)
        if self.abyss_scene_choices(scene_id) is None:
            return self.select_collapsing_scene(current, scene_id)
        route = self.current_sami_endings()["abyss"]
        chaos = current["module"]["chaos"]
        choice_id = self.request_json.get("choice")
        pending = opening_roguelike_pending(current, "SCENE")["content"]["scene"]["choices"]
        effect = sami_abyss_choice(
            route, scene_id=scene_id, choice_id=choice_id, has_active_paradigms=bool(len(chaos["chaosList"])),
        )
        if effect is None or choice_id not in pending or not pending[choice_id]:
            self.response.update(result=1, error="Unavailable Integrated Strategies choice")
            return

        route["phase"] = effect["phase"]
        items = []
        if item_id := effect["relicId"]:
            self.add_run_relic(item_id)
            items.append({"id": item_id, "count": 1, "type": "RELIC"})
            record_opening_roguelike_fact(
                self.player_data, "item_gain", itemId=item_id, count=1, source="scene",
            )
        change = effect["chaosDelta"]
        if change:
            self.sami_collapse(change, "scene")
        if change > 0:
            self.record_node_fact("chaos_gain", count=change)

        self.record_node_fact("choice_resolve", sceneId=scene_id, choiceId=choice_id)
        self.response["items"] = items
        next_scene = opening_roguelike_theme(self.theme_id)["choices"][choice_id]["nextSceneId"]
        if next_scene:
            self.show_opening_scene(next_scene)
        else:
            self.finish_opening_scene()

    def select_collapsing_scene(self, current, scene_id):
        """Run a base scene choice, recording any collapse change its costs made."""
        if "chaos" not in current["module"] or self.procedural_seed() is None:
            return super().select_opening_scene(scene_id)
        self.sami_collapse(0, "scene")
        chaos = current["module"]["chaos"]
        before = collapse_rules.read_chaos(chaos)
        super().select_opening_scene(scene_id)
        if chaos["value"] != before["value"]:
            self.record_node_fact(
                "chaos_change", source="scene", delta=chaos["value"] - before["value"],
                preValue=before["value"], value=chaos["value"], preLevel=before["level"],
                afterLevel=chaos["level"], gained=max(0, chaos["level"] - before["level"]),
                lost=max(0, before["level"] - chaos["level"]),
            )

    def select_eternity_scene(self, current, scene_id):
        choice = self.request_json.get("choice")
        pending = opening_roguelike_pending(current, "SCENE")["content"]["scene"]["choices"]
        context = self.eternity_scene_context(current, scene_id)
        endings = self.current_sami_endings()
        effect = (
            eternity_route.sami_eternity_choice(endings["eternity"], choice_id=choice, **context)
            if context and choice in pending and pending[choice] else None
        )
        if effect is None:
            return self.unavailable_theme_action()
        if "route" in effect:
            endings["eternity"] = effect["route"]
        player = current["player"]
        items = []
        if item_id := effect.get("relicId"):
            self.add_run_relic(item_id)
            items.append({"id": item_id, "count": 1, "type": "RELIC"})
            record_opening_roguelike_fact(
                self.player_data, "item_gain", itemId=item_id, count=1, source="scene",
            )
        if delta := effect.get("resourceDelta"):
            apply_run_resource(player["property"], delta["kind"], delta["count"])
        self.record_node_fact("choice_resolve", sceneId=scene_id, choiceId=choice)
        self.response["items"] = items
        if following := effect.get("sceneId"):
            self.show_opening_scene(following)
        elif stage := effect.get("stageId"):
            node = self.get_current_node()
            node["stage"] = stage
            node["type"] = self.get_node_type_int(self.theme_id, self.NodeType.BATTLE)
            del node["realContent"]
            player["state"] = "WAIT_MOVE"
            player["pending"] = []
            self.player_data.extra_save.save_obj[RUN_PROGRESS]["awaiting_battle"] = True
        elif effect.get("leaveNode"):
            self.finish_opening_scene()

    def rlv2_selectChoice(self):
        endings = self.current_sami_endings()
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
        pending = opening_roguelike_pending(current, "SCENE")
        expected = opening_roguelike_theme(self.theme_id)["choices"][choice]["nextSceneId"]
        deleted = None
        if pending is not None:
            if pending["content"]["scene"]["id"] != expected:
                return
            self.replay_player_pending(player, cursor["position"].copy())
            if last["sceneId"].startswith("scene_ro3_ex2"):
                delta = self.replay_delta["rlv2"]["current"]
                delta["inventory"] = {"relic": copy_mission_state(current["inventory"]["relic"])}
                delta["player"]["property"] = {"capacity": player["property"]["capacity"], "hp": player["property"]["hp"].copy()}
        elif player["state"] == "WAIT_MOVE" and not len(player["pending"]):
            if choice == "choice_ro3_ex1_3" and progress.get("awaiting_battle"):
                zone_key, node_id = str(cursor["zone"]), node["index"]
                self.replay_player_pending(player, cursor["position"].copy())
                self.replay_delta["rlv2"]["current"]["map"] = {"zones": {
                    zone_key: {"nodes": {node_id: copy_mission_state(node)}},
                }}
                deleted = {"rlv2": {"current": {"map": {"zones": {
                    zone_key: {"nodes": {node_id: ["realContent"]}},
                }}}}}
            elif choice == "choice_leave" and not progress.get("awaiting_battle"):
                self.replay_player_pending(player, cursor["position"].copy())
        if self.replay_delta is not None:
            self.response["items"] = []
            return self.movement_response(deleted=deleted)

    def read_opening_battle_result(self, current, pending, stage_id):
        decoded, special = super().read_opening_battle_result(current, pending, stage_id)
        endings = self.current_sami_endings()
        if endings is None or not endings.get("eternity") or stage_id != eternity_route.ETERNITY_SPECIAL_STAGE:
            return decoded, special
        if decoded is None:
            return None, None
        floor = self.logical_floor(current["player"]["cursor"]["zone"])
        node_id = self.get_current_node()["index"]
        fact = {"floor": floor, "nodeId": node_id, "stageId": stage_id, "won": decoded[0]}
        plan = eternity_route.sami_eternity_after_battle(
            endings["eternity"], floor=floor, node_id=node_id, stage_id=stage_id, accepted_battle=fact,
            relic_ids=(item["id"] for _, item in current["inventory"]["relic"]),
        )
        if plan is None:
            return None, None
        life = life_after_battle(
            opening_roguelike_theme(self.theme_id), current, pending["content"]["battle"], decoded[2],
        )
        return decoded, {**plan, "remainingLife": life}

    def apply_special_opening_battle(self, plan, reward):
        self.current_sami_endings()["eternity"] = plan["route"]
        current = self.player_data["rlv2"]["current"]
        hp = current["player"]["property"]["hp"]
        remaining_life = plan["remainingLife"]
        damage = max(0, hp["current"] - remaining_life) if remaining_life is not None else 0
        if remaining_life is not None:
            hp["current"] = min(remaining_life, hp["max"])
        item_id = plan["rewardRelicId"]
        if item_id is None:
            queue_opening_roguelike_settlement(self.player_data)
            return
        reward["rewards"] = [{"index": 0, "done": False, "items": [{"sub": 0, "id": item_id, "count": 1}]}]
        reward["earn"]["damage"] = damage
        reward["earn"]["hp"] -= damage
        reward["isPerfect"] = int(damage == 0)
        self.queue_battle_reward(reward)

    def accepted_battle_route_reward(self, current, stage_id, result, reward):
        progress = self.player_data.extra_save.save_obj.get(RUN_PROGRESS, {})
        if (
            result[0] and "battleLog" in self.request_json
            and opening_challenge_variant(current["game"], progress) == SAMI_MERCHANT
        ):
            gold = opening_roguelike_theme(self.theme_id)["gameConst"]["goldItemId"]
            groups = reward["rewards"]
            for count in sami_merchant_chest_gold(stage_id, has_route_relic(current, SAMI_MERCHANT_LANCE)):
                groups.append({"index": len(groups), "done": False, "items": [
                    {"sub": 0, "id": gold, "count": count},
                ]})
        node = self.get_current_node()
        for group in reward["rewards"]:
            for item in group["items"]:
                item["count"] = self.scale_node_gain(current, node, item["id"], item["count"])
        if result[0] and collapse_rules.accumulates(current["game"]):
            self.add_totem_drop(current, stage_id, reward)
        return super().accepted_battle_route_reward(current, stage_id, result, reward)

    def add_totem_drop(self, current, stage_id, reward):
        node = self.get_current_node()
        theme = opening_roguelike_theme(self.theme_id)
        seed = self.player_data.extra_save.save_obj[RUN_PROGRESS]["map_seed"]
        rng = Random(f"{seed}:drop:{self.logical_floor(current['player']['cursor']['zone'])}:{node['index']}")
        dropped = totem_rules.battle_drop(
            theme, sami_route.totem_definitions(), theme["stages"][stage_id], rng, normal_run(self),
        )
        if dropped:
            groups = reward["rewards"]
            groups.append({
                "index": len(groups), "done": False, "exDrop": True, "exDropSrc": "TOTEM",
                "items": [{"sub": sub, "id": item_id, "count": 1} for sub, item_id in enumerate(dropped)],
            })

    def rlv2_chooseBattleReward(self):
        current = self.player_data["rlv2"]["current"]
        if self.player_data.is_opening and opening_roguelike_pending(current, "BATTLE_REWARD") is not None:
            pending = current["player"]["pending"].copy()
            group = next(
                (row for row in pending[0]["content"]["battleReward"]["rewards"]
                 if str(row["index"]) == str(self.request_json["index"])), None,
            )
            reward = None if group is None else next(
                (item for item in group["items"] if str(item["sub"]) == str(self.request_json["sub"])), None,
            )
            theme = opening_roguelike_theme(self.theme_id)
            if (
                reward is not None and not group["done"] and reward["id"] in theme["items"]
                and theme["items"][reward["id"]]["type"] == "TOTEM"
            ):
                if not self.accept_opening_battle_reward(current, reward):
                    return self.unavailable_theme_action()
                sami_route.initialize(current)
                sami_route.add_sigil(current, reward["id"], int(faketime()))
                group["done"] = true
                current["player"]["pending"] = pending
                record_opening_roguelike_fact(
                    self.player_data, "item_gain", itemId=reward["id"], count=1, source="battle",
                )
                return
        return super().rlv2_chooseBattleReward()

    def accept_opening_battle_reward(self, current, reward):
        progress = self.player_data.extra_save.save_obj.get(RUN_PROGRESS, {})
        wish = progress.get(SAMI_MERCHANT_WISH_BINDING)
        if wish is not None:
            return (
                opening_challenge_variant(current["game"], progress) == SAMI_MERCHANT
                and self.sami_merchant_wish_location(current) == wish
            )
        endings = self.current_sami_endings()
        route = endings.get("eternity") if endings is not None else None
        if route is None or reward["id"] != eternity_route.ETERNITY_FLUID:
            return super().accept_opening_battle_reward(current, reward)
        node = self.get_current_node()
        claimed = eternity_route.sami_eternity_after_claim(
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
            current = self.player_data["rlv2"]["current"]
            progress = self.player_data.extra_save.save_obj.get(RUN_PROGRESS, {})
            if (
                opening_challenge_variant(current["game"], progress) == SAMI_MERCHANT
                and has_route_relic(current, SAMI_MERCHANT_GOBLET)
            ):
                theme = opening_roguelike_theme(self.theme_id)
                buffs.extend(
                    buff.copy() for _, buff in theme["relics"][SAMI_MERCHANT_GOBLET]["buffs"]
                    if buff["key"] == "layer_char_attribute_add"
                )
        if self.player_data.is_opening and self.player_data["rlv2"]["current"]["player"]["cursor"]["position"] is not None:
            node = self.get_current_node()
            if "attach" in node:
                buffs.extend(totem_rules.badge_buffs(
                    opening_roguelike_theme(self.theme_id), node["attach"].copy(), totem_rules.COMBAT_BUFFS,
                ))
        endings = self.current_sami_endings()
        route = endings["abyss"] if endings is not None else None
        if route is None or not route.get("urgent"):
            return buffs
        node = self.get_current_node()
        urgent = route["urgent"]
        if node["index"] != urgent["nodeId"] or "stage" not in node or node["stage"] != urgent["stageId"]:
            return buffs
        current = self.player_data["rlv2"]["current"]
        floor = current["player"]["cursor"]["zone"] - self.get_zone_idx(0) + 1
        if sami_abyss_roadnet_group(
            floor=floor, stage_id=node["stage"], has_roadnet=has_route_relic(current, sami_route.ABYSS_ROADNET),
        ):
            theme = opening_roguelike_theme(self.theme_id)
            buffs.extend(
                buff.copy() for _, buff in theme["relics"][sami_route.ABYSS_ROADNET]["buffs"]
                if buff["key"] == "level_hidden_group_enable"
            )
        return buffs

    def rlv2_finishBattleReward(self):
        current = self.player_data["rlv2"]["current"]
        progress = self.player_data.extra_save.save_obj.get(RUN_PROGRESS, {})
        wish = progress.get(SAMI_MERCHANT_WISH_BINDING)
        if wish is not None and opening_roguelike_pending(current, "BATTLE_REWARD") is not None:
            if (
                opening_challenge_variant(current["game"], progress) != SAMI_MERCHANT
                or self.sami_merchant_wish_location(current) != wish
            ):
                return self.unavailable_theme_action()
            del progress[SAMI_MERCHANT_WISH_BINDING]
            self.finish_opening_scene()
            return
        endings = self.current_sami_endings()
        if endings is None:
            return super().rlv2_finishBattleReward()
        player = current["player"]
        if opening_roguelike_pending(current, "BATTLE_REWARD") is None:
            self.replay_sami_continuation(current, endings)
            return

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
        if eternity and node["stage"] == eternity_route.ETERNITY_BOSS:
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
        if captive := sami_abyss_after_urgent(
            route, **battle, has_roadnet=has_route_relic(current, sami_route.ABYSS_ROADNET),
        ):
            endings["abyss"] = captive
            self.show_opening_scene(sami_route.ABYSS_CAPTIVE)
            return

        destination = sami_ending_destination(
            **battle, zone_id=zone["id"],
            abyss_ready=sami_abyss_ready(route, (item["id"] for _, item in current["inventory"]["relic"])),
            eternity_ready=(
                (floor == 5 or previous_destination == {"floor": 6, "zoneId": "zone_6", "stageId": "ro3_b_6"})
                and eternity_route.sami_eternity_ready(
                    eternity, (item["id"] for _, item in current["inventory"]["relic"]),
                )
            ),
        )
        if destination is None:
            return super().rlv2_finishBattleReward()

        endings["destination"] = destination
        player["toEnding"] = "ro3_ending_4" if destination["stageId"] == eternity_route.ETERNITY_BOSS else "ro3_ending_3"
        player["chgEnding"] = true
        player["state"] = "WAIT_MOVE"
        player["pending"] = []
        self.leave_node(advance_floor=True)

    def replay_sami_continuation(self, current, endings):
        player = current["player"]
        cursor = player["cursor"]
        position = cursor["position"]
        destination = endings.get("destination")
        captive = opening_roguelike_pending(current, "SCENE")
        if position is not None and captive is not None and captive["content"]["scene"]["id"] == sami_route.ABYSS_CAPTIVE:
            self.replay_player_pending(player, position.copy())
            return
        trace = player["trace"]
        settled = player["state"] == "WAIT_MOVE" and not len(player["pending"])
        foreseen = len(player["pending"]) == 1 and opening_roguelike_pending(current, "PREDICT") is not None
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


class Rlv2Theme4BasicManager(NodeSceneRoute, Rlv2BasicManager):
    def __init__(self, player_data, theme_id, request_json, response):
        super().__init__(player_data, theme_id, request_json, response)
        self.shadow_result = None
        self.step_status = None

    def restore_fragment_module(self):
        """Runs saved before every grade had 思绪 get the empty module."""
        current = self.player_data["rlv2"]["current"]
        module = current["module"]
        if not self.player_data.is_opening or module is None:
            return
        if "fragment" not in module:
            self.init_fragment_module(current)
        self.reconcile_carry(current)

    def initial_weight_limit(self, current):
        values = self.player_data.extra_save.save_obj.get(RUN_TALENTS, {})
        return sarkaz_route.initial_limit(current["player"]["property"]["level"], values.get("display_bur", 0))

    def init_fragment_module(self, current):
        sarkaz_route.initialize(current, self.initial_weight_limit(current))
        progress = self.player_data.extra_save.save_obj.setdefault(RUN_PROGRESS, {})
        progress[sarkaz_route.LIMIT_MODEL] = 2

    def carry_bonuses(self, current):
        talents = opening_roguelike_talent_ids(self.player_data, self.theme_id, current["game"])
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
        route = angel_route.sarkaz_angel_route(
            current["game"],
            cleared_default=sarkaz_route.DEFAULT_ENDING in normal and normal[sarkaz_route.DEFAULT_ENDING] > 0,
            has_reality=sarkaz_route.ANGEL_TALENT in talents and bool(talents[sarkaz_route.ANGEL_TALENT]),
        )
        if route is not None:
            self.save_angel_route(route)
        extra = self.player_data.extra_save.save_obj
        times = extra.get(NORMAL_ENDING_TIMES, {}).get(self.theme_id, {})
        lotus = lotus_route.sarkaz_lotus_route(
            current["game"], successful_ending_ts=max(times.values(), default=None),
            has_reality=sarkaz_route.ANGEL_TALENT in talents and bool(talents[sarkaz_route.ANGEL_TALENT]),
        )
        if lotus is not None:
            self.save_lotus_route(lotus)
        if impeccable := impeccable_route.sarkaz_impeccable_route(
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
            theme = opening_roguelike_theme(self.theme_id)
            if sarkaz_route.is_remix_band(theme, band_id):
                band_id = self.replace_remix_band(current, theme, band_id)
            for item_id, count in sarkaz_route.band_rewards(theme, band_id, "immediate_reward"):
                if item_id in theme["items"] and theme["items"][item_id]["type"] in ("FRAGMENT", "MAX_WEIGHT"):
                    self.grant_sarkaz_band_item(current, theme, item_id, count)
        if "fragment" in current["module"]:
            self.reconcile_carry(current)

    def replace_remix_band(self, current, theme, band_id):
        variant = sarkaz_route.remix_band(theme, sarkaz_route.random)
        relics = current["inventory"]["relic"]
        del relics[next(slot for slot, relic in relics if relic["id"] == band_id)]
        self.add_run_relic(variant)
        return variant

    def grant_sarkaz_band_item(self, current, theme, item_id, count):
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

    def can_pay(self, current, cost):
        if cost["type"] == "FRAGMENT":
            return cost["id"] == angel_route.IDEA and self.idea_payment(current, cost["count"]) is not None
        return super().can_pay(current, cost)

    def pay_theme_cost(self, current, cost):
        self.spend_sarkaz_fragments(current["module"]["fragment"], self.idea_payment(current, cost["count"]))

    def grant_theme_reward(self, current, reward):
        theme = opening_roguelike_theme(self.theme_id)
        self.grant_sarkaz_band_item(current, theme, reward["id"], reward["count"])
        if reward["type"] == "FRAGMENT":
            reward["instId"] = f"f_{len(current['module']['fragment']['fragments'])}"

    def leave_node(self, *, advance_floor=False):
        if self.procedural_seed() is None:
            return super().leave_node(advance_floor=advance_floor)
        current = self.player_data["rlv2"]["current"]
        cursor = current["player"]["cursor"]
        previous_zone = cursor["zone"]
        super().leave_node(advance_floor=advance_floor)
        if cursor["zone"] != previous_zone:
            self.grant_sarkaz_floor_rewards(current, cursor["zone"])

    def grant_sarkaz_floor_rewards(self, current, zone_index):
        theme = opening_roguelike_theme(self.theme_id)
        zone_id = current["map"]["zones"][str(zone_index)]["id"]
        held = [relic["id"] for _, relic in current["inventory"]["relic"]]
        for band_id in held:
            for item_id, count in sarkaz_route.band_rewards(theme, band_id, "zone_into_reward", zone_id):
                self.grant_sarkaz_squad_reward(current, theme, item_id, count, "squad_floor")

    def grant_sarkaz_secret_rewards(self, current):
        theme = opening_roguelike_theme(self.theme_id)
        held = [relic["id"] for _, relic in current["inventory"]["relic"]]
        for band_id in held:
            for item_id, count in sarkaz_route.band_rewards(theme, band_id, "secret_into_reward"):
                self.grant_sarkaz_squad_reward(current, theme, item_id, count, "squad_secret")

    def grant_sarkaz_squad_reward(self, current, theme, item_id, count, source):
        def record(gained, amount):
            record_opening_roguelike_fact(
                self.player_data, "item_gain", itemId=gained, count=amount, source=source,
            )

        if item_id.startswith("pool_"):
            for _ in range(count):
                relics = ()
                if item_id in sarkaz_route.SACRIFICE_POOLS:
                    relics = available_run_relics(theme, current["inventory"])
                picked = sarkaz_route.squad_pool_pick(item_id, sarkaz_route.random, relics=relics)
                if picked is None:
                    continue
                if theme["items"][picked]["type"] == "RELIC":
                    self.add_run_relic(picked)
                else:
                    self.grant_sarkaz_band_item(current, theme, picked, 1)
                record(picked, 1)
        elif item_id in theme["items"] and theme["items"][item_id]["type"] in ("GOLD", "MAX_WEIGHT", "SHIELD"):
            self.grant_sarkaz_band_item(current, theme, item_id, count)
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
        nodes = current["map"]["zones"][str(cursor["zone"])]["nodes"]
        edge = move_edge(nodes, self.get_node_idx, source.copy() if source is not None else {"x": 0, "y": 0}, position)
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
            self.grant_sarkaz_node_rewards(current)
        return moved

    def grant_sarkaz_node_rewards(self, current):
        theme = opening_roguelike_theme(self.theme_id)
        inventory = current["inventory"]
        node = self.get_current_node()
        weight = current["module"]["fragment"]["totalWeight"] if "fragment" in current["module"] else 0
        rewards = []
        if node["type"] == self.get_node_type_int(self.theme_id, self.NodeType.SHOP):
            rewards.extend(sarkaz_route.node_into_rewards(theme, inventory, "BATTLE_SHOP"))
        if self.node_type_name(node) not in BATTLE_NODES:
            # Investigation presets already pay NOBAT rewards in the base move_cursor.
            if opening_challenge_variant(current["game"]) not in CHALLENGE_STARTING_RELICS:
                rewards.extend(sarkaz_route.node_into_rewards(theme, inventory, "NOBAT"))
            rewards.extend(sarkaz_route.weight_node_rewards(theme, inventory, weight))
        for item_id, count in rewards:
            self.grant_sarkaz_squad_reward(current, theme, item_id, count, "squad_node")

    def current_impeccable_route(self):
        return self.player_data.extra_save.save_obj.get(RUN_PROGRESS, {}).get(SARKAZ_IMPECCABLE)

    def save_impeccable_route(self, route):
        self.player_data.extra_save.save_obj[RUN_PROGRESS][SARKAZ_IMPECCABLE] = route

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
        portal = angel_route.sarkaz_angel_portal_context(self.current_angel_route(), zone_index=zone_index)
        if portal is not None:
            return portal["floor"]
        trip = self.current_portal_trip()
        return trip["floor"] if trip is not None and zone_index == trip["zone"] else super().logical_floor(zone_index)

    def current_portal_trip(self):
        return self.player_data.extra_save.save_obj.get(RUN_PROGRESS, {}).get(portal_route.PORTAL_TRIP)

    def select_hosted_scene(self, content, scene_id):
        choice = self.request_json.get("choice")
        if content is portal_route.PORTAL_NODES and choice == portal_route.teleport_choice(scene_id):
            return self.enter_portal_zone(scene_id, choice)
        return super().select_hosted_scene(content, scene_id)

    def enter_portal_zone(self, scene_id, choice):
        current = self.player_data["rlv2"]["current"]
        player = current["player"]
        cursor = player["cursor"]
        scene = opening_roguelike_pending(current, "SCENE")["content"]["scene"]
        if choice not in scene["choices"] or not scene["choices"][choice]:
            return self.refuse_node_choice()
        floor = self.logical_floor(cursor["zone"])
        types = {
            name: self.get_node_type_int(self.theme_id, kind)
            for name, kind in (
                ("shop", self.NodeType.SHOP), ("battle", self.NodeType.BATTLE), ("elite", self.NodeType.ELITE_BATTLE),
            )
        }
        battles, _, _ = stage_choices(self.theme_id)
        zone = portal_route.build_portal_zone(floor, self.procedural_seed(), self.get_node_idx, types, battles)
        self.player_data.extra_save.save_obj[RUN_PROGRESS][portal_route.PORTAL_TRIP] = {
            "floor": floor, "zone": zone["index"], "phase": "in", "parentCursor": copy_mission_state(cursor),
        }
        self.record_node_fact("choice_resolve", sceneId=scene_id, choiceId=choice)
        self.record_node_fact("node_complete")
        self.response["items"] = []
        self.stamp_node_refresh(zone)
        current["map"]["zones"][str(zone["index"])] = zone
        self.grant_sarkaz_secret_rewards(current)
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
        if (
            node is None or node["next"] or opening_roguelike_pending(current, "BATTLE_REWARD") is None
            or not self.accepted_sarkaz_win(trip["floor"], node)
        ):
            return False
        self.player_data.extra_save.save_obj[RUN_PROGRESS][portal_route.PORTAL_TRIP] = {**trip, "phase": "returned"}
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
        elif floor == 5 and lotus and lotus["phase"] == "petal":
            current = self.player_data["rlv2"]["current"]
            if has_route_relic(current, lotus_route.PETAL):
                sarkaz_route.put_route_finale(
                    zone, self.get_node_idx, types["boss"], sarkaz_route.EPILOGUE, sarkaz_route.DEFAULT_STAGE,
                )
                sarkaz_route.add_lotus_duel(zone, self.get_node_idx)
        elif floor == 6:
            if lotus and lotus["phase"] == "finale":
                zone["id"] = "zone_7"
                sarkaz_route.put_route_finale(zone, self.get_node_idx, types["boss"], None, lotus_route.FINALE_STAGE)
            elif angel and angel["phase"] == "finale":
                sarkaz_route.put_route_finale(zone, self.get_node_idx, types["boss"], None, angel_route.FINALE_BOSS)
        if impeccable:
            phase = impeccable["phase"]
            if floor == 3 and phase == "offered":
                sarkaz_route.add_impeccable_omen(zone, self.get_node_idx)
            if floor in sarkaz_route.IMPECCABLE_DONORS and phase == "prophecy":
                theme = opening_roguelike_theme(self.theme_id)
                sarkaz_route.add_impeccable_donor(zone, floor, self.get_node_idx, types, theme["stages"])
            if floor == 5 and phase in ("prophecy", "despair"):
                sarkaz_route.add_impeccable_forge(zone, self.get_node_idx)
        self.stamp_node_refresh(zone)
        return zone

    def on_angel_floor(self, zone_index):
        progress = self.player_data.extra_save.save_obj.get(RUN_PROGRESS, {})
        return (
            self.current_angel_route() is not None and zone_index == self.get_zone_idx(angel_route.PORTAL_FLOOR - 1)
            and progress.get(sarkaz_route.SACRIFICE_COMMIT) != "lotus"
        )

    def horn_forces_reroll(self, theme, inventory, zone_id):
        return (
            refresh_route.force_reroll_type(theme, inventory) is not None
            and zone_id not in theme["gameConst"]["portalZones"].copy()
        )

    def refresh_limits(self, theme, inventory, zone_index, zone_id):
        """Cells the server always refuses must not advertise a refresh."""
        donors = [donor[0] for donor in sarkaz_route.IMPECCABLE_DONORS.values()]
        forced = self.horn_forces_reroll(theme, inventory, zone_id)
        route = self.current_angel_route()
        return {
            "blocked_stages": donors if self.current_impeccable_route() is not None else (),
            # The angel branch takes plain fights only, and only while the route is still offered.
            "refused": forced and (not self.on_angel_floor(zone_index) or route["phase"] != "offered"),
            "kinds": ("BATTLE_NORMAL",) if forced else None,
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
        theme = opening_roguelike_theme(self.theme_id)
        zone, inventory = zones[zone_key], current["inventory"]
        refresh_route.stamp_refresh(
            theme, inventory, [node for _, node in zone["nodes"]],
            used=progress.get(refresh_route.LEDGER, {}).get(zone_key, {}),
            zone_used=zone_key in progress.get(refresh_route.ZONE_FREE, ()),
            hosted=refresh_route.refresh_hosts(self, zone_key),
            **self.refresh_limits(theme, inventory, int(zone_key), zone["id"]),
        )

    def add_run_relic(self, item_id):
        slot = super().add_run_relic(item_id)
        theme = opening_roguelike_theme(self.theme_id)
        if self.player_data.is_opening and refresh_route.changes_refresh(theme, item_id):
            self.restamp_refresh()
        if self.player_data.is_opening and (count := sarkaz_route.pickup_weight(theme, item_id)):
            weight_item = next(key for key, item in theme["items"] if item["type"] == "MAX_WEIGHT")
            self.grant_sarkaz_band_item(self.player_data["rlv2"]["current"], theme, weight_item, count)
        return slot

    def stamp_node_refresh(self, zone):
        theme = opening_roguelike_theme(self.theme_id)
        inventory = self.player_data["rlv2"]["current"]["inventory"]
        refresh_route.stamp_refresh(
            theme, inventory, zone["nodes"].values(), hosted=refresh_route.refresh_hosts(self, zone["index"]),
            **self.refresh_limits(theme, inventory, zone["index"], zone["id"]),
        )

    def place_floor_nodes(self, zone, floor):
        super().place_floor_nodes(zone, floor)
        self.stamp_node_refresh(zone)

    def lotus_tail_context(self, current, scene_id):
        progress = self.player_data.extra_save.save_obj[RUN_PROGRESS]
        facts = progress.get("facts", ())
        oath = sarkaz_route.formula()["rewardId"]
        crown = any(
            fact["kind"] == "choice_resolve" and fact["floor"] == 2 and fact["choiceId"] == sarkaz_route.CROWN_CHOICE
            for fact in facts
        )
        alchemy = (
            any(fact["kind"] == "alchemy" and fact["floor"] == 4 for fact in facts)
            and any(
                fact["kind"] == "item_gain" and fact.get("source") == "alchemy" and fact["itemId"] == oath
                for fact in facts
            )
        )
        return {
            "floor": self.logical_floor(current["player"]["cursor"]["zone"]), "scene_id": scene_id,
            "has_lotus": has_route_relic(current, lotus_route.LOTUS), "oath_confirmed": crown and alchemy,
            "has_oath": has_route_relic(current, oath),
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
            return lotus_route.sarkaz_lotus_tail_choices(lotus, **self.lotus_tail_context(current, scene_id)) or None
        return sarkaz_route.LOTUS_SCENES.get(scene_id)

    def uses_angel_scene(self, scene_id):
        return (
            self.current_angel_route() is not None and scene_id in angel_route.SCENE_CHOICES
            or self.current_lotus_route() is not None and scene_id in ("scene_ro4_res5_enter", "scene_ro4_res5_1")
        )

    def is_opening_scene(self, scene_id):
        current = self.player_data["rlv2"]["current"]
        return (
            self.current_impeccable_route() is not None and scene_id in sarkaz_route.IMPECCABLE_SCENES
            or self.uses_angel_scene(scene_id) or self.lotus_scene_choices(current, scene_id) is not None
            or super().is_opening_scene(scene_id)
        )

    def opening_scene(self, scene_id):
        current = self.player_data["rlv2"]["current"]
        if self.current_impeccable_route() is not None and scene_id in sarkaz_route.IMPECCABLE_SCENES:
            return self.impeccable_scene(current, scene_id)
        if choices := self.lotus_scene_choices(current, scene_id):
            return route_scene(
                self.theme_id, scene_id, choices, {"choice_ro4_sacrifice1_12": ((lotus_route.PETAL, 1),)},
                costs={"choice_ro4_sala1_4": ((lotus_route.IDEA, 2),)},
            )
        if self.uses_angel_scene(scene_id):
            return angel_route.sarkaz_angel_pending(scene_id)
        return super().opening_scene(scene_id)

    def impeccable_location(self, current):
        cursor = current["player"]["cursor"]
        zone = current["map"]["zones"][str(cursor["zone"])]
        return self.logical_floor(cursor["zone"]), zone["id"]

    def impeccable_scene(self, current, scene_id):
        rewards, costs = {}, {}
        if scene_id == sarkaz_route.IMPECCABLE_OMEN:
            choices = ("choice_ro4_fin3_1", "choice_ro4_fin3_2")
            rewards[choices[0]] = ((impeccable_route.PROPHECY, 1),)
        elif scene_id == sarkaz_route.IMPECCABLE_FORGE:
            route = self.current_impeccable_route()
            floor, zone_id = self.impeccable_location(current)
            plan = impeccable_route.sarkaz_impeccable_forge(
                route, floor=floor, zone_id=zone_id, scene_id=scene_id, choice_id="choice_ro4_fin4_1",
                fragments=copy_mission_state(current["module"]["fragment"]["fragments"]),
            )
            choices = ("choice_ro4_fin4_3",)
            if plan is not None:
                choices = ("choice_ro4_fin4_1", "choice_ro4_fin4_2", *choices)
                costs = {choice: ((impeccable_route.DESPAIR, 1),) for choice in choices[:2]}
                rewards[choices[0]] = tuple((item_id, 1) for item_id in plan["relicIds"])
        else:
            choices = ("choice_leave",)
        return route_scene(self.theme_id, scene_id, choices, rewards, costs=costs)

    def select_impeccable_scene(self, current, scene_id):
        choice = self.request_json.get("choice")
        pending = opening_roguelike_pending(current, "SCENE")["content"]["scene"]["choices"]
        if choice not in pending or not pending[choice]:
            return self.unavailable_theme_action()
        floor, zone_id = self.impeccable_location(current)
        route = self.current_impeccable_route()
        node = self.get_current_node()
        expected = sarkaz_route.IMPECCABLE_OMEN if scene_id.startswith("scene_ro4_fin3") else sarkaz_route.IMPECCABLE_FORGE
        if "realContent" not in node or node["realContent"]["scene"] != expected:
            return self.unavailable_theme_action()

        fragment = current["module"]["fragment"]
        if choice in ("choice_leave", "choice_ro4_fin4_3"):
            self.record_node_fact("choice_resolve", sceneId=scene_id, choiceId=choice)
            self.response["items"] = []
            return self.finish_opening_scene()
        if scene_id == sarkaz_route.IMPECCABLE_OMEN:
            plan = impeccable_route.sarkaz_impeccable_omen(
                route, floor=floor, zone_id=zone_id, scene_id=scene_id, choice_id=choice,
            )
        else:
            plan = impeccable_route.sarkaz_impeccable_forge(
                route, floor=floor, zone_id=zone_id, scene_id=scene_id, choice_id=choice,
                fragments=copy_mission_state(fragment["fragments"]),
            )
        if plan is None:
            return self.unavailable_theme_action()
        if plan.get("usedIds"):
            self.spend_sarkaz_fragments(fragment, plan)
        state = plan["state"]
        relic_ids = plan.get("relicIds", [])
        if plan.get("relicId"):
            relic_ids = [plan["relicId"]]
        if plan["randomRelic"]:
            theme = opening_roguelike_theme(self.theme_id)
            candidates = available_run_relics(theme, current["inventory"])
            if candidates:
                relic_ids = [sample(candidates, 1)[0][0]]

        items = []
        for item_id in relic_ids:
            slot = self.add_run_relic(item_id)
            if item_id == impeccable_route.PROPHECY:
                state["prophecyInstId"] = slot
            elif item_id == impeccable_route.FINAL_KEY:
                state["keyInstId"] = slot
            items.append({"id": item_id, "count": 1, "type": "RELIC"})
            record_opening_roguelike_fact(
                self.player_data, "item_gain", itemId=item_id, count=1, source="scene",
            )
        self.save_impeccable_route(state)
        self.record_node_fact("choice_resolve", sceneId=scene_id, choiceId=choice)
        self.response["items"] = items
        self.show_opening_scene(plan["sceneId"])

    def replay_impeccable_choice(self, current):
        choice = self.request_json.get("choice")
        if choice not in ("choice_ro4_fin3_1", "choice_ro4_fin3_2", "choice_ro4_fin4_1", "choice_ro4_fin4_2"):
            return
        facts = self.player_data.extra_save.save_obj[RUN_PROGRESS].get("facts", ())
        player = current["player"]
        position = player["cursor"]["position"]
        if not facts or position is None:
            return
        last = facts[-1]
        floor = self.logical_floor(player["cursor"]["zone"])
        pending = opening_roguelike_pending(current, "SCENE")
        expected = opening_roguelike_theme(self.theme_id)["choices"][choice]["nextSceneId"]
        if (
            last["kind"] != "choice_resolve" or last["choiceId"] != choice or last["floor"] != floor
            or last["nodeId"] != self.get_current_node()["index"]
            or pending is None or pending["content"]["scene"]["id"] != expected
        ):
            return
        self.replay_player_pending(player, position.copy())
        delta = self.replay_delta["rlv2"]["current"]
        delta["inventory"] = {"relic": copy_mission_state(current["inventory"]["relic"])}
        if choice in ("choice_ro4_fin4_1", "choice_ro4_fin4_2"):
            delta["module"] = {"fragment": copy_mission_state(current["module"]["fragment"])}
        self.response["items"] = []
        return self.movement_response()

    def spend_sarkaz_fragments(self, fragment, order):
        for index in order["usedIds"]:
            fragment["fragments"][index]["used"] = True
        fragment["totalWeight"] -= order["spentWeight"]

    def rlv2_rerollNode(self):
        current = self.player_data["rlv2"]["current"]
        cursor = current["player"]["cursor"]
        node_id = str(self.request_json.get("nodeIndex", ""))
        theme = opening_roguelike_theme(self.theme_id)
        zone_key = str(cursor["zone"])
        zones = current["map"]["zones"]
        if zone_key not in zones or node_id not in zones[zone_key]["nodes"]:
            return self.unavailable_theme_action()
        route = self.current_angel_route()
        angel_floor = self.on_angel_floor(cursor["zone"])
        forced = self.horn_forces_reroll(theme, current["inventory"], zones[zone_key]["id"])
        if forced or (angel_floor and route["phase"] == "revealed" and node_id == route["nodeId"]):
            if not angel_floor:
                return self.unavailable_theme_action()
            return self.reroll_angel_node(current, theme, route, zone_key, node_id)
        return self.reroll_ordinary_node(current, theme, zone_key, node_id)

    def commit_node_refresh(self, current, theme, zone_key, node_id, *, zone_free=False):
        progress = self.player_data.extra_save.save_obj[RUN_PROGRESS]
        ledger = progress.setdefault(refresh_route.LEDGER, {}).setdefault(zone_key, {})
        ledger[node_id] = ledger.get(node_id, 0) + 1
        if zone_free:
            progress.setdefault(refresh_route.ZONE_FREE, []).append(zone_key)
        self.restamp_refresh()

    def reroll_angel_node(self, current, theme, route, zone_key, node_id):
        player = current["player"]
        cursor = player["cursor"]
        nodes = current["map"]["zones"][zone_key]["nodes"]
        if cursor["position"] is None or not super().can_move(nodes[node_id]["pos"].copy()):
            return self.unavailable_theme_action()

        target = nodes[node_id]
        fragment = current["module"]["fragment"]
        if route["phase"] == "revealed" and node_id == route["nodeId"]:
            self.replay_delta = {"rlv2": {"current": {
                "map": {"zones": {zone_key: {"nodes": {node_id: copy_mission_state(target)}}}},
                "module": {"fragment": {
                    "totalWeight": fragment["totalWeight"],
                    "fragments": copy_mission_state(fragment["fragments"]),
                }},
            }}}
            return self.movement_response(deleted={"rlv2": {"current": {
                "map": {"zones": {zone_key: {"nodes": {node_id: ["stage"]}}}},
            }}})

        valid_target = (
            target["type"] == self.get_node_type_int(self.theme_id, self.NodeType.BATTLE)
            and "stage" in target and "realContent" not in target
            and not any(
                step["zone"] == cursor["zone"] and step["position"].copy() == target["pos"].copy()
                for _, step in player["trace"]
            )
        )
        progress = self.player_data.extra_save.save_obj[RUN_PROGRESS]
        used = progress.get(refresh_route.LEDGER, {}).get(zone_key, {}).get(node_id, 0)
        if used >= refresh_route.refresh_capacity(theme, current["inventory"]):
            return self.unavailable_theme_action()
        order = angel_route.sarkaz_angel_reroll(
            route, floor=self.logical_floor(cursor["zone"]), node_id=node_id, valid_target=valid_target,
            has_horn=has_route_relic(current, angel_route.HORN),
            fragments=copy_mission_state(fragment["fragments"]),
            cost=refresh_route.refresh_cost(theme, current["inventory"], used),
        )
        if order is None:
            return self.unavailable_theme_action()
        self.spend_sarkaz_fragments(fragment, order)
        self.save_angel_route(order["state"])
        # The source table labels this STORY_HIDDEN. The local scene uses the existing story node.
        put_scene(target, STORY, order["sceneId"])
        self.commit_node_refresh(current, theme, zone_key, node_id)
        self.record_node_fact("node_reroll", targetNodeId=node_id, fragmentIds=order["usedIds"])

    def reroll_ordinary_node(self, current, theme, zone_key, node_id):
        player = current["player"]
        cursor = player["cursor"]
        progress = self.player_data.extra_save.save_obj[RUN_PROGRESS]
        if player["state"] != "WAIT_MOVE" or len(player["pending"]) or progress.get("awaiting_battle"):
            return self.unavailable_theme_action()
        zone = copy_mission_state(current["map"]["zones"][zone_key])
        nodes = zone["nodes"]
        visited = {
            (step["position"]["x"], step["position"]["y"])
            for _, step in player["trace"] if step["zone"] == cursor["zone"]
        }
        origin = cursor["position"].copy() if cursor["position"] is not None else None
        limits = self.refresh_limits(theme, current["inventory"], cursor["zone"], zone["id"])
        hosted = refresh_route.refresh_hosts(self, cursor["zone"])
        targets = refresh_route.refresh_targets(
            nodes, origin, visited, blocked_stages=limits["blocked_stages"], hosted=hosted,
        )
        if node_id not in targets:
            return self.unavailable_theme_action()

        battles, _, _ = stage_choices(self.theme_id)
        floor = self.logical_floor(cursor["zone"])
        taken = {node["stage"] for node in nodes.values() if "stage" in node}
        pools = {
            kind: [stage for stage in available_stages(battles, floor, letter) if stage not in taken]
            for kind, letter in (("BATTLE_NORMAL", "n"), ("BATTLE_ELITE", "e"))
        }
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
            self.spend_sarkaz_fragments(fragment, plan)
        self.commit_node_refresh(current, theme, zone_key, node_id, zone_free=plan["free"] == "zone")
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
            pending = opening_roguelike_pending(current, "SCENE")
            if (
                choice == "choice_ro4_eportal1_1" and route["phase"] == "paid" and pending is not None
                and pending["content"]["scene"]["id"] == "scene_ro4_eportal1_1"
                and cursor["zone"] == self.get_zone_idx(angel_route.PORTAL_FLOOR - 1)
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
        pending = opening_roguelike_pending(current, "SCENE")
        if pending is None or current["player"]["cursor"]["position"] is None:
            return False
        floor, part = portal_route.parse_scene(pending["content"]["scene"]["id"])
        return (
            part == "1" and self.request_json.get("choice") == portal_route.choice_of(floor, 1)
            and self.hosted_kind(self.get_current_node()) == "PORTAL"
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
            trip["phase"] == "in" and self.request_json.get("choice") == portal_route.choice_of(trip["floor"], 3)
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

    def select_opening_scene(self, scene_id):
        current = self.player_data["rlv2"]["current"]
        if self.current_impeccable_route() is not None and scene_id in sarkaz_route.IMPECCABLE_SCENES:
            return self.select_impeccable_scene(current, scene_id)
        if self.lotus_scene_choices(current, scene_id) is not None:
            return self.select_lotus_scene(current, scene_id)
        if not self.uses_angel_scene(scene_id):
            return super().select_opening_scene(scene_id)
        route = self.current_angel_route()
        player = current["player"]
        cursor = player["cursor"]
        choice = self.request_json.get("choice")
        scene = opening_roguelike_pending(current, "SCENE")["content"]["scene"]
        if choice not in scene["choices"] or not scene["choices"][choice]:
            return self.unavailable_theme_action()
        floor = self.logical_floor(cursor["zone"])
        node_id = self.get_current_node()["index"]
        fragment = current["module"]["fragment"]
        if choice == "choice_ro4_eportal1_1":
            order = angel_route.sarkaz_angel_pay_portal(
                route, floor=floor, node_id=node_id, choice=choice,
                fragments=copy_mission_state(fragment["fragments"]),
            )
            if order is None:
                return self.unavailable_theme_action()
            self.spend_sarkaz_fragments(fragment, order)
            self.save_angel_route(order["state"])
        elif choice == "choice_ro4_eportal1_3":
            node_types = {
                "shop": self.get_node_type_int(self.theme_id, self.NodeType.SHOP),
                "elite": self.get_node_type_int(self.theme_id, self.NodeType.ELITE_BATTLE),
                "boss": self.get_node_type_int(self.theme_id, self.NodeType.BOSS_BATTLE),
                "story": STORY,
            }
            plan = angel_route.sarkaz_angel_enter_portal(
                route, floor=floor, node_id=node_id, choice=choice,
                parent_cursor=copy_mission_state(cursor), node_types=node_types,
            )
            if plan is None:
                return self.unavailable_theme_action()
            self.record_node_fact("choice_resolve", sceneId=scene_id, choiceId=choice)
            self.response["items"] = []
            self.save_angel_route(plan["state"])
            self.stamp_node_refresh(plan["zone"])
            current["map"]["zones"][str(angel_route.PORTAL_INDEX)] = plan["zone"]
            self.grant_sarkaz_secret_rewards(current)
            self.move_angel_cursor(player, plan["cursor"])
            return
        elif scene_id == "scene_ro4_end2_2" and choice == "choice_leave":
            plan = angel_route.sarkaz_angel_exit_portal(route, zone_index=cursor["zone"], node_id=node_id, declined=True)
            if plan is None:
                return self.unavailable_theme_action()
            self.record_node_fact("choice_resolve", sceneId=scene_id, choiceId=choice)
            self.response["items"] = []
            record_opening_roguelike_visit(self.player_data)
            self.return_from_angel_portal(player, plan)
            return

        items = angel_route.sarkaz_angel_pending(scene_id)["content"]["scene"]["choiceAdditional"][choice]["rewards"]
        for item in items:
            if item["type"] == "FRAGMENT":
                for _ in range(item["count"]):
                    sarkaz_route.add_fragment(current, item["id"], int(faketime()))
            else:
                self.add_run_relic(item["id"])
            record_opening_roguelike_fact(
                self.player_data, "item_gain", itemId=item["id"], count=item["count"], source="scene",
            )
        self.record_node_fact("choice_resolve", sceneId=scene_id, choiceId=choice)
        self.response["items"] = items
        if next_scene := opening_roguelike_theme(self.theme_id)["choices"][choice]["nextSceneId"]:
            self.show_opening_scene(next_scene)
        else:
            self.finish_opening_scene()

    def select_lotus_scene(self, current, scene_id):
        choice = self.request_json.get("choice")
        player = current["player"]
        cursor = player["cursor"]
        pending = opening_roguelike_pending(current, "SCENE")["content"]["scene"]["choices"]
        if choice not in pending or not pending[choice]:
            return self.unavailable_theme_action()
        progress = self.player_data.extra_save.save_obj[RUN_PROGRESS]
        route = progress[SARKAZ_LOTUS]
        floor = self.logical_floor(cursor["zone"])
        node = self.get_current_node()
        next_scene = opening_roguelike_theme(self.theme_id)["choices"][choice]["nextSceneId"]
        items = []
        if choice == "choice_ro4_sacrifice1_2":
            if progress.get(sarkaz_route.SACRIFICE_COMMIT) is not None:
                return self.unavailable_theme_action()
            progress[sarkaz_route.SACRIFICE_COMMIT] = "angel"
        elif choice in ("choice_ro4_sacrifice1_11", "choice_ro4_sacrifice1_12"):
            prop = player["property"]
            plan = lotus_route.sarkaz_lotus_petal(
                route, floor=floor, scene_id=scene_id, choice=choice,
                committed=progress.get(sarkaz_route.SACRIFICE_COMMIT), gold=prop["gold"],
            )
            if plan is None:
                return self.unavailable_theme_action()
            progress[sarkaz_route.SACRIFICE_COMMIT] = "lotus"
            self.save_lotus_route(plan["state"])
            prop["gold"] -= plan["goldCost"]
            if item_id := plan["relicId"]:
                self.add_run_relic(item_id)
                items.append({"id": item_id, "count": 1, "type": "RELIC"})
        elif choice == "choice_ro4_sala1_4":
            fragment = current["module"]["fragment"]
            plan = lotus_route.sarkaz_lotus_pay_duel(
                route, floor=floor, scene_id=scene_id, node_id=node["index"], choice=choice,
                has_petal=has_route_relic(current, lotus_route.PETAL), fragments=copy_mission_state(fragment["fragments"]),
            )
            if plan is None:
                return self.unavailable_theme_action()
            self.spend_sarkaz_fragments(fragment, plan)
            self.save_lotus_route(plan["state"])
        elif choice == "choice_ro4_sala1_5":
            plan = lotus_route.sarkaz_lotus_open_duel(
                route, floor=floor, scene_id=scene_id, node_id=node["index"], choice=choice,
                has_petal=has_route_relic(current, lotus_route.PETAL),
            )
            if plan is None:
                return self.unavailable_theme_action()
            self.save_lotus_route(plan["state"])
            node["stage"] = plan["stageId"]
            node["type"] = self.get_node_type_int(self.theme_id, self.NodeType.DUEL)
            del node["realContent"]
            player["state"] = "WAIT_MOVE"
            player["pending"] = []
            progress["awaiting_battle"] = True
        elif choice in lotus_route.HARD_TAIL:
            zone = current["map"]["zones"][str(cursor["zone"])]
            following = node["next"][0]
            boss = zone["nodes"][self.get_node_idx(following["x"], following["y"])]
            plan = lotus_route.sarkaz_lotus_choose_tail(
                route, choice=choice, boss_stage_id=boss["stage"], **self.lotus_tail_context(current, scene_id),
            )
            if plan is None:
                return self.unavailable_theme_action()
            self.save_lotus_route(plan["state"])
            boss["stage"] = plan["stageId"]
            items.append({"id": plan["featureId"], "count": 1, "type": "FEATURE"})

        for item in items:
            record_opening_roguelike_fact(
                self.player_data, "item_gain", itemId=item["id"], count=item["count"], source="scene",
            )
        self.record_node_fact("choice_resolve", sceneId=scene_id, choiceId=choice)
        self.response["items"] = items
        if choice == "choice_ro4_sala1_5":
            return
        if next_scene:
            self.show_opening_scene(next_scene)
        else:
            self.finish_opening_scene()

    def replay_lotus_choice(self, current):
        choice = self.request_json.get("choice")
        next_scene = sarkaz_route.LOTUS_CHOICE_FOLLOWUP.get(choice)
        if next_scene is None and choice != "choice_ro4_sala1_5":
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
            pending = opening_roguelike_pending(current, "SCENE")
            if pending is None or pending["content"]["scene"]["id"] != next_scene:
                return
        else:
            if (
                player["state"] != "WAIT_MOVE" or not progress.get("awaiting_battle")
                or "stage" not in node or node["stage"] != lotus_route.DUEL_STAGE
            ):
                return
            deleted = {"rlv2": {"current": {"map": {"zones": {
                str(cursor["zone"]): {"nodes": {node["index"]: ["realContent"]}},
            }}}}}
        self.replay_angel_zone(current)
        delta = self.replay_delta["rlv2"]["current"]
        if choice == "choice_ro4_sacrifice1_12":
            delta["player"]["property"] = {"gold": player["property"]["gold"]}
            delta["inventory"] = {"relic": copy_mission_state(current["inventory"]["relic"])}
        elif choice == "choice_ro4_sala1_4":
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
        donor = sarkaz_route.IMPECCABLE_DONORS.get(context["floor"])
        if donor is None or self.get_current_node()["pos"].copy() != donor[1]:
            return
        projection = impeccable_route.sarkaz_impeccable_shadow_start(
            route, floor=context["floor"], zone_id=context["zoneId"], node_id=context["nodeId"], stage_id=stage_id,
            relics=copy_mission_state(current["inventory"]["relic"]),
        )
        if projection is None:
            return
        pending = current["player"]["pending"].copy()
        battle = pending[0]["content"]["battle"]
        binding = projection["binding"]
        battle["shadowHpBp"] = binding["shadowHpBp"]
        theme = opening_roguelike_theme(self.theme_id)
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
        if (
            "fragment" not in current["module"]
            or any(event["type"] in ("BATTLE", "GAME_SETTLE") for _, event in current["player"]["pending"])
        ):
            return self.unavailable_theme_action()
        fragment = current["module"]["fragment"]
        index = str(self.request_json.get("fragmentIndex", ""))
        active = self.active_inspiration()
        if active is not None and active["instId"] == index:
            self.replay_delta = {"rlv2": {"current": {
                "module": {"fragment": copy_mission_state(fragment)},
                "player": {"property": copy_mission_state(current["player"]["property"])},
            }}}
            return
        order = inspiration_route.sarkaz_use_inspiration(copy_mission_state(fragment["fragments"]), index)
        if order is None:
            return self.unavailable_theme_action()
        self.spend_sarkaz_fragments(fragment, order)
        fragment["currInspiration"] = order["inspiration"]
        theme = opening_roguelike_theme(self.theme_id)
        for fields in sarkaz_route.held_fields(theme, current["inventory"], "inspiration_extra_reward"):
            self.grant_sarkaz_squad_reward(
                current, theme, fields["id"]["valueStr"], int(fields["count"]["value"]), "squad_inspiration",
            )
        self.record_node_fact(
            "inspiration_use", fragmentInstId=order["inspiration"]["instId"], fragmentId=order["inspiration"]["id"],
        )

    def replay_player_pending(self, player, position):
        super().replay_player_pending(player, position)
        self.replay_delta["rlv2"]["current"]["player"]["property"] = copy_mission_state(player["property"])

    def fragment_actions_open(self, current):
        return "fragment" in current["module"] and not any(
            event["type"] in ("BATTLE", "GAME_SETTLE") for _, event in current["player"]["pending"]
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
        self.spend_sarkaz_fragments(fragment, order)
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
        fighting = self.player_data.is_opening and opening_roguelike_pending(current, "BATTLE") is not None
        level_before = current["player"]["property"]["level"] if fighting else 0
        super().rlv2_battleFinish()
        if (
            fighting and self.response.get("result") != 1
            and opening_roguelike_pending(current, "BATTLE") is None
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
        self.response.setdefault("pushMessage", []).append({"path": "rlv2LevelUpMaxWeight", "payload": {"count": up}})

    def rlv2_recruitChar(self):
        super().rlv2_recruitChar()
        current = self.player_data["rlv2"]["current"]
        if self.player_data.is_opening and "fragment" in current["module"]:
            self.reconcile_carry(current)

    def settle_battle_inspiration(self, current, reward, won):
        progress = self.player_data.extra_save.save_obj[RUN_PROGRESS]
        item_id = progress.pop("inspirationBattle", None)
        if item_id is None or not won:
            return
        theme = opening_roguelike_theme(self.theme_id)
        gold_id = theme["gameConst"]["goldItemId"]
        if bonus := inspiration_route.gold_bonus(item_id):
            for group in reward["rewards"]:
                for item in group["items"]:
                    if item["id"] == gold_id:
                        item["count"] += int(item["count"] * bonus)
        if inspiration_route.gives_extra_inspiration(item_id):
            self.grant_sarkaz_squad_reward(current, theme, "pool_fragment_3", 1, "squad_inspiration")

    def get_unkeep_buff(self):
        buffs = super().get_unkeep_buff()
        if (active := self.active_inspiration()) is not None:
            buffs.extend(inspiration_route.inspiration_buffs(active["id"]))
        route = self.current_impeccable_route()
        if route and route["phase"] == "finale" and self.request_json.get("stageId") == impeccable_route.FINALE_STAGE:
            current = self.player_data["rlv2"]["current"]
            if has_route_relic(current, impeccable_route.FRAMEWORK):
                theme = opening_roguelike_theme(self.theme_id)
                buffs.extend(
                    buff.copy() for _, buff in theme["relics"][impeccable_route.FRAMEWORK]["buffs"]
                    if buff["key"] == "level_hidden_group_enable"
                )
        return buffs

    def read_opening_battle_result(self, current, pending, stage_id):
        battle = pending["content"]["battle"]
        if "shadowHpBp" in battle:
            route = self.current_impeccable_route()
            binding = route.get("battle") if route is not None else None
            context = self.impeccable_battle_context(current, stage_id)
            if not binding or any(binding[key] != value for key, value in context.items()):
                return None, None
            if binding["shadowHpBp"] != battle["shadowHpBp"]:
                return None, None
            decoded = opening_roguelike_battle_result(
                self.player_data, self.request_json, stage_id, shadow_seed=battle["seed"],
            )
            if decoded is None or decoded[4] is None:
                return decoded, None
            self.shadow_result = impeccable_route.sarkaz_impeccable_shadow_result(
                route, binding=binding, won=decoded[0], observation=decoded[4],
                relics=copy_mission_state(current["inventory"]["relic"]),
            )
            return (decoded, None) if self.shadow_result is not None else (None, None)

        route = self.current_lotus_route()
        if route is None or stage_id != lotus_route.DUEL_STAGE:
            return super().read_opening_battle_result(current, pending, stage_id)
        game = current["game"]
        if (
            game["mode"] != "NORMAL" or game["modeGrade"] != 0 or game["predefined"] is not None
            or route.get("phase") != "duel" or battle["state"] != 1
        ):
            return None, None
        decoded = opening_roguelike_battle_result(
            self.player_data, self.request_json, stage_id, duel_seed=battle["seed"],
        )
        if decoded is None:
            return None, None
        player = current["player"]
        plan = lotus_route.sarkaz_lotus_duel_result(
            route, floor=self.logical_floor(player["cursor"]["zone"]), node_id=self.get_current_node()["index"],
            has_petal=has_route_relic(current, lotus_route.PETAL), won=decoded[0], observation=decoded[4],
        )
        return (decoded, plan) if plan is not None else (None, None)

    def apply_special_opening_battle(self, plan, reward):
        self.save_lotus_route(plan["state"])
        if item := plan["relicId"]:
            reward["rewards"].append({"index": 0, "done": False, "items": [{"sub": 0, "id": item, "count": 1}]})
        self.queue_battle_reward(reward)

    def add_thorn_drops(self, current, reward, won):
        if not self.player_data.is_opening or not won:
            return
        thorns = thorn_route.thorns_destroyed(self.player_data, self.request_json)
        theme = opening_roguelike_theme(self.theme_id)
        reward["rewards"].extend(
            thorn_route.thorn_drop_groups(theme, current["inventory"], thorns, len(reward["rewards"]))
        )

    def accepted_battle_route_reward(self, current, stage_id, result, reward):
        self.settle_battle_inspiration(current, reward, result[0])
        self.add_thorn_drops(current, reward, result[0])
        route = self.current_impeccable_route()
        plan = self.shadow_result
        if route is not None and route.get("battle") and route["phase"] == "prophecy":
            if route["battle"]["stageId"] == stage_id:
                route.pop("battle")
        if plan is None or plan["kind"] == "no_effect":
            return None
        self.save_impeccable_route(plan["state"])
        if plan["kind"] == "defeated":
            del current["inventory"]["relic"][plan["removeRelicInstId"]]
            return plan["rewardItemId"]

        item_id = sarkaz_route.SHADOW_ESCAPE_RELIC
        if has_route_relic(current, item_id):
            return None
        for group in reward["rewards"]:
            group["items"] = [item for item in group["items"] if item["id"] != item_id]
        reward["rewards"] = [group for group in reward["rewards"] if group["items"]]
        for number, group in enumerate(reward["rewards"]):
            group["index"] = number
        return item_id

    def accept_opening_battle_reward(self, current, reward):
        if self.player_data.is_opening and reward["id"] == sarkaz_route.IDEA:
            self.grant_sarkaz_band_item(current, opening_roguelike_theme(self.theme_id), reward["id"], reward["count"])
            return True
        impeccable = self.current_impeccable_route()
        if impeccable is not None and reward["id"] == impeccable_route.DESPAIR:
            node = self.get_current_node()
            battle = self.impeccable_battle_context(current, node["stage"])
            if impeccable["phase"] != "reward_pending" or impeccable["battle"] != battle:
                return False
            instance = sarkaz_route.add_fragment(current, reward["id"], int(faketime()))
            fragment = current["module"]["fragment"]["fragments"][instance].copy()
            claim = impeccable_route.sarkaz_impeccable_claim(impeccable, battle=battle, fragment=fragment)
            if claim is None:
                raise RuntimeError("Sarkaz shadow reward lost its accepted fragment")
            self.save_impeccable_route(claim)
            self.record_node_fact("shadow_despair_claim", stageId=node["stage"], fragmentInstId=instance)
            return True

        route = self.current_lotus_route()
        if route is None or reward["id"] != lotus_route.LOTUS:
            return super().accept_opening_battle_reward(current, reward)
        node = self.get_current_node()
        cursor = current["player"]["cursor"]
        if "stage" not in node or node["stage"] != lotus_route.DUEL_STAGE:
            return False
        claimed = lotus_route.sarkaz_lotus_claim_duel(
            route, floor=self.logical_floor(cursor["zone"]), node_id=node["index"], reward_id=reward["id"],
        )
        if claimed is None:
            return False
        self.save_lotus_route(claimed)
        return True

    def move_angel_cursor(self, player, cursor):
        player["cursor"] = cursor
        player["state"] = "WAIT_MOVE"
        player["pending"] = []

    def return_from_angel_portal(self, player, plan):
        self.save_angel_route({**plan["state"], "parentCursor": plan["cursor"]})
        self.move_angel_cursor(player, plan["cursor"])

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
        if opening_roguelike_pending(current, "BATTLE_REWARD") is None:
            return self.replay_angel_reward(current, route)

        player = current["player"]
        cursor = player["cursor"]
        node = self.get_current_node()
        floor = self.logical_floor(cursor["zone"])
        stage_id = node["stage"]
        won = self.accepted_sarkaz_win(floor, node)
        if cursor["zone"] == angel_route.PORTAL_INDEX and stage_id == angel_route.PORTAL_BOSS:
            returned = angel_route.sarkaz_angel_exit_portal(
                route, zone_index=cursor["zone"], node_id=node["index"], stage_id=stage_id, accepted_win=won,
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
        plan = angel_route.sarkaz_angel_boss_advance(
            route, floor=floor, stage_id=stage_id, accepted_win=won,
            has_time_and_light=has_route_relic(current, angel_route.TIME_AND_LIGHT),
            has_final_key=has_route_relic(current, sarkaz_route.ANGEL_FINAL_KEY),
        )
        if plan is None:
            if not marked_finale:
                return super().rlv2_finishBattleReward()
            if not route.get("fallbackEnding"):
                return self.unavailable_theme_action()
            queue_opening_roguelike_settlement(self.player_data, route["fallbackEnding"])
            return
        if plan["kind"] == "settle":
            queue_opening_roguelike_settlement(self.player_data, plan["endingId"])
            return

        fallback = opening_roguelike_boss_ending(self.theme_id, stage_id, player["toEnding"])
        self.save_angel_route({**plan["state"], "fallbackEnding": fallback})
        player["toEnding"] = plan["endingId"]
        player["chgEnding"] = true
        player["state"] = "WAIT_MOVE"
        player["pending"] = []
        self.leave_node(advance_floor=True)

    def accepted_sarkaz_battle(self):
        facts = self.player_data.extra_save.save_obj[RUN_PROGRESS].get("facts", ())
        return next((fact for fact in reversed(facts) if fact["kind"] == "battle_finish"), None)

    def accepted_sarkaz_win(self, floor, node):
        latest = self.accepted_sarkaz_battle()
        return bool(
            latest is not None and latest["won"] is True and latest["floor"] == floor
            and latest["nodeId"] == node["index"] and latest["stageId"] == node["stage"]
        )

    def impeccable_predecessor(self, current, floor, zone_id, node, won):
        if floor != 5 or not won:
            return None, None
        stage_id = node["stage"]
        lotus = lotus_route.sarkaz_lotus_boss_advance(
            self.current_lotus_route(), floor=floor, zone_id=zone_id, stage_id=stage_id,
            accepted_win=won, reward_confirmed=True, has_lotus=has_route_relic(current, lotus_route.LOTUS),
            has_final_key=False,
        )
        if lotus and lotus["kind"] == "advance":
            return {"route": "lotus", "stageId": stage_id}, lotus
        if zone_id != "zone_5":
            return None, None
        angel = angel_route.sarkaz_angel_boss_advance(
            self.current_angel_route(), floor=floor, stage_id=stage_id, accepted_win=won,
            has_time_and_light=has_route_relic(current, angel_route.TIME_AND_LIGHT), has_final_key=False,
        )
        if angel and angel["kind"] == "advance":
            return {"route": "angel", "stageId": stage_id}, angel
        return None, None

    def finish_impeccable_reward(self, current, route):
        player = current["player"]
        cursor = player["cursor"]
        pending = opening_roguelike_pending(current, "BATTLE_REWARD")
        if pending is None and route["phase"] not in ("intermediate", "finale"):
            return False
        floor, zone_id = self.impeccable_location(current)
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
        relics = current["inventory"]["relic"]
        key_slot = route.get("keyInstId")
        key_held = key_slot is not None and key_slot in relics and relics[key_slot]["id"] == impeccable_route.FINAL_KEY
        predecessor, branch = None, None
        if route["phase"] == "forged" and key_held:
            predecessor, branch = self.impeccable_predecessor(
                current, floor, zone_id, node, self.accepted_sarkaz_win(floor, node),
            )
        plan = impeccable_route.sarkaz_impeccable_boss_advance(
            route, floor=floor, zone_id=zone_id, node_id=node["index"], stage_id=stage_id,
            accepted_battle=self.accepted_sarkaz_battle(), reward_confirmed=True,
            has_final_key=key_held, predecessor=predecessor,
        )
        if plan is None:
            return False
        if plan["kind"] == "blocked":
            self.unavailable_theme_action()
        elif plan["kind"] == "settle":
            queue_opening_roguelike_settlement(self.player_data, plan["endingId"])
        else:
            self.save_impeccable_route({**plan["state"], "keyInstId": key_slot})
            ending = impeccable_route.ENDING
            if plan["kind"] == "intermediate":
                ending = branch["endingId"]
                if plan["predecessor"] == "angel":
                    fallback = opening_roguelike_boss_ending(self.theme_id, stage_id, player["toEnding"])
                    self.save_angel_route({**branch["state"], "fallbackEnding": fallback})
                else:
                    self.save_lotus_route(branch["state"])
            player["toEnding"] = ending
            player["chgEnding"] = true
            player["state"] = "WAIT_MOVE"
            player["pending"] = []
            self.leave_node(advance_floor=True)
        return True

    def finish_lotus_reward(self, current, route):
        player = current["player"]
        cursor = player["cursor"]
        floor = self.logical_floor(cursor["zone"])
        if opening_roguelike_pending(current, "BATTLE_REWARD") is None:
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
            stage_id == lotus_route.DUEL_STAGE and floor == 5 and route.get("nodeId") == node["index"]
            and route["phase"] in ("duel_done", "duel_reward", "awarded")
        ):
            if route["phase"] == "duel_reward":
                self.save_lotus_route({"phase": "duel_done", "nodeId": node["index"]})
            player["state"] = "WAIT_MOVE"
            player["pending"] = []
            self.leave_node()
            return True

        zone = current["map"]["zones"][str(cursor["zone"])]
        plan = lotus_route.sarkaz_lotus_boss_advance(
            route, floor=floor, zone_id=zone["id"], stage_id=stage_id,
            accepted_win=self.accepted_sarkaz_win(floor, node), reward_confirmed=True,
            has_lotus=has_route_relic(current, lotus_route.LOTUS),
            has_final_key=has_route_relic(current, sarkaz_route.ANGEL_FINAL_KEY),
        )
        if plan is None:
            if route["phase"] == "finale" and stage_id == lotus_route.FINALE_STAGE:
                self.unavailable_theme_action()
                return True
            return False
        if plan["kind"] == "blocked":
            self.unavailable_theme_action()
        elif plan["kind"] == "settle":
            queue_opening_roguelike_settlement(self.player_data, plan["endingId"])
        else:
            self.save_lotus_route(plan["state"])
            player["toEnding"] = plan["endingId"]
            player["chgEnding"] = true
            player["state"] = "WAIT_MOVE"
            player["pending"] = []
            self.leave_node(advance_floor=True)
        return True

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
        return stage_buff_lst


class Rlv2Theme5BasicManager(YanOpeningRoute, NodeSceneRoute, Rlv2BasicManager):
    def rlv2_createGame(self):
        super().rlv2_createGame()
        if not self.player_data.is_opening or self.request_json["mode"] not in (MONTH_TEAM, "CHALLENGE"):
            self.player_data["rlv2"]["current"]["player"]["property"]["gold"] = 500
        if self.player_data.is_opening and self.procedural_seed() is not None:
            unlocked = self.player_data["rlv2"]["outer"][self.theme_id]["buff"]["unlocked"]
            owned = YAN_REFRESH_TALENT in unlocked and bool(unlocked[YAN_REFRESH_TALENT])
            if yan_refresh_enabled(self.player_data["rlv2"]["current"]["game"], owned):
                self.player_data.extra_save.save_obj[RUN_PROGRESS][YAN_REFRESH] = {"version": 1, "nodes": {}}

    def regenerate_yan_shelf(self):
        """A fresh shelf that keeps the candle smoke when it is still unsold, since it is offered only once a run."""
        goods = self.get_good_lst()
        shelf = shop_content(opening_roguelike_pending(self.player_data["rlv2"]["current"], "SHOP"))["goods"].copy()
        smoke = next(
            (good for good in shelf if good["itemId"] == SMOKE and good["count"] and not good.get("_sold")), None,
        )
        if smoke is not None and all(good["itemId"] != SMOKE for good in goods):
            goods.append({**smoke, "index": str(len(goods))})
        return goods

    def refresh_site(self, current):
        progress = self.player_data.extra_save.save_obj.get(RUN_PROGRESS, {})
        cursor = current["player"]["cursor"]
        event = opening_roguelike_pending(current, "SHOP")
        if (
            YAN_REFRESH not in progress or cursor["position"] is None or current["player"]["state"] != "PENDING"
            or event is None or shop_content(event)["id"] == SKY_SHOP
            or self.node_type_name(self.get_current_node()) != "SHOP"
        ):
            return None
        consumable = current["inventory"]["consumable"]
        return {
            "key": f"{cursor['zone']}:{self.get_current_node()['index']}", "state_key": YAN_REFRESH,
            "rule": {
                **YAN_REFRESH_RULE, "surcharge": yan_refresh_surcharge(current["game"]["modeGrade"]), "discount": 0,
            },
            "regenerate": self.regenerate_yan_shelf, "bought": self.shop_bought_items(current),
            "funds": lambda: yan_kit_count(consumable), "pay": lambda cost: spend_yan_kit(consumable, cost),
        }

    def get_raidian_buff_lst(self, stage_floor):
        raidian_buff_lst = []

        if stage_floor > 1:
            stage_floor -= 1

            raidian_buff_lst += [
                {
                    "key": "char_attribute_add",
                    "blackboard": [
                        {"key": "max_deploy_count", "value": 2},
                        {
                            "key": "selector.char",
                            "valueStr": "token_10051_radian_tower1|token_10052_radian_tower2|token_10053_radian_tower3",
                        },
                    ],
                },
            ]

        if stage_floor > 1:
            stage_floor -= 1

            raidian_buff_lst += [
                {
                    "key": "char_attribute_add",
                    "blackboard": [
                        {"key": "attack_speed", "value": 35},
                        {
                            "key": "selector.char",
                            "valueStr": "token_10051_radian_tower1|token_10052_radian_tower2|token_10053_radian_tower3",
                        },
                    ],
                },
            ]

        if stage_floor > 1:
            stage_floor -= 1

            raidian_buff_lst += [
                {
                    "key": "deck_card_buff",
                    "blackboard": [
                        {"key": "dont_occupy_deploy_cnt", "value": 1},
                        {
                            "key": "selector.char",
                            "valueStr": "token_10051_radian_tower1|token_10052_radian_tower2|token_10053_radian_tower3",
                        },
                    ],
                },
                {
                    "key": "char_ability_new_at_root",
                    "blackboard": [
                        {"key": "key", "valueStr": "rogue_2_occupy_zero[token]"},
                        {
                            "key": "selector.char",
                            "valueStr": "token_10051_radian_tower1|token_10052_radian_tower2|token_10053_radian_tower3",
                        },
                    ],
                },
            ]

        return raidian_buff_lst

    def get_unkeep_buff(self):
        unkeep_buff = super().get_unkeep_buff()

        stage_id = self.request_json["stageId"]
        stage_floor = self.get_stage_floor(stage_id)

        raidian_buff_lst = self.get_raidian_buff_lst(stage_floor)

        unkeep_buff += raidian_buff_lst

        return unkeep_buff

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
                    {
                        "key": "selector.enemy_exclude",
                        "valueStr": "enemy_10061_cjglon|enemy_10062_cjblon",
                    },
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
                        "valueStr": "enemy_1196_msfyin|enemy_1196_msfyin_2|enemy_1198_msfshu|enemy_1198_msfshu_2|enemy_1200_msfjin|enemy_1200_msfjin_2|enemy_1202_msfzhi|enemy_1202_msfzhi_2|enemy_1204_msfhu|enemy_1204_msfhu_2|enemy_1206_msfpin|enemy_1206_msfpin_2|enemy_1208_msfji|enemy_1208_msfji_2|enemy_1210_msfden|enemy_1210_msfden_2|enemy_10059_cjgfod|enemy_10060_cjbfod|enemy_2121_dyspl2|enemy_2101_dyspll",
                    },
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
                        {
                            "key": "selector.enemy_exclude",
                            "valueStr": "enemy_10061_cjglon|enemy_10062_cjblon",
                        },
                    ],
                },
                {
                    "key": "global_buff_normal",
                    "blackboard": [
                        {"key": "key", "valueStr": "enemy_max_hp_down"},
                        {"key": "max_hp", "value": floor_difficulty_rate},
                        {
                            "key": "selector.enemy_exclude",
                            "valueStr": "enemy_1196_msfyin|enemy_1196_msfyin_2|enemy_1198_msfshu|enemy_1198_msfshu_2|enemy_1200_msfjin|enemy_1200_msfjin_2|enemy_1202_msfzhi|enemy_1202_msfzhi_2|enemy_1204_msfhu|enemy_1204_msfhu_2|enemy_1206_msfpin|enemy_1206_msfpin_2|enemy_1208_msfji|enemy_1208_msfji_2|enemy_1210_msfden|enemy_1210_msfden_2|enemy_10059_cjgfod|enemy_10060_cjbfod|enemy_2121_dyspl2|enemy_2101_dyspll",
                        },
                    ],
                },
            ]
        return stage_buff_lst


class Rlv2Theme6BasicManager(BlackflowEventMixin, EmployRoute, Rlv2BasicManager):
    def __init__(self, player_data, theme_id, request_json, response):
        super().__init__(player_data, theme_id, request_json, response)
        self.vehicle_landing = None
        self.vehicle_replay_deleted = None
        self.resident_movement_request = False

    def get_node_idx(self, node_pos_x, node_pos_y):
        if node_pos_y < 0 and self.player_data.is_opening:
            progress = self.player_data.extra_save.save_obj.get(RUN_PROGRESS, {})
            if progress.get(BLACKFLOW_RULES, {}).get("eventFootVersion") in (2, 3, 4):
                # Zone keys must parse as integers, even though grid routes use strings.
                return str(node_pos_x * 100 + node_pos_y)
        return super().get_node_idx(node_pos_x, node_pos_y)

    def open_run_ticket(self, ticket_id):
        event = super().open_run_ticket(ticket_id)
        current = self.player_data["rlv2"]["current"]
        ticket = current["inventory"]["recruit"][ticket_id]
        progress = self.player_data.extra_save.save_obj.get(RUN_PROGRESS, {})
        if not progress.get(BLACKFLOW_RULES, {}).get("initialSupport") or "initialAssist" in progress:
            return event
        theme = opening_roguelike_theme(self.theme_id)
        if (
            opening_initial_recruit(current, ticket)
            and ticket["id"] in theme["recruitTickets"]
            and "TIER_6" in theme["recruitTickets"][ticket["id"]]["rarityList"].copy()
            and not opening_ticket_traits(theme, ticket["id"])[1]
        ):
            ticket["needAssist"] = True
        return event

    def initial_support(self, *, recruit):
        unavailable = {"result": 1, "error": "Unavailable initial support recruitment"}
        request = self.request_json
        ticket_id, profession = request.get("ticketIndex"), request.get("profession")
        if not isinstance(ticket_id, str) or not isinstance(profession, str):
            return unavailable
        current = self.player_data["rlv2"]["current"]
        tickets = current["inventory"]["recruit"]
        progress = self.player_data.extra_save.save_obj.get(RUN_PROGRESS, {})
        if ticket_id not in tickets or not progress.get(BLACKFLOW_RULES, {}).get("initialSupport"):
            return unavailable
        ticket = tickets[ticket_id]
        receipt = [ticket_id, profession, request.get("assistUid"), request.get("assistCharId")]
        if (
            recruit and progress.get("initialAssist") == receipt and ticket["state"] == 2
            and opening_initial_recruit(current, ticket)
            and ticket["result"] is not None and ticket["result"]["type"] == "ASSIST"
        ):
            card = ticket["result"].copy()
            player = current["player"]
            self.response["chars"] = [card]
            self.replay_player_pending(player, None)
            delta = self.replay_delta["rlv2"]["current"]
            delta["player"]["property"] = {"population": copy_mission_state(player["property"]["population"])}
            delta["inventory"] = {
                "recruit": {ticket_id: ticket.copy()},
                "relic": copy_mission_state(current["inventory"]["relic"]),
            }
            card_id = str(card["instId"])
            delta["troop"] = {"chars": {card_id: current["troop"]["chars"][card_id].copy()}}
            deleted = {"rlv2": {"current": {"inventory": {"recruit": {
                ticket_id: ["assistList", "starFriendAssistList"],
            }}}}}
            return super().movement_response(deleted=deleted)
        pending = opening_roguelike_pending(current, "RECRUIT")
        if (
            pending is None or pending["content"]["recruit"]["ticket"] != ticket_id
            or ticket["state"] != 1 or not ticket["needAssist"]
            or not opening_initial_recruit(current, ticket) or "initialAssist" in progress
        ):
            return unavailable
        theme = opening_roguelike_theme(self.theme_id)
        definition = theme["recruitTickets"][ticket["id"]]
        if profession not in definition["professionList"].copy() or profession not in profession_assist_lst_dict:
            return unavailable
        lists = ticket["assistList"].copy() if "assistList" in ticket else {}
        if not recruit:
            lists[profession] = self.initial_support_options(theme, current, ticket, profession)
            ticket["assistList"] = lists
            ticket["starFriendAssistList"] = {}
            return self.response
        offer = next(
            (item for item in lists.get(profession, ())
             if item["orig"]["uid"] == receipt[2] and item["recruit"]["charId"] == receipt[3]),
            None,
        )
        if offer is None:
            return unavailable
        self.finish_recruit(current, ticket_id, offer["recruit"].copy())
        if "chars" in self.response:
            progress["initialAssist"] = receipt
        return self.response

    def initial_support_options(self, theme, current, ticket, profession):
        owned = {char["charId"] for _, char in current["troop"]["chars"]}
        roster = player_data_template["troop"]["chars"]
        offers = []
        for _, char_id in profession_assist_lst_dict[profession]:
            num_id = get_char_num_id(char_id)
            key = str(num_id)
            if char_id in owned or key not in roster or not opening_obtainable(char_id):
                continue
            shared = build_assist_char_obj(self.player_data, char_id)
            option = self.run_recruit_option(roster[key].copy(), str(len(offers)), limited=True)
            option["type"] = "ASSIST"
            quote_opening_recruits(theme, current, [option], ticket["id"], initial=True)
            offers.append({
                "orig": {
                    "uid": get_friend_uid_from_assist_lst_idx(num_id), "nickName": "罗德岛", "nickNumber": "0000",
                    "level": 120, "avatarId": "0", "avatar": {"type": "ICON", "id": "avatar_def_01"},
                    "aliasName": null, "assistSlotIndex": 0, "assistCharList": [shared, null, null],
                    "isFriend": false, "canRequestFriend": false, "isStarFriend": false,
                },
                "recruit": option,
            })
            if len(offers) == 9:
                break
        return offers

    def rlv2_finishEvent(self):
        current = self.player_data["rlv2"]["current"]
        if (
            self.procedural_seed() is not None and not len(current["map"]["zones"])
            and current["game"]["mode"] == "NORMAL"
        ):
            progress = self.player_data.extra_save.save_obj[RUN_PROGRESS]
            record = self.player_data["rlv2"]["outer"][self.theme_id]["record"].copy()
            rules = progress.setdefault(BLACKFLOW_RULES, {})
            rules["betaUnlocked"] = blackflow_route_unlocked(record)
            if current["game"]["modeGrade"] >= WEATHER_MIN_GRADE and current["game"]["predefined"] is None:
                progress.pop(BLACKFLOW_STORAGE_WEATHER, None)
                progress[BLACKFLOW_WEATHER] = {
                    "version": rules.get("layoutVersion", 1), "floors": {}, "shops": {}, "clears": [],
                }
            if blackflow_selected_band(current) == FOG_BAND:
                progress[BLACKFLOW_FOG] = {"version": 1, "rewards": {}}
        if not super().rlv2_finishEvent():
            return

        monthly = current["game"]["mode"] == MONTH_TEAM
        if self.has_blackflow_route() and (monthly or current["game"]["predefined"] is None):
            band = blackflow_selected_band(current)
            run = self.player_data.extra_save.save_obj[RUN_PROGRESS]
            grade = current["game"]["modeGrade"] if run[BLACKFLOW_RULES].get("layoutVersion") == 2 else 0
            current["module"]["scrap"] = new_blackflow_scrap(self.player_data, band, grade=grade)
            scrap = current["module"]["scrap"]
            progress = blackflow_scrap_progress(self.player_data)
            if run[BLACKFLOW_RULES].get("layoutVersion") != 2:
                progress.pop("vehiclePool", None)
            for item_id in BLACKFLOW_STARTING_SCRAP.get(band, ()):
                add_blackflow_scrap(scrap, progress, item_id)
            self.grant_pioneer_start(current, band, scrap, progress)
            for _ in range(blackflow_starting_seeds(run)):
                add_blackflow_scrap(scrap, progress, "rogue_6_scrap_G_01")
        else:
            current["module"]["scrap"] = {
                "activeVehicle": {"isWalk": false, "instId": "s_1"},
                "inventory": {
                    "s_1": {
                        "instId": "s_1",
                        "id": "rogue_6_scrap_M_11",
                        "value": 1,
                        "useCnt": 3,
                        "ts": 1700000000,
                    },
                },
                "limit": 10,
            }

        steps = 999
        if self.has_blackflow_route():
            progress = self.player_data.extra_save.save_obj[RUN_PROGRESS]
            wings = has_opening_blackflow_life_game_node(progress, BLACKFLOW_WINGS)
            steps = BLACKFLOW_STEPS[1] + int(monthly or wings)
        grid_zone_obj = {"zones": {}, "stepRemain": steps, "needConfirmStepZero": false}
        map_obj = self.player_data["rlv2"]["current"]["map"]["zones"]

        for _, zone_obj in map_obj:
            grid_zone_obj["zones"][zone_obj["id"]] = opening_grid_floor(
                node_id for node_id, _ in zone_obj["nodes"]
            )

        self.player_data["rlv2"]["current"]["module"]["gridZone"] = grid_zone_obj

        self.player_data["rlv2"]["current"]["player"]["cursor"]["position"] = {
            "x": 0,
            "y": 0,
        }
        self.sync_blackflow_weather(current)
        self.reveal_blackflow_vision(current)
        self.grant_zone_employed(current)

    def prepare_procedural_floor(self, zone, floor, types):
        if self.has_blackflow_route():
            current = self.player_data["rlv2"]["current"]
            progress = self.player_data.extra_save.save_obj[RUN_PROGRESS]
            rules = progress[BLACKFLOW_RULES]
            expanded = rules.get("layoutVersion") == 2
            if floor == 1 and current["game"]["mode"] == "NORMAL" and not current["game"]["predefined"]:
                progress[BLACKFLOW_ENDINGS] = None
            if floor == BLACKFLOW_ENDING_FLOOR and (destination := blackflow_ending_destination(progress)):
                ending_zone = blackflow_ending_floor(
                    zone["index"], destination, self.get_node_idx,
                    empty_type=GRID_EMPTY, boss_type=types["boss"],
                    blackflow_v2=expanded, seed=self.procedural_seed(), types=types,
                    orthogonal_walk=rules.get("eventFootVersion") in (3, 4),
                )
                return ending_zone if expanded else self.hide_blackflow_floor(ending_zone)
            prepare_blackflow_floor(
                zone, floor, has_blackflow_beta(current["inventory"]), self.get_node_idx,
                rules=rules, seed=self.procedural_seed(), has_alpha=has_route_relic(current, BLACKFLOW_ALPHA),
            )
            if expanded and current["game"]["mode"] == "NORMAL":
                place_blackflow_scrap_shop(zone, floor, self.get_node_idx)
                add_blackflow_extras(
                    zone, floor, self.get_node_idx, seed=self.procedural_seed(),
                    house_seen=rules.get("houseSeen", False), weather=BLACKFLOW_WEATHER in progress, light=True,
                )
            sun = progress.get(sun_route.BLACKFLOW_SUN)
            if floor in (1, 2) and sun and sun["phase"] == "offered":
                add_blackflow_sun_exit(zone)
            if floor == 3 and sun:
                boss = zone["nodes"][self.get_node_idx(4, 0)]
                plan = sun_route.blackflow_sun_floor(
                    sun, floor=floor, middle_stage_id=boss["stage"],
                    relic_ids=(item["id"] for _, item in current["inventory"]["relic"]),
                )
                if plan is not None:
                    add_blackflow_sun_island(zone, plan, self.get_node_idx, types["battle"])
            if (
                (floor in (2, 3, 4) if expanded else floor == EXPEDITION_FLOOR)
                and progress.get(BLACKFLOW_EXPEDITION, {}).get("phase") == "offered"
                and not self.has_sun_prayer(current)
            ):
                add_blackflow_scout(zone, self.get_node_idx)
            warehouse = progress.get(BLACKFLOW_STORAGE_WEATHER)
            if warehouse is not None and warehouse["version"] == 1:
                if floor == 2 and zone["id"] == "zone_2":
                    merchant_id = self.get_node_idx(2, 0)
                    merchant = zone["nodes"].get(merchant_id)
                    if merchant is not None and merchant["type"] == types["shop"] and "zone_end" not in merchant:
                        warehouse["area"] = {
                            "floor": floor, "zoneIndex": zone["index"], "zoneId": zone["id"], "nodeId": merchant_id,
                        }
                elif floor > 2:
                    warehouse.pop("area", None)
                    warehouse.pop("stock", None)
            weather = progress.get(BLACKFLOW_WEATHER)
            if weather is not None and weather["version"] == 1 and str(zone["index"]) not in weather["floors"]:
                plan = blackflow_weather_plan(
                    zone, grade=current["game"]["modeGrade"], floor=floor,
                    map_seed=self.procedural_seed(), elite_type=types["elite"],
                )
                if plan is not None:
                    weather["floors"][str(zone["index"])] = plan
        return self.hide_blackflow_floor(zone)

    def place_floor_nodes(self, zone, floor):
        super().place_floor_nodes(zone, floor)
        if not self.has_blackflow_route():
            return
        progress = self.player_data.extra_save.save_obj[RUN_PROGRESS]
        if progress[BLACKFLOW_RULES].get("layoutVersion") != 2:
            return
        current = self.player_data["rlv2"]["current"]
        if progress[BLACKFLOW_RULES].get("eventNodes"):
            self.place_blackflow_event_nodes(zone, floor)
        self.reveal_blackflow_light(zone, current, progress, visited=False)
        if floor == 5:
            for node in zone["nodes"].values():
                if node["type"] in (BLACKFLOW_STORY, BLACKFLOW_STORY_HIDDEN):
                    node["visibility"] = 0
        # Compute the affected cells only after all optional nodes have been placed.
        weather = progress.get(BLACKFLOW_WEATHER)
        if not weather or str(zone["index"]) in weather["floors"]:
            return
        hunt = progress.get(BLACKFLOW_HUNT, {}).get("encounter") or {}
        escaped = hunt.get("phase") == "escaped" and hunt.get("floor") == floor - 1 and bool(hunt.get("reportId"))
        plan = blackflow_weather_plan(
            zone, grade=current["game"]["modeGrade"], floor=floor, map_seed=self.procedural_seed(),
            elite_type=self.get_node_type_int(self.theme_id, self.NodeType.ELITE_BATTLE),
            weather=weather, band=blackflow_selected_band(current), hunted=escaped,
            force_id=weather.pop("nextWeather", None),
            beautiful_new_land=progress[BLACKFLOW_RULES].get(BLACKFLOW_NEW_LAND_VERSION) == 1,
        )
        if plan is not None:
            weather["floors"][str(zone["index"])] = plan
            if plan.get("hidden"):
                self.reveal_blackflow_light(zone, current, progress, visited=False)

    def reveal_blackflow_light(self, zone, current, progress, *, visited):
        weather = progress.get(BLACKFLOW_WEATHER, {}).get("floors", {}).get(str(zone["index"]), {})
        if BLACKFLOW_FOG not in progress and not (weather.get("hidden") and weather.get("state") == "active"):
            return
        count = 0
        for key in blackflow_light_nodes(
            zone, grade=current["game"]["modeGrade"], visited=visited,
            split=has_opening_blackflow_life_game_node(progress, "rogue_6_difficulty_1"),
        ):
            node = zone["nodes"][key]
            if progress[BLACKFLOW_RULES].get("eventFootVersion") in (3, 4) and node["pos"]["y"] < -1:
                continue
            if "visibility" in node and node["visibility"]:
                node["visibility"] = 0
                count += 1
        if count:
            apply_blackflow_goods(current, progress, "reveal", count=count)

    def hide_blackflow_floor(self, zone):
        if BLACKFLOW_FOG in self.player_data.extra_save.save_obj.get(RUN_PROGRESS, {}):
            hide_blackflow_floor(zone, GRID_EMPTY)
        return zone

    def blackflow_fog_view(self, current):
        zone = current["map"]["zones"][str(current["player"]["cursor"]["zone"])]
        grid_nodes = current["module"]["gridZone"]["zones"][zone["id"]]["nodes"]
        return zone, {
            node_id: {
                "next": [self.get_node_idx(pos["x"], pos["y"]) for pos in node["next"].copy()],
                "open": node["type"] == GRID_EMPTY or grid_nodes[node_id]["state"] == 2,
                "visibility": node["visibility"] if "visibility" in node else 0,
            }
            for node_id, node in zone["nodes"]
        }

    def reveal_blackflow_vision(self, current, *, landing=False):
        fog = self.player_data.extra_save.save_obj.get(RUN_PROGRESS, {}).get(BLACKFLOW_FOG)
        player = current["player"]
        cursor = player["cursor"]
        if fog is None or cursor["position"] is None:
            return
        zone, view = self.blackflow_fog_view(current)
        revealed = blackflow_natural_reveal(
            view, self.get_node_idx(cursor["position"]["x"], cursor["position"]["y"]),
        )
        revealed = blackflow_weather_reveal(current, revealed)
        if landing:
            for node_id in revealed:
                view[node_id]["visibility"] = 0
            seed = f"{self.procedural_seed()}:{cursor['zone']}:{len(player['trace'])}:reveal"
            picked = blackflow_random_reveal(view, seed)
            blackflow_scrap_progress(self.player_data)["lastLanding"]["revealed"] = picked
            revealed += picked
        for node_id in revealed:
            zone["nodes"][node_id]["visibility"] = 0
            view[node_id]["visibility"] = 0
        if revealed:
            progress = self.player_data.extra_save.save_obj[RUN_PROGRESS]
            apply_blackflow_goods(current, progress, "reveal", count=len(set(revealed)))
        self.pay_blackflow_fog(current, blackflow_fog_reward(zone["id"], view, fog["rewards"]), zone["id"])

    def pay_blackflow_fog(self, current, amount, zone_id):
        fog = self.player_data.extra_save.save_obj[RUN_PROGRESS][BLACKFLOW_FOG]
        if not amount or not has_route_relic(current, FOG_RELIC):
            return
        fog["rewards"][zone_id] = amount
        apply_run_resource(current["player"]["property"], "GOLD", amount)
        record_opening_roguelike_fact(
            self.player_data, "item_gain", itemId="rogue_6_gold", count=amount, source="fog_clear",
        )

    def enter_blackflow_fog_zone(self, current):
        fog = self.player_data.extra_save.save_obj.get(RUN_PROGRESS, {}).get(BLACKFLOW_FOG)
        if fog is not None:
            zone_id = current["map"]["zones"][str(current["player"]["cursor"]["zone"])]["id"]
            self.pay_blackflow_fog(
                current, blackflow_fog_reward(zone_id, {}, fog["rewards"], entering=True), zone_id,
            )

    def grant_pioneer_start(self, current, band, scrap, progress):
        seed = self.procedural_seed()
        for pool_id in PIONEER_START_POOLS.get(band, ()):
            item_id = (
                pioneer_scrap_draw(pool_id, f"{seed}:start:{pool_id}:pioneer")
                if progress.get("vehiclePool") == 2 else BLACKFLOW_WHEEL
            )
            add_blackflow_scrap(scrap, progress, item_id)
        for item_id in PIONEER_START_ITEMS.get(band, ()):
            add_blackflow_scrap(scrap, progress, item_id)
        self.grant_pioneer_zone_scrap(current)

    def grant_pioneer_zone_scrap(self, current):
        progress = blackflow_scrap_progress(self.player_data)
        scrap = current_blackflow_scrap(self.player_data)
        if (
            progress is None or scrap is None or "zoneGrants" not in progress
            or blackflow_selected_band(current) not in PIONEER_BANDS
        ):
            return
        zone_key = str(current["player"]["cursor"]["zone"])
        if zone_key in progress["zoneGrants"]:
            return
        item_id = (
            pioneer_scrap_draw(PIONEER_ZONE_POOL, f"{self.procedural_seed()}:{zone_key}:pioneer")
            if progress.get("vehiclePool") == 2 else BLACKFLOW_WHEEL
        )
        progress["zoneGrants"][zone_key] = add_blackflow_scrap(scrap, progress, item_id)

    def sync_blackflow_weather(self, current):
        weather = self.player_data.extra_save.save_obj.get(RUN_PROGRESS, {}).get(BLACKFLOW_WEATHER)
        if weather is None:
            return
        zone_key = str(current["player"]["cursor"]["zone"])
        for key, state in weather["floors"].items():
            if key != zone_key and state["state"] == "active":
                state["state"] = "lapsed"
        module = current["module"]
        step = module["weather"]["weatherStep"] if "weather" in module else 0
        value = blackflow_weather_module(weather["floors"].get(zone_key), step)
        if "weather" not in module:
            module["weather"] = value
            return
        # Assigning a dict only merges into the stored one, so stale area keys go explicitly.
        stored = module["weather"]
        area = stored["effectArea"]
        for node_id in [node_id for node_id, _ in area if node_id not in value["effectArea"]]:
            del area[node_id]
        for key, item in value.items():
            stored[key] = item

    def clear_blackflow_weather(self, current, stage_id, result, reward):
        weather = self.player_data.extra_save.save_obj.get(RUN_PROGRESS, {}).get(BLACKFLOW_WEATHER)
        cursor = current["player"]["cursor"]
        if weather is None or cursor["position"] is None:
            return
        state = weather["floors"].get(str(cursor["zone"]))
        node = self.get_current_node()
        blackflow_weather_victory(
            player_data=self.player_data, state=state, node=node, result=result, map_seed=self.procedural_seed(),
        )
        if not blackflow_weather_clear(
            state, zone_index=cursor["zone"], node_id=node["index"], won=result[0],
        ):
            return
        state["state"] = "cleared"
        restored = restore_blackflow_weather_visibility(current, state)
        if restored:
            run = self.player_data.extra_save.save_obj[RUN_PROGRESS]
            apply_blackflow_goods(current, run, "reveal", count=restored)
        weather["clears"].append({
            "zoneIndex": cursor["zone"], "eye": node["index"], "reportId": result[3],
            "mainId": state["mainId"], "subId": state["subId"],
        })
        self.record_node_fact("weather_clear", mainId=state["mainId"], subId=state["subId"])
        self.sync_blackflow_weather(current)
        count = WEATHER_CLEAR_RELICS.get(blackflow_selected_band(current), 0)
        if not count:
            return
        grid = current["module"]["gridZone"]
        grid["stepRemain"] += WEATHER_CLEAR_STEPS
        grid["needConfirmStepZero"] = false
        offered = {item["id"] for group in reward["rewards"] for item in group["items"]}
        candidates = [
            item_id for item_id, _ in self.blackflow_relic_candidates(current)
            if item_id not in offered
        ]
        for item_id in blackflow_weather_relics(candidates, count, self.procedural_seed(), cursor["zone"]):
            self.add_run_relic(item_id)
            record_opening_roguelike_fact(
                self.player_data, "item_gain", itemId=item_id, count=1, source="weather_clear",
            )

    def current_blackflow_sun(self):
        return self.player_data.extra_save.save_obj.get(RUN_PROGRESS, {}).get(sun_route.BLACKFLOW_SUN)

    def has_sun_prayer(self, current):
        return self.current_blackflow_sun() is not None and has_route_relic(current, sun_route.PRAYER_RELIC)

    def has_blackflow_route(self):
        return self.procedural_seed() is not None and BLACKFLOW_RULES in (
            self.player_data.extra_save.save_obj[RUN_PROGRESS]
        )

    def warehouse_shop_context(self, current):
        run = self.player_data.extra_save.save_obj.get(RUN_PROGRESS, {})
        warehouse = run.get(BLACKFLOW_STORAGE_WEATHER)
        if warehouse is None or warehouse["version"] != 1 or "area" not in warehouse:
            return None
        cursor = current["player"]["cursor"]
        position = cursor["position"]
        if position is None:
            return None
        zone_index = cursor["zone"]
        zone = current["map"]["zones"][str(zone_index)]
        node = self.get_current_node()
        if "zone_end" in node or self.node_type_name(node) != "SHOP":
            return None
        effect = warehouse_shop_effect(
            warehouse["area"], floor=self.logical_floor(zone_index), zone_index=zone_index,
            zone_id=zone["id"], node_id=node["index"],
        )
        if effect is not None:
            return warehouse, effect

    def blackflow_weather_shop(self, current):
        weather = self.player_data.extra_save.save_obj.get(RUN_PROGRESS, {}).get(BLACKFLOW_WEATHER)
        cursor = current["player"]["cursor"]
        if weather is None or cursor["position"] is None:
            return None
        node = self.get_current_node()
        if self.node_type_name(node) not in ("SHOP", "SCRAP_SHOP"):
            return None
        zone_index = cursor["zone"]
        effect = blackflow_weather_effect(
            weather["floors"].get(str(zone_index)), zone_index=zone_index, node_id=node["index"],
            zone_end="zone_end" in node,
        )
        return weather["shops"], f"{zone_index}:{node['index']}", effect

    def blackflow_shop_effect(self, current):
        if (shop := self.blackflow_weather_shop(current)) is not None:
            return shop[2]
        context = self.warehouse_shop_context(current)
        return context[1] if context is not None else None

    def blackflow_weather_sale_allowed(self, current, effect):
        if effect is not None:
            return True
        weather = self.player_data.extra_save.save_obj.get(RUN_PROGRESS, {}).get(BLACKFLOW_WEATHER)
        if weather is None:
            return False
        zone_index = current["player"]["cursor"]["zone"]
        node = self.get_current_node()
        return blackflow_weather_sale_site(
            weather["floors"].get(str(zone_index)), zone_index=zone_index, node_id=node["index"],
            zone_end="zone_end" in node,
        )

    def reduced_weather_goods(self, goods, removed):
        items = opening_roguelike_theme(self.theme_id)["items"]
        kinds = {
            good["itemId"]: items[good["itemId"]]["type"]
            for good in goods if good["itemId"] not in (BLACKFLOW_BETA, BLACKFLOW_WHEEL)
        }
        return warehouse_shop_stock(
            goods,
            {item_id for item_id, kind in kinds.items() if kind == "RELIC"},
            {item_id for item_id, kind in kinds.items() if kind == "RECRUIT_TICKET"},
            removed,
        )

    def get_good_lst(self):
        current = self.player_data["rlv2"]["current"]
        if (shop := self.blackflow_weather_shop(current)) is not None:
            shops, key, effect = shop
            if key in shops and "stock" in shops[key]:
                return deepcopy(shops[key]["stock"])
            goods = super().get_good_lst()
            if effect is None:
                return goods
            shops[key] = {"removedSlots": effect["removedSlots"]}
            return self.reduced_weather_goods(goods, effect["removedSlots"])
        context = self.warehouse_shop_context(current)
        if context is None:
            return super().get_good_lst()
        warehouse, _ = context
        if "stock" in warehouse:
            return deepcopy(warehouse["stock"])
        return self.reduced_weather_goods(super().get_good_lst(), 1)

    def replay_blackflow_small_gift_purchase(self):
        buy = self.request_json.get("buy")
        leave = self.request_json.get("leave")
        staying = leave is False or (type(leave) is int and leave == 0)
        if (
            not staying or not isinstance(buy, list) or len(buy) != 1 or not isinstance(buy[0], str)
            or not self.has_blackflow_route()
        ):
            return None
        current = self.player_data["rlv2"]["current"]
        game, player = current["game"], current["player"]
        cursor = player["cursor"]
        run = self.player_data.extra_save.save_obj[RUN_PROGRESS]
        if (
            game["mode"] != "NORMAL" or game["predefined"] is not None
            or not run[BLACKFLOW_RULES].get(BLACKFLOW_SMALL_GIFT_UNLOCKED)
            or player["state"] != "PENDING" or cursor["position"] is None
        ):
            return None
        pending = opening_roguelike_pending(current, "SHOP")
        if pending is None:
            return None
        node = self.get_current_node()
        if self.node_type_name(node) != "SHOP" or self.blackflow_node_completed(node):
            return None
        shop = shop_content(pending)
        if "_done" not in shop or shop["_done"] is not False:
            return None
        index = buy[0]
        selected = [good for _, good in shop["goods"] if good["index"] == index]
        if len(selected) != 1:
            return None
        row = selected[0]
        if (
            row["itemId"] != BLACKFLOW_SMALL_GIFT or row["count"] != 0
            or "_sold" not in row or row["_sold"] is not True
        ):
            return None

        facts = run.get("facts", ())
        fact_count = BLACKFLOW_SMALL_GIFT_DRAW_COUNT + 2
        if len(facts) < fact_count:
            return None
        # The purchase writes all three child gains, then the purchase and parent gain together.
        *gifts, purchase, parent = facts[-fact_count:]
        if (
            purchase.get("kind") != "shop_purchase" or purchase.get("itemId") != BLACKFLOW_SMALL_GIFT
            or purchase.get("count") != 1 or purchase.get("goldCost") != row["priceCount"]
            or purchase.get("zoneIndex") != cursor["zone"] or purchase.get("nodeId") != node["index"]
            or parent.get("itemId") != BLACKFLOW_SMALL_GIFT
        ):
            return None
        if blackflow_fact_version(run) >= 1 and purchase_batch(purchase) != 1:
            return None
        if any(fact.get("kind") != "item_gain" or fact.get("source") != "shop" or fact.get("count") != 1
               for fact in (*gifts, parent)):
            return None
        gift_ids = {fact.get("itemId") for fact in gifts}
        if len(gift_ids) != BLACKFLOW_SMALL_GIFT_DRAW_COUNT or not gift_ids.issubset(BLACKFLOW_SMALL_GIFT_POOL):
            return None
        item_ids = gift_ids | {BLACKFLOW_SMALL_GIFT}
        relics = {slot: item.copy() for slot, item in current["inventory"]["relic"] if item["id"] in item_ids}
        if len(relics) != len(item_ids) or {item["id"] for item in relics.values()} != item_ids:
            return None

        self.replay_delta = {"rlv2": {"current": {
            "player": {"pending": player["pending"].copy(), "property": copy_mission_state(player["property"])},
            "inventory": {"relic": relics},
        }}}
        return super().movement_response()

    def replay_blackflow_sold_purchase(self):
        """Restore the current state when a supported single purchase of a sold row is resent."""
        buy = self.request_json.get("buy")
        leave = self.request_json.get("leave")
        staying = leave is False or (type(leave) is int and leave == 0)
        if (
            not staying or self.request_json.get("recycle") or not isinstance(buy, list) or len(buy) != 1
            or not isinstance(buy[0], str) or not self.has_blackflow_route()
        ):
            return None
        current = self.player_data["rlv2"]["current"]
        game, player = current["game"], current["player"]
        cursor = player["cursor"]
        run = self.player_data.extra_save.save_obj[RUN_PROGRESS]
        if game["mode"] != "NORMAL" or player["state"] != "PENDING" or cursor["position"] is None:
            return None
        pending = opening_roguelike_pending(current, "SHOP")
        if pending is None:
            return None
        node = self.get_current_node()
        if (
            self.node_type_name(node) != "SHOP" or self.blackflow_node_completed(node) or self.employ_node_open(current)
        ):
            return None
        shop = shop_content(pending)
        if "_done" not in shop or shop["_done"] is not False:
            return None
        selected = [good for _, good in shop["goods"] if good["index"] == buy[0]]
        if len(selected) != 1:
            return None
        row = selected[0]
        item_id = row["itemId"]
        tool = opening_roguelike_theme(self.theme_id)["items"][item_id]["type"] == "ACTIVE_TOOL"
        if (
            row["count"] != 0 or "_sold" not in row or row["_sold"] is not True
            or not (tool or item_id in (BLACKFLOW_BANK_CUP, BLACKFLOW_TREASURE_RELIC, BLACKFLOW_BETA, BLACKFLOW_WHEEL))
        ):
            return None

        facts = run.get("facts", ())
        if len(facts) < 2:
            return None
        purchase, gain = facts[-2], facts[-1]
        if (
            purchase.get("kind") != "shop_purchase" or purchase.get("itemId") != item_id or purchase.get("count") != 1
            or purchase.get("zoneIndex") != cursor["zone"] or purchase.get("nodeId") != node["index"]
            or gain.get("kind") != "item_gain" or gain.get("itemId") != item_id
            or gain.get("source") != "shop" or gain.get("count") != 1
        ):
            return None
        versioned = blackflow_fact_version(run) >= 1
        if versioned and purchase_batch(purchase) != 1:
            return None
        if item_id == BLACKFLOW_WHEEL:
            price, cost = row["priceCount"], purchase.get("goldCost")
            if (
                not versioned or game["predefined"] is not None
                or cursor["zone"] != self.get_zone_idx(0) or node["index"] != "200" or purchase.get("floor") != 1
                or row["origCost"] != BLACKFLOW_WHEEL_PRICE or type(price) is not int or price < 0
                or type(cost) is not int or cost != price
                or sum(good["itemId"] == BLACKFLOW_WHEEL for _, good in shop["goods"]) != 1
            ):
                return None
            scrap = current_blackflow_scrap(self.player_data)
            next_number = run.get(BLACKFLOW_SCRAP, {}).get("nextNumber")
            if scrap is None or type(next_number) is not int or next_number < 2:
                return None
            # The latest single wheel purchase allocates exactly one slot.
            slot = f"s_{next_number - 1}"
            wheel = scrap["inventory"].copy().get(slot, {})
            uses = wheel.get("useCnt")
            held = wheel.get("instId") == slot and wheel.get("id") == BLACKFLOW_WHEEL and type(uses) is int and uses == 1
        elif item_id == BLACKFLOW_BETA:
            rules = run[BLACKFLOW_RULES]
            price = row["priceCount"]
            cost = purchase.get("goldCost")
            if (
                game["predefined"] is not None or rules.get(BLACKFLOW_SHOP_PRICES) != 1
                or not rules.get("betaUnlocked") or not 1 <= self.logical_floor(cursor["zone"]) <= 3
                or row["origCost"] != 1 or type(price) is not int or price not in (0, 1)
                or type(cost) is not int or cost != price
                or sum(good["itemId"] == BLACKFLOW_BETA for _, good in shop["goods"]) != 1
                or (not versioned and len(facts) < 3)
            ):
                return None
            if not versioned:
                visit = facts[-3]
                entered_shop = (
                    visit.get("kind") == "node_enter" and visit.get("nodeType") == "SHOP"
                    and (visit.get("zoneIndex"), visit.get("nodeId")) == (cursor["zone"], node["index"])
                )
                # The first starting merchant records its entry via floor_enter.
                entered_at_start = (
                    cursor["zone"] == self.get_zone_idx(0) and node["index"] == "0"
                    and cursor["position"].copy() == {"x": 0, "y": 0}
                    and visit.get("kind") == "floor_enter" and type(visit.get("floor")) is int and visit["floor"] == 1
                )
                if not (entered_shop or entered_at_start):
                    return None
            matches = [relic for _, relic in current["inventory"]["relic"] if relic["id"] == item_id]
            held = len(matches) == 1 and matches[0]["count"] == 1
        elif tool:
            trap = current["inventory"]["trap"]
            held = trap is not None and "id" in trap and trap["id"] == item_id
        else:
            held = any(relic["id"] == item_id for _, relic in current["inventory"]["relic"])
        if not held:
            return None

        self.replay_delta = {"rlv2": {"current": current.copy()}}
        return super().movement_response()

    def rlv2_shopAction(self):
        if self.has_blackflow_route():
            current = self.player_data["rlv2"]["current"]
            pending = opening_roguelike_pending(current, "SHOP")
            if pending is not None and self.get_current_node()["type"] == BLACKFLOW_SCRAP_SHOP:
                return self.blackflow_scrap_shop_action(current, pending)
            if pending is not None and self.request_json["leave"]:
                if (shop := self.blackflow_weather_shop(current)) is not None:
                    shops, key, _ = shop
                    if key in shops:
                        shops[key]["stock"] = shop_content(pending)["goods"].copy()
                elif (context := self.warehouse_shop_context(current)) is not None:
                    warehouse, _ = context
                    warehouse["stock"] = shop_content(pending)["goods"].copy()
        return super().rlv2_shopAction()

    def replay_floor_arrival(self, current):
        super().replay_floor_arrival(current)
        self.delete_lapsed_weather_area(current)
        self.replay_blackflow_scrap(self.replay_delta["rlv2"]["current"])

    def delete_lapsed_weather_area(self, current):
        """Send the keys of the lapsed floor's weather area as deleted, since an empty area only merges."""
        if "weather" not in current["module"]:
            return
        lapsed = self.player_data.extra_save.save_obj[RUN_PROGRESS][BLACKFLOW_WEATHER]["floors"].get(
            str(current["player"]["trace"][-1]["zone"]),
        )
        if lapsed and lapsed["state"] == "lapsed":
            self.delete_blackflow_weather_area(current, lapsed["area"])

    def delete_blackflow_weather_area(self, current, previous_area):
        area = current["module"]["weather"]["effectArea"].copy()
        stale = [node_id for node_id in previous_area if node_id not in area]
        if stale:
            if self.vehicle_replay_deleted is None:
                self.vehicle_replay_deleted = {"rlv2": {"current": {"module": {}}}}
            self.vehicle_replay_deleted["rlv2"]["current"]["module"]["weather"] = {"effectArea": stale}

    def refresh_site(self, current):
        if (employ := self.employ_refresh_site(current)) is not None:
            return employ
        run = self.player_data.extra_save.save_obj.get(RUN_PROGRESS, {})
        cursor = current["player"]["cursor"]
        if (
            not has_opening_blackflow_life_game_node(run, BLACKFLOW_SPINE) or cursor["position"] is None
            or current["player"]["state"] != "PENDING" or opening_roguelike_pending(current, "SHOP") is None
            or self.node_type_name(self.get_current_node()) != "SHOP"
        ):
            return None
        prop = current["player"]["property"]

        def pay(cost):
            prop["gold"] -= cost

        return {
            "key": f"{cursor['zone']}:{self.get_current_node()['index']}", "state_key": BLACKFLOW_REFRESH,
            "rule": {
                **BLACKFLOW_REFRESH_RULE, "surcharge": blackflow_merchant_surcharge(current["game"]["modeGrade"]),
                "discount": 0,
            },
            "regenerate": self.regenerate_blackflow_shelf, "bought": self.shop_bought_items(current),
            "funds": lambda: prop["gold"], "pay": pay,
        }

    def regenerate_blackflow_shelf(self):
        """A fresh shelf that ignores the stock saved for this node but keeps its weather slot removal."""
        current = self.player_data["rlv2"]["current"]
        goods = Rlv2BasicManager.get_good_lst(self)
        if (shop := self.blackflow_weather_shop(current)) is not None:
            shops, key, effect = shop
            removed = shops[key]["removedSlots"] if key in shops else (effect["removedSlots"] if effect else 0)
            if removed and key not in shops:
                shops[key] = {"removedSlots": removed}
            return self.reduced_weather_goods(goods, removed) if removed else goods
        if self.warehouse_shop_context(current) is not None:
            return self.reduced_weather_goods(goods, 1)
        return goods

    def move_to_shop(self):
        super().move_to_shop()
        scrap = current_blackflow_scrap(self.player_data)
        if scrap is None:
            return
        current = self.player_data["rlv2"]["current"]
        band = blackflow_selected_band(current)
        self.restore_trade_scrap_capacity(scrap, band)
        if band in BLACKFLOW_TRADE_GIFT_BANDS:
            add_blackflow_scrap(scrap, blackflow_scrap_progress(self.player_data), BLACKFLOW_MOSS_BALL)
        self.refresh_trade_recycle_goods(current, scrap)

    def restore_trade_scrap_capacity(self, scrap, band):
        if band not in BLACKFLOW_TRADE_CAPACITY:
            return False
        run = self.player_data.extra_save.save_obj.get(RUN_PROGRESS, {})
        grade = 0
        if run.get(BLACKFLOW_RULES, {}).get("layoutVersion") == 2:
            grade = self.player_data["rlv2"]["current"]["game"]["modeGrade"]
        expected = blackflow_scrap_capacity(band, grade=grade)
        if scrap["limit"] >= expected:
            return False
        scrap["limit"] = expected
        return True

    def refresh_saved_trade_shop(self):
        scrap = current_blackflow_scrap(self.player_data)
        if scrap is None:
            return False
        current = self.player_data["rlv2"]["current"]
        band = blackflow_selected_band(current)
        player = current["player"]
        if player["state"] != "PENDING":
            return False
        pending = player["pending"].copy()
        if not any(is_shop_event(event) for event in pending):
            return False
        capacity_changed = self.restore_trade_scrap_capacity(scrap, band)
        refreshed = self.refresh_trade_recycle_goods(current, scrap)
        return capacity_changed or (refreshed is not None and refreshed != pending)

    def buy_opening_goods(self):
        super().buy_opening_goods()
        scrap = current_blackflow_scrap(self.player_data)
        if scrap is not None:
            self.refresh_trade_recycle_goods(self.player_data["rlv2"]["current"], scrap)

    def blackflow_sale_enabled(self, current, *, head=True):
        """Whether the open merchant shelf under the cursor takes scrap for sale."""
        game, player = current["game"], current["player"]
        cursor = player["cursor"]
        run = self.player_data.extra_save.save_obj[RUN_PROGRESS]
        if (
            not self.has_blackflow_route() or game["mode"] != "NORMAL" or game["predefined"] is not None
            or not has_opening_blackflow_life_game_node(run, BLACKFLOW_FOREHEAD)
            or cursor["position"] is None or player["state"] != "PENDING"
            or (head and opening_roguelike_pending(current, "SHOP") is None)
        ):
            return False
        node = self.get_current_node()
        if node["type"] == BLACKFLOW_SCRAP_SHOP:
            return True
        if self.node_type_name(node) != "SHOP":
            return False
        if blackflow_selected_band(current) in BLACKFLOW_TRADE_CAPACITY:
            return True
        return not (
            "zone_end" in node or cursor["position"].copy() != {"x": 2, "y": 0}
            or (
                cursor["zone"] != self.get_zone_idx(0)
                and not self.blackflow_weather_sale_allowed(current, self.blackflow_shop_effect(current))
            )
        )

    def refresh_trade_recycle_goods(self, current, scrap):
        player = current["player"]
        pending = player["pending"].copy()
        shop = next((shop_content(event) for event in pending if is_shop_event(event)), None)
        if shop is None or not self.blackflow_sale_enabled(current, head=False):
            return
        effect = self.blackflow_shop_effect(current)
        percent = effect["salePercent"] if effect else 100
        goods = []
        expanded = self.blackflow_relic_grade(current) is not None
        for inst_id, item in scrap["inventory"]:
            price = blackflow_scrap_sale_price(item, expanded=expanded)
            if price is not None:
                adjusted = price * percent // 100
                goods.append({
                    "index": inst_id, "itemId": item["id"], "count": 1, "priceId": "rogue_6_gold",
                    "priceCount": adjusted, "origCost": price, "displayPriceChg": adjusted != price,
                })
        node_id = self.get_current_node()["index"]
        sold = sum(
            len(receipt["instIds"]) for receipt in blackflow_scrap_progress(self.player_data).get("saleReceipts", ())
            if receipt["zone"] == current["player"]["cursor"]["zone"] and receipt["nodeId"] == node_id
        )
        if shop.get("recycleGoods") != goods or shop.get("recycleCount") != sold:
            shop["recycleGoods"] = goods
            shop["recycleCount"] = sold
            player["pending"] = pending
        return pending

    def sell_opening_scrap(self, recycle):
        scrap = current_blackflow_scrap(self.player_data)
        if (
            scrap is None or not self.has_blackflow_route()
            or self.request_json.get("buy") or self.request_json.get("leave")
        ):
            return None

        current = self.player_data["rlv2"]["current"]
        player = current["player"]
        cursor = player["cursor"]
        if not self.blackflow_sale_enabled(current):
            return None
        node = self.get_current_node()
        trade = blackflow_selected_band(current) in BLACKFLOW_TRADE_CAPACITY
        effect = self.blackflow_shop_effect(current)

        progress = blackflow_scrap_progress(self.player_data)
        receipt = {"zone": cursor["zone"], "nodeId": node["index"], "instIds": recycle}
        prop = player["property"]
        prior = next(
            (row for row in progress.get("saleReceipts", ()) if all(row.get(k) == v for k, v in receipt.items())),
            None,
        )
        if prior is not None:
            active = scrap["activeVehicle"].copy()
            deleted = {"inventory": [*recycle, *prior.get("consumed", ())]}
            if "instId" not in active:
                deleted["activeVehicle"] = ["instId"]
            modified = {
                "player": {"property": prop.copy()}, "inventory": current["inventory"].copy(),
                "module": {"scrap": {"activeVehicle": active, "inventory": scrap["inventory"].copy()}},
            }
            modified["player"]["pending"] = player["pending"].copy()
            return JSONResponse({"playerDataDelta": {
                "modified": {"rlv2": {"current": modified}},
                "deleted": {"rlv2": {"current": {"module": {"scrap": deleted}}}},
            }})

        quote = quote_blackflow_scrap_sale(scrap, recycle, expanded=self.blackflow_relic_grade(current) is not None)
        if quote is None:
            return None
        if effect is not None:
            quote = warehouse_sale_quote(quote, effect["salePercent"])
        run = self.player_data.extra_save.save_obj[RUN_PROGRESS]
        effects = passive_sale(scrap, layout_version=run[BLACKFLOW_RULES].get("layoutVersion"), quote=quote)
        bonus = (
            blackflow_trade_bonus(progress.get("saleReceipts", ()), cursor["zone"], node["index"], len(quote["items"]))
            if trade else 0
        )
        prop["gold"] += quote["gold"] + bonus
        inventory = scrap["inventory"]
        for item in quote["items"]:
            del inventory[item["instId"]]
            self.record_node_fact("scrap_sale", itemType="SCRAP", count=1, **item)
        if quote["clearsActiveVehicle"]:
            walk_blackflow_vehicle(scrap["activeVehicle"])
        self.apply_blackflow_passives(current, run, effects)
        if node["type"] != BLACKFLOW_SCRAP_SHOP and quote.get("refreshCount"):
            self.refresh_from_sale(current, run, quote["refreshCount"])
        if effects["consume"]:
            receipt["consumed"] = effects["consume"]
        progress.setdefault("saleReceipts", []).append({**receipt, "instIds": recycle.copy()})
        self.refresh_trade_recycle_goods(current, scrap)
        return self.response

    def refresh_from_sale(self, current, run, count):
        site = self.refresh_site(current)
        if site is None:
            return
        done = self.refresh_state(site)["done"]
        used = min(count, max(0, site["rule"]["limit"] - done))
        if not used:
            return
        pending = current["player"]["pending"].copy()
        shop = shop_content(pending[0])
        shop["goods"] = shop_refresh_goods(site["bought"], site["regenerate"]())
        shop.update(shop_refresh_fields(done + used, **site["rule"]))
        current["player"]["pending"] = pending
        nodes = run.setdefault(site["state_key"], {"version": 1, "nodes": {}})["nodes"]
        nodes[site["key"]] = {"done": done + used}
        self.record_node_fact("shop_refresh", cost=0, count=done + used)

    def blackflow_walk_battle_route(self, current, nodes, origin_id):
        stage_id = self.request_json.get("stageId")
        if not isinstance(stage_id, str) or not stage_id or origin_id not in nodes:
            return []
        origin = nodes[origin_id]
        progress = self.player_data.extra_save.save_obj.get(RUN_PROGRESS, {})
        if (
            opening_roguelike_pending(current, "BATTLE") is not None
            or (progress.get("awaiting_battle") and self.blackflow_nonempty_resident(origin))
        ) and self.node_stage(origin) == stage_id:
            return [origin_id]
        if current["player"]["state"] != "WAIT_MOVE":
            return []
        adjacent = origin["next"].copy()
        matches = [
            key for key, node in nodes
            if self.node_stage(node) == stage_id and node["pos"].copy() in adjacent
        ]
        return matches if len(matches) == 1 else []

    def convert_gridZone_req(self, *, battle=False):
        self.resident_movement_request = True
        scrap = current_blackflow_scrap(self.player_data) if self.has_blackflow_route() else None
        if scrap is None:
            return super().convert_gridZone_req(battle=battle)

        current = self.player_data["rlv2"]["current"]
        cursor = current["player"]["cursor"]
        source = cursor["position"]
        route = [str(node_id) for node_id in self.request_json.get("route") or ()]
        if source is None:
            return super().convert_gridZone_req(battle=battle)
        origin_id = self.get_node_idx(source["x"], source["y"])
        progress = blackflow_scrap_progress(self.player_data)
        active = scrap["activeVehicle"]
        inst_id = active["instId"] if "instId" in active else None
        inventory = scrap["inventory"]
        last = progress.get("lastLanding")
        if not route and not battle and active["isWalk"] and last and last.get("implicit"):
            if self.replay_vehicle_landing(current, scrap, last, [last["destinationId"]], False):
                return False
        if route and self.replay_vehicle_landing(current, scrap, last, route, battle):
            return False
        if not battle and self.replay_blackflow_treasure_move(current, route):
            return False
        nodes = current["map"]["zones"][str(cursor["zone"])]["nodes"]
        if battle and self.request_json.get("route", ()) is None and active["isWalk"]:
            # The native direct-battle flow can omit the path for an adjacent selected stage.
            route = self.blackflow_walk_battle_route(current, nodes, origin_id)
            if route:
                self.request_json["route"] = route
        implicit = not route
        if implicit:
            if battle or active["isWalk"] or inst_id not in inventory or inventory[inst_id]["id"] != "rogue_6_scrap_M_07":
                return self.movement_error()
            # No destination supplied: pick once from reachable event and empty cells for this part.
            options = sorted(
                key for key, node in nodes
                if key != origin_id and self.node_stage(node) is None and self.node_type_name(node) != "UNKNOWN"
                and not self.blackflow_node_completed(node)
            )
            if not options:
                return self.movement_error()
            route = [Random(f"{self.procedural_seed()}:{cursor['zone']}:{inst_id}:teleport").choice(options)]
        destination_id = route[-1]
        if (
            destination_id == origin_id or active["isWalk"] or inst_id not in inventory
            or inventory[inst_id]["id"] not in BLACKFLOW_SUPPORTED_SCRAPS
        ):
            return super().convert_gridZone_req(battle=battle)

        # An equipped vehicle goes directly to its destination, without walking intermediate nodes.
        if (
            route not in ([destination_id], [origin_id, destination_id])
            or origin_id not in nodes or destination_id not in nodes
        ):
            return self.movement_error()
        destination = nodes[destination_id]
        stage_id = self.node_stage(destination)
        if battle and (stage_id is None or self.request_json.get("stageId") not in (None, "", stage_id)):
            return self.movement_error()
        item_id = inventory[inst_id]["id"]
        if item_id == "rogue_6_scrap_M_07" and not implicit:
            return self.movement_error()
        if item_id == "rogue_6_scrap_M_16" and self.blackflow_node_completed(destination):
            return self.movement_error()
        target_type = self.blackflow_vehicle_target_type(destination)
        if item_id == "rogue_6_scrap_M_13" and "zone_end" in destination:
            target_type = "EVACUATE"
        landing = blackflow_vehicle_landing(
            scrap,
            origin_id=origin_id, origin_pos=nodes[origin_id]["pos"],
            destination_id=destination_id, destination_pos=destination["pos"],
            target_type=target_type,
        )
        if landing is None:
            return self.movement_error()
        self.request_json["to"] = destination["pos"].copy()
        if battle:
            self.request_json["stageId"] = stage_id
        self.grid_path = [destination_id]
        self.vehicle_landing = {
            **landing, "itemId": item_id, "originId": origin_id, "directBattle": battle, "implicit": implicit,
        }
        return True

    def replay_vehicle_landing(self, current, scrap, receipt, route, battle):
        if receipt is None:
            return False
        player = current["player"]
        cursor = player["cursor"]
        position = cursor["position"].copy()
        destination_id = self.get_node_idx(position["x"], position["y"])
        if (
            receipt["zone"] != cursor["zone"] or receipt["traceLength"] != len(player["trace"])
            or receipt["destinationId"] != destination_id
            or route not in ([destination_id], [receipt["originId"], destination_id])
        ):
            return False
        if battle:
            pending = opening_roguelike_pending(current, "BATTLE")
            stage_id = self.node_stage(self.get_current_node())
            if (
                player["state"] != "PENDING" or pending is None or pending["content"]["battle"]["state"] != 1
                or (len(route) == 2 and not receipt["directBattle"])
                or stage_id is None or self.request_json.get("stageId") not in (None, "", stage_id)
            ):
                return False
            self.response["battleId"] = BATTLE_ID
        elif (
            player["state"] not in ("WAIT_MOVE", "PENDING")
            or opening_roguelike_pending(current, "GAME_SETTLE") is not None
        ):
            return False

        self.replay_player_pending(player, position)
        zone = current["map"]["zones"][str(cursor["zone"])]["id"]
        grid = current["module"]["gridZone"]
        active = scrap["activeVehicle"].copy()
        self.replay_delta["rlv2"]["current"]["module"] = {
            "gridZone": {
                "stepRemain": grid["stepRemain"], "needConfirmStepZero": grid["needConfirmStepZero"],
                "zones": {zone: {"nodes": {destination_id: grid["zones"][zone]["nodes"][destination_id].copy()}}},
            },
            "scrap": {"activeVehicle": active},
        }
        deleted = {}
        slot = receipt["instId"]
        if slot in scrap["inventory"]:
            self.replay_delta["rlv2"]["current"]["module"]["scrap"]["inventory"] = {
                slot: scrap["inventory"][slot].copy(),
            }
        else:
            deleted["inventory"] = [slot]
        if receipt.get("itemId"):
            self.replay_entry_grants(current)
            for key in receipt.get("consumed", ()):
                if key not in scrap["inventory"]:
                    deleted.setdefault("inventory", []).append(key)
        if "instId" not in active:
            deleted["activeVehicle"] = ["instId"]
        if deleted:
            self.vehicle_replay_deleted = {"rlv2": {"current": {"module": {"scrap": deleted}}}}
        if receipt.get("itemId") == "rogue_6_scrap_M_16":
            zone_key = str(cursor["zone"])
            self.replay_delta["rlv2"]["current"]["map"] = {"zones": {
                zone_key: {"nodes": {destination_id: self.get_current_node().copy()}},
            }}
            fields = ["realContent"]
            if "attach" not in self.get_current_node():
                fields.append("attach")
            self.vehicle_replay_deleted["rlv2"]["current"]["map"] = {"zones": {
                zone_key: {"nodes": {destination_id: fields}},
            }}
        self.replay_blackflow_treasure_projection(current, destination_id)
        return True

    async def save_restored_trade_shop_on_replay(self):
        if self.replay_delta and self.refresh_saved_trade_shop():
            # The replay response bypasses the decorator's save.
            self.player_data.build_delta_response()
            await self.player_data.save()
            current = self.player_data["rlv2"]["current"]
            self.replay_delta["rlv2"]["current"]["player"]["pending"] = current["player"]["pending"].copy()

    def replay_blackflow_visibility(self, current):
        zone_key = str(current["player"]["cursor"]["zone"])
        visibility = {
            node_id: node["visibility"]
            for node_id, node in current["map"]["zones"][zone_key]["nodes"] if "visibility" in node
        }
        if not visibility:
            return
        delta = self.replay_delta["rlv2"]["current"]
        zones = delta.setdefault("map", {"zones": {}})["zones"]
        nodes = zones.setdefault(zone_key, {"nodes": {}})["nodes"]
        for node_id, value in visibility.items():
            nodes.setdefault(node_id, {})["visibility"] = value

    def movement_response(self, *, deleted=None):
        if self.replay_delta:
            replay = self.replay_delta["rlv2"]["current"]
            if any(is_shop_event(event) for event in replay["player"].get("pending", ())):
                current = self.player_data["rlv2"]["current"]
                if blackflow_selected_band(current) in BLACKFLOW_TRADE_CAPACITY:
                    scrap = current_blackflow_scrap(self.player_data)
                    if scrap is not None:
                        replay.setdefault("module", {}).setdefault("scrap", {}).update(
                            inventory={key: item.copy() for key, item in scrap["inventory"]}, limit=scrap["limit"],
                        )
        if self.replay_delta and BLACKFLOW_FOG in self.player_data.extra_save.save_obj.get(RUN_PROGRESS, {}):
            self.replay_blackflow_visibility(self.player_data["rlv2"]["current"])
        if self.replay_delta and self.response.get("battleId") == BATTLE_ID:
            current = self.player_data["rlv2"]["current"]
            delta = self.replay_delta["rlv2"]["current"]
            if "module" not in delta:
                route = [str(key) for key in self.request_json.get("route") or ()]
                self.replay_blackflow_treasure_move(current, route, battle=True)
            self.replay_blackflow_treasure_projection(current, self.get_current_node()["index"])
        deleted = self.vehicle_replay_deleted or deleted or {}
        if self.resident_movement_request and self.replay_delta is not None and not self.response.get("result"):
            self.replay_blackflow_resident_movement(deleted)
        return super().movement_response(deleted=deleted)

    def blackflow_step_cost(self, position):
        current = self.player_data["rlv2"]["current"]
        cursor = current["player"]["cursor"]["position"]
        if cursor is None or cursor.copy() == position:
            return 0
        if self.vehicle_landing is not None:
            return self.vehicle_landing["step"]
        # A cleared midpoint boss cannot trigger another pursuit. Its exit must remain reachable.
        if current["module"]["gridZone"]["stepRemain"] == 0 and len(self.grid_path) == 1:
            index = current["player"]["cursor"]["zone"]
            zone = current["map"]["zones"][str(index)]
            node = self.get_current_node()
            if (
                zone["id"] == "zone_3" and self.node_type_name(node) == "BATTLE_BOSS"
                and self.blackflow_node_completed(node) and "zone_end" in zone["nodes"][self.grid_path[0]]
            ):
                return 0
        return len(self.grid_path) or 1

    def blackflow_battle_squad_available(self):
        expedition = self.current_blackflow_expedition()
        if not expedition or expedition["phase"] != "away":
            return True
        squad = self.request_json.get("squad", [])
        slots = squad.get("slots") if isinstance(squad, dict) else squad
        return isinstance(slots, list) and all(
            slot is None or (isinstance(slot, dict) and str(slot.get("charInstId")) != expedition["charInstId"])
            for slot in slots
        )

    def can_move(self, position, stage_id=None):
        if not super().can_move(position, stage_id):
            return False
        if self.has_blackflow_route():
            current = self.player_data["rlv2"]["current"]
            if stage_id is not None and not self.blackflow_battle_squad_available():
                return self.movement_error()
            grid = current["module"]["gridZone"]
            if self.blackflow_step_cost(position) > grid["stepRemain"]:
                return self.movement_error()
        return True

    def move_cursor(self, position):
        cost = self.blackflow_step_cost(position) if self.has_blackflow_route() else 0
        origin = None
        if self.vehicle_landing is not None:
            origin = self.player_data["rlv2"]["current"]["player"]["cursor"]["position"].copy()
        moved = super().move_cursor(position)
        current = self.player_data["rlv2"]["current"]
        if moved and (cost or self.vehicle_landing is not None):
            grid = current["module"]["gridZone"]
            grid["stepRemain"] -= cost
            if self.vehicle_landing is not None:
                self.spend_vehicle_landing(current)
            if grid["stepRemain"] == 0:
                grid["needConfirmStepZero"] = true
        if moved:
            progress = self.player_data.extra_save.save_obj.get(RUN_PROGRESS, {})
            path = self.grid_path if self.vehicle_landing is None and self.grid_path else [self.get_current_node()["index"]]
            distance = len(path) if origin is None else sum(abs(position[axis] - origin[axis]) for axis in ("x", "y"))
            apply_blackflow_goods(current, progress, "move", distance=distance)
            node = self.get_current_node()
            target = self.node_type_name(node)
            if target in ("SHOP", "SCRAP_SHOP"):
                apply_blackflow_goods(current, progress, "shop")
            elif (
                target not in ("BATTLE_NORMAL", "BATTLE_ELITE", "BATTLE_BOSS", "BATTLE_SAVAGE", "UNKNOWN")
                and not self.node_requires_battle(node)
            ):
                apply_blackflow_goods(current, progress, "nonbattle")
            apply_blackflow_weather_step(current, progress.get(BLACKFLOW_WEATHER), path)
            self.reveal_blackflow_vision(current, landing=self.vehicle_landing is not None)
            self.grant_blackflow_treasure(current, progress, node["index"])
            if node["type"] == BLACKFLOW_LIGHT and self.blackflow_nonempty_resident(node):
                self.visit_blackflow_light(current, progress)
            self.advance_blackflow_residents(current, progress, path)
        return moved

    def grant_blackflow_treasure(self, current, progress, node_id):
        if not blackflow_treasure_enabled(current, progress):
            return
        zone = str(current["player"]["cursor"]["zone"])
        treasure = progress.get(BLACKFLOW_TREASURE, {}).get(zone)
        if treasure is None or treasure["nodeId"] != node_id or "instanceId" in treasure:
            return
        scrap = current_blackflow_scrap(self.player_data)
        if scrap is None:
            return
        instance = add_blackflow_scrap(scrap, blackflow_scrap_progress(self.player_data), treasure["itemId"])
        if instance is not None:
            treasure["instanceId"] = instance
            treasure["traceLength"] = len(current["player"]["trace"])
            treasure["route"] = [str(key) for key in self.request_json.get("route") or ()]
            treasure["battle"] = bool(self.request_json.get("stageId"))
            node = self.get_current_node()
            if "attach" in node:
                node["attach"] = [mark for _, mark in node["attach"] if mark != BLACKFLOW_TREASURE_MARK]

    def replay_blackflow_treasure_move(self, current, route, *, battle=False):
        if not route:
            return False
        progress = self.player_data.extra_save.save_obj[RUN_PROGRESS]
        if not blackflow_treasure_enabled(current, progress):
            return False
        player = current["player"]
        cursor = player["cursor"]
        treasure = progress.get(BLACKFLOW_TREASURE, {}).get(str(cursor["zone"]), {})
        if (
            treasure.get("route") != route or treasure.get("traceLength") != len(player["trace"])
            or treasure["battle"] != battle or cursor["position"] is None or self.get_current_node()["index"] != treasure["nodeId"]
            or player["state"] not in ("WAIT_MOVE", "PENDING")
            or opening_roguelike_pending(current, "GAME_SETTLE") is not None
        ):
            return False
        if self.replay_delta is None:
            self.replay_player_pending(player, cursor["position"].copy())
        self.replay_entry_grants(current)
        self.replay_blackflow_treasure_projection(current, treasure["nodeId"])
        return True

    def replay_blackflow_treasure_projection(self, current, node_id):
        progress = self.player_data.extra_save.save_obj[RUN_PROGRESS]
        if not blackflow_treasure_enabled(current, progress):
            return
        zone = str(current["player"]["cursor"]["zone"])
        treasure = progress.get(BLACKFLOW_TREASURE, {}).get(zone, {})
        node = self.get_current_node()
        if treasure.get("nodeId") == node_id and "instanceId" in treasure and "attach" in node:
            delta = self.replay_delta["rlv2"]["current"]
            nodes = delta.setdefault("map", {}).setdefault("zones", {}).setdefault(zone, {}).setdefault("nodes", {})
            nodes.setdefault(node_id, {})["attach"] = node["attach"].copy()

    def spend_vehicle_landing(self, current):
        landing = self.vehicle_landing
        scrap = current_blackflow_scrap(self.player_data)
        run = self.player_data.extra_save.save_obj[RUN_PROGRESS]
        effects = passive_landing(
            scrap, layout_version=run[BLACKFLOW_RULES].get("layoutVersion"), landing=landing,
            target_type=self.blackflow_vehicle_target_type(self.get_current_node()),
        )
        if blackflow_vehicle_spend(scrap, landing) is None:
            raise RuntimeError("Accepted Blackflow landing lost its vehicle")
        player = current["player"]
        item_id = landing["itemId"]
        if item_id == "rogue_6_scrap_M_09":
            apply_run_resource(player["property"], "POPULATION", 2)
        elif item_id == "rogue_6_scrap_M_10":
            apply_run_resource(player["property"], "GOLD", 4)
        elif item_id == "rogue_6_scrap_M_12":
            grid = current["module"]["gridZone"]
            grid["stepRemain"] += 3
            grid["needConfirmStepZero"] = false
        elif item_id == "rogue_6_scrap_M_16":
            node = self.get_current_node()
            node["type"] = self.get_node_type_int(self.theme_id, self.NodeType.SHOP)
            if "realContent" in node:
                del node["realContent"]
            if "attach" in node:
                marks = node["attach"].copy()
                if BLACKFLOW_TREASURE_MARK in marks and blackflow_treasure_enabled(current, run):
                    node["attach"] = [BLACKFLOW_TREASURE_MARK]
                else:
                    del node["attach"]
        destination_id = self.get_current_node()["index"]
        zone = player["cursor"]["zone"]
        progress = blackflow_scrap_progress(self.player_data)
        progress["lastLanding"] = {
            **landing, "destinationId": destination_id, "zone": zone, "traceLength": len(player["trace"]),
            "consumed": effects["consume"],
        }
        self.apply_blackflow_passives(current, run, effects)
        if effects["buffs"] or effects["battleRelics"]:
            progress["battleEffect"] = {"zone": zone, "nodeId": destination_id, "effects": effects}
        self.record_node_fact(
            "scrap_move", originId=landing["originId"], destinationId=destination_id,
            instId=landing["instId"], step=landing["step"], zone=zone, itemId=item_id,
        )

    def apply_blackflow_passives(self, current, run, effects):
        scrap = current["module"]["scrap"]
        for slot in effects["consume"]:
            del scrap["inventory"][slot]
        prop = current["player"]["property"]
        if effects["shield"]:
            prop["shield"] += effects["shield"]
        if effects["revealAll"]:
            zone = str(current["player"]["cursor"]["zone"])
            revealed = 0
            for _, node in current["map"]["zones"][zone]["nodes"]:
                if "visibility" in node and node["visibility"]:
                    node["visibility"] = 0
                    revealed += 1
            if revealed:
                apply_blackflow_goods(current, run, "reveal", count=revealed)
        for _ in range(effects["vehicles"]):
            progress = run[BLACKFLOW_SCRAP]
            seed = f"{run['map_seed']}:{progress['nextNumber']}:passive"
            add_blackflow_scrap(scrap, progress, pioneer_scrap_draw("pool_scrap_3", seed))
        self.grant_blackflow_relics(current, run, effects["rareRelics"], rare=True)
        self.grant_blackflow_relics(current, run, effects["relics"])

    def grant_blackflow_relics(self, current, run, count, *, rare=False, report_id=None):
        if not count:
            return
        candidates = [
            item_id for item_id, rarity in self.blackflow_relic_candidates(current)
            if not rare or rarity in ("RARE", "SUPER_RARE")
        ]
        rng = Random(f"{run['map_seed']}:passive:{len(run.get('facts', ()))}")
        report_fact = {"reportId": report_id} if report_id is not None else {}
        for item_id in rng.sample(candidates, min(count, len(candidates))):
            self.add_run_relic(item_id)
            record_opening_roguelike_fact(
                self.player_data, "item_gain", itemId=item_id, count=1, source="scrap", **report_fact,
            )

    def blackflow_battle_passives(self, current):
        progress = blackflow_scrap_progress(self.player_data)
        effect = progress.get("battleEffect") if progress else None
        if (
            effect and effect["zone"] == current["player"]["cursor"]["zone"]
            and effect["nodeId"] == self.get_current_node()["index"]
        ):
            return effect["effects"]

    def blackflow_hunt_state(self):
        if self.has_blackflow_route():
            state = self.player_data.extra_save.save_obj[RUN_PROGRESS].get(BLACKFLOW_HUNT)
            if state is not None and state["version"] in (1, 2):
                return state

    def blackflow_hunt_location(self, current):
        cursor = current["player"]["cursor"]
        position = cursor["position"]
        if position is None:
            return None
        zone_index = cursor["zone"]
        zones = current["map"]["zones"]
        if str(zone_index) not in zones:
            return None
        zone = zones[str(zone_index)]
        node_id = self.get_node_idx(position["x"], position["y"])
        if node_id in zone["nodes"]:
            return {
                "floor": self.logical_floor(zone_index), "zoneIndex": zone_index,
                "zoneId": zone["id"], "originNodeId": node_id,
            }

    def queue_blackflow_hunt(self, current, *, empty_step=False):
        state = self.blackflow_hunt_state()
        if state is None:
            return
        player = current["player"]
        progress = self.player_data.extra_save.save_obj[RUN_PROGRESS]
        if player["state"] != "WAIT_MOVE" or len(player["pending"]) or progress.get("awaiting_battle"):
            return
        location = self.blackflow_hunt_location(current)
        if location is None or not len(player["trace"]):
            return
        zone = current["map"]["zones"][str(location["zoneIndex"])]
        nodes = zone["nodes"]
        exit_id = self.get_node_idx(4, 0)
        last = player["trace"][-1]
        cursor = player["cursor"]
        if last["zone"] != cursor["zone"] or last["position"].copy() != cursor["position"].copy():
            return
        if state["version"] == 1 and (
            "zone_end" in nodes[location["originNodeId"]] or exit_id not in nodes
            or "zone_end" not in nodes[exit_id] or self.node_type_name(nodes[exit_id]) != "SHOP"
        ):
            return
        grid = current["module"]["gridZone"]
        if grid["stepRemain"] and not empty_step:
            return
        hunt = blackflow_hunt_offer(
            state.get("encounter"), location=location, grid=grid, eligible=True, idle=True,
            version=state["version"], zone=zone.copy(), stages=opening_roguelike_theme(self.theme_id)["stages"],
            seed=progress.get("map_seed"), empty_step=empty_step,
        )
        if hunt is not None:
            grid["stepRemain"] = 0
            state["encounter"] = hunt
            player["state"] = "PENDING"
            player["pending"] = [{"index": "e_4", "type": "BATTLE", "content": {
                "battle": {"state": 0, "stageId": hunt["stageId"]},
            }}]
            return True

    def replay_blackflow_hunt(self, current):
        player = current["player"]
        position = player["cursor"]["position"]
        self.replay_player_pending(player, position.copy() if position is not None else None)
        replay_player = self.replay_delta["rlv2"]["current"]["player"]
        replay_player["property"] = copy_mission_state(player["property"])
        if opening_roguelike_pending(current, "GAME_SETTLE") is not None and "innerMission" in player:
            replay_player["innerMission"] = copy_mission_state(player["innerMission"])
        grid = current["module"]["gridZone"]
        self.replay_delta["rlv2"]["current"]["module"] = {"gridZone": {
            "stepRemain": grid["stepRemain"], "needConfirmStepZero": grid["needConfirmStepZero"],
        }}
        tickets = current["inventory"]["recruit"]
        opened = [
            event["content"]["recruit"]["ticket"] for event in player["pending"].copy() if event["type"] == "RECRUIT"
        ]
        if opened:
            self.replay_delta["rlv2"]["current"]["inventory"] = {"recruit": {
                slot: copy_mission_state(tickets[slot]) for slot in opened
            }}

    def rlv2_gridZone_readStepZero(self):
        if not self.has_blackflow_route():
            return
        current = self.player_data["rlv2"]["current"]
        grid = current["module"]["gridZone"]
        if grid["needConfirmStepZero"]:
            grid["needConfirmStepZero"] = false
            self.queue_blackflow_hunt(current)
        else:
            state = self.blackflow_hunt_state()
            hunt = state.get("encounter") if state is not None else None
            if hunt and hunt["phase"] in ("offered", "active", "reward_pending"):
                self.replay_blackflow_hunt(current)

    def rlv2_gridZone_emptyStep(self):
        state = self.blackflow_hunt_state()
        hunt = state.get("encounter") if state is not None else None
        if hunt and hunt["phase"] in ("offered", "active", "reward_pending"):
            self.replay_blackflow_hunt(self.player_data["rlv2"]["current"])
        elif not self.queue_blackflow_hunt(self.player_data["rlv2"]["current"], empty_step=True):
            self.response.update(result=1, error="Unavailable Blackflow pursuit")

    def rlv2_gridZone_moveAndBattleStart(self):
        state = self.blackflow_hunt_state()
        hunt = state.get("encounter") if state is not None else None
        if not hunt or hunt["phase"] not in ("offered", "active"):
            route_is_null = self.request_json.get("route", ()) is None
            super().rlv2_gridZone_moveAndBattleStart()
            if route_is_null and self.replay_delta is not None:
                current = self.player_data["rlv2"]["current"]
                self.replay_entry_grants(current)
                delta = self.replay_delta["rlv2"]["current"]
                player = current["player"]
                delta["player"]["trace"] = player["trace"].copy()
                zone_id = str(player["cursor"]["zone"])
                nodes = current["map"]["zones"][zone_id]["nodes"]
                delta["map"] = {"zones": {zone_id: {"nodes": {
                    key: {"visibility": node["visibility"]} for key, node in nodes if "visibility" in node
                }}}}
            return

        current = self.player_data["rlv2"]["current"]
        pending = opening_roguelike_pending(current, "BATTLE")
        route = self.request_json.get("route")
        stage = self.request_json.get("stageId")
        location = self.blackflow_hunt_location(current)
        if (
            pending is None or not isinstance(route, list) or [str(node) for node in route] != [hunt["originNodeId"]]
            or stage not in (None, "", hunt["stageId"]) or location is None
            or any(hunt[key] != value for key, value in location.items())
            or not self.blackflow_battle_squad_available()
        ):
            return self.movement_error()
        battle = pending["content"]["battle"]
        if "stageId" not in battle or battle["stageId"] != hunt["stageId"]:
            return self.movement_error()
        if hunt["phase"] == "active" and battle["state"] == 1:
            self.response["battleId"] = BATTLE_ID
            return self.replay_blackflow_hunt(current)
        started = blackflow_hunt_start(hunt, location=location, stage_id=stage)
        if started is None or battle["state"] != 0:
            return self.movement_error()
        self.request_json["stageId"] = started["stageId"]
        self.start_battle_pending(bound_stage_id=started["stageId"])
        state["encounter"] = started

    def replay_blackflow_weather_battle(self):
        if not self.player_data.is_opening:
            return False
        current = self.player_data["rlv2"]["current"]
        game, player = current["game"], current["player"]
        cursor = player["cursor"]
        pending = player["pending"]
        run = self.player_data.extra_save.save_obj.get(RUN_PROGRESS, {})
        weather = run.get(BLACKFLOW_WEATHER, {})
        rules = run.get(BLACKFLOW_RULES, {})
        legacy = weather.get("version") == 1 and not {"layoutVersion", "eventFootVersion"}.intersection(rules)
        if (
            game["mode"] != "NORMAL" or "predefined" not in game or game["predefined"] is not None
            or (not legacy and (rules.get("layoutVersion") != 2 or weather.get("version") != 2))
            or cursor["position"] is None or "weather" not in current["module"]
            or player["state"] != "PENDING" or len(pending) != 1 or pending[0]["type"] != "BATTLE_REWARD"
        ):
            return False
        reward = pending[0]["content"]["battleReward"]
        if reward["state"] != 0 or any(group["done"] is not False for _, group in reward["rewards"]):
            return False
        if not legacy:
            scrap = blackflow_scrap_progress(self.player_data)
            if (
                not scrap or scrap.get("vehiclePool") != 2
                or (parts := current_blackflow_scrap(self.player_data)) is None
            ):
                return False
            next_number = scrap.get("nextNumber")
            if type(next_number) is not int or not 1 <= next_number <= BLACKFLOW_SCRAP_REPLAY_SLOT_LIMIT + 1:
                return False

        zone_index = cursor["zone"]
        state = weather.get("floors", {}).get(str(zone_index))
        if state is None or state.get("state") != "cleared":
            return False
        if legacy and (
            state.get("mainId") != f"{WEATHER_STORAGE}_a" or state.get("subId") != "" or state.get("hidden")
            or not state.get("area") or run.get(BLACKFLOW_FOG) is not None
            or run.get(BLACKFLOW_SCRAP, {}).get("vehiclePool") is not None
        ):
            return False
        clears = weather.get("clears", ())
        facts = run.get("facts", ())
        reports = run.get("acceptedBattleReports", ())
        if not clears or not reports or len(facts) < 3:
            return False
        zone_key = str(zone_index)
        if legacy and (
            "map" not in current or "zones" not in current["map"] or zone_key not in current["map"]["zones"]
        ):
            return False
        zone = current["map"]["zones"][zone_key]
        if legacy:
            position = copy_mission_state(cursor["position"])
            if (
                not isinstance(position, dict) or type(position.get("x")) is not int
                or type(position.get("y")) is not int or "id" not in zone or "nodes" not in zone
            ):
                return False
            node_key = self.get_node_idx(position["x"], position["y"])
            if zone["nodes"] is None or node_key not in zone["nodes"]:
                return False
            node = copy_mission_state(zone["nodes"][node_key])
            if not isinstance(node, dict) or node.get("index") != node_key or "type" not in node:
                return False
        else:
            node = self.get_current_node()
        node_id = node["index"]
        if (
            "stage" not in node or self.node_type_name(node) != "BATTLE_ELITE"
            or (state.get("zoneId"), state.get("zoneIndex"), state.get("eye")) != (zone["id"], zone_index, node_id)
        ):
            return False
        stage_id, report_id = node["stage"], reports[-1]
        main_id, sub_id = state["mainId"], state["subId"]
        if not report_id or clears[-1] != {
            "zoneIndex": zone_index, "eye": node_id, "reportId": report_id, "mainId": main_id, "subId": sub_id,
        }:
            return False

        end = len(facts)
        limit = WEATHER_CLEAR_RELICS.get(blackflow_selected_band(current), 0)
        if legacy and limit:
            return False
        if not legacy:
            while end > 3 and facts[end - 1].get("kind") == "employ_leave":
                end -= 1
        departures = facts[end:]
        if departures and (limit or state.get("hidden") or facts[end - 1].get("kind") != "weather_clear"):
            return False

        # Only the direct weather relic grants can follow a rewarded clear.
        gains = set()
        while end > 3 and facts[end - 1].get("kind") == "item_gain":
            gain = facts[end - 1]
            item_id = gain.get("itemId")
            if (
                gain.get("source") != "weather_clear" or type(gain.get("count")) is not int or gain["count"] != 1
                or not isinstance(item_id, str) or item_id in gains or len(gains) >= limit
            ):
                return False
            gains.add(item_id)
            end -= 1
        entered, finished, cleared = facts[end - 3:end]
        if entered.get("kind") == "scrap_move":
            if legacy or departures:
                return False
            move = entered
            landing = scrap.get("lastLanding")
            trace = player["trace"].copy()
            slot = move.get("instId")
            # M01 itself is spent on landing. The receipt lists other consumed parts separately.
            if (
                end < 4 or not landing or move.get("itemId") != BLACKFLOW_WHEEL
                or landing.get("directBattle") is not True or landing.get("implicit") is not False
                or landing.get("consumed") != []
                or not isinstance(slot, str) or not slot or slot in parts["inventory"]
                or parts["activeVehicle"]["isWalk"] is not True
                or (move.get("zoneIndex"), move.get("nodeId"), move.get("floor"))
                != (zone_index, node_id, self.logical_floor(zone_index))
                or (move.get("zone"), move.get("destinationId")) != (zone_index, node_id)
                or any(landing.get(key) != move.get(key)
                       for key in ("destinationId", "zone", "instId", "itemId", "originId", "step"))
                or len(trace) < 2 or type(landing.get("traceLength")) is not int or landing["traceLength"] != len(trace)
                or trace[-1] != {"zone": zone_index, "position": cursor["position"].copy()}
            ):
                return False
            origin = trace[-2]
            if origin["zone"] != zone_index or move.get("originId") != self.get_node_idx(
                origin["position"]["x"], origin["position"]["y"],
            ):
                return False
            entered = facts[end - 4]
        if (
            entered.get("kind") != "node_enter" or entered.get("nodeType") != "BATTLE_ELITE"
            or finished.get("kind") != "battle_finish" or finished.get("stageId") != stage_id
            or finished.get("won") is not True or finished.get("reportId") != report_id
            or cleared.get("kind") != "weather_clear" or (cleared.get("mainId"), cleared.get("subId")) != (main_id, sub_id)
            or any((fact.get("zoneIndex"), fact.get("nodeId"), fact.get("floor"))
                   != (zone_index, node_id, self.logical_floor(zone_index)) for fact in (entered, finished, cleared))
        ):
            return False
        result = opening_roguelike_battle_result(self.player_data, self.request_json, stage_id)
        if result is None or not result[0] or result[3] != report_id:
            return False
        departed = []
        if departures:
            area = state.get("area")
            vehicle = copy_mission_state(parts["activeVehicle"]) if "activeVehicle" in parts else None
            troop = copy_mission_state(current["troop"]) if "troop" in current else None
            journal = battle_journal(self.request_json)
            if (
                not isinstance(area, list) or node_id not in area or any(not isinstance(key, str) for key in area)
                or not isinstance(vehicle, dict) or vehicle.get("isWalk") is not True
                or not isinstance(troop, dict) or not isinstance(troop.get("chars"), dict)
                or not isinstance(journal, dict)
                or any(fact.get("floor") != self.logical_floor(zone_index) for fact in departures)
            ):
                return False
            departed = self.blackflow_employ_deletions(
                facts[:end], departures, (zone_index, node_id), journal, troop["chars"],
            )
            if departed is None:
                return False
        if gains:
            relics = current["inventory"]["relic"].copy()
            if not gains.issubset(item["id"] for item in relics.values()):
                return False

        if legacy or departed:
            projection = copy_mission_state(current["module"]["weather"])
            if (
                not isinstance(projection, dict) or projection.get("effectArea") != {}
                or any(projection.get(key) != "" for key in ("currentMain", "currentSub", "eye"))
                or type(projection.get("weatherStep")) is not int
            ):
                return False
        self.replay_player_pending(player, cursor["position"].copy())
        delta = self.replay_delta["rlv2"]["current"]
        if legacy:
            delta["player"]["property"] = copy_mission_state(player["property"])
            delta["module"] = {"weather": projection}
        else:
            self.replay_entry_grants(current)
            if state.get("hidden"):
                self.replay_blackflow_visibility(current)
            self.replay_blackflow_scrap(delta)
        self.delete_blackflow_weather_area(current, state["area"])
        if departed:
            if self.vehicle_replay_deleted is None:
                self.vehicle_replay_deleted = {"rlv2": {"current": {}}}
            deleted = self.vehicle_replay_deleted["rlv2"]["current"]
            deleted.setdefault("troop", {})["chars"] = departed
        return True

    def replay_blackflow_ordinary_battle(self):
        if not self.player_data.is_opening:
            return False
        current = self.player_data["rlv2"]["current"]
        run = self.player_data.extra_save.save_obj.get(RUN_PROGRESS, {})
        facts = run.get("facts", ())
        combined = (
            isinstance(facts, (list, tuple)) and len(facts) >= 2
            and all(isinstance(fact, dict) for fact in facts[-2:])
            and facts[-2].get("kind") == "item_gain" and facts[-1].get("kind") == "employ_leave"
        )
        scrap = None
        if combined:
            # Inspect the saved state without creating empty fields in a fallback response.
            current = current.copy()
            module = current.get("module")
            scrap = module.get("scrap") if isinstance(module, dict) else None
            parts = scrap.get("inventory") if isinstance(scrap, dict) else None
            vehicle = scrap.get("activeVehicle") if isinstance(scrap, dict) else None
            if not isinstance(parts, dict) or not isinstance(vehicle, dict) or vehicle.get("isWalk") is not True:
                return False
        game = current["game"]
        scrap_progress = blackflow_scrap_progress(self.player_data)
        if (
            game["mode"] != "NORMAL" or game["predefined"] is not None
            or run.get(BLACKFLOW_RULES, {}).get("layoutVersion") != 2
            or scrap_progress is None or scrap_progress.get("vehiclePool") != 2
            or (game.get("theme") != "rogue_6" if combined else current_blackflow_scrap(self.player_data) is None)
        ):
            return False
        # A loss can remove a part, so replay only when the missing slots can be reconciled.
        next_number = scrap_progress.get("nextNumber")
        if type(next_number) is not int or not 1 <= next_number <= BLACKFLOW_SCRAP_REPLAY_SLOT_LIMIT + 1:
            return False

        player = current["player"]
        pending = player["pending"]
        if player["state"] != "PENDING" or len(pending) != 1:
            return False
        event = pending[0]
        won = event["type"] == "BATTLE_REWARD"
        if won:
            reward = event["content"]["battleReward"]
            if combined:
                groups = reward.get("rewards") if isinstance(reward, dict) else None
                if (
                    not isinstance(groups, list) or reward.get("state") != 0
                    or any(not isinstance(group, dict) or group.get("done") is not False for group in groups)
                ):
                    return False
            elif reward["state"] != 0 or any(group["done"] is not False for _, group in reward["rewards"]):
                return False
        elif event["type"] != "GAME_SETTLE" or event["content"]["success"] != 0:
            return False

        cursor = player["cursor"]
        reports = run.get("acceptedBattleReports", ())
        if cursor["position"] is None or len(facts) < 2 or not reports:
            return False
        battle_end = len(facts)
        while battle_end and facts[battle_end - 1].get("kind") == "employ_leave":
            battle_end -= 1
        departures = facts[battle_end:]
        if departures and (not won or battle_end < 2):
            return False
        passive_relics = set()
        if facts[battle_end - 1].get("kind") == "item_gain":
            if (departures and not combined) or not won or blackflow_fact_version(run) < 1:
                return False
            # Only the P01 grants tied to the latest report can follow this ordinary finish.
            while battle_end > 2 and facts[battle_end - 1].get("kind") == "item_gain":
                gain = facts[battle_end - 1]
                item_id = gain.get("itemId")
                if (
                    gain.get("reportId") != reports[-1] or gain.get("source") != "scrap"
                    or type(gain.get("count")) is not int or gain["count"] != 1
                    or not isinstance(item_id, str) or item_id in passive_relics
                ):
                    return False
                passive_relics.add(item_id)
                battle_end -= 1

        entered, finished = facts[battle_end - 2:battle_end]
        node = self.blackflow_combined_replay_node(current, cursor) if combined else self.get_current_node()
        if node is None:
            return False
        stage_id = node["stage"] if "stage" in node else None
        location = (cursor["zone"], node["index"])
        landed = entered.get("kind") == "scrap_move"
        if (departures and landed and not combined) or (passive_relics and not landed):
            return False
        if landed:
            move = entered
            landing = scrap_progress.get("lastLanding")
            if combined:
                trace = player.get("trace")
                if (
                    not isinstance(landing, dict) or not isinstance(trace, list)
                    or not trace or not isinstance(trace[-1], dict)
                ):
                    return False
            else:
                trace = player["trace"]
            if (
                battle_end < 3 or not landing or landing.get("directBattle") is not True
                or landing.get("implicit") is not False
                or (move.get("zoneIndex"), move.get("nodeId")) != location
                or (move.get("zone"), move.get("destinationId")) != location
                or type(landing.get("traceLength")) is not int or landing["traceLength"] != len(trace)
                or not trace or trace[-1].copy() != {"zone": cursor["zone"], "position": cursor["position"].copy()}
                or any(landing.get(key) != move.get(key)
                       for key in ("destinationId", "zone", "instId", "itemId", "originId", "step"))
            ):
                return False
            consumed = landing.get("consumed")
            if passive_relics:
                parts = scrap["inventory"] if combined else current["module"]["scrap"]["inventory"]
                if (
                    move.get("itemId") not in BLACKFLOW_P01_REPLAY_VEHICLES or not isinstance(consumed, list)
                    or len(consumed) < len(passive_relics)
                    or any(not isinstance(slot, str) or slot in parts for slot in consumed)
                ):
                    return False
            elif move.get("itemId") == "rogue_6_scrap_M_15" and consumed == []:
                pass
            elif not (
                blackflow_fact_version(run) >= 1
                and move.get("itemId") in BLACKFLOW_P01_REPLAY_VEHICLES
                and (consumed == [] or not won and self.blackflow_lost_p01_landing(
                    scrap_progress, consumed, current["module"]["scrap"]["inventory"], location,
                ))
            ):
                return False
            entered = facts[battle_end - 3]
            if departures:
                squad = finished.get("squad")
                if (
                    stage_id != "ro6_n_4_4" or "modeGrade" not in game or game["modeGrade"] != 0
                    or self.logical_floor(location[0]) != 4 or move.get("itemId") != "rogue_6_scrap_M_15"
                    or len(passive_relics) != 1 or len(consumed) != 1 or len(departures) != 1
                    or "battleEffect" in scrap_progress or not isinstance(squad, list)
                    or departures[0].get("charId") not in squad
                    or any(fact.get("floor") != 4 for fact in (entered, move, finished, departures[0]))
                ):
                    return False
        report_id = finished.get("reportId")
        # Later facts can accompany changes that this replay does not project.
        if (
            not stage_id or self.node_type_name(node) != "BATTLE_NORMAL"
            or entered.get("kind") != "node_enter" or entered.get("nodeType") != "BATTLE_NORMAL"
            or finished.get("kind") != "battle_finish" or finished.get("stageId") != stage_id
            or finished.get("won") is not won or not report_id or reports[-1] != report_id
            or (entered.get("zoneIndex"), entered.get("nodeId")) != location
            or (finished.get("zoneIndex"), finished.get("nodeId")) != location
        ):
            return False

        journal = battle_journal(self.request_json)
        metadata = journal.get("metadata") if isinstance(journal, dict) else None
        if not isinstance(metadata, dict) or metadata.get("stageId") != stage_id:
            return False
        outcome, life = metadata.get("gameResult"), metadata.get("remainingLifePoint")
        if type(outcome) is not int or type(life) is not int:
            return False
        matches = outcome == 1 and life > 0 if won else outcome == 2 and life == 0
        if not matches:
            return False
        result = opening_roguelike_battle_result(self.player_data, self.request_json, stage_id)
        if result is None or result[3] != report_id:
            return False

        departed = []
        if departures:
            troop = copy_mission_state(current["troop"]) if "troop" in current else None
            if not isinstance(troop, dict) or not isinstance(troop.get("chars"), dict):
                return False
            departed = self.blackflow_employ_deletions(
                facts[:battle_end], departures, location, journal, troop["chars"],
            )
            if departed is None:
                return False
        if passive_relics:
            # Read the snapshot without materializing entries in the live delta on a rejected replay.
            if combined:
                inventory = current.get("inventory")
                relics = inventory.get("relic") if isinstance(inventory, dict) else None
                if not isinstance(relics, dict) or any(
                    not isinstance(item, dict) or not isinstance(item.get("id"), str) for item in relics.values()
                ):
                    return False
            else:
                relics = current["inventory"]["relic"].copy()
            if not passive_relics.issubset(item["id"] for item in relics.values()):
                return False

        self.replay_player_pending(player, cursor["position"].copy())
        delta = self.replay_delta["rlv2"]["current"]
        delta["player"]["property"] = copy_mission_state(player["property"])
        if passive_relics:
            delta["inventory"] = {"relic": relics}
        delta["module"] = {}
        if not self.replay_blackflow_scrap(delta, snapshot=scrap):
            return False
        if departed:
            if self.vehicle_replay_deleted is None:
                self.vehicle_replay_deleted = {"rlv2": {"current": {}}}
            self.vehicle_replay_deleted["rlv2"]["current"]["troop"] = {"chars": departed}
        return True

    def blackflow_combined_replay_node(self, current, cursor):
        position, zone_index = cursor.get("position"), cursor.get("zone")
        if (
            not isinstance(position, dict) or type(position.get("x")) is not int
            or type(position.get("y")) is not int or type(zone_index) is not int
        ):
            return None
        map_data = current.get("map")
        zones = map_data.get("zones") if isinstance(map_data, dict) else None
        zone = zones.get(str(zone_index)) if isinstance(zones, dict) else None
        nodes = zone.get("nodes") if isinstance(zone, dict) else None
        node_id = self.get_node_idx(position["x"], position["y"])
        node = nodes.get(node_id) if isinstance(nodes, dict) else None
        if isinstance(node, dict) and node.get("index") == node_id and type(node.get("type")) is int:
            return node

    @staticmethod
    def blackflow_lost_p01_landing(progress, consumed, parts, location):
        """Check that a lost direct battle's spent parts match the P01 effect left unpopped by the loss."""
        effect = progress.get("battleEffect")
        effects = effect.get("effects") if isinstance(effect, dict) else None
        return (
            isinstance(consumed, list) and bool(consumed)
            and all(isinstance(slot, str) and slot not in parts for slot in consumed)
            and len(set(consumed)) == len(consumed)
            and isinstance(effects, dict) and (effect.get("zone"), effect.get("nodeId")) == location
            and effects.get("consume") == consumed
            and type(effects.get("battleRelics")) is int and effects["battleRelics"] >= 1
            and effects.get("revealAll") is False
        )

    def replay_blackflow_resident_battle(self):
        if not self.player_data.is_opening:
            return False
        current = self.player_data["rlv2"]["current"]
        game, player = current["game"], current["player"]
        cursor = player["cursor"]
        zone_index = str(cursor["zone"])
        run = self.player_data.extra_save.save_obj.get(RUN_PROGRESS, {})
        residents = run.get(BLACKFLOW_RESIDENTS, {})
        if game["mode"] != "NORMAL" or game["predefined"] is not None or cursor["position"] is None:
            return False
        if zone_index not in current["map"]["zones"]:
            return False
        zone = current["map"]["zones"][zone_index]
        if zone["id"] == "zone_2":
            owned = residents.get("entryVersion") == 1 and residents.get("entryZone") == zone_index
        elif zone["id"] == "zone_4":
            owned = residents.get("floorFourVersion") == 1 and residents.get("floorFourZone") == zone_index
        elif zone["id"] == "zone_5":
            versioned = residents.get("entryVersion") == 1 or residents.get("floorFourVersion") == 1
            owned = versioned and bool(residents.get("zones", {}).get(zone_index))
        else:
            owned = False
        if not owned:
            return False

        pending = player["pending"]
        if player["state"] != "PENDING" or len(pending) != 1:
            return False
        event = pending[0]
        won = event["type"] == "BATTLE_REWARD"
        if won:
            reward = event["content"]["battleReward"]
            if reward["state"] != 0 or any(group["done"] is not False for _, group in reward["rewards"]):
                return False
        elif event["type"] != "GAME_SETTLE" or event["content"]["success"] != 0:
            return False

        node = self.get_current_node()
        node_id = node["index"]
        area = residents.get("zones", {}).get(zone_index, {})
        resident = area.get(node_id)
        stage_id = self.node_stage(node)
        if (
            not stage_id or "stage" in node or resident is None or resident.get("stageId") != stage_id
            or resident.get("phase") != ("reward_pending" if won else "active")
        ):
            return False
        reports = run.get("acceptedBattleReports", ())
        facts = run.get("facts", ())
        if not reports or len(facts) < 2:
            return False
        report_id = reports[-1]
        if won and resident.get("reportId") != report_id:
            return False
        location = (cursor["zone"], node_id)
        finish_end = len(facts)
        while finish_end and facts[finish_end - 1].get("kind") == "employ_leave":
            finish_end -= 1
        if finish_end < 2:
            return False
        last = facts[finish_end - 1]
        clear = last.get("kind") == RESIDENT_STRONGHOLD_CLEAR
        if clear and (
            not won or finish_end < 3 or last.get("reportId") != report_id
            or (last.get("zoneIndex"), last.get("nodeId")) != location
        ):
            return False
        battle_end = finish_end - int(clear)
        # Passive relic gains sit between the stronghold's battle_finish and its clear fact.
        if clear and battle_end > 2 and facts[battle_end - 1].get("kind") == "item_gain":
            relics = {item["id"] for item in current["inventory"]["relic"].copy().values()}
            while battle_end > 2 and facts[battle_end - 1].get("kind") == "item_gain":
                gain = facts[battle_end - 1]
                if gain.get("source") != "scrap" or gain.get("count") != 1 or gain.get("itemId") not in relics:
                    return False
                battle_end -= 1
        landed = battle_end >= 3 and facts[battle_end - 2].get("kind") == "scrap_move"
        # A floor IV roamer reached on foot leaves no stronghold-clear fact.
        if not clear and finish_end != len(facts) and (
            not won or landed or zone["id"] != "zone_4" or not is_roaming_resident(stage_id)
        ):
            return False
        scrap_progress = blackflow_scrap_progress(self.player_data)
        if landed:
            move, last = facts[battle_end - 2], scrap_progress.get("lastLanding") if scrap_progress else None
            if (
                not last or (move.get("zoneIndex"), move.get("nodeId")) != location
                or move.get("destinationId") != node_id or move.get("zone") != cursor["zone"]
                or last.get("traceLength") != len(player["trace"])
                or any(last.get(key) != move.get(key)
                       for key in ("destinationId", "zone", "instId", "itemId", "originId", "step"))
            ):
                return False
        entered, finished = facts[battle_end - 3 if landed else battle_end - 2], facts[battle_end - 1]
        if (
            entered.get("kind") != "node_enter" or finished.get("kind") != "battle_finish"
            or finished.get("reportId") != report_id or finished.get("stageId") != stage_id or finished.get("won") is not won
            or (entered.get("zoneIndex"), entered.get("nodeId")) != location
            or (finished.get("zoneIndex"), finished.get("nodeId")) != location
        ):
            return False

        journal = battle_journal(self.request_json)
        metadata = journal.get("metadata") if isinstance(journal, dict) else None
        if not isinstance(metadata, dict) or metadata.get("stageId") != stage_id:
            return False
        outcome, life = metadata.get("gameResult"), metadata.get("remainingLifePoint")
        if type(outcome) is not int or type(life) is not int:
            return False
        if not (outcome == 1 and life > 0 if won else outcome == 2 and life == 0):
            return False
        result = opening_roguelike_battle_result(self.player_data, self.request_json, stage_id)
        if result is None or result[3] != report_id:
            return False
        departed = self.blackflow_employ_deletions(
            facts[:finish_end], facts[finish_end:], location, journal, current["troop"]["chars"],
        )
        if departed is None:
            return False

        if not scrap_progress or scrap_progress.get("vehiclePool") != 2 or current_blackflow_scrap(self.player_data) is None:
            return False
        next_number = scrap_progress.get("nextNumber")
        if type(next_number) is not int or not 1 <= next_number <= BLACKFLOW_SCRAP_REPLAY_SLOT_LIMIT + 1:
            return False
        self.replay_player_pending(player, cursor["position"].copy())
        self.replay_entry_grants(current)
        delta = self.replay_delta["rlv2"]["current"]
        self.replay_blackflow_scrap(delta)
        if clear:
            zone_id = zone["id"]
            nodes = current["module"]["gridZone"]["zones"][zone_id]["nodes"]
            # A single resident kill keeps its own report ID. A stronghold removes the other active residents.
            removed = {
                other_id: {"content": ["savage"]}
                for other_id, other in area.items()
                if other.get("phase") == "removed" and "reportId" not in other
                and other_id in nodes and "savage" not in nodes[other_id]["content"]
            }
            if removed:
                if self.vehicle_replay_deleted is None:
                    self.vehicle_replay_deleted = {"rlv2": {"current": {"module": {}}}}
                deleted = self.vehicle_replay_deleted["rlv2"]["current"]["module"]
                deleted["gridZone"] = {"zones": {zone_id: {"nodes": removed}}}
        if departed:
            if self.vehicle_replay_deleted is None:
                self.vehicle_replay_deleted = {"rlv2": {"current": {}}}
            self.vehicle_replay_deleted["rlv2"]["current"]["troop"] = {"chars": departed}
        return True

    @staticmethod
    def blackflow_employ_deletions(history, departures, location, journal, troop):
        if not departures:
            return []
        squad = journal.get("squad")
        if not isinstance(squad, list):
            return None
        squad_ids = {str(row["charInstId"]) for row in squad if isinstance(row, dict) and "charInstId" in row}
        latest_employment = {
            fact.get("charInstId"): fact for fact in history if fact.get("kind") in ("employ_hire", "employ_leave")
        }
        departed = set()
        for fact in departures:
            slot = fact.get("charInstId")
            hire = latest_employment.get(slot, {})
            # A slot can be reused after a hire leaves. Only remove the absent employee from this report.
            if (
                (fact.get("zoneIndex"), fact.get("nodeId")) != location or slot not in squad_ids
                or slot in troop or slot in departed or hire.get("kind") != "employ_hire"
                or hire.get("charId") != fact.get("charId")
            ):
                return None
            departed.add(slot)
        return sorted(departed)

    def rlv2_battleFinish(self):
        state = self.blackflow_hunt_state()
        hunt = state.get("encounter") if state is not None else None
        if not hunt:
            if (
                self.replay_blackflow_resident_battle() or self.replay_blackflow_ordinary_battle()
                or self.replay_blackflow_weather_battle()
            ):
                return
            return super().rlv2_battleFinish()

        current = self.player_data["rlv2"]["current"]
        pending = opening_roguelike_pending(current, "BATTLE")
        battle = pending["content"]["battle"] if pending is not None else None
        if hunt["phase"] != "active":
            if "reportId" in hunt and (battle is None or battle["state"] != 1):
                result = opening_roguelike_battle_result(self.player_data, self.request_json, hunt["stageId"])
                if result is not None and result[3] == hunt["reportId"]:
                    self.replay_blackflow_hunt(current)
                    if hunt.get("version") == 2:
                        self.replay_blackflow_scrap(self.replay_delta["rlv2"]["current"])
                    return
            if (
                self.replay_blackflow_resident_battle() or self.replay_blackflow_ordinary_battle()
                or self.replay_blackflow_weather_battle()
            ):
                return
            return super().rlv2_battleFinish()

        location = self.blackflow_hunt_location(current)
        if (
            location is None or battle is None or battle["state"] != 1
            or "stageId" not in battle or battle["stageId"] != hunt["stageId"]
        ):
            return self.unavailable_theme_action()
        result = opening_roguelike_battle_result(self.player_data, self.request_json, battle["stageId"])
        if result is None:
            return self.unavailable_theme_action()
        won, kills, remaining_hp, report_id, _ = result
        remaining_hp = life_after_battle(opening_roguelike_theme(self.theme_id), current, battle, remaining_hp)
        progress = self.player_data.extra_save.save_obj[RUN_PROGRESS]
        plan = blackflow_hunt_after_battle(hunt, result={
            **location, "stageId": battle["stageId"], "won": won, "reportId": report_id,
        })
        if plan is None or report_id in progress.get("acceptedBattleReports", ()):
            return self.unavailable_theme_action()

        progress.setdefault("acceptedBattleReports", []).append(report_id)
        self.release_employed(battle_journal(self.request_json))
        state["encounter"] = plan["hunt"]
        hp = current["player"]["property"]["hp"]
        damage = 0
        if remaining_hp is not None:
            damage = max(0, hp["current"] - remaining_hp)
            hp["current"] = min(remaining_hp, hp["max"])
        if hunt.get("version") == 2:
            battle_type = "cntBattleBoss" if hunt.get("bossStageId") else "cntBattleNormal"
            if won:
                cleared = progress.setdefault("clearedStages", {})
                cleared[hunt["stageId"]] = cleared.get(hunt["stageId"], 0) + 1
            record_opening_roguelike_visit(self.player_data, battle_type, kills, arrived=False)
            facts = blackflow_battle_facts(
                self.player_data, self.request_json, hunt["stageId"], won=won, damage=damage, remaining_hp=remaining_hp,
            )
            apply_blackflow_goods(
                current, progress, "battle", perfect=facts.get("perfect"),
                frostcrystal_defeat=not won and blackflow_frostcrystal_defeat(self.request_json, hunt["stageId"]),
            )
            self.record_node_fact(
                "battle_finish", stageId=hunt["stageId"], won=won, kills=kills, remainingLife=remaining_hp,
                squad=opening_roguelike_medal_squad(current, self.request_json) if won else [],
                reportId=report_id, **facts,
            )
            if current["game"]["mode"] == MONTH_TEAM:
                record_opening_month_team_battle(
                    current, opening_roguelike_theme(self.theme_id), progress, hunt["stageId"], self.request_json,
                )
        if not won:
            queue_opening_roguelike_settlement(self.player_data)
            return
        known = self.recruit_slots()
        if plan["ticketId"] is not None:
            self.add_run_ticket(plan["ticketId"], "battle")
            reward = {
                "earn": {"damage": damage, "hp": -damage, "shield": 0, "exp": 0,
                         "populationMax": 0, "squadCapacity": 0, "maxHpUp": 0},
                "rewards": [], "show": "1", "state": 0, "isPerfect": int(damage == 0),
            }
        else:
            reward = opening_battle_rewards(
                self.player_data, opening_roguelike_theme(self.theme_id), current, "cntBattleBoss",
                stage_id=hunt["stageId"],
            )
            reward["earn"]["damage"] = damage
            reward["earn"]["hp"] -= damage
            reward["isPerfect"] = int(damage == 0)
        apply_blackflow_squad_battle_reward(current, progress, reward["earn"])
        self.queue_battle_reward(reward)
        self.surface_new_tickets(known, "BATTLE_REWARD")

    def blackflow_node_completed(self, node):
        if current_blackflow_scrap(self.player_data) is None:
            return False
        current = self.player_data["rlv2"]["current"]
        cursor = current["player"]["cursor"]
        zone_id = current["map"]["zones"][str(cursor["zone"])]["id"]
        grid = current["module"]["gridZone"]["zones"][zone_id]
        return grid["nodes"][node["index"]]["state"] == 2

    def node_stage(self, node):
        stage = super().node_stage(node)
        if (
            stage is not None or node["type"] not in (GRID_EMPTY, EMPLOY, BLACKFLOW_LIGHT)
            or not self.has_blackflow_route()
        ):
            return stage
        current = self.player_data["rlv2"]["current"]
        zone_index = current["player"]["cursor"]["zone"]
        zone_id = current["map"]["zones"][str(zone_index)]["id"]
        grid = current["module"]["gridZone"]["zones"][zone_id]["nodes"][node["index"]]
        if "content" not in grid or "savage" not in grid["content"] or "show" not in grid or not grid["show"]:
            return None
        content = copy_mission_state(grid["content"]["savage"])
        stage_id = content.get("stageId") if isinstance(content, dict) else None
        if not isinstance(stage_id, str) or stage_id not in opening_roguelike_theme(self.theme_id)["stages"]:
            return None
        if node["type"] == GRID_EMPTY:
            return stage_id
        if grid["state"] == 2 or stage_id not in ("ro6_t_8", "ro6_t_9"):
            return None
        progress = self.player_data.extra_save.save_obj.get(RUN_PROGRESS, {})
        location = {"zone_index": zone_index, "node_id": node["index"], "stage_id": stage_id}
        if resident_battle_rewards(progress, **location) or pending_resident_reward(progress, **location):
            return stage_id
        return None

    def blackflow_nonempty_resident(self, node):
        return node["type"] in (EMPLOY, BLACKFLOW_LIGHT) and "stage" not in node and self.node_stage(node) is not None

    def record_node_fact(self, kind, **values):
        if kind == "node_enter" and self.blackflow_nonempty_resident(self.get_current_node()):
            # Entry tasks count the encounter; landing effects still see the underlying node type.
            values["nodeType"] = "BATTLE_SAVAGE"
        return super().record_node_fact(kind, **values)

    def node_requires_battle(self, node):
        return super().node_requires_battle(node) and not self.blackflow_node_completed(node)

    def blackflow_resident_adjacency(self, nodes, *, allow_keys=False):
        return {
            key: [
                self.get_node_idx(pos["x"], pos["y"]) for pos in node["next"]
                if pos.get("hidden") != "HIDE" and (allow_keys or not pos.get("key"))
                and sum(abs(pos[axis] - node["pos"][axis]) for axis in ("x", "y")) == 1
            ]
            for key, node in nodes.items()
        }

    def blackflow_resident_landing_nodes(self, nodes):
        return {
            key for key, node in nodes.items()
            if key != "0" and not node.get("zone_end") and not node.get("stage")
            and node["type"] in (GRID_EMPTY, EMPLOY, BLACKFLOW_LIGHT)
        }

    def advance_blackflow_residents(self, current, progress, path):
        player = current["player"]
        zone_index = str(player["cursor"]["zone"])
        if progress.get(BLACKFLOW_RESIDENTS, {}).get("floorFourZone") != zone_index:
            return
        zone = current["map"]["zones"][zone_index]
        nodes = zone["nodes"].copy()
        grid_nodes = current["module"]["gridZone"]["zones"][zone["id"]]["nodes"]
        migrate_blackflow_residents(
            progress, zone_index=zone_index, seed=self.procedural_seed(), move_number=len(player["trace"]),
            adjacency=self.blackflow_resident_adjacency(nodes),
            eligible=self.blackflow_resident_landing_nodes(nodes), grid_nodes=grid_nodes, traversed=set(path),
        )


    def replay_blackflow_resident_movement(self, deleted):
        progress = self.player_data.extra_save.save_obj.get(RUN_PROGRESS, {})
        residents = progress.get(BLACKFLOW_RESIDENTS, {})
        current = self.player_data["rlv2"]["current"]
        player = current["player"]
        cursor = player["cursor"]
        zone_index = str(cursor["zone"])
        if residents.get("floorFourVersion") != 1 or residents.get("floorFourZone") != zone_index:
            return
        zone = current["map"]["zones"][zone_index]
        position = cursor["position"]
        if position is None:
            return
        if not self.replay_delta:
            trace = player["trace"].copy()
            if not trace or trace[-1] != {"zone": cursor["zone"], "position": position.copy()}:
                return
            self.replay_player_pending(player, position.copy())

        zone_id = zone["id"]
        grid = current["module"]["gridZone"]
        grid_nodes = grid["zones"][zone_id]["nodes"]
        delta = self.replay_delta["rlv2"]["current"]
        projection = delta.setdefault("module", {}).setdefault("gridZone", {})
        projection.update(stepRemain=grid["stepRemain"], needConfirmStepZero=grid["needConfirmStepZero"])
        projection.setdefault("zones", {}).setdefault(zone_id, {}).setdefault("nodes", {}).update(grid_nodes.copy())

        nodes = zone["nodes"].copy()
        sources = blackflow_resident_replay_sources(
            progress, zone_index=zone_index, adjacency=self.blackflow_resident_adjacency(nodes),
            eligible=self.blackflow_resident_landing_nodes(nodes), grid_nodes=grid_nodes,
        )
        if sources:
            zone_deleted = deleted.setdefault("rlv2", {}).setdefault("current", {}).setdefault("module", {})
            zone_deleted = zone_deleted.setdefault("gridZone", {}).setdefault("zones", {}).setdefault(zone_id, {})
            grid_deleted = zone_deleted.setdefault("nodes", {})
            for source in sorted(sources):
                fields = grid_deleted.setdefault(source, {}).setdefault("content", [])
                if "savage" not in fields:
                    fields.append("savage")


    def place_blackflow_residents(self, zone, floor, seed, progress, grid_nodes):
        nodes = zone["nodes"]
        residents = progress[BLACKFLOW_RESIDENTS]
        entry_floor = floor == 2 and zone["id"] == "zone_2" and residents.get("entryVersion") == 1
        fourth_floor = floor == 4 and zone["id"] == "zone_4" and residents.get("floorFourVersion") == 1
        if not (entry_floor or fourth_floor):
            # V's empty northern branch is visible before the player chooses it and has a forward exit.
            candidate = nodes.get("299")
            if (
                floor != 5 or zone["id"] != "zone_5" or candidate is None or candidate["type"] != GRID_EMPTY
                or candidate.get("stage") or candidate.get("visibility") or not grid_nodes["299"]["show"]
            ):
                return
        adjacency = self.blackflow_resident_adjacency(nodes, allow_keys=not (entry_floor or fourth_floor))
        theme = opening_roguelike_theme(self.theme_id)
        stages = {stage_id for stage_id, stage in theme["stages"] if stage["levelId"]}
        if entry_floor or fourth_floor:
            placement = dict(
                zone_index=zone["index"], seed=seed, adjacency=adjacency, entry="0",
                exits={key for key, node in nodes.items() if node.get("zone_end")},
                empty_nodes={
                    key for key, node in nodes.items()
                    if node["type"] == GRID_EMPTY and not node.get("stage") and not node.get("realContent")
                    and grid_nodes[key]["show"] and grid_nodes[key]["state"] == 0 and not len(grid_nodes[key]["content"])
                },
                step_budget=BLACKFLOW_STEPS[floor],
                step_gains={key: 1 for key, node in nodes.items() if node["type"] == BLACKFLOW_LIGHT},
                stages=stages,
            )
            if entry_floor:
                markers = seed_blackflow_resident_entry(
                    progress,
                    repeatable_nodes={
                        key for key, node in nodes.items() if self.node_type_name(node) in ("SHOP", "SCRAP_SHOP")
                    },
                    **placement,
                )
            else:
                markers = seed_blackflow_resident_floor_four(
                    progress, landing_nodes=self.blackflow_resident_landing_nodes(nodes), **placement,
                )
        else:
            markers = seed_blackflow_residents(
                progress, zone_index=zone["index"], floor=floor, special_floor=False, recollection_entry=False,
                seed=seed, adjacency=adjacency, entry="0", exits=("400",), empty_nodes=("299",),
                protected_nodes=set(nodes) - {"299"}, step_budget=BLACKFLOW_STEPS[floor], stages=stages,
            )
        for node_id, marker in markers.items():
            grid_nodes[node_id]["content"]["savage"] = marker


    def blackflow_resident_location(self, current, stage_id):
        return {
            "zone_index": current["player"]["cursor"]["zone"],
            "node_id": self.get_current_node()["index"],
            "stage_id": stage_id,
        }

    def remove_blackflow_resident_marker(self, current, zone_index, node_id, stage_id):
        zone_id = current["map"]["zones"][str(zone_index)]["id"]
        content = current["module"]["gridZone"]["zones"][zone_id]["nodes"][node_id]["content"]
        if "savage" in content and content["savage"]["stageId"] == stage_id:
            del content["savage"]

    def blackflow_vehicle_target_type(self, node):
        if self.blackflow_nonempty_resident(node) or (
            node["type"] == GRID_EMPTY and "stage" not in node and self.node_requires_battle(node)
        ):
            return "BATTLE_SAVAGE"
        return self.node_type_name(node)

    def node_type_name(self, node):
        if node["type"] == BLACKFLOW_SCRAP_SHOP:
            return "SCRAP_SHOP"
        if node["type"] == BLACKFLOW_LIGHT:
            return "LIGHT"
        if node["type"] in (BLACKFLOW_STORY, BLACKFLOW_STORY_HIDDEN):
            return "STORY"
        return super().node_type_name(node)

    def enter_starting_shop(self):
        start = {"x": 0, "y": 0}
        if self.request_json["to"] != start or self.procedural_seed() is None:
            return False
        current = self.player_data["rlv2"]["current"]
        game, player = current["game"], current["player"]
        cursor = player["cursor"]
        if (
            game["mode"] not in ("NORMAL", MONTH_TEAM)
            or player["state"] != "WAIT_MOVE" or len(player["pending"])
            or cursor["position"] is None or cursor["position"].copy() != start
            or self.player_data.extra_save.save_obj[RUN_PROGRESS].get("awaiting_battle")
        ):
            return False
        node = self.get_current_node()
        zone = current["map"]["zones"][str(cursor["zone"])]
        grid = current["module"]["gridZone"]["zones"][zone["id"]]
        if (
            node["type"] != self.get_node_type_int(self.theme_id, self.NodeType.SHOP)
            or "stage" in node or "zone_end" in node or grid["nodes"][node["index"]]["state"] != 0
        ):
            return False
        self.move_to_shop()
        return True

    def replay_blackflow_arrival(self):
        """Answer a resent walk from the saved arrival and its optional fog reward."""
        if not self.has_blackflow_route():
            return False
        current = self.player_data["rlv2"]["current"]
        player = current["player"]
        cursor = player["cursor"]
        position = cursor["position"]
        run = self.player_data.extra_save.save_obj[RUN_PROGRESS]
        facts = run.get("facts", ())
        trace = player["trace"].copy()
        route = self.request_json.get("route")
        if (
            position is None or position.copy() != self.request_json["to"] or player["state"] != "WAIT_MOVE"
            or len(player["pending"]) or run.get("awaiting_battle") or len(trace) < 2 or not len(facts)
            or not isinstance(route, list) or len(route) < 2
        ):
            return False
        node = self.get_current_node()
        entered = facts[-1]
        if entered["kind"] == "item_gain" and entered.get("source") == "fog_clear":
            zone_id = current["map"]["zones"][str(cursor["zone"])]["id"]
            paid = run.get(BLACKFLOW_FOG, {}).get("rewards", {}).get(zone_id)
            count = entered.get("count")
            if (
                len(facts) < 2 or entered.get("itemId") != "rogue_6_gold"
                or type(count) is not int or count <= 0 or type(paid) is not int or paid != count
                or entered.get("id") != len(facts) or facts[-2].get("id") != len(facts) - 1
                or facts[-2].get("floor") != self.logical_floor(cursor["zone"])
            ):
                return False
            if len(route) > 2:
                grid_nodes = current["module"]["gridZone"]["zones"][zone_id]["nodes"]
                # A completed walk marks every traversed empty cell before saving the arrival.
                for intermediate in map(str, route[1:-1]):
                    if intermediate not in grid_nodes or grid_nodes[intermediate]["state"] != 2:
                        return False
            entered = facts[-2]
        origin = trace[-2]
        if (
            trace[-1] != {"zone": cursor["zone"], "position": position.copy()} or origin["zone"] != cursor["zone"]
            # Only a route that starts at the cell the arrival came from proves it is the same request.
            or [str(route[0]), str(route[-1])]
            != [self.get_node_idx(origin["position"]["x"], origin["position"]["y"]), node["index"]]
            or entered["kind"] != "node_enter" or entered["zoneIndex"] != cursor["zone"]
            or entered["nodeId"] != node["index"]
            # A board closed without a fact leaves the same state as an arrival that opened nothing.
            or node["type"] in (self.get_node_type_int(self.theme_id, self.NodeType.SHOP), BLACKFLOW_SCRAP_SHOP, EMPLOY)
        ):
            return False
        self.replay_player_pending(player, position.copy())
        self.replay_entry_grants(current)
        self.replay_delta["rlv2"]["current"]["player"]["trace"] = trace
        return True

    def visit_blackflow_light(self, current, progress):
        cursor = current["player"]["cursor"]
        zone = current["map"]["zones"][str(cursor["zone"])]
        self.reveal_blackflow_light(zone, current, progress, visited=True)
        grid = current["module"]["gridZone"]
        grid["stepRemain"] += 1
        grid["needConfirmStepZero"] = false

    def rlv2_moveAndBattleStart(self):
        self.resident_movement_request = True
        return super().rlv2_moveAndBattleStart()

    def rlv2_gridZone_moveTo(self):
        if self.convert_gridZone_req():
            self.rlv2_moveTo(grid_route=True)

    def rlv2_moveTo(self, *, grid_route=False):
        self.resident_movement_request = True
        if self.enter_starting_shop():
            return
        if not (grid_route and self.replay_blackflow_arrival()):
            super().rlv2_moveTo()
        if not self.has_blackflow_route() or self.response.get("result") == 1:
            return
        if self.replay_delta is not None:
            if self.replay_delta:
                self.replay_blackflow_weather_move()
            return
        node = self.get_current_node()
        if self.blackflow_nonempty_resident(node) or self.enter_employ_node():
            return
        if self.blackflow_node_completed(node):
            return
        current = self.player_data["rlv2"]["current"]
        progress = self.player_data.extra_save.save_obj[RUN_PROGRESS]
        if progress[BLACKFLOW_RULES].get("eventNodes") and self.enter_blackflow_event(current, node):
            return
        zone = current["map"]["zones"][str(current["player"]["cursor"]["zone"])]
        if node["type"] == BLACKFLOW_SCRAP_SHOP:
            effect = self.blackflow_shop_effect(current)
            event = blackflow_scrap_shop_event(
                progress, zone=zone["index"], node_id=node["index"],
                removed_slots=effect["removedSlots"] if effect else 0,
            )
            save_blackflow_scrap_shop(progress, event, zone=zone["index"], node_id=node["index"])
            current["player"]["state"] = "PENDING"
            current["player"]["pending"] = [event]
            self.refresh_trade_recycle_goods(current, current["module"]["scrap"])
            return
        if node["type"] == BLACKFLOW_LIGHT:
            self.visit_blackflow_light(current, progress)
            self.leave_node()
            return
        if node["type"] in (BLACKFLOW_STORY, BLACKFLOW_STORY_HIDDEN, INCIDENT) and "realContent" in node:
            scene = node["realContent"]["scene"]
            if scene in BLACKFLOW_SCOUT_CHOICES and (
                not self.current_blackflow_expedition() or self.has_sun_prayer(current)
            ):
                return
            pending = self.blackflow_sun_scene(current, scene)
            if pending is None:
                if scene not in BLACKFLOW_SCENES:
                    return
                pending = blackflow_choice_pending(
                    scene, marked=blackflow_truth_marked(zone),
                    disabled=self.blackflow_unavailable_choices(current, scene),
                )
            current["player"]["state"] = "PENDING"
            current["player"]["pending"] = [pending]

    def replay_blackflow_weather_move(self):
        current = self.player_data["rlv2"]["current"]
        player = current["player"]
        zone_key = str(player["cursor"]["zone"])
        progress = self.player_data.extra_save.save_obj[RUN_PROGRESS]
        weather = progress.get(BLACKFLOW_WEATHER, {}).get("floors", {}).get(zone_key, {})
        if weather.get("state") == "active" and weather.get("mainId", "").startswith(WEATHER_FOG + "_"):
            self.replay_blackflow_visibility(current)
            self.replay_delta["rlv2"]["current"]["player"].setdefault("trace", player["trace"].copy())

    def blackflow_relic_grade(self, current):
        progress = self.player_data.extra_save.save_obj.get(RUN_PROGRESS, {})
        if current["game"]["mode"] == "NORMAL" and progress.get(BLACKFLOW_RULES, {}).get("layoutVersion") == 2:
            return current["game"]["modeGrade"]
        return None

    def blackflow_relic_candidates(self, current):
        progress = self.player_data.extra_save.save_obj.get(RUN_PROGRESS, {})
        rules = progress.get(BLACKFLOW_RULES, {})
        return available_run_relics(
            opening_roguelike_theme(self.theme_id), current["inventory"], grade=self.blackflow_relic_grade(current),
            bank_cup_unlocked=progress.get(BLACKFLOW_BANK_CUP_UNLOCKED, False),
            ground_armor_unlocked=rules.get(BLACKFLOW_GROUND_ARMOR_UNLOCKED, False),
            band_relics_unlocked=rules.get(BLACKFLOW_BAND_RELICS_UNLOCKED, ()),
            silver_seal_unlocked=rules.get(BLACKFLOW_SILVER_SEAL_UNLOCKED, False),
        )

    def blackflow_scrap_shop_action(self, current, event):
        node = self.get_current_node()
        if self.request_json["leave"]:
            run = self.player_data.extra_save.save_obj[RUN_PROGRESS]
            index = current["player"]["cursor"]["zone"]
            zone = current["map"]["zones"][str(index)]
            save_blackflow_scrap_shop(run, event, zone=index, node_id=node["index"])
            node["shop"] = {"goods": [g for g in shop_content(event)["goods"].copy() if g["count"] > 0]}
            super().rlv2_shopAction()
            current["module"]["gridZone"]["zones"][zone["id"]]["nodes"][node["index"]]["state"] = 1
            return
        run = self.player_data.extra_save.save_obj[RUN_PROGRESS]
        stored = blackflow_scrap_shop_event(
            run, zone=current["player"]["cursor"]["zone"], node_id=node["index"],
        )
        shelf_valid = shop_content(stored)["goods"] == shop_content(event)["goods"].copy()
        if self.reconcile_sold_purchase(current, event, shelf_valid=shelf_valid):
            return
        super().rlv2_shopAction()
        self.refresh_trade_recycle_goods(current, current["module"]["scrap"])

    def reconcile_sold_purchase(self, current, event, *, shelf_valid):
        """Answer a resent single purchase of a sold slot with the current scrap box, funds and shelf, changing nothing."""
        request = self.request_json
        buy = request.get("buy")
        if not shelf_valid or request.get("leave") or request.get("recycle") or not isinstance(buy, list) or len(buy) != 1:
            return False
        good = next((row for row in shop_content(event)["goods"].copy() if row["index"] == str(buy[0])), None)
        if good is None or good["count"] != 0 or not good.get("_sold") or not good["itemId"].startswith("rogue_6_scrap_"):
            return False
        cursor = current["player"]["cursor"]
        node_id = self.get_current_node()["index"]
        floor = self.logical_floor(cursor["zone"])
        run = self.player_data.extra_save.save_obj[RUN_PROGRESS]
        facts = run.get("facts", ())
        visit = -1
        for position, fact in enumerate(facts):
            if fact["kind"] == "node_enter" and fact["floor"] == floor and fact["nodeId"] == node_id:
                visit = position
        purchases = [
            fact for fact in facts[visit + 1:]
            if visit >= 0 and fact["kind"] == "shop_purchase" and fact["floor"] == floor and fact["nodeId"] == node_id
        ]
        if blackflow_fact_version(run) >= 1:
            if not purchases or purchase_batch(purchases[-1]) != 1:
                return False
            purchase = purchases[-1]
        elif len(purchases) == 1:
            purchase = purchases[0]
        else:
            return False
        if len(facts) < 2 or facts[-2]["id"] != purchase["id"]:
            return False
        gain = facts[-1]
        if (
            purchase["itemId"] != good["itemId"] or purchase["goldCost"] != good["priceCount"]
            or gain["kind"] != "item_gain" or gain["itemId"] != good["itemId"] or gain["source"] != "shop"
        ):
            return False
        next_number = (blackflow_scrap_progress(self.player_data) or {}).get("nextNumber")
        if type(next_number) is not int or not 1 <= next_number <= BLACKFLOW_SCRAP_REPLAY_SLOT_LIMIT + 1:
            return False
        self.replay_player_pending(current["player"], cursor["position"].copy())
        delta = self.replay_delta["rlv2"]["current"]
        delta["player"]["property"] = copy_mission_state(current["player"]["property"])
        delta["module"] = {}
        if not self.replay_blackflow_scrap(delta):
            self.replay_delta = None
            return False
        return True

    def blackflow_unavailable_choices(self, current, scene):
        prop = current["player"]["property"]
        scrap = current["module"]["scrap"]
        inventory = scrap["inventory"]
        full = len(inventory) >= scrap["limit"]
        if scene == "scene_ro6_bomb1_enter" and full:
            yield "choice_ro6_bomb1_2"
        if scene == "scene_ro6_end1_enter":
            if prop["gold"] < 50:
                yield "choice_ro6_end1_1"
            if not self.blackflow_relic_candidates(current):
                yield "choice_ro6_end1_2"
        if scene == "scene_ro6_normal1_enter":
            if full or prop["hp"]["current"] <= 2:
                yield "choice_ro6_normal1_1"
            if full or prop["gold"] < 8:
                yield "choice_ro6_normal1_2"
        if scene == "scene_ro6_normal3_enter":
            held = {item["id"] for _, item in inventory}
            if "rogue_6_scrap_G_12" not in held:
                yield "choice_ro6_normal3_1"
            if "rogue_6_scrap_G_01" not in held:
                yield "choice_ro6_normal3_2"

    def resolve_blackflow_event(self, current, scene, choice):
        player = current["player"]
        prop = player["property"]
        progress = self.player_data.extra_save.save_obj[RUN_PROGRESS]
        zone = current["map"]["zones"][str(player["cursor"]["zone"])]
        scrap = current["module"]["scrap"]
        receipt = {}
        rng = Random(f"{self.procedural_seed()}:{zone['index']}:{self.get_current_node()['index']}:{choice}")
        relic_id = scrap_id = None
        if scene == "scene_ro6_normal1_enter":
            progress[BLACKFLOW_RULES]["houseSeen"] = True
        if choice == "choice_ro6_bomb1_1":
            relic_id = BLACKFLOW_ALPHA
        elif choice == "choice_ro6_bomb1_2":
            seed = rng.getrandbits(64)
            if progress.get(BLACKFLOW_RULES, {}).get(BLACKFLOW_INFORMANT_POOL) == 1:
                scrap_id = informant_scrap_draw(seed)
            else:
                scrap_id = pioneer_scrap_draw("pool_scrap_18", seed)
        elif choice == "choice_ro6_end1_1":
            if blackflow_truth_marked(zone) or mark_blackflow_truth(zone) is None:
                return None
            receipt["goldCost"] = 50
        elif choice == "choice_ro6_end1_2":
            candidates = self.blackflow_relic_candidates(current)
            relic_id = rng.choice(candidates)[0]
        elif choice in ("choice_ro6_normal1_1", "choice_ro6_normal1_2"):
            if choice.endswith("_1"):
                prop["hp"]["current"] -= 2
            else:
                receipt["goldCost"] = 8
            scrap_id = "rogue_6_scrap_G_12"
        elif choice in ("choice_ro6_normal3_1", "choice_ro6_normal3_2"):
            weather = progress.get(BLACKFLOW_WEATHER)
            if not weather or weather["version"] != 2:
                return None
            if choice.endswith("_1"):
                apply_run_resource(prop, "GOLD", 30)
                self.response["items"] = [{"id": "rogue_6_gold", "count": 30, "type": "GOLD"}]
            else:
                inventory = scrap["inventory"]
                slot = next(slot for slot, item in inventory if item["id"] == "rogue_6_scrap_G_01")
                del inventory[slot]
                receipt["spentSeed"] = slot
            weather["nextWeather"] = "rogue_6_weather_8"
        elif choice == "choice_ro6_end2_2":
            mark_blackflow_truth(zone)
        if "goldCost" in receipt:
            prop["gold"] -= receipt["goldCost"]
        if scrap_id:
            add_blackflow_scrap(scrap, blackflow_scrap_progress(self.player_data), scrap_id)
        if relic_id:
            self.add_run_relic(relic_id)
        if scrap_id or relic_id:
            item_id = scrap_id or relic_id
            kind = opening_roguelike_theme(self.theme_id)["items"][item_id]["type"]
            self.response["items"] = [{"id": item_id, "count": 1, "type": kind}]
            record_opening_roguelike_fact(self.player_data, "item_gain", itemId=item_id, count=1, source="scene")
        if self.response["items"]:
            receipt["items"] = self.response["items"]
        return receipt

    def blackflow_sun_scene_context(self, current, scene_id):
        if scene_id not in SUN_FINAL_SCENES and scene_id not in SUN_BUTTON_SCENES:
            return None
        cursor = current["player"]["cursor"]
        if cursor["position"] is None:
            return None
        floor = self.logical_floor(cursor["zone"])
        zone = current["map"]["zones"][str(cursor["zone"])]
        node = self.get_current_node()
        if "zone_end" in node:
            role = "final"
        elif node["pos"].copy() == {"x": 3, "y": -2}:
            role = "button"
        else:
            return None
        expedition = self.current_blackflow_expedition()
        committed = (
            expedition is not None and expedition["phase"] in ("away", "returned")
            or has_route_relic(current, EXPEDITION_RELIC)
        )
        return {
            "node": {"nodeId": node["index"], "role": role, "floor": floor, "zoneId": zone["id"]},
            "scene_id": scene_id, "gold": current["player"]["property"]["gold"],
            "relic_ids": (item["id"] for _, item in current["inventory"]["relic"]),
            "expedition_committed": committed,
        }

    def blackflow_sun_scene(self, current, scene_id):
        route = self.current_blackflow_sun()
        if route is None or (context := self.blackflow_sun_scene_context(current, scene_id)) is None:
            return None
        choices = sun_route.blackflow_sun_choices(route, **context)
        if choices is None:
            return None
        return client_choice_preview(route_scene(
            self.theme_id, scene_id, choices,
            {choice: ((sun_route.PRAYER_RELIC, 1),) for choice in SUN_PRAYER_CHOICES},
            blocked=next((choice for choice, allowed in choices.items() if not allowed), None),
            costs={choice: (("rogue_6_gold", sun_route.PRAYER_COST),) for choice in SUN_PRAYER_CHOICES},
        ))

    def select_blackflow_sun_scene(self, current, scene_id, choice_id):
        progress = self.player_data.extra_save.save_obj[RUN_PROGRESS]
        pending = opening_roguelike_pending(current, "SCENE")["content"]["scene"]["choices"]
        context = self.blackflow_sun_scene_context(current, scene_id)
        plan = (
            sun_route.blackflow_sun_choice(self.current_blackflow_sun(), choice_id=choice_id, **context)
            if context and choice_id in pending and pending[choice_id] else None
        )
        if plan is None:
            self.unavailable_theme_action()
            return self.movement_response()

        if "route" in plan:
            progress[sun_route.BLACKFLOW_SUN] = plan["route"]
        player = current["player"]
        items = []
        if item_id := plan.get("relicId"):
            player["property"]["gold"] -= plan["goldCost"]
            self.add_run_relic(item_id)
            items.append({"id": item_id, "count": 1, "type": "RELIC"})
            record_opening_roguelike_fact(
                self.player_data, "item_gain", itemId=item_id, count=1, source="scene",
            )
        self.record_node_fact(
            "choice_resolve", sceneId=scene_id, choiceId=choice_id, goldCost=plan.get("goldCost", 0),
        )
        self.response["items"] = items
        if following := plan.get("sceneId"):
            player["pending"] = [self.blackflow_sun_scene(current, following)]
        elif stage := plan.get("stageId"):
            node = self.get_current_node()
            node["stage"] = stage
            node["type"] = self.get_node_type_int(self.theme_id, self.NodeType.BATTLE)
            del node["realContent"]
            player["state"] = "WAIT_MOVE"
            player["pending"] = []
            progress["awaiting_battle"] = True
        elif plan.get("leaveNode"):
            self.finish_opening_scene()

    def replay_blackflow_sun_choice(self, current, pending, choice_id):
        progress = self.player_data.extra_save.save_obj[RUN_PROGRESS]
        facts = progress.get("facts", ())
        if not facts:
            return
        player = current["player"]
        cursor = player["cursor"]
        floor = self.logical_floor(cursor["zone"])
        latest = facts[-1]
        arrival = self.arrival_index(facts)
        if choice_id == "choice_leave" and facts[arrival]["kind"] == "floor_enter" and arrival >= 1:
            previous = facts[arrival - 1]
            if (
                previous["kind"] == "choice_resolve" and previous["choiceId"] == choice_id
                and previous["sceneId"] in SUN_FINAL_SCENES and previous["floor"] == floor - 1
                and facts[arrival]["floor"] == floor and self.replay_blackflow_floor_arrival(current)
            ):
                self.response["items"] = []
                return self.movement_response()

        if (
            cursor["position"] is None or latest["kind"] != "choice_resolve" or latest["choiceId"] != choice_id
            or latest["floor"] != floor
            or latest["sceneId"] not in SUN_FINAL_SCENES | SUN_BUTTON_SCENES
        ):
            return
        node = self.get_current_node()
        if latest["nodeId"] != node["index"]:
            return
        expected = opening_roguelike_theme(self.theme_id)["choices"][choice_id]["nextSceneId"]
        if pending is not None:
            if pending["content"]["scene"]["id"] != expected:
                return
            self.replay_player_pending(player, cursor["position"].copy())
            if choice_id in SUN_PRAYER_CHOICES:
                delta = self.replay_delta["rlv2"]["current"]
                delta["player"]["property"] = {"gold": player["property"]["gold"]}
                delta["inventory"] = {"relic": copy_mission_state(current["inventory"]["relic"])}
        elif (
            choice_id == "choice_leave" and latest["sceneId"] == "scene_ro6_end4_2"
            and floor == 3 and node["pos"].copy() == {"x": 3, "y": -2}
            and player["state"] == "WAIT_MOVE" and not len(player["pending"])
            and self.current_blackflow_sun()["phase"] == "resolved" and self.blackflow_node_completed(node)
        ):
            self.replay_player_pending(player, cursor["position"].copy())
            zone_id = current["map"]["zones"][str(cursor["zone"])]["id"]
            grid_node = current["module"]["gridZone"]["zones"][zone_id]["nodes"][node["index"]]
            self.replay_delta["rlv2"]["current"]["module"] = {"gridZone": {
                "zones": {zone_id: {"nodes": {node["index"]: grid_node.copy()}}},
            }}
        elif (
            choice_id == "choice_ro6_end4_3" and player["state"] == "WAIT_MOVE"
            and progress.get("awaiting_battle") and "stage" in node and node["stage"] == sun_route.ASH_PIT_STAGE
        ):
            self.replay_player_pending(player, cursor["position"].copy())
            zone_key = str(cursor["zone"])
            node_id = node["index"]
            self.replay_delta["rlv2"]["current"]["map"] = {"zones": {
                zone_key: {"nodes": {node_id: copy_mission_state(node)}},
            }}
            self.response["items"] = []
            return self.movement_response(deleted={"rlv2": {"current": {"map": {"zones": {
                zone_key: {"nodes": {node_id: ["realContent"]}},
            }}}}})
        else:
            return
        self.response["items"] = []
        return self.movement_response()

    def replay_blackflow_choice(self, current, pending, choice_id):
        progress = self.player_data.extra_save.save_obj[RUN_PROGRESS]
        facts = progress.get("facts", ())
        player = current["player"]
        cursor = player["cursor"]
        position = cursor["position"]
        if not facts or position is None:
            return
        # The last accepted choice only belongs to the active floor, grid and phase.
        last = facts[-1]
        zone = cursor["zone"]
        node_id = self.get_node_idx(position["x"], position["y"])
        if (
            last["kind"] != "choice_resolve" or last["choiceId"] != choice_id
            or last["sceneId"] not in BLACKFLOW_SCENES or last["nodeId"] != node_id
            or last["floor"] != zone - self.get_zone_idx(0) + 1
        ):
            return

        choice = opening_roguelike_theme(self.theme_id)["choices"][choice_id]
        if choice_id == EXPEDITION_CHOICE and opening_roguelike_pending(current, "EXPEDITION") is not None:
            self.response["items"] = []
            self.replay_player_pending(player, position.copy())
            return self.movement_response()
        if pending is not None:
            if pending["content"]["scene"]["id"] != choice["nextSceneId"]:
                return
            self.response["items"] = last.get("items", [])
            self.replay_player_pending(player, position.copy())
            self.replay_entry_grants(current)
            delta = self.replay_delta["rlv2"]["current"]
            if choice_id in ("choice_ro6_end1_1", "choice_ro6_end2_2"):
                delta["map"] = {"zones": {str(zone): current["map"]["zones"][str(zone)].copy()}}
            deleted = None
            if "spentSeed" in last:
                deleted = {"rlv2": {"current": {"module": {"scrap": {"inventory": [last["spentSeed"]]}}}}}
            return self.movement_response(deleted=deleted)
        if player["state"] != "WAIT_MOVE":
            return

        zone_id = str(zone)
        map_zone = current["map"]["zones"][zone_id]
        node = map_zone["nodes"][node_id]
        self.replay_player_pending(player, position.copy())
        delta = self.replay_delta["rlv2"]["current"]
        deleted = {}
        if choice_id == BLACKFLOW_ALT_CHOICE and progress.get("awaiting_battle"):
            delta["player"].update(toEnding=player["toEnding"], chgEnding=player["chgEnding"])
            delta["map"] = {"zones": {zone_id: {"nodes": {node_id: node.copy()}}}}
            deleted = {"rlv2": {"current": {"map": {"zones": {
                zone_id: {"nodes": {node_id: ["realContent"]}},
            }}}}}
        elif choice_id in ("choice_leave", BLACKFLOW_SCOUT_CLOSE):
            grid_zone = map_zone["id"]
            grid_node = current["module"]["gridZone"]["zones"][grid_zone]["nodes"][node_id]
            delta["module"] = {"gridZone": {"zones": {grid_zone: {"nodes": {
                node_id: grid_node.copy(),
            }}}}}
        else:
            return
        self.response["items"] = []
        return self.movement_response(deleted=deleted)

    def rlv2_selectChoice(self):
        if not self.has_blackflow_route():
            return super().rlv2_selectChoice()
        current = self.player_data["rlv2"]["current"]
        pending = opening_roguelike_pending(current, "SCENE")
        choice_id = self.request_json.get("choice")
        scene_id = pending["content"]["scene"]["id"] if pending is not None else None
        if self.select_blackflow_event(current, pending, choice_id):
            if self.replay_delta is not None or self.response.get("result") == 1:
                return self.movement_response()
            return
        if self.current_blackflow_sun() is not None:
            if replay := self.replay_blackflow_sun_choice(current, pending, choice_id):
                return replay
            if scene_id in SUN_FINAL_SCENES or scene_id in SUN_BUTTON_SCENES:
                return self.select_blackflow_sun_scene(current, scene_id, choice_id)
            if choice_id in SUN_PRAYER_CHOICES:
                self.unavailable_theme_action()
                return self.movement_response()
        replay = self.replay_blackflow_choice(current, pending, choice_id)
        if replay is not None:
            return replay

        choices = BLACKFLOW_SCENES.get(scene_id)
        if choices is None and choice_id not in BLACKFLOW_CHOICES:
            return super().rlv2_selectChoice()
        if choices is None or choice_id not in choices or (
            scene_id in BLACKFLOW_SCOUT_CHOICES and (
                not self.current_blackflow_expedition() or self.has_sun_prayer(current)
            )
        ):
            self.response.update(result=1, error="Unavailable Integrated Strategies choice")
            return
        self.response["items"] = []
        player = current["player"]
        if choice_id == BLACKFLOW_SCOUT_REST:
            item = {"id": "rogue_6_population", "count": 2, "type": "POPULATION"}
            apply_run_resource(player["property"], item["type"], item["count"])
            self.response["items"] = [item]
            record_opening_roguelike_fact(
                self.player_data, "item_gain", itemId=item["id"], count=item["count"], source="scene",
            )
        if choice_id in self.blackflow_unavailable_choices(current, scene_id):
            return self.unavailable_theme_action()
        if not pending["content"]["scene"]["choices"][choice_id]:
            return self.unavailable_theme_action()
        receipt = self.resolve_blackflow_event(current, scene_id, choice_id)
        if receipt is None:
            return self.unavailable_theme_action()
        self.record_node_fact("choice_resolve", sceneId=scene_id, choiceId=choice_id, **receipt)
        if choice_id == EXPEDITION_CHOICE:
            player["pending"] = [blackflow_expedition_pending(), *player["pending"].copy()]
            return
        choice = opening_roguelike_theme(self.theme_id)["choices"][choice_id]
        if next_scene := choice["nextSceneId"]:
            player["pending"] = [blackflow_choice_pending(next_scene)]
            return

        player["state"] = "WAIT_MOVE"
        player["pending"] = []
        if choice_id == BLACKFLOW_ALT_CHOICE:
            node = self.get_current_node()
            node["stage"] = BLACKFLOW_ALT_STAGE
            node["type"] = self.get_node_type_int(self.theme_id, self.NodeType.BOSS_BATTLE)
            node["next"] = []
            del node["realContent"]
            player["toEnding"] = BLACKFLOW_ALT_ENDING
            player["chgEnding"] = true
            self.player_data.extra_save.save_obj[RUN_PROGRESS]["awaiting_battle"] = True
        else:
            record_opening_roguelike_visit(self.player_data)
            self.leave_node()
            if scene_id == "scene_ro6_end2_1" and self.get_current_node()["type"] == BLACKFLOW_STORY_HIDDEN:
                zone = current["map"]["zones"][str(player["cursor"]["zone"])]
                grid = current["module"]["gridZone"]["zones"][zone["id"]]
                grid["nodes"][self.get_current_node()["index"]]["state"] = 1

    def current_blackflow_expedition(self):
        return self.player_data.extra_save.save_obj.get(RUN_PROGRESS, {}).get(BLACKFLOW_EXPEDITION)

    def restore_blackflow_expedition_exit(self, current):
        sun = self.current_blackflow_sun()
        if sun is None or sun["phase"] != "offered":
            return None
        cursor = current["player"]["cursor"]
        zone = current["map"]["zones"][str(cursor["zone"])]
        for node_id, node in zone["nodes"]:
            if (
                "zone_end" in node and "realContent" in node
                and node["realContent"]["scene"] in SUN_FINAL_SCENES
            ):
                node["type"] = self.get_node_type_int(self.theme_id, self.NodeType.SHOP)
                del node["realContent"]
                return node_id

    def rlv2_expeditionChoice(self):
        route = self.current_blackflow_expedition()
        current = self.player_data["rlv2"]["current"]
        player = current["player"]
        troop = current["troop"]
        choice = self.request_json.get("choice")
        leave = self.request_json.get("leave", False)
        scene = opening_roguelike_pending(current, "SCENE")
        cursor = player["cursor"]
        if (
            route and route["phase"] == "away" and choice == route["charInstId"] and not leave
            and scene is not None and scene["content"]["scene"]["id"] == "scene_ro6_scout_3"
        ):
            self.replay_player_pending(player, cursor["position"].copy())
            delta = self.replay_delta["rlv2"]["current"]
            delta["troop"] = {"expedition": troop["expedition"].copy()}
            if exit_id := route.get("sunExitNodeId"):
                zone_key = str(cursor["zone"])
                exit_node = current["map"]["zones"][zone_key]["nodes"][exit_id]
                delta["map"] = {"zones": {zone_key: {"nodes": {exit_id: copy_mission_state(exit_node)}}}}
                return self.movement_response(deleted={"rlv2": {"current": {"map": {"zones": {
                    zone_key: {"nodes": {exit_id: ["realContent"]}},
                }}}}})
            return self.movement_response()

        pending = opening_roguelike_pending(current, "EXPEDITION")
        if (
            not route or route["phase"] != "offered" or pending is None
            or pending["content"]["expedition"]["_choiceId"] != EXPEDITION_CHOICE
        ):
            self.response.update(result=1, error="Unavailable Integrated Strategies expedition")
            return
        if leave or choice in (None, ""):
            player["pending"] = [blackflow_choice_pending(BLACKFLOW_SCOUT)]
            return

        floor = cursor["zone"] - self.get_zone_idx(0) + 1
        node = self.get_current_node()
        if "realContent" not in node or node["realContent"]["scene"] != BLACKFLOW_SCOUT:
            self.response.update(result=1, error="Unavailable Integrated Strategies expedition")
            return
        recruited = {inst for inst, char in troop["chars"] if char["type"] in ("NORMAL", "FREE")}
        away = troop["expedition"].copy()
        departure = blackflow_expedition_depart(
            route, floor=floor, node_id=node["index"], choice=choice, leave=leave,
            recruited_ids=recruited, away_ids=away,
        )
        if departure is None:
            self.response.update(result=1, error="Unavailable Integrated Strategies expedition")
            return

        if exit_id := self.restore_blackflow_expedition_exit(current):
            departure["sunExitNodeId"] = exit_id
        self.player_data.extra_save.save_obj[RUN_PROGRESS][BLACKFLOW_EXPEDITION] = departure
        troop["expedition"] = [*away, departure["charInstId"]]
        self.record_node_fact("expedition_depart", charInstId=departure["charInstId"])
        follow_up = opening_roguelike_theme(self.theme_id)["choices"][EXPEDITION_CHOICE]["nextSceneId"]
        player["pending"] = [blackflow_choice_pending(follow_up)]

    def return_blackflow_expedition(self, current, floor):
        result = blackflow_expedition_return(self.current_blackflow_expedition(), floor=floor)
        if result is None:
            return
        troop = current["troop"]
        actor = result["charInstId"]
        relic_id = result["relicId"]
        relic_slot = self.add_run_relic(relic_id)
        hope_id = opening_roguelike_theme(self.theme_id)["gameConst"]["populationItemId"]
        apply_run_resource(current["player"]["property"], "POPULATION", result["hope"])
        troop["expedition"] = [inst for _, inst in troop["expedition"] if inst != actor]
        troop["expeditionReturn"] = {
            "char": [{"instId": actor, "isUpgrade": false, "isCure": false, "isCandle": false}],
            "rewards": [
                {"id": hope_id, "count": result["hope"], "instId": ""},
                {"id": relic_id, "count": 1, "instId": relic_slot},
            ],
        }
        troop["hasExpeditionReturn"] = true
        self.player_data.extra_save.save_obj[RUN_PROGRESS][BLACKFLOW_EXPEDITION] = result
        record_opening_roguelike_fact(self.player_data, "expedition_return", floor=floor, charInstId=actor)
        record_opening_roguelike_fact(
            self.player_data, "item_gain", itemId=hope_id, count=result["hope"], source="expedition",
        )
        record_opening_roguelike_fact(
            self.player_data, "item_gain", itemId=relic_id, count=1, source="expedition",
        )

    def rlv2_confirmExpeditonReturn(self):
        route = self.current_blackflow_expedition()
        if not route or route["phase"] != "returned":
            self.response.update(result=1, error="Unavailable Integrated Strategies expedition")
            return
        troop = self.player_data["rlv2"]["current"]["troop"]
        if troop["hasExpeditionReturn"]:
            troop["expeditionReturn"] = null
            troop["hasExpeditionReturn"] = false
            return
        if (
            troop["hasExpeditionReturn"] is not false or "expeditionReturn" not in troop
            or troop["expeditionReturn"] is not null
        ):
            return
        actor = route.get("charInstId")
        if not isinstance(actor, str) or not actor:
            return
        run = self.player_data.extra_save.save_obj[RUN_PROGRESS]
        returns = [fact for fact in run.get("facts", ()) if fact.get("kind") == "expedition_return"]
        if len(returns) != 1 or returns[0].get("charInstId") != actor:
            return
        self.replay_delta = {"rlv2": {"current": {"troop": {
            "expeditionReturn": null, "hasExpeditionReturn": false,
        }}}}
        return super().movement_response()

    def blackflow_sun_battle_binding(self, current, stage_id):
        route = self.current_blackflow_sun()
        cursor = current["player"]["cursor"]
        if (
            route is None or self.logical_floor(cursor["zone"]) != 3
            or cursor["position"] is None or not self.has_sun_prayer(current)
            or has_route_relic(current, sun_route.PACT_RELIC)
        ):
            return None
        node = self.get_current_node()
        position = cursor["position"].copy()
        if (
            stage_id == sun_route.ISLAND_BATTLE_STAGE and route["phase"] == "prayer"
            and position == {"x": 2, "y": -2}
        ):
            role = "islandBattle"
        elif (
            stage_id == sun_route.ASH_PIT_STAGE and route["phase"] == "ashPit"
            and position == {"x": 3, "y": -2} and route["ashNodeId"] == node["index"]
        ):
            role = "ashPit"
        else:
            return None
        return {"floor": 3, "nodeId": node["index"], "stageId": stage_id, "role": role}

    def read_opening_battle_result(self, current, pending, stage_id):
        if self.blackflow_sun_battle_binding(current, stage_id) is None:
            return super().read_opening_battle_result(current, pending, stage_id)
        seed = pending["content"]["battle"]["seed"]
        return opening_roguelike_battle_result(self.player_data, self.request_json, stage_id, sun_seed=seed), None

    def accepted_battle_route_reward(self, current, stage_id, result, reward):
        self.clear_blackflow_weather(current, stage_id, result, reward)
        progress = self.player_data.extra_save.save_obj[RUN_PROGRESS]
        if BLACKFLOW_RESIDENTS in progress:
            location = self.blackflow_resident_location(current, stage_id)
            plan = accept_resident_battle(progress, **location, won=result[0], report_id=result[3])
            if plan is not None:
                for node_id, stage in plan["remove"].items():
                    self.remove_blackflow_resident_marker(current, location["zone_index"], node_id, stage)
                if (fact := plan["fact"]) is not None:
                    record_opening_roguelike_fact(
                        self.player_data, fact["kind"], zoneIndex=fact["zoneIndex"],
                        nodeId=fact["nodeId"], reportId=fact["reportId"],
                    )
        if (binding := self.blackflow_sun_battle_binding(current, stage_id)) is None:
            return None
        won, _, _, report_id, observation = result
        fact = {
            "floor": binding["floor"], "nodeId": binding["nodeId"], "stageId": stage_id,
            "won": won, "reportId": report_id, "observation": observation,
        }
        plan = sun_route.blackflow_sun_after_battle(
            self.current_blackflow_sun(), binding=binding, accepted_battle=fact,
            relic_ids=(item["id"] for _, item in current["inventory"]["relic"]),
        )
        if plan is not None:
            self.player_data.extra_save.save_obj[RUN_PROGRESS][sun_route.BLACKFLOW_SUN] = plan["route"]
            return plan["rewardRelicId"]

    def accept_opening_battle_reward(self, current, reward):
        route = self.current_blackflow_sun()
        if route is None or reward["id"] != sun_route.PACT_RELIC:
            return super().accept_opening_battle_reward(current, reward)
        cursor = current["player"]["cursor"]
        node = self.get_current_node()
        if (
            route["phase"] != "resolved" or route.get("pactClaimed")
            or not route.get("reportId") or self.logical_floor(cursor["zone"]) != 3
            or node["pos"].copy() != {"x": 3, "y": -2}
            or "stage" not in node or node["stage"] != sun_route.ASH_PIT_STAGE
        ):
            return False
        route["pactClaimed"] = True
        return True

    def get_unkeep_buff(self):
        buffs = super().get_unkeep_buff()
        if self.has_blackflow_route():
            effects = self.blackflow_battle_passives(self.player_data["rlv2"]["current"])
            if effects:
                buffs.extend(effects["buffs"])
        route = self.current_blackflow_sun()
        if route is None:
            return buffs
        current = self.player_data["rlv2"]["current"]
        if route.get("pactClaimed") and has_route_relic(current, sun_route.PACT_RELIC):
            item = sun_route.PACT_RELIC
            keys = ("level_hidden_group_disable",)
        elif self.has_sun_prayer(current):
            item = sun_route.PRAYER_RELIC
            keys = ("level_hidden_group_enable",)
        else:
            return buffs
        theme = opening_roguelike_theme(self.theme_id)
        buffs.extend(buff.copy() for _, buff in theme["relics"][item]["buffs"] if buff["key"] in keys)
        return buffs

    def replay_blackflow_ending_floor(self, current, progress):
        destination = blackflow_ending_destination(progress)
        zone = current["player"]["cursor"]["zone"]
        if (
            destination is not None and zone == self.get_zone_idx(BLACKFLOW_ENDING_FLOOR - 1)
            and current["map"]["zones"][str(zone)]["id"] == destination["zoneId"]
        ):
            return self.replay_blackflow_floor_arrival(current)

    def blackflow_finale_battle_fact_index(self, facts, relic_ids):
        end = len(facts)
        claimed = set()
        # Claiming either reward group can append one fact after the accepted boss win.
        while end and facts[end - 1].get("kind") == "item_gain":
            gain = facts[end - 1]
            item_id, count = gain.get("itemId"), gain.get("count")
            if gain.get("source") != "battle" or not isinstance(item_id, str) or type(count) is not int:
                return
            kind = "GOLD" if item_id == "rogue_6_gold" else "RELIC"
            if kind in claimed:
                return
            if kind == "GOLD":
                if count != 8:
                    return
            else:
                theme = opening_roguelike_theme(self.theme_id)
                items, relics = theme["items"], theme["relics"]
                if (
                    count != 1 or relic_ids.count(item_id) != 1 or item_id not in items or items[item_id]["type"] != "RELIC"
                    or item_id not in relics or any(buff["key"] == "immediate_reward" for _, buff in relics[item_id]["buffs"])
                ):
                    return
            claimed.add(kind)
            end -= 1
        if end:
            return end - 1

    def replay_blackflow_finale_reward(self, current, progress):
        if self.request_json != {}:
            return
        game = current["game"].copy()
        player = current["player"]
        cursor = player["cursor"].copy()
        if (
            game.get("mode") != "NORMAL" or game.get("predefined", "") is not None
            or progress.get(BLACKFLOW_RULES, {}).get("layoutVersion") != 2
            or cursor.get("position") is None or "state" not in player or player["state"] != "PENDING"
            or "toEnding" not in player
        ):
            return
        marker = progress[BLACKFLOW_ENDINGS]
        ending = player["toEnding"]
        if marker is None and ending in (BLACKFLOW_DEFAULT_ENDING, BLACKFLOW_ALT_ENDING):
            floor = BLACKFLOW_ENDING_FLOOR - 1
            zone_id = "zone_5"
            if ending == BLACKFLOW_DEFAULT_ENDING:
                stage_id, fixed_node_id = BLACKFLOW_DEFAULT_STAGE, "400"
            else:
                stage_id, fixed_node_id = BLACKFLOW_ALT_STAGE, None
        elif marker in (EXPEDITION_RELIC, sun_route.PACT_RELIC):
            destination = BLACKFLOW_ENDING_DESTINATIONS[marker]
            if ending != destination["endingId"]:
                return
            floor = BLACKFLOW_ENDING_FLOOR
            zone_id, stage_id = destination["zoneId"], destination["stageId"]
            fixed_node_id = "400" if marker == EXPEDITION_RELIC else "401"
        else:
            return
        zone_index = self.get_zone_idx(floor - 1)
        if cursor.get("zone") != zone_index:
            return
        pending = player["pending"].copy()
        if len(pending) != 1 or pending[0].get("type") != "GAME_SETTLE":
            return
        content = pending[0].get("content")
        if not isinstance(content, dict) or content.get("success") != 1:
            return
        result = content.get("result")
        if not isinstance(result, dict):
            return
        brief, record = result.get("brief"), result.get("record")
        if not isinstance(brief, dict) or not isinstance(record, dict):
            return
        start, end = game.get("start"), brief.get("endTs")
        if (
            brief.get("success") != 1 or brief.get("over") is not True
            or (brief.get("ending"), brief.get("level"), brief.get("endZoneId")) != (ending, floor, zone_id)
            or (brief.get("theme"), brief.get("mode"), brief.get("modeGrade"), brief.get("predefined", ""))
            != (self.theme_id, game["mode"], game.get("modeGrade"), None)
            or type(start) is not int or type(end) is not int or brief.get("startTs") != start or end < start
            or record.get("cntZone") != floor or record.get("cntPassEnding") != 1
        ):
            return
        zones = current["map"]["zones"]
        zone_key = str(zone_index)
        if zone_key not in zones:
            return
        zone = zones[zone_key]
        position = cursor["position"]
        node_id = self.get_node_idx(position["x"], position["y"])
        if (
            zone["id"] != zone_id or (fixed_node_id is not None and node_id != fixed_node_id)
            or node_id not in zone["nodes"]
        ):
            return
        node = zone["nodes"][node_id]
        if self.node_stage(node) != stage_id:
            return
        relic_ids = [item["id"] for item in current["inventory"]["relic"].copy().values()]
        if marker is None and BLACKFLOW_ENDING_DESTINATIONS.keys() & set(relic_ids):
            return
        if marker == sun_route.PACT_RELIC:
            sun = progress.get(sun_route.BLACKFLOW_SUN, {})
            if (
                EXPEDITION_RELIC in relic_ids or not isinstance(sun, dict) or sun.get("phase") != "resolved"
                or sun.get("pactClaimed") is not True or not isinstance(sun.get("reportId"), str)
                or not sun["reportId"]
            ):
                return
        recorded_relics = record.get("relicList")
        end_property = brief.get("endProperty")
        gold = player["property"]["gold"]
        if (
            (marker is not None and marker not in relic_ids)
            or any(item_id.startswith("rogue_6_chimera_weaken_") for item_id in relic_ids)
            or not isinstance(recorded_relics, list) or any(not isinstance(item_id, str) for item_id in recorded_relics)
            or sorted(relic_ids) != sorted(recorded_relics)
            or not isinstance(end_property, dict) or type(end_property.get("gold")) is not int
            or end_property["gold"] != gold
        ):
            return
        facts = progress.get("facts", ())
        reports = progress.get("acceptedBattleReports", ())
        if not reports or not reports[-1]:
            return
        finish_index = self.blackflow_finale_battle_fact_index(facts, relic_ids)
        if finish_index is None:
            return
        finished = facts[finish_index]
        location = floor, zone_index, node_id
        if (
            finished.get("kind") != "battle_finish" or finished.get("won") is not True
            or finished.get("reportId") != reports[-1] or finished.get("stageId") != stage_id
            or (finished.get("floor"), finished.get("zoneIndex"), finished.get("nodeId")) != location
        ):
            return
        if ending == BLACKFLOW_ALT_ENDING:
            # Both story choices belong to the converted node, even when it was unmarked.
            if finish_index < 2:
                return
            choices = [
                (fact.get("kind"), fact.get("sceneId"), fact.get("choiceId"))
                for fact in facts[finish_index - 2:finish_index]
                if (fact.get("floor"), fact.get("zoneIndex"), fact.get("nodeId")) == location
            ]
            if choices != [
                ("choice_resolve", BLACKFLOW_SCENE, "choice_ro6_end2_1"),
                ("choice_resolve", "scene_ro6_end2_2", BLACKFLOW_ALT_CHOICE),
            ]:
                return
        self.replay_delta = {"rlv2": {"current": {"player": {
            "state": player["state"], "pending": pending, "toEnding": player["toEnding"],
        }}}}
        return super().movement_response()

    def replay_blackflow_floor_arrival(self, current):
        player = current["player"]
        cursor = player["cursor"]
        zone = cursor["zone"]
        position = cursor["position"]
        trace = player["trace"]
        if (
            player["state"] != "WAIT_MOVE" or len(player["pending"])
            or position is None or position.copy() != {"x": 0, "y": 0}
            or not len(trace) or trace[-1]["zone"] != zone - 1
        ):
            return

        map_zones = current["map"]["zones"]
        map_zone = map_zones[str(zone)]
        previous = trace[-1]
        previous_zone_id = map_zones[str(previous["zone"])]["id"]
        previous_pos = previous["position"]
        node_id = self.get_node_idx(previous_pos["x"], previous_pos["y"])
        grid = current["module"]["gridZone"]
        grid_zones = grid["zones"]
        cleared_node = grid_zones[previous_zone_id]["nodes"][node_id]

        self.replay_player_pending(player, position.copy())
        delta = self.replay_delta["rlv2"]["current"]
        delta["player"].update(toEnding=player["toEnding"], chgEnding=player["chgEnding"])
        delta["map"] = {"zones": {str(zone): map_zone.copy()}}
        delta["module"] = {"gridZone": {
            "stepRemain": grid["stepRemain"], "needConfirmStepZero": grid["needConfirmStepZero"],
            "zones": {
                map_zone["id"]: grid_zones[map_zone["id"]].copy(),
                previous_zone_id: {"nodes": {node_id: cleared_node.copy()}},
            },
        }}
        if "weather" in current["module"]:
            delta["module"]["weather"] = copy_mission_state(current["module"]["weather"])
            self.delete_lapsed_weather_area(current)
        if not self.replay_blackflow_scrap(delta):
            self.replay_pioneer_scrap(current, delta)
        self.replay_zone_employed(current, delta)
        return True

    def replay_blackflow_scrap(self, delta, *, snapshot=None):
        scrap = current_blackflow_scrap(self.player_data) if snapshot is None else snapshot
        if scrap is None:
            return False
        progress = blackflow_scrap_progress(self.player_data)
        if progress.get("vehiclePool") != 2:
            return False
        module = delta["module"]
        if "scrap" not in module:
            module["scrap"] = scrap.copy()

        deleted = {}
        # Reconcile monotonic slots without expanding an unbounded saved counter.
        next_number = progress.get("nextNumber")
        if type(next_number) is int and 1 <= next_number <= BLACKFLOW_SCRAP_REPLAY_SLOT_LIMIT + 1:
            inventory = scrap["inventory"]
            allocated = (f"s_{number}" for number in range(1, next_number))
            missing = [slot for slot in allocated if slot not in inventory]
            if missing:
                deleted["inventory"] = missing
        if "instId" not in scrap["activeVehicle"]:
            deleted["activeVehicle"] = ["instId"]
        if deleted:
            if self.vehicle_replay_deleted is None:
                self.vehicle_replay_deleted = {"rlv2": {"current": {"module": {}}}}
            self.vehicle_replay_deleted["rlv2"]["current"]["module"]["scrap"] = deleted
        return True

    def replay_pioneer_scrap(self, current, delta):
        scrap = current_blackflow_scrap(self.player_data)
        if scrap is not None and blackflow_selected_band(current) in PIONEER_BANDS:
            delta["module"]["scrap"] = {
                "inventory": {key: item.copy() for key, item in scrap["inventory"]}, "limit": scrap["limit"],
            }

    def finish_blackflow_hunt_reward(self, current, state, hunt):
        location = self.blackflow_hunt_location(current)
        progress = self.player_data.extra_save.save_obj[RUN_PROGRESS]
        next_steps = BLACKFLOW_STEPS.get(hunt["floor"] + 1)
        marker = None
        ending = None
        if next_steps is None:
            boss = hunt.get("bossStageId")
            if not boss:
                return self.unavailable_theme_action()
            marker = select_blackflow_ending_marker(
                hunt["floor"], boss, (r["id"] for _, r in current["inventory"]["relic"]), progress=progress,
            )
            if marker in BLACKFLOW_ENDING_DESTINATIONS:
                next_steps = BLACKFLOW_ENDING_STEPS
            else:
                ending = opening_roguelike_boss_ending(self.theme_id, boss, current["player"]["toEnding"])
                if not ending:
                    return self.unavailable_theme_action()
        plan = blackflow_hunt_after_reward(hunt, location=location, next_base_steps=next_steps)
        if plan is None:
            return self.unavailable_theme_action()
        badge = next(
            (item for _, item in current["inventory"]["relic"] if item["id"] == plan["relicId"]), None,
        )
        if badge is None:
            self.add_run_relic(plan["relicId"])
        else:
            badge["count"] += 1
        state["encounter"] = plan["hunt"]
        player = current["player"]
        record_opening_roguelike_fact(self.player_data, "hunt_escape", **plan["fact"])
        if ending:
            queue_opening_roguelike_settlement(self.player_data, ending)
            return
        if marker in BLACKFLOW_ENDING_DESTINATIONS:
            progress[BLACKFLOW_ENDINGS] = marker
            player["toEnding"] = BLACKFLOW_ENDING_DESTINATIONS[marker]["endingId"]
            player["chgEnding"] = true
        player["state"] = "WAIT_MOVE"
        player["pending"] = []
        self.leave_node(advance_floor=True, arrival_steps=plan["stepRemain"])
        current["module"]["gridZone"]["stepRemain"] = plan["stepRemain"]

    def replay_blackflow_hunt_departure(self, current, hunt):
        cursor = current["player"]["cursor"]
        if cursor["zone"] != hunt["zoneIndex"] + 1 or not self.replay_blackflow_floor_arrival(current):
            return False
        delta = self.replay_delta["rlv2"]["current"]
        delta["player"]["property"] = current["player"]["property"].copy()
        delta["inventory"] = {"relic": {
            key: item.copy() for key, item in current["inventory"]["relic"]
            if item["id"] == "rogue_6_relic_fight_30"
        }}
        return True

    def replay_blackflow_stronghold_reward(self, current, progress):
        if (
            self.request_json != {} or progress.get(BLACKFLOW_FOG) is not None
            or progress.get(BLACKFLOW_RULES, {}).get("layoutVersion") != 2
        ):
            return
        facts = progress.get("facts", ())
        reports = progress.get("acceptedBattleReports", ())
        if not reports or not reports[-1] or len(facts) < 2:
            return
        end = len(facts)
        gain = facts[-1]
        if gain.get("kind") == "item_gain":
            # The stronghold's single gold group may be claimed before closing its reward.
            if (
                end < 3 or gain.get("source") != "battle" or gain.get("itemId") != "rogue_6_gold"
                or type(gain.get("count")) is not int or gain["count"] != 5
            ):
                return
            end -= 1
        victory, cleared = facts[end - 2:end]
        report_id = reports[-1]
        if (
            victory.get("kind") != "battle_finish" or victory.get("won") is not True
            or victory.get("reportId") != report_id
            or cleared.get("kind") != RESIDENT_STRONGHOLD_CLEAR or cleared.get("reportId") != report_id
        ):
            return

        player = current["player"]
        if "state" not in player or player["state"] != "WAIT_MOVE" or "pending" not in player or player["pending"]:
            return
        if "cursor" not in player:
            return
        cursor = player["cursor"].copy()
        position, zone_index = cursor.get("position"), cursor.get("zone")
        if (
            not isinstance(position, dict) or type(position.get("x")) is not int
            or type(position.get("y")) is not int or type(zone_index) is not int
        ):
            return
        node_id = self.get_node_idx(position["x"], position["y"])
        location = zone_index, node_id
        if (
            (victory.get("zoneIndex"), victory.get("nodeId")) != location
            or (cleared.get("zoneIndex"), cleared.get("nodeId")) != location
            or victory.get("floor") != self.logical_floor(zone_index)
        ):
            return

        zone_key = str(zone_index)
        area = progress.get(BLACKFLOW_RESIDENTS, {}).get("zones", {}).get(zone_key, {})
        resident = area.get(node_id)
        if (
            resident is None or resident.get("phase") != "removed" or resident.get("reportId") != report_id
            or not resident.get("stageId") or resident["stageId"] != victory.get("stageId")
        ):
            return
        if "map" not in current or "zones" not in current["map"]:
            return
        zones = current["map"]["zones"]
        if zone_key not in zones:
            return
        zone = zones[zone_key]
        if "id" not in zone or "nodes" not in zone or node_id not in zone["nodes"]:
            return
        node = zone["nodes"][node_id]
        if "type" not in node or node["type"] != GRID_EMPTY or "stage" in node or "zone_end" in node:
            return
        zone_id = zone["id"]
        if not isinstance(zone_id, str) or "module" not in current or "gridZone" not in current["module"]:
            return
        grid = current["module"]["gridZone"]
        if "zones" not in grid or zone_id not in grid["zones"]:
            return
        grid_zone = grid["zones"][zone_id]
        if "nodes" not in grid_zone or node_id not in grid_zone["nodes"]:
            return
        grid_node = grid_zone["nodes"][node_id].copy()
        content = grid_node.get("content")
        if grid_node.get("state") != 2 or not isinstance(content, dict) or "savage" in content:
            return

        self.replay_delta = {"rlv2": {"current": {
            "player": {"state": player["state"], "pending": player["pending"].copy()},
            "module": {"gridZone": {"zones": {zone_id: {"nodes": {node_id: {"state": grid_node["state"]}}}}}},
        }}}
        deleted = {"rlv2": {"current": {"module": {
            "gridZone": {"zones": {zone_id: {"nodes": {node_id: {"content": ["savage"]}}}}},
        }}}}
        return super().movement_response(deleted=deleted)

    def replay_blackflow_sun_island_reward(self, current, progress):
        if self.request_json != {} or progress.get(BLACKFLOW_RULES, {}).get("layoutVersion") != 2:
            return
        game, player = current["game"].copy(), current["player"]
        if (
            game.get("mode") != "NORMAL" or game.get("modeGrade") != 0 or game.get("predefined", "") is not None
            or "state" not in player or player["state"] != "WAIT_MOVE" or "pending" not in player or player["pending"]
        ):
            return
        zone_index = self.get_zone_idx(2)
        position = {"x": 2, "y": -2}
        cursor = {"zone": zone_index, "position": position}
        if "cursor" not in player or player["cursor"].copy() != cursor:
            return

        facts = progress.get("facts", ())
        reports = progress.get("acceptedBattleReports", ())
        if len(facts) < 4 or not reports or not isinstance(reports[-1], str) or not reports[-1]:
            return
        entered, move, victory, gain = facts[-4:]
        node_id = self.get_node_idx(position["x"], position["y"])
        stage = sun_route.ISLAND_BATTLE_STAGE
        if (
            entered.get("kind") != "node_enter" or entered.get("nodeType") != "BATTLE_NORMAL"
            or move.get("kind") != "scrap_move" or move.get("itemId") != BLACKFLOW_WHEEL
            or victory.get("kind") != "battle_finish" or victory.get("stageId") != stage
            or victory.get("won") is not True or victory.get("reportId") != reports[-1]
            or any((fact.get("floor"), fact.get("zoneIndex"), fact.get("nodeId")) != (3, zone_index, node_id)
                   for fact in (entered, move, victory))
            or gain.get("kind") != "item_gain" or gain.get("source") != "battle"
            or gain.get("itemId") != "rogue_6_gold" or type(gain.get("count")) is not int or gain["count"] != 4
        ):
            return
        landing = progress.get(BLACKFLOW_SCRAP, {}).get("lastLanding", {})
        trace = player["trace"].copy() if "trace" in player else []
        if (
            not move.get("instId") or (move.get("zone"), move.get("destinationId"), move.get("originId"))
            != (zone_index, node_id, self.get_node_idx(2, 0))
            or not landing or landing.get("directBattle") is not True or landing.get("implicit") is not False
            or landing.get("consumed") != [] or len(trace) < 2 or trace[-1] != cursor
            or trace[-2] != {"zone": zone_index, "position": {"x": 2, "y": 0}}
            or landing.get("traceLength") != len(trace)
            or any(landing.get(key) != move.get(key) for key in ("zone", "originId", "destinationId", "instId", "itemId"))
        ):
            return

        zone_id = "zone_3"
        snapshot = current.copy()
        zones = (snapshot.get("map") or {}).get("zones") or {}
        zone = zones.get(str(zone_index)) or {}
        node = (zone.get("nodes") or {}).get(node_id) or {}
        grid = (snapshot.get("module") or {}).get("gridZone") or {}
        grid_zone = (grid.get("zones") or {}).get(zone_id) or {}
        grid_node = (grid_zone.get("nodes") or {}).get(node_id) or {}
        sun = progress.get(sun_route.BLACKFLOW_SUN)
        if (
            grid_node.get("state") != 2 or zone.get("id") != zone_id
            or node.get("index") != node_id or node.get("stage") != stage
            or "zone_end" in node or "type" not in node
            or self.node_type_name(node) != "BATTLE_NORMAL"
            or not isinstance(sun, dict) or sun.get("phase") != "prayer"
        ):
            return
        relics = (snapshot.get("inventory") or {}).get("relic") or {}
        held = {relic.get("id") for relic in relics.values() if isinstance(relic, dict)}
        if sun_route.PRAYER_RELIC not in held or sun_route.PACT_RELIC in held:
            return

        self.replay_player_pending(player, position)
        self.replay_delta["rlv2"]["current"]["module"] = {
            "gridZone": {"zones": {zone_id: {"nodes": {node_id: grid_node}}}},
        }
        return super().movement_response()

    def rlv2_finishBattleReward(self):
        if not self.has_blackflow_route():
            return super().rlv2_finishBattleReward()
        current = self.player_data["rlv2"]["current"]
        progress = self.player_data.extra_save.save_obj[RUN_PROGRESS]
        state = self.blackflow_hunt_state()
        hunt = state.get("encounter") if state is not None else None
        pending = opening_roguelike_pending(current, "BATTLE_REWARD")
        if hunt and hunt["phase"] == "reward_pending":
            if pending is not None:
                return self.finish_blackflow_hunt_reward(current, state, hunt)
            return
        if pending is None and hunt and hunt["phase"] == "escaped":
            if (
                current["player"]["cursor"]["zone"] == hunt["zoneIndex"]
                and opening_roguelike_pending(current, "GAME_SETTLE") is not None
            ):
                self.replay_blackflow_hunt(current)
                self.replay_entry_grants(current)
                return
            if self.replay_blackflow_hunt_departure(current, hunt):
                return
        if pending is not None and BLACKFLOW_RESIDENTS in progress:
            node = self.get_current_node()
            location = self.blackflow_resident_location(current, self.node_stage(node))
            if pending_resident_reward(progress, **location):
                occupied_nonempty = self.blackflow_nonempty_resident(node)
                result = super().rlv2_finishBattleReward()
                if current["player"]["state"] == "WAIT_MOVE" or (
                    occupied_nonempty and opening_roguelike_pending(current, "BATTLE_REWARD") is None
                ):
                    finish_resident_reward(progress, **location)
                    self.remove_blackflow_resident_marker(current, **location)
                    if occupied_nonempty:
                        node["type"] = GRID_EMPTY
                        hosts = progress.get(NODE_HOSTS, {}).get(str(location["zone_index"]), {})
                        hosts.pop(location["node_id"], None)
                return result
        if BLACKFLOW_ENDINGS not in progress:
            return super().rlv2_finishBattleReward()
        if pending is None:
            if (replay := self.replay_blackflow_stronghold_reward(current, progress)) is not None:
                return replay
            if (replay := self.replay_blackflow_finale_reward(current, progress)) is not None:
                return replay
            if (replay := self.replay_blackflow_sun_island_reward(current, progress)) is not None:
                return replay
            return self.replay_blackflow_ending_floor(current, progress)

        player = current["player"]
        floor = player["cursor"]["zone"] - self.get_zone_idx(0) + 1
        stage_id = self.node_stage(self.get_current_node())
        if stage_id is None:
            return super().rlv2_finishBattleReward()
        marker = select_blackflow_ending_marker(
            floor, stage_id,
            (item["id"] for _, item in current["inventory"]["relic"]),
            progress=progress,
        )
        sun = self.current_blackflow_sun()
        if marker not in BLACKFLOW_ENDING_DESTINATIONS or (
            marker == sun_route.PACT_RELIC and sun is not None and not sun.get("pactClaimed")
        ):
            return super().rlv2_finishBattleReward()

        progress[BLACKFLOW_ENDINGS] = marker
        player["toEnding"] = BLACKFLOW_ENDING_DESTINATIONS[marker]["endingId"]
        player["chgEnding"] = true
        player["state"] = "WAIT_MOVE"
        player["pending"] = []
        self.leave_node(advance_floor=True)

    def leave_node(self, *, advance_floor=False, arrival_steps=None):
        current = self.player_data["rlv2"]["current"]
        cursor = current["player"]["cursor"]
        previous_zone = cursor["zone"]
        progress = self.player_data.extra_save.save_obj.get(RUN_PROGRESS, {})
        generated_zones = None
        if blackflow_treasure_enabled(current, progress):
            generated_zones = {key for key, _ in current["map"]["zones"]}
        via_exit = not advance_floor and self.has_blackflow_route() and "zone_end" in self.get_current_node()
        super().leave_node(advance_floor=advance_floor)

        if cursor["position"] is None:
            cursor["position"] = {"x": 0, "y": 0}
        if cursor["zone"] != previous_zone:
            floor = cursor["zone"] - self.get_zone_idx(0) + 1
            progress = self.player_data.extra_save.save_obj.get(RUN_PROGRESS, {})
            apply_blackflow_zone_change(current, progress, previous_zone, via_exit=via_exit)
            scrap = current_blackflow_scrap(self.player_data)
            if scrap is not None:
                expire_zone_vehicles(scrap)
            self.return_blackflow_expedition(current, floor)
            apply_blackflow_goods(current, progress, "zone")
            self.sync_blackflow_weather(current)
            self.grant_pioneer_zone_scrap(current)
            self.enter_blackflow_fog_zone(current)
            self.grant_zone_employed(current)
        self.reveal_blackflow_vision(current)
        zone_key = str(cursor["zone"])
        if generated_zones is not None and cursor["zone"] != previous_zone and zone_key not in generated_zones:
            self.enter_blackflow_treasure_zone(current, zone_key, arrival_steps=arrival_steps)
        self.queue_blackflow_hunt(current)

    def enter_blackflow_treasure_zone(self, current, zone_key, *, arrival_steps=None):
        progress = self.player_data.extra_save.save_obj[RUN_PROGRESS]
        if not blackflow_treasure_enabled(current, progress) or not has_route_relic(current, BLACKFLOW_TREASURE_RELIC):
            return
        zone = current["map"]["zones"][zone_key]
        grid = current["module"]["gridZone"]
        (_, attachment), = opening_roguelike_theme(self.theme_id)["relics"][BLACKFLOW_TREASURE_RELIC]["buffs"]
        node_types = next(row["valueStr"] for _, row in attachment["blackboard"] if row["key"] == "node")
        treasure = place_blackflow_treasure(
            zone["nodes"].copy(), seed=f"{self.procedural_seed()}:{zone_key}", node_type=self.node_type_name,
            allowed_types=set(node_types.split(",")), steps=grid["stepRemain"], arrival_steps=arrival_steps,
        )
        if treasure is not None:
            zone["nodes"][treasure["nodeId"]]["attach"] = [BLACKFLOW_TREASURE_MARK]
            progress.setdefault(BLACKFLOW_TREASURE, {})[zone_key] = treasure

    def get_stage_floor(self, stage_id):
        if self.has_blackflow_route():
            progress = self.player_data.extra_save.save_obj[RUN_PROGRESS]
            hunt = progress.get(BLACKFLOW_HUNT, {}).get("encounter") or {}
            if hunt.get("phase") in ("offered", "active") and hunt["stageId"] == stage_id:
                return hunt["floor"]
            if progress[BLACKFLOW_RULES].get("layoutVersion") == 2:
                if stage_id.endswith("_dlc1"):
                    return self.logical_floor(self.player_data["rlv2"]["current"]["player"]["cursor"]["zone"])
                if stage_id.startswith(("ro6_n_", "ro6_e_")):
                    floor = stage_id.split("_")[2]
                    if floor.isdecimal():
                        return min(int(floor), BLACKFLOW_ENDING_FLOOR)
            destination = blackflow_ending_destination(progress)
            if destination is not None and stage_id == destination["stageId"]:
                return BLACKFLOW_ENDING_FLOOR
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
                    {"key": "selector.profession", "valueStr": "none"},
                ],
            },
            {
                "key": "zone_into_buff",
                "blackboard": [
                    {"key": "buff", "valueStr": "global_buff_normal"},
                    {"key": "key", "valueStr": "enemy_max_hp_down"},
                    {"key": "max_hp", "value": floor_difficulty_rate},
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
                        {"key": "selector.profession", "valueStr": "none"},
                    ],
                },
                {
                    "key": "global_buff_normal",
                    "blackboard": [
                        {"key": "key", "valueStr": "enemy_max_hp_down"},
                        {"key": "max_hp", "value": floor_difficulty_rate},
                        {"key": "selector.profession", "valueStr": "none"},
                    ],
                },
            ]
        return stage_buff_lst


def refresh_opening_blackflow_trade_shop(player_data):
    migrate_blackflow_use_counts(player_data)
    Rlv2Theme6BasicManager(player_data, "rogue_6", {}, {}).refresh_saved_trade_shop()
    if missing_opening_roguelike_run(player_data) or not player_data["rlv2"]["current"]["game"]["theme"]:
        return
    manager = get_rlv2_manager(player_data, {}, {})
    current = player_data["rlv2"]["current"]
    pending = current["player"]["pending"]
    if current["player"]["state"] == "PENDING" and len(pending) and pending[0]["type"] == "SHOP":
        manager.mark_refreshable_shop(current)


def restore_opening_sarkaz_fragment(player_data):
    if missing_opening_roguelike_run(player_data) or player_data["rlv2"]["current"]["game"]["theme"] != "rogue_4":
        return
    Rlv2Theme4BasicManager(player_data, "rogue_4", {}, {}).restore_fragment_module()


def restore_opening_yan_pending(player_data):
    if missing_opening_roguelike_run(player_data) or player_data["rlv2"]["current"]["game"]["theme"] != "rogue_5":
        return
    Rlv2Theme5BasicManager(player_data, "rogue_5", {}, {}).yan_restore_pending()


def clear_opening_replay_seqs(player_data):
    """Forget the request seqnums kept for retry replays; the client restarts its counter at each login."""
    progress = player_data.extra_save.save_obj.get(RUN_PROGRESS, {})
    progress.get(BLACKFLOW_SCRAP, {}).pop("seedReceipts", None)
    for key in (BLACKFLOW_REFRESH, YAN_REFRESH):
        for state in progress.get(key, {}).get("nodes", {}).values():
            state.pop("seq", None)
    redraw = progress.get(STASH_STATE, {}).get("redraw")
    if redraw is not None:
        redraw["seq"] = None


def get_rlv2_manager(player_data, request_json, response):
    theme_id = player_data["rlv2"]["current"]["game"]["theme"]
    if theme_id == "rogue_1":
        return Rlv2Theme1BasicManager(player_data, theme_id, request_json, response)
    if theme_id == "rogue_2":
        return Rlv2Theme2BasicManager(player_data, theme_id, request_json, response)
    if theme_id == "rogue_3":
        return Rlv2Theme3BasicManager(player_data, theme_id, request_json, response)
    if theme_id == "rogue_4":
        return Rlv2Theme4BasicManager(player_data, theme_id, request_json, response)
    if theme_id == "rogue_5":
        return Rlv2Theme5BasicManager(player_data, theme_id, request_json, response)
    if theme_id == "rogue_6":
        return Rlv2Theme6BasicManager(player_data, theme_id, request_json, response)
    return Rlv2BasicManager(player_data, theme_id, request_json, response)


def missing_opening_roguelike_run(player_data):
    if not player_data.is_opening:
        return False
    rogue = player_data["rlv2"]
    return "current" not in rogue or not rogue["current"]["game"]


@router.post("/rlv2/createGame")
@player_data_decorator
async def rlv2_createGame(player_data, request: Request):
    request_json = await request.json()
    response = {}
    if player_data.is_opening:
        if not opening_roguelike_available(player_data):
            return {"result": 1, "error": "Integrated Strategies is locked"}
        initialize_opening_roguelike(player_data)
        game = player_data["rlv2"]["current"]["game"]
        if game is not None and game["theme"]:
            return {"result": 1, "error": "Settle the active Integrated Strategies run first"}

    mode = request_json["mode"]
    if mode in (MONTH_TEAM, "CHALLENGE") and not player_data.is_opening:
        return Response(status_code=404)

    theme_id = request_json["theme"]
    if player_data.is_opening:
        theme = opening_roguelike_theme(theme_id)
        grade = request_json["modeGrade"]
        predefined_id = request_json.get("predefinedId")
        if predefined_id in (SAMI_MERCHANT, SAMI_TRAVELER) and mode != "CHALLENGE":
            return {"result": 1, "error": "Unknown or unsupported Integrated Strategies investigation"}
        if mode == "CHALLENGE":
            if theme is None or opening_challenge_init(theme, grade, predefined_id) is None:
                return {"result": 1, "error": "Unknown or unsupported Integrated Strategies investigation"}
        else:
            if theme is None:
                return {"result": 1, "error": "Unknown Integrated Strategies theme or difficulty"}
            init = (
                opening_month_team_init(theme, predefined_id, grade)
                if mode == MONTH_TEAM else opening_roguelike_init(theme, mode, grade)
            )
            if init is None:
                return {"result": 1, "error": "Unknown Integrated Strategies theme or difficulty"}
        progress = player_data["rlv2"]["outer"][theme_id]
        if not opening_roguelike_grade_available(progress, mode, grade):
            return {"result": 1, "error": "Integrated Strategies difficulty is locked"}
        if mode == "CHALLENGE" and not opening_challenge_is_unlocked(progress, predefined_id):
            return {"result": 1, "error": "Integrated Strategies investigation prerequisite is locked"}
        if mode == MONTH_TEAM:
            if predefined_id not in progress["monthTeam"]["valid"].copy():
                return {"result": 1, "error": "Integrated Strategies monthly team is not open"}
            if opening_month_team_relic(theme_id, predefined_id) not in theme["relics"]:
                return {"result": 1, "error": "Integrated Strategies monthly team preset is unverified"}
        begin_opening_roguelike_progress(player_data)
    player_data["rlv2"]["current"]["game"] = {"theme": theme_id}

    rlv2_manager = get_rlv2_manager(player_data, request_json, response)

    rlv2_manager.rlv2_createGame()
    if player_data.is_opening:
        start_opening_roguelike_month_missions(
            player_data,
            player_data["rlv2"]["current"]["game"],
            player_data.extra_save.save_obj[RUN_PROGRESS],
        )

    return response


@router.post("/rlv2/giveUpGame")
@player_data_decorator
async def rlv2_giveUpGame(player_data, request: Request):
    request_json = await request.json()
    if player_data.is_opening:
        rogue = player_data["rlv2"]
        if "current" not in rogue or not rogue["current"]["game"] or not rogue["current"]["game"]["theme"]:
            return {"result": "ok"}
    response = {"result": "ok"}

    rlv2_manager = get_rlv2_manager(player_data, request_json, response)

    rlv2_manager.rlv2_giveUpGame()

    return response


@router.post("/rlv2/gameSettle")
@player_data_decorator
async def rlv2_gameSettle(player_data, request: Request):
    if not player_data.is_opening:
        return Response(status_code=404)
    if not opening_roguelike_available(player_data):
        return {"result": 1, "error": "Integrated Strategies is locked"}
    initialize_opening_roguelike(player_data)
    return settle_opening_roguelike(player_data)


@router.post("/rlv2/battlePass/getReward")
@player_data_decorator
async def rlv2_battlePass_getReward(player_data, request: Request):
    if not player_data.is_opening:
        return Response(status_code=404)
    if not opening_roguelike_available(player_data):
        return {"items": []}
    initialize_opening_roguelike(player_data)
    payload = await request.json()
    return claim_opening_roguelike_rewards(player_data, payload["theme"], payload.get("rewards", ()))


@router.post("/rlv2/battlePass/buyReward")
@player_data_decorator
async def rlv2_battlePass_buyReward(player_data, request: Request):
    if not player_data.is_opening:
        return Response(status_code=404)
    if not opening_roguelike_available(player_data):
        return {"items": []}
    initialize_opening_roguelike(player_data)
    payload = await request.json()
    return claim_opening_roguelike_rewards(
        player_data, payload["theme"], [payload["reward"]], payload["cost"]
    )


@router.post("/rlv2/chooseInitialRelic")
@player_data_decorator
async def rlv2_chooseInitialRelic(player_data, request: Request):
    request_json = await request.json()
    response = {}

    rlv2_manager = get_rlv2_manager(player_data, request_json, response)

    rlv2_manager.rlv2_chooseInitialRelic()

    return response


@router.post("/rlv2/chooseInitialRecruitSet")
@player_data_decorator
async def rlv2_chooseInitialRecruitSet(player_data, request: Request):
    request_json = await request.json()
    response = {}

    rlv2_manager = get_rlv2_manager(player_data, request_json, response)

    rlv2_manager.rlv2_chooseInitialRecruitSet()

    return response


@router.post("/rlv2/finishEvent")
@player_data_decorator
async def rlv2_finishEvent(player_data, request: Request):
    request_json = await request.json()
    response = {}

    rlv2_manager = get_rlv2_manager(player_data, request_json, response)

    rlv2_manager.rlv2_finishEvent()

    return response


@router.post("/rlv2/moveTo")
@player_data_decorator
async def rlv2_moveTo(player_data, request: Request):
    request_json = await request.json()
    response = {}

    rlv2_manager = get_rlv2_manager(player_data, request_json, response)

    rlv2_manager.rlv2_moveTo()
    if isinstance(rlv2_manager, Rlv2Theme6BasicManager):
        await rlv2_manager.save_restored_trade_shop_on_replay()

    return rlv2_manager.movement_response()


@router.post("/rlv2/shopAction")
@player_data_decorator
async def rlv2_shopAction(player_data, request: Request):
    request_json = await request.json()
    response = {}
    recycle = request_json.get("recycle")
    if recycle not in (None, []):
        if player_data.is_opening and not missing_opening_roguelike_run(player_data):
            manager = get_rlv2_manager(player_data, request_json, response)
            if isinstance(manager, Rlv2Theme6BasicManager):
                sale = manager.sell_opening_scrap(recycle)
                if sale is not None:
                    return sale
        return {"result": 1, "error": "Unavailable Blackflow scrap sale"}

    rlv2_manager = get_rlv2_manager(player_data, request_json, response)
    if isinstance(rlv2_manager, Rlv2Theme6BasicManager):
        if (replay := rlv2_manager.replay_blackflow_small_gift_purchase()) is not None:
            return replay
        if (replay := rlv2_manager.replay_blackflow_sold_purchase()) is not None:
            return replay

    rlv2_manager.rlv2_shopAction()
    if rlv2_manager.replay_delta:
        return rlv2_manager.movement_response()

    return response


@router.post("/rlv2/refreshShop")
@player_data_decorator
async def rlv2_refreshShop(player_data, request: Request):
    if not player_data.is_opening or missing_opening_roguelike_run(player_data):
        return {"result": 1, "error": "Unavailable shop refresh"}
    response = {}
    manager = get_rlv2_manager(player_data, {}, response)
    manager.rlv2_refreshShop(request.headers.get("seqnum"))
    return manager.movement_response()


@router.post("/rlv2/scrap/identify")
@player_data_decorator
async def rlv2_scrap_identify(player_data, request: Request):
    if not player_data.is_opening or missing_opening_roguelike_run(player_data):
        return {"result": 1, "error": "Unavailable Blackflow seed shop"}
    current = player_data["rlv2"]["current"]
    if current["game"]["theme"] != "rogue_6" or current["player"]["cursor"]["position"] is None:
        return {"result": 1, "error": "Unavailable Blackflow seed shop"}
    payload = await request.json()
    manager = Rlv2Theme6BasicManager(player_data, "rogue_6", payload, {})
    run = player_data.extra_save.save_obj[RUN_PROGRESS]
    record = player_data["rlv2"]["outer"]["rogue_6"]["record"]
    result = identify_at_blackflow_scrap_shop(
        current, run, payload.get("count"), node_id=manager.get_current_node()["index"],
        seq=request.headers.get("seqnum"), record=record,
    )
    if result is None:
        return {"result": 1, "error": "Unavailable Blackflow seed request"}
    if result["replayed"]:
        manager.replay_delta = {"rlv2": {"current": {"player": {}}, "outer": {"rogue_6": {"record": record.copy()}}}}
        manager.replay_entry_grants(current)
        manager.response.update(result["response"])
        deleted = {"rlv2": {"current": {"module": {"scrap": {"inventory": result["spent"]}}}}}
        return manager.movement_response(deleted=deleted)
    manager.record_node_fact("seed_identify", count=len(result["spent"]))
    manager.refresh_trade_recycle_goods(current, current["module"]["scrap"])
    return result["response"]


@router.post("/rlv2/scrap/changeVehicle")
@player_data_decorator
async def rlv2_changeScrapVehicle(player_data, request: Request):
    return change_blackflow_vehicle(player_data, await request.json())


@router.post("/rlv2/scrap/loseScrap")
@player_data_decorator
async def rlv2_loseScrap(player_data, request: Request):
    payload = await request.json()
    manager = Rlv2Theme6BasicManager(player_data, "rogue_6", payload, {})
    return discard_blackflow_scrap(player_data, payload, manager.refresh_trade_recycle_goods)


@router.post("/rlv2/moveAndBattleStart")
@player_data_decorator
async def rlv2_moveAndBattleStart(player_data, request: Request):
    request_json = await request.json()
    response = {}

    rlv2_manager = get_rlv2_manager(player_data, request_json, response)

    rlv2_manager.rlv2_moveAndBattleStart()

    return rlv2_manager.movement_response()


@router.post("/rlv2/battleFinish")
@player_data_decorator
async def rlv2_battleFinish(player_data, request: Request):
    if missing_opening_roguelike_run(player_data):
        return {}
    request_json = await request.json()
    response = {}

    if "data" in request_json:
        log_battle_log_if_necessary(player_data, request_json["data"])

    rlv2_manager = get_rlv2_manager(player_data, request_json, response)

    rlv2_manager.rlv2_battleFinish()

    return rlv2_manager.movement_response()


@router.post("/rlv2/finishBattleReward")
@player_data_decorator
async def rlv2_finishBattleReward(player_data, request: Request):
    if missing_opening_roguelike_run(player_data):
        return {}
    request_json = await request.json()
    response = {}

    rlv2_manager = get_rlv2_manager(player_data, request_json, response)

    replay = rlv2_manager.rlv2_finishBattleReward()

    return replay if isinstance(replay, JSONResponse) else rlv2_manager.movement_response()


@router.post("/rlv2/chooseBattleReward")
@player_data_decorator
async def rlv2_chooseBattleReward(player_data, request: Request):
    if not player_data.is_opening or not opening_roguelike_available(player_data):
        return {"result": 1, "error": "Integrated Strategies is locked"}
    game = player_data["rlv2"]["current"]["game"]
    if game is None or not game["theme"]:
        return {}
    response = {}
    manager = get_rlv2_manager(player_data, await request.json(), response)
    known = manager.recruit_slots()
    manager.rlv2_chooseBattleReward()
    manager.surface_new_tickets(known, "BATTLE_REWARD")
    return response


@router.post("/rlv2/activeRecruitTicket")
@player_data_decorator
async def rlv2_activeRecruitTicket(player_data, request: Request):
    if not player_data.is_opening or not opening_roguelike_available(player_data):
        return {"result": 1, "error": "Integrated Strategies is locked"}
    game = player_data["rlv2"]["current"]["game"]
    if game is None or not game["theme"]:
        return {}
    response = {}
    get_rlv2_manager(player_data, await request.json(), response).rlv2_activeRecruitTicket()
    return response


@router.post("/rlv2/getTicketAssistList")
@router.post("/rlv2/recruitAssistChar")
@player_data_decorator
async def rlv2_initialSupport(player_data, request: Request):
    if not player_data.is_opening or missing_opening_roguelike_run(player_data):
        return {"result": 1, "error": "Unavailable initial support recruitment"}
    manager = get_rlv2_manager(player_data, await request.json(), {})
    if not isinstance(manager, Rlv2Theme6BasicManager):
        return {"result": 1, "error": "Unavailable initial support recruitment"}
    return manager.initial_support(recruit=request.url.path == "/rlv2/recruitAssistChar")


@router.post("/rlv2/recruitChar")
@player_data_decorator
async def rlv2_recruitChar(player_data, request: Request):
    request_json = await request.json()
    response = {}

    rlv2_manager = get_rlv2_manager(player_data, request_json, response)

    rlv2_manager.rlv2_recruitChar()

    return response


@router.post("/rlv2/closeRecruitTicket")
@player_data_decorator
async def rlv2_closeRecruitTicket(player_data, request: Request):
    request_json = await request.json()
    response = {}

    rlv2_manager = get_rlv2_manager(player_data, request_json, response)

    rlv2_manager.rlv2_closeRecruitTicket()

    return response


@router.post("/rlv2/selectChoice")
@player_data_decorator
async def rlv2_selectChoice(player_data, request: Request):
    if missing_opening_roguelike_run(player_data):
        return {}
    request_json = await request.json()
    response = {}

    rlv2_manager = get_rlv2_manager(player_data, request_json, response)
    known = rlv2_manager.recruit_slots()

    # A hosted node keeps its scenes even where a theme route reuses the scene id.
    if isinstance(rlv2_manager, NodeSceneRoute) and rlv2_manager.select_hosted_choice():
        rlv2_manager.surface_new_tickets(known, "SCENE")
        return response
    choice_response = rlv2_manager.rlv2_selectChoice()
    if choice_response is not None:
        return choice_response
    rlv2_manager.surface_new_tickets(known, "SCENE")
    return response


@router.post("/rlv2/diceChoice")
@player_data_decorator
async def rlv2_diceChoice(player_data, request: Request):
    if not player_data.is_opening:
        return Response(status_code=404)
    if missing_opening_roguelike_run(player_data):
        return {}
    response = {}
    manager = get_rlv2_manager(player_data, await request.json(), response)
    if manager.theme_id == "rogue_2":
        known = manager.recruit_slots()
        manager.rlv2_diceChoice()
        manager.surface_new_tickets(known, "SCENE")
    return response


@router.post("/rlv2/rerollNode")
@player_data_decorator
async def rlv2_rerollNode(player_data, request: Request):
    if not player_data.is_opening or missing_opening_roguelike_run(player_data):
        return {"result": 1, "error": "Unavailable Integrated Strategies theme action"}
    manager = get_rlv2_manager(player_data, await request.json(), {})
    if manager.theme_id != "rogue_4":
        return {"result": 1, "error": "Unavailable Integrated Strategies theme action"}
    replay = manager.rlv2_rerollNode()
    return replay if replay is not None else manager.movement_response()


@router.post("/rlv2/useInspiration")
@player_data_decorator
async def rlv2_useInspiration(player_data, request: Request):
    if not player_data.is_opening or missing_opening_roguelike_run(player_data):
        return {"result": 1, "error": "Unavailable Integrated Strategies theme action"}
    manager = get_rlv2_manager(player_data, await request.json(), {})
    if manager.theme_id != "rogue_4":
        return {"result": 1, "error": "Unavailable Integrated Strategies theme action"}
    manager.rlv2_useInspiration()
    return manager.movement_response()


@router.post("/rlv2/loseFragment")
@player_data_decorator
async def rlv2_loseFragment(player_data, request: Request):
    if not player_data.is_opening or missing_opening_roguelike_run(player_data):
        return {"result": 1, "error": "Unavailable Integrated Strategies theme action"}
    manager = get_rlv2_manager(player_data, await request.json(), {})
    if manager.theme_id != "rogue_4":
        return {"result": 1, "error": "Unavailable Integrated Strategies theme action"}
    manager.rlv2_loseFragment()
    return manager.movement_response()


@router.post("/rlv2/setTroopCarry")
@player_data_decorator
async def rlv2_setTroopCarry(player_data, request: Request):
    if not player_data.is_opening or missing_opening_roguelike_run(player_data):
        return {"result": 1, "error": "Unavailable Integrated Strategies theme action"}
    manager = get_rlv2_manager(player_data, await request.json(), {})
    if manager.theme_id != "rogue_4":
        return {"result": 1, "error": "Unavailable Integrated Strategies theme action"}
    manager.rlv2_setTroopCarry()
    return manager.movement_response()


@router.post("/rlv2/useTotem")
@player_data_decorator
async def rlv2_useTotem(player_data, request: Request):
    if not player_data.is_opening or missing_opening_roguelike_run(player_data):
        return {"result": 1, "error": "Unavailable Integrated Strategies theme action"}
    manager = get_rlv2_manager(player_data, await request.json(), {})
    replay = manager.rlv2_useTotem()
    return replay if replay is not None else manager.movement_response()


@router.post("/rlv2/confirmPredict")
@player_data_decorator
async def rlv2_confirmPredict(player_data, request: Request):
    if not player_data.is_opening or missing_opening_roguelike_run(player_data):
        return {"result": 1, "error": "Unavailable Integrated Strategies theme action"}
    manager = get_rlv2_manager(player_data, await request.json(), {})
    manager.rlv2_confirmPredict()
    return manager.movement_response()


@router.post("/rlv2/alchemy")
@player_data_decorator
async def rlv2_alchemy(player_data, request: Request):
    if not player_data.is_opening or missing_opening_roguelike_run(player_data):
        return {"result": 1, "error": "Unavailable Integrated Strategies theme action"}
    response = {}
    get_rlv2_manager(player_data, await request.json(), response).rlv2_alchemy()
    return response


@router.post("/rlv2/alchemyReward")
@player_data_decorator
async def rlv2_alchemyReward(player_data, request: Request):
    if not player_data.is_opening or missing_opening_roguelike_run(player_data):
        return {"result": 1, "error": "Unavailable Integrated Strategies theme action"}
    response = {}
    get_rlv2_manager(player_data, await request.json(), response).rlv2_alchemyReward()
    return response


@router.post("/rlv2/sacrificeChoice")
@player_data_decorator
async def rlv2_sacrificeChoice(player_data, request: Request):
    if not player_data.is_opening or missing_opening_roguelike_run(player_data):
        return {"result": 1, "error": "No Integrated Strategies run"}
    response = {}
    manager = get_rlv2_manager(player_data, await request.json(), response)
    if not isinstance(manager, (NodeSceneRoute, BlackflowEventMixin)):
        return {"result": 1, "error": "Unavailable Integrated Strategies sacrifice"}
    replay = manager.rlv2_sacrificeChoice()
    return response if replay is None else replay


@router.post("/rlv2/expeditionChoice")
@player_data_decorator
async def rlv2_expeditionChoice(player_data, request: Request):
    if not player_data.is_opening or missing_opening_roguelike_run(player_data):
        return {"result": 1, "error": "No Integrated Strategies run"}
    request_json = await request.json()
    response = {}
    manager = get_rlv2_manager(player_data, request_json, response)
    if isinstance(manager, NodeSceneRoute) and manager.hosted_expedition():
        manager.rlv2_hostedExpeditionChoice()
        return response
    if not isinstance(manager, (YanOpeningRoute, Rlv2Theme6BasicManager)):
        return {"result": 1, "error": "Unavailable Integrated Strategies expedition"}
    expedition_response = manager.rlv2_expeditionChoice()
    return response if expedition_response is None else expedition_response


@router.post("/rlv2/game/confirmExpeditonReturn")
@player_data_decorator
async def rlv2_confirmExpeditonReturn(player_data, request: Request):
    if not player_data.is_opening or missing_opening_roguelike_run(player_data):
        return {"result": 1, "error": "Unavailable Integrated Strategies expedition"}
    request_json = await request.json()
    response = {}
    manager = get_rlv2_manager(player_data, request_json, response)
    if request_json == {} and isinstance(manager, NodeSceneRoute) and manager.hosted_expedition_return():
        manager.rlv2_confirmHostedExpeditionReturn()
        return response
    if not isinstance(manager, (Rlv2Theme5BasicManager, Rlv2Theme6BasicManager)) or request_json != {}:
        return {"result": 1, "error": "Unavailable Integrated Strategies expedition"}
    replay = manager.rlv2_confirmExpeditonReturn()
    return response if replay is None else replay


async def node_mission_action(player_data, request, name):
    if not player_data.is_opening or missing_opening_roguelike_run(player_data):
        return {"result": 1, "error": "No Integrated Strategies run"}
    try:
        request_json = await request.json()
    except ValueError:
        request_json = {}
    response = {}
    manager = get_rlv2_manager(player_data, request_json, response)
    if not isinstance(manager, MissionRoute) or request_json != {}:
        return {"result": 1, "error": "Unavailable Integrated Strategies mission"}
    getattr(manager, name)()
    return response


@router.post("/rlv2/nodeMission/confirm")
@player_data_decorator
async def rlv2_nodeMissionConfirm(player_data, request: Request):
    return await node_mission_action(player_data, request, "rlv2_nodeMissionConfirm")


@router.post("/rlv2/nodeMission/closeTip")
@player_data_decorator
async def rlv2_nodeMissionCloseTip(player_data, request: Request):
    return await node_mission_action(player_data, request, "rlv2_nodeMissionCloseTip")


@router.post("/rlv2/nodeMission/giveUp")
@player_data_decorator
async def rlv2_nodeMissionGiveUp(player_data, request: Request):
    return await node_mission_action(player_data, request, "rlv2_nodeMissionGiveUp")


@router.post("/rlv2/copper/confirmDraw")
@player_data_decorator
async def rlv2_confirmCopperDraw(player_data, request: Request):
    if not player_data.is_opening or missing_opening_roguelike_run(player_data):
        return {"result": 1, "error": "No Integrated Strategies run"}
    response = {}
    manager = get_rlv2_manager(player_data, {}, response)
    if not isinstance(manager, YanOpeningRoute):
        return {"result": 1, "error": "Unavailable Integrated Strategies copper draw"}
    manager.rlv2_confirmYanSkyDraw()
    return response if manager.replay_delta is None else manager.movement_response()


@router.post("/rlv2/copper/change")
@player_data_decorator
async def rlv2_changeCopper(player_data, request: Request):
    if not player_data.is_opening or missing_opening_roguelike_run(player_data):
        return {"result": 1, "error": "No Integrated Strategies run"}
    response = {}
    manager = get_rlv2_manager(player_data, await request.json(), response)
    if not isinstance(manager, YanOpeningRoute):
        return {"result": 1, "error": "Unavailable Integrated Strategies copper change"}
    replay = manager.rlv2_changeYanCopper()
    if replay is not None:
        return replay
    return response if manager.replay_delta is None else manager.movement_response()


@router.post("/rlv2/copper/gild")
@player_data_decorator
async def rlv2_gildCopper(player_data, request: Request):
    if not player_data.is_opening or missing_opening_roguelike_run(player_data):
        return {"result": 1, "error": "No Integrated Strategies run"}
    response = {}
    manager = get_rlv2_manager(player_data, await request.json(), response)
    if not isinstance(manager, YanOpeningRoute):
        return {"result": 1, "error": "Unavailable Integrated Strategies copper gild"}
    manager.rlv2_gildYanCopper()
    return response if manager.replay_delta is None else manager.movement_response()


@router.post("/rlv2/copper/redraw")
@player_data_decorator
async def rlv2_redrawCopper(player_data, request: Request):
    if not player_data.is_opening or missing_opening_roguelike_run(player_data):
        return {"result": 1, "error": "No Integrated Strategies run"}
    response = {}
    manager = get_rlv2_manager(player_data, await request.json(), response)
    if not isinstance(manager, YanOpeningRoute):
        return {"result": 1, "error": "Unavailable Integrated Strategies copper redraw"}
    manager.rlv2_redrawYanCopper(request.headers.get("seqnum"))
    return response if manager.replay_delta is None else manager.movement_response()


@router.post("/rlv2/stashRecruitTicket")
@player_data_decorator
async def rlv2_stashRecruitTicket(player_data, request: Request):
    if not player_data.is_opening or missing_opening_roguelike_run(player_data):
        return {"result": 1, "error": "No Integrated Strategies run"}
    response = {}
    manager = get_rlv2_manager(player_data, await request.json(), response)
    if not isinstance(manager, YanOpeningRoute):
        return {"result": 1, "error": "Unavailable Integrated Strategies recruit stash"}
    manager.rlv2_stashRecruitTicket()
    return response


@router.post("/rlv2/useStashedTicket")
@player_data_decorator
async def rlv2_useStashedTicket(player_data, request: Request):
    if not player_data.is_opening or missing_opening_roguelike_run(player_data):
        return {"result": 1, "error": "No Integrated Strategies run"}
    response = {}
    manager = get_rlv2_manager(player_data, await request.json(), response)
    if not isinstance(manager, YanOpeningRoute):
        return {"result": 1, "error": "Unavailable Integrated Strategies recruit stash"}
    manager.rlv2_useStashedTicket()
    return response


@router.post("/rlv2/readEndingChange")
@player_data_decorator
async def rlv2_readEndingChange(player_data, request: Request):
    if not player_data.is_opening:
        return Response(status_code=404)
    if not missing_opening_roguelike_run(player_data):
        player = player_data["rlv2"]["current"]["player"]
        if player["chgEnding"]:
            player["chgEnding"] = false
    return {}


@router.post("/rlv2/setPinned")
@player_data_decorator
async def rlv2_setPinned(player_data, request: Request):
    request_json = await request.json()

    theme_id = request_json["id"]

    player_data["rlv2"]["pinned"] = theme_id

    response = {}
    return response


@router.post("/rlv2/gridZone/moveAndBattleStart")
@player_data_decorator
async def rlv2_gridZone_moveAndBattleStart(player_data, request: Request):
    request_json = await request.json()
    response = {}

    rlv2_manager = get_rlv2_manager(player_data, request_json, response)

    rlv2_manager.rlv2_gridZone_moveAndBattleStart()

    return rlv2_manager.movement_response()


@router.post("/rlv2/gridZone/readStepZero")
@player_data_decorator
async def rlv2_gridZone_readStepZero(player_data, request: Request):
    game = player_data["rlv2"]["current"]["game"]
    if game is not None and game["theme"] == "rogue_6":
        manager = Rlv2Theme6BasicManager(player_data, "rogue_6", {}, {})
        manager.rlv2_gridZone_readStepZero()
        return manager.movement_response()
    return {}


@router.post("/rlv2/gridZone/emptyStep")
@player_data_decorator
async def rlv2_gridZone_emptyStep(player_data, request: Request):
    game = player_data["rlv2"]["current"]["game"]
    if game is not None and game["theme"] == "rogue_6":
        manager = Rlv2Theme6BasicManager(player_data, "rogue_6", {}, {})
        manager.rlv2_gridZone_emptyStep()
        return manager.movement_response()
    return JSONResponse({
        "result": 1, "error": "Unavailable Blackflow pursuit",
        "playerDataDelta": {"modified": {}, "deleted": {}},
    })


@router.post("/rlv2/gridZone/moveTo")
@player_data_decorator
async def rlv2_gridZone_moveTo(player_data, request: Request):
    request_json = await request.json()
    response = {}

    rlv2_manager = get_rlv2_manager(player_data, request_json, response)

    rlv2_manager.rlv2_gridZone_moveTo()
    if isinstance(rlv2_manager, Rlv2Theme6BasicManager):
        await rlv2_manager.save_restored_trade_shop_on_replay()

    return rlv2_manager.movement_response()
