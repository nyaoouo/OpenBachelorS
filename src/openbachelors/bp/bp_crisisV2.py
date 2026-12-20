import os
from pathlib import Path

from fastapi import APIRouter, HTTPException
from fastapi import Request

from ..const.json_const import true, false, null
from ..const.filepath import CONFIG_JSON, VERSION_JSON, CRISIS_V2_DATA_DIRPATH
from ..util.const_json_loader import const_json_loader
from ..util.faketime import faketime
from ..util.helper import decode_battle_log
from ..util.opening_crisis import (
    CRISIS_LAST_SETTLEMENT,
    project_opening_crisis_catalog,
    refresh_opening_crisis,
)
from ..util.opening_crisis_battle import (
    opening_crisis_battle_error,
    settle_opening_crisis_battle,
    start_opening_crisis_battle,
)
from ..util.opening_crisis_missions import claim_opening_crisis_missions
from ..util.opening_crisis_shop import buy_opening_crisis_good, list_opening_crisis_goods
from ..util.opening_crisis_snapshot import opening_crisis_snapshot_response
from ..util.opening_shop_order import keep_in_order
from ..util.opening_action_receipts import opening_action
from ..util.player_data import player_data_decorator
from ..util.battle_log_logger import log_battle_log_if_necessary

router = APIRouter()


def empty_crisis_v2_data():
    return {
        "seasonId": "",
        "mapStageDataMap": {},
        "mapDetailDataMap": {},
        "seasonConst": {},
        "achievementDataMap": {},
    }


def get_crisis_v2_data():
    crisis_v2_season = const_json_loader[VERSION_JSON]["crisis_v2_season"]

    if not crisis_v2_season:
        crisis_v2_season = ""

    if crisis_v2_season:
        crisis_v2_data_filepath = Path(
            os.path.join(CRISIS_V2_DATA_DIRPATH, f"{crisis_v2_season}.json")
        ).as_posix()

        crisis_v2_data = const_json_loader[crisis_v2_data_filepath]
    else:
        crisis_v2_data = empty_crisis_v2_data()

    return crisis_v2_data


@router.post("/crisisV2/getInfo")
@player_data_decorator
async def crisisV2_getInfo(player_data, request: Request):
    request_json = await request.json()

    if player_data.is_opening:
        catalog = refresh_opening_crisis(player_data)
        timestamp = int(faketime())
        return {
            "info": (
                empty_crisis_v2_data()
                if catalog is None
                else project_opening_crisis_catalog(catalog, timestamp)
            ),
            "ts": timestamp,
        }

    crisis_v2_data = get_crisis_v2_data()

    response = {
        "info": crisis_v2_data.copy(),
        "ts": 1700000000,
    }
    return response


@router.post("/crisisV2/getGoodList")
@player_data_decorator
async def crisisV2_getGoodList(player_data, request: Request):
    request_json = await request.json()
    if player_data.is_opening:
        keep_in_order("/crisisV2/getGoodList")
        return list_opening_crisis_goods(player_data, int(faketime()))

    response = {
        "permanent": [],
        "season": [],
        "progressGoodList": {},
    }
    return response


@router.post("/crisisV2/buyGood")
@player_data_decorator
async def crisisV2_buyGood(player_data, request: Request):
    if not player_data.is_opening:
        raise HTTPException(status_code=404, detail="Not Found")
    payload = await request.json()
    return opening_action(
        player_data, request, "crisis_buy", payload,
        lambda: buy_opening_crisis_good(player_data, payload, int(faketime())),
    )


@router.post("/crisisV2/getSnapshot")
@player_data_decorator
async def crisisV2_getSnapshot(player_data, request: Request):
    request_json = await request.json()
    if player_data.is_opening:
        return opening_crisis_snapshot_response(player_data)

    response = {
        "detail": {},
        "simple": {},
    }
    return response


@router.post("/crisisV2/confirmMissions")
@player_data_decorator
async def crisisV2_confirmMissions(player_data, request: Request):
    if not player_data.is_opening:
        raise HTTPException(status_code=404, detail="Not Found")
    payload = await request.json()
    claimed = False

    def mark_claimed():
        nonlocal claimed
        claimed = True

    return opening_action(
        player_data, request, "crisis_missions", payload,
        lambda: claim_opening_crisis_missions(player_data, payload, on_claim=mark_claimed),
        record_if=lambda: claimed,
    )


@router.post("/crisisV2/battleStart")
@player_data_decorator
async def crisisV2_battleStart(player_data, request: Request):
    request_json = await request.json()

    if player_data.is_opening:
        return start_opening_crisis_battle(player_data, request_json, int(faketime()))

    player_data.extra_save.save_obj["crisis_v2_map_id"] = request_json["mapId"]
    player_data.extra_save.save_obj["crisis_v2_node_lst"] = request_json["runeSlots"]

    response = {
        "result": 0,
        "battleId": "00000000-0000-0000-0000-000000000000",
    }
    return response


def get_rune_lst(map_id, node_lst):
    crisis_v2_data = get_crisis_v2_data()

    rune_lst = []
    for node_id in node_lst:
        rune_id = crisis_v2_data["mapDetailDataMap"][map_id]["nodeDataMap"][node_id][
            "runeId"
        ]
        rune_lst.append(rune_id)

    return rune_lst


def get_basic_score_vec(map_id, rune_lst):
    crisis_v2_data = get_crisis_v2_data()

    basic_score_vec = [0, 0, 0, 0, 0, 0]

    for rune_id in rune_lst:
        rune_score = crisis_v2_data["mapDetailDataMap"][map_id]["runeDataMap"][rune_id][
            "score"
        ]
        rune_dimension = crisis_v2_data["mapDetailDataMap"][map_id]["runeDataMap"][
            rune_id
        ]["dimension"]

        basic_score_vec[rune_dimension] += rune_score

    return basic_score_vec


def get_bonus_score_vec(map_id, node_lst):
    crisis_v2_data = get_crisis_v2_data()

    class MutualExclusionGroup:
        def __init__(self):
            self.max_score_node_set = set()
            self.max_score = 0

        def add(self, node_id):
            rune_id = crisis_v2_data["mapDetailDataMap"][map_id]["nodeDataMap"][
                node_id
            ]["runeId"]
            score = crisis_v2_data["mapDetailDataMap"][map_id]["runeDataMap"][rune_id][
                "score"
            ]
            if score < self.max_score:
                return

            if score > self.max_score:
                self.max_score_node_set = set()
                self.max_score = score

            self.max_score_node_set.add(node_id)

    class NodePack:
        def __init__(self, score, dimension):
            self.node_set = set()
            self.mutual_exclusion_group_dict = {}

            self.score = score
            self.dimension = dimension

        def add(self, node_id, mutual_exclusion_group_id=None):
            if mutual_exclusion_group_id is None:
                self.node_set.add(node_id)
            else:
                if mutual_exclusion_group_id not in self.mutual_exclusion_group_dict:
                    self.mutual_exclusion_group_dict[mutual_exclusion_group_id] = (
                        MutualExclusionGroup()
                    )
                self.mutual_exclusion_group_dict[mutual_exclusion_group_id].add(node_id)

        def check_bonus_available(self, selected_node_set):
            for node_id in self.node_set:
                if node_id not in selected_node_set:
                    return False

            for mutual_exclusion_group_id in self.mutual_exclusion_group_dict:
                mutual_exclusion_group = self.mutual_exclusion_group_dict[
                    mutual_exclusion_group_id
                ]
                found = False
                for node_id in mutual_exclusion_group.max_score_node_set:
                    if node_id in selected_node_set:
                        found = True
                        break
                if not found:
                    return False

            return True

    node_pack_dict = {}

    for node_pack_id, node_pack_obj in crisis_v2_data["mapDetailDataMap"][map_id][
        "bagDataMap"
    ]:
        score = node_pack_obj["rewardScore"]
        dimension = node_pack_obj["dimension"]
        node_pack_dict[node_pack_id] = NodePack(score, dimension)

    for node_id, node_obj in crisis_v2_data["mapDetailDataMap"][map_id]["nodeDataMap"]:
        node_type = node_obj["nodeType"]
        if node_type != "NORMAL":
            continue

        node_pack_id = node_obj["slotPackId"]

        if node_pack_id:
            mutual_exclusion_group_id = node_obj["mutualExclusionGroup"]
            node_pack_dict[node_pack_id].add(node_id, mutual_exclusion_group_id)

    bonus_score_vec = [0, 0, 0, 0, 0, 0]

    selected_node_set = set(node_lst)

    for node_pack_id in node_pack_dict:
        node_pack = node_pack_dict[node_pack_id]

        if node_pack.check_bonus_available(selected_node_set):
            bonus_score_vec[node_pack.dimension] += node_pack.score

    return bonus_score_vec


def get_score_vec(map_id, node_lst, rune_lst):
    basic_score_vec = get_basic_score_vec(map_id, rune_lst)
    bonus_score_vec = get_bonus_score_vec(map_id, node_lst)

    score_vec = []

    for i, j in zip(basic_score_vec, bonus_score_vec):
        score_vec.append(i + j)

    return score_vec


@router.post("/crisisV2/battleFinish")
@player_data_decorator
async def crisisV2_battleFinish(player_data, request: Request):
    request_json = await request.json()

    if player_data.is_opening:
        extra = player_data.extra_save.save_obj
        settled = extra.get(CRISIS_LAST_SETTLEMENT)

        def settle():
            data = request_json.get("data") if isinstance(request_json, dict) else None
            if not isinstance(data, str):
                return opening_crisis_battle_error("missing_crisis_result")
            try:
                summary = decode_battle_log(player_data, data)
            except ValueError:
                return opening_crisis_battle_error("invalid_crisis_result")
            return settle_opening_crisis_battle(player_data, summary, int(faketime()))

        # A battleId replay leaves the last settlement untouched, so it must not evict the full receipt.
        return opening_action(
            player_data, request, "crisis_finish", request_json, settle,
            record_if=lambda: extra.get(CRISIS_LAST_SETTLEMENT) is not settled,
        )

    log_battle_log_if_necessary(player_data, request_json["data"])

    map_id = player_data.extra_save.save_obj["crisis_v2_map_id"]
    node_lst = player_data.extra_save.save_obj["crisis_v2_node_lst"]

    rune_lst = get_rune_lst(map_id, node_lst)

    score_vec = get_score_vec(map_id, node_lst, rune_lst)

    response = {
        "result": 0,
        "mapId": map_id,
        "runeIds": rune_lst,
        "isNewRecord": false,
        "scoreRecord": score_vec,
        "scoreCurrent": score_vec,
        "runeCount": [0, len(rune_lst)],
        "commentNew": [],
        "commentOld": [],
        "ts": 1700000000,
    }
    return response
