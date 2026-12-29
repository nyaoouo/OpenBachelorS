"""Story review and story flags at graduation."""
from .review import story_group_visible
from ..const.filepath import STORY_REVIEW_META_TABLE, STORY_REVIEW_TABLE, STORY_TABLE
from ..graduation import Graduation, keep_unique
from ..util.const_json_loader import const_json_loader


def _read_stories(player_data, timestamp):
    flags = player_data["status"]["flags"]
    for story_id, story in const_json_loader[STORY_TABLE]:
        # Guides are skipped with the missions.
        if story_id.startswith("obt/guide/") or (story_id in flags and flags[story_id]):
            continue
        flags[story_id] = 1
        keep_unique(player_data, [reward for _, reward in story["completedRewards"] or ()], timestamp)


def _unlock_group(player_data, group_id, group, trial, timestamp):
    groups = player_data["storyreview"]["groups"]
    if group_id not in groups:
        groups[group_id] = {"rts": -1, "stories": [], "trailRewards": []}
    row = groups[group_id]
    stories = row["stories"].copy()
    by_id = {entry["id"]: entry for entry in stories}
    showable = [story["storyId"] for _, story in group["infoUnlockDatas"] if story["storyCanShow"]]
    # Rewards are judged before the stories open: a reached one stays claimable, the others count as taken.
    complete = all(story_id in by_id and by_id[story_id]["uts"] > 0 for story_id in showable)
    if row["rts"] <= 0 and not (group["rewards"] and complete):
        keep_unique(player_data, [reward for _, reward in group["rewards"] or ()], timestamp)
        row["rts"] = timestamp
    if trial is not None:
        claimed = row["trailRewards"].copy()
        for _, reward in trial["rewardList"]:
            if reward["trialRewardId"] not in claimed and len(stories) < reward["targetStoryCount"]:
                keep_unique(player_data, [reward["item"]], timestamp)
                claimed.append(reward["trialRewardId"])
        row["trailRewards"] = claimed
    for story_id in showable:
        if story_id not in by_id:
            stories.append({"id": story_id, "uts": timestamp, "rc": 1})
            continue
        entry = by_id[story_id]
        if entry["uts"] <= 0:
            entry["uts"] = timestamp
        entry["rc"] = max(entry["rc"], 1)
    row["stories"] = stories


def _story_review(player_data, timestamp):
    _read_stories(player_data, timestamp)
    trials = const_json_loader[STORY_REVIEW_META_TABLE]["miniActTrialData"]["miniActTrialDataMap"]
    for group_id, group in const_json_loader[STORY_REVIEW_TABLE]:
        if story_group_visible(group, timestamp):
            trial = trials[group_id] if group_id in trials else None
            _unlock_group(player_data, group_id, group, trial, timestamp)


ENTRY = Graduation(
    id="storyreview",
    name="剧情回顾",
    graduated=_story_review,
)
