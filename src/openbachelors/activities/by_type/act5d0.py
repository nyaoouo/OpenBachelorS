"""TYPE_ACT5D0 喧闹法则: 评定内容发布板 and the rewards for 终极企鹅勋章."""

from fastapi import APIRouter, Depends, Request

from ...char_build.equipment import battle_counter
from ...const.filepath import ACTIVITY_TABLE
from ...content.requests import checked_payload, refused, require_opening_missions
from ...mission.missions import grant_mission_reward
from ...side_story.events import (
    replicate_reward, side_story_battle_activity, side_story_can_enter, side_story_rewards_open,
)
from ...side_story.local_reopen import local_reopen_ids
from ...stages.battle_facts import Battle
from ...util.const_json_loader import const_json_loader
from ...util.faketime import faketime
from ...util.player_data import player_data_decorator
from ..base import MissionPlay, SideStoryPlay
from ..common import saved_state


ACTIVITY_TYPE = "TYPE_ACT5D0"
ACTIVITIES = {
    key: row for key, row in const_json_loader[ACTIVITY_TABLE]["activity"][ACTIVITY_TYPE]
    if key in local_reopen_ids(kind="rerun")
}
CONDITIONS = {
    key: [rule for _, rule in const_json_loader[ACTIVITY_TABLE]["missionData"]
          if rule["missionGroup"] == key and rule["template"] == "CompleteStageCondition"]
    for key in ACTIVITIES
}
router = APIRouter(prefix="/activity/typeAct5d0", dependencies=[Depends(require_opening_missions)])


def refresh(player_data, activity_id, timestamp):
    state = saved_state(player_data, ACTIVITY_TYPE, activity_id)
    if "point_reward" not in state:
        token = ACTIVITIES[activity_id]["mileStoneTokenId"]
        state["point_reward"] = {"points": {token: 0}, "got": {}}
    return state["point_reward"]


def _item_allowed(activity_id, reward):
    return reward["id"] == ACTIVITIES[activity_id]["mileStoneTokenId"] and reward["count"] > 0


def _grant_item(player_data, activity_id, reward):
    track = refresh(player_data, activity_id, int(faketime()))
    track["points"][reward["id"]] += reward["count"]


def _condition(battle, params):
    kind, stars, stage_id, device, limit = params
    if battle.attempt["stageId"] != stage_id or battle.attempt["completeState"] < int(stars):
        return False
    # Missing counters cannot prove a clear without using the device.
    if kind in ("0", "4") and isinstance(battle.stats.get("skillTrigStats"), list):
        count = battle_counter(battle.stats, "skillTrigStats", skillId=device)
    elif kind in ("2", "3") and isinstance(battle.stats.get("charStats"), list):
        count = battle.chars[(device, "SPAWN")]
    else:
        return False
    return count <= int(limit) if kind in ("3", "4") else count >= int(limit)


def _battle_counted(player_data, attempt, summary, response, first_complete):
    activity_id = side_story_battle_activity(attempt)
    if activity_id not in CONDITIONS or attempt["practice"]:
        return
    battle = Battle(player_data, attempt, summary)
    for rule in CONDITIONS[activity_id]:
        if _condition(battle, rule["param"].copy()):
            records = player_data.extra_save.save_obj.setdefault("opening_act5d0", {})
            records.setdefault(activity_id, {})[rule["id"]] = 1


def _mission_progress(player_data, rule, activity_id, stages):
    if rule["template"] == "CompleteStageCondition":
        records = player_data.extra_save.save_obj.get("opening_act5d0", {})
        return 1, records.get(activity_id, {}).get(rule["id"], 0)


@router.post("/getReward")
@player_data_decorator
async def activity_typeAct5d0_getReward(player_data, request: Request):
    body = await checked_payload(request, "activityId", "rewardId")
    activity_id, reward_id = body["activityId"], body["rewardId"]
    now = int(faketime())
    if activity_id not in ACTIVITIES or not side_story_can_enter(player_data) or not side_story_rewards_open(now, activity_id):
        raise refused("活动未开放")
    data = ACTIVITIES[activity_id]
    track = refresh(player_data, activity_id, now)
    row = next((item for _, item in data["mileStoneInfo"] if item["mileStoneId"] == reward_id), None)
    if row is None or reward_id in track["got"] or track["points"][data["mileStoneTokenId"]] < row["tokenNum"]:
        raise refused("里程碑奖励不可领取")
    items = []
    for reward in replicate_reward(player_data, activity_id, row["normalItem"]):
        grant_mission_reward(player_data, reward, items)
    track["got"][reward_id] = {"ts": now, "count": 1}
    return {"reward": items}


ENTRY = SideStoryPlay(
    id=ACTIVITY_TYPE, keys=tuple(ACTIVITIES), refresh=refresh, router=router, coin_field=None,
    battle_counted=_battle_counted,
    missions=MissionPlay(progress=_mission_progress, item_allowed=_item_allowed, grant_item=_grant_item),
)
