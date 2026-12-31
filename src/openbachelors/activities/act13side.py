"""TYPE_ACT13SIDE 长夜临光, 博士的办公桌 and the three organizations."""

from functools import cache

from fastapi import APIRouter, Depends, Request

from ..const.filepath import ACTIVITY_TABLE
from ..content.requests import json_payload, refused, require_opening_missions
from ..limit_reset import set_back
from ..mission.missions import claim_opening_side_story_missions, grant_mission_reward, refresh_opening_missions
from ..side_story.events import (
    current_side_story_battle_end, grant_side_story_token, refresh_side_story_entry, side_story_can_enter,
    side_story_local_rewards, side_story_rewards_open, side_story_stage_activity, sync_side_story_wallet,
)
from ..side_story.local_reopen import local_reopen_ids, local_reopen_record
from ..stages.battle_facts import Battle
from ..user.full_open import game_day
from ..user.guide import STAGE_STATES
from ..util import run_random as random
from ..util.const_json_loader import const_json_loader
from ..util.faketime import faketime
from ..util.player_data import player_data_decorator
from .base import MissionPlay, SideStoryPlay
from .common import condition_stats, stage_locks, unlock_with_item, update_medal_counter


ACTIVITY_TYPE = "TYPE_ACT13SIDE"
ACTIVITY_IDS = tuple(key for key in local_reopen_ids() if local_reopen_record(key).type == ACTIVITY_TYPE)
DAILY = "data/act13side_daily.json"
PROGRESS = "opening_act13side"
AGENDA = "ActivityCostAgenda"
PRESTIGE = "ActivityReachPrestigeLevel"
MEDALS = frozenset({AGENDA, PRESTIGE})
router = APIRouter(prefix="/activity/act13side", dependencies=[Depends(require_opening_missions)])


def _config(key):
    return const_json_loader[ACTIVITY_TABLE]["activity"][ACTIVITY_TYPE][key]


def _progress(player_data, key):
    return player_data.extra_save.save_obj.setdefault(PROGRESS, {}).setdefault(key, {})


def _state(player_data, key):
    return player_data["activity"][ACTIVITY_TYPE][key]


@cache
def _daily(key):
    return {row["id"]: row for _, row in _config(key)["dailyMissionDataList"]}


@cache
def _long(key):
    return {
        row["id"]: row for _, row in const_json_loader[ACTIVITY_TABLE]["missionData"] if row["missionGroup"] == key
    }


def _condition(org="", item=""):
    return {"orgId": org, "reward": {"id": item, "type": 3} if item else None}


def refresh(player_data, key, timestamp):
    state = sync_side_story_wallet(player_data, key)
    progress = _progress(player_data, key)
    day = game_day(min(timestamp, current_side_story_battle_end(key)))
    if progress.get("day", -1) >= day:
        # Older saves cleared the notification without drawing the first list.
        missions = state["mission"]
        if not state["flag"]["mission"] and not progress["searched"] and not len(missions["pool"]):
            state["flag"]["mission"] = True
        condition = missions["condition"]
        if condition["reward"] is not None and not condition["reward"]["id"]:
            condition["reward"] = None
        return
    rules = _config(key)["constData"]
    if "mission" not in state:
        state["favorList"] = side_story_local_rewards(key)["favorOperators"].copy()
        state["milestone"] = {"point": 0, "got": []}
        state["agenda"] = 0
        state["mission"] = {"board": []}
        progress["accepted"] = {}
        progress["clears"] = {}
        # Old standings carry over. A later claim must not reissue a previously earned key.
        progress["promotions"] = [
            rank["reward"]["id"] for _, org in _config(key)["orgDataMap"] for _, rank in org["prestigeList"]
            if rank["reward"] and _standing(player_data, org) >= rank["threshold"]
        ]
        _medals(player_data, key)
    elapsed = day - progress.get("day", day - 1)
    state["agenda"] = min(rules["agendaMax"], state["agenda"] + elapsed * rules["agendaRecover"])
    state["flag"] = {"agenda": True, "mission": True}
    state["mission"]["condition"] = _condition()
    state["mission"]["pool"] = []
    state["mission"]["random"] = const_json_loader[DAILY]["dailySearches"]
    progress["day"] = day
    progress["searched"] = False


def reset_day(player_data, activity_id, timestamp):
    set_back(player_data.extra_save.save_obj.get(PROGRESS, {}).get(activity_id, {}), "day", game_day(timestamp))


def _passed(player_data, stage):
    stages = player_data["dungeon"]["stages"]
    return stage in stages and stages[stage]["state"] >= STAGE_STATES["PASS"]


def _stage_unlockable(player_data, stage_id):
    if stage_id in stage_locks() and side_story_stage_activity(stage_id) in ACTIVITY_IDS:
        return False


def _unlock_stage_fog(player_data, key, stage_id):
    if not side_story_can_enter(player_data) or not side_story_rewards_open(int(faketime()), key):
        return "城市霓虹未开放"
    return unlock_with_item(player_data, stage_id, "城市霓虹未开放", "请先提升阵营声望")


def _open(player_data, payload, *, taking=False):
    key = payload["activityId"]
    now = int(faketime())
    if key not in ACTIVITY_IDS or not side_story_rewards_open(now, key) or not side_story_can_enter(player_data):
        raise refused("博士的办公桌未开放")
    if taking and now > current_side_story_battle_end(key):
        raise refused("事务接取已结束")
    refresh_side_story_entry(player_data, now)
    return key, _state(player_data, key), _progress(player_data, key)


def _standing(player_data, org):
    item = org["prestigeItem"]["id"]
    inventory = player_data["inventory"]
    return inventory[item] if item in inventory else 0


def _medals(player_data, key):
    from ..medals.activity import medal_activity_basic
    from ..medals.activity_battle import battle_medal_rules

    activity = medal_activity_basic(key)
    now = int(faketime())
    for rule in battle_medal_rules(activity, MEDALS):
        params = rule["unlockParam"].copy()
        target = int(params[1])
        if rule["template"] == AGENDA:
            count = _progress(player_data, key).get("spent", 0)
        else:
            count = 0
            for _, org in _config(key)["orgDataMap"]:
                threshold = next(r["threshold"] for _, r in org["prestigeList"] if r["rank"] == params[2])
                count += _standing(player_data, org) >= threshold
        update_medal_counter(player_data, activity, rule, count, target, now)


def _promote(player_data, key):
    # Shared mission claims have already credited the MATERIAL rows.
    paid = _progress(player_data, key)["promotions"]
    for _, org in _config(key)["orgDataMap"]:
        amount = _standing(player_data, org)
        ranks = org["prestigeList"]
        cap = ranks[len(ranks) - 1]["threshold"]
        if amount > cap:
            player_data["inventory"][org["prestigeItem"]["id"]] = cap
        for _, rank in ranks:
            item = rank["reward"]
            if item and amount >= rank["threshold"] and item["id"] not in paid:
                grant_mission_reward(player_data, item, [])
                paid.append(item["id"])
    _medals(player_data, key)


def _change(org, old, new):
    return {"orgId": org, "change": [old, new]}


def _claim_long(player_data, key, group, ids):
    org_id = group["orgId"]
    org = _config(key)["orgDataMap"][org_id]
    old = _standing(player_data, org)
    progress = _progress(player_data, key)
    before = set(progress["promotions"])
    missions = player_data["mission"]["missions"]["ACTIVITY"]
    available = [mid for mid in ids if mid in missions and missions[mid]["state"] != 3]
    items = claim_opening_side_story_missions(player_data, key, available)
    new = _standing(player_data, org)
    each = []
    level = old
    for mid in available:
        if missions[mid]["state"] != 3:
            continue
        gains = sum(r["count"] for _, r in _long(key)[mid]["rewards"] if r["id"] == org["prestigeItem"]["id"])
        after = min(new, level + gains)
        each.append({"missionId": mid, "prestige": _change(org_id, level, after)})
        level = after
    earned = set(progress["promotions"]) - before
    for _, row in org["prestigeList"]:
        if row["reward"] and row["reward"]["id"] in earned:
            items.append(row["reward"].copy())
    return {"items": items, "prestige": _change(org_id, old, new), "each": each}


@cache
def _groups(key):
    return {
        section["groupData"]["groupId"]: section["groupData"]
        for _, org in _config(key)["orgDataMap"] for _, section in org["orgSectionList"]
    }


@router.post("/longMissionCommit")
@player_data_decorator
async def act13side_long_mission_commit(player_data, request: Request):
    payload = await json_payload(request)
    key, _, _ = _open(player_data, payload)
    mid = payload["missionId"]
    group = _groups(key)[_config(key)["longTermMissionDataMap"][mid]["groupId"]]
    result = _claim_long(player_data, key, group, [mid])
    del result["each"]
    return result


@router.post("/longMissionCommitBatch")
@player_data_decorator
async def act13side_long_mission_commit_batch(player_data, request: Request):
    payload = await json_payload(request)
    key, _, _ = _open(player_data, payload)
    group = _groups(key)[payload["groupId"]]
    return _claim_long(player_data, key, group, group["missionList"].copy())


@router.post("/clearFlag")
@player_data_decorator
async def act13side_clear_flag(player_data, request: Request):
    payload = await json_payload(request)
    key, state, progress = _open(player_data, payload)
    flag = payload["flag"]
    if flag == "mission" and state["flag"][flag]:
        missions = state["mission"]
        missions["pool"] = _draw(player_data, key, missions["board"], "", "")
        progress["searched"] = True
    state["flag"][flag] = False
    return {}


@cache
def _materials(key):
    return {
        (group["rewards"][0]["count"], group["rewards"][0]["id"]): group_id
        for group_id, group in _config(key)["dailyRewardGroupDataMap"]
    }


def _draw(player_data, key, board, org, item):
    config = _config(key)
    issuers = const_json_loader[DAILY]["orgs"]
    held = {slot["mission"]["missionId"] for _, slot in board}
    preferred, other = [], []
    for mid, rule in _daily(key).items():
        if mid not in held and _passed(player_data, rule["jumpStageId"]):
            (preferred if org in issuers[mid].copy() else other).append(mid)
    random.bind_mode(player_data, key, "daily")
    limit = config["constData"]["missionPoolMax"]
    selected = random.sample(preferred, min(limit, len(preferred)))
    selected += random.sample(other, min(limit - len(selected), len(other)))
    materials = [row["id"] for _, row in config["constData"]["itemRandomList"]]
    pool = []
    for mid in selected:
        options = issuers[mid].copy()
        owner = org if org in options else random.choice(options)
        principal = random.choice(config["orgDataMap"][owner]["principalIdList"].copy())
        size = len(config["principalDataMap"][principal]["principalDescList"])
        reward = _materials(key)[_daily(key)[mid]["agendaCount"], item or random.choice(materials)]
        pool.append({
            "missionId": mid, "orgId": owner, "principalId": principal,
            "principalDescIdx": random.randrange(size), "rewardGroupId": reward,
        })
    return pool


@router.post("/dailyMissionRandom")
@player_data_decorator
async def act13side_daily_mission_random(player_data, request: Request):
    payload = await json_payload(request)
    key, state, progress = _open(player_data, payload, taking=True)
    if not _passed(player_data, _config(key)["constData"]["unlockPrestigeCond"]):
        raise refused("请先通关前置关卡")
    missions = state["mission"]
    if progress["searched"]:
        if not missions["random"]:
            raise refused("搜索次数不足")
        missions["random"] -= 1
    org = payload.get("orgId") or ""
    item = (payload.get("reward") or {}).get("id") or ""
    missions["condition"] = _condition(org, item)
    missions["pool"] = _draw(player_data, key, missions["board"], org, item)
    state["flag"]["mission"] = False
    progress["searched"] = True
    return {}


def _cost(key, card):
    return _daily(key)[card["missionId"]]["agendaCount"]


def _replace(player_data, payload, removed, index):
    key, state, progress = _open(player_data, payload, taking=index is not None)
    rules = _config(key)["constData"]
    missions = state["mission"]
    board = missions["board"].copy()
    pool = missions["pool"].copy()
    refund = 0
    for pos in sorted(removed, reverse=True):
        if not 0 <= pos < len(board):
            raise refused("事务已变更")
        mid = board.pop(pos)["mission"]["missionId"]
        refund += _daily(key)[mid]["agendaCount"]
        del progress["accepted"][mid]
    agenda = state["agenda"] + refund
    if index is not None:
        if not 0 <= index < len(pool) or len(board) >= rules["missionBoardMax"]:
            raise refused("事务栏目不可用")
        card = pool.pop(index)
        agenda -= _cost(key, card)
        if agenda < 0:
            raise refused("议程提案不足")
        board.append({"mission": card, "progress": {"target": 1, "value": 0}})
        progress["serial"] = progress.get("serial", 0) + 1
        progress["accepted"][card["missionId"]] = progress["serial"]
        missions["pool"] = pool
    missions["board"] = board
    # The replacement preview caps the balance after paying for the new card.
    state["agenda"] = min(rules["agendaMax"], agenda)
    return {}


@router.post("/dailyMissionAccept")
@player_data_decorator
async def act13side_daily_mission_accept(player_data, request: Request):
    payload = await json_payload(request)
    return _replace(player_data, payload, [], payload["poolIdx"])


@router.post("/dailyMissionCancel")
@player_data_decorator
async def act13side_daily_mission_cancel(player_data, request: Request):
    payload = await json_payload(request)
    return _replace(player_data, payload, [payload["boardIdx"]], None)


@router.post("/dailyMissionReplace")
@player_data_decorator
async def act13side_daily_mission_replace(player_data, request: Request):
    payload = await json_payload(request)
    return _replace(player_data, payload, payload["boardIdxs"], payload["poolIdx"])


@router.post("/dailyMissionCommit")
@player_data_decorator
async def act13side_daily_mission_commit(player_data, request: Request):
    payload = await json_payload(request)
    key, state, progress = _open(player_data, payload)
    missions = state["mission"]
    board = missions["board"].copy()
    pos = payload["boardIdx"]
    if not 0 <= pos < len(board) or not board[pos]["progress"]["value"]:
        raise refused("事务尚未完成")
    card = board.pop(pos)["mission"]
    missions["board"] = board
    old = missions["random"]
    missions["random"] += 1
    config = _config(key)
    org = config["orgDataMap"][card["orgId"]]
    amount = _cost(key, card)
    items = []
    prior = _standing(player_data, org)
    for _, item in config["dailyRewardGroupDataMap"][card["rewardGroupId"]]["rewards"]:
        grant_mission_reward(player_data, item, items)
    grant_mission_reward(player_data, org["agendaCount2PrestigeItemMap"][str(amount)], items)
    for _, item in _daily(key)[card["missionId"]]["rewards"] or ():
        grant_side_story_token(player_data, item["id"], item["count"], key)
        items.append(item.copy())
    del progress["accepted"][card["missionId"]]
    progress["daily"] = progress.get("daily", 0) + 1
    progress["spent"] = progress.get("spent", 0) + amount
    _promote(player_data, key)
    new = _standing(player_data, org)
    for _, rank in org["prestigeList"]:
        if prior < rank["threshold"] <= new and rank["reward"]:
            items.append(rank["reward"].copy())
    refresh_opening_missions(player_data)
    return {"items": items, "prestige": _change(card["orgId"], prior, new), "random": [old, old + 1]}


def _started(player_data, attempt, request_json):
    # An id can be cancelled and accepted again before the same battle finishes.
    attempt["dailyMissions"] = _progress(player_data, attempt["sideStoryActivityId"])["accepted"].copy()


def _met(params, battle, counts):
    kind, rank, stage, units, *detail = params
    if battle.attempt["stageId"] != stage or battle.attempt["completeState"] < int(rank):
        return False
    if kind == "12":
        return bool(battle.stats.get("charStats")) and not any(
            battle.chars[unit, "DEAD"] for unit in units.split("^")
        )
    if kind == "13":
        members = battle.attempt.get("moduleSquad", {}).values()
        return (
            units in members and battle.attempt.get("moduleAssist") != units
            and battle.chars[units, "SPAWN"] >= int(detail[0])
        )
    name, limit = detail
    value = sum(counts[unit, name] for unit in units.split("^"))
    if kind == "8":
        return value >= int(limit)
    return isinstance(battle.stats.get("extraBattleInfo"), dict) and value <= int(limit)


def _battle_counted(player_data, attempt, summary, response, first_complete):
    key = attempt.get("sideStoryActivityId")
    if key not in ACTIVITY_IDS or attempt["practice"] or attempt["completeState"] < STAGE_STATES["PASS"]:
        return
    progress = _progress(player_data, key)
    clears = progress["clears"]
    for mid, rule in _long(key).items():
        if rule["template"] != "CompleteStageAct":
            continue
        params = rule["param"]
        rank = int(params[3]) if len(params) > 3 else STAGE_STATES["PASS"]
        if attempt["completeState"] >= rank and attempt["stageId"] in params[1].split("^"):
            clears[mid] = clears.get(mid, 0) + attempt.get("settledBattleTimes", 1)
    if not attempt.get("dailyMissions"):
        return
    battle = Battle(player_data, attempt, summary)
    counts = condition_stats(summary)
    missions = _state(player_data, key)["mission"]
    board = missions["board"].copy()
    changed = False
    for slot in board:
        mid = slot["mission"]["missionId"]
        if attempt["dailyMissions"].get(mid) != progress["accepted"][mid]:
            continue
        if not slot["progress"]["value"] and _met(_daily(key)[mid]["param"].copy(), battle, counts):
            slot["progress"]["value"] = 1
            changed = True
    if changed:
        missions["board"] = board


def _mission_progress(player_data, rule, key, stages):
    progress = _progress(player_data, key)
    if rule["template"] == "Act13sideCompleteDailyMission":
        return int(rule["param"][1]), progress.get("daily", 0)
    if rule["template"] == "CompleteStageAct":
        return int(rule["param"][2]), progress.get("clears", {}).get(rule["id"], 0)


ENTRY = SideStoryPlay(
    id=ACTIVITY_TYPE, keys=ACTIVITY_IDS, router=router, refresh=refresh, coin_field="token",
    stage_unlockable=_stage_unlockable, unlock_stage_fog=_unlock_stage_fog, limits_reset=reset_day,
    battle_started=_started, battle_counted=_battle_counted, medal_templates=MEDALS,
    missions=MissionPlay(progress=_mission_progress, claimed=_promote, counts_stage_clears=True),
)
