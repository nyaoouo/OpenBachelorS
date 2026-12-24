import random

from fastapi import APIRouter, Depends, Request
from fastapi.responses import JSONResponse

from ..const.filepath import CHARACTER_TABLE
from ..util.const_json_loader import const_json_loader
from ..util.faketime import faketime
from ..util.helper import str_tag_cn_dict
from ..depot.item_use import NEWCOMER_VOUCHER_DATA, ItemUseError, consume_opening_consumable
from ..util.operator_reward import award_opening_operator
from ..util.player_data import player_data_decorator
from .bp_mission import require_opening_missions


router = APIRouter()
RARITY_WEIGHTS = {6: 2, 5: 8, 4: 50, 3: 40}
PICK_COUNT = 10


def _voucher_pool(item_id):
    if not isinstance(item_id, str):
        return None
    catalog = const_json_loader[NEWCOMER_VOUCHER_DATA]
    groups = catalog["sixStarGroups"]
    if item_id not in groups:
        return None
    return {
        stars: groups[item_id].copy() if stars == 6
        else catalog["lowerRankCandidates"][str(stars)].copy()
        for stars in RARITY_WEIGHTS
    }


def _voucher_detail(item_id, pool):
    character_table = const_json_loader[CHARACTER_TABLE]
    rates = {stars: weight / sum(RARITY_WEIGHTS.values()) for stars, weight in RARITY_WEIGHTS.items()}
    return {
        "voucherId": item_id,
        "pickNum": PICK_COUNT,
        "hasSecurity": True,
        # The local model uses the ordinary detail's zero-based ranks and fractional rates.
        "securityRarity": 5,
        "startTime": -1,
        "endTime": -1,
        "voucherType": 0,
        "rarityRateList": [
            {"rarity": stars - 1, "rate": rate} for stars, rate in rates.items()
        ],
        "pool": [
            {
                "charId": char_id,
                "charName": character_table[char_id]["name"],
                "rarity": stars - 1,
                "professionName": str_tag_cn_dict[character_table[char_id]["profession"]],
                "weight": 1,
                "dedicatedRate": 0.0,
                "rateLockRatio": 0.0,
                "computedRate": rates[stars] / len(char_ids),
            }
            for stars, char_ids in pool.items()
            for char_id in char_ids
        ],
        "detailData": {
            "gachaObjGroups": None,
            "availCharInfo": {
                "perAvailList": [
                    {"rarityRank": stars - 1, "charIdList": char_ids, "totalPercent": rates[stars]}
                    for stars, char_ids in pool.items()
                ],
            },
            "upCharInfo": {"perCharList": []},
            "limitedChar": None,
            "weightUpCharInfoList": None,
            "gachaObjList": [
                {
                    "gachaObject": "TEXT",
                    "type": 0,
                    "imageType": 0,
                    "param": "首位必得本组六星，其余九次按所列星级概率抽取。同星干员等概率。",
                },
                {"gachaObject": "AVAIL_CHAR", "type": 0, "imageType": 0, "param": None},
            ],
        },
    }


def _draw_operators(pool):
    result = [random.choice(pool[6])]
    for stars in random.choices(
        tuple(RARITY_WEIGHTS), weights=tuple(RARITY_WEIGHTS.values()), k=PICK_COUNT - 1,
    ):
        result.append(random.choice(pool[stars]))
    return result


def _award_operator(player_data, char_id, timestamp):
    reward = award_opening_operator(player_data, char_id, timestamp)
    char_inst_id = reward["charInstId"]
    char = player_data["troop"]["chars"][str(char_inst_id)]
    return {
        "charInstId": char_inst_id,
        "charId": char_id,
        "isNew": bool(reward["isNew"]),
        "itemGet": reward["itemGet"],
        "potent": {"delta": 0, "now": char["potentialRank"]},
    }


@router.post("/depot/getCharGachaVoucherDetail")
async def depot_getCharGachaVoucherDetail(request: Request):
    payload = await request.json()
    item_id = payload.get("itemId") if isinstance(payload, dict) else None
    pool = _voucher_pool(item_id)
    if pool is None:
        return JSONResponse({"errorCode": "voucher_detail_unavailable"}, status_code=400)
    return {"info": _voucher_detail(item_id, pool)}


@router.post("/depot/useCharGachaVoucher", dependencies=[Depends(require_opening_missions)])
@player_data_decorator
async def depot_useCharGachaVoucher(player_data, request: Request):
    payload = await request.json()
    try:
        if not isinstance(payload, dict):
            raise ItemUseError("寻访凭证选择无效")
        item_id = payload.get("itemId")
        pool = _voucher_pool(item_id)
        if pool is None:
            raise ItemUseError("无法使用该特别寻访凭证")
        inst_id = payload.get("instId")
        if not isinstance(inst_id, str) or not inst_id:
            raise ItemUseError("道具实例不存在")
        consumables = player_data["consumable"]
        if item_id not in consumables or inst_id not in consumables[item_id]:
            raise ItemUseError("道具实例不存在")
        entry = consumables[item_id][inst_id]
        expires_at = entry["ts"] if "ts" in entry else None
        if type(expires_at) is not int or expires_at <= 0:
            raise ItemUseError("特别寻访凭证的有效期尚未确认")
        now = int(faketime())
        consume_opening_consumable(player_data, item_id, inst_id, 1, now)
    except ItemUseError as error:
        return JSONResponse({"result": 1, "error": str(error)})

    return {"charGet": [_award_operator(player_data, char_id, now) for char_id in _draw_operators(pool)]}
