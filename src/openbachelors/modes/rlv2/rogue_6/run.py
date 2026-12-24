"""The run of a rogue_6 game."""
from copy import deepcopy
from functools import partial
from random import Random

from ....const.json_const import true, false, null
from ....util.player_data import player_data_template
from ..game import (
    NORMAL_ENDING_TIMES,
    RUN_PROGRESS,
    opening_roguelike_battle_result,
    opening_roguelike_boss_ending,
    opening_roguelike_pending,
    opening_roguelike_theme,
    queue_opening_roguelike_settlement,
    record_opening_roguelike_fact,
    record_opening_roguelike_visit,
)
from .hunt import (
    BLACKFLOW_HUNT,
    blackflow_hunt_after_battle,
    blackflow_hunt_after_reward,
    blackflow_hunt_offer,
    blackflow_hunt_start,
    show_blackflow_hunt,
)
from .duel import DUEL_BATTLES, DUEL_NODE, BlackflowDuelMixin
from .events import INFORMANT_MET, INFORMANT_SCENE, BlackflowEventMixin
from .exits import BLACKFLOW_HOPE, BLACKFLOW_PASSAGES, BlackflowExitMixin
from .portal import PORTAL_NODE, BlackflowPortalMixin
from .relics import BlackflowRelicMixin
from .treasure import (
    BLACKFLOW_TREASURE,
    BLACKFLOW_TREASURE_MARK,
    BLACKFLOW_TREASURE_PRICE,
    BLACKFLOW_TREASURE_RELIC,
    blackflow_treasure_enabled,
    place_blackflow_treasure,
)
from .report import (
    blackflow_battle_facts, blackflow_frostcrystal_defeat, blackflow_shop_loot, blackflow_sun_observation,
)
from .passive_scrap import passive_battle_reward, passive_landing, passive_sale
from .seeds import BLACKFLOW_SCRAP_SHOP, apply_blackflow_goods, consume_blackflow_legacy
from .shop import (
    blackflow_scrap_shop_event,
    save_blackflow_scrap_shop,
)
from .scrap import (
    BLACKFLOW_SCRAP,
    BLACKFLOW_MOSS_BALL,
    BLACKFLOW_STARTING_SCRAP,
    BLACKFLOW_SUPPORTED_SCRAPS,
    BLACKFLOW_TRADE_CAPACITY,
    BLACKFLOW_TRADE_GIFT_BANDS,
    BLACKFLOW_WHEEL,
    BLACKFLOW_WHEEL_PRICE,
    LOCAL_VEHICLES,
    MORE_PARTS,
    PIONEER_BANDS,
    PIONEER_START_ITEMS,
    PIONEER_START_POOLS,
    PIONEER_ZONE_POOL,
    add_blackflow_scrap,
    battle_part_draw,
    blackflow_scrap_progress,
    blackflow_selected_band,
    current_blackflow_scrap,
    expire_zone_vehicles,
    informant_scrap_draw,
    new_blackflow_scrap,
    pioneer_scrap_draw,
    walk_blackflow_vehicle,
)
from .scrap_sale import (
    blackflow_scrap_sale_price,
    blackflow_trade_bonus,
    quote_blackflow_scrap_sale,
)
from .refresh import (
    BLACKFLOW_REFRESH,
    BLACKFLOW_REFRESH_RULE,
    blackflow_merchant_surcharge,
)
from .incidents import (
    BLACKFLOW_INCIDENTS, HOUND_MARK, HOUND_STAGES, INCIDENT_BATTLES, INCIDENT_TRADES, LAST_COIN,
    hidden_incident_choices, incident_battle_pay, incident_battle_relics, incident_family, lake_answer,
)
from .surprise import (
    GOLD_CHOICE, KEY_CHOICE, QUIET_END, QUIET_ENTRY, QUIET_LAST_FLOOR, QUIET_PART_CHOICES, QUIET_REWARDS, QUIET_VEHICLE,
    finds_quiet_corner, next_quiet_scene,
)
from .ending_3 import (
    AUTOPSY_RELICS, AUTOPSY_STAGE, BLACKFLOW_TUNING, CEREMONY_OFFERS, GODDESS_RELIC, LIGHT_RELIC, MASTER_KEY,
    TUNING_BOSS_STAGE, VILLAGE_CHOICE, VILLAGE_SCENE,
)
from .shop_battle import (
    BLACKFLOW_EMPTIED_SHOPS,
    BLACKFLOW_SHOP_BATTLE,
    SHOP_BATTLE_BANK_REWARD,
    SHOP_BATTLE_REWARDS,
    STOLEN_GOLD,
    close_surrendered_shop,
    desert_shop,
    free_goods,
    free_shop_event,
    is_deserted_shop,
    merchant_gone,
    shop_battle_stage,
    surrender_shop_battle,
    unsold_goods,
)
from ..medals import ROGUELIKE_MEDAL_RECORD, opening_roguelike_medal_squad
from ..shop import as_battle_shop, is_shop_event, shop_content
from ..shop_refresh import shop_refresh_fields, shop_refresh_goods
from .vehicle import (
    blackflow_vehicle_landing,
    blackflow_vehicle_spend,
)
from .fog import (
    BLACKFLOW_FOG,
    FOG_BAND,
    FOG_RELIC,
    blackflow_fog_reward,
    blackflow_natural_reveal,
    blackflow_random_reveal,
    hide_blackflow_floor,
)
from .weather import (
    BLACKFLOW_WEATHER,
    WEATHER_CLEAR_RELICS,
    WEATHER_CLEAR_STEPS,
    WEATHER_MIN_GRADE,
    WEATHER_NEW_LAND,
    apply_blackflow_weather_step,
    blackflow_weather_buffs,
    blackflow_weather_clear,
    blackflow_weather_effect,
    blackflow_weather_module,
    blackflow_weather_plan,
    blackflow_weather_reveal,
    blackflow_weather_victory,
    restore_blackflow_weather_visibility,
    write_blackflow_weather,
    blackflow_weather_relics,
    blackflow_weather_sale_site,
    warehouse_sale_quote,
    warehouse_shop_stock,
)
from .expedition import (
    EXPEDITION_CHOICE,
    EXPEDITION_RELIC,
    blackflow_expedition_depart,
    blackflow_expedition_pending,
    blackflow_expedition_return,
    blackflow_expedition_route,
)
from . import ending_4 as sun_route
from .rules import (
    BLACKFLOW_ALT_CHOICE,
    BLACKFLOW_ALT_ENDING,
    BLACKFLOW_ALT_STAGE,
    BLACKFLOW_HARD_CHOICE,
    BLACKFLOW_HARD_OFFER,
    BLACKFLOW_HARD_STAGE,
    BLACKFLOW_BETA,
    BLACKFLOW_CHOICES,
    BLACKFLOW_ALPHA,
    BLACKFLOW_DEFAULT_ENDING,
    BLACKFLOW_DOOR,
    BLACKFLOW_EVACUATE,
    BLACKFLOW_EXPEDITION,
    BLACKFLOW_FINAL,
    BLACKFLOW_LIGHT,
    BLACKFLOW_RULES,
    BLACKFLOW_SCENES,
    BLACKFLOW_SCOUT,
    BLACKFLOW_SCOUT_CHOICES,
    BLACKFLOW_SCOUT_REST,
    BLACKFLOW_SILVER_SEAL_UNLOCKED,
    BLACKFLOW_STEPS,
    BLACKFLOW_STORY,
    BLACKFLOW_STORY_HIDDEN,
    SUN_BUTTON_SCENES,
    SUN_FINAL_SCENES,
    SUN_PRAYER_CHOICES,
    blackflow_choice_pending,
    blackflow_light_nodes,
    client_choice_preview,
    blackflow_route_unlocked,
    blackflow_truth_marked,
    has_blackflow_beta,
    mark_blackflow_truth,
)
from ..items import (
    apply_run_resource,
    available_run_relics,
    life_after_battle,
    opening_battle_rewards,
)
from .relic_pool import (
    BLACKFLOW_BAND_RELICS_UNLOCKED,
    BLACKFLOW_BANK_CUP,
    BLACKFLOW_BANK_CUP_UNLOCKED,
    BLACKFLOW_GROUND_ARMOR_UNLOCKED,
    BLACKFLOW_SMALL_GIFT,
    BLACKFLOW_SMALL_GIFT_DRAW_COUNT,
    BLACKFLOW_SMALL_GIFT_PRICE,
    BLACKFLOW_SMALL_GIFT_UNLOCKED,
    BLACKFLOW_UNLOCKED_RELICS,
    blackflow_band_relics_eligible,
    blackflow_ground_armor_eligible,
    blackflow_small_gift_candidates,
    blackflow_small_gift_unlock,
    blackflow_unlocked_relics,
)
from .squad_unlock import silver_seal_recorded
from ..recruit import (
    opening_initial_recruit,
    opening_obtainable,
    opening_ticket_traits,
    quote_opening_recruits,
)
from .endings import (
    BLACKFLOW_ENDINGS,
    BLACKFLOW_ENDING_DESTINATIONS,
    BLACKFLOW_ENDING_FLOOR,
    BLACKFLOW_ENDING_STEPS,
    blackflow_ending_destination,
    select_blackflow_ending_marker,
)
from ....mission.missions import copy_mission_state
from ..map import GRID_EMPTY, opening_grid_floor
from ..battle_report import battle_journal
from .employ import EMPLOY, EmployRoute
from .grid_zone import (
    BLACKFLOW_LAYOUTS, grid_links, on_blackflow_island, zone_start,
)
from ..relics import discount_goods
from ..nodes import NODE_HOSTS
from ..route import route_scene
from ..scene import INCIDENT
from ..month_team import MONTH_TEAM, record_opening_month_team_battle
from ..route import has_route_relic
from .talents import (
    BLACKFLOW_BEAK,
    BLACKFLOW_EYE,
    BLACKFLOW_FOREHEAD,
    BLACKFLOW_LIFE_GAME,
    BLACKFLOW_SPINE,
    BLACKFLOW_WINGS,
    apply_blackflow_squad_battle_reward,
    apply_blackflow_zone_change,
    blackflow_extra_shop_slots,
    blackflow_starting_seeds,
    has_opening_blackflow_life_game_node,
    opening_blackflow_life_game_snapshot,
)
from .residents import (
    BLACKFLOW_RESIDENTS,
    accept_resident_battle,
    blackflow_residents_roam,
    concede_resident_battle,
    draw_blackflow_residents,
    finish_resident_reward,
    initialize_blackflow_residents,
    migrate_blackflow_residents,
    pending_resident_reward,
    RESIDENT_STAGES,
    resident_battle_rewards,
    resident_terms,
)
from ....util.helper import (
    get_char_num_id,
    get_friend_uid_from_assist_lst_idx,
)
from ....util.assist_ext import build_assist_char_obj, profession_assist_lst_dict
from ....util.run_random import choice, random, sample, weighted_sample
from ..run import BATTLE_ID, Rlv2BasicManager


BLACKFLOW_RANDOM_RECRUIT_GROUP = "recruit_group_random"
BLACKFLOW_RANDOM_RECRUIT_POOLS = (
    ("pioneer", "warrior", "tank", "special"),
    ("sniper", "caster", "medic", "support"),
)
ACTIVE_TOOL_SHELVES = "activeToolShelves"
ACTIVE_TOOL_PRICE = 8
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


class Rlv2Theme6BasicManager(
    BlackflowRelicMixin, BlackflowEventMixin, BlackflowExitMixin, BlackflowDuelMixin, BlackflowPortalMixin,
    EmployRoute, Rlv2BasicManager,
):
    shop_relic_prices = {
        BLACKFLOW_BANK_CUP: 16, BLACKFLOW_TREASURE_RELIC: BLACKFLOW_TREASURE_PRICE,
        BLACKFLOW_SMALL_GIFT: BLACKFLOW_SMALL_GIFT_PRICE,
    }

    def __init__(self, player_data, theme_id, request_json, response):
        super().__init__(player_data, theme_id, request_json, response)
        self.vehicle_landing = None

    def start_run(self, rlv2_obj, progress, detail, recruit_groups):
        game = rlv2_obj["game"]
        mode, mode_grade, predefined_id = game["mode"], game["modeGrade"], game["predefined"]
        if mode == MONTH_TEAM:
            progress[BLACKFLOW_RULES] = {"betaUnlocked": False}
            progress[BLACKFLOW_HUNT] = {}
        if mode == "NORMAL" and predefined_id is None:
            game["theme"] = self.theme_id
            progress[BLACKFLOW_RULES] = {}
            initialize_blackflow_residents(progress, game)
            progress[BLACKFLOW_HUNT] = {}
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
            medals = self.player_data.extra_save.save_obj.get(ROGUELIKE_MEDAL_RECORD, {}).get(self.theme_id, {})
            progress[BLACKFLOW_RULES][BLACKFLOW_UNLOCKED_RELICS] = blackflow_unlocked_relics(
                detail, history, medals.get("zones", {}),
            )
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
            if not explored and BLACKFLOW_RANDOM_RECRUIT_GROUP in recruit_groups:
                recruit_groups.remove(BLACKFLOW_RANDOM_RECRUIT_GROUP)
            consume_blackflow_legacy(rlv2_obj, progress, record)
            cleared_default = BLACKFLOW_DEFAULT_ENDING in normal and normal[BLACKFLOW_DEFAULT_ENDING] > 0
            expedition = blackflow_expedition_route(
                game, cleared_default=cleared_default,
                has_eye=has_opening_blackflow_life_game_node(progress, BLACKFLOW_EYE),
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

    def initial_tickets(self, current, group, progress):
        if group != BLACKFLOW_RANDOM_RECRUIT_GROUP or progress is None or current["game"]["mode"] != "NORMAL":
            return None
        frontline, ranged = BLACKFLOW_RANDOM_RECRUIT_POOLS
        return (
            f"rogue_6_recruit_ticket_{choice(frontline + ranged)}_vip",
            f"rogue_6_recruit_ticket_{choice(frontline)}",
            f"rogue_6_recruit_ticket_{choice(ranged)}",
        )

    def floor_built(self, current, zone, index, floor, seed):
        if "gridZone" not in current["module"]:
            return
        progress = self.player_data.extra_save.save_obj[RUN_PROGRESS]
        grid = current["module"]["gridZone"]
        grid["zones"][zone["id"]] = opening_grid_floor(zone["nodes"], self.layout_start(index))
        for node_id, node in zone["nodes"].items():
            if node["type"] == BLACKFLOW_DOOR:
                # The client walks past a cell only when its state is not 0, and a walk may pass a 曲折密道.
                grid["zones"][zone["id"]]["nodes"][node_id]["state"] = 1
        if BLACKFLOW_RESIDENTS in progress:
            self.place_blackflow_residents(zone, floor, seed, progress, grid["zones"][zone["id"]]["nodes"])
        if BLACKFLOW_RULES in progress:
            if floor == BLACKFLOW_ENDING_FLOOR and blackflow_ending_destination(progress):
                grid["stepRemain"] = BLACKFLOW_ENDING_STEPS
            else:
                grid["stepRemain"] = BLACKFLOW_STEPS[floor]
            grid["needConfirmStepZero"] = false

    def layout_start(self, zone_index):
        """Node id of the start cell of a floor built from a layout; None for any other floor."""
        progress = self.player_data.extra_save.save_obj.get(RUN_PROGRESS, {})
        if str(zone_index) in progress.get(BLACKFLOW_LAYOUTS, {}):
            start = zone_start(progress, zone_index)
            return self.get_node_idx(start["x"], start["y"])

    def path_walked(self, current):
        if not self.grid_path:
            return
        zone = current["map"]["zones"][str(current["player"]["cursor"]["zone"])]
        grid_nodes = current["module"]["gridZone"]["zones"][zone["id"]]["nodes"]
        for node_id in self.grid_path[:-1]:
            if zone["nodes"][node_id]["type"] == GRID_EMPTY:
                grid_nodes[node_id]["state"] = 2

    def record_node_complete(self):
        """rogue_6 counts a node when it is entered."""

    def node_left(self, current, node):
        zone = current["map"]["zones"][str(current["player"]["cursor"]["zone"])]
        grid = current["module"]["gridZone"]["zones"][zone["id"]]
        grid["nodes"][node["index"]]["state"] = 2

    def add_shop_relics(self, current, theme, relics):
        progress = self.player_data.extra_save.save_obj.get(RUN_PROGRESS, {})
        if (
            blackflow_treasure_enabled(current, progress)
            and self.node_type_name(self.get_current_node()) == "SHOP"
            and not has_route_relic(current, BLACKFLOW_TREASURE_RELIC)
            and all(item_id != BLACKFLOW_TREASURE_RELIC for item_id, _ in relics)
        ):
            relics.append((BLACKFLOW_TREASURE_RELIC, "RARE"))
        if len(self.small_gift_shop_candidates(current, theme)) >= BLACKFLOW_SMALL_GIFT_DRAW_COUNT:
            relics.append((BLACKFLOW_SMALL_GIFT, theme["items"][BLACKFLOW_SMALL_GIFT]["rarity"]))

    def shop_relic_slots(self):
        extra = blackflow_extra_shop_slots(self.player_data.extra_save.save_obj[RUN_PROGRESS])
        return super().shop_relic_slots() + extra

    def settle_shop_shelf(self, current, theme, relics, shelf):
        """The small gifts leave the shelf when what is left cannot fill them."""
        if not any(item_id == BLACKFLOW_SMALL_GIFT for item_id, _ in shelf):
            return shelf
        available = self.small_gift_shop_candidates(current, theme, excluded={item_id for item_id, _ in shelf})
        if len(available) >= BLACKFLOW_SMALL_GIFT_DRAW_COUNT:
            return shelf
        shelf = [(item_id, rarity) for item_id, rarity in shelf if item_id != BLACKFLOW_SMALL_GIFT]
        remaining = [offer for offer in relics if offer not in shelf and offer[0] != BLACKFLOW_SMALL_GIFT]
        return shelf + sample(remaining, min(1, len(remaining)))

    def add_shop_offers(self, current, offers):
        """The truth relic and the merchant's vehicle part."""
        progress = self.player_data.extra_save.save_obj.get(RUN_PROGRESS, {})
        floor = self.logical_floor(current["player"]["cursor"]["zone"])
        rules = progress.get(BLACKFLOW_RULES, {})
        if rules.get("betaUnlocked") and floor <= 3 and not has_blackflow_beta(
            current["inventory"]
        ):
            offers.append((BLACKFLOW_BETA, 1))
        cursor = current["player"]["cursor"]["position"]
        # A floor built before the layouts sells the part at its central shop only.
        record = progress.get(BLACKFLOW_LAYOUTS, {}).get(str(current["player"]["cursor"]["zone"]))
        layout = record is not None
        spare_wheel = (
            floor in sun_route.ISLAND_FLOORS and sun_route.BLACKFLOW_SUN in progress
            and has_route_relic(current, sun_route.PRAYER_RELIC)
            and not has_route_relic(current, sun_route.PACT_RELIC)
            and (not layout or record["island"] is not None)
        )
        if not (
            blackflow_scrap_progress(self.player_data) is not None and (floor == 1 or spare_wheel)
            and cursor is not None
            and ("zone_end" not in self.get_current_node() if layout else cursor.copy() == {"x": 2, "y": 0})
        ):
            return ()
        part, price = (
            (sun_route.ISLAND_VEHICLE, sun_route.ISLAND_VEHICLE_PRICE) if spare_wheel
            else (BLACKFLOW_WHEEL, BLACKFLOW_WHEEL_PRICE)
        )
        offers.append((part, price))
        # One part for each floor, whichever 诡意行商 sold it.
        nodes = current["map"]["zones"][str(current["player"]["cursor"]["zone"])]["nodes"]
        sold = any(
            fact["kind"] == "shop_purchase" and fact["itemId"] == part and fact["floor"] == floor
            and nodes[fact["nodeId"]]["type"] != BLACKFLOW_SCRAP_SHOP
            for fact in progress.get("facts", ())
        )
        return (len(offers) - 1,) if sold else ()

    def add_shop_goods(self, current, theme, goods):
        if self.active_tool_shelf_enabled(current):
            goods.extend(self.active_tool_goods(current, theme, len(goods)))

    def small_gift_shop_candidates(self, current, theme, *, excluded=()):
        if current["game"]["mode"] != "NORMAL":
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
        if game["mode"] != "NORMAL" or game["predefined"] is not None:
            return False
        return (
            current["player"]["cursor"]["position"] is not None
            and self.node_type_name(self.get_current_node()) == "SHOP"
        )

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
        goods = []
        bought = self.shop_bought_items(current)
        unsold = [item_id for item_id in shelves[key] if item_id not in bought]
        for index, item_id in enumerate(unsold, start):
            goods.append({
                "index": str(index), "itemId": item_id, "count": 1, "priceId": theme["gameConst"]["goldItemId"],
                "priceCount": ACTIVE_TOOL_PRICE, "origCost": ACTIVE_TOOL_PRICE, "displayPriceChg": False,
                "_retainDiscount": 1,
            })
        return goods

    def prepare_shop_purchase(self, current, shop, goods):
        order = {}
        if any(good["itemId"].startswith("rogue_6_scrap_") for good in goods):
            progress = blackflow_scrap_progress(self.player_data)
            if progress is None or "scrap" not in current["module"]:
                self.response.update(result=1, error="Unavailable Blackflow scrap")
                return None
            order.update(scrap=current["module"]["scrap"], scrapProgress=progress)
        if any(good["itemId"] == BLACKFLOW_SMALL_GIFT for good in goods):
            candidates = self.small_gift_shop_candidates(
                current, opening_roguelike_theme(self.theme_id), excluded={
                    good["itemId"] for good in shop["goods"] if good["count"] > 0 and not good.get("_sold")
                },
            )
            if len(candidates) < BLACKFLOW_SMALL_GIFT_DRAW_COUNT:
                self.response.update(result=1, error="Unavailable Blackflow small gifts")
                return None
            route = current["player"]["cursor"]
            node = self.get_current_node()
            seed = f"small-gift:{self.procedural_seed()}:{route['zone']}:{node['index']}"
            # Use a shelf-specific draw so a save failure cannot reroll the same purchase.
            order["gifts"] = Random(seed).sample(candidates, BLACKFLOW_SMALL_GIFT_DRAW_COUNT)
        return order

    def shop_good_bought(self, current, item_id, order):
        if item_id == BLACKFLOW_SMALL_GIFT:
            for relic in order["gifts"]:
                self.add_run_relic(relic)
                record_opening_roguelike_fact(
                    self.player_data, "item_gain", itemId=relic, count=1, source="shop",
                )
        elif item_id.startswith("rogue_6_scrap_"):
            add_blackflow_scrap(order["scrap"], order["scrapProgress"], item_id)

    def save_shop(self, current, event, shop):
        if self.get_current_node()["type"] != BLACKFLOW_SCRAP_SHOP:
            return super().save_shop(current, event, shop)
        save_blackflow_scrap_shop(
            self.player_data.extra_save.save_obj[RUN_PROGRESS], event,
            zone=current["player"]["cursor"]["zone"], node_id=self.get_current_node()["index"],
        )

    def pay_relic_battle(self, current, earn, *, perfect):
        # apply_blackflow_squad_battle_reward pays the rogue_6 squad.
        super().pay_relic_battle(current, earn, perfect=perfect, squad=False)

    def pay_squad_battle(self, current, progress, earn):
        apply_blackflow_squad_battle_reward(current, progress, earn)

    def battle_facts(self, current, progress, stage_id, *, won, remaining_hp, report_id):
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
        return facts

    def before_battle_reward(self, current, progress):
        # Reserve the passive drop first, so the ordinary reward cannot offer it a second time.
        effects = self.blackflow_battle_passives(current)
        if effects:
            progress[BLACKFLOW_SCRAP].pop("battleEffect")
            self.grant_blackflow_relics(current, progress, passive_battle_reward(effects, won=True))

    def take_battle_item(self, current, kind, item_id, count):
        if kind != "SCRAP":
            return super().take_battle_item(current, kind, item_id, count)
        add_blackflow_scrap(current["module"]["scrap"], blackflow_scrap_progress(self.player_data), item_id)

    def recruit_facts(self, char_obj, promoted):
        facts = {"isTemporary": char_obj["type"] == "FREE"}
        if char_obj["type"] == "ASSIST" and not promoted:
            facts["isAssist"] = True
        return facts

    def recruited(self, current, promoted):
        if not promoted:
            apply_blackflow_goods(current, self.player_data.extra_save.save_obj[RUN_PROGRESS], "recruit")

    def close_initial_support_offer(self, ticket):
        if "needAssist" not in ticket or not ticket["needAssist"]:
            return
        ticket["needAssist"] = False
        for key in ("assistList", "starFriendAssistList"):
            if key in ticket:
                del ticket[key]

    def get_node_idx(self, node_pos_x, node_pos_y):
        if node_pos_y < 0 and self.player_data.is_opening:
            # Zone keys must parse as integers, even though grid routes use strings.
            return str(node_pos_x * 100 + node_pos_y)
        return super().get_node_idx(node_pos_x, node_pos_y)

    def open_run_ticket(self, ticket_id):
        event = super().open_run_ticket(ticket_id)
        current = self.player_data["rlv2"]["current"]
        ticket = current["inventory"]["recruit"][ticket_id]
        progress = self.player_data.extra_save.save_obj.get(RUN_PROGRESS, {})
        if not self.ordinary_blackflow_run() or "initialAssist" in progress:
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
        if ticket_id not in tickets or not self.ordinary_blackflow_run():
            return unavailable
        ticket = tickets[ticket_id]
        receipt = [ticket_id, profession, request.get("assistUid"), request.get("assistCharId")]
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
                progress[BLACKFLOW_WEATHER] = {"floors": {}, "shops": {}, "clears": []}
        if self.procedural_seed() is not None and not len(current["map"]["zones"]):
            # A run without this record began before every squad played in fog and stays open.
            self.player_data.extra_save.save_obj[RUN_PROGRESS][BLACKFLOW_FOG] = {"rewards": {}}
        if not super().rlv2_finishEvent():
            return

        monthly = current["game"]["mode"] == MONTH_TEAM
        if self.has_blackflow_route() and (monthly or current["game"]["predefined"] is None):
            band = blackflow_selected_band(current)
            run = self.player_data.extra_save.save_obj[RUN_PROGRESS]
            current["module"]["scrap"] = new_blackflow_scrap(
                self.player_data, band, grade=current["game"]["modeGrade"],
            )
            scrap = current["module"]["scrap"]
            progress = blackflow_scrap_progress(self.player_data)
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
                (node_id for node_id, _ in zone_obj["nodes"]), self.layout_start(zone_obj["index"]),
            )

        self.player_data["rlv2"]["current"]["module"]["gridZone"] = grid_zone_obj

        cursor = current["player"]["cursor"]
        cursor["position"] = zone_start(
            self.player_data.extra_save.save_obj.get(RUN_PROGRESS, {}), cursor["zone"],
        )
        self.sync_blackflow_weather(current)
        self.reveal_blackflow_vision(current)
        self.grant_zone_employed(current)

    def build_floor(self, index, floor, seed, types, *, finale, route):
        if floor < BLACKFLOW_ENDING_FLOOR:
            return self.build_blackflow_layout(index, floor, seed, types)
        if self.has_blackflow_route() and (destination := blackflow_ending_destination(
            self.player_data.extra_save.save_obj[RUN_PROGRESS],
            [item["id"] for _, item in self.player_data["rlv2"]["current"]["inventory"]["relic"]],
        )):
            return self.build_blackflow_layout(index, floor, seed, types, destination=destination)
        return super().build_floor(index, floor, seed, types, finale=finale, route=route)

    def prepare_procedural_floor(self, zone, floor, types):
        if self.has_blackflow_route():
            current = self.player_data["rlv2"]["current"]
            progress = self.player_data.extra_save.save_obj[RUN_PROGRESS]
            if floor == 1 and current["game"]["mode"] == "NORMAL" and not current["game"]["predefined"]:
                progress[BLACKFLOW_ENDINGS] = None
            # Both ending maps start fully visible.
            if floor == BLACKFLOW_ENDING_FLOOR and blackflow_ending_destination(progress):
                return zone
            if has_route_relic(current, BLACKFLOW_ALPHA) and has_blackflow_beta(current["inventory"]):
                mark_blackflow_truth(zone)
            sun = progress.get(sun_route.BLACKFLOW_SUN)
            if sun:
                sun_route.reopen_blackflow_sun(sun, [item["id"] for _, item in current["inventory"]["relic"]])
        return self.hide_blackflow_floor(zone)

    def place_floor_nodes(self, zone, floor):
        super().place_floor_nodes(zone, floor)
        if not self.has_blackflow_route():
            return
        progress = self.player_data.extra_save.save_obj[RUN_PROGRESS]
        current = self.player_data["rlv2"]["current"]
        self.reveal_blackflow_light(zone, current, progress, visited=False)
        # Compute the affected cells only after all optional nodes have been placed.
        weather = progress.get(BLACKFLOW_WEATHER)
        if not weather or str(zone["index"]) in weather["floors"]:
            return
        hunt = progress.get(BLACKFLOW_HUNT, {}).get("encounter") or {}
        escaped = hunt.get("phase") == "escaped" and hunt.get("floor") == floor - 1 and bool(hunt.get("reportId"))
        plan = blackflow_weather_plan(
            zone, grade=current["game"]["modeGrade"], floor=floor, map_seed=self.procedural_seed(),
            elite_type=self.get_node_type_int(self.theme_id, self.NodeType.ELITE_BATTLE),
            band=blackflow_selected_band(current), hunted=escaped,
            force_id=weather.pop("nextWeather", None), start=zone_start(progress, zone["index"]),
            island=lambda position: on_blackflow_island(progress, zone["index"], position),
        )
        if "laterWeather" in weather:
            weather["nextWeather"] = weather.pop("laterWeather")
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
            if on_blackflow_island(progress, zone["index"], node["pos"]):
                continue
            if "visibility" in node and node["visibility"]:
                node["visibility"] = 0
                count += 1
        if count:
            apply_blackflow_goods(current, progress, "reveal", count=count)

    def hide_blackflow_floor(self, zone):
        if BLACKFLOW_FOG in self.player_data.extra_save.save_obj.get(RUN_PROGRESS, {}):
            hide_blackflow_floor(
                zone, boss_type=self.get_node_type_int(self.theme_id, self.NodeType.BOSS_BATTLE),
                grade=self.player_data["rlv2"]["current"]["game"]["modeGrade"],
                seed=f"{self.procedural_seed()}:{zone['index']}",
            )
        return zone

    def blackflow_fog_view(self, current):
        zone = current["map"]["zones"][str(current["player"]["cursor"]["zone"])]
        grid_nodes = current["module"]["gridZone"]["zones"][zone["id"]]["nodes"]
        links = grid_links(zone["nodes"])
        return zone, {
            node_id: {
                "next": links[node_id],
                "open": grid_nodes[node_id]["state"] != 0 or (
                    node["type"] == GRID_EMPTY and "savage" not in grid_nodes[node_id]["content"]
                ),
                "visibility": node["visibility"] if "visibility" in node else 0,
            }
            for node_id, node in zone["nodes"]
        }

    def reveal_blackflow_vision(self, current, *, landing=False):
        self.reveal_blackflow_held(current)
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
        if landing and blackflow_selected_band(current) == FOG_BAND:
            for node_id in revealed:
                view[node_id]["visibility"] = 0
            seed = f"{self.procedural_seed()}:{cursor['zone']}:{len(player['trace'])}:reveal"
            picked = blackflow_random_reveal(view, seed)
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
            item_id = pioneer_scrap_draw(pool_id, f"{seed}:start:{pool_id}:pioneer", start=current["game"]["start"])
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
        item_id = pioneer_scrap_draw(
            PIONEER_ZONE_POOL, f"{self.procedural_seed()}:{zone_key}:pioneer", start=current["game"]["start"],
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
        write_blackflow_weather(module, blackflow_weather_module(weather["floors"].get(zone_key), step))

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
        shop = self.blackflow_weather_shop(current)
        return shop[2] if shop is not None else None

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
            for good in goods if good["itemId"] not in (BLACKFLOW_BETA, BLACKFLOW_WHEEL, sun_route.ISLAND_VEHICLE)
        }
        return warehouse_shop_stock(
            goods,
            {item_id for item_id, kind in kinds.items() if kind == "RELIC"},
            {item_id for item_id, kind in kinds.items() if kind == "RECRUIT_TICKET"},
            removed,
        )

    def get_good_lst(self):
        current = self.player_data["rlv2"]["current"]
        if self.blackflow_merchant_gone():
            return []
        if (shop := self.blackflow_weather_shop(current)) is not None:
            shops, key, effect = shop
            if key in shops and "stock" in shops[key]:
                return deepcopy(shops[key]["stock"])
            goods = super().get_good_lst()
            if effect is None:
                return goods
            shops[key] = {"removedSlots": effect["removedSlots"]}
            return self.reduced_weather_goods(goods, effect["removedSlots"])
        return super().get_good_lst()

    def rlv2_shopAction(self):
        if self.has_blackflow_route():
            current = self.player_data["rlv2"]["current"]
            pending = opening_roguelike_pending(current, "SHOP")
            if pending is not None and self.get_current_node()["type"] == BLACKFLOW_SCRAP_SHOP:
                return self.blackflow_scrap_shop_action(current, pending)
            if pending is not None and self.request_json["leave"]:
                if self.leave_looted_shop(current, pending):
                    return
                if (shop := self.blackflow_weather_shop(current)) is not None:
                    shops, key, _ = shop
                    if key in shops:
                        shops[key]["stock"] = shop_content(pending)["goods"].copy()
        return super().rlv2_shopAction()

    def refresh_site(self, current):
        if (employ := self.employ_refresh_site(current)) is not None:
            return employ
        run = self.player_data.extra_save.save_obj.get(RUN_PROGRESS, {})
        cursor = current["player"]["cursor"]
        if (
            not has_opening_blackflow_life_game_node(run, BLACKFLOW_SPINE) or cursor["position"] is None
            or current["player"]["state"] != "PENDING" or (event := opening_roguelike_pending(current, "SHOP")) is None
            or is_deserted_shop(event)
            or not (secret := self.get_current_node()["type"] == BLACKFLOW_SCRAP_SHOP)
            and self.node_type_name(self.get_current_node()) != "SHOP"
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
            "regenerate": self.regenerate_secret_shelf if secret else self.regenerate_blackflow_shelf,
            "bought": self.shop_bought_items(current),
            "funds": lambda: prop["gold"], "pay": pay,
        }

    def regenerate_secret_shelf(self):
        current = self.player_data["rlv2"]["current"]
        run = self.player_data.extra_save.save_obj[RUN_PROGRESS]
        event = blackflow_scrap_shop_event(
            run, zone=current["player"]["cursor"]["zone"], node_id=self.get_current_node()["index"],
            generation=self.refresh_state(self.refresh_site(current))["done"], bought=self.shop_bought_items(current),
            start=current["game"]["start"],
        )
        goods = shop_content(event)["goods"]
        discount_goods(opening_roguelike_theme(self.theme_id), current["inventory"], goods)
        return goods

    def rlv2_refreshShop(self):
        super().rlv2_refreshShop()
        current = self.player_data["rlv2"]["current"]
        if self.response.get("result") != 1 and self.get_current_node()["type"] == BLACKFLOW_SCRAP_SHOP:
            save_blackflow_scrap_shop(
                self.player_data.extra_save.save_obj[RUN_PROGRESS], current["player"]["pending"][0],
                zone=current["player"]["cursor"]["zone"], node_id=self.get_current_node()["index"],
            )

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
        return goods

    def blackflow_merchant_gone(self):
        """Whether the shelf under the cursor has no merchant: he is gone, or he took this one along."""
        run = self.player_data.extra_save.save_obj.get(RUN_PROGRESS, {})
        if merchant_gone(run):
            return True
        if BLACKFLOW_EMPTIED_SHOPS not in run:
            return False
        zone = self.player_data["rlv2"]["current"]["player"]["cursor"]["zone"]
        return f"{zone}:{self.get_current_node()['index']}" in run[BLACKFLOW_EMPTIED_SHOPS]

    def mark_refreshable_shop(self, current):
        gone = self.blackflow_merchant_gone()
        if self.node_type_name(self.get_current_node()) == "SHOP" and (gone or self.can_battle_merchant(current)):
            pending = current["player"]["pending"].copy()
            pending[0] = as_battle_shop(pending[0])
            if gone:
                desert_shop(shop_content(pending[0]))
            else:
                shop_content(pending[0])["canBattle"] = True
            current["player"]["pending"] = pending
        super().mark_refreshable_shop(current)

    def can_battle_merchant(self, current):
        if not self.has_blackflow_route() or current["game"]["mode"] != "NORMAL":
            return False
        outer = self.player_data["rlv2"]["outer"][self.theme_id]
        rewards = outer["bank"]["reward"] if "bank" in outer else {}
        return SHOP_BATTLE_BANK_REWARD in rewards and bool(rewards[SHOP_BATTLE_BANK_REWARD])

    def rlv2_shopBattleStart(self):
        """Turn the open merchant shelf into an offered battle on the same node."""
        current = self.player_data["rlv2"]["current"]
        if self.offered_node_battle(current) is not None:
            return self.replay_floor_arrival(current)
        event = opening_roguelike_pending(current, "SHOP")
        shop = shop_content(event) if event is not None else {}
        if "canBattle" not in shop or not shop["canBattle"] or not self.can_battle_merchant(current):
            return self.unavailable_theme_action()
        player = current["player"]
        node = self.get_current_node()
        stage_id = shop_battle_stage(self.logical_floor(player["cursor"]["zone"]))
        self.player_data.extra_save.save_obj[RUN_PROGRESS][BLACKFLOW_SHOP_BATTLE] = {
            "phase": "offered", "zoneIndex": player["cursor"]["zone"], "nodeId": node["index"],
            "goods": unsold_goods(shop),
        }
        self.offer_node_battle(current, stage_id)

    def offer_node_battle(self, current, stage_id):
        """Open the battle page on the current node, whose type stays."""
        self.get_current_node()["stage"] = stage_id
        self.offer_battle(current, stage_id)

    def offer_battle(self, current, stage_id):
        current["player"]["state"] = "PENDING"
        current["player"]["pending"] = [{"index": "e_4", "type": "BATTLE", "content": {
            "battle": {"state": 0, "stageId": stage_id},
        }}]

    def offer_awaited_battle(self, current):
        """Offer the battle waiting on the own cell when no points are left; the client enters no cell without them."""
        progress = self.player_data.extra_save.save_obj[RUN_PROGRESS]
        if (
            not progress.get("awaiting_battle") or current["player"]["state"] != "WAIT_MOVE"
            or current["module"]["gridZone"]["stepRemain"] or self.blackflow_hunt_location(current) is None
        ):
            return
        stage_id = self.node_stage(self.get_current_node())
        if stage_id is not None:
            del progress["awaiting_battle"]
            self.offer_battle(current, stage_id)

    def offered_node_battle(self, current):
        event = opening_roguelike_pending(current, "BATTLE")
        battle = event["content"]["battle"] if event is not None else {}
        if "stageId" not in battle or battle["state"] != 0:
            return None
        return battle["stageId"] if self.node_stage(self.get_current_node()) == battle["stageId"] else None

    def reopen_interrupted_battle(self):
        """Offer a battle again that was left with no points; the client enters no cell without them."""
        if not self.has_blackflow_route():
            return
        current = self.player_data["rlv2"]["current"]
        self.offer_awaited_battle(current)
        event = opening_roguelike_pending(current, "BATTLE")
        if (
            event is None or event["content"]["battle"]["state"] != 1
            or current["module"]["gridZone"]["stepRemain"]
        ):
            return
        battle = event["content"]["battle"]
        stage_id = battle["stageId"] if "stageId" in battle else self.node_stage(self.get_current_node())
        if stage_id is None:
            return
        state = self.blackflow_hunt_state()
        hunt = state.get("encounter") if state is not None else None
        if hunt and hunt["phase"] == "active":
            state["encounter"] = {**hunt, "phase": "offered"}
            self.get_current_node()["stage"] = stage_id
        self.offer_battle(current, stage_id)

    def start_node_battle(self, current, stage_id):
        node = self.get_current_node()
        route = self.request_json.get("route")
        if (
            not isinstance(route, list) or [str(step) for step in route] != [node["index"]]
            or self.request_json.get("stageId") not in (None, "", stage_id)
            or not self.blackflow_battle_squad_available()
        ):
            return self.movement_error()
        self.request_json["stageId"] = stage_id
        self.start_battle_pending(bound_stage_id=stage_id)

    def survive_defeat(self, current, stage):
        if not super().survive_defeat(current, stage):
            return False
        progress = self.player_data.extra_save.save_obj[RUN_PROGRESS]
        node = self.get_current_node()
        concede_resident_battle(progress, **self.blackflow_resident_location(current, self.node_stage(node)))
        surrender_shop_battle(progress, zone_index=current["player"]["cursor"]["zone"], node_id=node["index"])
        return True

    def loot_merchant(self, current, stage_id):
        battle = self.player_data.extra_save.save_obj[RUN_PROGRESS].get(BLACKFLOW_SHOP_BATTLE)
        if stage_id not in SHOP_BATTLE_REWARDS or battle is None or battle["phase"] != "offered":
            return
        safes, escaped = blackflow_shop_loot(self.player_data, self.request_json, stage_id)
        if escaped:
            apply_run_resource(current["player"]["property"], "GOLD", -STOLEN_GOLD)
        seed = f"{self.procedural_seed()}:{battle['zoneIndex']}:{battle['nodeId']}:loot"
        battle.update(phase="won", goods=free_goods(battle["goods"], safes, seed))

    def finish_merchant_battle(self, current, battle):
        """Show the looted goods after the battle reward, or leave at once when no safe was taken."""
        if battle["goods"]:
            current["player"]["pending"] = [free_shop_event(battle["goods"])]
            return
        self.leave_looted_shop(current, None)

    def leave_looted_shop(self, current, event):
        run = self.player_data.extra_save.save_obj[RUN_PROGRESS]
        battle = run.get(BLACKFLOW_SHOP_BATTLE)
        if battle is None or battle["phase"] != "won":
            return False
        battle.update(phase="over", goods=[])
        node = self.get_current_node()
        node["type"] = GRID_EMPTY
        del node["stage"]
        current["player"]["state"] = "WAIT_MOVE"
        current["player"]["pending"] = []
        self.leave_node()
        return True

    def entered_node_type(self):
        # The client shows a finished cell as an empty one.
        return "EMPTY" if self.blackflow_node_completed(self.get_current_node()) else super().entered_node_type()

    def move_to_shop(self):
        if self.blackflow_node_completed(self.get_current_node()):
            return
        super().move_to_shop()
        scrap = current_blackflow_scrap(self.player_data)
        if scrap is None:
            return
        current = self.player_data["rlv2"]["current"]
        band = blackflow_selected_band(current)
        if band in BLACKFLOW_TRADE_GIFT_BANDS:
            add_blackflow_scrap(scrap, blackflow_scrap_progress(self.player_data), BLACKFLOW_MOSS_BALL)
        self.refresh_trade_recycle_goods(current, scrap)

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
        if self.node_type_name(node) != "SHOP" or self.blackflow_merchant_gone():
            return False
        if blackflow_selected_band(current) in BLACKFLOW_TRADE_CAPACITY:
            return True
        # Floors built before the layouts keep their free shop on the start cell.
        start_shop = self.layout_start(cursor["zone"]) is None and cursor["position"].copy() == {"x": 0, "y": 0}
        return not (
            "zone_end" in node or start_shop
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
        prop = player["property"]
        quote = quote_blackflow_scrap_sale(scrap, recycle, expanded=self.blackflow_relic_grade(current) is not None)
        if quote is None:
            return None
        if effect is not None:
            quote = warehouse_sale_quote(quote, effect["salePercent"])
        run = self.player_data.extra_save.save_obj[RUN_PROGRESS]
        effects = passive_sale(scrap, quote=quote)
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
        progress.setdefault("saleReceipts", []).append(
            {"zone": cursor["zone"], "nodeId": node["index"], "instIds": recycle.copy()},
        )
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
        # Finished cells behind the player may show the same stage.
        matches = [
            key for key in grid_links(nodes)[origin_id]
            if self.node_stage(nodes[key]) == stage_id and self.node_requires_battle(nodes[key])
        ]
        return matches if len(matches) == 1 else []

    def grid_step(self, nodes, before, after):
        return after in grid_links(nodes)[before]

    def convert_gridZone_req(self, *, battle=False):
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
        active = scrap["activeVehicle"]
        inst_id = active["instId"] if "instId" in active else None
        inventory = scrap["inventory"]
        nodes = current["map"]["zones"][str(cursor["zone"])]["nodes"]
        if battle and self.request_json.get("route", ()) is None and active["isWalk"]:
            # The native direct-battle flow can omit the path for an adjacent selected stage.
            route = self.blackflow_walk_battle_route(current, nodes, origin_id)
            if route:
                self.request_json["route"] = route
        # The player's own cell names a merchant or a waiting battle, not a jump.
        random_jump = (
            not active["isWalk"] and inst_id in inventory and inventory[inst_id]["id"] == QUIET_VEHICLE
            and route[-1:] != [origin_id]
        )
        if not route and not random_jump:
            return self.movement_error()
        if random_jump:
            if battle:
                return self.movement_error()
            # The client names the cell that was tapped, but the part goes to a drawn event or empty cell.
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
        self.vehicle_landing = {**landing, "itemId": item_id}
        return True

    def blackflow_step_cost(self, position):
        current = self.player_data["rlv2"]["current"]
        cursor = current["player"]["cursor"]["position"]
        if cursor is None or cursor.copy() == position:
            return 0
        if self.vehicle_landing is not None:
            return 0 if self.blackflow_free_landing(current) else self.vehicle_landing["step"]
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
            target = self.entered_node_type()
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
        treasure["instanceId"] = add_blackflow_scrap(
            scrap, blackflow_scrap_progress(self.player_data), treasure["itemId"],
        )
        node = self.get_current_node()
        if "attach" in node:
            node["attach"] = [mark for _, mark in node["attach"] if mark != BLACKFLOW_TREASURE_MARK]

    def spend_vehicle_landing(self, current):
        landing = self.vehicle_landing
        scrap = current_blackflow_scrap(self.player_data)
        run = self.player_data.extra_save.save_obj[RUN_PROGRESS]
        effects = passive_landing(
            scrap, landing=landing, target_type=self.blackflow_vehicle_target_type(self.get_current_node()),
        )
        spent = blackflow_vehicle_spend(scrap, landing, breaks=has_route_relic(current, sun_route.PACT_RELIC))
        if spent is None:
            raise RuntimeError("Accepted Blackflow landing lost its vehicle")
        if spent:
            self.replace_broken_vehicle(current, landing["instId"])
        player = current["player"]
        item_id = landing["itemId"]
        if item_id == QUIET_VEHICLE:
            self.response.setdefault("pushMessage", []).append({"path": "rlv2VehicleRandMove", "payload": {}})
        elif item_id == "rogue_6_scrap_M_09":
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
        self.apply_blackflow_passives(current, run, effects)
        if effects["buffs"] or effects["battleRelics"]:
            progress["battleEffect"] = {"zone": zone, "nodeId": destination_id, "effects": effects}
        self.record_node_fact("scrap_move", itemId=item_id)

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
            item_id = pioneer_scrap_draw("pool_scrap_3", seed, start=current["game"]["start"])
            add_blackflow_scrap(scrap, progress, item_id)
        self.grant_blackflow_relics(current, run, effects["rareRelics"], rare=True)
        self.grant_blackflow_relics(current, run, effects["relics"])

    def grant_blackflow_relics(self, current, run, count, *, rare=False):
        if not count:
            return
        candidates = [
            item_id for item_id, rarity in self.blackflow_relic_candidates(current)
            if not rare or rarity in ("RARE", "SUPER_RARE")
        ]
        rng = Random(f"{run['map_seed']}:passive:{len(run.get('facts', ()))}")
        for item_id in rng.sample(candidates, min(count, len(candidates))):
            self.add_run_relic(item_id)
            record_opening_roguelike_fact(self.player_data, "item_gain", itemId=item_id, count=1, source="scrap")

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
            # Runs started under the first layout have no hunt record.
            return self.player_data.extra_save.save_obj[RUN_PROGRESS].setdefault(BLACKFLOW_HUNT, {})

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

    def next_blackflow_hunt(self, current, *, empty_step=False):
        state = self.blackflow_hunt_state()
        if state is None:
            return
        player = current["player"]
        progress = self.player_data.extra_save.save_obj[RUN_PROGRESS]
        if player["state"] != "WAIT_MOVE" or len(player["pending"]) or progress.get("awaiting_battle"):
            return
        location = self.blackflow_hunt_location(current)
        if location is None:
            return
        zone = current["map"]["zones"][str(location["zoneIndex"])]
        cursor = player["cursor"]
        # Before the first step on a floor the trace is empty or ends on the floor before.
        if len(player["trace"]):
            last = player["trace"][-1]
            if last["zone"] == cursor["zone"] and last["position"].copy() != cursor["position"].copy():
                return
        grid = current["module"]["gridZone"]
        if grid["stepRemain"] and not empty_step:
            return
        return blackflow_hunt_offer(
            state.get("encounter"), location=location, grid=grid, zone=zone.copy(), stages=opening_roguelike_theme(self.theme_id)["stages"],
            seed=progress.get("map_seed"), empty_step=empty_step,
        )

    def queue_blackflow_hunt(self, current):
        hunt = self.next_blackflow_hunt(current)
        if hunt is not None:
            self.blackflow_hunt_state()["encounter"] = hunt
            show_blackflow_hunt(current, hunt)
            current["player"]["state"] = "PENDING"
            current["player"]["pending"] = [{"index": "e_4", "type": "BATTLE", "content": {
                "battle": {"state": 0, "stageId": hunt["stageId"]},
            }}]

    def rlv2_gridZone_readStepZero(self):
        if not self.has_blackflow_route():
            return
        current = self.player_data["rlv2"]["current"]
        if self.current_blackflow_portal(current) is not None:
            return self.leave_blackflow_portal(current)
        grid = current["module"]["gridZone"]
        if grid["needConfirmStepZero"]:
            grid["needConfirmStepZero"] = false
            self.queue_blackflow_hunt(current)

    def rlv2_gridZone_emptyStep(self):
        current = self.player_data["rlv2"]["current"]
        inside = self.current_blackflow_portal(current) is not None
        if not (self.blackflow_portal_idle(current) if inside else self.next_blackflow_hunt(current, empty_step=True)):
            self.response.update(result=1, error="Unavailable Blackflow pursuit")
            return
        # The client opens the pursuit, or the way back, only with the reply to readStepZero.
        grid = current["module"]["gridZone"]
        grid["stepRemain"], grid["needConfirmStepZero"] = 0, true

    def rlv2_gridZone_moveAndBattleStart(self):
        current = self.player_data["rlv2"]["current"]
        state = self.blackflow_hunt_state()
        hunt = state.get("encounter") if state is not None else None
        if not hunt or hunt["phase"] not in ("offered", "active"):
            if (stage_id := self.offered_node_battle(current)) is not None:
                return self.start_node_battle(current, stage_id)
            return super().rlv2_gridZone_moveAndBattleStart()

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
            return self.replay_player_pending(current["player"], current["player"]["cursor"]["position"].copy())
        started = blackflow_hunt_start(hunt, location=location, stage_id=stage)
        if started is None or battle["state"] != 0:
            return self.movement_error()
        self.request_json["stageId"] = started["stageId"]
        self.start_battle_pending(bound_stage_id=started["stageId"])
        state["encounter"] = started

    def rlv2_battleFinish(self):
        state = self.blackflow_hunt_state()
        hunt = state.get("encounter") if state is not None else None
        if not hunt or hunt["phase"] != "active":
            return super().rlv2_battleFinish()

        current = self.player_data["rlv2"]["current"]
        pending = opening_roguelike_pending(current, "BATTLE")
        battle = pending["content"]["battle"] if pending is not None else None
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
        prop = current["player"]["property"]
        remaining_hp, shield = life_after_battle(
            opening_roguelike_theme(self.theme_id), current, battle, remaining_hp,
        )
        shield_lost = prop["shield"] - shield
        perfect = won and remaining_hp is not None and remaining_hp >= prop["hp"]["current"]
        progress = self.player_data.extra_save.save_obj[RUN_PROGRESS]
        plan = blackflow_hunt_after_battle(hunt, seed=self.procedural_seed(), result={
            **location, "stageId": battle["stageId"], "won": won, "reportId": report_id,
        })
        if plan is None or report_id in progress.get("acceptedBattleReports", ()):
            return self.unavailable_theme_action()

        progress.setdefault("acceptedBattleReports", []).append(report_id)
        self.release_employed(battle_journal(self.request_json))
        state["encounter"] = plan["hunt"]
        hp = prop["hp"]
        damage = 0
        if remaining_hp is not None:
            damage = max(0, hp["current"] - remaining_hp)
            hp["current"] = min(remaining_hp, hp["max"])
        if shield_lost:
            prop["shield"] = shield
        battle_type = "cntBattleBoss" if hunt.get("bossStageId") else "cntBattleNormal"
        self.count_relic_battle(current, battle_type, won=won, perfect=perfect)
        if won:
            cleared = progress.setdefault("clearedStages", {})
            cleared[hunt["stageId"]] = cleared.get(hunt["stageId"], 0) + 1
        record_opening_roguelike_visit(self.player_data, battle_type, kills, arrived=False)
        facts = blackflow_battle_facts(
            self.player_data, self.request_json, hunt["stageId"], won=won, damage=damage,
            remaining_hp=remaining_hp,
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
        self.count_blackflow_stage(current, hunt["stageId"], pursuit=True)
        known = self.recruit_slots()
        if plan["ticketId"] is not None:
            self.add_run_ticket(plan["ticketId"], "battle")
            reward = {
                "earn": {"damage": damage, "hp": -damage, "shield": -shield_lost, "exp": 0,
                         "populationMax": 0, "squadCapacity": 0, "maxHpUp": 0},
                "rewards": [], "show": "1", "state": 0, "isPerfect": int(damage == 0),
            }
        else:
            reward = opening_battle_rewards(
                self.player_data, opening_roguelike_theme(self.theme_id), current, "cntBattleBoss",
                stage_id=hunt["stageId"], drops=self.battle_drops(current, hunt["stageId"]),
            )
            reward["earn"]["damage"] = damage
            reward["earn"]["hp"] -= damage
            reward["earn"]["shield"] -= shield_lost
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

    def blackflow_resident_adjacency(self, progress, zone_index, nodes):
        # Floors from before the layouts keep their one-way lines.
        if str(zone_index) in progress.get(BLACKFLOW_LAYOUTS, {}):
            return grid_links(nodes)
        return {
            key: [
                self.get_node_idx(pos["x"], pos["y"]) for pos in node["next"]
                if pos.get("hidden") != "HIDE" and not pos.get("key")
                and self.get_node_idx(pos["x"], pos["y"]) in nodes
                and sum(abs(pos[axis] - node["pos"][axis]) for axis in ("x", "y")) == 1
            ]
            for key, node in nodes.items()
        }

    def blackflow_resident_landing_nodes(self, progress, zone_index, nodes):
        start = zone_start(progress, zone_index)
        return {
            key for key, node in nodes.items()
            if node["pos"] != start and not node.get("zone_end") and not node.get("stage")
            and node["type"] in (GRID_EMPTY, EMPLOY, BLACKFLOW_LIGHT)
            and not on_blackflow_island(progress, zone_index, node["pos"])
        }

    def advance_blackflow_residents(self, current, progress, path):
        player = current["player"]
        zone_index = str(player["cursor"]["zone"])
        if not blackflow_residents_roam(progress, zone_index):
            return
        zone = current["map"]["zones"][zone_index]
        nodes = zone["nodes"].copy()
        grid_nodes = current["module"]["gridZone"]["zones"][zone["id"]]["nodes"]
        migrate_blackflow_residents(
            progress, zone_index=zone_index, seed=self.procedural_seed(), move_number=len(player["trace"]),
            adjacency=self.blackflow_resident_adjacency(progress, zone_index, nodes),
            eligible=self.blackflow_resident_landing_nodes(progress, zone_index, nodes),
            grid_nodes=grid_nodes, traversed=set(path),
        )
        self.show_blackflow_residents(zone_index, grid_nodes)

    def place_blackflow_residents(self, zone, floor, seed, progress, grid_nodes):
        """Draw the residents of a floor built from a layout and mark their grid cells."""
        nodes = zone["nodes"]
        start = zone_start(progress, zone["index"])
        cells = self.blackflow_resident_landing_nodes(progress, zone["index"], nodes)
        boss = self.get_node_type_int(self.theme_id, self.NodeType.BOSS_BATTLE)
        markers = draw_blackflow_residents(
            progress, floor=floor, zone_index=zone["index"], seed=seed, links=grid_links(nodes),
            start=self.get_node_idx(start["x"], start["y"]),
            exits={
                key for key, node in nodes.items()
                if node.get("zone_end") or node["type"] == boss
            },
            empty_nodes={key for key in cells if nodes[key]["type"] == GRID_EMPTY}, roaming_nodes=cells,
        )
        for node_id, marker in markers.items():
            grid_nodes[node_id]["content"]["savage"] = marker
        self.show_blackflow_residents(zone["index"], grid_nodes)

    def show_blackflow_residents(self, zone_index, grid_nodes):
        """Residents are observable at once, wherever they stand."""
        for node_id, node in self.player_data["rlv2"]["current"]["map"]["zones"][str(zone_index)]["nodes"]:
            if "visibility" in node and node["visibility"] and "savage" in grid_nodes[node_id]["content"]:
                node["visibility"] = 0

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
        if node["type"] == BLACKFLOW_FINAL:
            return "FINAL"
        if node["type"] == BLACKFLOW_EVACUATE:
            return "EVACUATE"
        if node["type"] == BLACKFLOW_DOOR:
            return "DOOR"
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

    def visit_blackflow_light(self, current, progress):
        cursor = current["player"]["cursor"]
        zone = current["map"]["zones"][str(cursor["zone"])]
        self.reveal_blackflow_light(zone, current, progress, visited=True)
        grid = current["module"]["gridZone"]
        grid["stepRemain"] += 1
        grid["needConfirmStepZero"] = false

    def enter_quiet_corner(self):
        """Lead a random jump of 小八界 to 安眠一隅; the run keeps its place on the map."""
        scrap = current_blackflow_scrap(self.player_data) if self.ordinary_blackflow_run() else None
        if scrap is None:
            return False
        current = self.player_data["rlv2"]["current"]
        player, active = current["player"], scrap["activeVehicle"]
        cursor = player["cursor"]
        pending = opening_roguelike_pending(current, "SCENE")
        if pending is not None and pending["content"]["scene"]["id"] == QUIET_ENTRY:
            self.replay_player_pending(player, cursor["position"].copy())
            return True
        route = self.request_json.get("route")
        if (
            player["state"] != "WAIT_MOVE" or cursor["position"] is None or active["isWalk"]
            or route and str(route[-1]) == self.get_node_idx(cursor["position"]["x"], cursor["position"]["y"])
            or scrap["inventory"][active["instId"]]["id"] != QUIET_VEHICLE
            or self.player_data.extra_save.save_obj[RUN_PROGRESS].get("awaiting_battle")
            or self.logical_floor(cursor["zone"]) > QUIET_LAST_FLOOR or self.current_blackflow_portal(current)
            or not finds_quiet_corner(self.procedural_seed(), cursor["zone"], active["instId"])
        ):
            return False
        # The client opens a page by the kind and state of the cell; the way out leaves this floor for good.
        node = self.get_current_node()
        zone = current["map"]["zones"][str(cursor["zone"])]
        node["type"] = INCIDENT
        current["module"]["gridZone"]["zones"][zone["id"]]["nodes"][node["index"]]["state"] = 0
        player["state"] = "PENDING"
        player["pending"] = [self.blackflow_scene(current, QUIET_ENTRY)]
        self.record_node_fact("scrap_move", itemId=QUIET_VEHICLE)
        return True

    def leave_quiet_corner(self):
        """The way out leads to the next floor and its weather 美丽新大地."""
        if weather := self.player_data.extra_save.save_obj[RUN_PROGRESS].get(BLACKFLOW_WEATHER):
            weather["laterWeather" if weather.get("nextWeather") else "nextWeather"] = WEATHER_NEW_LAND
        self.convert_blackflow_points(self.player_data["rlv2"]["current"])
        self.leave_node(advance_floor=True)

    def rlv2_gridZone_moveTo(self):
        if self.enter_quiet_corner():
            return
        if self.convert_gridZone_req():
            self.rlv2_moveTo()

    def rlv2_moveTo(self):
        if self.enter_starting_shop() or self.reenter_blackflow_passage():
            return
        super().rlv2_moveTo()
        if not self.has_blackflow_route() or self.response.get("result") == 1 or self.replay_delta is not None:
            return
        current = self.player_data["rlv2"]["current"]
        self.offer_awaited_battle(current)
        node = self.get_current_node()
        if self.blackflow_nonempty_resident(node) or self.enter_employ_node():
            return
        if self.blackflow_node_completed(node):
            return
        progress = self.player_data.extra_save.save_obj[RUN_PROGRESS]
        if self.enter_blackflow_event(current, node):
            return
        if node["type"] in BLACKFLOW_PASSAGES:
            self.enter_blackflow_passage(current, node)
            return
        if node["type"] == PORTAL_NODE:
            self.open_blackflow_portal(current, node)
            return
        zone = current["map"]["zones"][str(current["player"]["cursor"]["zone"])]
        if node["type"] == BLACKFLOW_SCRAP_SHOP:
            effect = self.blackflow_shop_effect(current)
            event = blackflow_scrap_shop_event(
                progress, zone=zone["index"], node_id=node["index"],
                removed_slots=effect["removedSlots"] if effect else 0, start=current["game"]["start"],
            )
            discount_goods(opening_roguelike_theme(self.theme_id), current["inventory"], shop_content(event)["goods"])
            save_blackflow_scrap_shop(progress, event, zone=zone["index"], node_id=node["index"])
            current["player"]["state"] = "PENDING"
            current["player"]["pending"] = [event]
            self.mark_refreshable_shop(current)
            self.refresh_trade_recycle_goods(current, current["module"]["scrap"])
            return
        if node["type"] == BLACKFLOW_LIGHT:
            self.visit_blackflow_light(current, progress)
            self.leave_node()
            return
        if node["type"] in (BLACKFLOW_STORY, BLACKFLOW_STORY_HIDDEN, INCIDENT, DUEL_NODE) and "realContent" in node:
            scene = node["realContent"]["scene"]
            if scene in BLACKFLOW_SCOUT_CHOICES and (
                not self.current_blackflow_expedition() or self.has_sun_prayer(current)
            ):
                return
            if scene == INFORMANT_SCENE:
                progress[BLACKFLOW_RULES][INFORMANT_MET] = True
            pending = self.blackflow_sun_scene(current, scene)
            if pending is None:
                if scene not in BLACKFLOW_SCENES:
                    return
                pending = self.blackflow_scene(current, scene, marked=blackflow_truth_marked(zone))
                if (family := incident_family(scene)) is not None:
                    met = progress.setdefault(BLACKFLOW_INCIDENTS, [])
                    if family not in met:
                        met.append(family)
            current["player"]["state"] = "PENDING"
            current["player"]["pending"] = [pending]

    def blackflow_relic_grade(self, current):
        return current["game"]["modeGrade"] if self.ordinary_blackflow_run() else None

    def blackflow_relic_candidates(self, current):
        return available_run_relics(
            opening_roguelike_theme(self.theme_id), current["inventory"], grade=current["game"]["modeGrade"],
            run_progress=self.player_data.extra_save.save_obj.get(RUN_PROGRESS, {}),
        )

    def blackflow_precious_relics(self, current):
        return [item_id for item_id, rarity in self.blackflow_relic_candidates(current) if rarity == "SUPER_RARE"]

    def blackflow_chart_relics(self, current):
        return sun_route.chart_relic_weights(self.blackflow_relic_candidates(current))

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
        super().rlv2_shopAction()
        self.refresh_trade_recycle_goods(current, current["module"]["scrap"])

    def blackflow_scene(self, current, scene, *, marked=False):
        return blackflow_choice_pending(
            scene, marked=marked, disabled=self.blackflow_unavailable_choices(current, scene),
            hidden=set(self.blackflow_hidden_choices(current, scene)), prop=current["player"]["property"],
        )

    def blackflow_hidden_choices(self, current, scene):
        if scene == QUIET_ENTRY:
            yield KEY_CHOICE if has_route_relic(current, MASTER_KEY) else GOLD_CHOICE
        if incident_family(scene) is not None:
            yield from hidden_incident_choices(
                scene, self.blackflow_incident_seed(current), prop=current["player"]["property"],
                held_parts={item["id"] for _, item in current["module"]["scrap"]["inventory"]},
            )

    def blackflow_unavailable_choices(self, current, scene):
        prop = current["player"]["property"]
        inventory = current["module"]["scrap"]["inventory"]
        yield from self.locked_incident_choices(current, BLACKFLOW_SCENES.get(scene, ()))
        if scene == VILLAGE_SCENE and prop["gold"] < 1:
            yield VILLAGE_CHOICE
        for choice in BLACKFLOW_SCENES.get(scene, ()):
            if choice in CEREMONY_OFFERS and not has_route_relic(current, CEREMONY_OFFERS[choice][0]):
                yield choice
        if scene == "scene_ro6_end2_2" and not has_route_relic(current, sun_route.PACT_RELIC):
            yield BLACKFLOW_HARD_OFFER
        if scene == sun_route.CHART_SCENE and not self.blackflow_chart_relics(current):
            yield sun_route.CHART_RELIC_CHOICE
        if scene == "scene_ro6_end1_enter":
            if prop["gold"] < 50:
                yield "choice_ro6_end1_1"
            if not self.blackflow_relic_candidates(current):
                yield "choice_ro6_end1_2"
        if scene == "scene_ro6_normal1_enter":
            if prop["hp"]["current"] <= 2:
                yield "choice_ro6_normal1_1"
            if prop["gold"] < 8:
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
        if choice in INCIDENT_TRADES:
            return self.trade_blackflow_incident(current, choice, rng)
        if scene == "scene_ro6_normal1_enter":
            progress[BLACKFLOW_RULES]["houseSeen"] = True
        if choice == "choice_ro6_bomb1_1":
            relic_id = BLACKFLOW_ALPHA
        elif choice == sun_route.RESCUE_CHOICE:
            hp = prop["hp"]
            hp["max"] = max(1, (hp["max"] + 1) // 2)
            hp["current"] = min(hp["current"], hp["max"])
            progress[sun_route.BLACKFLOW_SUN]["explorer"] = "alive"
            relic_id = sun_route.RESCUE_RELIC
        elif choice == "choice_ro6_revive_3":
            progress[sun_route.BLACKFLOW_SUN]["rescueDeclined"] = True
        elif choice == sun_route.CHART_RELIC_CHOICE:
            relic_id = weighted_sample(rng, self.blackflow_chart_relics(current))[0]
        elif choice == sun_route.BLUEPRINT_CHOICE:
            relic_id = sun_route.BLUEPRINT_RELIC
        elif choice == VILLAGE_CHOICE:
            receipt["goldCost"] = prop["gold"]
            relic_id = GODDESS_RELIC
        elif choice in CEREMONY_OFFERS:
            handed, effect = CEREMONY_OFFERS[choice]
            relics = current["inventory"]["relic"]
            del relics[next(slot for slot, item in relics if item["id"] == handed)]
            progress.setdefault(BLACKFLOW_TUNING, []).append(effect)
        elif choice == KEY_CHOICE:
            relic_id = MASTER_KEY
        elif choice in QUIET_REWARDS:
            self.response["items"] = [self.grant_blackflow_event_reward(current, *QUIET_REWARDS[choice])]
        elif choice == "choice_ro6_bomb1_2":
            scrap_id = informant_scrap_draw(rng.getrandbits(64), current["game"]["start"])
        elif choice in QUIET_PART_CHOICES:
            # The run leaves this floor next, so the part must outlast it.
            while (scrap_id := informant_scrap_draw(rng.getrandbits(64), current["game"]["start"])) in LOCAL_VEHICLES:
                pass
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
            if not weather:
                return None
            if choice.endswith("_1"):
                apply_run_resource(prop, "GOLD", 30)
                self.response["items"] = [{"id": "rogue_6_gold", "count": 30, "type": "GOLD"}]
            else:
                inventory = scrap["inventory"]
                slot = next(slot for slot, item in inventory if item["id"] == "rogue_6_scrap_G_01")
                del inventory[slot]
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
        elif "realContent" in node and node["realContent"]["scene"] == sun_route.BUTTON_SCENE:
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
            if self.get_current_node()["type"] == BLACKFLOW_FINAL:
                self.show_blackflow_exit(current, following)
            else:
                player["pending"] = [self.blackflow_sun_scene(current, following)]
        elif stage := plan.get("stageId"):
            node = self.get_current_node()
            node["stage"] = stage
            node["type"] = self.get_node_type_int(self.theme_id, self.NodeType.BATTLE)
            del node["realContent"]
            player["state"] = "WAIT_MOVE"
            player["pending"] = []
            progress["awaiting_battle"] = True
            self.offer_awaited_battle(current)
        elif plan.get("leaveNode"):
            self.finish_opening_scene()

    def rlv2_selectChoice(self):
        if not self.has_blackflow_route():
            return super().rlv2_selectChoice()
        current = self.player_data["rlv2"]["current"]
        pending = opening_roguelike_pending(current, "SCENE")
        choice_id = self.request_json.get("choice")
        scene_id = pending["content"]["scene"]["id"] if pending is not None else None
        if self.select_blackflow_portal(current, pending, choice_id):
            if self.response.get("result") == 1:
                return self.movement_response()
            return
        if self.select_blackflow_event(current, pending, choice_id):
            if self.replay_delta is not None or self.response.get("result") == 1:
                return self.movement_response()
            return
        if self.select_blackflow_exit(current, pending, choice_id):
            if self.response.get("result") == 1:
                return self.movement_response()
            return
        if self.current_blackflow_sun() is not None:
            if scene_id in SUN_FINAL_SCENES or scene_id in SUN_BUTTON_SCENES:
                return self.select_blackflow_sun_scene(current, scene_id, choice_id)
            if choice_id in SUN_PRAYER_CHOICES:
                self.unavailable_theme_action()
                return self.movement_response()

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
        # Parts can be thrown away while the scene is open.
        closed = {
            *self.blackflow_unavailable_choices(current, scene_id), *self.blackflow_hidden_choices(current, scene_id),
        }
        if choice_id in closed:
            return self.unavailable_theme_action()
        shown = pending["content"]["scene"]["choices"]
        if choice_id not in shown or not shown[choice_id]:
            return self.unavailable_theme_action()
        receipt = self.resolve_blackflow_event(current, scene_id, choice_id)
        if receipt is None:
            return self.unavailable_theme_action()
        self.record_node_fact("choice_resolve", sceneId=scene_id, choiceId=choice_id, **receipt)
        if choice_id == EXPEDITION_CHOICE:
            player["pending"] = [blackflow_expedition_pending(), *player["pending"].copy()]
            return
        choice = opening_roguelike_theme(self.theme_id)["choices"][choice_id]
        if next_scene := choice["nextSceneId"] or next_quiet_scene(
            choice_id, self.procedural_seed(), player["cursor"]["zone"],
        ) or choice_id == LAST_COIN and lake_answer(
            self.blackflow_incident_seed(current), precious=bool(self.blackflow_precious_relics(current)),
        ):
            player["pending"] = [self.blackflow_scene(current, next_scene)]
            return
        if stages := INCIDENT_BATTLES.get(choice_id, DUEL_BATTLES.get(choice_id)):
            stage = Random(f"{self.blackflow_incident_seed(current)}:battle").choice(stages)
            return self.offer_node_battle(current, stage)

        player["state"] = "WAIT_MOVE"
        player["pending"] = []
        if choice_id in (BLACKFLOW_ALT_CHOICE, BLACKFLOW_HARD_CHOICE):
            node = self.get_current_node()
            node["stage"] = BLACKFLOW_ALT_STAGE if choice_id == BLACKFLOW_ALT_CHOICE else BLACKFLOW_HARD_STAGE
            node["type"] = self.get_node_type_int(self.theme_id, self.NodeType.BOSS_BATTLE)
            # The small map drew a line from this cell to the boss; a layout keeps the lines the client drew.
            if self.layout_start(player["cursor"]["zone"]) is None:
                node["next"] = []
            del node["realContent"]
            player["toEnding"] = BLACKFLOW_ALT_ENDING
            player["chgEnding"] = true
            self.player_data.extra_save.save_obj[RUN_PROGRESS]["awaiting_battle"] = True
            self.offer_awaited_battle(current)
        elif scene_id == QUIET_END:
            self.leave_quiet_corner()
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
            return
        cursor = current["player"]["cursor"]
        zone = current["map"]["zones"][str(cursor["zone"])]
        for _, node in zone["nodes"]:
            if (
                "zone_end" in node and "realContent" in node
                and node["realContent"]["scene"] in SUN_FINAL_SCENES
            ):
                node["type"] = self.get_node_type_int(self.theme_id, self.NodeType.SHOP)
                del node["realContent"]

    def rlv2_expeditionChoice(self):
        route = self.current_blackflow_expedition()
        current = self.player_data["rlv2"]["current"]
        player = current["player"]
        troop = current["troop"]
        choice = self.request_json.get("choice")
        leave = self.request_json.get("leave", False)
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

        floor = player["cursor"]["zone"] - self.get_zone_idx(0) + 1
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

        self.restore_blackflow_expedition_exit(current)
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
        rewards = [
            {"id": hope_id, "count": result["hope"], "instId": ""},
            {"id": relic_id, "count": 1, "instId": relic_slot},
        ]
        run = self.player_data.extra_save.save_obj[RUN_PROGRESS]
        scrap = current_blackflow_scrap(self.player_data)
        if scrap is not None and has_opening_blackflow_life_game_node(run, BLACKFLOW_BEAK):
            progress = blackflow_scrap_progress(self.player_data)
            scrap_id = pioneer_scrap_draw(
                "first_step", f"{run['map_seed']}:{progress['nextNumber']}:beak", start=current["game"]["start"],
            )
            scrap_slot = add_blackflow_scrap(scrap, progress, scrap_id)
            rewards.append({"id": scrap_id, "count": 1, "instId": scrap_slot})
        troop["expedition"] = [inst for _, inst in troop["expedition"] if inst != actor]
        troop["expeditionReturn"] = {
            "char": [{"instId": actor, "isUpgrade": false, "isCure": false, "isCandle": false}],
            "rewards": rewards,
        }
        troop["hasExpeditionReturn"] = true
        run[BLACKFLOW_EXPEDITION] = result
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

    def blackflow_sun_battle_binding(self, current, stage_id):
        route = self.current_blackflow_sun()
        cursor = current["player"]["cursor"]
        if (
            route is None or self.logical_floor(cursor["zone"]) not in sun_route.ISLAND_FLOORS
            or cursor["position"] is None or not self.has_sun_prayer(current)
            or has_route_relic(current, sun_route.PACT_RELIC)
        ):
            return None
        node = self.get_current_node()
        if sun_route.is_island_battle(stage_id) and route["phase"] == "prayer":
            role = "islandBattle"
        elif (
            stage_id == sun_route.ASH_PIT_STAGE and route["phase"] == "ashPit"
            and route["ashNodeId"] == node["index"]
        ):
            role = "ashPit"
        else:
            return None
        return {
            "floor": self.logical_floor(cursor["zone"]), "nodeId": node["index"], "stageId": stage_id, "role": role,
        }

    def read_opening_battle_result(self, current, pending, stage_id):
        if self.blackflow_sun_battle_binding(current, stage_id) is None:
            return super().read_opening_battle_result(current, pending, stage_id)
        seed = pending["content"]["battle"]["seed"]
        observe = partial(blackflow_sun_observation, expected_seed=seed) if seed is not None else None
        return opening_roguelike_battle_result(
            self.player_data, self.request_json, stage_id, supplemental_observation=observe,
        ), None

    def accepted_battle_route_reward(self, current, stage_id, result, reward):
        self.clear_blackflow_weather(current, stage_id, result, reward)
        if result[0]:
            self.count_blackflow_stage(current, stage_id)
            self.add_notebook_relic(current, reward)
            if self.get_current_node()["type"] == self.get_node_type_int(self.theme_id, self.NodeType.BOSS_BATTLE):
                self.add_point_conversion(current, reward)
        self.loot_merchant(current, stage_id)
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
        if stage_id == AUTOPSY_STAGE and not has_route_relic(current, LIGHT_RELIC):
            return LIGHT_RELIC
        if stage_id in HOUND_STAGES:
            return HOUND_MARK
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
            if binding["role"] == "islandBattle" and plan["route"]["explorer"] != "dead":
                self.add_unearthed_relic(current, binding, reward)
            return plan["rewardRelicId"]

    def battle_drops(self, current, stage_id):
        if not self.ordinary_blackflow_run():
            return ()
        seed = f"{self.blackflow_incident_seed(current)}:{stage_id}"
        event = incident_battle_pay(stage_id, seed) is not None
        drops = incident_battle_relics(stage_id, seed, self.blackflow_relic_candidates(current)) if event else []
        resident, boss = stage_id in RESIDENT_STAGES, stage_id.startswith("ro6_b_")
        elite = stage_id.startswith("ro6_e_")
        certain = event or resident or boss or elite or stage_id == AUTOPSY_STAGE
        if certain or stage_id.startswith("ro6_n_"):
            run = self.player_data.extra_save.save_obj[RUN_PROGRESS]
            # LOCAL: a resident offers the parts of an emergency battle.
            parts = battle_part_draw(
                f"{seed}:part", current["game"]["start"], certain=certain, elite=elite or resident, boss=boss,
                parts=2 + has_opening_blackflow_life_game_node(run, MORE_PARTS),
            )
            if parts:
                drops.append(parts)
        return drops

    def battle_terms(self, current, stage_id):
        """The stage pay of a resident, of the battle against the merchant and of an event battle."""
        progress = self.player_data.extra_save.save_obj[RUN_PROGRESS]
        if BLACKFLOW_RESIDENTS in progress:
            location = self.blackflow_resident_location(current, stage_id)
            if pay := resident_battle_rewards(progress, **location):
                return {"resident_rewards": pay, **resident_terms(stage_id)}
        if stage_id == AUTOPSY_STAGE:
            return {"relic_rule": AUTOPSY_RELICS}
        return {"resident_rewards": SHOP_BATTLE_REWARDS.get(stage_id) or incident_battle_pay(
            stage_id, self.blackflow_incident_seed(current),
        )}

    def add_point_conversion(self, current, reward):
        """Offer the points left after a floor's boss as hope."""
        points = self.convertible_blackflow_points(current)
        if points:
            groups = reward["rewards"]
            groups.append({
                "index": len(groups), "done": False, "exDrop": False, "exDropSrc": "STEP_EXTRA",
                "items": [{"sub": 0, "id": BLACKFLOW_HOPE, "count": points}],
            })

    def add_unearthed_relic(self, current, binding, reward):
        groups = reward["rewards"]
        offered = {item["id"] for group in groups for item in group["items"]}
        candidates = [item_id for item_id, _ in self.blackflow_relic_candidates(current) if item_id not in offered]
        if candidates:
            rng = Random(f"{self.procedural_seed()}:{binding['floor']}:{binding['nodeId']}:unearthed")
            groups.append({
                "index": len(groups), "done": False, "exDrop": False, "exDropSrc": "ADVENTURER_EXTRA",
                "items": [{"sub": 0, "id": rng.choice(candidates), "count": 1}],
            })

    def accept_opening_battle_reward(self, current, reward):
        if reward["id"] == BLACKFLOW_HOPE:
            # The row 行动力转化; points whose row stays unclaimed are turned into hope on leaving.
            current["module"]["gridZone"]["stepRemain"] = 0
        route = self.current_blackflow_sun()
        if route is None or reward["id"] != sun_route.PACT_RELIC:
            return super().accept_opening_battle_reward(current, reward)
        cursor = current["player"]["cursor"]
        node = self.get_current_node()
        if (
            route["phase"] != "resolved" or route.get("pactClaimed")
            or not route.get("reportId") or self.logical_floor(cursor["zone"]) not in sun_route.ISLAND_FLOORS
            or "stage" not in node or node["stage"] != sun_route.ASH_PIT_STAGE
        ):
            return False
        route["pactClaimed"] = True
        return True

    def get_unkeep_buff(self):
        buffs = super().get_unkeep_buff()
        if self.has_blackflow_route():
            current = self.player_data["rlv2"]["current"]
            effects = self.blackflow_battle_passives(current)
            if effects:
                buffs.extend(effects["buffs"])
            progress = self.player_data.extra_save.save_obj[RUN_PROGRESS]
            if self.request_json.get("stageId") == TUNING_BOSS_STAGE:
                relics = opening_roguelike_theme(self.theme_id)["relics"]
                for effect in progress.get(BLACKFLOW_TUNING, ()):
                    buffs.extend(relics[effect]["buffs"].copy())
            weather = progress.get(BLACKFLOW_WEATHER)
            if weather and current["player"]["cursor"]["position"] is not None:
                zone_index = current["player"]["cursor"]["zone"]
                node = self.get_current_node()
                buffs.extend(blackflow_weather_buffs(
                    weather["floors"].get(str(zone_index)), zone_index=zone_index, node_id=node["index"],
                    duel=self.node_type_name(node) == "DUEL",
                ))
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
        for gone in sun_route.sun_hidden_groups(route, [item["id"] for _, item in current["inventory"]["relic"]]):
            buffs.extend(theme["relics"][gone]["buffs"].copy())
        buffs.extend(buff.copy() for _, buff in theme["relics"][item]["buffs"] if buff["key"] in keys)
        return buffs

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

    def rlv2_finishBattleReward(self):
        if not self.has_blackflow_route():
            return super().rlv2_finishBattleReward()
        current = self.player_data["rlv2"]["current"]
        progress = self.player_data.extra_save.save_obj[RUN_PROGRESS]
        state = self.blackflow_hunt_state()
        hunt = state.get("encounter") if state is not None else None
        if opening_roguelike_pending(current, "BATTLE_REWARD") is None:
            return
        if hunt and hunt["phase"] == "reward_pending":
            return self.finish_blackflow_hunt_reward(current, state, hunt)
        if (battle := progress.get(BLACKFLOW_SHOP_BATTLE)) and battle["phase"] == "won":
            return self.finish_merchant_battle(current, battle)
        if close_surrendered_shop(progress):
            # The reward page needed the stage until now; without it the shop offers no battle again.
            del self.get_current_node()["stage"]
            current["player"]["state"] = "WAIT_MOVE"
            current["player"]["pending"] = []
            return self.leave_node()
        if BLACKFLOW_RESIDENTS in progress:
            node = self.get_current_node()
            location = self.blackflow_resident_location(current, self.node_stage(node))
            if pending_resident_reward(progress, **location):
                occupied_nonempty = self.blackflow_nonempty_resident(node)
                result = super().rlv2_finishBattleReward()
                if opening_roguelike_pending(current, "BATTLE_REWARD") is None:
                    finish_resident_reward(progress, **location)
                    self.remove_blackflow_resident_marker(current, **location)
                    if occupied_nonempty:
                        node["type"] = GRID_EMPTY
                        hosts = progress.get(NODE_HOSTS, {}).get(str(location["zone_index"]), {})
                        hosts.pop(location["node_id"], None)
                return result
        if BLACKFLOW_ENDINGS not in progress:
            return super().rlv2_finishBattleReward()

        player = current["player"]
        floor = self.logical_floor(player["cursor"]["zone"])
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

    def leave_node(self, *, advance_floor=False, arrival_steps=None, via_exit=False):
        current = self.player_data["rlv2"]["current"]
        cursor = current["player"]["cursor"]
        previous_zone = cursor["zone"]
        progress = self.player_data.extra_save.save_obj.get(RUN_PROGRESS, {})
        generated_zones = None
        if blackflow_treasure_enabled(current, progress):
            generated_zones = {key for key, _ in current["map"]["zones"]}
        if self.has_blackflow_route():
            node = self.get_current_node()
            through_exit = not advance_floor and "zone_end" in node
            via_exit = via_exit or through_exit
            # Floor V has no exit behind its boss, so VI is reached from the boss himself.
            if through_exit or node["type"] == self.get_node_type_int(self.theme_id, self.NodeType.BOSS_BATTLE):
                self.convert_blackflow_points(current)
        super().leave_node(advance_floor=advance_floor)

        if cursor["position"] is None:
            cursor["position"] = zone_start(progress, cursor["zone"])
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
            allowed_types=set(node_types.split(",")), start=zone_start(progress, zone_key),
            steps=grid["stepRemain"], arrival_steps=arrival_steps, began=current["game"]["start"],
        )
        if treasure is not None:
            zone["nodes"][treasure["nodeId"]]["attach"] = [BLACKFLOW_TREASURE_MARK]
            progress.setdefault(BLACKFLOW_TREASURE, {})[zone_key] = treasure

    def get_stage_floor(self, stage_id):
        # A side floor is no further floor, whichever stage it shows.
        if portal := self.current_blackflow_portal(self.player_data["rlv2"]["current"]):
            return portal["floor"]
        if self.has_blackflow_route():
            progress = self.player_data.extra_save.save_obj[RUN_PROGRESS]
            hunt = progress.get(BLACKFLOW_HUNT, {}).get("encounter") or {}
            if hunt.get("phase") in ("offered", "active") and hunt["stageId"] == stage_id:
                return hunt["floor"]
            if stage_id.endswith("_dlc1") or stage_id.startswith(("ro6_t_", "ro6_e_t_", "ro6_s_", "ro6_duel_")):
                return self.logical_floor(self.player_data["rlv2"]["current"]["player"]["cursor"]["zone"])
            if stage_id.startswith(("ro6_n_", "ro6_e_")):
                floor = stage_id.split("_")[2]
                if floor.isdecimal():
                    return min(int(floor), BLACKFLOW_ENDING_FLOOR)
            destination = blackflow_ending_destination(progress)
            if destination is not None and stage_id.removesuffix("_b") == destination["stageId"]:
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
