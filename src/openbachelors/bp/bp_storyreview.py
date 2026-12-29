from fastapi import APIRouter
from fastapi import Request

from ..const.filepath import STORY_REVIEW_META_TABLE, STORY_REVIEW_TABLE, STORY_TABLE
from ..modes.sandbox_perm import TOPICS
from ..gacha import progression
from ..util.const_json_loader import const_json_loader
from ..util.faketime import faketime
from ..user.guide import refresh_opening_guide_progress
from ..medals.award import refresh_opening_medals
from ..side_story.events import live_side_stories
from ..mission.missions import grant_mission_reward
from ..retro.rewards import grant_retro_reward
from ..storyreview.review import (
    refresh_opening_story_review, refresh_story_review_group, story_group_visible,
)
from ..util.player_data import player_data_decorator

router = APIRouter()


def story_review_entry(story_id):
    for group_id, group in const_json_loader[STORY_REVIEW_TABLE]:
        for _, story in group["infoUnlockDatas"]:
            if story["storyId"] == story_id:
                return group_id, story
    return None, None


@router.post("/storyreview/unlockStoryByCoin")
@player_data_decorator
async def storyreview_unlockStoryByCoin(player_data, request: Request):
    if not player_data.is_opening:
        return {"unlockTs": 0}
    story_id = (await request.json()).get("storyId")
    group_id, story = story_review_entry(story_id)
    now = int(faketime())
    if (
        story is None or story["unLockType"] != "USE_ITEM" or not story["storyCanShow"]
        # An event outside the archive unlocks its stories on its own page.
        or not (story_group_visible(const_json_loader[STORY_REVIEW_TABLE][group_id], now) or group_id in live_side_stories(now))
    ):
        return {"unlockTs": 0}
    groups = player_data["storyreview"]["groups"]
    stories = groups[group_id]["stories"].copy() if group_id in groups else []
    unlocked = next((entry for entry in stories if entry["id"] == story_id), None)
    if unlocked is not None and unlocked["uts"] > 0:
        return {"unlockTs": unlocked["uts"]}
    inventory = player_data["inventory"]
    item_id, cost = story["costItemId"], story["costItemCount"]
    if item_id not in inventory or inventory[item_id] < cost:
        return {"unlockTs": 0}
    before = progression.snapshot_before_story_unlock(player_data, now, group_id)
    inventory[item_id] -= cost
    if unlocked is None:
        stories.append({"id": story_id, "uts": now, "rc": 0})
    else:
        unlocked["uts"] = now
    if group_id not in groups:
        groups[group_id] = {"rts": -1, "stories": [], "trailRewards": []}
    groups[group_id]["stories"] = stories
    refresh_opening_medals(player_data, now)
    progression.notify_newly_eligible(player_data, before, now)
    return {"unlockTs": now}


@router.post("/storyreview/readStory")
@player_data_decorator
async def storyreview_readStory(player_data, request: Request):
    story_id = (await request.json()).get("storyId")
    if player_data.is_opening:
        group_id, _ = story_review_entry(story_id)
        if group_id is not None:
            refresh_story_review_group(
                player_data, group_id, const_json_loader[STORY_REVIEW_TABLE][group_id], int(faketime()),
            )
        groups = player_data["storyreview"]["groups"]
        if group_id in groups:
            group = groups[group_id]
            stories = group["stories"].copy()
            for entry in stories:
                if entry["id"] == story_id and entry["uts"] > 0:
                    entry["rc"] = max(1, entry["rc"])
                    group["stories"] = stories
                    return {"readCount": entry["rc"]}
    return {"readCount": 0}


@router.post("/storyreview/trailReward")
@player_data_decorator
async def storyreview_trailReward(player_data, request: Request):
    if not player_data.is_opening:
        return {"items": []}
    payload = await request.json()
    group_id = payload.get("groupId")
    trial_groups = const_json_loader[STORY_REVIEW_META_TABLE]["miniActTrialData"]["miniActTrialDataMap"]
    groups = player_data["storyreview"]["groups"]
    now = int(faketime())
    if group_id not in groups or group_id not in trial_groups:
        return {"items": []}
    trial = trial_groups[group_id]
    if now < trial["rewardStartTime"]:
        return {"items": []}
    group = groups[group_id]
    story_count = len(group["stories"])
    reward_ids = set(payload["rewardIdList"])
    claimed = group["trailRewards"].copy()
    response = {"items": []}
    for _, reward in trial["rewardList"]:
        reward_id = reward["trialRewardId"]
        if (
            reward_id in reward_ids and reward_id not in claimed
            and story_count >= reward["targetStoryCount"]
        ):
            grant_retro_reward(player_data, reward["item"], response["items"], now, response=response)
            claimed.append(reward_id)
    group["trailRewards"] = claimed
    return response


@router.post("/storyreview/rewardGroup")
@player_data_decorator
async def storyreview_rewardGroup(player_data, request: Request):
    response = {"items": []}
    if not player_data.is_opening:
        return response
    group_id = (await request.json()).get("groupId")
    groups = player_data["storyreview"]["groups"]
    story_groups = const_json_loader[STORY_REVIEW_TABLE]
    if group_id not in groups or group_id not in story_groups:
        return response
    group = groups[group_id]
    story_group = story_groups[group_id]
    rewards = story_group["rewards"]
    if not rewards or group["rts"] > 0:
        return response
    unlocked = {entry["id"] for _, entry in group["stories"] if entry["uts"] > 0}
    if any(
        story["storyCanShow"] and story["storyId"] not in unlocked
        for _, story in story_group["infoUnlockDatas"]
    ):
        return response
    now = int(faketime())
    for _, reward in rewards:
        grant_retro_reward(player_data, reward, response["items"], now, response=response)
    group["rts"] = now
    return response


@router.post("/story/finishStory")
@player_data_decorator
async def story_finishStory(player_data, request: Request):
    request_json = await request.json()

    story_id = request_json["storyId"]

    flags = player_data["status"]["flags"]
    first = story_id not in flags or not flags[story_id]
    flags[story_id] = 1
    response = {"items": []}
    if player_data.is_opening:
        stories = const_json_loader[STORY_TABLE]
        if first and story_id in stories:
            for _, reward in stories[story_id]["completedRewards"] or ():
                grant_mission_reward(player_data, reward, response["items"])
        for hook in TOPICS.hooks("story_read"):
            hook(player_data, story_id, response, int(faketime()))
        refresh_opening_guide_progress(player_data)
        refresh_opening_story_review(player_data, int(faketime()))

    return response
