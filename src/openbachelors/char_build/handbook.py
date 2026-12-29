from ..const.filepath import HANDBOOK_INFO_TABLE, MEDAL_TABLE
from ..util.const_json_loader import const_json_loader
from ..util.helper import get_char_num_id
from ..medals.award import award_opening_medal, medal_in_window
from ..mission.missions import grant_mission_reward
from .favor import FAVOR_TABLE, trust_threshold


STORY_MEDAL = "CharStoryUnlock"
MEDAL_TEMPLATES = frozenset({STORY_MEDAL})


def team_collection_rewards():
    return const_json_loader[HANDBOOK_INFO_TABLE]["teamMissionList"]


def team_collection_reached(player_data, reward_id):
    """Whether the trust of the owned members of a team reaches what the reward asks."""
    definition = team_collection_rewards()[reward_id]
    groups = player_data["dexNav"]["teamV2"]
    power_id = definition["powerId"]
    if power_id not in groups:
        return False
    troop = player_data["troop"]
    chars, trust = troop["chars"], troop["charGroup"]
    char_ids = {
        chars[inst_id]["charId"] for inst_id, present in groups[power_id]
        if present and inst_id in chars
    }
    frames = [row["data"] for _, row in const_json_loader[FAVOR_TABLE]["favorFrames"]]
    # The client sums the displayed trust percentages across owned members.
    total = sum(
        max((row["percent"] for row in frames if row["favorPoint"] <= trust[char_id]["favorPoint"]), default=0)
        for char_id in char_ids if char_id in trust
    )
    return total >= definition["favorPoint"]


def claim_team_collection_reward(player_data, reward_id):
    definitions = team_collection_rewards()
    claimed = player_data["collectionReward"]["team"]
    if not isinstance(reward_id, str) or reward_id not in definitions:
        return []
    if reward_id in claimed and claimed[reward_id] > 0:
        return []
    if not team_collection_reached(player_data, reward_id):
        return []

    items = []
    grant_mission_reward(player_data, definitions[reward_id]["item"], items)
    claimed[reward_id] = 1
    return items


def meets_story_requirement(char, condition):
    kind = condition["unlockType"]
    if kind == "AWAKE":
        minimum = int(condition["unlockParam1"]), int(condition["unlockParam2"])
        return (char["evolvePhase"], char["level"]) >= minimum
    if kind == "FAVOR":
        points = trust_threshold(int(condition["unlockParam1"]))
        return points is not None and char["favorPoint"] >= points
    return False


def award_story_medals(player_data, story_times, timestamp):
    if not story_times:
        return
    for _, definition in const_json_loader[MEDAL_TABLE]["medalList"]:
        if definition["template"] != STORY_MEDAL:
            continue
        key = tuple(value for _, value in definition["unlockParam"])
        unlocked_at = story_times.get(key)
        if type(unlocked_at) is int and 0 < unlocked_at <= timestamp and medal_in_window(definition, timestamp):
            award_opening_medal(player_data, definition, unlocked_at)


def refresh_opening_handbook_medals(player_data, timestamp):
    addons = player_data["troop"]["addon"]
    story_times = {
        (char_id, story_id): story["fts"]
        for char_id, addon in addons if addon and "story" in addon and addon["story"]
        for story_id, story in addon["story"] if story and "fts" in story
    }
    award_story_medals(player_data, story_times, timestamp)


def unlock_opening_handbook_story(player_data, char_id, story_id, timestamp):
    handbook = const_json_loader[HANDBOOK_INFO_TABLE]["handbookDict"]
    if not isinstance(char_id, str) or char_id not in handbook:
        return None, "handbook_story_not_found"
    story = next(
        (row for _, row in handbook[char_id]["handbookAvgList"] if row["storySetId"] == story_id),
        None,
    )
    if story is None or timestamp < story["storyGetTime"]:
        return None, "handbook_story_not_found"

    troop = player_data["troop"]
    addons = troop["addon"]
    if char_id in addons and "story" in addons[char_id]:
        stories = addons[char_id]["story"]
        if story_id in stories and stories[story_id]["fts"] > 0:
            return [], None

    inst_id = str(get_char_num_id(char_id))
    if inst_id not in troop["chars"] or not all(
        meets_story_requirement(troop["chars"][inst_id], condition)
        for _, condition in story["unlockParam"]
    ):
        return None, "handbook_story_requirement"

    rewards = []
    for _, item in story["rewardItem"]:
        grant_mission_reward(player_data, item, rewards)
    if char_id not in addons:
        addons[char_id] = {}
    if "story" not in addons[char_id]:
        addons[char_id]["story"] = {}
    addons[char_id]["story"][story_id] = {"fts": timestamp, "rts": timestamp}
    award_story_medals(player_data, {(char_id, story_id): timestamp}, timestamp)
    return rewards, None
