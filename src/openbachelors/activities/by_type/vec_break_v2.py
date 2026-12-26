"""矢量突破: attack stages, defence points that hold their squad (驻防), the supplies they open (战备补给), the track."""
from fastapi import APIRouter, Request

from ...const.filepath import ACTIVITY_TABLE, MEDAL_TABLE
from ...const.json_const import false, null
from ...content.requests import json_payload, refused
from ...crisis_v2.snapshot import _selected_assist, crisis_squad_snapshot
from ...medals.activity import award_opening_side_story_medal
from ...quest.battle import battle_finish, battle_start
from ...quest.stage import BATTLE_ATTEMPT_KEY, COMPLETE, PASSED, battle_error
from ...side_story.events import side_story_battle_activity, side_story_can_enter, side_story_rewards_open
from ...side_story.reopen import ACTIVITY_TYPES
from ...util.battle_log_logger import log_battle_log_if_necessary
from ...util.const_json_loader import const_json_loader
from ...util.faketime import faketime
from ...util.player_data import player_data_decorator
from ..base import MilestonePlay, SideStoryPlay


ACTIVITY_TYPE = "VEC_BREAK_V2"
ACTIVITY_IDS = tuple(activity_id for activity_id, kind in ACTIVITY_TYPES.items() if kind == ACTIVITY_TYPE)
REWARD_MEDAL = "GotItemBeforeTime"
START = "vecBreak"  # key of a battle attempt: the squad, support and supplies it started with
BEST_RECORDS = "vec_break_v2_best_records"  # extra save: activity id -> the best attack, as the record page reads it

router = APIRouter()


def _config(activity_id):
    return const_json_loader[ACTIVITY_TABLE]["activity"][ACTIVITY_TYPE][activity_id]


def _state(player_data, activity_id):
    return player_data["activity"][ACTIVITY_TYPE][activity_id]


def _group(config, stage_id):
    """The defence points of its group, the plain one first; an ungrouped point alone."""
    group_id = config["defenseBasicDict"][stage_id]["groupId"]
    return config["defenseGroupDict"][group_id]["orderedStageList"].copy() if group_id else [stage_id]


def _reachable(config, state, stage_id):
    """Whether the points before it in its group are held."""
    group = _group(config, stage_id)
    return all(len(state["defendStages"][point]["defendSquad"]) for point in group[:group.index(stage_id)])


def _members(player_data, slots):
    """The squad as a defence point keeps it."""
    chars, members = player_data["troop"]["chars"], []
    for slot in slots or ():
        if slot and (inst_id := str(slot["charInstId"])) in chars:
            char = chars[inst_id]
            form = slot.get("currentTmpl") or (char["currentTmpl"] if "currentTmpl" in char else null)
            members.append({"charInstId": slot["charInstId"], "currentTmpl": form})
    return members


def _withdraw(config, state, stage_id):
    """Empty a point and those of its group that build on it; their supplies go."""
    group = _group(config, stage_id)
    left = group[group.index(stage_id):]
    for point in left:
        state["defendStages"][point]["defendSquad"] = []
    lost = {config["defenseDetailDict"][point]["buffId"] for point in left}
    state["activatedBuff"] = [buff_id for buff_id in state["activatedBuff"].copy() if buff_id not in lost]


def _hold(config, state, stage_id, squad):
    """Garrison an empty point and put its supply into use, in place of the group's other one or while there is room."""
    state["defendStages"][stage_id]["defendSquad"] = squad
    details = config["defenseDetailDict"]
    group = {details[point]["buffId"] for point in _group(config, stage_id)}
    buffs = state["activatedBuff"].copy()
    taken = next((index for index, buff_id in enumerate(buffs) if buff_id in group), None)
    if taken is not None:
        buffs[taken] = details[stage_id]["buffId"]
    elif len(buffs) < config["constData"]["defenseEquipBuffLimit"]:
        buffs.append(details[stage_id]["buffId"])
    state["activatedBuff"] = buffs


def refresh(player_data, activity_id: str, timestamp: int) -> None:
    state, config = _state(player_data, activity_id), _config(activity_id)
    if "milestone" not in state:
        state["milestone"] = {"point": 0, "got": []}
    if "activatedBuff" not in state:
        state["activatedBuff"] = []
    if "defendStages" not in state:
        state["defendStages"] = {}
    points, chars = state["defendStages"], player_data["troop"]["chars"]
    for stage_id, _ in config["defenseDetailDict"]:
        if stage_id not in points:
            points[stage_id] = {"stageId": stage_id, "defendSquad": [], "recvTimeLimited": False, "recvNormal": False}
        elif any(str(member["charInstId"]) not in chars for _, member in points[stage_id]["defendSquad"]):
            # The administrator removed the operator.
            _withdraw(config, state, stage_id)


def _event(player_data, payload):
    """(config, state) of the event a request names."""
    activity_id = payload.get("activityId")
    if player_data.is_opening:
        timestamp = int(faketime())
        if (
            activity_id not in ACTIVITY_IDS or not side_story_can_enter(player_data)
            or not side_story_rewards_open(timestamp, activity_id)
        ):
            raise refused("当前活动未开放")
        refresh(player_data, activity_id, timestamp)
    return _config(activity_id), _state(player_data, activity_id)


def _start_problem(player_data, config, state, stage_id, squad, assist):
    chars = player_data["troop"]["chars"]
    held = {
        chars[str(member["charInstId"])]["charId"]
        for point, row in state["defendStages"] if point != stage_id for _, member in row["defendSquad"]
    }
    fighting = {chars[str(member["charInstId"])]["charId"] for member in squad}
    if isinstance(assist, dict):
        fighting.add(assist.get("charId"))
    if fighting & held:
        return "An operator holds a defence point"
    if stage_id in config["defenseDetailDict"]:
        if not 0 < len(squad) <= config["defenseDetailDict"][stage_id]["defenseCharLimit"]:
            return "The squad does not fit the defence point"
        if not _reachable(config, state, stage_id):
            return "The defence point is locked"


def _start(player_data, payload, defence):
    config, state = _event(player_data, payload)
    stage_id = payload.get("stageId")
    if stage_id not in config["stageRewardDict"] or (stage_id in config["defenseDetailDict"]) is not defence:
        return battle_error("Stage is unavailable for battle")
    squad = payload.get("squad") or {}
    members = _members(player_data, squad.get("slots"))
    assist = None if defence else _selected_assist(payload.get("assistFriend"), default_index=0)
    if problem := _start_problem(player_data, config, state, stage_id, members, assist):
        return battle_error(problem)
    response = battle_start(player_data, payload)
    if response["result"] == 0:
        extra = player_data.extra_save.save_obj
        extra[BATTLE_ATTEMPT_KEY][START] = {
            "defendSquad": members, "buff": state["activatedBuff"].copy(), "assistChar": assist,
            "squad": crisis_squad_snapshot(player_data, squad, None)["squadDetail"],
        }
    return response


def _record_char(char):
    """An operator as the record page reads it, from the form an operator is shared in."""
    form = char.get("currentTmpl")
    loadout = char["tmpl"][form] if form and char.get("tmpl") else char
    index, skills = loadout.get("skillIndex", -1), loadout.get("skills") or ()
    equip_id = loadout.get("currentEquip")
    return {
        "charId": char["charId"], "currentTmpl": form, "potentialRank": char["potentialRank"], "level": char["level"],
        "mainSkillLvl": char["mainSkillLvl"], "evolvePhase": char["evolvePhase"], "skin": loadout["skinId"],
        "skill": {
            "skillIndex": index, "specializeLevel": skills[index]["specializeLevel"],
        } if 0 <= index < len(skills) else null,
        "equip": {"id": equip_id, "level": loadout["equip"][equip_id]["level"]} if equip_id else null,
    }


def _keep_best(player_data, activity_id, config, stage_id, start, timestamp):
    """The record page shows the highest level, then the one with the fewest supplies, then the newest."""
    levels, best = config["offenseStageDict"], player_data.extra_save.save_obj.setdefault(BEST_RECORDS, {})
    old = best.get(activity_id)
    if old is not None and (levels[stage_id]["level"], -len(start["buff"])) < (
        levels[old["stageId"]]["level"], -len(old["buff"])
    ):
        return
    best[activity_id] = {
        "stageId": stage_id, "buff": start["buff"], "showTs": timestamp,
        "squad": [_record_char(char) for char in start["squad"]],
        "assistChar": _record_char(start["assistChar"]) if start["assistChar"] else null,
    }


def _defend(config, state, stage_id, start):
    """Points of a won defence; the limited bonus lasts as long as the reopening. A held point keeps its squad."""
    row, reward = state["defendStages"][stage_id], config["stageRewardDict"][stage_id]
    gained = 0
    if not row["recvNormal"]:
        row["recvNormal"] = True
        gained += reward["completeRewardCnt"]
    if not row["recvTimeLimited"] and reward["limitReward"] is not None:
        row["recvTimeLimited"] = True
        gained += reward["limitReward"]["rewardCnt"]
    if not len(row["defendSquad"]) and _reachable(config, state, stage_id):
        _hold(config, state, stage_id, start["defendSquad"])
    return gained


def _settle(player_data, attempt, summary, response, first_complete):
    activity_id = side_story_battle_activity(attempt)
    if activity_id not in ACTIVITY_IDS or START not in attempt:
        return
    timestamp, start, stage_id = int(faketime()), attempt[START], attempt["stageId"]
    refresh(player_data, activity_id, timestamp)
    config, state = _config(activity_id), _state(player_data, activity_id)
    before = points = state["milestone"]["point"]
    if attempt["completeState"] >= PASSED:
        reward = config["stageRewardDict"][stage_id]
        points += reward["normalRewardCnt"]
        if stage_id in config["defenseDetailDict"]:
            points += _defend(config, state, stage_id, start)
        elif first_complete and attempt["completeState"] == COMPLETE:
            points += reward["completeRewardCnt"]
        if stage_id in config["offenseStageDict"]:
            _keep_best(player_data, activity_id, config, stage_id, start, timestamp)
        state["milestone"]["point"] = points
    response.update(msBefore=before, msAfter=points, finTs=timestamp)


def _milestones(activity_id):
    return {
        row["milestoneId"]: (row["tokenNum"], [row["reward"].copy()]) for _, row in _config(activity_id)["milestoneList"]
    }


def _award_reward_medals(player_data, activity_id, timestamp):
    claimed = set(_state(player_data, activity_id)["milestone"]["got"].copy())
    items = {
        row["reward"]["id"] for _, row in _config(activity_id)["milestoneList"] if row["milestoneId"] in claimed
    }
    for _, rule in const_json_loader[MEDAL_TABLE]["medalList"]:
        if rule["template"] == REWARD_MEDAL and rule["unlockParam"][1] in items:
            award_opening_side_story_medal(player_data, rule, timestamp, activity_id=activity_id)


def _won_with(player_data, stage_id, slots):
    """Whether this squad won the last battle, at this point."""
    attempt = player_data.extra_save.save_obj.get(BATTLE_ATTEMPT_KEY, {})
    return (
        attempt.get("stageId") == stage_id and attempt.get("completeState", 0) >= PASSED and START in attempt
        and [slot["charInstId"] for slot in slots] == [row["charInstId"] for row in attempt[START]["defendSquad"]]
    )


@router.post("/activity/vecBreakV2/battleStart")
@player_data_decorator
async def activity_vecBreakV2_battleStart(player_data, request: Request):
    payload = await json_payload(request)
    if player_data.is_opening:
        return _start(player_data, payload, False)
    return {"result": 0, "battleId": "00000000-0000-0000-0000-000000000000"}


@router.post("/activity/vecBreakV2/battleFinish")
@player_data_decorator
async def activity_vecBreakV2_battleFinish(player_data, request: Request):
    payload = await json_payload(request)
    if player_data.is_opening:
        return battle_finish(player_data, payload)

    log_battle_log_if_necessary(player_data, payload["data"])

    return {"result": 0, "msBefore": 0, "msAfter": 0, "unlockStages": [], "suggestFriend": false, "finTs": 1700000000}


@router.post("/activity/vecBreakV2/defendBattleStart")
@player_data_decorator
async def activity_vecBreakV2_defendBattleStart(player_data, request: Request):
    payload = await json_payload(request)
    if player_data.is_opening:
        return _start(player_data, payload, True)
    config, state = _event(player_data, payload)
    _hold(config, state, payload["stageId"], _members(player_data, payload["squad"]["slots"]))
    return {"result": 0, "battleId": "00000000-0000-0000-0000-000000000000"}


@router.post("/activity/vecBreakV2/defendBattleFinish")
@player_data_decorator
async def activity_vecBreakV2_defendBattleFinish(player_data, request: Request):
    payload = await json_payload(request)
    if player_data.is_opening:
        return battle_finish(player_data, payload)

    log_battle_log_if_necessary(player_data, payload["data"])

    return {"msBefore": 0, "msAfter": 0, "finTs": 1700000000}


@router.post("/activity/vecBreakV2/setDefend")
@player_data_decorator
async def activity_vecBreakV2_setDefend(player_data, request: Request):
    """Without a squad the point is left; the result page sends the new squad of a point that was held already."""
    payload = await json_payload(request)
    config, state = _event(player_data, payload)
    stage_id, slots = payload.get("stageId"), payload.get("squadSlots")
    if stage_id not in config["defenseDetailDict"]:
        raise refused("没有这个驻防点")
    if not slots:
        _withdraw(config, state, stage_id)
    elif player_data.is_opening and not (
        _won_with(player_data, stage_id, slots) and _reachable(config, state, stage_id)
    ):
        raise refused("只能换成刚刚获胜的阵容")
    else:
        state["defendStages"][stage_id]["defendSquad"] = _members(player_data, slots)
    return {}


@router.post("/activity/vecBreakV2/changeBuffList")
@player_data_decorator
async def activity_vecBreakV2_changeBuffList(player_data, request: Request):
    payload = await json_payload(request)
    config, state = _event(player_data, payload)
    buffs = payload.get("buffList") or []
    held = {
        detail["buffId"]: config["defenseBasicDict"][stage_id]["groupId"] or stage_id
        for stage_id, detail in config["defenseDetailDict"] if len(state["defendStages"][stage_id]["defendSquad"])
    }
    if player_data.is_opening and (
        len(buffs) > config["constData"]["defenseEquipBuffLimit"] or not all(buff_id in held for buff_id in buffs)
        or len({held[buff_id] for buff_id in buffs}) != len(buffs)
    ):
        raise refused("补给选择无效")
    state["activatedBuff"] = buffs
    return {}


@router.post("/vecBreakV2/getSeasonRecord")
@player_data_decorator
async def vecBreakV2_getSeasonRecord(player_data, request: Request):
    if not player_data.is_opening:
        return {"seasons": {}}
    best, stages = player_data.extra_save.save_obj.get(BEST_RECORDS, {}), player_data["dungeon"]["stages"]
    seasons = {}
    for activity_id in ACTIVITY_IDS:
        played = {
            stage_id: {"stageId": stage_id, "state": stages[stage_id]["state"]}
            for stage_id, _ in _config(activity_id)["stageRewardDict"] if stage_id in stages
        }
        if played:
            seasons[activity_id] = {"bestRecord": best.get(activity_id), "stageInfo": played}
    return {"seasons": seasons}


ENTRY = SideStoryPlay(
    id=ACTIVITY_TYPE, keys=ACTIVITY_IDS, refresh=refresh, router=router, coin_field=None,
    battle_counted=_settle, milestones=MilestonePlay(rows=_milestones, claimed=_award_reward_medals),
    medal_templates=frozenset({REWARD_MEDAL}),
)
