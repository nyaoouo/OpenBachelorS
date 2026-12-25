"""The run of a rogue_1 game."""
from ..game import (
    RUN_PROGRESS,
    opening_roguelike_pending,
    opening_roguelike_theme,
)
from ....mission.missions import copy_mission_state
from .endings import (
    PHANTOM_SILENCE,
    PHANTOM_SILENCE_STAGE_FLOORS,
    phantom_silence_battle,
    phantom_silence_choices,
    phantom_silence_continues,
    phantom_silence_eligible,
    phantom_silence_floor,
    phantom_silence_reward,
)
from ..challenge import opening_challenge_variant
from ..challenge_map import REST
from .challenge import PHANTOM_ENCOUNTERS
from ..node_scenes import NodeSceneRoute
from ..event_battle import WaitingBattleRoute, offer_node_battle
from ..route import THEME_ROUTES, has_route_relic, route_scene
from ..map import build_opening_floor
from .scene import (
    DOLL_CHOICE, DOLL_SCENE, INSIGHT, INVITATION, PHANTOM_DEFAULT_STAGE, PHANTOM_DOLL_STAGE,
    PHANTOM_FINALE, STAND_IN,
)
from ....util.run_random import choice
from ..run import Rlv2BasicManager
from .capsule import CapsuleRoute
from .incidents import EventRoute
from .relics import CurseRoute
from .variation import VariationRoute


class Rlv2Theme1BasicManager(
    WaitingBattleRoute, CapsuleRoute, VariationRoute, CurseRoute, EventRoute, NodeSceneRoute, Rlv2BasicManager,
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
            item_id = opening_roguelike_theme(self.theme_id)["choices"][DOLL_CHOICE]["displayData"]["itemId"]
            if any(item["id"] == item_id for _, item in current["inventory"]["relic"]):
                return PHANTOM_DOLL_STAGE
        return PHANTOM_DEFAULT_STAGE

    def build_floor(self, index, floor, seed, types, *, finale, route):
        progress = self.player_data.extra_save.save_obj[RUN_PROGRESS]
        return build_opening_floor(
            self.theme_id, index, floor, seed, self.get_node_idx, types, finale=finale,
            alternative_finales=(PHANTOM_DEFAULT_STAGE, PHANTOM_DOLL_STAGE),
            extra_scene=DOLL_SCENE if floor == 4 and progress.get(PHANTOM_FINALE, False) else None, route=route,
        )

    def apply_scene_ending_choice(self, player, choice_id):
        if choice_id != DOLL_CHOICE:
            return False
        player["toEnding"] = "ro_ending_2"
        player["chgEnding"] = True
        return True

    def start_run(self, rlv2_obj, progress, detail, recruit_groups):
        record = self.player_data["rlv2"]["outer"][self.theme_id]["record"]
        endings = record["endingCnt"]
        normal = {ending: count for ending, count in endings["NORMAL"]} if "NORMAL" in endings else {}
        history = {"endingCnt": {"NORMAL": normal}}
        if phantom_silence_eligible({**rlv2_obj["game"], "theme": self.theme_id}, history):
            progress[PHANTOM_SILENCE] = True

    def enter_map(self, current, progress):
        record = self.player_data["rlv2"]["outer"][self.theme_id]["record"].copy()
        normal = record.get("endingCnt", {}).get("NORMAL", {})
        progress[PHANTOM_FINALE] = (
            opening_challenge_variant(current["game"]) != PHANTOM_ENCOUNTERS
            and normal.get("ro_ending_1", 0) > 0
        )
        progress[THEME_ROUTES] = current["game"]["mode"] in ("NORMAL", "EASY") and normal.get("ro_ending_2", 0) > 0
        super().enter_map(current, progress)

    def can_continue_ending(self, current, progress, stage_id):
        if self.has_phantom_silence() and phantom_silence_continues(
            stage_id, floor=self.logical_floor(current["player"]["cursor"]["zone"]), won=True,
            relic_ids=(item["id"] for _, item in current["inventory"]["relic"]),
        ):
            return True
        return (
            bool(progress.get(THEME_ROUTES)) and stage_id in (PHANTOM_DEFAULT_STAGE, PHANTOM_DOLL_STAGE)
            and all(has_route_relic(current, relic) for relic in (INVITATION, STAND_IN, INSIGHT))
        )

    def apply_investigation_floor(self, zone, floor, seed, types, preset):
        if preset == PHANTOM_ENCOUNTERS and floor < 6:
            for node in zone["nodes"].values():
                if node["type"] in (types["battle"], types["elite"]):
                    node.pop("stage")
                    node.update(type=REST, realContent={"scene": "scene_rest_enter"})

    def accepted_battle_route_reward(self, current, stage_id, result, reward):
        route_reward = super().accepted_battle_route_reward(current, stage_id, result, reward)
        progress = self.player_data.extra_save.save_obj[RUN_PROGRESS]
        if (
            progress.get(THEME_ROUTES) and opening_roguelike_theme(self.theme_id)["stages"][stage_id]["isBoss"]
            and current["player"]["cursor"]["zone"] == 1002 and has_route_relic(current, INVITATION)
        ):
            route_reward = STAND_IN
        if progress.get(PHANTOM_SILENCE):
            floor = current["player"]["cursor"]["zone"] - self.get_zone_idx(0) + 1
            relic_ids = (item["id"] for _, item in current["inventory"]["relic"])
            route_reward = phantom_silence_reward(
                stage_id, floor=floor, won=result[0], relic_ids=relic_ids,
            ) or route_reward
        return route_reward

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
            node["type"] = self.get_node_type_int(self.theme_id, self.NodeType.BATTLE)
            del node["realContent"]
            offer_node_battle(self, current, stage_id)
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

        if opening_roguelike_pending(current, "BATTLE") is None:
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
