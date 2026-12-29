"""HALFIDLE_VERIFY1 次生预案, event roster and production outposts."""

from fastapi import APIRouter, Depends, Request

from ....const.filepath import ACTIVITY_TABLE, CHARACTER_TABLE
from ....content.requests import checked_payload, refused, require_opening_missions
from ....mission.missions import refresh_opening_missions
from ....quest.stage import has_cleared_opening_stage
from ....side_story.events import current_side_story_battle_end, side_story_can_enter, side_story_rewards_open
from ....side_story.reopen import ACTIVITY_TYPES
from ....util.const_json_loader import const_json_loader
from ....util.faketime import faketime
from ....util.helper import get_char_num_id
from ....util.player_data import player_data_decorator
from ...common import saved_state


ACTIVITY_TYPE = "HALFIDLE_VERIFY1"
RULES = "data/halfidle_verify1.json"
ACTIVITY_IDS = tuple(key for key, kind in ACTIVITY_TYPES.items() if kind == ACTIVITY_TYPE)
router = APIRouter(prefix="/activity/act1vhalfidle", dependencies=[Depends(require_opening_missions)])


def config(activity_id):
    return const_json_loader[ACTIVITY_TABLE]["activity"][ACTIVITY_TYPE][activity_id]


def character(char_id):
    return const_json_loader[CHARACTER_TABLE][char_id]


def new_member(char_id, *, assist=False):
    info = character(char_id)
    skills = info["skills"]
    return {
        "instId": get_char_num_id(char_id), "charId": char_id, "level": 1, "skillLvl": int(bool(skills)),
        "evolvePhase": 0, "isAssist": assist, "defaultSkillId": skills[0]["skillId"] if skills else "",
        "defaultEquipId": "",
    }


def record(player_data, activity_id):
    return player_data.extra_save.save_obj.setdefault("opening_halfidle", {}).setdefault(activity_id, {})


def advance(player_data, activity_id, production, timestamp, *, changing=False):
    """Post whole deliveries on the activity clock, carrying fractional output across changes."""
    rates = production["rate"]
    if not rates:
        return
    end = current_side_story_battle_end(activity_id)
    if end is None:
        return
    start = const_json_loader[ACTIVITY_TABLE]["basicInfo"][activity_id]["startTime"]
    const = config(activity_id)["constData"]
    now = min(timestamp, end)
    tick = now - (now - start) % const["produceCd"]
    cursor = production["refreshTs"]
    until = now if changing else tick
    if until <= cursor:
        return
    full = production["harvestTs"] + const["efficiencyDurationMax"]
    delivered = max(0, min(tick, full) - cursor)
    partial = max(0, min(until, full) - max(tick, cursor))
    carry = record(player_data, activity_id).setdefault("carry", {})
    stock = production["product"]
    for item, hourly in rates:
        # One unit is 3,600 rate-seconds. A partial tick stays private until its delivery.
        accrued = carry.get(item, 0) + delivered * hourly
        if tick > cursor:
            amount, accrued = divmod(accrued, 3600)
            if amount:
                stock[item] = (stock[item] if item in stock else 0) + amount
        carry[item] = accrued + partial * hourly
    production["refreshTs"] = until


def mobile_candidates(data):
    return {
        key for _, pool in data["gachaPoolData"] if pool["poolType"] in ("GACHA_NEWPLAYER", "GACHA_PAC")
        for _, key in pool["charData"]
    }


def assisted(troop, char_id):
    return any(slot and slot["charId"] == char_id for _, slot in troop["assist"])


def _complete(player_data, state, data):
    """Give every stage a row and every starter of the tutorial a member; the client looks both up by id."""
    stages, troop = state["stage"], state["troop"]
    for stage_id, _ in data["stageProductionData"]:
        if stage_id not in stages:
            stages[stage_id] = {"rate": {}, "bossState": 0}
    for char_id in data["constData"]["predefinedCharIds"].copy():
        key = str(get_char_num_id(char_id))
        if key not in troop["char"]:
            troop["char"][key] = new_member(char_id)
        if key not in player_data["troop"]["chars"] and char_id not in troop["npc"].copy():
            troop["npc"] = [*troop["npc"].copy(), char_id]


def refresh(player_data, activity_id, timestamp):
    state = saved_state(player_data, ACTIVITY_TYPE, activity_id)
    if "troop" in state:
        _complete(player_data, state, config(activity_id))
        # Slot availability is the length of the list, including unused positions.
        if not state["troop"]["assist"]:
            state["troop"]["assist"] = [None] * config(activity_id)["constData"]["assistBaseNum"]
        advance(player_data, activity_id, state["production"], timestamp)
        return state
    data = config(activity_id)
    members = {}
    for _, char in player_data["troop"]["chars"]:
        char_id = char["charId"]
        if char_id in data["gachaCharData"] and (
            char_id == "char_002_amiya" or character(char_id)["rarity"] in ("TIER_1", "TIER_2", "TIER_3")
        ):
            member = new_member(char_id)
            members[str(member["instId"])] = member
    state["troop"] = {
        "char": members, "npc": [], "assist": [None] * data["constData"]["assistBaseNum"], "extraAssist": False,
        "trap": [plot_id for plot_id, plot in data["plotData"] if plot["initUnlock"]],
    }
    state["stage"] = {}
    _complete(player_data, state, data)
    state["settleInfo"] = None
    state["coin"] = 0
    state["globalBan"] = False
    state["inventory"] = {}
    state["tech"] = {"unlock": []}
    state["production"] = {"product": {}, "rate": {}, "refreshTs": timestamp, "harvestTs": timestamp}
    state["recruit"] = {"poolGain": {}, "poolTimes": {}}
    state["milestone"] = {"point": 0, "got": []}
    return state


async def session(player_data, request, *, tutorial=True, reward=False):
    payload = await checked_payload(request, "activityId")
    activity_id = payload["activityId"]
    now = int(faketime())
    if (activity_id not in ACTIVITY_IDS or not side_story_can_enter(player_data)
            or not side_story_rewards_open(now, activity_id)):
        raise refused("当前活动未开放")
    if not reward and now > current_side_story_battle_end(activity_id):
        raise refused("建设已结束")
    data = config(activity_id)
    if tutorial and not has_cleared_opening_stage(player_data, data["constData"]["tutorialStageId"]):
        raise refused("请先完成教学关卡")
    return payload, data, refresh(player_data, activity_id, now)


def spend(state, item_id, count):
    inventory = state["inventory"]
    if item_id not in inventory or inventory[item_id] < count:
        raise refused("资源不足")
    inventory[item_id] -= count


def grant(state, item_id, count):
    inventory = state["inventory"]
    inventory[item_id] = (inventory[item_id] if item_id in inventory else 0) + count


def credit(player_data, activity_id, state, item_id, count):
    grant(state, item_id, count)
    gains = record(player_data, activity_id).setdefault("gain", {})
    gains[item_id] = gains.get(item_id, 0) + count


@router.post("/refreshProduct")
@player_data_decorator
async def activity_act1vhalfidle_refreshProduct(player_data, request: Request):
    await session(player_data, request, tutorial=False, reward=True)
    return {}


@router.post("/harvest")
@player_data_decorator
async def activity_act1vhalfidle_harvest(player_data, request: Request):
    payload, data, state = await session(player_data, request, reward=True)
    production = state["production"]
    stock = production["product"]
    points, items = 0, []
    now = int(faketime())
    advance(player_data, payload["activityId"], production, now, changing=True)
    for item, count in stock.copy().items():
        if not count:
            continue
        if item == data["constData"]["milestoneId"]:
            points = count
            state["milestone"]["point"] += count
        else:
            credit(player_data, payload["activityId"], state, item, count)
            items.append({"itemId": item, "count": count})
        stock[item] = 0
    if points or items:
        production["harvestTs"] = max(now, production["refreshTs"])
        refresh_opening_missions(player_data)
    return {"milestoneAdd": points, "items": items}
