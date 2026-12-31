"""TYPE_ACT29SIDE 崔林特尔梅之金·复刻, 循心觅迹 and the notice board."""

from collections import Counter
from functools import cache

from fastapi import APIRouter, Depends, Request

from ..char_build.equipment import battle_stats
from ..const.filepath import ACTIVITY_TABLE, STAGE_TABLE
from ..content.requests import json_payload, refused, require_opening_missions
from ..limit_reset import set_back
from ..mission.missions import grant_mission_reward, refresh_opening_missions
from ..push_message import message, push
from ..side_story.events import (
    current_side_story_battle_end, refresh_side_story_entry, side_story_battle_activity, side_story_local_rewards,
    sync_side_story_wallet,
)
from ..side_story.local_reopen import local_reopen_ids, local_reopen_record
from ..user.full_open import game_day
from ..user.guide import STAGE_STATES
from ..util import run_random as random
from ..util.const_json_loader import const_json_loader
from ..util.faketime import faketime
from ..util.player_data import player_data_decorator
from .base import MissionPlay, SideStoryPlay
from .common import condition_stats, count_medal, require_battle_window


ACTIVITY_TYPE = "TYPE_ACT29SIDE"
ACTIVITY_IDS = tuple(key for key in local_reopen_ids() if local_reopen_record(key).type == ACTIVITY_TYPE)
INVEST = "data/act29side_invest.json"
PROGRESS = "opening_act29side"
DAILY = "Act29SideInvestigateDailyNPC"
FORMS = "Act29SideSyncthesizeMelody"
router = APIRouter(dependencies=[Depends(require_opening_missions)])


def _config(activity_id):
    return const_json_loader[ACTIVITY_TABLE]["activity"][ACTIVITY_TYPE][activity_id]


def _progress(player_data, activity_id):
    return player_data.extra_save.save_obj.setdefault(PROGRESS, {}).setdefault(activity_id, {})


def _npc(key):
    return {"npc": key, "tryTimes": 0, "hasRecv": False}


def _daily(player_data, activity_id, config):
    stories = {}
    for key, row in config["investDataMap"]:
        if row["investType"] == "NORMAL":
            stories.setdefault(row["storyId"], []).append(key)
    random.bind_mode(player_data, activity_id, "invest")
    return [random.choice(group) for group in random.sample(list(stories.values()), 3)]


def refresh(player_data, activity_id, timestamp):
    state = sync_side_story_wallet(player_data, activity_id)
    config = _config(activity_id)
    rules = const_json_loader[INVEST]
    progress = _progress(player_data, activity_id)
    day = game_day(min(timestamp, current_side_story_battle_end(activity_id)))
    if "fragmentBag" not in state:
        state["favorList"] = side_story_local_rewards(activity_id)["favorOperators"].copy()
        state["accessToken"] = rules["initialTokens"]
        state["majorNPC"] = {"isOpen": False, "npc": _npc(config["majorInvestIdList"][0])}
        state["hidenNPC"] = {"needShow": False, "npc": _npc(config["rareInvestIdList"][0])}
        state["rareMelodyMade"] = False
        state["fragmentBag"] = {key: 0 for key, _ in config["fragDataMap"]}
        state["melodyBag"] = {}
        state["melodyNax"] = {}
        state["majorFinDic"] = {}
        visitors = rules["tutorial"].copy()
    elif day > progress["day"]:
        state["accessToken"] += day - progress["day"]
        visitors = _daily(player_data, activity_id, config)
    else:
        return
    progress["day"] = day
    state["dailyNPC"] = {"slot": {str(i): _npc(key) for i, key in enumerate(visitors)}}


def reset_day(player_data, activity_id, timestamp):
    set_back(player_data.extra_save.save_obj.get(PROGRESS, {}).get(activity_id, {}), "day", game_day(timestamp))


@cache
def _conditions(activity_id):
    return {
        row["param"][2]: (row["id"], row["param"].copy())
        for _, row in const_json_loader[ACTIVITY_TABLE]["missionData"]
        if row["missionGroup"] == activity_id and row["template"] == "CompleteStageCondition"
    }


def _condition(params, summary):
    kind, _, _, *keys, limit = params
    if kind == "8":
        return condition_stats(summary)[tuple(keys)] >= int(limit)
    if not isinstance(battle_stats(summary).get("extraBattleInfo"), dict):
        return False
    count = sum(value for (_, name), value in condition_stats(summary).items() if name == keys[0])
    return count <= int(limit) if kind == "11" else count >= int(limit)


def _fragments(player_data, activity_id, stage, response, first_complete, times):
    bag = player_data["activity"][ACTIVITY_TYPE][activity_id]["fragmentBag"]
    rules = const_json_loader[INVEST]

    def give(rows, channel, amount):
        for _, row in rows:
            key = row["id"]
            if key in bag and (channel != "firstRewards" or row["dropType"] == "COMPLETE"):
                bag[key] += amount
                response[channel].append({"type": row["type"], "id": key, "count": amount})

    if first_complete:
        drops = const_json_loader[STAGE_TABLE]["stages"][stage]["stageDropInfo"]
        if drops:
            give(drops["displayDetailRewards"] or (), "firstRewards", rules["firstFragments"])
    repeat = const_json_loader[ACTIVITY_TABLE]["stageRewardsData"][activity_id]["stageRewardsDict"]
    if stage in repeat:
        give(repeat[stage], "additionalRewards", rules["repeatFragments"] * times)


def _battle_counted(player_data, attempt, summary, response, first_complete):
    activity_id = side_story_battle_activity(attempt)
    if activity_id not in ACTIVITY_IDS or attempt["practice"] or attempt["completeState"] < STAGE_STATES["PASS"]:
        return
    stage, rank = attempt["stageId"], attempt["completeState"]
    if attempt.get("firstClear") and stage == _config(activity_id)["constData"]["unlockLevelId"]:
        push(response, message("act29sideUnlockSystem", {"actId": activity_id}))
    times = attempt.get("settledBattleTimes", 1)
    progress = _progress(player_data, activity_id)
    record = progress.setdefault("stages", {}).setdefault(stage, {"count": 0, "rank": 0})
    record["count"] += times
    record["rank"] = max(record["rank"], rank)
    if condition := _conditions(activity_id).get(stage):
        mission, params = condition
        if rank >= int(params[1]) and _condition(params, summary):
            progress[mission] = 1
    if rank == STAGE_STATES["COMPLETE"]:
        _fragments(player_data, activity_id, stage, response, first_complete, times)


def _mission_progress(player_data, rule, activity_id, stages):
    progress = _progress(player_data, activity_id)
    params = rule["param"]
    if rule["template"] == "CompleteStageAct":
        # The notice board resets even when a permanent map already has all stars.
        clears = progress.get("stages", {})
        if len(params) > 3:
            return 1, int(clears.get(params[1], {}).get("rank", 0) >= int(params[3]))
        return int(params[2]), sum(clears[key]["count"] for key in params[1].split("^") if key in clears)
    if rule["template"] == "CompleteStageCondition":
        return 1, progress.get(rule["id"], 0)
    if rule["template"] == "Act29SideCompleteDailyInvest":
        return int(params[1]), progress.get("daily", 0)


def _open(player_data, activity_id):
    now = require_battle_window(player_data, activity_id, ACTIVITY_IDS, "循心觅迹未开放")
    config = _config(activity_id)
    stages = player_data["dungeon"]["stages"]
    unlock = config["constData"]["unlockLevelId"]
    if unlock not in stages or stages[unlock]["state"] < STAGE_STATES["PASS"]:
        raise refused("循心觅迹尚未解锁")
    refresh_side_story_entry(player_data, now)
    return player_data["activity"][ACTIVITY_TYPE][activity_id], config


@router.post("/act29side/startMajorInvest")
@player_data_decorator
async def act29side_start_major_invest(player_data, request: Request):
    payload = await json_payload(request)
    state, _ = _open(player_data, payload["actId"])
    major = state["majorNPC"]
    if major["isOpen"] or major["npc"]["hasRecv"] or not state["accessToken"]:
        raise refused("无法开启密令查访")
    state["accessToken"] -= 1
    major["isOpen"] = True
    return {}


def _rare(config):
    return next(key for key, row in config["productDataMap"] if row["formId"] is None)


@router.post("/act29side/syncthesize")
@player_data_decorator
async def act29side_syncthesize(player_data, request: Request):
    payload = await json_payload(request)
    activity_id = payload["actId"]
    state, config = _open(player_data, activity_id)
    cost = Counter(payload["fragments"])
    bag = state["fragmentBag"]
    form = next((row for _, row in config["formDataMap"] if Counter(row["fragIdList"].copy()) == cost), None)
    if not form or any(bag[key] < amount for key, amount in cost.items()):
        raise refused("情绪节符不足")
    for key, amount in cost.items():
        bag[key] -= amount
    orche = payload.get("orcheId")
    product = form["productIdDict"][orche] if orche else form["withoutOrcheProductId"]
    progress = _progress(player_data, activity_id)
    progress["made"] = progress.get("made", 0) + 1
    if not state["rareMelodyMade"] and progress["made"] == const_json_loader[INVEST]["rareAt"]:
        product = _rare(config)
        state["rareMelodyMade"] = True
    melodies, forms = state["melodyBag"], state["melodyNax"]
    melodies[product] = melodies[product] + 1 if product in melodies else 1
    # The client opens the chapters by melodyNax = {formId: 1}, a flag and not a count.
    if formula := config["productDataMap"][product]["formId"]:
        forms[formula] = 1
    count_medal(player_data, activity_id, FORMS, len(forms.copy()), int(faketime()))
    return {"melodyId": product}


def _visitor(state, npc):
    for _, row in state["dailyNPC"]["slot"]:
        if row["npc"] == npc:
            return row
    for kind, active in (("majorNPC", "isOpen"), ("hidenNPC", "needShow")):
        group = state[kind]
        if group[active] and group["npc"]["npc"] == npc:
            return group["npc"]
    raise refused("查访对象已变更")


@router.post("/act29side/commitMelody")
@player_data_decorator
async def act29side_commit_melody(player_data, request: Request):
    payload = await json_payload(request)
    activity_id, npc, product = payload["actId"], payload["npc"], payload["melodyId"]
    state, config = _open(player_data, activity_id)
    visitor = _visitor(state, npc)
    bag = state["melodyBag"]
    if visitor["hasRecv"] or product not in bag or not bag[product]:
        raise refused("查访已完成或乐谱不足")
    rules = const_json_loader[INVEST]
    row = config["investDataMap"][npc]
    kind = row["investType"]
    rare = _rare(config)
    if kind == "NORMAL":
        group, orche = rules["daily"][npc].copy()
        answer = {"groupId": group, "orcheId": orche}
        entry = config["productDataMap"][product]
        correct = entry["groupId"] == group and entry["orcheId"] == orche
    else:
        answer = rules["major"][npc] if kind == "MAJOR" else rare
        correct = product == answer
    hidden = state["hidenNPC"]
    reveal = product == rare and kind != "RARE" and not hidden["needShow"]
    visitor["tryTimes"] += 1
    tries = visitor["tryTimes"]
    result = {"isCorrect": correct, "items": [], "lastMajorNPC": None, "tryTimes": tries, "openRare": reveal}
    # The client cannot read a null dailyAnswer.
    if tries >= config["constData"]["wrongTipsTriggerTime"] and not correct:
        result["dailyAnswer" if kind == "NORMAL" else "answer"] = answer
    if reveal:
        hidden["needShow"] = True
    if not correct:
        return result
    visitor["hasRecv"] = True
    bag[product] -= 1
    if row["reward"]:
        grant_mission_reward(player_data, row["reward"], result["items"])
    if kind == "NORMAL":
        if all(other["hasRecv"] for _, other in state["dailyNPC"]["slot"]):
            state["accessToken"] += 1
            push(result, message("act29sideUnlockToken", {"actId": activity_id}))
        progress = _progress(player_data, activity_id)
        progress["daily"] = progress.get("daily", 0) + 1
        count_medal(player_data, activity_id, DAILY, progress["daily"], int(faketime()))
        refresh_opening_missions(player_data)
    elif kind == "MAJOR":
        result["lastMajorNPC"] = npc
        state["majorFinDic"][npc] = 1
        # the medals of an operator gained here
        refresh_opening_missions(player_data)
        sequence = config["majorInvestIdList"].copy()
        index = sequence.index(npc) + 1
        if index < len(sequence):
            state["majorNPC"] = {"isOpen": False, "npc": _npc(sequence[index])}
    return result


ENTRY = SideStoryPlay(
    id=ACTIVITY_TYPE, keys=ACTIVITY_IDS, router=router, refresh=refresh, coin_field="actCoin",
    battle_counted=_battle_counted, missions=MissionPlay(progress=_mission_progress, counts_stage_clears=True),
    medal_templates=frozenset({DAILY, FORMS}), limits_reset=reset_day,
)
