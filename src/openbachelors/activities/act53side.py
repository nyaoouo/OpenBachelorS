"""act53side 直到大地变成一颗酸橙: the map 安洁莉娜的旅行小记 (`/arkodc/*`)."""
from operator import eq, ge, le, lt

from fastapi import APIRouter, Request

from ..const.filepath import ACTIVITY_TABLE, RES_EXCEL_DIRPATH
from ..content.requests import json_payload, refused
from ..util.const_json_loader import const_json_loader
from ..util.faketime import faketime
from ..user.guide import STAGE_STATES
from ..mission.missions import grant_mission_reward, refresh_opening_missions
from ..push_message import message, push
from ..quest.battle import battle_finish, battle_start
from ..quest.stage import BATTLE_ATTEMPT_KEY, COMPLETE, battle_error
from ..side_story.events import (
    refresh_side_story_entry,
    side_story_battle_activity,
    side_story_can_enter,
    side_story_local_rewards,
    side_story_rewards_open,
    side_story_stage_activity,
)
from ..util.battle_log_logger import log_battle_log_if_necessary
from ..util.player_data import player_data_decorator
from .base import MissionPlay, SideStoryPlay


ACTIVITY_ID = "act53side"
ACTIVITY_TYPE = "TYPE_ACT53SIDE"
ARKVENT_TABLE = RES_EXCEL_DIRPATH + "arkvent_table.json"
STEPS = "data/ark_odc_steps.json"
DIALOGUE, AWARD, BATTLE = "SubmitArkodcAVG", "ReceiveArkodcAward", "StartArkodcBattle"
REWARD_MISSION = "ArkodcRewardGroupAtLeast"
VARIABLE_MEDAL = "ArkodcVarSeqAtLeast"
MEDAL_TEMPLATES = frozenset({VARIABLE_MEDAL})
COMPARE = {"EQ": eq, "GE": ge, "LE": le, "LT": lt}

router = APIRouter()


def _constants():
    return const_json_loader[ACTIVITY_TABLE]["activity"][ACTIVITY_TYPE][ACTIVITY_ID]["constData"]


def _map_constants(topic_id):
    return const_json_loader[ARKVENT_TABLE]["odcDataMap"][topic_id]["constData"]


def _map_table(topic_id):
    """The map as the client plays it; ark_odc_table.json is an older draft."""
    return const_json_loader[ARKVENT_TABLE]["arkventDataMap"][topic_id]


def _actors(topic_id):
    return _map_table(topic_id)["taskData"]["actorData"]


def _restart_state(topic_id):
    """Variables and position of a story that has not begun."""
    table = _map_table(topic_id)
    variables = dict.fromkeys(table["taskData"]["varSeqData"].copy(), 0)
    # The client takes any stored position, zeros too, instead of the scene's own spawn point.
    entry = _map_constants(topic_id)["defaultSceneId"]
    scene = next(scene for _, scene in table["sceneDataMap"] if scene["sceneId"] == entry)
    return {"varSeqs": variables, "position": scene["spawnPos"].copy()}


def refresh(player_data, activity_id: str, timestamp: int) -> None:
    state = player_data["activity"][ACTIVITY_TYPE][activity_id]
    if "campaignCnt" not in state:
        state["campaignCnt"] = 0
    if "favorList" not in state:
        state["favorList"] = side_story_local_rewards(activity_id)["favorOperators"].copy()
    if "arkodc" not in player_data:
        player_data["arkodc"] = {"topics": {}}
    topic_id, topics = _constants()["arkOdcTopicId"], player_data["arkodc"]["topics"]
    if topic_id not in topics:
        topics[topic_id] = {**_restart_state(topic_id), "rewards": {}}
    variables, flags = topics[topic_id]["varSeqs"], player_data["status"]["flags"]
    # A story begun while the older draft was read lacks some of the map's variables.
    for name in _map_table(topic_id)["taskData"]["varSeqData"].copy():
        if name not in variables:
            variables[name] = 0
    for story_id, written in const_json_loader[STEPS][topic_id]["stories"]:
        if story_id in flags and flags[story_id]:
            for name, value in written:
                if variables[name] != value:
                    variables[name] = value


def _shown(player_data, topic, actor):
    """Whether the actor's conditions hold, counted as the client does."""
    variables, rewards, stages = topic["varSeqs"], topic["rewards"], player_data["dungeon"]["stages"]
    for _, condition in actor["actorShowCondition"]:
        kind, names = condition["conditionType"], condition["varSeqList"].copy()
        if kind == "VARSEQ":
            value = sum(variables[name] for name in names)
        elif kind == "ARKODC_REWARD":
            value = int(any(name in rewards for name in names))
        else:
            value = stages[names[0]]["state"] if names[0] in stages else 0
        if not COMPARE[condition["type"]](value, condition["value"]):
            return False
    return True


def _notify_unlock(player_data, stage_id, response, timestamp):
    if not side_story_rewards_open(timestamp, ACTIVITY_ID):
        return
    constants = _constants()
    if stage_id != constants["arkOdcUnlockStageId"]:
        # A zone also needs its preceding episode and banner. A stage clear alone need not open it.
        topic_id = constants["arkOdcTopicId"]
        topic = player_data["arkodc"]["topics"][topic_id]
        if not any(
            condition["conditionType"] == "STAGE" and condition["varSeqList"][0] == stage_id
            and _shown(player_data, topic, actor)
            for _, actor in _actors(topic_id) for _, condition in actor["actorShowCondition"]
        ):
            return
    push(response, message("act53sideUnlockStage", {"actId": ACTIVITY_ID, "stageId": stage_id}))


def _battle_settled(player_data, attempt, summary, response, timestamp):
    if attempt.get("firstClear") and side_story_battle_activity(attempt) == ACTIVITY_ID:
        _notify_unlock(player_data, attempt["stageId"], response, timestamp)


def _story_finished(player_data, stage_id, response, timestamp):
    if side_story_stage_activity(stage_id, timestamp) != ACTIVITY_ID:
        return
    delta = player_data.sav_pending_delta_json.modified_dict
    if delta.get("dungeon", {}).get("stages", {}).get(stage_id, {}).get("completeTimes") == 1:
        _notify_unlock(player_data, stage_id, response, timestamp)


def _operations(actor):
    return [operation for _, branch in actor["actorTriggerOperations"] or () for _, operation in branch]


def _open_operation(player_data, topic_id, payload):
    """The operation a request names, None when its actor is not on the map now."""
    actor_id, operation_id = payload.get("actorId"), payload.get("operationId")
    actors = _actors(topic_id)
    if not isinstance(actor_id, str) or actor_id not in actors or not operation_id:
        return None
    if _shown(player_data, player_data["arkodc"]["topics"][topic_id], actors[actor_id]):
        return next((row for row in _operations(actors[actor_id]) if row["operationId"] == operation_id), None)


def _open_topic(player_data, payload):
    """The topic id of a request, refused while the map is closed."""
    timestamp, constants = int(faketime()), _constants()
    topic_id, stages = constants["arkOdcTopicId"], player_data["dungeon"]["stages"]
    entry = constants["arkOdcUnlockStageId"]
    if (
        payload.get("topicId") != topic_id or payload.get("groupId") != ACTIVITY_ID
        or not side_story_can_enter(player_data) or not side_story_rewards_open(timestamp, ACTIVITY_ID)
        or entry not in stages or stages[entry]["state"] < STAGE_STATES["PASS"]
    ):
        raise refused("旅行小记当前未开放")
    refresh_side_story_entry(player_data, timestamp)
    return topic_id


def _write_step(player_data, topic_id, operation):
    from ..medals.activity import award_opening_side_story_medal, medal_activity_basic
    from ..medals.activity_battle import battle_medal_rules

    variables = player_data["arkodc"]["topics"][topic_id]["varSeqs"]
    for name, value in const_json_loader[STEPS][topic_id]["operations"][operation["operationId"]]:
        variables[name] = value
    for rule in battle_medal_rules(medal_activity_basic(ACTIVITY_ID), MEDAL_TEMPLATES):
        medal_topic, name, target = rule["unlockParam"].copy()
        if medal_topic == topic_id and variables[name] >= int(target):
            award_opening_side_story_medal(player_data, rule, int(faketime()), activity_id=ACTIVITY_ID)


def _mission_progress(player_data, rule, activity_id, stages):
    if rule["template"] != REWARD_MISSION:
        return None
    _, topic_id, groups, target = rule["param"].copy()
    topics = player_data["arkodc"]["topics"]
    rewards = topics[topic_id]["rewards"] if topic_id in topics else {}
    return int(target), sum(group in rewards for group in groups.split(","))


def _fresh_template(template, timestamp):
    template["arkodc"]["topics"] = {}


@router.post("/arkodc/savePosition")
@player_data_decorator
async def arkodc_savePosition(player_data, request: Request):
    payload = await json_payload(request)
    topic_id = _open_topic(player_data, payload) if player_data.is_opening else payload["topicId"]
    position = {axis: payload.get(axis) for axis in ("x", "y", "z")}
    if any(type(value) not in (int, float) for value in position.values()):
        raise refused("位置无效")
    player_data["arkodc"]["topics"][topic_id]["position"] = position
    return {}


@router.post("/arkodc/triggerInteraction")
@player_data_decorator
async def arkodc_triggerInteraction(player_data, request: Request):
    payload = await json_payload(request)
    items = []
    if not player_data.is_opening:
        return {"items": items}
    topic_id = _open_topic(player_data, payload)
    operation = _open_operation(player_data, topic_id, payload)
    if operation is None or operation["operationTemplate"] not in (DIALOGUE, AWARD):
        raise refused("当前无法进行这次交互")
    rewards = player_data["arkodc"]["topics"][topic_id]["rewards"]
    # A restarted story passes its awards again; each group is paid once.
    if operation["operationTemplate"] == AWARD and (award_id := operation["operationParams"]["awardId"]) not in rewards:
        for _, reward in const_json_loader[ARKVENT_TABLE]["odcDataMap"][topic_id]["rewardGroups"][award_id]:
            grant_mission_reward(player_data, reward, items)
        rewards[award_id] = 1
    _write_step(player_data, topic_id, operation)
    refresh_opening_missions(player_data)
    return {"items": items}


@router.post("/arkodc/restart")
@player_data_decorator
async def arkodc_restart(player_data, request: Request):
    payload = await json_payload(request)
    if not player_data.is_opening:
        return {}
    topic_id = _open_topic(player_data, payload)
    topic, actors = player_data["arkodc"]["topics"][topic_id], _actors(topic_id)
    if not all(_shown(player_data, topic, actors[flag]) for _, flag in _map_constants(topic_id)["resetExpIds"]):
        raise refused("完成全部故事后才能重新开始")
    for field, value in _restart_state(topic_id).items():
        topic[field] = value
    return {}


@router.post("/arkodc/battleStart")
@player_data_decorator
async def arkodc_battleStart(player_data, request: Request):
    payload = await json_payload(request)
    if not player_data.is_opening:
        return {
            "result": 0,
            "battleId": "00000000-0000-0000-0000-000000000000",
            "apFailReturn": 0,
            "isApProtect": 0,
            "inApProtectPeriod": False,
            "notifyPowerScoreNotEnoughIfFailed": False,
        }
    topic_id = _open_topic(player_data, payload)
    topic, stage_id = player_data["arkodc"]["topics"][topic_id], payload.get("stageId")
    if not any(
        operation["operationTemplate"] == BATTLE and operation["operationParams"]["stageId"] == stage_id
        and _shown(player_data, topic, actor)
        for _, actor in _actors(topic_id) for operation in _operations(actor)
    ):
        return battle_error("This battle is not open on the map")
    # The map sends 0 for a battle without auto-deploy.
    if payload.get("multiple") == {"battleTimes": 0}:
        payload["multiple"] = None
    return battle_start(player_data, payload)


@router.post("/arkodc/battleFinish")
@player_data_decorator
async def arkodc_battleFinish(player_data, request: Request):
    payload = await json_payload(request)
    if not player_data.is_opening:
        log_battle_log_if_necessary(player_data, payload["data"])
        return {
            "result": 0,
            "apFailReturn": 0,
            "expScale": 1.2,
            "goldScale": 1.2,
            "rewards": [],
            "firstRewards": [],
            "unlockStages": [],
            "unusualRewards": [],
            "additionalRewards": [],
            "furnitureRewards": [],
            "overrideRewards": [],
            "alert": [],
            "suggestFriend": False,
            "pryResult": [],
            "itemReturn": [],
            "extra": {},
        }
    response = battle_finish(player_data, payload)
    if response["result"] == 0:
        attempt, topic_id = player_data.extra_save.save_obj[BATTLE_ATTEMPT_KEY], _constants()["arkOdcTopicId"]
        operation = _open_operation(player_data, topic_id, payload)
        # A replay from the board names no operation; the story goes on after three stars only (PRTS).
        if (
            operation is not None and operation["operationTemplate"] == BATTLE and attempt["completeState"] == COMPLETE
            and operation["operationParams"]["stageId"] == attempt["stageId"]
        ):
            _write_step(player_data, topic_id, operation)
    return response


ENTRY = SideStoryPlay(
    id=ACTIVITY_ID, refresh=refresh, fresh_template=_fresh_template, router=router, coin_field="actCoin",
    battle_settled=_battle_settled, story_finished=_story_finished,
    medal_templates=MEDAL_TEMPLATES, missions=MissionPlay(progress=_mission_progress),
)
