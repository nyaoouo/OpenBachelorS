from ..const.filepath import STAGE_TABLE, ZONE_TABLE
from ..util.const_json_loader import const_json_loader
from ..util.faketime import faketime
from ..mission.missions import grant_mission_reward
from .stage import has_cleared_opening_stage


# The Chapter 12 release notice opens permit acquisition at 16:00 UTC+8.
LOGISTICS_PERMIT_AWARD_START = 1_680_768_000


def _reward_available(player_data, mainline, stage_id, missions):
    if stage_id not in missions:
        return has_cleared_opening_stage(player_data, stage_id)
    if "additionalMission" not in mainline:
        return False
    progress = mainline["additionalMission"]
    return stage_id in progress and progress[stage_id]["state"] > 0


def _grant_record_reward(player_data, reward, items, timestamp):
    item_id, kind = reward["id"], reward["type"]
    if kind == "LIMITED_BUFF":
        event = const_json_loader[STAGE_TABLE]["overrideDropInfo"][item_id]
        start_ts = event["startTs"]
        if item_id == "Logistics_Special_Permit":
            start_ts = max(start_ts, LOGISTICS_PERMIT_AWARD_START)
        if start_ts <= timestamp <= event["endTs"]:
            stock = player_data["limitedBuff"]["inventory"]
            if item_id not in stock:
                stock[item_id] = {"ts": event["endTs"], "count": 0}
            stock[item_id]["count"] += reward["count"]
            items.append(reward.copy())
    else:
        grant_mission_reward(player_data, reward, items)


def claim_opening_chapter_records(player_data, stage_ids):
    table = const_json_loader[ZONE_TABLE]
    missions = table["zoneMetaData"]["ZoneRecordMissionData"]
    mainline = player_data["mainline"]
    claimed = mainline["record"]
    stage_rewards = {}
    wanted = set(stage_ids)
    for zone_id, registered_ids in table["zoneRecordRewardData"]:
        registered = {stage_id for _, stage_id in registered_ids}
        if wanted.isdisjoint(registered):
            continue
        for _, record in table["zoneRecordGroupedData"][zone_id]["records"]:
            for _, row in record["rewards"]:
                stage_id = row["bindStageId"]
                if stage_id in wanted and stage_id in registered and row["recordReward"]:
                    stage_rewards[stage_id] = row["recordReward"]

    eligible = [
        stage_id for stage_id in dict.fromkeys(stage_ids)
        if stage_id in stage_rewards and stage_id not in claimed
        and _reward_available(player_data, mainline, stage_id, missions)
    ]
    if not eligible:
        return None

    timestamp = int(faketime())
    items = []
    for stage_id in eligible:
        for _, reward in stage_rewards[stage_id]:
            _grant_record_reward(player_data, reward, items, timestamp)
        claimed[stage_id] = 1
    return items
