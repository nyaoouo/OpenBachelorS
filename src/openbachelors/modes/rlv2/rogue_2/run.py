"""The run of a rogue_2 game."""
from ..game import (
    RUN_PROGRESS,
    roguelike_pending,
    roguelike_theme,
)
from ..challenge import challenge_variant
from .challenge import DEEP_REJECTION, LISTENING
from .ending_4 import (
    BISHOP, FIFTH_FLOOR_BOSSES, HEART, WATER_ASCENSION_SCENES, build_ascension_scene,
    extend_beginning_scene,
    ascension_effect, ascension_lamp_gain, ascension_state,
    MIZUKI_ASCENSION,
    ascension_continues,
    ascension_floor,
    offer_ascension_route,
)
from .ending_2 import (
    GRACE83,
    KNIGHT_CALL_CHOICE,
    KNIGHT_JOIN_CHOICE,
    KNIGHT_SCENE,
    KNIGHT_SCENES,
    MIZUKI_KNIGHT,
    bind_knight,
    call_knight,
    knight_falls,
    knight_scene,
    knight_acknowledge,
    knight_activation,
    offer_knight_route,
    resolve_knight_die,
)
from .battle import (
    issued_battle_dice,
    spent_battle_dice,
)
from ..progress import ordinary_map
from ..squads import squad_buff_fields
from .node_mission import MissionRoute, install_mission_refresh
from ..node_scenes import NodeSceneRoute
from ..event_battle import WaitingBattleRoute
from ..merchant_battle import MerchantBattleRoute
from ..route import THEME_ROUTES, has_route_relic
from ....util.run_random import randint
from ..run import Rlv2BasicManager
from .dice import (
    WATER_REROLL_AVAILABLE, WATER_SELF_REVIEW, dice_spent, die_due, new_floor_waits, queue_floor_die,
    resolve_floor_die, water_battle_dice_buffs, water_dice_definition,
)
from .curses import curse_on_floor
from .events import apply_event_effect, draw_event_pool
from .hidden_road import HiddenRoadRoute
from .incidents import EventRoute
from ..relics import relic_fields
from .mutation import (
    IMMEDIATE, ON_FLOOR, affected_chars, apply_water_mutation, run_kind, suppress, water_mutation,
)
from .perfect_shield import pay_perfect_shield
from .pills import BIG_PILL, PILL, grant_gene_seed, pill_rows, take_pill
from .portal import CradleRoute
from .purify import PurifyRoute
from .relics import UpgradeRoute
from .san_check import (
    WATER_RULES, change_water_lamp, initialize_water, settle_battle_lamp, settle_ordinary_lamp,
)
from .scene import WATER_RESEARCH_SCENE
from .shop import better_shelf, die_shop_site, raise_prices, resolve_shop_die, roll_shop, shop_die_waits
from .start import start_water
from .treasure import (
    chosen_treasure, open_treasure, resolve_treasure_die, treasure_die_waits, treasure_drops,
)
from .variation import VariationRoute
from .virtue import (
    GAINED, VirtueRoute, pay_start_virtues, start_virtues, virtue_battle_buffs, virtue_battle_terms, virtue_tickets,
)


class Rlv2Theme2BasicManager(
    MerchantBattleRoute, CradleRoute, WaitingBattleRoute, PurifyRoute, UpgradeRoute, VirtueRoute, MissionRoute,
    VariationRoute, HiddenRoadRoute, EventRoute, NodeSceneRoute, Rlv2BasicManager,
):
    battle_dice_spent = 0
    # Set while the goods of a BEST shop roll are drawn.
    best_shelf = False
    # Set while a die renews a shelf, whose prices are raised once it is put together.
    renewing_shelf = False

    def enter_map(self, current, progress):
        record = self.player_data["rlv2"]["outer"][self.theme_id]["record"].copy()
        if WATER_RULES not in progress and challenge_variant(current["game"]) not in DEEP_REJECTION:
            initialize_water(current, 100)
        normal = record.get("endingCnt", {}).get("NORMAL", {})
        # An investigation has the ending events whatever the account has reached.
        investigating = current["game"]["mode"] == "CHALLENGE"
        progress[THEME_ROUTES] = ordinary_map(current["game"]) and (investigating or normal.get("ro2_ending_2", 0) > 0)

    def can_continue_ending(self, current, progress, stage_id):
        if ascension_continues(self.current_ascension(current), stage_id=stage_id):
            return True
        return (
            bool(progress.get(THEME_ROUTES)) and stage_id in FIFTH_FLOOR_BOSSES
            and all(has_route_relic(current, relic) for relic in (BISHOP, HEART))
        )

    def start_run(self, rlv2_obj, progress, detail):
        record = self.player_data["rlv2"]["outer"][self.theme_id]["record"]
        mode_config = {**rlv2_obj["game"], "theme": self.theme_id}
        if ascension := offer_ascension_route(mode_config, record):
            progress[MIZUKI_ASCENSION] = ascension
        if knight := offer_knight_route(mode_config, record):
            progress[MIZUKI_KNIGHT] = knight
        start_water(self, rlv2_obj, progress)

    def investigation_started(self, current, preset):
        if preset in LISTENING:
            start_virtues(self, current, *LISTENING[preset])

    def squad_chosen(self, current):
        if GAINED in self.player_data.extra_save.save_obj[RUN_PROGRESS]:
            pay_start_virtues(self, current)

    def rlv2_chooseInitialRecruitSet(self):
        super().rlv2_chooseInitialRecruitSet()
        if self.player_data.is_opening and GAINED in self.player_data.extra_save.save_obj[RUN_PROGRESS]:
            current = self.player_data["rlv2"]["current"]
            if roguelike_pending(current, "GAME_INIT_RECRUIT") is not None:
                pending = current["player"]["pending"].copy()
                recruit = pending[0]["content"]["initRecruit"]
                recruit["tickets"].extend(slot for slot in virtue_tickets(current) if slot not in recruit["tickets"])
                current["player"]["pending"] = pending

    def investigation_battle_dice_sides(self, current, preset):
        if preset in DEEP_REJECTION:
            return water_dice_definition(current)["diceFaceCount"]
        return super().investigation_battle_dice_sides(current, preset)

    def investigation_battle_life(self, current, preset, remaining_hp):
        if preset in DEEP_REJECTION:
            return settle_battle_lamp(current, remaining_hp)
        return super().investigation_battle_life(current, preset, remaining_hp)

    def current_ascension(self, current):
        progress = self.player_data.extra_save.save_obj.get(RUN_PROGRESS, {})
        return ascension_state(current, progress)

    def mutate(self, current, count):
        progress = self.player_data.extra_save.save_obj[RUN_PROGRESS]
        kind = run_kind(progress, challenge_variant(current["game"]))
        apply_water_mutation(self, current, water_mutation(current, count, mutation_id=kind))

    def cure_returned(self, current, inst_id):
        cured = inst_id in affected_chars(current)
        if cured:
            suppress(current, inst_id)
        return cured

    def add_run_relic(self, item_id):
        slot = super().add_run_relic(item_id)
        relics = roguelike_theme(self.theme_id)["relics"]
        if self.procedural_seed() is not None and item_id in relics:
            for _, buff in relics[item_id]["buffs"]:
                if buff["key"] == IMMEDIATE:
                    count = next(row["value"] for _, row in buff["blackboard"] if row["key"] == "count")
                    self.mutate(self.player_data["rlv2"]["current"], int(count))
        return slot

    def floor_entered(self, current):
        super().floor_entered(current)
        for fields in relic_fields(roguelike_theme(self.theme_id), current["inventory"], ON_FLOOR):
            self.mutate(current, int(fields["count"]["value"]))
        progress = self.player_data.extra_save.save_obj[RUN_PROGRESS]
        preset = challenge_variant(current["game"])
        if WATER_RULES in progress:
            curse_on_floor(self, current)
        if die_due(progress, preset) or (progress.get(THEME_ROUTES) and has_route_relic(current, BISHOP)):
            queue_floor_die(self, current)

    def owns_extra_story_scene(self, current, scene_id):
        return scene_id in WATER_ASCENSION_SCENES and bool(self.current_ascension(current))

    def extra_story_scene(self, current, scene_id, lamp):
        if scene_id in WATER_ASCENSION_SCENES:
            return build_ascension_scene(scene_id, lamp, self.current_ascension(current))
        return None

    def extend_story_scene(self, current, scene_id, lamp, pending):
        if scene_id == WATER_RESEARCH_SCENE:
            progress = self.player_data.extra_save.save_obj.get(RUN_PROGRESS, {})
            extend_beginning_scene(
                pending, self.current_ascension(current), lamp,
                research_open=bool(progress.get(THEME_ROUTES)),
            )

    def adjust_run_lamp(self, current, amount):
        return change_water_lamp(current, amount)

    def story_relic_received(self, current, item_id):
        if item_id == HEART:
            change_water_lamp(current, -50)
        if item_id == BISHOP:
            self.player_data.extra_save.save_obj.get(RUN_PROGRESS, {}).pop(MIZUKI_ASCENSION, None)

    def story_choice_phase(self, choice_id):
        return ascension_effect(choice_id)[2]

    def apply_story_choice_phase(self, player, phase):
        self.player_data.extra_save.save_obj[RUN_PROGRESS][MIZUKI_ASCENSION]["phase"] = phase
        if phase == "ascended":
            player["toEnding"] = "ro2_ending_4"
            player["chgEnding"] = True

    def pay_battle_dice(self, current):
        """The dice thrown in a battle are gone, whether it was won or lost."""
        if self.battle_dice_spent:
            current["module"]["dice"]["count"] -= self.battle_dice_spent
            dice_spent(self, current, self.battle_dice_spent, "battle")

    def apply_route_battle_life(self, current, won, hp, remaining_hp):
        self.pay_battle_dice(current)
        progress = self.player_data.extra_save.save_obj.get(RUN_PROGRESS, {})
        settle_ordinary_lamp(current, progress, challenge_variant(current["game"]), remaining_hp)
        if ascension := self.current_ascension(current):
            if gain := ascension_lamp_gain(
                ascension, won=won, hp_before=hp["current"], remaining_hp=remaining_hp,
            ):
                change_water_lamp(current, gain)

    def wish_dice_sides(self, current):
        return water_dice_definition(current)["diceFaceCount"]

    def current_knight_route(self):
        return self.player_data.extra_save.save_obj.get(RUN_PROGRESS, {}).get(MIZUKI_KNIGHT)

    def is_story_scene(self, scene_id):
        if self.player_data.is_opening and self.current_knight_route() and scene_id in KNIGHT_SCENES:
            return True
        return super().is_story_scene(scene_id)

    def story_scene(self, scene_id):
        if not self.current_knight_route() or scene_id not in KNIGHT_SCENES:
            return super().story_scene(scene_id)
        return knight_scene(self.theme_id, self.player_data["rlv2"]["current"], scene_id)

    def select_story_scene(self, scene_id):
        choice_id = self.request_json.get("choice")
        if scene_id != KNIGHT_SCENE or choice_id not in (KNIGHT_JOIN_CHOICE, KNIGHT_CALL_CHOICE):
            return super().select_story_scene(scene_id)

        current = self.player_data["rlv2"]["current"]
        if (bound := bind_knight(self, current, choice_id)) is None:
            self.response.update(result=1, error="Unavailable knight escort")
        elif choice_id == KNIGHT_CALL_CHOICE:
            call_knight(self, current, bound)
        else:
            super().select_story_scene(scene_id)
            if self.response.get("result") != 1:
                self.player_data.extra_save.save_obj[RUN_PROGRESS][MIZUKI_KNIGHT] = bound

    def has_squad_dice(self, current):
        return self.procedural_seed() is not None and "dice" in current["module"]

    def has_normal_squad_levels(self, current):
        return self.has_squad_dice(current) and ordinary_map(current["game"])

    def pay_floor_dice(self, current):
        """The dice which the squad gives on every new floor."""
        current["module"]["dice"]["count"] += sum(
            int(fields["count"]["value"])
            for fields in squad_buff_fields(roguelike_theme(self.theme_id), current, "zone_into_reward")
            if fields["id"]["valueStr"] == "rogue_2_dice"
        )

    def prepare_procedural_floor(self, zone, floor, types):
        current = self.player_data["rlv2"]["current"]
        if self.has_squad_dice(current):
            theme = roguelike_theme(self.theme_id)
            self.apply_squad_dice(theme, current)
            if floor > 1:
                self.pay_floor_dice(current)
            elif self.has_normal_squad_levels(current):
                limit = next((
                    int(fields["up"]["value"])
                    for fields in squad_buff_fields(theme, current, "level_limitation_up")
                ), 0)
                # The level table also includes the extra level unlocked by the squad.
                current["player"]["property"]["maxLevel"] = 10 + limit
        return super().prepare_procedural_floor(zone, floor, types)

    def extra_drop_rows(self, current):
        return [*super().extra_drop_rows(current), *pill_rows(self, current)]

    def take_battle_item(self, current, kind, item_id, count):
        if kind in (PILL, BIG_PILL):
            take_pill(self, current, kind)
            return
        super().take_battle_item(current, kind, item_id, count)

    def resolve_node_pool(self, pool_id, key):
        return draw_event_pool(self, pool_id, key) or super().resolve_node_pool(pool_id, key)

    def node_effect(self, effect, key):
        if apply_event_effect(self, effect):
            return None
        return super().node_effect(effect, key)

    def replay_player_pending(self, player, position):
        super().replay_player_pending(player, position)
        current = self.player_data["rlv2"]["current"]
        if self.has_squad_dice(current):
            delta = self.replay_delta["rlv2"]["current"]
            delta["module"] = {"dice": current["module"]["dice"].copy()}

    def apply_squad_dice(self, theme, current):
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
        if self.has_battle_dice(current) and challenge_variant(current["game"]) not in DEEP_REJECTION:
            sides = water_dice_definition(current)["diceFaceCount"]
            if sides != 6:
                player = current["player"]
                pending = player["pending"].copy()
                battle = pending[0]["content"]["battle"]
                battle["diceRoll"] = [randint(1, sides) for _ in battle["diceRoll"]]
                player["pending"] = pending

    def read_battle_result(self, current, pending, stage_id):
        result, special = super().read_battle_result(current, pending, stage_id)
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
            theme = roguelike_theme(self.theme_id)
            self.record_mission_battle(current, self.battle_dice_spent)
            self.add_extra_battle_relic(theme, current, reward)
        return super().accepted_battle_route_reward(current, stage_id, result, reward)

    def refresh_site(self, current):
        return die_shop_site(self, current)

    def rlv2_refreshShop(self):
        roll_shop(self)

    def add_shop_goods(self, current, theme, goods):
        super().add_shop_goods(current, theme, goods)
        if not self.renewing_shelf:
            raise_prices(self, current, goods, goods, 0)

    def settle_shop_shelf(self, current, theme, relics, shelf):
        return better_shelf(relics, shelf) if self.best_shelf else shelf

    def pay_squad_battle(self, current, progress, earn):
        super().pay_squad_battle(current, progress, earn)
        pay_perfect_shield(self, current, earn)

    def battle_drops(self, current, stage_id):
        return [*super().battle_drops(current, stage_id), *treasure_drops(self, current)]

    def rlv2_chooseBattleReward(self):
        current = self.player_data["rlv2"]["current"]
        if treasure_die_waits(current):
            self.response.update(result=1, error="The die of the chest has not been read")
        elif chosen_treasure(current, self.request_json):
            open_treasure(self, current)
        else:
            super().rlv2_chooseBattleReward()

    def resolve_story_dice(self, current, pending):
        if treasure_die_waits(current):
            resolve_treasure_die(self, current, pending)
        elif shop_die_waits(current):
            resolve_shop_die(self, current, pending)
        elif (knight := self.current_knight_route()) and knight["phase"] == "called":
            resolve_knight_die(self, current, pending)
        else:
            resolve_floor_die(self, current, pending)

    def battle_terms(self, current, stage_id):
        theme = roguelike_theme(self.theme_id)
        terms = {**super().battle_terms(current, stage_id), **virtue_battle_terms(current, theme)}
        return self.variation_terms(current, terms)

    def hosted_dice(self):
        current = self.player_data["rlv2"]["current"]
        module = current["module"]
        before = module["dice"]["count"] if "dice" in module else 0
        hosted = super().hosted_dice()
        if (spent := before - (module["dice"]["count"] if "dice" in module else 0)) > 0:
            dice_spent(self, current, spent, "reroll")
        return hosted

    def battle_facts(self, current, progress, stage_id, *, won, remaining_hp, report_id):
        knight_falls(self, current, stage_id, won)
        return super().battle_facts(
            current, progress, stage_id, won=won, remaining_hp=remaining_hp, report_id=report_id,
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
        if treasure_die_waits(current):
            self.response.update(result=1, error="The die of the chest has not been read")
            return
        if (knight := self.current_knight_route()) and roguelike_pending(current, "BATTLE_REWARD") is not None:
            progress = self.player_data.extra_save.save_obj[RUN_PROGRESS]
            battle = next(
                (fact for fact in reversed(progress.get("facts", ())) if fact["kind"] == "battle_finish"),
                None,
            )
            if escorted := knight_acknowledge(knight, battle=battle, **self.knight_battle_context(current)):
                progress[MIZUKI_KNIGHT] = escorted

        ascension = self.current_ascension(current)
        if ascension is None:
            return super().rlv2_finishBattleReward()

        player = current["player"]
        cursor = player["cursor"]
        floor = cursor["zone"] - self.get_zone_idx(0) + 1
        if roguelike_pending(current, "BATTLE_REWARD") is None:
            destination = ascension_floor(ascension, floor)
            if (
                destination and "zoneId" in destination and new_floor_waits(current)
                and cursor["position"] is None and cursor["zone"] == destination["index"]
            ):
                zone = current["map"]["zones"][str(cursor["zone"])]
                if zone["id"] == destination["zoneId"]:
                    self.replay_player_pending(player, None)
                    delta = self.replay_delta["rlv2"]["current"]
                    delta["player"].update(toEnding=player["toEnding"], chgEnding=player["chgEnding"])
                    delta["map"] = {"zones": {str(cursor["zone"]): zone.copy()}}
                    return
            return super().rlv2_finishBattleReward()

        if floor == 5:
            node = self.get_current_node()
            if ascension_continues(ascension, stage_id=node["stage"]):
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
            grant_gene_seed(self)
            talents = self.player_data["rlv2"]["outer"][self.theme_id]["buff"]["unlocked"]
            progress = self.player_data.extra_save.save_obj[RUN_PROGRESS]
            progress[WATER_REROLL_AVAILABLE] = (
                WATER_SELF_REVIEW in talents and bool(talents[WATER_SELF_REVIEW])
            )

    def get_unkeep_buff(self):
        unkeep_buff = super().get_unkeep_buff()
        if self.player_data.is_opening:
            current = self.player_data["rlv2"]["current"]
            theme = roguelike_theme(self.theme_id)
            if (knight := self.current_knight_route()) and knight_activation(
                knight, **self.knight_battle_context(current),
            ):
                unkeep_buff.extend(
                    buff.copy() for _, buff in theme["relics"][GRACE83]["buffs"]
                    if buff["key"] == "level_hidden_group_enable"
                )
            unkeep_buff.extend(virtue_battle_buffs(current, theme))
            if self.has_battle_dice(current):
                if self.has_squad_dice(current):
                    self.apply_squad_dice(theme, current)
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
