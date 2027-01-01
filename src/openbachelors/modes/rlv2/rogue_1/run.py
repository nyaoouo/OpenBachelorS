"""The run of a rogue_1 game."""
from random import Random

from ..game import (
    RUN_PROGRESS,
    roguelike_pending,
    roguelike_theme,
)
from ....mission.missions import copy_mission_state
from ...run_economy import economy, floor_value
from .challenge import START_TICKETS
from .endings import (
    PHANTOM_SILENCE,
    PHANTOM_SILENCE_STAGE_FLOORS,
    silence_battle,
    silence_choices,
    silence_continues,
    silence_eligible,
    silence_floor,
    silence_reward,
)
from ..node_scenes import NodeSceneRoute
from ..event_battle import WaitingBattleRoute, offer_node_battle
from ..route import THEME_ROUTES, has_route_relic, route_scene
from ..map import build_map_floor
from ..progress import ordinary_map
from .scene import (
    DOLL_CHOICE, DOLL_FLOOR, DOLL_SCENE, INSIGHT, INVITATION, PHANTOM_DEFAULT_STAGE, PHANTOM_DOLL_STAGE,
    PHANTOM_FINALE, STAND_IN,
)
from ....util.run_random import choice
from ..run import Rlv2BasicManager
from .bank import BANK_SEEN, BankRoute
from .capsule import CapsuleRoute
from .chests import KeptChestRoute
from .incidents import EventRoute
from .relics import CurseRoute
from .variation import VariationRoute


class Rlv2Theme1BasicManager(
    WaitingBattleRoute, CapsuleRoute, VariationRoute, CurseRoute, EventRoute, KeptChestRoute, BankRoute,
    NodeSceneRoute, Rlv2BasicManager,
):
    life_capped = False

    def battle_terms(self, current, stage_id):
        def adjust(experience, gold):
            experience = self.curse_experience(current, stage_id, experience)
            experience, gold = self.capsule_earning(current, experience, gold)
            return experience, self.floor_gain(current, "GOLD", gold)

        return {**super().battle_terms(current, stage_id), "prepare_earn": lambda *_: adjust}

    def floor_finale(self, current, progress):
        if PHANTOM_FINALE not in progress:
            return None
        if current["player"]["toEnding"] == "ro_ending_2":
            item_id = roguelike_theme(self.theme_id)["choices"][DOLL_CHOICE]["displayData"]["itemId"]
            if any(item["id"] == item_id for _, item in current["inventory"]["relic"]):
                return PHANTOM_DOLL_STAGE
        return PHANTOM_DEFAULT_STAGE

    def initial_tickets(self, current, group, progress):
        if group in START_TICKETS:
            return tuple(f"{self.theme_id}_recruit_ticket_{kind}" for kind in START_TICKETS[group])
        return super().initial_tickets(current, group, progress)

    def add_shop_relics(self, current, theme, relics):
        super().add_shop_relics(current, theme, relics)
        held = {item["id"] for _, item in current["inventory"]["relic"]}
        relics += [
            (item_id, theme["items"][item_id]["rarity"]) for item_id in economy("shop.extra_relics")
            if item_id not in held
        ]

    def column_weights(self, floor):
        columns = super().column_weights(floor)
        second = floor_value(economy("floor.second_weights"), floor)
        return [second, *columns[1:]] if second and columns else columns

    def build_floor(self, index, floor, seed, types, *, finale, route):
        progress = self.player_data.extra_save.save_obj[RUN_PROGRESS]
        return build_map_floor(
            self.theme_id, index, floor, seed, self.get_node_idx, types, finale=finale,
            alternative_finales=(PHANTOM_DEFAULT_STAGE, PHANTOM_DOLL_STAGE),
            extra_scene=DOLL_SCENE if floor == progress.get(DOLL_FLOOR, 4) and progress.get(PHANTOM_FINALE) else None,
            route=route,
            hosted=self.hosted_kinds(floor) if self.draws_kinds(floor) else None, random_weights=self.column_weights,
            cells_weights=self.cells_weights(floor),
        )

    def apply_scene_ending_choice(self, player, choice_id):
        if choice_id != DOLL_CHOICE:
            return False
        player["toEnding"] = "ro_ending_2"
        player["chgEnding"] = True
        return True

    def start_run(self, rlv2_obj, progress, detail):
        progress[BANK_SEEN] = False
        record = self.player_data["rlv2"]["outer"][self.theme_id]["record"]
        endings = record["endingCnt"]
        normal = {ending: count for ending, count in endings["NORMAL"]} if "NORMAL" in endings else {}
        history = {"endingCnt": {"NORMAL": normal}}
        if silence_eligible({**rlv2_obj["game"], "theme": self.theme_id}, history):
            progress[PHANTOM_SILENCE] = True

    def enter_map(self, current, progress):
        record = self.player_data["rlv2"]["outer"][self.theme_id]["record"].copy()
        normal = record.get("endingCnt", {}).get("NORMAL", {})
        # An investigation has the ending events whatever the account has reached.
        investigating = current["game"]["mode"] == "CHALLENGE"
        progress[PHANTOM_FINALE] = investigating or normal.get("ro_ending_1", 0) > 0
        progress[DOLL_FLOOR] = Random(f"{self.procedural_seed()}:doll").choice(economy("ending.doll_floors"))
        progress[THEME_ROUTES] = ordinary_map(current["game"]) and (investigating or normal.get("ro_ending_2", 0) > 0)
        super().enter_map(current, progress)

    def can_continue_ending(self, current, progress, stage_id):
        if self.has_silence_route() and silence_continues(
            stage_id, floor=self.logical_floor(current["player"]["cursor"]["zone"]), won=True,
            relic_ids=(item["id"] for _, item in current["inventory"]["relic"]),
        ):
            return True
        return (
            bool(progress.get(THEME_ROUTES)) and stage_id in (PHANTOM_DEFAULT_STAGE, PHANTOM_DOLL_STAGE)
            and all(has_route_relic(current, relic) for relic in (INVITATION, STAND_IN, INSIGHT))
        )

    def accepted_battle_route_reward(self, current, stage_id, result, reward):
        route_reward = super().accepted_battle_route_reward(current, stage_id, result, reward)
        progress = self.player_data.extra_save.save_obj[RUN_PROGRESS]
        if (
            progress.get(THEME_ROUTES) and roguelike_theme(self.theme_id)["stages"][stage_id]["isBoss"]
            and current["player"]["cursor"]["zone"] == 1002 and has_route_relic(current, INVITATION)
        ):
            route_reward = STAND_IN
        if progress.get(PHANTOM_SILENCE):
            floor = self.logical_floor(current["player"]["cursor"]["zone"])
            relic_ids = (item["id"] for _, item in current["inventory"]["relic"])
            route_reward = silence_reward(
                stage_id, floor=floor, won=result[0], relic_ids=relic_ids,
            ) or route_reward
        return route_reward

    def has_silence_route(self):
        return self.procedural_seed() is not None and self.player_data.extra_save.save_obj[
            RUN_PROGRESS
        ].get(PHANTOM_SILENCE)

    def is_story_scene(self, scene_id):
        if self.has_silence_route() and silence_choices(scene_id) is not None:
            return True
        return super().is_story_scene(scene_id)

    def story_scene(self, scene_id):
        if self.has_silence_route() and (choices := silence_choices(scene_id)):
            return route_scene(self.theme_id, scene_id, choices, {})
        return super().story_scene(scene_id)

    def select_story_scene(self, scene_id):
        if not self.has_silence_route() or silence_choices(scene_id) is None:
            return super().select_story_scene(scene_id)

        current = self.player_data["rlv2"]["current"]
        player = current["player"]
        choice_id = self.request_json.get("choice")
        pending = roguelike_pending(current, "SCENE")["content"]["scene"]
        if choice_id not in pending["choices"] or not pending["choices"][choice_id]:
            self.response.update(result=1, error="Unavailable Integrated Strategies choice")
            return

        choice = roguelike_theme(self.theme_id)["choices"][choice_id]
        stage_id = None
        if choice["type"] == "TRADE":
            floor = self.logical_floor(player["cursor"]["zone"])
            relic_ids = (item["id"] for _, item in current["inventory"]["relic"])
            stage_id = silence_battle(scene_id, choice_id, floor=floor, relic_ids=relic_ids)
            if stage_id is None:
                self.response.update(result=1, error="Unavailable Integrated Strategies battle")
                return

        self.record_node_fact("choice_resolve", sceneId=scene_id, choiceId=choice_id)
        self.response["items"] = []
        if next_scene := choice["nextSceneId"]:
            self.show_story_scene(next_scene)
        elif stage_id is not None:
            node = self.get_current_node()
            node["type"] = self.get_node_type_int(self.theme_id, self.NodeType.BATTLE)
            del node["realContent"]
            offer_node_battle(self, current, stage_id)
        else:
            self.finish_story_scene()

    def replay_silence_choice(self, choice_id):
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
        floor = self.logical_floor(cursor["zone"])
        if (
            last["kind"] != "choice_resolve" or last["choiceId"] != choice_id
            or silence_choices(last["sceneId"]) is None
            or last["floor"] != floor or last["nodeId"] != node["index"]
        ):
            return

        choice = roguelike_theme(self.theme_id)["choices"][choice_id]
        pending = roguelike_pending(current, "SCENE")
        if pending is not None and pending["content"]["scene"]["id"] == choice["nextSceneId"]:
            self.response["items"] = []
            self.replay_player_pending(player, position.copy())
            return self.movement_response()

        if roguelike_pending(current, "BATTLE") is None:
            return
        relic_ids = (item["id"] for _, item in current["inventory"]["relic"])
        stage = silence_battle(last["sceneId"], choice_id, floor=floor, relic_ids=relic_ids)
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
        if self.has_silence_route():
            replay = self.replay_silence_choice(self.request_json.get("choice"))
            if replay is not None:
                return replay
        return super().rlv2_selectChoice()

    def rlv2_finishBattleReward(self):
        if not self.has_silence_route():
            return super().rlv2_finishBattleReward()

        current = self.player_data["rlv2"]["current"]
        player = current["player"]
        cursor = player["cursor"]
        floor = self.logical_floor(cursor["zone"])
        relic_ids = (item["id"] for _, item in current["inventory"]["relic"])
        if roguelike_pending(current, "BATTLE_REWARD") is None:
            if (
                floor == 6 and cursor["position"] is None
                and player["state"] == "WAIT_MOVE" and not len(player["pending"])
                and (destination := silence_floor(floor, relic_ids))
            ):
                zone = current["map"]["zones"][str(cursor["zone"])]
                if not self.zone_stages(zone).isdisjoint(destination["stages"]):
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
                and silence_continues(node["stage"], floor=floor, won=battle["won"], relic_ids=relic_ids)
            ):
                player["state"] = "WAIT_MOVE"
                player["pending"] = []
                self.leave_node(advance_floor=True)
                return

        return super().rlv2_finishBattleReward()

    def get_stage_floor(self, stage_id):
        if stage_id in PHANTOM_SILENCE_STAGE_FLOORS and self.has_silence_route():
            return PHANTOM_SILENCE_STAGE_FLOORS[stage_id]
        return super().get_stage_floor(stage_id)

    def get_floor_difficulty(self, mode, mode_grade):
        return 0
