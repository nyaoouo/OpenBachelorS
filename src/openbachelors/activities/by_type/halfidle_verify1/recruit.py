"""Appointments from random pools, mobile orders and direct invitations."""

from fastapi import Request

from ....content.requests import refused
from ....util import run_random as random
from ....util.const_json_loader import const_json_loader
from ....util.helper import get_char_num_id
from ....util.player_data import player_data_decorator
from .state import RULES, character, grant, mobile_candidates, new_member, record, router, session, spend


def _appointed(troop, char_id):
    key = str(get_char_num_id(char_id))
    return key in troop["char"] and not troop["char"][key]["isAssist"]


def _eligible(player_data, data, char_id):
    return (not data["gachaCharData"][char_id]["isLinkageChar"]
            or str(get_char_num_id(char_id)) in player_data["troop"]["chars"])


def _normal_pool(player_data, data, rules):
    reserved = mobile_candidates(data)
    tiers = {tier: [] for tier, _ in rules["weights"]}
    for char_id, _ in data["gachaCharData"]:
        rarity = character(char_id)["rarity"]
        if rarity in tiers and char_id not in reserved and _eligible(player_data, data, char_id):
            tiers[rarity].append(char_id)
    return tiers


def _normal_draw(tiers, rules, history):
    misses = history.get("misses", 0)
    bonus = max(0, misses + 1 - rules["pityAfter"]) * rules["pityStep"]
    weights = rules["weights"]
    if random.randrange(100) < weights["TIER_6"] + bonus:
        history["misses"] = 0
        tier = "TIER_6"
    else:
        history["misses"] = misses + 1
        others = [key for key, _ in weights if key != "TIER_6"]
        tier = random.choices(others, weights=[weights[key] for key in others])[0]
    return random.choice(tiers[tier])


def _appoint(troop, char_id, mobile):
    key = str(get_char_num_id(char_id))
    if key in troop["char"]:
        troop["char"][key]["isAssist"] = False
    else:
        troop["char"][key] = new_member(char_id)
    if mobile:
        troop["npc"] = [*troop["npc"].copy(), char_id]


def _save_pool(state, pool_id, new, count):
    gains = state["recruit"]["poolGain"]
    times = state["recruit"]["poolTimes"]
    previous = gains[pool_id].copy() if pool_id in gains else []
    gains[pool_id] = previous + new
    times[pool_id] = (times[pool_id] if pool_id in times else 0) + count


@router.post("/recruitNormal")
@player_data_decorator
async def activity_act1vhalfidle_recruitNormal(player_data, request: Request):
    payload, data, state = await session(player_data, request)
    pool_id, count = payload["poolId"], payload["count"]
    if pool_id not in data["gachaPoolData"] or not 1 <= count <= data["constData"]["gachaNumMax"]:
        raise refused("任命范围或次数无效")
    pool = data["gachaPoolData"][pool_id]
    kind = pool["poolType"]
    troop = state["troop"]
    if kind != "GACHA_NORMAL":
        if count != 1 or kind not in ("GACHA_PAC", "GACHA_NEWPLAYER"):
            raise refused("该任命方式不可用")
        remaining = [key for _, key in pool["charData"] if not _appointed(troop, key)]
        if not remaining:
            raise refused("已完成全部任命")
    spend(state, pool["itemId"], pool["consumeData"][0]["consume"] * count)
    random.bind_mode(player_data, payload["activityId"], pool_id)
    rules = const_json_loader[RULES]
    if kind == "GACHA_NORMAL":
        history = record(player_data, payload["activityId"])
        tiers = _normal_pool(player_data, data, rules)
        draws = [_normal_draw(tiers, rules, history) for _ in range(count)]
    elif kind == "GACHA_NEWPLAYER":
        draws = [random.choice(remaining)]
    else:
        draws = remaining

    new, old = [], []
    for char_id in draws:
        if _appointed(troop, char_id):
            old.append(char_id)
        else:
            _appoint(troop, char_id, kind != "GACHA_NORMAL")
            new.append(char_id)
    tickets = sum(rules["tickets"][character(char_id)["rarity"]] for char_id in old)
    if tickets:
        direct = next(row for _, row in data["gachaPoolData"] if row["poolType"] == "GACHA_DIRECT")
        grant(state, direct["itemId"], tickets)
    _save_pool(state, pool_id, new, count)
    return {"newChar": new, "oldChar": old, "ticketCount": tickets}


@router.post("/recruitDirect")
@player_data_decorator
async def activity_act1vhalfidle_recruitDirect(player_data, request: Request):
    payload, data, state = await session(player_data, request)
    pool_id, char_id = payload["poolId"], payload["charId"]
    if pool_id not in data["gachaPoolData"]:
        raise refused("任命范围无效")
    pool = data["gachaPoolData"][pool_id]
    if (pool["poolType"] != "GACHA_DIRECT" or char_id not in pool["charData"].copy()
            or not _eligible(player_data, data, char_id) or _appointed(state["troop"], char_id)):
        raise refused("无法特约任命该干员")
    times = state["recruit"]["poolTimes"]
    number = times[pool_id] + 1 if pool_id in times else 1
    cost = max((row for _, row in pool["consumeData"] if row["gachaTimes"] <= number), key=lambda r: r["gachaTimes"])
    spend(state, pool["itemId"], cost["consume"])
    _appoint(state["troop"], char_id, False)
    _save_pool(state, pool_id, [char_id], 1)
    return {"charId": char_id}
