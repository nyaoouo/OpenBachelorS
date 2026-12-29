from ..const.filepath import STAGE_TABLE
from ..graduation import keep_unique
from ..util.const_json_loader import const_json_loader
from ..mission.missions import grant_mission_reward


# Client enum PlayerSixStarMilestoneState (CN 2.8.01); only REWARD milestones are stored.
MILESTONE_FINISH = 1
MILESTONE_CONFIRMED = 2


def _stage_group_id(stage_table, stage_id):
    for group_id, group in stage_table["sixStarMilestoneInfo"]:
        if any(member == stage_id for _, member in group["stageIdList"]):
            return group_id
    return None


def _reward_milestones(group):
    return {
        milestone["id"]: milestone
        for _, milestone in group["milestoneDataList"]
        if milestone["rewardType"] == "REWARD"
    }


def six_star_normal_stage(stage_config):
    stage_table = const_json_loader[STAGE_TABLE]
    configs = stage_table["stages"]
    for normal_id, _ in stage_table["sixStarCompatibleInfo"]:
        if normal_id in configs and configs[normal_id]["sixStarStageId"] == stage_config["stageId"]:
            return configs[normal_id]
    return None


def parse_six_star_tags(request_json):
    """Rune ids the client sends in Advance mode; None when the request carries none."""
    extra = request_json.get("extra")
    six_star = extra.get("sixStar") if isinstance(extra, dict) else None
    tags = six_star.get("tags") if isinstance(six_star, dict) else None
    if isinstance(tags, list) and tags and all(isinstance(tag, str) for tag in tags):
        return tags
    return None


def finished_rune_levels(stage_config, tags):
    """Rune groups completed by a clear: 0 when a tag is foreign, doubled or skips a level."""
    groups = [
        {tag for _, tag in stage_config[field]}
        for field in ("advancedRuneIdList1", "advancedRuneIdList2")
    ]
    hits = [sum(tag in group for tag in tags) for group in groups]
    if sum(hits) != len(tags) or any(hit > 1 for hit in hits):
        return 0
    finished = sum(hits)
    return finished if hits == [1] * finished + [0] * (len(hits) - finished) else 0


def score_six_star_clear(player_data, stage_config, tags):
    """Raises the stage's tagFinish to the runes used and re-derives the group point; None for an unscorable clear."""
    stage_table = const_json_loader[STAGE_TABLE]
    stage_id = stage_config["stageId"]
    group_id = _stage_group_id(stage_table, stage_id)
    finished = finished_rune_levels(stage_config, tags) if group_id is not None else 0
    if not finished:
        return None

    six_star = player_data["dungeon"]["sixStar"]
    records = six_star["stages"]
    if stage_id not in records:
        records[stage_id] = {"tagFinish": 0, "tagSelected": []}
    groups = six_star["groups"]
    if group_id not in groups:
        groups[group_id] = {"point": 0, "rewards": {}}
    group = groups[group_id]
    before = group["point"]
    if records[stage_id]["tagFinish"] < finished:
        records[stage_id]["tagFinish"] = finished
    # The client reads a group's point as the sum of its stages' tagFinish (stage rank = point delta).
    after = sum(
        records[member]["tagFinish"]
        for _, member in stage_table["sixStarMilestoneInfo"][group_id]["stageIdList"]
        if member in records
    )
    group["point"] = after
    rewards = group["rewards"]
    for milestone_id, milestone in _reward_milestones(stage_table["sixStarMilestoneInfo"][group_id]).items():
        if milestone["nodePoint"] <= after and (
            milestone_id not in rewards or rewards[milestone_id]["state"] < MILESTONE_FINISH
        ):
            rewards[milestone_id] = {"state": MILESTONE_FINISH}
    return {"groupId": group_id, "before": before, "after": after}


def finish_six_star_stages(player_data, configs, timestamp):
    """Finish both rune levels of the stages at graduation; milestones reached only now count as taken."""
    from .stage import unlock_six_star_stage

    six_star = player_data["dungeon"]["sixStar"]
    before = {group_id: group["point"] for group_id, group in six_star["groups"]}
    scored = set()
    for config in configs:
        unlock_six_star_stage(player_data, config["stageId"])
        groups = (config[field] for field in ("advancedRuneIdList1", "advancedRuneIdList2"))
        tags = [next(iter(group))[1] for group in groups if group]
        if result := score_six_star_clear(player_data, config, tags):
            scored.add(result["groupId"])
    for group_id in sorted(scored):
        rewards = six_star["groups"][group_id]["rewards"]
        milestones = _reward_milestones(const_json_loader[STAGE_TABLE]["sixStarMilestoneInfo"][group_id])
        for reward_id, milestone in milestones.items():
            point = before[group_id] if group_id in before else 0
            if reward_id in rewards and point < milestone["nodePoint"]:
                keep_unique(player_data, [reward for _, reward in milestone["rewardList"]], timestamp)
                rewards[reward_id] = {"state": MILESTONE_CONFIRMED}


def confirm_six_star_rewards(player_data, group_id, reward_ids):
    """Pays the listed REWARD milestones; None, with no state change, if any id is not claimable."""
    stage_table = const_json_loader[STAGE_TABLE]
    milestone_info = stage_table["sixStarMilestoneInfo"]
    groups = player_data["dungeon"]["sixStar"]["groups"]
    if (
        not isinstance(group_id, str) or group_id not in milestone_info or group_id not in groups
        or not isinstance(reward_ids, list) or not reward_ids
        or not all(isinstance(reward_id, str) for reward_id in reward_ids)
        or len(set(reward_ids)) != len(reward_ids)
    ):
        return None
    milestones = _reward_milestones(milestone_info[group_id])
    group = groups[group_id]
    rewards = group["rewards"]
    for reward_id in reward_ids:
        if (
            reward_id not in milestones or group["point"] < milestones[reward_id]["nodePoint"]
            or (reward_id in rewards and rewards[reward_id]["state"] >= MILESTONE_CONFIRMED)
        ):
            return None

    items = []
    for reward_id in reward_ids:
        for _, reward in milestones[reward_id]["rewardList"]:
            grant_mission_reward(player_data, reward, items)
        rewards[reward_id] = {"state": MILESTONE_CONFIRMED}
    return items


def unlock_six_star_fog(player_data, stage_id):
    """Opens a fog-locked hard stage whose point and preceding stage allow it; returns an error text or None."""
    from .stage import (
        PASSED,
        has_cleared_opening_stage,
        six_star_milestone_gates,
        unlock_opening_stages,
    )

    stage_table = const_json_loader[STAGE_TABLE]
    gates = six_star_milestone_gates(stage_table)
    if not isinstance(stage_id, str) or stage_id not in gates:
        return "Stage fog is unavailable"
    fog = next((
        row for _, row in stage_table["stageFogInfo"]
        if row["stageId"] == stage_id and row["stageButtonInFogRenderType"] == "SHOW_WITH_FOG_SIX_STAR"
    ), None)
    if fog is None:
        return "Stage fog is unavailable"
    if stage_id in player_data["dungeon"]["stages"]:
        return None
    group_id, node_point = gates[stage_id]
    groups = player_data["dungeon"]["sixStar"]["groups"]
    if group_id not in groups or groups[group_id]["point"] < node_point:
        return "Six-star score is too low"
    preposed = fog["preposedStageId"]
    if preposed is not None and not has_cleared_opening_stage(player_data, preposed, PASSED):
        return "The preceding stage is not cleared"
    unlock_opening_stages(player_data, advance_main_progress=False)
    return None if stage_id in player_data["dungeon"]["stages"] else "Stage fog is unavailable"
