"""Outpost battle reports and the choice to replace a production line."""

from fastapi import Request

from ....content.requests import json_payload, refused
from ....quest.battle import battle_finish, battle_start
from ....quest.stage import BATTLE_ATTEMPT_KEY, COMPLETE, FAILED, battle_error
from ....side_story.events import side_story_battle_activity
from ....util.faketime import faketime
from ....util.player_data import player_data_decorator
from .rewards import fought
from .state import ACTIVITY_IDS, advance, assisted, character, config, credit, refresh, router, session


def _can_deploy(player_data, troop, key):
    if key not in troop["char"]:
        return False
    member = troop["char"][key]
    char_id = member["charId"]
    return assisted(troop, char_id) or char_id in troop["npc"].copy() or key in player_data["troop"]["chars"]


@router.post("/battleStart")
@player_data_decorator
async def activity_act1vhalfidle_battleStart(player_data, request: Request):
    payload, data, state = await session(player_data, request, tutorial=False)
    stage_id = payload["stageId"]
    if stage_id not in data["stageProductionData"] or state["settleInfo"]:
        return battle_error("Stage unavailable or previous production choice pending")
    # The tutorial supplies its own team and plots, independently of appointments.
    if stage_id != data["constData"]["tutorialStageId"]:
        troop = state["troop"]
        if any(slot and not _can_deploy(player_data, troop, str(slot["charInstId"])) for slot in payload["slots"]):
            return battle_error("Operator unavailable")
        unlocked = set(troop["trap"].copy())
        if any(plot not in unlocked for plot in payload["traps"]):
            return battle_error("Plot unavailable")
    return battle_start(player_data, payload)


def started(player_data, attempt, payload):
    attempt["idleMembers"] = [str(slot["charInstId"]) for slot in payload.get("slots") or [] if slot]


@router.post("/battleFinish")
@player_data_decorator
async def activity_act1vhalfidle_battleFinish(player_data, request: Request):
    payload = await json_payload(request)
    attempt = player_data.extra_save.save_obj.get(BATTLE_ATTEMPT_KEY)
    if not attempt or payload.get("activityId") not in ACTIVITY_IDS or side_story_battle_activity(attempt) != payload["activityId"]:
        return battle_error("No matching outpost battle")
    # The typed report is a sibling of the regular battle log, available only during this settlement.
    attempt["halfidleData"] = payload["halfidleData"]
    try:
        return battle_finish(player_data, payload)
    finally:
        attempt.pop("halfidleData", None)


def judge(player_data, attempt, summary):
    if "halfidleData" in attempt:
        return COMPLETE if attempt["halfidleData"]["bossState"] == 2 else FAILED


def _level_up(state, data, attempt, levels):
    changed = []
    chars = state["troop"]["char"]
    for key in attempt["idleMembers"]:
        if key not in chars or key not in levels:
            continue
        member = chars[key]
        rank = data["charMaxRankData"][character(member["charId"])["rarity"]]
        cap = rank["maxRankData"][f"PHASE_{member['evolvePhase']}"]["maxLevel"]
        level = min(levels[key], cap)
        if level > member["level"]:
            member["level"] = level
            changed.append(member["instId"])
    return changed


def _install(player_data, activity_id, state, stage, rate):
    production = state["production"]
    total = production["rate"]
    now = int(faketime())
    if any(hourly for _, hourly in total):
        advance(player_data, activity_id, production, now, changing=True)
    else:
        production["refreshTs"] = production["harvestTs"] = now
    for item, value in rate.items():
        old = stage["rate"][item] if item in stage["rate"] else 0
        total[item] = (total[item] if item in total else 0) + value - old
    stage["rate"] = rate


def settle(player_data, attempt, summary, response, first_complete):
    if "halfidleData" not in attempt:
        return
    activity_id = side_story_battle_activity(attempt)
    data = config(activity_id)
    state = refresh(player_data, activity_id, int(faketime()))
    stage_id = attempt["stageId"]
    report = attempt["halfidleData"]
    boss, progress = report["bossState"], report["battleProcess"]
    production = data["stageProductionData"][stage_id]["productionData"]
    point = data["constData"]["milestoneId"]
    amounts, rate = {}, {}
    for item, limits in production:
        count = min(report["resourceNumDict"].get(item, 0), limits["maxDropValue"])
        if count > 0:
            amounts[item] = count
            if item == point:
                state["milestone"]["point"] += count
            else:
                credit(player_data, activity_id, state, item, count)
        if limits["efficiencyMax"]:
            rate[item] = min(count, limits["efficiencyMax"])

    first = stage_id not in state["stage"]
    if first:
        state["stage"][stage_id] = {"rate": {}, "bossState": 0}
    stage = state["stage"][stage_id]
    stage["bossState"] = max(boss, stage["bossState"])
    if rate:
        if first:
            _install(player_data, activity_id, state, stage, rate)
        else:
            state["settleInfo"] = {"stageId": stage_id, "bossState": boss, "progress": progress, "rate": rate}

    fought(player_data, activity_id, attempt, summary, production, rate)
    response.update(
        charLvUp=_level_up(state, data, attempt, report["characterLevelDict"]),
        bossState=boss, progress=progress, milestoneAdd=amounts.get(point, 0),
        items=[{"itemId": key, "count": value} for key, value in amounts.items() if key != point],
    )


@router.post("/replaceRate")
@player_data_decorator
async def activity_act1vhalfidle_replaceRate(player_data, request: Request):
    payload, _, state = await session(player_data, request, tutorial=False, reward=True)
    pending = state["settleInfo"]
    if not pending or pending["stageId"] != payload["stageId"]:
        raise refused("没有待确认的产线")
    if payload["replace"] == 1:
        _install(player_data, payload["activityId"], state, state["stage"][pending["stageId"]], pending["rate"].copy())
    state["settleInfo"] = None
    return {}
