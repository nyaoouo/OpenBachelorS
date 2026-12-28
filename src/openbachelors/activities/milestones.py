"""The milestoneId / tokenNum reward track shared by event pages."""
from ..const.filepath import ACTIVITY_TABLE, MEDAL_TABLE
from ..medals.activity import award_opening_side_story_medal, medal_activity_basic
from ..mission.missions import refresh_opening_missions
from ..side_story.reopen import ACTIVITY_TYPES
from ..util.const_json_loader import const_json_loader
from ..util.faketime import faketime
from .base import MilestonePlay


REWARD_MEDAL = "GotItemBeforeTime"
POINT_MEDAL = "ActivityMilestonePoint"


def point_medal(player_data, activity_id, points):
    from ..medals.activity_battle import battle_medal_rules, publish_counter_progress

    now = int(faketime())
    activity = medal_activity_basic(activity_id)
    for rule in battle_medal_rules(activity, {POINT_MEDAL}):
        target = int(rule["unlockParam"][1])
        if points < target:
            publish_counter_progress(player_data, activity, rule, now, points, target)
        else:
            award_opening_side_story_medal(player_data, rule, now, activity_id=activity_id)
    refresh_opening_missions(player_data)


def _rows(activity_id):
    config = const_json_loader[ACTIVITY_TABLE]["activity"][ACTIVITY_TYPES[activity_id]][activity_id]
    return {
        row["milestoneId"]: (row["tokenNum"], [row["reward"].copy()]) for _, row in config["milestoneList"]
    }


def _award_reward_medals(player_data, activity_id, timestamp):
    track = player_data["activity"][ACTIVITY_TYPES[activity_id]][activity_id]["milestone"]
    claimed = set(track["got"].copy())
    items = {rewards[0]["id"] for key, (_, rewards) in _rows(activity_id).items() if key in claimed}
    for _, rule in const_json_loader[MEDAL_TABLE]["medalList"]:
        if rule["template"] == REWARD_MEDAL and rule["unlockParam"][1] in items:
            award_opening_side_story_medal(player_data, rule, timestamp, activity_id=activity_id)


MILESTONES = MilestonePlay(rows=_rows, claimed=_award_reward_medals)
