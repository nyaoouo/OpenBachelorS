from fastapi import APIRouter, Depends, Request

from .. import features
from ..const.filepath import CHARACTER_TABLE
from ..util.const_json_loader import const_json_loader
from ..util.faketime import faketime
from ..mission.missions import (
    ITEM_TABLE,
    full_potential_letter_char,
    grant_mission_reward,
    record_full_potential_letter,
)
from ..quest.stage import unlock_opening_stages
from ..retro.unlock import (
    opening_retro_opened,
    opening_retro_reward_supported,
    opening_retro_stars,
    opening_retro_trail,
    unlock_opening_retro,
)
from ..shop.gp import grant_furniture_reward
from ..util.operator_reward import award_opening_activity_potential, award_opening_operator
from ..util.player_data import player_data_decorator
from .bp_mission import require_opening_missions


router = APIRouter(dependencies=[Depends(require_opening_missions)])


def full_potential_letter_opens_on_receipt(player_data, item_id):
    """Whether a full-potential letter is used up on receipt because its operator is already at max potential."""
    char = full_potential_letter_char(player_data, item_id)
    if char is None:
        return False
    return char["potentialRank"] >= const_json_loader[CHARACTER_TABLE][char["charId"]]["maxPotentialLevel"]


def grant_retro_reward(player_data, item, items, timestamp):
    kind = item["type"]
    if kind == "CHAR":
        char_get = award_opening_operator(player_data, item["id"], timestamp)
        if not char_get["isNew"]:
            char = player_data["troop"]["chars"][str(char_get["charInstId"])]
            char_get["potent"] = {"delta": 0, "now": char["potentialRank"]}
        items.append({**item.copy(), "charGet": char_get})
    elif kind == "ACTIVITY_POTENTIAL":
        voucher = const_json_loader[ITEM_TABLE]["activityPotentialCharacters"][item["id"]]
        char_get = award_opening_activity_potential(player_data, voucher["charId"], timestamp)
        items.append({**item.copy(), "charGet": char_get})
    elif kind == "VOUCHER_FULL_POTENTIAL" and full_potential_letter_opens_on_receipt(player_data, item["id"]):
        record_full_potential_letter(player_data, item["id"], item["count"])
        items.append(item.copy())
    elif kind in ("FURN", "UNI_COLLECTION"):
        grant_furniture_reward(player_data, item, timestamp)
        items.append(item.copy())
    else:
        grant_mission_reward(player_data, item, items)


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
    trail = opening_retro_trail(retro_id)
    items = []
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
        return {"items": items}
    if (
        now < trail["trailStartTime"] or not opening_retro_reward_supported(retro_id, reward)
        or not opening_retro_opened(player_data, retro_id)
        or opening_retro_stars(player_data, trail) < reward["starCount"]
    ):
        return {"items": items}
    trails = player_data["retro"]["trail"]
    if retro_id not in trails:
        trails[retro_id] = {}
    claimed = trails[retro_id]
    if reward_id not in claimed or not claimed[reward_id]:
        grant_retro_reward(player_data, reward["rewardItem"], items, now)
        claimed[reward_id] = 1
    for hook in features.FEATURES.hooks("retro_reward_claimed"):
        hook(player_data, retro_id, reward_id, now)
    return {"items": items}
