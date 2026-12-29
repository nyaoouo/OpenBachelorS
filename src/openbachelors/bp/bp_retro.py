from fastapi import APIRouter, Depends, Request

from .. import features
from ..util.faketime import faketime
from ..quest.stage import unlock_opening_stages
from ..retro.rewards import grant_retro_reward
from ..retro.unlock import (
    retro_opened,
    retro_reward_supported,
    retro_stars,
    retro_trail,
    unlock_opening_retro,
)
from ..util.player_data import player_data_decorator
from .bp_mission import require_opening_missions


router = APIRouter(dependencies=[Depends(require_opening_missions)])


@router.post("/retro/unlockRetroBlock")
@player_data_decorator
async def retro_unlockRetroBlock(player_data, request: Request):
    retro_id = (await request.json())["retroId"]
    now = int(faketime())
    if not unlock_opening_retro(player_data, retro_id, now):
        return {"result": 1}
    unlock_opening_stages(player_data)
    features.notify_retro_progress(player_data, retro_id, now)
    return {"result": 0}


@router.post("/retro/getRetroTrailReward")
@player_data_decorator
async def retro_getRetroTrailReward(player_data, request: Request):
    payload = await request.json()
    retro_id, reward_id = payload["retroId"], payload["rewardId"]
    trail = retro_trail(retro_id)
    response = {"items": []}
    now = int(faketime())
    reward_rows = trail["trailRewardList"] if trail is not None else ()
    reward = next(
        (row for _, row in reward_rows if row["trailRewardId"] == reward_id),
        None,
    )
    if reward is None:
        for hook in features.FEATURES.hooks("retro_reward_requested"):
            result = hook(player_data, retro_id, reward_id, now)
            if result is not None:
                return {"items": result}
        return response
    if (
        now < trail["trailStartTime"] or not retro_reward_supported(retro_id, reward)
        or not retro_opened(player_data, retro_id)
        or retro_stars(player_data, trail) < reward["starCount"]
    ):
        return response
    trails = player_data["retro"]["trail"]
    if retro_id not in trails:
        trails[retro_id] = {}
    claimed = trails[retro_id]
    if reward_id not in claimed or not claimed[reward_id]:
        grant_retro_reward(player_data, reward["rewardItem"], response["items"], now, response=response)
        claimed[reward_id] = 1
    for hook in features.FEATURES.hooks("retro_reward_claimed"):
        hook(player_data, retro_id, reward_id, now)
    return response
