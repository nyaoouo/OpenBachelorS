"""TYPE_ACT17SIDE 愚人号·复刻, timed treasure rewards on the shared deepSea map."""

from ..mission.missions import grant_mission_reward, grant_side_story_furniture
from ..side_story.events import (
    current_side_story_battle_end, grant_side_story_token, replicate_reward,
    side_story_local_rewards, side_story_rewards_open, side_story_shop_id, side_story_wallet, sync_side_story_coin,
)
from ..side_story.local_reopen import local_reopen_ids, local_reopen_record
from .base import SideStoryPlay


ACTIVITY_TYPE = "TYPE_ACT17SIDE"
ACTIVITY_IDS = tuple(key for key in local_reopen_ids() if local_reopen_record(key).type == ACTIVITY_TYPE)
TECH_MEDAL = "ActivityTechTreeActive"
TREASURE_MEDAL = "ActivityTreasureGain"
MEDALS = frozenset({TECH_MEDAL, TREASURE_MEDAL})


def live_id(timestamp):
    return next((key for key in ACTIVITY_IDS if side_story_rewards_open(timestamp, key)), None)


def refresh(player_data, activity_id, timestamp):
    coin = side_story_wallet(player_data, side_story_shop_id(activity_id))["coin"]
    state = sync_side_story_coin(player_data, coin, activity_id)
    if "favorList" not in state:
        state["favorList"] = side_story_local_rewards(activity_id)["favorOperators"].copy()
    state["isOpen"] = timestamp <= current_side_story_battle_end(activity_id)


def map_medals(player_data, activity_id, view, timestamp):
    from ..medals.activity import award_opening_side_story_medal, medal_activity_basic
    from ..medals.activity_battle import battle_medal_rules, publish_counter_progress
    from ..stages.deep_sea import TECH_ACTIVED, TREASURE_GOT

    activity = medal_activity_basic(activity_id)
    activated = {key for key, row in view["techTrees"].items() if row["state"] == TECH_ACTIVED}
    opened = {key for key, value in view["treasures"].items() if value == TREASURE_GOT}
    for rule in battle_medal_rules(activity, MEDALS):
        keys, target = rule["unlockParam"].copy()
        seen = activated if rule["template"] == TECH_MEDAL else opened
        count = len(set(keys.split(";")) & seen)
        if count < int(target):
            publish_counter_progress(player_data, activity, rule, timestamp, count, int(target))
        else:
            award_opening_side_story_medal(player_data, rule, timestamp, activity_id=activity_id)


def grant_treasure(player_data, activity_id, rewards, items, timestamp):
    from ..user.operator_reward import award_opening_operator

    for reward in rewards:
        if reward["type"] == "ACTIVITY_ITEM":
            if grant_side_story_token(player_data, reward["id"], reward["count"], activity_id):
                items.append(reward.copy())
        elif reward["type"] == "CHAR":
            operator = award_opening_operator(player_data, reward["id"], timestamp)
            items.append({**reward, "charGet": operator})
        else:
            for grant in replicate_reward(player_data, activity_id, reward):
                give = grant_side_story_furniture if grant["type"] == "FURN" else grant_mission_reward
                give(player_data, grant, items)


ENTRY = SideStoryPlay(id=ACTIVITY_TYPE, keys=ACTIVITY_IDS, refresh=refresh, medal_templates=MEDALS)
