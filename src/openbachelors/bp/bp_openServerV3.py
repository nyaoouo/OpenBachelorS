from fastapi import APIRouter, Depends, Request

from ..util.faketime import faketime
from ..user.guide import opening_newcomer_data
from ..mission.missions import (
    CHECKIN_DAY,
    grant_mission_reward,
    opening_mission_day,
    refresh_opening_missions,
)
from ..shop.monthly_subscription import claim_opening_monthly_card_reward
from ..user.checkin import claim_opening_daily_checkin, claim_opening_long_term_checkin
from ..util.player_data import player_data_decorator
from .bp_mission import require_opening_missions


router = APIRouter(dependencies=[Depends(require_opening_missions)])


@router.post("/user/checkIn")
@player_data_decorator
async def user_checkIn(player_data, request: Request):
    timestamp = int(faketime())
    return {
        "signInRewards": claim_opening_daily_checkin(player_data, timestamp),
        "subscriptionRewards": claim_opening_monthly_card_reward(player_data, timestamp),
    }


@router.post("/user/recvLongTermCheckInReward")
@player_data_decorator
async def user_recvLongTermCheckInReward(player_data, request: Request):
    payload = await request.json()
    group_id = payload.get("groupId") or payload.get("rewardId") or payload.get("id")
    return {"items": claim_opening_long_term_checkin(player_data, group_id, int(faketime()))}


@router.post("/openServerV3/getCheckInReward")
@player_data_decorator
async def openServerV3_getCheckInReward(player_data, request: Request):
    index = (await request.json())["index"]
    refresh_opening_missions(player_data)
    checkin = player_data["openServerV3"]["checkIn"]
    history = checkin["history"].copy()
    items = []
    if 0 <= index < len(history) and history[index] == 1:
        group = opening_newcomer_data()["checkInData"][checkin["groupId"]]
        reward_list = group["checkInItemList"][index]["rewardList"]
        for _, reward in reward_list:
            grant_mission_reward(player_data, reward, items)
        history[index] = 0
        checkin["history"] = history
        day = opening_mission_day(int(faketime()))
        player_data.extra_save.save_obj[CHECKIN_DAY] = day
    return {"result": 0, "items": items}


@router.post("/openServerV3/getMilestoneReward")
@player_data_decorator
async def openServerV3_getMilestoneReward(player_data, request: Request):
    levels = (await request.json())["levels"]
    refresh_opening_missions(player_data)
    milestone = player_data["openServerV3"]["mission"]["milestone"]
    group = opening_newcomer_data()["milestoneGroupData"][milestone["groupId"]]
    by_level = {entry["level"]: entry for _, entry in group["itemList"]}
    got = milestone["got"].copy()
    items = []
    for level in levels:
        if level not in by_level or level in got:
            continue
        entry = by_level[level]
        if milestone["point"] >= entry["pointCnt"]:
            grant_mission_reward(player_data, entry["reward"], items)
            got.append(level)
    milestone["got"] = got
    return {"result": 0, "items": items}
