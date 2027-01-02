"""TYPE_ACT12SIDE 多索雷斯假日, charms, 陈的调查手册 and 荣誉陈列区."""

from collections import Counter
from functools import cache

from fastapi import APIRouter, Depends, Request

from ..char_build.equipment import battle_stats
from ..const.filepath import ACTIVITY_TABLE, RES_EXCEL_DIRPATH, STAGE_TABLE
from ..content.requests import json_payload, refused, require_opening_missions
from ..mission.missions import claim_opening_side_story_missions
from ..push_message import message, push
from ..side_story.events import (
    failed_events, grant_side_story_token, live_side_stories, refresh_side_story_entry, side_story_can_enter,
    side_story_local_rewards, side_story_rewards_open, side_story_stage_activity, side_story_token_id,
    sync_side_story_wallet,
)
from ..side_story.local_reopen import local_reopen_ids, local_reopen_record
from ..user.guide import STAGE_STATES
from ..util import run_random as random
from ..util.const_json_loader import const_json_loader
from ..util.faketime import faketime
from ..util.player_data import player_data_decorator
from .base import MilestonePlay, MissionPlay, SideStoryPlay
from .common import condition_stats, stage_locks, unlock_with_item, update_medal_counter


ACTIVITY_TYPE = "TYPE_ACT12SIDE"
ACTIVITY_IDS = tuple(key for key in local_reopen_ids() if local_reopen_record(key).type == ACTIVITY_TYPE)
CHARMS = RES_EXCEL_DIRPATH + "charm_table.json"
DROPS = "data/act12side_charms.json"
PROGRESS = "opening_act12side"
RARITIES = ("NONE", "LOW", "MEDIUM", "HIGH")
PHOTOS = "ActivityMilestoneReward"
COLLECTION = "CharmUnlock"
GIFTS = "ActivityCharmRecycleReward"
MEDALS = frozenset({PHOTOS, COLLECTION, GIFTS})
router = APIRouter()


def _config(key):
    return const_json_loader[ACTIVITY_TABLE]["activity"][ACTIVITY_TYPE][key]


def _state(player_data, key):
    return player_data["activity"][ACTIVITY_TYPE][key]


def _progress(player_data, key):
    return player_data.extra_save.save_obj[PROGRESS][key]


@cache
def _charms():
    return {row["id"]: row for _, row in const_json_loader[CHARMS]["charmList"]}


def _active(player_data):
    now = int(faketime())
    key = next((key for key in live_side_stories(now) if key in ACTIVITY_IDS and key not in failed_events(player_data)), None)
    if key and side_story_rewards_open(now, key) and side_story_can_enter(player_data):
        return key


def _project(player_data, response, deleted):
    # The permanent collection stays in the save even during a reopening.
    if deleted is not None and not getattr(player_data, "charm_changed", False):
        return
    if PROGRESS in player_data.extra_save.save_obj and (key := _active(player_data)):
        response["charm"] = _progress(player_data, key)["charm"]


def refresh(player_data, key, timestamp):
    state = sync_side_story_wallet(player_data, key)
    if "milestone" not in state:
        state["favorList"] = side_story_local_rewards(key)["favorOperators"].copy()
        state["campaignCnt"] = 0
        state["milestone"] = {"point": 0, "got": []}
        visitor = _config(key)["constData"]["autoGetCharmId"]
        # The client reads the charms whose first copy is still to be paid.
        state["charm"] = {"firstGotReward": [visitor], "recycleStack": 0}
        player_data.extra_save.save_obj.setdefault(PROGRESS, {})[key] = {
            "charm": {"charms": {visitor: 1}, "squad": []}, "missions": {},
        }
    if _progress(player_data, key).get("pending"):
        _claim(player_data, key)


@router.post("/charm/setSquad")
@player_data_decorator
async def charm_setSquad(player_data, request: Request):
    squad = (await request.json())["squad"]
    if player_data.is_opening and (key := _active(player_data)):
        refresh_side_story_entry(player_data, int(faketime()))
        _progress(player_data, key)["charm"]["squad"] = squad
        player_data.charm_changed = True
    else:
        player_data["charm"]["squad"] = squad
    return {}


def _open(player_data, payload):
    key = _active(player_data)
    if not key or key != payload["activityId"]:
        raise refused("多索雷斯防卫精品未开放")
    refresh_side_story_entry(player_data, int(faketime()))
    return key, _state(player_data, key)["charm"], _progress(player_data, key)["charm"]["charms"]


def _medals(player_data, key):
    from ..medals.activity import medal_activity_basic
    from ..medals.activity_battle import battle_medal_rules

    now = int(faketime())
    activity = medal_activity_basic(key)
    progress = _progress(player_data, key)
    for rule in battle_medal_rules(activity, MEDALS):
        params = rule["unlockParam"].copy()
        target = int(params[-1])
        if rule["template"] == PHOTOS:
            count = len(set(params[1].split(";")).intersection(_state(player_data, key)["milestone"]["got"].copy()))
        elif rule["template"] == COLLECTION:
            count = len(set(params[0].split(";")).intersection(progress["charm"]["charms"]))
        else:
            count = progress.get("gifts", 0)
        update_medal_counter(player_data, activity, rule, count, target, now)


def _pay(player_data, key, sold):
    coins = sum(_charms()[item]["price"] * count for item, count in sold.items())
    token = side_story_token_id(key)
    if coins:
        grant_side_story_token(player_data, token, coins, key)
    return {"settles": sold, "coinGot": [{"type": "ACTIVITY_ITEM", "id": token, "count": coins}] if coins else []}


@router.post("/activity/tryGetCharmFirstReward", dependencies=[Depends(require_opening_missions)])
@player_data_decorator
async def activity_try_get_charm_first_reward(player_data, request: Request):
    key, state, _ = _open(player_data, await json_payload(request))
    new = {item: 1 for item in state["firstGotReward"].copy()}
    if new:
        state["firstGotReward"] = []
    return _pay(player_data, key, new)


def _give(player_data, key, item, count, response, group="items"):
    bag = _progress(player_data, key)["charm"]["charms"]
    if item not in bag:
        waiting = _state(player_data, key)["charm"]
        waiting["firstGotReward"] = [*waiting["firstGotReward"].copy(), item]
        push(response, message("newCharmGet", {"charmId": item}))
    bag[item] = bag.get(item, 0) + count
    response[group].append({"id": item, "type": "CHARM", "count": count})
    player_data.charm_changed = True


@router.post("/activity/recycleCharms", dependencies=[Depends(require_opening_missions)])
@player_data_decorator
async def activity_recycle_charms(player_data, request: Request):
    key, state, bag = _open(player_data, await json_payload(request))
    sold = {item: count - 1 for item, count in bag.items() if count > 1}
    result = _pay(player_data, key, sold)
    result["items"] = []
    if not sold:
        return result
    for item in sold:
        bag[item] = 1
    player_data.charm_changed = True
    amount = state["recycleStack"] + result["coinGot"][0]["count"]
    gifts, state["recycleStack"] = divmod(amount, _config(key)["constData"]["recycleRewardThreshold"])
    if gifts:
        progress = _progress(player_data, key)
        progress["gifts"] = progress.get("gifts", 0) + gifts
        candidates = [item for item, row in _charms().items() if row["obtainInRandom"]]
        random.bind_mode(player_data, key, "recycle")
        for _ in range(gifts):
            pool = [item for item in candidates if item not in bag] or candidates
            _give(player_data, key, random.choice(pool), 1, result)
        _medals(player_data, key)
    return result


def _milestones(key):
    return {
        row["mileStoneId"]: (row["tokenNum"], [row["item"].copy()]) for _, row in _config(key)["mileStoneInfoList"]
    }


def _grant_milestone(player_data, key, reward, response):
    if reward["type"] != "CHARM":
        return False
    _give(player_data, key, reward["id"], reward["count"], response)
    return True


def _claimed(player_data, key, timestamp):
    _medals(player_data, key)


def _stage_unlockable(player_data, stage_id):
    if stage_id in stage_locks() and side_story_stage_activity(stage_id) in ACTIVITY_IDS:
        return False


def _unlock_stage_fog(player_data, key, stage_id):
    if key != _active(player_data):
        return "特别调查未开放"
    return unlock_with_item(player_data, stage_id, "特别调查未开放", "请先领取对应照片")


def _battle_started(player_data, attempt, request_json):
    # The four S missions use the current plan at entry, including on auto-deploy.
    key = attempt["sideStoryActivityId"]
    attempt["charms"] = _progress(player_data, key)["charm"]["squad"].copy()


def _drops(player_data, key, stage, first_complete, times, response):
    drops = const_json_loader[STAGE_TABLE]["stages"][stage]["stageDropInfo"]
    if not drops:
        return
    rules = const_json_loader[DROPS]
    for _, row in drops["displayDetailRewards"] or ():
        if row["type"] != "CHARM":
            continue
        if row["dropType"] == "COMPLETE" and first_complete:
            quantity = rules["campaign"] if stage == _config(key)["constData"]["fogStageId"] else rules["first"]
            _give(player_data, key, row["id"], quantity, response, "firstRewards")
        if row["dropType"] == "NORMAL":
            _give(player_data, key, row["id"], times, response, "rewards")
    pools = const_json_loader[ACTIVITY_TABLE]["stageRewardsData"][key]["stageRewardsDict"]
    if stage in pools:
        random.bind_mode(player_data, key, "charm")
        pool = [row["id"] for _, row in pools[stage]]
        for item, count in Counter(random.choice(pool) for _ in range(times)).items():
            _give(player_data, key, item, count, response, "additionalRewards")
    if getattr(player_data, "charm_changed", False) and key == _active(player_data):
        _medals(player_data, key)


@cache
def _rules(key):
    by_stage = {}
    for _, row in const_json_loader[ACTIVITY_TABLE]["missionData"]:
        if row["missionGroup"] == key:
            params = row["param"].copy()
            index = 2 if row["template"] in ("CompleteStageCondition", "CompleteStageWithCharm") else 1
            stage = params[index]
            by_stage.setdefault(stage, []).append((row["id"], row["template"], params))
    return by_stage


def _target(template, params):
    if template == "StageWithEnemyKill":
        return int(params[2])
    if template == "StageWithCondition":
        return int(params[3])
    return 1


def _qualifies(template, params, attempt, summary, counts):
    rank = attempt["completeState"]
    if template == "CompleteStageAct":
        return rank >= int(params[3])
    if rank < int(params[1]):
        return False
    if template == "CompleteStageWithCharm":
        allowed = {RARITIES[int(index)] for index in params[3].split("^")}
        return sum(_charms()[item]["rarity"] in allowed for item in attempt.get("charms", ()) if item) >= int(params[4])
    kind, _, _, *keys, limit = params
    if kind == "8":
        return counts[tuple(keys)] >= int(limit)
    if not isinstance(battle_stats(summary).get("extraBattleInfo"), dict):
        return False
    if kind == "9":
        return counts[tuple(keys)] <= int(limit)
    return sum(value for (_, name), value in counts.items() if name == keys[0]) <= int(limit)


def _battle_counted(player_data, attempt, summary, response, first_complete):
    key = attempt.get("sideStoryActivityId")
    if key not in ACTIVITY_IDS or attempt["practice"]:
        return
    state = _state(player_data, key)
    stage = attempt["stageId"]
    if stage == _config(key)["constData"]["fogStageId"] and type(summary.get("validKillCnt")) is int:
        state["campaignCnt"] = max(state["campaignCnt"], summary["validKillCnt"])
    if attempt["completeState"] == STAGE_STATES["COMPLETE"]:
        _drops(player_data, key, stage, first_complete, attempt.get("settledBattleTimes", 1), response)
    progress = _progress(player_data, key)
    missions = progress["missions"]
    counts = condition_stats(summary)
    for mission, template, params in _rules(key).get(stage, ()):
        target = _target(template, params)
        if missions.get(mission, 0) >= target:
            continue
        if template == "StageWithEnemyKill":
            value = state["campaignCnt"]
        elif template == "StageWithCondition":
            value = missions.get(mission, 0) + counts[params[2], "killed"]
        else:
            value = int(_qualifies(template, params, attempt, summary, counts))
        if value > missions.get(mission, 0):
            missions[mission] = value
            if value >= target:
                progress.setdefault("pending", []).append(mission)


def _mission_progress(player_data, rule, key, stages):
    target = _target(rule["template"], rule["param"])
    return target, _progress(player_data, key)["missions"].get(rule["id"], 0)


def _point_allowed(key, reward):
    items = const_json_loader[ACTIVITY_TABLE]["activityItems"][key]
    return reward["id"] in items.copy() and reward["id"] != side_story_token_id(key)


def _grant_point(player_data, key, reward):
    _state(player_data, key)["milestone"]["point"] += reward["count"]


def _claim(player_data, key):
    pending = _progress(player_data, key).pop("pending", [])
    if pending:
        claim_opening_side_story_missions(player_data, key, pending)


def _settled(player_data, attempt, summary, response, timestamp):
    key = attempt.get("sideStoryActivityId")
    if key in ACTIVITY_IDS and side_story_rewards_open(timestamp, key):
        _claim(player_data, key)


ENTRY = SideStoryPlay(
    id=ACTIVITY_TYPE, keys=ACTIVITY_IDS, router=router, refresh=refresh, project=_project,
    stage_unlockable=_stage_unlockable, unlock_stage_fog=_unlock_stage_fog,
    battle_started=_battle_started, battle_counted=_battle_counted, battle_settled=_settled,
    missions=MissionPlay(progress=_mission_progress, item_allowed=_point_allowed, grant_item=_grant_point,
                         counts_stage_clears=True),
    milestones=MilestonePlay(rows=_milestones, grant_item=_grant_milestone, claimed=_claimed),
    medal_templates=MEDALS,
)
