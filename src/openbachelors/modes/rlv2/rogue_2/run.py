"""The run of a rogue_2 game."""
from ..game import (
    RUN_PROGRESS,
    opening_roguelike_pending,
    opening_roguelike_theme,
    record_opening_roguelike_fact,
)
from ..challenge import opening_challenge_variant
from .challenge import WATER_PERCEPTION
from .ending_4 import (
    BISHOP, FIFTH_FLOOR_BOSSES, HEART, MEMORIES, WATER_ASCENSION_SCENES, build_mizuki_ascension_scene,
    extend_beginning_scene,
    mizuki_ascension_effect, mizuki_ascension_lamp_gain, mizuki_ascension_state,
    MIZUKI_ASCENSION,
    mizuki_ascension_continues,
    mizuki_ascension_floor,
    mizuki_ascension_route,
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
    knight_scene,
    mizuki_knight_acknowledge,
    mizuki_knight_activation,
    mizuki_knight_route,
    resolve_knight_die,
)
from .battle import (
    DICE_ITEM,
    issued_battle_dice,
    spent_battle_dice,
)
from ..squads import squad_buff_fields
from .node_mission import MissionRoute, install_mission_refresh
from ..node_scenes import NodeSceneRoute
from ..event_battle import WaitingBattleRoute
from ..route import THEME_ROUTES, has_route_relic
from ....util.run_random import randint
from ..run import Rlv2BasicManager
from .dice import (
    WATER_REROLL_AVAILABLE, WATER_SELF_REVIEW, die_due, new_floor_waits, queue_floor_die, resolve_floor_die,
    water_battle_dice_buffs, water_dice_definition,
)
from .curses import curse_on_floor
from .events import apply_event_effect, draw_event_pool
from .mutation import apply_water_mutation, run_kind, water_mutation
from .perfect_shield import pay_perfect_shield
from .pills import BIG_PILL, PILL, grant_gene_seed, pill_rows, take_pill
from .purify import PurifyRoute
from .san_check import (
    WATER_RULES, change_water_lamp, initialize_water, settle_battle_lamp, settle_ordinary_lamp,
)
from .scene import WATER_RESEARCH_SCENE
from .shop import better_shelf, die_shop_site, resolve_shop_die, roll_shop, shop_die_waits
from .start import start_water
from .virtue import virtue_battle_buffs, virtue_battle_terms


class Rlv2Theme2BasicManager(WaitingBattleRoute, PurifyRoute, MissionRoute, NodeSceneRoute, Rlv2BasicManager):
    battle_dice_spent = 0
    # Set while the goods of a BEST shop roll are drawn.
    best_shelf = False

    def enter_map(self, current, progress):
        record = self.player_data["rlv2"]["outer"][self.theme_id]["record"].copy()
        if WATER_RULES not in progress and opening_challenge_variant(current["game"]) != WATER_PERCEPTION:
            initialize_water(current, 100)
        normal = record.get("endingCnt", {}).get("NORMAL", {})
        progress[THEME_ROUTES] = current["game"]["mode"] in ("NORMAL", "EASY") and normal.get("ro2_ending_2", 0) > 0

    def can_continue_ending(self, current, progress, stage_id):
        if mizuki_ascension_continues(self.current_mizuki_ascension(current), stage_id=stage_id):
            return True
        return (
            bool(progress.get(THEME_ROUTES)) and stage_id in FIFTH_FLOOR_BOSSES
            and all(has_route_relic(current, relic) for relic in (BISHOP, HEART))
        )

    def start_run(self, rlv2_obj, progress, detail, recruit_groups):
        record = self.player_data["rlv2"]["outer"][self.theme_id]["record"]
        mode_config = {**rlv2_obj["game"], "theme": self.theme_id}
        if ascension := mizuki_ascension_route(mode_config, record):
            progress[MIZUKI_ASCENSION] = ascension
        if knight := mizuki_knight_route(mode_config, record):
            progress[MIZUKI_KNIGHT] = knight
        start_water(self, rlv2_obj, progress)

    def investigation_battle_dice_sides(self, current, preset):
        if preset == WATER_PERCEPTION:
            return water_dice_definition(current)["diceFaceCount"]
        return super().investigation_battle_dice_sides(current, preset)

    def investigation_battle_life(self, current, preset, remaining_hp):
        if preset == WATER_PERCEPTION:
            return settle_battle_lamp(current, remaining_hp, hit_loss=10)
        return super().investigation_battle_life(current, preset, remaining_hp)

    def current_mizuki_ascension(self, current):
        progress = self.player_data.extra_save.save_obj.get(RUN_PROGRESS, {})
        return mizuki_ascension_state(current, progress)

    def floor_entered(self, current):
        progress = self.player_data.extra_save.save_obj[RUN_PROGRESS]
        preset = opening_challenge_variant(current["game"])
        if WATER_RULES in progress:
            curse_on_floor(self, current)
        if die_due(progress, preset) or (progress.get(THEME_ROUTES) and has_route_relic(current, BISHOP)):
            queue_floor_die(self, current)

    def owns_extra_story_scene(self, current, scene_id):
        return scene_id in WATER_ASCENSION_SCENES and bool(self.current_mizuki_ascension(current))

    def extra_story_scene(self, current, scene_id, lamp):
        if scene_id in WATER_ASCENSION_SCENES:
            return build_mizuki_ascension_scene(scene_id, lamp, self.current_mizuki_ascension(current))
        return None

    def extend_story_scene(self, current, scene_id, lamp, pending):
        if scene_id == WATER_RESEARCH_SCENE:
            progress = self.player_data.extra_save.save_obj.get(RUN_PROGRESS, {})
            extend_beginning_scene(
                pending, self.current_mizuki_ascension(current), lamp,
                research_open=bool(progress.get(THEME_ROUTES)),
            )

    def adjust_run_lamp(self, current, amount):
        return change_water_lamp(current, amount)

    def story_relic_received(self, current, item_id):
        if item_id == HEART:
            change_water_lamp(current, -50)
        if item_id in (HEART, MEMORIES):
            progress = self.player_data.extra_save.save_obj.get(RUN_PROGRESS, {})
            kind = run_kind(progress, opening_challenge_variant(current["game"]))
            apply_water_mutation(current, water_mutation(current, 1, mutation_id=kind))
        if item_id == BISHOP:
            self.player_data.extra_save.save_obj.get(RUN_PROGRESS, {}).pop(MIZUKI_ASCENSION, None)

    def story_choice_phase(self, choice_id):
        return mizuki_ascension_effect(choice_id)[2]

    def apply_story_choice_phase(self, player, phase):
        self.player_data.extra_save.save_obj[RUN_PROGRESS][MIZUKI_ASCENSION]["phase"] = phase
        if phase == "ascended":
            player["toEnding"] = "ro2_ending_4"
            player["chgEnding"] = True

    def pay_battle_dice(self, current):
        """The dice thrown in a battle are gone, whether it was won or lost."""
        if self.battle_dice_spent:
            current["module"]["dice"]["count"] -= self.battle_dice_spent
            record_opening_roguelike_fact(
                self.player_data, "item_cost", itemId=DICE_ITEM, count=self.battle_dice_spent, source="battle",
            )

    def apply_route_battle_life(self, current, won, hp, remaining_hp):
        self.pay_battle_dice(current)
        progress = self.player_data.extra_save.save_obj.get(RUN_PROGRESS, {})
        settle_ordinary_lamp(current, progress, opening_challenge_variant(current["game"]), remaining_hp)
        if ascension := self.current_mizuki_ascension(current):
            if gain := mizuki_ascension_lamp_gain(
                ascension, won=won, hp_before=hp["current"], remaining_hp=remaining_hp,
            ):
                change_water_lamp(current, gain)

    def wish_dice_sides(self, current):
        return water_dice_definition(current)["diceFaceCount"]

    def current_knight_route(self):
        return self.player_data.extra_save.save_obj.get(RUN_PROGRESS, {}).get(MIZUKI_KNIGHT)

    def is_opening_scene(self, scene_id):
        if self.player_data.is_opening and self.current_knight_route() and scene_id in KNIGHT_SCENES:
            return True
        return super().is_opening_scene(scene_id)

    def opening_scene(self, scene_id):
        if not self.current_knight_route() or scene_id not in KNIGHT_SCENES:
            return super().opening_scene(scene_id)
        return knight_scene(self.theme_id, self.player_data["rlv2"]["current"], scene_id)

    def select_opening_scene(self, scene_id):
        choice_id = self.request_json.get("choice")
        if scene_id != KNIGHT_SCENE or choice_id not in (KNIGHT_JOIN_CHOICE, KNIGHT_CALL_CHOICE):
            return super().select_opening_scene(scene_id)

        current = self.player_data["rlv2"]["current"]
        if (bound := bind_knight(self, current, choice_id)) is None:
            self.response.update(result=1, error="Unavailable knight escort")
        elif choice_id == KNIGHT_CALL_CHOICE:
            call_knight(self, current, bound)
        else:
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
            self.record_mission_battle(current, self.battle_dice_spent)
            self.add_extra_battle_relic(theme, current, reward)
        return super().accepted_battle_route_reward(current, stage_id, result, reward)

    def refresh_site(self, current):
        return die_shop_site(self, current)

    def rlv2_refreshShop(self):
        roll_shop(self)

    def settle_shop_shelf(self, current, theme, relics, shelf):
        return better_shelf(relics, shelf) if self.best_shelf else shelf

    def pay_squad_battle(self, current, progress, earn):
        pay_perfect_shield(self, current, earn)

    def resolve_story_dice(self, current, pending):
        if shop_die_waits(current):
            resolve_shop_die(self, current, pending)
        elif (knight := self.current_knight_route()) and knight["phase"] == "called":
            resolve_knight_die(self, current, pending)
        else:
            resolve_floor_die(self, current, pending)

    def battle_terms(self, current, stage_id):
        theme = opening_roguelike_theme(self.theme_id)
        return {**super().battle_terms(current, stage_id), **virtue_battle_terms(current, theme)}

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
            theme = opening_roguelike_theme(self.theme_id)
            if (knight := self.current_knight_route()) and mizuki_knight_activation(
                knight, **self.knight_battle_context(current),
            ):
                unkeep_buff.extend(
                    buff.copy() for _, buff in theme["relics"][GRACE83]["buffs"]
                    if buff["key"] == "level_hidden_group_enable"
                )
            unkeep_buff.extend(virtue_battle_buffs(current, theme))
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
