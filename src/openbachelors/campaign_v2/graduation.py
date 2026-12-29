"""campaign_v2 剿灭作战: its graduation."""
from ..const.filepath import CAMPAIGN_TABLE
from ..graduation import Graduation, keep_unique
from ..quest.stage import has_cleared_opening_stage
from ..util.const_json_loader import const_json_loader
from .battle import (
    CAMPAIGN_MISSION_CLAIMED,
    ensure_opening_campaign_instance,
    pass_opening_campaign_stage,
    refresh_opening_campaign,
)


def _opened(player_data):
    stage_id = const_json_loader[CAMPAIGN_TABLE]["campaignConstTable"]["systemPreposedStage"]
    return has_cleared_opening_stage(player_data, stage_id)


def _campaign(player_data, timestamp):
    config = const_json_loader[CAMPAIGN_TABLE]
    campaign = player_data["campaignsV2"]
    rotations = [row for _, row in config["campaignRotateStageOpenTimes"]]
    unreleased = {row["stageId"] for row in rotations if row["startTs"] > timestamp}
    unreleased -= {row["stageId"] for row in rotations if row["startTs"] <= timestamp}
    for stage_id, stage in config["campaigns"]:
        if stage_id in unreleased:
            continue
        ladders = stage["breakLadders"]
        instance = ensure_opening_campaign_instance(campaign, stage_id, stage)
        kills, top = instance["maxKills"], ladders[len(ladders) - 1]["killCnt"]
        status = instance["rewardStatus"].copy()
        status += [0] * (len(ladders) - len(status))
        for index, (_, ladder) in enumerate(ladders):
            # A row the kills already reach stays claimable.
            if not status[index] and kills < ladder["killCnt"]:
                keep_unique(player_data, [reward for _, reward in ladder["rewards"]], timestamp)
                status[index] = 1
        if status != instance["rewardStatus"].copy():
            instance["rewardStatus"] = status
        if kills < top:
            instance["maxKills"] = top
        sweep = campaign["sweepMaxKills"]
        if stage_id not in sweep or sweep[stage_id] < top:
            sweep[stage_id] = top
        pass_opening_campaign_stage(player_data, stage_id)
    held = campaign["missions"].copy() if "missions" in campaign else {}
    claimed = {
        mission_id: CAMPAIGN_MISSION_CLAIMED
        for mission_id, _ in config["campaignMissions"] if not held.get(mission_id)
    }
    if claimed:
        campaign["missions"] = {**held, **claimed}
    refresh_opening_campaign(player_data, timestamp, reconcile_medals=False)


ENTRY = Graduation(
    id="campaign_v2",
    name="剿灭作战",
    opened=_opened,
    graduated=_campaign,
)
