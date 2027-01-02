"""TYPE_ACT3D0 火蓝之心: a personal artist, carnival tickets and finite capsule boxes."""

from fastapi import APIRouter, Depends, Request

from ...const.filepath import ACTIVITY_TABLE, STAGE_TABLE
from ...content.requests import checked_payload, refused, require_opening_missions
from ...mission.missions import grant_mission_reward
from ...quest.drops import load_stage_drop_multiplier, scaled_drop_count
from ...quest.stage import COMPLETE, FAILED
from ...side_story.events import (
    current_side_story_battle_end, live_side_stories, replicate_reward, side_story_can_enter, side_story_rewards_open,
)
from ...side_story.local_reopen import local_reopen_ids
from ...util import run_random as random
from ...util.const_json_loader import const_json_loader
from ...util.faketime import faketime
from ...util.player_data import player_data_decorator
from ..base import SideStoryPlay
from ..common import saved_state


ACTIVITY_TYPE = "TYPE_ACT3D0"
RULES = "data/act3d0_rules.json"
ACTIVITIES = {
    key: row for key, row in const_json_loader[ACTIVITY_TABLE]["activity"][ACTIVITY_TYPE]
    if key in local_reopen_ids(kind="rerun")
}
router = APIRouter(prefix="/activity/typeAct3d0", dependencies=[Depends(require_opening_missions)])


def _box(data, pool):
    # CheckRemainCount reads remaining copies by goodId. The box key itself unlocks the pool.
    return {"content": {
        row["goodId"]: row["totalCount"] for _, row in data["limitedPoolList"][pool]["poolItemInfo"]
    }}


def refresh(player_data, activity_id, timestamp):
    data = ACTIVITIES[activity_id]
    state = saved_state(player_data, ACTIVITY_TYPE, activity_id)
    if "faction" not in state:
        first = data["gachaBoxInfo"][0]["gachaBoxId"]
        state["faction"] = ""
        state["ticket"] = 0
        state["gachaCoin"] = 0
        state["milestone"] = {"point": 0, "rewards": {}}
        state["clue"] = {}
        state["box"] = {first: _box(data, first)}
        state["favorList"] = [key for key, _ in data["favorUpList"]]
    return state


def _project(player_data, response, deleted):
    # The stage preview reads the top-level ticket, while the carnival owns the balance.
    for key, state in response.get("activity", {}).get(ACTIVITY_TYPE, {}).items():
        if key not in ACTIVITIES:
            continue
        # The save records claims. The client lists the milestones still to claim.
        milestone = state.get("milestone", {})
        if "rewards" in milestone:
            claimed = milestone.pop("rewards")
            if deleted is None or not claimed:
                milestone["rewards"] = {
                    row["mileStoneId"]: 0 for _, row in ACTIVITIES[key]["mileStoneInfo"]
                    if row["mileStoneId"] not in claimed
                }
            else:
                branch = deleted
                for part in ("activity", ACTIVITY_TYPE, key, "milestone"):
                    branch = branch.setdefault(part, {})
                branch["rewards"] = list(claimed)
        if "ticket" not in state or key not in live_side_stories(int(faketime())):
            continue
        end = current_side_story_battle_end(key)
        if end is not None and int(faketime()) <= end and side_story_can_enter(player_data):
            response.setdefault("ticket", {})[ACTIVITIES[key]["etTokenId"]] = {"ts": end, "count": state["ticket"]}


def _open(player_data, key):
    now = int(faketime())
    if key not in ACTIVITIES or not side_story_can_enter(player_data) or not side_story_rewards_open(now, key):
        raise refused("活动未开放")
    return refresh(player_data, key, now)


@router.post("/selectFaction")
@player_data_decorator
async def activity_typeAct3d0_selectFaction(player_data, request: Request):
    body = await checked_payload(request, "activityId", "faction")
    key, camp = body["activityId"], body["faction"]
    state = _open(player_data, key)
    if camp not in ACTIVITIES[key]["campBasicInfo"] or state["faction"] not in ("", camp):
        raise refused("无法更改支持艺人")
    state["faction"] = camp
    return {}


@router.post("/getGachaInfo")
@player_data_decorator
async def activity_typeAct3d0_getGachaInfo(player_data, request: Request):
    key = (await checked_payload(request, "activityId"))["activityId"]
    _open(player_data, key)
    # Only infinite pools have percentages.
    return {"info": {}}


def _give(player_data, key, state, item, items):
    data = ACTIVITIES[key]
    if item["id"] == data["etTokenId"]:
        state["ticket"] += item["count"]
    elif item["id"] == data["coinTokenId"]:
        state["gachaCoin"] += item["count"]
    else:
        for reward in replicate_reward(player_data, key, item):
            grant_mission_reward(player_data, reward, items)
        return
    items.append(item.copy())


@router.post("/getMilestoneReward")
@player_data_decorator
async def activity_typeAct3d0_getMilestoneReward(player_data, request: Request):
    body = await checked_payload(request, "activityId", "rewardId")
    key, reward = body["activityId"], body["rewardId"]
    state = _open(player_data, key)
    milestone = state["milestone"]
    row = next((item for _, item in ACTIVITIES[key]["mileStoneInfo"] if item["mileStoneId"] == reward), None)
    if row is None or reward in milestone["rewards"] or milestone["point"] < row["tokenNum"]:
        raise refused("里程碑奖励不可领取")
    items = []
    _give(player_data, key, state, row["normalItem"], items)
    milestone["rewards"][reward] = int(faketime())
    return {"item": items[0]}


@router.post("/gacha")
@player_data_decorator
async def activity_typeAct3d0_gacha(player_data, request: Request):
    body = await checked_payload(request, "activityId", "poolId")
    key, pool, count = body["activityId"], body["poolId"], body.get("count")
    state = _open(player_data, key)
    data = ACTIVITIES[key]
    if not state["faction"] or pool not in state["box"]:
        raise refused("扭蛋机尚未解锁")
    contents = state["box"][pool]["content"]
    box = next(row for _, row in data["gachaBoxInfo"] if row["gachaBoxId"] == pool)
    goods = data["limitedPoolList"][pool]["poolItemInfo"]
    if type(count) is not int or not 1 <= count <= const_json_loader[RULES]["maxDraw"]:
        raise refused("扭蛋次数无效")
    cost = count * box["tokenNumOnce"]
    if sum(value for _, value in contents) < count or state["gachaCoin"] < cost:
        raise refused("抽奖代币或剩余扭蛋不足")

    state["gachaCoin"] -= cost
    random.bind_mode(player_data, key, pool)
    items, unlock, clues = [], [], []
    for _ in range(count):
        draw = random.randrange(sum(value for _, value in contents))
        for _, row in goods:
            good = row["goodId"]
            draw -= contents[good]
            if draw < 0:
                break
        contents[good] -= 1
        if good == box["keyGoodId"]:
            successor = box["nextGachaBoxInfoId"]
            state["box"][successor] = _box(data, successor)
            unlock.append(successor)
        if row["goodType"] == "SPECIAL":
            clue = data["campItemMapInfo"][good]["itemDict"][state["faction"]]["id"]
            state["clue"][clue] = int(faketime())
            clues.append(clue)
        else:
            _give(player_data, key, state, row["itemInfo"], items)
    return {"items": items, "unlock": unlock, "clues": clues}


def _reserve(player_data, previous, stage, activity_id, practice):
    # Abandoning a battle returns its failed-attempt allowance even after switching editions.
    prior = None
    if previous and not previous["practice"] and "completeState" not in previous:
        prior = previous.get("sideStoryActivityId")
    refund = 0
    if prior in ACTIVITIES:
        original = const_json_loader[STAGE_TABLE]["stages"][previous["stageId"]]
        refund = max(0, original["etFailReturn"])
    payment = not practice and activity_id in ACTIVITIES and stage["etCost"] > 0
    if payment:
        state = saved_state(player_data, ACTIVITY_TYPE, activity_id)
        if state["ticket"] + (refund if prior == activity_id else 0) < stage["etCost"]:
            return "黑曜石节门票不足"
    if refund:
        saved_state(player_data, ACTIVITY_TYPE, prior)["ticket"] += refund
    if payment:
        state["ticket"] -= stage["etCost"]


def _counted(player_data, attempt, summary, response, first_complete):
    key = attempt.get("sideStoryActivityId")
    if key not in ACTIVITIES or attempt["practice"]:
        return
    stage = attempt["stageId"]
    state = saved_state(player_data, ACTIVITY_TYPE, key)
    result = attempt["completeState"]
    if result == FAILED:
        state["ticket"] += max(0, const_json_loader[STAGE_TABLE]["stages"][stage]["etFailReturn"])
        return

    data = ACTIVITIES[key]
    rules = const_json_loader[RULES]
    random.bind_mode(player_data, key, "drops")
    times = attempt["settledBattleTimes"]
    multiplier = load_stage_drop_multiplier()

    def credit(field, count, first=False):
        if not first:
            count = scaled_drop_count(count, multiplier, random)
        if count:
            if field == "mileStoneTokenId":
                state["milestone"]["point"] += count
            elif field == "coinTokenId":
                state["gachaCoin"] += count
            else:
                state["ticket"] += count
            kind = "ET_STAGE" if field == "etTokenId" else "ACTIVITY_ITEM"
            response["firstRewards" if first else "unusualRewards"].append({"type": kind, "id": data[field], "count": count})

    if stage in rules["regular"]:
        obsidian, tickets = rules["regular"][stage].copy()
        credit("mileStoneTokenId", times * obsidian)
        credit("etTokenId", times * tickets)
    if stage in rules["carnival"]:
        coins = rules["carnival"][stage]
        credit("coinTokenId", sum(coins + random.choice(rules["carnivalVariance"].copy()) for _ in range(times)))
    if result == COMPLETE and first_complete:
        if stage in rules["firstCoins"]:
            credit("coinTokenId", rules["firstCoins"][stage], True)
        if stage in rules["firstTickets"]:
            credit("etTokenId", rules["firstTickets"][stage], True)


ENTRY = SideStoryPlay(
    id=ACTIVITY_TYPE, keys=tuple(ACTIVITIES), refresh=refresh, router=router, coin_field=None,
    project=_project, reserve_battle=_reserve, battle_counted=_counted,
)
