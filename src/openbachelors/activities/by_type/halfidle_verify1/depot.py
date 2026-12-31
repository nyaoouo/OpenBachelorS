"""Training and support in the outpost roster."""

from fastapi import Request

from ....content.requests import refused
from ....util.helper import get_char_num_id
from ....util.player_data import player_data_decorator
from .rewards import trained
from .state import assisted, character, grant, mobile_candidates, new_member, router, session, spend


def _owned(player_data, char_id):
    roster = player_data["troop"]["chars"]
    key = str(get_char_num_id(char_id))
    return roster[key] if key in roster else None


def _training(player_data, data, state, char_id):
    key = str(get_char_num_id(char_id))
    troop = state["troop"]
    owned = _owned(player_data, char_id)
    mobile = char_id in troop["npc"].copy()
    if key not in troop["char"] or not (owned or mobile or assisted(troop, char_id)):
        raise refused("干员尚未加入战备")
    member = troop["char"][key]
    const = data["constData"]
    if mobile:
        phase, skill = const["maxEvolvePhase"], const["npcMaxDiscountSkillLevel"]
    elif owned:
        phase = owned["evolvePhase"]
        skill = max(const["defaultMaxDiscountSkillLevel"], owned["mainSkillLvl"] + max(
            (s["specializeLevel"] for _, s in owned["skills"]), default=0,
        ))
    else:
        phase, skill = -1, 0
    return member, phase, skill


def _discount(data, amount):
    ratio = data["constData"]["discount"]
    return amount * ratio[0] // ratio[1]


async def _upgrade(player_data, request, skill):
    payload, data, state = await session(player_data, request)
    char_id, dest = payload["charId"], payload["destLvl"]
    member, discount_phase, discount_skill = _training(player_data, data, state, char_id)
    rarity = character(char_id)["rarity"]
    phase = f"PHASE_{member['evolvePhase']}"
    caps = data["charMaxRankData"][rarity]["maxRankData"][phase]
    field = "skillLvl" if skill else "level"
    old = member[field]
    if not old < dest <= caps["maxSkillRank" if skill else "maxLevel"]:
        raise refused("培训目标无效")
    if skill:
        rows = data["charSkillRankData"][rarity]["skillRankData"]
        costs = {row["skillLevel"]: row["cost"] for _, row in rows if old < row["skillLevel"] <= dest}
        reduced = sum(cost for level, cost in costs.items() if level <= discount_skill)
        # Rounded once, as the price on the button is.
        cost = sum(costs.values()) - reduced + _discount(data, reduced)
        item = data["constData"]["skillExpItemId"]
    else:
        rows = data["charRankData"][phase]["expData"]
        cost = sum(row["exp"] for _, row in rows if old <= row["level"] < dest)
        if member["evolvePhase"] <= discount_phase:
            cost = _discount(data, cost)
        item = data["constData"]["levelExpItemId"]
    spend(state, item, cost)
    member[field] = dest
    if skill:
        trained(player_data, payload["activityId"], member)
    return {"charId": char_id, "currentLvl": dest}


@router.post("/upgradeChar")
@player_data_decorator
async def activity_act1vhalfidle_upgradeChar(player_data, request: Request):
    return await _upgrade(player_data, request, False)


@router.post("/upgradeSkill")
@player_data_decorator
async def activity_act1vhalfidle_upgradeSkill(player_data, request: Request):
    return await _upgrade(player_data, request, True)


@router.post("/evolveChar")
@player_data_decorator
async def activity_act1vhalfidle_evolveChar(player_data, request: Request):
    payload, data, state = await session(player_data, request)
    char_id, dest = payload["charId"], payload["destEvolvePhase"]
    member, discount_phase, _ = _training(player_data, data, state, char_id)
    info = character(char_id)
    rarity = info["rarity"]
    caps = data["charMaxRankData"][rarity]["maxRankData"]
    if (dest != member["evolvePhase"] + 1 or f"PHASE_{dest}" not in caps
            or member["level"] != caps[f"PHASE_{dest - 1}"]["maxLevel"]):
        raise refused("晋升条件未满足")
    profession = data["charEvolveData"][rarity]["professionEvolveData"][info["profession"]]
    row = profession["evolveData"][f"PHASE_{dest}"]
    cost = row["itemCount"]
    spend(state, row["itemId"], _discount(data, cost) if dest <= discount_phase else cost)
    member["evolvePhase"], member["level"] = dest, 1
    grant(state, row["rebateItemId"], row["rebateItemCount"])
    trained(player_data, payload["activityId"], member)
    return {"charId": char_id, "currentEvolvePhase": dest,
            "item": {"itemId": row["rebateItemId"], "count": row["rebateItemCount"]}}


@router.post("/setAssistChar")
@player_data_decorator
async def activity_act1vhalfidle_setAssistChar(player_data, request: Request):
    payload, data, state = await session(player_data, request)
    troop = state["troop"]
    index = payload["index"]
    assist = troop["assist"].copy()
    if not 0 <= index < len(assist):
        raise refused("助战栏位未开放")
    friend = payload.get("assistFriend")
    replacement = friend.get("assistChar") if friend else None
    previous = assist[index]
    if previous == replacement:
        return {}
    members = troop["char"]
    if replacement:
        char_id = replacement["charId"]
        key = str(get_char_num_id(char_id))
        if (char_id in data["constData"]["forbiddenAssistCharIds"].copy()
                or char_id not in data["gachaCharData"] or char_id in mobile_candidates(data)
                or (key in members and _owned(player_data, char_id))
                or (key not in members and not troop["extraAssist"])
                or any(slot and slot["charId"] == char_id for i, slot in enumerate(assist) if i != index)):
            raise refused("无法选择该助战干员")
    if previous and (not replacement or replacement["charId"] != previous["charId"]):
        old_id = previous["charId"]
        old_key = str(get_char_num_id(old_id))
        if members[old_key]["isAssist"]:
            del members[old_key]
        elif not _owned(player_data, old_id) and old_id not in troop["npc"].copy():
            members[old_key] = new_member(old_id)
    # isAssist marks a borrowed-only member. Appointed members keep their identity while using support.
    if replacement and key not in members:
        members[key] = new_member(char_id, assist=True)
    assist[index] = replacement
    troop["assist"] = assist
    return {}
