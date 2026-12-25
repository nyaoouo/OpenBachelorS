"""advancedGacha 寻访: the manager of each pool and the opening-mode draws."""
from functools import partial

from fastapi import HTTPException

from ..const.json_const import false, null
from ..const.filepath import CHARACTER_TABLE, GACHA_TABLE, GAMEDATA_CONST
from ..util.const_json_loader import const_json_loader
from . import professions
from ..util.faketime import faketime
from .schedule import pool_is_live as opening_pool_is_live
from ..admin.gacha import (
    ADMIN_POOL_RULE,
    drawable_override_rows,
    get_pool_override,
    roll_pool_override,
)
from ..user.operator_reward import award_opening_operator
from ..mission.missions import record_opening_mission_progress
from ..shop.voucher import refresh_contract_wallet
from .attain import AdvancedGachaAttainManager
from .base import AdvancedGachaSimpleManager, CharRarityRank, gacha_error
from .choose_up import CHOOSE_UP_MANAGERS
from .cost import (
    get_opening_gacha_cost,
    held_count,
    pool_tickets,
    spend_cost,
    refresh_opening_free_pulls,
)
from .double import AdvancedGachaDoubleManager
from .draw_history import record_draw
from .limited import AdvancedGachaLimitedManager
from .linkage import AdvancedGachaLinkageLoopManager, AdvancedGachaLinkageManager
from .local import ProfessionGachaManager, ProgressionGachaManager
from .newbee import OPENING_NEWBEE_POOL_ID, AdvancedGachaNewbeeManager
from .normal import AdvancedGachaNormalManager
from .pools import LINKAGE_LOOP_RULE, get_opening_pool, pool_id_gacha_type_dict, pool_id_is_classic_dict
from .single import AdvancedGachaSingleManager
from .specified6 import AdvancedGachaSpecified6Manager


def get_advanced_gacha_manager(player_data, request_json, response):
    pool_id = request_json["poolId"]
    if pool_id in professions.LOCAL_POOLS:
        if not player_data.is_opening:
            raise HTTPException(status_code=404, detail="gacha_pool_unavailable")
        if pool_id == professions.PROGRESSION.id:
            return ProgressionGachaManager(player_data, request_json, response)
        return ProfessionGachaManager(player_data, request_json, response, professions.LOCAL_POOLS[pool_id])
    gacha_type = pool_id_gacha_type_dict[pool_id]
    if player_data.is_opening and (pool := get_opening_pool(pool_id)) is not None:
        rule = pool["gachaRuleType"]
        if rule in CHOOSE_UP_MANAGERS:
            return CHOOSE_UP_MANAGERS[rule](player_data, request_json, response, pool_id, gacha_type)
        if rule == "GACHAWITHSPECIFIED6":
            return AdvancedGachaSpecified6Manager(player_data, request_json, response, pool_id, gacha_type)
    if gacha_type == "double":
        return AdvancedGachaDoubleManager(
            player_data, request_json, response, pool_id, gacha_type
        )
    if gacha_type == "single":
        return AdvancedGachaSingleManager(
            player_data, request_json, response, pool_id, gacha_type
        )
    if gacha_type == "newbee":
        return AdvancedGachaNewbeeManager(
            player_data, request_json, response, pool_id, gacha_type
        )
    if gacha_type == "limit":
        return AdvancedGachaLimitedManager(
            player_data, request_json, response, pool_id, gacha_type
        )
    if gacha_type == "normal":
        return AdvancedGachaNormalManager(
            player_data, request_json, response, pool_id, gacha_type
        )
    if gacha_type == "attain":
        return AdvancedGachaAttainManager(
            player_data, request_json, response, pool_id, gacha_type
        )
    if gacha_type == "linkage":
        pool = get_opening_pool(pool_id)
        if pool is not None and pool["linkageRuleId"] == LINKAGE_LOOP_RULE:
            return AdvancedGachaLinkageLoopManager(
                player_data, request_json, response, pool_id, gacha_type
            )
        return AdvancedGachaLinkageManager(
            player_data, request_json, response, pool_id, gacha_type
        )
    return AdvancedGachaSimpleManager(
        player_data, request_json, response, pool_id, gacha_type
    )


def initialize_open_linkage_pity(player_data):
    """Set up live linkage pity and refresh limited free pulls; syncData calls this."""
    for _, row in const_json_loader[GACHA_TABLE]["gachaPoolClient"]:
        if row["gachaRuleType"] != "LINKAGE":
            continue
        pool_id = row["gachaPoolId"]
        pool = get_opening_pool(pool_id)
        if pool is not None and opening_pool_is_live(pool):
            manager = get_advanced_gacha_manager(player_data, {"poolId": pool_id}, {})
            manager.initialize_linkage_state()
    refresh_opening_free_pulls(player_data, int(faketime()))


def newbee_draw(player_data, request_json, draw_count):
    pool_id = request_json.get("poolId")
    newbee = player_data["gacha"]["newbee"]
    if pool_id != OPENING_NEWBEE_POOL_ID or pool_id != newbee["poolId"]:
        return gacha_error(400, "gacha_pool_unavailable")
    if not newbee["openFlag"] or newbee["cnt"] < draw_count:
        return gacha_error(400, "gacha_pool_exhausted")

    price = next(
        pool["gachaPrice"]
        for _, pool in const_json_loader[GACHA_TABLE]["newbeeGachaPoolClient"]
        if pool["gachaPoolId"] == pool_id
    )
    cost = get_opening_gacha_cost(request_json, draw_count, price)
    status = player_data["status"]
    if cost is None or any(status[field] < count for field, count in cost.items()):
        if cost is not None and cost.keys() == {"diamondShard"}:
            return gacha_error(5647, "not enough diamond shard")
        return gacha_error(5771, "gacha_tkt_state_error")

    for field, count in cost.items():
        status[field] -= count

    response = {"result": 0}
    manager = get_advanced_gacha_manager(player_data, request_json, response)
    rewards = [
        award_opening_operator(player_data, manager.get_advanced_gacha_result())
        for _ in range(draw_count)
    ]
    record_opening_mission_progress(player_data, "AdvancedGacha", draw_count)
    record_draw(player_data, pool_id, rewards)
    if draw_count == 1:
        response["charGet"] = rewards[0]
    else:
        response["gachaResultList"] = rewards
    return response


def override_pool_detail(rows):
    character_table = const_json_loader[CHARACTER_TABLE]
    chars_by_rarity = {}
    weights_by_rarity = {}
    text = ["每次寻访按以下概率独立抽取，标准寻访保底进度暂停累计。"]
    rows = drawable_override_rows(rows)
    total = sum(row["weight"] for row in rows)
    for row in rows:
        char_id, weight = row["id"], row["weight"]
        character = character_table[char_id]
        rank = CharRarityRank[character["rarity"]].value
        chars_by_rarity.setdefault(rank, []).append(char_id)
        weights_by_rarity[rank] = weights_by_rarity.get(rank, 0) + weight
        percent, fraction = divmod((weight * 20000 + total) // (2 * total), 100)
        text.append(f'{character["name"]}（{rank + 1}星） {percent}.{fraction:02d}%')

    per_avail_list = [
        {
            "rarityRank": rank,
            "charIdList": chars_by_rarity[rank],
            "totalPercent": weights_by_rarity[rank] / total,
        }
        for rank in sorted(chars_by_rarity, reverse=True)
    ]
    return {
        "detailInfo": {
            "gachaObjGroups": null,
            "availCharInfo": {"perAvailList": per_avail_list},
            "upCharInfo": {"perCharList": []},
            "limitedChar": null,
            "weightUpCharInfoList": null,
            "gachaObjList": [
                {
                    "gachaObject": "TEXT",
                    "type": 0,
                    "imageType": 0,
                    "param": "自定义标准寻访",
                },
                {
                    "gachaObject": "TEXT",
                    "type": 5,
                    "imageType": 0,
                    "param": "\n".join(text),
                },
            ],
        },
        "gachaObjGroupType": 0,
        "hasRateUp": false,
    }


def advanced_draw(player_data, request_json, draw_count):
    pool_id = request_json.get("poolId")
    if pool_id == OPENING_NEWBEE_POOL_ID:
        return newbee_draw(player_data, request_json, draw_count)
    pool = get_opening_pool(pool_id)
    if pool is None:
        return gacha_error(400, "gacha_pool_unavailable")
    if not opening_pool_is_live(pool):
        return gacha_error(400, "gacha_pool_closed")

    classic = pool_id_is_classic_dict[pool_id]
    price = const_json_loader[GAMEDATA_CONST]["advancedGachaCrystalCost"]
    now = int(faketime())
    refresh_opening_free_pulls(player_data, now)
    cost = get_opening_gacha_cost(
        request_json, draw_count, price, classic=classic,
        special=pool_tickets(pool, now), free_pool=pool_id if pool["gachaRuleType"] == "LIMITED" else None,
    )
    if cost is None or any(held_count(player_data, key, now) < count for key, count in cost.items()):
        if cost is not None and cost.keys() == {"diamondShard"}:
            return gacha_error(5647, "not enough diamond shard")
        return gacha_error(5771, "gacha_tkt_state_error")

    override = (
        get_pool_override(pool_id) if pool["gachaRuleType"] == ADMIN_POOL_RULE and pool_id not in professions.LOCAL_POOLS else None
    )
    response = {"result": 0}
    manager = get_advanced_gacha_manager(player_data, request_json, response)
    if (reason := manager.draw_refusal()) is not None:
        return gacha_error(400, reason)
    for key, count in cost.items():
        spend_cost(player_data, key, count, now)
    draw_char = (
        partial(roll_pool_override, override)
        if override is not None
        else manager.get_advanced_gacha_result
    )
    rewards = [
        award_opening_operator(player_data, draw_char(), classic=classic)
        for _ in range(draw_count)
    ]
    if draw_count == 1:
        response["charGet"] = rewards[0]
    else:
        response["gachaResultList"] = rewards

    if pool["gachaRuleType"] == "LIMITED":
        limited = player_data["gacha"]["limit"]
        if pool_id not in limited:
            limited[pool_id] = {"poolCnt": 0, "recruitedFreeChar": False, "leastFree": 0}
        limited[pool_id]["poolCnt"] = manager.get_gacha_num()
        currency = pool["LMTGSID"]
        if currency:
            refresh_contract_wallet(player_data, int(faketime()), draw_currency=currency, draw_count=draw_count)
    record_draw(player_data, pool_id, rewards)
    return response
