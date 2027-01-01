from enum import Enum
import random
from functools import cmp_to_key

from fastapi import APIRouter, HTTPException
from fastapi import Request

from ....const.json_const import true, false, null
from ....const.filepath import SANDBOX_PERM_TABLE
from ....push_message import toast
from ....util.battle_log_logger import log_battle_log_if_necessary
from ....util.const_json_loader import const_json_loader, ConstJson
from ....util.faketime import faketime
from ...run_economy import bind_economy
from ..topics import (
    reclamation_available,
    reclamation_topics,
    refresh_opening_reclamation,
)
from .manager import OpeningReclamationV2, V2_TEMPLATE, V2_TOPIC, day_tier
from .base import save_home_buildings, upgrade_base
from .battle import (
    finish_reclamation_battle,
    set_reclamation_squad,
    start_reclamation_battle,
)
from .economy import (
    alchemy,
    buy_shop_good,
    cook_food,
    craft_item,
    eat_food,
    economy_precondition,
    extract_drinks,
    no_goods,
    unlock_tech,
)
from .guides import refresh_v2_tips
from .missions import choose_event, refresh_v2_supply, remove_supply, set_supply, start_mission
from . import racing as opening_v2_racing
from . import rift as opening_v2_rift
from . import special as opening_v2_special
from . import training
from .runes import season_rune
from ....util.player_data import player_data_decorator
from ..topic_routes import TopicRoute

router = APIRouter(route_class=TopicRoute)

# What the player is told when such a request is refused; its page goes on as if it had been done.
_REFUSED = {
    cook_food: "本次烹饪未完成。",
    extract_drinks: "本次制作未完成。",
    craft_item: "本次制作未完成。",
    alchemy: "本次制作未完成。",
    eat_food: "本次用餐未生效，请重新查看食物库存。",
    save_home_buildings: "本次布置未保存，请重新进入查看。",
    buy_shop_good: "本次交易未完成，请重新查看库存和余额。",
    start_mission: "本次远派未生效，请重新查看远派队伍。",
}


class SandboxBasicManager:
    def __init__(self, player_data, topic_id, request_json, response):
        self.player_data = player_data
        self.topic_id = topic_id
        self.request_json = request_json
        self.response = response

    def sandboxPerm_sandboxV2_setSquad(self):
        squad_lst = self.player_data["sandboxPerm"]["template"]["SANDBOX_V2"][
            self.topic_id
        ]["troop"]["squad"].copy()

        squad_idx = self.request_json["index"]

        squad_lst[squad_idx]["slots"] = self.request_json["slots"]
        squad_lst[squad_idx]["tools"] = self.request_json["tools"]

        self.player_data["sandboxPerm"]["template"]["SANDBOX_V2"][self.topic_id][
            "troop"
        ]["squad"] = squad_lst

    def calc_extra_rune(self):
        sandbox_perm_table = const_json_loader[SANDBOX_PERM_TABLE]

        if self.player_data["sandboxPerm"]["template"]["SANDBOX_V2"][self.topic_id][
            "status"
        ]["isChallenge"]:
            self.response["extraRunes"].append("challenge_daily")
            challenge_day = min(
                self.player_data["sandboxPerm"]["template"]["SANDBOX_V2"][
                    self.topic_id
                ]["main"]["game"]["day"],
                100,
            )
            detail = sandbox_perm_table["detail"]["SANDBOX_V2"][self.topic_id]
            if self.player_data.is_opening:
                milestones = detail["challengeModeData"]["challengeModeDifficultyData"]
                days = (
                    row["challengeDay"] for _, row in milestones
                    if row["challengeDay"] <= challenge_day
                )
            else:
                days = range(1, challenge_day)
            for day in days:
                challenge_day_buff = f"challenge_day_{day}"
                if challenge_day_buff in detail["runeDatas"]:
                    self.response["extraRunes"].append(challenge_day_buff)

        squad_idx = self.request_json["squadIdx"]
        squad_tool_lst = self.player_data["sandboxPerm"]["template"]["SANDBOX_V2"][
            self.topic_id
        ]["troop"]["squad"][squad_idx]["tools"].copy()

        stock = self.player_data["sandboxPerm"]["template"]["SANDBOX_V2"][
            self.topic_id
        ]["build"]["tactical"].copy()
        for squad_tool in squad_tool_lst:
            if self.player_data.is_opening and stock.get(squad_tool, 0) <= 0:
                continue
            squad_tool_obj = sandbox_perm_table["detail"]["SANDBOX_V2"][self.topic_id][
                "itemTrapData"
            ][squad_tool]
            if "buffId" in squad_tool_obj:
                squad_tool_buff = squad_tool_obj["buffId"]

                if squad_tool_buff:
                    self.response["extraRunes"].append(squad_tool_buff)

    def sandboxPerm_sandboxV2_battleStart(self):
        self.response.update(
            {
                "battleId": "00000000-0000-0000-0000-000000000000",
                "isEnemyRush": false,
                "shinyAnimals": {},
                "shinyUniEnemy": [],
                "lureInsect": [],
                "extraRunes": [],
            }
        )

        self.calc_extra_rune()

        node_id = self.request_json["nodeId"]
        self.player_data.extra_save.save_obj["cur_node_id"] = node_id

    def sandboxPerm_sandboxV2_battleFinish(self):
        self.response.update(
            {
                "success": true,
                "rewards": [],
                "randomRewards": [],
                "costItems": [],
                "isEnemyRush": false,
                "enemyRushCount": [],
            }
        )

        if self.player_data.extra_save.save_obj.get("cur_node_id", None) is None:
            return

        node_id = self.player_data.extra_save.save_obj["cur_node_id"]
        self.apply_battle_buildings(node_id, self.request_json["sandboxV2Data"]["placedItems"])

    def apply_battle_buildings(self, node_id, placed_items, *, retain_damage=False, stage=None):
        if stage is None:
            stage = self.player_data["sandboxPerm"]["template"]["SANDBOX_V2"][
                self.topic_id
            ]["main"]["stage"]["node"][node_id]
        node_building_lst = stage["building"].copy()

        for placed_item in placed_items:
            hp = placed_item["value"]["hpRatio"]
            if hp:
                building_op = self.BuildingOp.CONSTRUCT
            else:
                building_op = self.BuildingOp.DESTROY

            building_id = placed_item["key"]["itemId"]
            row = placed_item["key"]["position"]["row"]
            col = placed_item["key"]["position"]["col"]
            building_dir = placed_item["value"]["direction"]

            building_op_ret = self.execute_building_op(
                building_op, node_building_lst, row, col, building_dir, building_id,
                hp_ratio=hp if retain_damage else 10000,
            )

            # presume that buff building can't be built this way
            if building_op is self.BuildingOp.DESTROY:
                building_id = building_op_ret
                if building_id is not None:
                    self.check_building_buff(building_id, building_op)

        stage["building"] = node_building_lst

    def sandboxPerm_sandboxV2_eatFood(self):
        char_num_id = self.request_json["charInstId"]

        food_inst_id = self.request_json["foodInstId"]
        food_obj = self.player_data["sandboxPerm"]["template"]["SANDBOX_V2"][
            self.topic_id
        ]["cook"]["food"][food_inst_id].copy()

        food_id = food_obj["id"]
        food_sub_lst = food_obj["sub"]

        self.player_data["sandboxPerm"]["template"]["SANDBOX_V2"][self.topic_id][
            "troop"
        ]["food"][str(char_num_id)] = {
            "id": food_id,
            "sub": food_sub_lst,
            "day": -1,
        }

        sandbox_perm_table = const_json_loader[SANDBOX_PERM_TABLE]

        food_rune_lst = []

        # code only for sandbox_1
        if food_sub_lst == ["sandbox_1_condiment", "sandbox_1_condiment"]:
            food_rune = f"{food_id}_x"
            if (
                food_rune
                not in sandbox_perm_table["detail"]["SANDBOX_V2"][self.topic_id][
                    "runeDatas"
                ]
            ):
                food_rune = food_id
        else:
            food_rune = food_id

        food_rune_lst.append(food_rune)

        for food_sub in food_sub_lst:
            if food_sub_rune := season_rune(
                sandbox_perm_table["detail"]["SANDBOX_V2"][self.topic_id], food_sub
            ):
                food_rune_lst.append(food_sub_rune)

        self.player_data["sandboxPerm"]["template"]["SANDBOX_V2"][self.topic_id][
            "buff"
        ]["rune"]["char"][str(char_num_id)] = food_rune_lst

    class BuildingOp(Enum):
        CONSTRUCT = 1
        DESTROY = 3

    @classmethod
    def execute_building_op(
        cls,
        building_op,
        node_building_lst,
        row,
        col,
        building_dir=None,
        building_id=None,
        *,
        hp_ratio=10000,
    ):
        building_pos = [row, col]

        building_idx = -1
        for i, building_obj in enumerate(node_building_lst):
            if building_obj["pos"] == building_pos:
                building_idx = i
                break

        if building_op is cls.BuildingOp.CONSTRUCT:
            building_obj = {
                "key": building_id,
                "pos": building_pos,
                "hpRatio": hp_ratio,
                "dir": building_dir,
            }
            if building_idx == -1:
                node_building_lst.append(building_obj)
            else:
                # warn: can only overwrite building of the same kind (building buff issue)
                node_building_lst[building_idx] = building_obj
        elif building_op is cls.BuildingOp.DESTROY:
            if building_idx != -1:
                building_id = node_building_lst[building_idx]["key"]
                node_building_lst.pop(building_idx)
                return building_id

        return None

    class BuffOp(Enum):
        ADD = 0
        REMOVE = 1

    def execute_buff_op(self, buff_op, buff):
        buff_lst = self.player_data["sandboxPerm"]["template"]["SANDBOX_V2"][
            self.topic_id
        ]["buff"]["rune"]["global"].copy()

        if buff_op is self.BuffOp.ADD:
            buff_lst.append(buff)
        else:
            for i in range(len(buff_lst)):
                if buff_lst[i] == buff:
                    buff_lst.pop(i)
                    break

        self.player_data["sandboxPerm"]["template"]["SANDBOX_V2"][self.topic_id][
            "buff"
        ]["rune"]["global"] = buff_lst

    def check_building_buff(self, building_id, building_op):
        sandbox_perm_table = const_json_loader[SANDBOX_PERM_TABLE]

        building_obj = sandbox_perm_table["detail"]["SANDBOX_V2"][self.topic_id][
            "itemTrapData"
        ][building_id]

        if "buffId" in building_obj:
            building_buff = building_obj["buffId"]

            if building_buff:
                if building_op is self.BuildingOp.CONSTRUCT:
                    buff_op = self.BuffOp.ADD
                else:
                    buff_op = self.BuffOp.REMOVE
                self.execute_buff_op(buff_op, building_buff)

    def sandboxPerm_sandboxV2_homeBuildSave(self):
        node_id = self.request_json["nodeId"]

        node_building_lst = self.player_data["sandboxPerm"]["template"]["SANDBOX_V2"][
            self.topic_id
        ]["main"]["stage"]["node"][node_id]["building"].copy()

        operation_lst = self.request_json["operation"]
        for operation_obj in operation_lst:
            if operation_obj["type"] == 1:
                building_op = self.BuildingOp.CONSTRUCT
            elif operation_obj["type"] == 3:
                building_op = self.BuildingOp.DESTROY
            else:
                continue
            row = operation_obj["pos"]["row"]
            col = operation_obj["pos"]["col"]
            building_dir = operation_obj.get("dir", None)
            building_id = operation_obj.get("buildingId", None)
            building_op_ret = self.execute_building_op(
                building_op, node_building_lst, row, col, building_dir, building_id
            )
            if building_op is self.BuildingOp.DESTROY:
                building_id = building_op_ret
            if building_id is not None:
                self.check_building_buff(building_id, building_op)

        self.player_data["sandboxPerm"]["template"]["SANDBOX_V2"][self.topic_id][
            "main"
        ]["stage"]["node"][node_id]["building"] = node_building_lst

        animal_lst = []

        for room_id in self.request_json["catchedAnimals"]:
            room_obj = self.request_json["catchedAnimals"][room_id]

            enemy_lst = []

            for enemy_id in room_obj:
                enemy_lst.append({"id": enemy_id, "count": room_obj[enemy_id]})

            animal_lst.append({"room": int(room_id), "enemy": enemy_lst})

        self.player_data["sandboxPerm"]["template"]["SANDBOX_V2"][self.topic_id][
            "main"
        ]["stage"]["node"][node_id]["animal"] = animal_lst

    def sandboxPerm_sandboxV2_switchMode(self):
        mode = self.request_json["mode"]
        prev_mode = self.player_data["sandboxPerm"]["template"]["SANDBOX_V2"][
            self.topic_id
        ]["status"]["mode"]

        # code only for sandbox_1
        normal_mode_buff_lst = ["normal_mode_buff1", "normal_mode_buff3"]

        if mode == 0:
            for normal_mode_buff in normal_mode_buff_lst:
                self.execute_buff_op(self.BuffOp.REMOVE, normal_mode_buff)
        elif prev_mode == 0:
            for normal_mode_buff in normal_mode_buff_lst:
                self.execute_buff_op(self.BuffOp.ADD, normal_mode_buff)

        self.player_data["sandboxPerm"]["template"]["SANDBOX_V2"][self.topic_id][
            "status"
        ]["mode"] = mode

    def sandboxPerm_sandboxV2_monthBattleStart(self):
        self.response.update(
            {
                "battleId": "00000000-0000-0000-0000-000000000000",
                "extraRunes": [],
            }
        )

        self.calc_extra_rune()

    def sandboxPerm_sandboxV2_monthBattleFinish(self):
        self.response.update(
            {
                "success": true,
                "firstPass": false,
                "enemyRushCount": [0, 1],
            }
        )

    # code only for sandbox_1
    NODE_ID_NUM_RIVAL_DICT = ConstJson(
        {
            "nEB55": 4,
            "nACB1": 4,
            "n06C5": 4,
            "n36A1": 5,
            "n4BD8": 9,
            "n8594": 9,
            "n7EF6": 9,
            "nEF76": 9,
        }
    )

    def sandboxPerm_sandboxV2_racing_battleStart(self):
        node_id = self.request_json["nodeId"]

        racer_inst_id = self.request_json["instId"]
        self.player_data.extra_save.save_obj["cur_racer_inst_id"] = racer_inst_id

        sandbox_perm_table = const_json_loader[SANDBOX_PERM_TABLE]
        racer_id_lst = []
        for racer_id, racer_obj in sandbox_perm_table["detail"]["SANDBOX_V2"][
            self.topic_id
        ]["racingData"]["racerBasicInfo"]:
            racer_id_lst.append(racer_id)

        num_rival = self.NODE_ID_NUM_RIVAL_DICT[node_id]
        rival_lst = random.choices(racer_id_lst, k=num_rival)
        self.player_data.extra_save.save_obj["cur_rival_lst"] = rival_lst

        racer_lst = []
        for i, racer_id in enumerate(rival_lst):
            rival_inst_id = f"rr_{i}"
            racer_lst.append(
                {
                    "inst": rival_inst_id,
                    "id": racer_id,
                    "attrib": sandbox_perm_table["detail"]["SANDBOX_V2"][self.topic_id][
                        "racingData"
                    ]["racerBasicInfo"][racer_id]["attributeMaxValue"].copy(),
                    "skill": {"born": null, "learned": null},
                }
            )

        racer_obj = self.player_data["sandboxPerm"]["template"]["SANDBOX_V2"][
            self.topic_id
        ]["racing"]["bag"]["racer"][racer_inst_id].copy()
        racer_lst.append(
            {
                "inst": racer_inst_id,
                "id": racer_obj["id"],
                "attrib": racer_obj["attrib"],
                "skill": {"born": null, "learned": null},
            }
        )

        random.shuffle(racer_lst)

        self.response.update(
            {
                "battleId": "00000000-0000-0000-0000-000000000000",
                "myRacer": racer_inst_id,
                "racers": racer_lst,
            }
        )

    @staticmethod
    def rank_lst_cmp(lhs, rhs):
        if lhs["time"] != -1 and rhs["time"] != -1:
            return lhs["time"] - rhs["time"]
        if lhs["time"] != -1:
            return -1
        if rhs["time"] != -1:
            return 1
        return 0

    def sandboxPerm_sandboxV2_racing_battleFinish(self):
        racer_inst_id = self.player_data.extra_save.save_obj.get("cur_racer_inst_id")
        rival_lst = self.player_data.extra_save.save_obj["cur_rival_lst"]

        rank_lst = []
        for i, racer_id in enumerate(rival_lst):
            rival_inst_id = f"rr_{i}"
            rank_lst.append(
                {
                    "inst": rival_inst_id,
                    "name": {"prefix": "prefix_1", "suffix": "suffix_1"},
                    "id": racer_id,
                    "time": self.request_json["racingData"]["record"][rival_inst_id][
                        "time"
                    ],
                }
            )

        racer_obj = self.player_data["sandboxPerm"]["template"]["SANDBOX_V2"][
            self.topic_id
        ]["racing"]["bag"]["racer"][racer_inst_id].copy()
        rank_lst.append(
            {
                "inst": racer_inst_id,
                "name": racer_obj["name"],
                "id": racer_obj["id"],
                "time": self.request_json["racingData"]["record"][racer_inst_id][
                    "time"
                ],
            }
        )

        rank_lst.sort(key=cmp_to_key(self.rank_lst_cmp))

        self.response.update(
            {
                "giveUp": false,
                "myRacer": racer_inst_id,
                "ranklist": rank_lst,
                "bestTime": rank_lst[0]["time"],
                "myMedalId": null,
                "isNewBest": false,
                "rewards": [],
            }
        )

    CHALLENGE_DAY = 99999

    def update_hard_ratio(self):
        challenge_day = self.player_data["sandboxPerm"]["template"]["SANDBOX_V2"][
            self.topic_id
        ]["main"]["game"]["day"]
        hard_ratio = 10 + challenge_day * 1 + (challenge_day - 1) // 9 * 10
        self.player_data["sandboxPerm"]["template"]["SANDBOX_V2"][self.topic_id][
            "challenge"
        ]["cur"]["hardRatio"] = hard_ratio

    def sandboxPerm_sandboxV2_enterChallenge(self):
        if (
            self.player_data["sandboxPerm"]["template"]["SANDBOX_V2"][self.topic_id][
                "status"
            ]["mode"]
            != 0
        ):
            pseudo_request_json = {"mode": 0}
            pseudo_sandbox_manager = self.__class__(
                self.player_data, self.topic_id, pseudo_request_json, {}
            )
            pseudo_sandbox_manager.sandboxPerm_sandboxV2_switchMode()
        self.player_data["sandboxPerm"]["template"]["SANDBOX_V2"][self.topic_id][
            "challenge"
        ]["status"] = 1

        self.player_data["sandboxPerm"]["template"]["SANDBOX_V2"][self.topic_id][
            "challenge"
        ]["cur"] = {
            "instId": 1,
            "startDay": 1,
            "startLoadTimes": 0,
            "enemyKill": 0,
            "hardRatio": 11,
        }

        self.player_data["sandboxPerm"]["template"]["SANDBOX_V2"][self.topic_id][
            "status"
        ]["isChallenge"] = true

        self.player_data["sandboxPerm"]["template"]["SANDBOX_V2"][self.topic_id][
            "main"
        ]["game"]["day"] = self.CHALLENGE_DAY

        self.execute_buff_op(self.BuffOp.ADD, "season_rainy")

        self.update_hard_ratio()

    def sandboxPerm_sandboxV2_settleChallenge(self):
        self.player_data["sandboxPerm"]["template"]["SANDBOX_V2"][self.topic_id][
            "challenge"
        ]["status"] = 2

    def sandboxPerm_sandboxV2_exitChallenge(self):
        self.player_data["sandboxPerm"]["template"]["SANDBOX_V2"][self.topic_id][
            "challenge"
        ]["status"] = 0

        self.player_data["sandboxPerm"]["template"]["SANDBOX_V2"][self.topic_id][
            "challenge"
        ]["cur"] = null

        self.player_data["sandboxPerm"]["template"]["SANDBOX_V2"][self.topic_id][
            "status"
        ]["isChallenge"] = false

        self.player_data["sandboxPerm"]["template"]["SANDBOX_V2"][self.topic_id][
            "main"
        ]["game"]["day"] = 1

        self.execute_buff_op(self.BuffOp.REMOVE, "season_rainy")


def _legacy_action(player_data, body, action):
    response = {}
    action(SandboxBasicManager(player_data, body["topicId"], body, response))
    return response


def _v2_action(player_data, request_json, action, *, keeps_settlement=False, wrapped=None):
    from ....activities import refresh_activity_missions
    from ..medals import refresh_opening_reclamation_medals
    from .recipes import refresh_v2_recipes

    if not player_data.is_opening:
        raise HTTPException(status_code=404)
    if not reclamation_available(player_data):
        return {"result": 1, "error": "Reclamation Algorithm is locked"}
    topic_id = request_json.get("topicId")
    if not isinstance(topic_id, str) or reclamation_topics().get(topic_id) != V2_TEMPLATE:
        return {"result": 1, "error": "Unknown Reclamation Algorithm V2 topic"}
    timestamp = int(faketime())
    refresh_opening_reclamation(player_data, timestamp)
    bind_economy("sandbox_perm", topic_id, lambda: day_tier(player_data))  # the refresh may have bound another season
    world = OpeningReclamationV2(player_data, timestamp)
    name = (wrapped or action).__name__
    if training.serves(world, name):
        return training.perform(world, request_json, name)
    if not keeps_settlement:
        # Any other action first closes a settlement page that was left open.
        opening_v2_rift.close_rift(world, {})
    response = action(world, request_json)
    if isinstance(response, dict) and "error" not in response:
        if world._game() is not None:
            if not world.theme["status"]["isChallenge"]:
                opening_v2_rift.refresh_fixed_order(world.theme, world.extra)
            refresh_v2_recipes(world.theme, world.detail)
            refresh_v2_supply(world.theme, world.detail)
            refresh_v2_tips(world)
        refresh_opening_reclamation_medals(player_data, timestamp, topic_id=topic_id)
        refresh_activity_missions(player_data, timestamp)
    return response


def _v2_battle_action(player_data, request_json, action, *, keeps_settlement=False):
    def perform(world, body):
        manager = SandboxBasicManager(player_data, body["topicId"], body, {})
        return action(world, manager)

    return _v2_action(player_data, request_json, perform, keeps_settlement=keeps_settlement, wrapped=action)


def _with_notice(action, request_json, reply):
    if "error" not in reply or action not in _REFUSED:
        return reply
    detail = const_json_loader[SANDBOX_PERM_TABLE]["detail"][V2_TEMPLATE][V2_TOPIC]
    return toast(_REFUSED[action], **no_goods(detail, action, request_json), **reply)


def _v2_economy_action(player_data, request_json, action, *, challenge=False, rift=False):
    def perform(world, body):
        error = economy_precondition(world, challenge=challenge, rift=rift)
        return error if error else action(world, body)

    reply = _v2_action(player_data, request_json, perform, wrapped=action)
    return _with_notice(action, request_json, reply)


@router.post("/sandboxPerm/sandboxV2/createGame")
@player_data_decorator
async def sandboxPerm_sandboxV2_createGame(player_data, request: Request):
    return _v2_action(player_data, await request.json(), OpeningReclamationV2.create_game)


@router.post("/sandboxPerm/sandboxV2/guideLoad")
@player_data_decorator
async def sandboxPerm_sandboxV2_guideLoad(player_data, request: Request):
    return _v2_action(player_data, await request.json(), OpeningReclamationV2.guide_load)


@router.post("/sandboxPerm/sandboxV2/load")
@player_data_decorator
async def sandboxPerm_sandboxV2_load(player_data, request: Request):
    return _v2_action(player_data, await request.json(), OpeningReclamationV2.load)


@router.post("/sandboxPerm/sandboxV2/discardAp")
@player_data_decorator
async def sandboxPerm_sandboxV2_discardAp(player_data, request: Request):
    return _v2_action(player_data, await request.json(), OpeningReclamationV2.discard_ap)


@router.post("/sandboxPerm/sandboxV2/settleDay")
@player_data_decorator
async def sandboxPerm_sandboxV2_settleDay(player_data, request: Request):
    return _v2_action(player_data, await request.json(), OpeningReclamationV2.settle_day)


@router.post("/sandboxPerm/sandboxV2/nextDay")
@player_data_decorator
async def sandboxPerm_sandboxV2_nextDay(player_data, request: Request):
    return _v2_action(player_data, await request.json(), OpeningReclamationV2.next_day)


@router.post("/sandboxPerm/sandboxV2/settleGame")
@player_data_decorator
async def sandboxPerm_sandboxV2_settleGame(player_data, request: Request):
    return _v2_action(player_data, await request.json(), OpeningReclamationV2.settle_game)


@router.post("/sandboxPerm/sandboxV2/setSquad")
@player_data_decorator
async def sandboxPerm_sandboxV2_setSquad(player_data, request: Request):
    request_json = await request.json()
    if player_data.is_opening:
        return _v2_battle_action(player_data, request_json, set_reclamation_squad)
    return _legacy_action(player_data, request_json, SandboxBasicManager.sandboxPerm_sandboxV2_setSquad)


@router.post("/sandboxPerm/sandboxV2/battleStart")
@player_data_decorator
async def sandboxPerm_sandboxV2_battleStart(player_data, request: Request):
    request_json = await request.json()
    if player_data.is_opening:
        return _v2_battle_action(player_data, request_json, start_reclamation_battle)
    return _legacy_action(player_data, request_json, SandboxBasicManager.sandboxPerm_sandboxV2_battleStart)


@router.post("/sandboxPerm/sandboxV2/battleFinish")
@player_data_decorator
async def sandboxPerm_sandboxV2_battleFinish(player_data, request: Request):
    request_json = await request.json()
    if player_data.is_opening:
        # A resent report of a rift's last battle must leave its settlement page open.
        return _v2_battle_action(player_data, request_json, finish_reclamation_battle, keeps_settlement=True)
    log_battle_log_if_necessary(player_data, request_json["data"])
    return _legacy_action(player_data, request_json, SandboxBasicManager.sandboxPerm_sandboxV2_battleFinish)


@router.post("/sandboxPerm/sandboxV2/eatFood")
@player_data_decorator
async def sandboxPerm_sandboxV2_eatFood(player_data, request: Request):
    request_json = await request.json()
    if player_data.is_opening:
        reply = _v2_battle_action(player_data, request_json, eat_food)
        return _with_notice(eat_food, request_json, reply)
    return _legacy_action(player_data, request_json, SandboxBasicManager.sandboxPerm_sandboxV2_eatFood)


@router.post("/sandboxPerm/sandboxV2/homeBuildSave")
@player_data_decorator
async def sandboxPerm_sandboxV2_homeBuildSave(player_data, request: Request):
    request_json = await request.json()
    if player_data.is_opening:
        return _v2_economy_action(player_data, request_json, save_home_buildings, challenge=True, rift=True)
    return _legacy_action(player_data, request_json, SandboxBasicManager.sandboxPerm_sandboxV2_homeBuildSave)


@router.post("/sandboxPerm/sandboxV2/extract")
@player_data_decorator
async def sandboxPerm_sandboxV2_extract(player_data, request: Request):
    return _v2_economy_action(player_data, await request.json(), extract_drinks, challenge=True, rift=True)


@router.post("/sandboxPerm/sandboxV2/cook")
@player_data_decorator
async def sandboxPerm_sandboxV2_cook(player_data, request: Request):
    return _v2_economy_action(player_data, await request.json(), cook_food, challenge=True)


@router.post("/sandboxPerm/sandboxV2/build")
@player_data_decorator
async def sandboxPerm_sandboxV2_build(player_data, request: Request):
    return _v2_economy_action(player_data, await request.json(), craft_item, challenge=True)


@router.post("/sandboxPerm/sandboxV2/alchemy")
@player_data_decorator
async def sandboxPerm_sandboxV2_alchemy(player_data, request: Request):
    return _v2_economy_action(player_data, await request.json(), alchemy, challenge=True)


@router.post("/sandboxPerm/sandboxV2/baseUpgrade")
@player_data_decorator
async def sandboxPerm_sandboxV2_baseUpgrade(player_data, request: Request):
    return _v2_economy_action(player_data, await request.json(), upgrade_base)


@router.post("/sandboxPerm/sandboxV2/unlockTech")
@player_data_decorator
async def sandboxPerm_sandboxV2_unlockTech(player_data, request: Request):
    return _v2_economy_action(player_data, await request.json(), unlock_tech)


@router.post("/sandboxPerm/sandboxV2/shopBuy")
@player_data_decorator
async def sandboxPerm_sandboxV2_shopBuy(player_data, request: Request):
    return _v2_economy_action(player_data, await request.json(), buy_shop_good)


@router.post("/sandboxPerm/sandboxV2/eventChoice")
@player_data_decorator
async def sandboxPerm_sandboxV2_eventChoice(player_data, request: Request):
    return _v2_economy_action(player_data, await request.json(), choose_event, rift=True)


@router.post("/sandboxPerm/sandboxV2/startMission")
@player_data_decorator
async def sandboxPerm_sandboxV2_startMission(player_data, request: Request):
    return _v2_economy_action(player_data, await request.json(), start_mission)


@router.post("/sandboxPerm/sandboxV2/setSupply")
@player_data_decorator
async def sandboxPerm_sandboxV2_setSupply(player_data, request: Request):
    return _v2_economy_action(player_data, await request.json(), set_supply)


@router.post("/sandboxPerm/sandboxV2/removeSupply")
@player_data_decorator
async def sandboxPerm_sandboxV2_removeSupply(player_data, request: Request):
    return _v2_economy_action(player_data, await request.json(), remove_supply)


@router.post("/sandboxPerm/sandboxV2/switchMode")
@player_data_decorator
async def sandboxPerm_sandboxV2_switchMode(player_data, request: Request):
    request_json = await request.json()
    if player_data.is_opening:
        return _v2_action(player_data, request_json, OpeningReclamationV2.switch_mode)
    return _legacy_action(player_data, request_json, SandboxBasicManager.sandboxPerm_sandboxV2_switchMode)


@router.post("/sandboxPerm/sandboxV2/monthBattleStart")
@player_data_decorator
async def sandboxPerm_sandboxV2_monthBattleStart(player_data, request: Request):
    request_json = await request.json()
    if player_data.is_opening:
        return _v2_battle_action(player_data, request_json, opening_v2_special.start_month_battle)
    return _legacy_action(player_data, request_json, SandboxBasicManager.sandboxPerm_sandboxV2_monthBattleStart)


@router.post("/sandboxPerm/sandboxV2/monthBattleFinish")
@player_data_decorator
async def sandboxPerm_sandboxV2_monthBattleFinish(player_data, request: Request):
    request_json = await request.json()
    if player_data.is_opening:
        return _v2_action(player_data, request_json, opening_v2_special.finish_month_battle)
    log_battle_log_if_necessary(player_data, request_json["data"])
    return _legacy_action(player_data, request_json, SandboxBasicManager.sandboxPerm_sandboxV2_monthBattleFinish)


@router.post("/sandboxPerm/sandboxV2/racing/battleStart")
@player_data_decorator
async def sandboxPerm_sandboxV2_racing_battleStart(player_data, request: Request):
    request_json = await request.json()
    if player_data.is_opening:
        return _v2_action(player_data, request_json, opening_v2_racing.start_race)
    return _legacy_action(player_data, request_json, SandboxBasicManager.sandboxPerm_sandboxV2_racing_battleStart)


@router.post("/sandboxPerm/sandboxV2/racing/battleFinish")
@player_data_decorator
async def sandboxPerm_sandboxV2_racing_battleFinish(player_data, request: Request):
    request_json = await request.json()
    if player_data.is_opening:
        return _v2_action(player_data, request_json, opening_v2_racing.finish_race)
    log_battle_log_if_necessary(player_data, request_json["data"])
    return _legacy_action(player_data, request_json, SandboxBasicManager.sandboxPerm_sandboxV2_racing_battleFinish)


@router.post("/sandboxPerm/sandboxV2/racing/register")
@player_data_decorator
async def sandboxPerm_sandboxV2_racing_register(player_data, request: Request):
    return _v2_action(player_data, await request.json(), opening_v2_racing.register_racer)


@router.post("/sandboxPerm/sandboxV2/racing/release")
@player_data_decorator
async def sandboxPerm_sandboxV2_racing_release(player_data, request: Request):
    return _v2_action(player_data, await request.json(), opening_v2_racing.release_racers)


@router.post("/sandboxPerm/sandboxV2/racing/learnTalent")
@player_data_decorator
async def sandboxPerm_sandboxV2_racing_learnTalent(player_data, request: Request):
    return _v2_action(player_data, await request.json(), opening_v2_racing.learn_racer_talent)


@router.post("/sandboxPerm/sandboxV2/racing/saveMark")
@player_data_decorator
async def sandboxPerm_sandboxV2_racing_saveMark(player_data, request: Request):
    return _v2_action(player_data, await request.json(), opening_v2_racing.mark_racer)


@router.post("/sandboxPerm/sandboxV2/enterChallenge")
@player_data_decorator
async def sandboxPerm_sandboxV2_enterChallenge(player_data, request: Request):
    request_json = await request.json()
    if player_data.is_opening:
        return _v2_action(player_data, request_json, opening_v2_special.enter_challenge)
    return _legacy_action(player_data, request_json, SandboxBasicManager.sandboxPerm_sandboxV2_enterChallenge)


@router.post("/sandboxPerm/sandboxV2/settleChallenge")
@player_data_decorator
async def sandboxPerm_sandboxV2_settleChallenge(player_data, request: Request):
    request_json = await request.json()
    if player_data.is_opening:
        return _v2_action(player_data, request_json, opening_v2_special.settle_challenge)
    return _legacy_action(player_data, request_json, SandboxBasicManager.sandboxPerm_sandboxV2_settleChallenge)


@router.post("/sandboxPerm/sandboxV2/exitChallenge")
@player_data_decorator
async def sandboxPerm_sandboxV2_exitChallenge(player_data, request: Request):
    request_json = await request.json()
    if player_data.is_opening:
        return _v2_action(player_data, request_json, opening_v2_special.exit_challenge)
    return _legacy_action(player_data, request_json, SandboxBasicManager.sandboxPerm_sandboxV2_exitChallenge)


@router.post("/sandboxPerm/sandboxV2/getChallengeReward")
@player_data_decorator
async def sandboxPerm_sandboxV2_getChallengeReward(player_data, request: Request):
    return _v2_action(player_data, await request.json(), opening_v2_special.claim_challenge_rewards)


@router.post("/sandboxPerm/sandboxV2/riftCreate")
@player_data_decorator
async def sandboxPerm_sandboxV2_riftCreate(player_data, request: Request):
    return _v2_action(player_data, await request.json(), opening_v2_rift.create_rift)


@router.post("/sandboxPerm/sandboxV2/riftSettle")
@player_data_decorator
async def sandboxPerm_sandboxV2_riftSettle(player_data, request: Request):
    return _v2_action(
        player_data, await request.json(), opening_v2_rift.settle_rift, keeps_settlement=True,
    )


@router.post("/sandboxPerm/sandboxV2/riftClose")
@player_data_decorator
async def sandboxPerm_sandboxV2_riftClose(player_data, request: Request):
    return _v2_action(player_data, await request.json(), opening_v2_rift.close_rift, keeps_settlement=True)


@router.post("/sandboxPerm/sandboxV2/riftSetDifficulty")
@player_data_decorator
async def sandboxPerm_sandboxV2_riftSetDifficulty(player_data, request: Request):
    return _v2_action(player_data, await request.json(), opening_v2_rift.set_rift_difficulty)


@router.post("/sandboxPerm/sandboxV2/riftSetTeam")
@player_data_decorator
async def sandboxPerm_sandboxV2_riftSetTeam(player_data, request: Request):
    return _v2_action(player_data, await request.json(), opening_v2_rift.set_rift_team)
