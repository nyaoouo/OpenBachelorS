from .. import features
from ..const.filepath import STORY_REVIEW_TABLE
from ..util.const_json_loader import const_json_loader
from ..side_story.events import live_side_stories, side_story_activity_type, side_story_can_enter


REVIEW_STAGE_STATES = {"UNLOCKED": 0, "PLAYED": 1, "PASS": 2, "COMPLETE": 3}


def story_group_listed(group, timestamp):
    """Whether the dates of the official archive show the group."""
    return group["startShowTime"] <= timestamp and (
        group["endShowTime"] < 0 or timestamp <= group["endShowTime"]
    )


def story_group_visible(group, timestamp):
    return story_group_listed(group, timestamp) or group["startShowTime"] > timestamp and any(
        hook(group["id"]) for hook in features.FEATURES.hooks("story_group_shown")
    )


def story_stage_requirements_met(stages, story):
    requirements = story["requiredStages"]
    return bool(requirements) and all(
        rule["stageId"] in stages
        and REVIEW_STAGE_STATES[rule["minState"]] <= stages[rule["stageId"]]["state"]
        <= REVIEW_STAGE_STATES[rule["maxState"]]
        for _, rule in requirements
    )


def refresh_story_review_group(player_data, group_id, group, timestamp):
    if not story_group_visible(group, timestamp):
        return
    # A live SideStory's archive waits for its entry stage. The cheap checks run first.
    if (
        not side_story_can_enter(player_data) and side_story_activity_type(group_id) is not None
        and group_id in live_side_stories(timestamp)
    ):
        return

    groups = player_data["storyreview"]["groups"]
    stories = groups[group_id]["stories"].copy() if group_id in groups else []
    entries = {entry["id"]: entry for entry in stories}
    stages = player_data["dungeon"]["stages"]
    flags = player_data["status"]["flags"]
    changed = False
    for _, story in group["infoUnlockDatas"]:
        if not story["storyCanShow"]:
            continue
        story_id = story["storyId"]
        stored = entries.get(story_id)
        if stored is None or stored["uts"] <= 0:
            unlock_type = story["unLockType"]
            if unlock_type == "BY_START_TIME":
                unlock_ts = group["startShowTime"]
            elif unlock_type == "STAGE_CLEAR" and story_stage_requirements_met(stages, story):
                dependency = entries.get(story["storyDependence"])
                if story["storyDependence"] and (not dependency or dependency["uts"] <= 0):
                    continue
                unlock_ts = timestamp
            else:
                continue
            if stored is None:
                stored = {"id": story_id, "uts": unlock_ts, "rc": 0}
                entries[story_id] = stored
                stories.append(stored)
            else:
                stored["uts"] = unlock_ts
            changed = True
        if stored["rc"] == 0 and any(
            key in flags and flags[key] for key in (story["storyTxt"], story_id) if key
        ):
            stored["rc"] = 1
            changed = True
    if changed:
        if group_id not in groups:
            groups[group_id] = {"rts": -1, "trailRewards": []}
        groups[group_id]["stories"] = stories


def refresh_opening_story_review(player_data, timestamp, *, stage_id=None):
    for group_id, group in const_json_loader[STORY_REVIEW_TABLE]:
        if stage_id is not None and not any(
            story["unLockType"] == "STAGE_CLEAR"
            and any(rule["stageId"] == stage_id for _, rule in (story["requiredStages"] or ()))
            for _, story in group["infoUnlockDatas"]
        ):
            continue
        refresh_story_review_group(player_data, group_id, group, timestamp)
