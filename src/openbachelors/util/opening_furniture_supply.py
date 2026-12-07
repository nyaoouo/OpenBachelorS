from itertools import chain

from ..const.filepath import (
    BUILDING_DATA, CRISIS_V2_TABLE, RETRO_TABLE, ROGUELIKE_TOPIC_TABLE, STAGE_TABLE,
    STORY_REVIEW_META_TABLE, STORY_REVIEW_TABLE, VERSION_JSON, ZONE_TABLE,
)
from .const_json_loader import const_json_loader
from .opening_building import dormitory_starter_furniture_ids
from .opening_content_progress import opening_content_furniture_rewards
from .opening_crisis import opening_crisis_catalog
from .opening_crisis_shop import CRISIS_SHOP_DATA
from .opening_drops import DROP_BANDS, DROP_CHANNELS
from .opening_handbook import team_collection_rewards
from .opening_mission import ITEM_TABLE, mainline_outfit_mission_groups
from .opening_quest import COMPLETE, first_battle_rewards, opening_stage_requirements
from .opening_retro import (
    MAINLINE_RETRO_TYPE, RETRO_UNLOCK_STAGE, opening_retro_reward_supported, opening_retro_stars,
)
from .opening_shop_bundles import bundle_furniture_items, bundle_goods, bundle_on_sale
from .opening_template import OPENING_STAGE_ID


FURNITURE_REWARD_TYPES = {"FURN", "UNI_COLLECTION"}


def reachable_permanent_stages(timestamp):
    stage_table = const_json_loader[STAGE_TABLE]
    zone_table = const_json_loader[ZONE_TABLE]
    retro = const_json_loader[RETRO_TABLE]
    stages = stage_table["stages"]
    acts = retro["retroActList"]
    zones = {
        zone_id for zone_id, act_id in retro["zoneToRetro"]
        if act_id in acts and acts[act_id]["startTime"] <= timestamp
        and acts[act_id]["customActType"] != MAINLINE_RETRO_TYPE
    }
    candidates = {}
    for stage_id, stage in stages:
        if stage["stageType"] == "ACTIVITY":
            continue
        conditions = opening_stage_requirements(stage_id, stage, stage_table, zone_table)
        if conditions:
            candidates[stage_id] = (stage, conditions)
    for stage_id, stage in retro["stageList"]:
        if stage_id in stages and stage["zoneId"] in zones and stage["code"] != "IS-QT":
            conditions = [((RETRO_UNLOCK_STAGE,), "PASS")]
            conditions.extend(
                ((row["stageId"],), row["completeState"])
                for _, row in stage["unlockCondition"]
            )
            candidates[stage_id] = (stage, conditions)

    reachable = {OPENING_STAGE_ID: stages[OPENING_STAGE_ID]} if OPENING_STAGE_ID in stages else {}
    while ready := [
        stage_id for stage_id, (_, conditions) in candidates.items()
        if all(any(predecessor in reachable for predecessor in alternatives)
               for alternatives, _ in conditions)
    ]:
        for stage_id in ready:
            reachable[stage_id] = candidates.pop(stage_id)[0]
    return reachable


def _retro_rewards(timestamp, reachable):
    if RETRO_UNLOCK_STAGE not in reachable:
        return
    retro = const_json_loader[RETRO_TABLE]
    zones = const_json_loader[ZONE_TABLE]
    mainline = zones["mainlineAdditionInfo"]
    mainline_blocks = set()
    for zone_id, zone in mainline:
        predecessor = zone["preposedZoneId"]
        retro_zone = zones["zones"][zone_id]["bindMainlineRetroZoneId"]
        if predecessor and retro_zone and retro_zone in retro["zoneToRetro"] and (
            predecessor in mainline and mainline[predecessor]["endStageId"] in reachable
        ):
            mainline_blocks.add(retro["zoneToRetro"][retro_zone])

    acts = retro["retroActList"]
    for retro_id, trail in retro["retroTrailList"]:
        if (
            retro_id not in acts or not acts[retro_id]["haveTrail"]
            or timestamp < max(acts[retro_id]["startTime"], trail["trailStartTime"])
            or (acts[retro_id]["customActType"] == MAINLINE_RETRO_TYPE and retro_id not in mainline_blocks)
        ):
            continue
        records = {
            stage_id: {"state": COMPLETE}
            for _, stage_id in trail["stageList"]
            if stage_id in reachable and stage_id in retro["stageList"]
        }
        stars = opening_retro_stars({"dungeon": {"stages": records}}, trail)
        for _, row in trail["trailRewardList"]:
            if row["starCount"] <= stars and opening_retro_reward_supported(retro_id, row):
                yield row["rewardItem"]


def _stage_rewards(reachable):
    for stage in reachable.values():
        drops = stage["stageDropInfo"]
        if not drops:
            continue
        for category in ("ONCE", "COMPLETE"):
            yield from (reward for reward in first_battle_rewards(stage, category) if reward["type"] == "FURN")
        for field in ("passRewards", "completeRewards"):
            if drops[field] is not None:
                yield from (reward for _, reward in drops[field] if reward["type"] == "FURN")
        if drops["passRewards"] is None or drops["completeRewards"] is None:
            for _, reward in drops["displayDetailRewards"] or ():
                if (
                    reward["type"] == "FURN" and reward["dropType"] in DROP_CHANNELS
                    and (reward["occPercent"] == "ALWAYS" or reward["occPercent"] in DROP_BANDS)
                ):
                    yield {"type": "FURN", "id": reward["id"], "count": 1}


def _mission_rewards(reachable):
    for _, rules in mainline_outfit_mission_groups():
        for rule in rules:
            if rule["template"] == "CompleteAnyStage" and any(
                stage_id in reachable for stage_id in rule["param"][1].split("^")
            ):
                yield from (reward for _, reward in rule["rewards"] or () if reward["type"] == "FURN")


def _story_review_rewards(timestamp):
    story_groups = const_json_loader[STORY_REVIEW_TABLE]
    trials = const_json_loader[STORY_REVIEW_META_TABLE]["miniActTrialData"]["miniActTrialDataMap"]
    for group_id, story_group in story_groups:
        if story_group["startTime"] > timestamp:
            continue
        stories = [row for _, row in story_group["infoUnlockDatas"] if row["storyCanShow"]]
        accessible = sum(row["unLockType"] == "USE_ITEM" and row["costItemId"] == "STORY_REVIEW_COIN"
                         for row in stories)
        if accessible and accessible == len(stories) and story_group["rewards"]:
            yield from story_group["rewards"].copy()
        if group_id in trials and trials[group_id]["rewardStartTime"] <= timestamp:
            for _, row in trials[group_id]["rewardList"]:
                if row["targetStoryCount"] <= accessible:
                    yield row["item"]


def _bundle_rewards(timestamp):
    for _, good in bundle_goods().values():
        if (
            good["currencyUnit"] in {"CASH", "DIAMOND"} and good["availCount"] != 0
            and (good["currencyUnit"] != "CASH" or type(good.get("storeId")) is int)
            and not good.get("carouselWindow") and good.get("endDateTime", -1) < 0
            and bundle_on_sale(good, timestamp)
        ):
            yield from good["items"]


def _crisis_rewards(timestamp, reachable):
    version = const_json_loader[VERSION_JSON]
    selected = version["crisis_v2_season"] if "crisis_v2_season" in version else None
    table = const_json_loader[CRISIS_V2_TABLE]
    if table["constData"]["stageId"] not in reachable or opening_crisis_catalog(selected) is None:
        return
    seasons = table["seasonInfoDataMap"]
    for _, offer in const_json_loader[CRISIS_SHOP_DATA]["permanent"]:
        season_id = offer["seasonId"]
        catalog = opening_crisis_catalog(season_id)
        if catalog is None or timestamp <= seasons[season_id]["endTs"] or offer["limit"] == 0:
            continue
        maps = catalog["mapDetailDataMap"]
        if offer["mapId"] not in maps:
            continue
        rewards = maps[offer["mapId"]]["rewardNodeDataMap"]
        treasure_id = offer["treasureId"]
        if treasure_id in rewards and rewards[treasure_id]["goodId"] == offer["goodId"]:
            yield rewards[treasure_id]["reward"]


def _chapter_record_rewards(reachable):
    # claim_opening_chapter_records pays these; a stage with a ZoneRecordMissionData entry also needs
    # mainline.additionalMission progress, which no route writes, so its record is unclaimable.
    table = const_json_loader[ZONE_TABLE]
    missions = table["zoneMetaData"]["ZoneRecordMissionData"]
    for zone_id, registered_ids in table["zoneRecordRewardData"]:
        registered = {stage_id for _, stage_id in registered_ids}
        for _, record in table["zoneRecordGroupedData"][zone_id]["records"]:
            for _, row in record["rewards"]:
                stage_id = row["bindStageId"]
                if stage_id in registered and stage_id in reachable and stage_id not in missions:
                    yield from (reward for _, reward in row["recordReward"] or ())


def _recal_rune_rewards(timestamp, reachable):
    data = const_json_loader[CRISIS_V2_TABLE]["recalRuneData"]
    if not any(stage_id in reachable for _, stage_id in data["constData"]["unlockLevelIds"]):
        return
    for _, season in data["seasons"]:
        if season["startTs"] <= timestamp:
            yield season["juniorReward"]


def _roguelike_milestone_rewards(timestamp):
    # claim_opening_roguelike_rewards pays every milestone of every theme in the topic table.
    table = const_json_loader[ROGUELIKE_TOPIC_TABLE]
    topics = table["topics"]
    for theme_id, theme in table["details"]:
        if theme_id in topics and topics[theme_id]["startTime"] > timestamp:
            continue
        for _, milestone in theme["milestones"]:
            yield {"type": milestone["itemType"], "id": milestone["itemID"], "count": milestone["itemCount"]}


def permanent_furniture_ids(timestamp):
    custom = const_json_loader[BUILDING_DATA]["customData"]
    furniture = custom["furnitures"]
    themes = custom["themes"]
    items = {
        furniture_id for _, furniture_id in themes["furniM_set_basicRoom"]["furnitures"]
        if furniture_id in furniture and furniture[furniture_id]["quantity"] > 0
    } if "furniM_set_basicRoom" in themes else set()
    items.update(dormitory_starter_furniture_ids())
    reachable = reachable_permanent_stages(timestamp)
    # Timed activity rewards remain limited even when the activity is reopened locally.
    rewards = chain(
        _retro_rewards(timestamp, reachable), _stage_rewards(reachable), _mission_rewards(reachable),
        _story_review_rewards(timestamp), _bundle_rewards(timestamp), _crisis_rewards(timestamp, reachable),
        _chapter_record_rewards(reachable), _recal_rune_rewards(timestamp, reachable), _roguelike_milestone_rewards(timestamp),
        (row["item"] for _, row in team_collection_rewards()), opening_content_furniture_rewards(timestamp),
    )
    collections = const_json_loader[ITEM_TABLE]["uniCollectionInfo"]
    for reward in rewards:
        kind = reward["type"]
        if kind not in FURNITURE_REWARD_TYPES or reward["count"] <= 0:
            continue
        if kind == "UNI_COLLECTION" and reward["id"] not in collections:
            continue
        items.update(
            row["id"] for row in bundle_furniture_items(reward)
            if row["type"] == "FURN" and row["count"] > 0 and row["id"] in furniture
        )
    return items
