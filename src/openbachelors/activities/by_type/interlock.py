"""荷谟伊智境. A garrison reserves operators only for this competition's posts and final."""

from fastapi import APIRouter, Depends, Request

from ...const.filepath import ACTIVITY_TABLE, MEDAL_TABLE, STAGE_TABLE
from ...char_build.equipment import battle_stats
from ...content.requests import json_payload, refused, require_opening_missions
from ...medals.activity import award_opening_side_story_medal
from ...mission.missions import grant_mission_reward
from ...quest.battle import battle_finish, battle_start
from ...quest.stage import (
    BATTLE_ATTEMPT_KEY, COMPLETE, FAILED, PASSED, abandoned_battle_refund, add_battle_exp, battle_error,
    refresh_player_opening_ap, reserved_ap, start_response,
)
from ...side_story.events import (
    current_side_story_battle_end, side_story_battle_activity, side_story_can_enter, side_story_rewards_open,
)
from ...side_story.reopen import ACTIVITY_TYPES
from ...util.battle_replay_manager import expire_battle_replay
from ...util.const_json_loader import const_json_loader
from ...util.faketime import faketime
from ...util.player_data import player_data_decorator
from ..base import MissionPlay, SideStoryPlay
from ..common import saved_state


ACTIVITY_TYPE = "INTERLOCK"
ACTIVITY_IDS = tuple(key for key, kind in ACTIVITY_TYPES.items() if kind == ACTIVITY_TYPE)
REWARDS = "data/interlock_rewards.json"
RECORDS = "opening_interlock"
KILL_MEDAL = "PassStageKilled"
# 龙门币 for a medal above the last milestone, from the text of the milestone page
SURPLUS_GOLD = 100
router = APIRouter(dependencies=[Depends(require_opening_missions)])


def _config(activity_id):
    return const_json_loader[ACTIVITY_TABLE]["activity"][ACTIVITY_TYPE][activity_id]


def _record(player_data, activity_id):
    return player_data.extra_save.save_obj.setdefault(RECORDS, {}).setdefault(activity_id, {})


def refresh(player_data, activity_id, timestamp):
    state = saved_state(player_data, ACTIVITY_TYPE, activity_id)
    if "milestoneCoin" not in state:
        state["milestoneCoin"] = 0
        state["milestoneGot"] = []
        state["specialDefendStageId"] = ""
        state["defend"] = {}
        state["squad"] = {}
    # The squad page has no slots for a stage without an entry.
    for stage_id, row in _stages(activity_id):
        if row["stageType"] in ("INTERLOCK", "FINAL") and stage_id not in state["squad"]:
            state["squad"][stage_id] = []
    return state


def _add_medals(player_data, activity_id, count):
    """Add 赛事奖章; those above the last milestone are paid out at once, not at the end of the event."""
    state = saved_state(player_data, ACTIVITY_TYPE, activity_id)
    most = max(row["tokenNum"] for _, row in _config(activity_id)["mileStoneItemList"])
    before = max(state["milestoneCoin"], most)
    state["milestoneCoin"] += count
    if state["milestoneCoin"] > before:
        player_data["status"]["gold"] += (state["milestoneCoin"] - before) * SURPLUS_GOLD


def _open(player_data, payload, *, battle=True):
    activity_id = payload["activityId"]
    now = int(faketime())
    if (
        activity_id not in ACTIVITY_IDS or not side_story_can_enter(player_data)
        or not side_story_rewards_open(now, activity_id)
    ):
        raise refused("当前活动未开放")
    if battle:
        end = current_side_story_battle_end(activity_id)
        if end is None or now > end:
            raise refused("联锁竞赛已结束")
    return activity_id, refresh(player_data, activity_id, now)


def _stages(activity_id):
    return _config(activity_id)["stageAdditionInfoMap"]


def _locked(state, stage_id):
    # Instance IDs cover all forms of one operator. The loaned representative has a separate reservation.
    return {
        member["charInstId"] for key, members in state["defend"] if key != stage_id for _, member in members
    }


def _available(player_data, state, stage_id, slots):
    owned = player_data["troop"]["chars"]
    locked = _locked(state, stage_id)
    return all(
        str(slot["charInstId"]) in owned and slot["charInstId"] not in locked
        for slot in slots if slot
    )


@router.post("/activity/interlock/setSquad")
@player_data_decorator
async def activity_interlock_setSquad(player_data, request: Request):
    payload = await json_payload(request)
    activity_id, state = _open(player_data, payload)
    stage_id, slots = payload["stageId"], payload["squad"]
    if stage_id not in _stages(activity_id) or stage_id not in player_data["dungeon"]["stages"]:
        raise refused("关卡未解锁")
    if not _available(player_data, state, stage_id, slots):
        raise refused("该干员正在驻守其他据点或不在队伍中")
    state["squad"][stage_id] = slots
    return {}


def _trim_squads(state):
    for key, slots in state["squad"]:
        locked = _locked(state, key)
        if any(slot and slot["charInstId"] in locked for _, slot in slots):
            state["squad"][key] = [
                None if slot and slot["charInstId"] in locked else slot for slot in slots.copy()
            ]


@router.post("/activity/interlock/setDefend")
@player_data_decorator
async def activity_interlock_setDefend(player_data, request: Request):
    payload = await json_payload(request)
    activity_id, state = _open(player_data, payload)
    stage_id = payload["stageId"]
    rows = _stages(activity_id)
    if stage_id not in rows or rows[stage_id]["stageType"] != "INTERLOCK":
        raise refused("该关卡不能驻守")
    occupied = stage_id in state["defend"]
    if payload["isDefend"]:
        offer = _record(player_data, activity_id).get("offer")
        if not offer or offer["stageId"] != stage_id:
            raise refused("请先通关该据点")
        if not _available(player_data, state, stage_id, offer["squad"]):
            raise refused("驻守队伍已变更")
        if offer["special"] and state["specialDefendStageId"] not in ("", stage_id):
            raise refused("甄选代表正在驻守其他据点")
        defenders = [
            {"charInstId": slot["charInstId"], "currentTmpl": slot.get("currentTmpl")}
            for slot in offer["squad"] if slot
        ]
        state["defend"][stage_id] = defenders
        if offer["special"]:
            state["specialDefendStageId"] = stage_id
        elif state["specialDefendStageId"] == stage_id:
            state["specialDefendStageId"] = ""
        _trim_squads(state)
    elif occupied:
        del state["defend"][stage_id]
        if state["specialDefendStageId"] == stage_id:
            state["specialDefendStageId"] = ""
    else:
        return {}
    _record(player_data, activity_id).pop("offer", None)
    for final_id, _ in _config(activity_id)["finalStageProgressMap"]:
        expire_battle_replay(player_data, final_id)
    return {}


def _progress(activity_id, stage_id, count):
    return next(
        row for _, row in _config(activity_id)["finalStageProgressMap"][stage_id]
        if row["killCnt"] == count
    )


def _start(player_data, payload, final):
    activity_id, stage_id = payload["activityId"], payload["stageId"]
    now = int(faketime())
    end = current_side_story_battle_end(activity_id) if activity_id in ACTIVITY_IDS else None
    if end is None or now > end or not side_story_can_enter(player_data) or not side_story_rewards_open(now, activity_id):
        return battle_error("Interlock is unavailable")
    rows = _stages(activity_id)
    if stage_id not in rows or rows[stage_id]["stageType"] != ("FINAL" if final else "INTERLOCK"):
        return battle_error("Invalid interlock stage")
    state = refresh(player_data, activity_id, now)
    slots = state["squad"][stage_id].copy() if stage_id in state["squad"] else []
    special = payload["useSpecial"]
    if not any(slots) or not _available(player_data, state, stage_id, slots):
        return battle_error("Squad is unavailable")
    if special and state["specialDefendStageId"] not in ("", stage_id):
        return battle_error("Representative is already defending")
    stages = player_data["dungeon"]["stages"]
    if payload.get("isReplay") and (stage_id not in stages or not stages[stage_id]["hasBattleReplay"]):
        return battle_error("Replay is unavailable")

    extra = player_data.extra_save.save_obj
    previous = extra.get(BATTLE_ATTEMPT_KEY)
    posts = sorted((key for key, _ in state["defend"]), key=lambda key: rows[key]["lockSortIndex"]) if final else []
    additional = 0
    if posts and not payload.get("usePracticeTicket"):
        additional = _progress(activity_id, stage_id, len(posts))["apCost"]
        required = const_json_loader[STAGE_TABLE]["stages"][stage_id]["apCost"] + additional
        available = refresh_player_opening_ap(player_data, now)["ap"]
        if previous and "completeState" not in previous:
            if (previous["stageId"] == stage_id and not previous["practice"]
                    and previous["startTs"] == payload.get("startTs")):
                return start_response(previous)
            available += abandoned_battle_refund(previous)
        if available < required:
            return battle_error("Not enough sanity")
    response = battle_start(player_data, {**payload, "squad": {"slots": slots}})
    attempt = extra.get(BATTLE_ATTEMPT_KEY)
    if response["result"] or attempt is previous:
        return response
    if additional:
        status = player_data["status"]
        if status["ap"] >= status["maxAp"] > status["ap"] - additional:
            status["lastApAddTime"] = now
        status["ap"] -= additional
        attempt["apCost"] += additional
        response["apFailReturn"] = reserved_ap(attempt)
    _record(player_data, activity_id).pop("offer", None)
    attempt["interlock"] = {"stageId": stage_id, "squad": slots, "special": special, "posts": posts}
    return response


def _finish(player_data, payload, final):
    attempt = player_data.extra_save.save_obj.get(BATTLE_ATTEMPT_KEY)
    activity_id = payload["activityId"]
    if (
        not attempt or "interlock" not in attempt or activity_id != attempt.get("sideStoryActivityId")
        or (_stages(activity_id)[attempt["stageId"]]["stageType"] == "FINAL") != final
    ):
        return battle_error("Battle is no longer active")
    response = battle_finish(player_data, payload)
    if response.get("apFailReturn"):
        # The client adds a refund by itself only after an ordinary battle.
        for key in ("ap", "lastApAddTime"):
            player_data["status"][key] = player_data["status"][key]
    return response


@router.post("/activity/interlock/battleStart")
@player_data_decorator
async def activity_interlock_battleStart(player_data, request: Request):
    return _start(player_data, await json_payload(request), False)


@router.post("/activity/interlock/battleFinish")
@player_data_decorator
async def activity_interlock_battleFinish(player_data, request: Request):
    return _finish(player_data, await json_payload(request), False)


@router.post("/activity/interlock/finalBattleStart")
@player_data_decorator
async def activity_interlock_finalBattleStart(player_data, request: Request):
    return _start(player_data, await json_payload(request), True)


@router.post("/activity/interlock/finalBattleFinish")
@player_data_decorator
async def activity_interlock_finalBattleFinish(player_data, request: Request):
    return _finish(player_data, await json_payload(request), True)


def _defeated(activity_id, posts, summary):
    """The keys of the posts whose special enemy was defeated; a battle reports no end for one that got away."""
    counters = battle_stats(summary).get("extraBattleInfo") or {}
    keys = (_stages(activity_id)[post]["lockStageKey"] for post in posts)
    return [key for key in keys if counters.get(f"HIDDEN_WAVE_END,{key}")]


def _judge(player_data, attempt, summary):
    if not attempt or "interlock" not in attempt or "completeState" in attempt or attempt["practice"]:
        return
    if summary.get("battleId") != attempt["battleId"]:
        return
    info = attempt["interlock"]
    if not info["posts"] or summary.get("completeState") == FAILED:
        return
    activity_id = attempt["sideStoryActivityId"]
    info["defeated"] = _defeated(activity_id, info["posts"], summary)
    # The table 返还规则 of the client: every post whose special enemy was not defeated.
    info["refund"] = _progress(activity_id, attempt["stageId"], len(info["posts"]) - len(info["defeated"]))["apCost"]


def _paid(player_data, attempt, stage, battle_times):
    info = attempt.get("interlock")
    if not info or not info["posts"]:
        return
    status = player_data["status"]
    if info["refund"]:
        status["ap"] += info["refund"]
        if status["ap"] >= status["maxAp"]:
            status["lastApAddTime"] = int(faketime())
    bonus = _progress(attempt["sideStoryActivityId"], attempt["stageId"], len(info["defeated"]))
    attempt["netAp"] = stage["apCost"] + bonus["favor"]


def _mission_progress(player_data, rule, activity_id, stages):
    if rule["template"] == "CompleteInterlockStage":
        completed = _record(player_data, activity_id).get("missions", [])
        return 1, int(rule["id"] in completed)


def _token(activity_id):
    return const_json_loader[ACTIVITY_TABLE]["activityItems"][activity_id][0]


def _mission_item(activity_id, reward):
    return reward["id"] == _token(activity_id) and reward["count"] > 0


def _grant_item(player_data, activity_id, reward):
    _add_medals(player_data, activity_id, reward["count"])


def _final_result(player_data, activity_id, attempt, response):
    stage_id = attempt["stageId"]
    info = attempt["interlock"]
    defeated = info.get("defeated", [])
    count = len(defeated)
    rows = _stages(activity_id)
    response["stageKeyDropList"] = [
        {"stageKey": row["lockStageKey"], "count": int(row["lockStageKey"] in defeated) if key in info["posts"] else -1}
        for key, row in rows if row["stageType"] == "INTERLOCK"
    ]
    completed = _record(player_data, activity_id).setdefault("missions", [])
    for _, rule in const_json_loader[ACTIVITY_TABLE]["missionData"]:
        if rule["missionGroup"] != activity_id or rule["template"] != "CompleteInterlockStage":
            continue
        if rule["id"] not in completed and set(rule["param"][2].split("^")).issubset(info["posts"]):
            completed.append(rule["id"])

    if count:
        bonus = _progress(activity_id, stage_id, count)
        status = player_data["status"]
        now = int(faketime())
        add_battle_exp(status, int(bonus["exp"] * response["expScale"]), now)
        gold = int(bonus["gold"] * response["goldScale"])
        status["gold"] += gold
        response["rewards"].append({"type": "GOLD", "id": "4001", "count": gold})
        own = const_json_loader[ACTIVITY_TABLE]["basicInfo"][activity_id]["ungroupedMedalIds"].copy()
        for _, rule in const_json_loader[MEDAL_TABLE]["medalList"]:
            if rule["medalId"] not in own or rule["template"] != KILL_MEDAL:
                continue
            stars, stage, _, target = rule["unlockParam"].copy()
            if stage_id == stage and attempt["completeState"] >= int(stars) and count >= int(target):
                award_opening_side_story_medal(player_data, rule, now, activity_id=activity_id, attempt=attempt)
    return count


def _counted(player_data, attempt, summary, response, first_complete):
    activity_id = side_story_battle_activity(attempt)
    if activity_id not in ACTIVITY_IDS or "sideStoryBattleEnd" not in attempt:
        return
    stage_id = attempt["stageId"]
    kind = _stages(activity_id)[stage_id]["stageType"]
    if kind == "FINAL":
        response.update(basicDrop=0, stageKeyDropList=[])
    if attempt["practice"] or attempt["completeState"] < PASSED:
        return
    refresh(player_data, activity_id, int(faketime()))
    reward = const_json_loader[REWARDS][activity_id][kind]
    total = reward["complete" if attempt["completeState"] == COMPLETE else "pass"] * attempt["settledBattleTimes"]
    if kind == "INTERLOCK" and "interlock" in attempt:
        _record(player_data, activity_id)["offer"] = attempt["interlock"]
    elif kind == "FINAL" and "interlock" in attempt:
        response["basicDrop"] = total
        total += reward["perKill"] * _final_result(player_data, activity_id, attempt, response)
    item = {"type": "ACTIVITY_ITEM", "id": _token(activity_id)}
    if total:
        response["rewards"].append({**item, "count": total})
    if first_complete and attempt["completeState"] == COMPLETE:
        response["firstRewards"].append({**item, "count": reward["first"]})
        total += reward["first"]
    _add_medals(player_data, activity_id, total)


def _claim(player_data, payload, *, batch=False):
    activity_id, state = _open(player_data, payload, battle=False)
    got = state["milestoneGot"].copy()
    items = []
    for _, row in _config(activity_id)["mileStoneItemList"]:
        key = row["mileStoneId"]
        if key in got or state["milestoneCoin"] < row["tokenNum"] or (not batch and payload["mid"] != key):
            continue
        grant_mission_reward(player_data, row["item"], items)
        got.append(key)
    state["milestoneGot"] = got
    return {"items": items}


@router.post("/activity/interlock/milestone")
@player_data_decorator
async def activity_interlock_milestone(player_data, request: Request):
    return _claim(player_data, await json_payload(request))


@router.post("/activity/interlock/milestoneBatch")
@player_data_decorator
async def activity_interlock_milestoneBatch(player_data, request: Request):
    return _claim(player_data, await json_payload(request), batch=True)


ENTRY = SideStoryPlay(
    id=ACTIVITY_TYPE, keys=ACTIVITY_IDS, refresh=refresh, router=router, coin_field=None,
    missions=MissionPlay(progress=_mission_progress, item_allowed=_mission_item, grant_item=_grant_item),
    medal_templates=frozenset({KILL_MEDAL}), battle_judged=_judge, battle_paid=_paid, battle_counted=_counted,
)
