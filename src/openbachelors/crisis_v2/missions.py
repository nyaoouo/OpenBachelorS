from . import classic
from .season import (
    crisis_catalog,
    crisis_map_progress,
    refresh_opening_crisis,
)
from ..mission.missions import grant_mission_reward
from ..medals.crisis_v2 import judge_crisis_medals
from ..util.faketime import faketime


CLAIMABLE = 1
CLAIMED = 2
CRISIS_GOOD_CLAIMS = "opening_crisis_claimed_goods"
# Torappu.CrisisV2MissionType stores these members as 0, 1 and 2.
MISSION_TYPES = ("RUNEPACK", "CHALLENGE", "TREASURE")
MISSION_FIELDS = {
    "RUNEPACK": ("bagDataMap", "runePack"),
    "CHALLENGE": ("challengeNodeDataMap", "challenge"),
    "TREASURE": ("rewardNodeDataMap", "reward"),
}


def _meets_keypoint(rule, attempt):
    if rule["missionType"] == "PassWithDimScore":
        dimensions, minimum = rule["missionParamList"].copy()
        score = sum(attempt["score"][int(index)] for index in dimensions.split(";"))
        return score >= int(minimum)
    if rule["missionType"] == "PassWithRunes":
        selected = set(attempt["runeSlots"])
        return len(selected.intersection(rule["slotIdList"].copy())) >= rule["requiredSlotCount"]
    return False


def _mark_claimable(bucket, mission_id):
    if mission_id not in bucket or bucket[mission_id] == 0:
        bucket[mission_id] = CLAIMABLE


def record_opening_crisis_missions(catalog, progress, attempt):
    map_data = catalog["mapDetailDataMap"][attempt["mapId"]]
    for mission_id, rule in map_data["challengeNodeDataMap"]:
        if _meets_keypoint(rule, attempt):
            _mark_claimable(progress["challenge"], mission_id)

    completed_packs = set(attempt["completedPackIds"])
    for pack_id in attempt["completedPackIds"]:
        _mark_claimable(progress["runePack"], pack_id)
    for treasure_id, rule in map_data["rewardNodeDataMap"]:
        count = len(completed_packs.intersection(rule["requestBagIdList"].copy()))
        if not count:
            continue
        rewards = progress["reward"]
        if treasure_id in rewards:
            previous = rewards[treasure_id]
            if previous["state"] == CLAIMED or previous["progress"] >= count:
                continue
        rewards[treasure_id] = {
            "state": CLAIMABLE if count >= rule["requestBagCnt"] else 0,
            "progress": count,
        }


def crisis_wallet(player_data):
    return player_data["crisisV2"]["shop"]


def crisis_claimed_goods(player_data):
    extra = player_data.extra_save.save_obj
    claimed = set(extra.get(CRISIS_GOOD_CLAIMS, {}))
    if "crisisV2" not in player_data or "seasons" not in player_data["crisisV2"]:
        return claimed
    for season_id, progress in player_data["crisisV2"]["seasons"]:
        if "permanent" not in progress or "reward" not in progress["permanent"]:
            continue
        catalog = crisis_catalog(season_id)
        if catalog is None:
            continue
        rewards = progress["permanent"]["reward"]
        for map_id, stage in catalog["mapStageDataMap"]:
            if stage["stageType"] != "PERMANENT":
                continue
            detail = catalog["mapDetailDataMap"][map_id]
            for treasure_id, rule in detail["rewardNodeDataMap"]:
                if (
                    rule["goodId"]
                    and treasure_id in rewards
                    and rewards[treasure_id]["state"] == CLAIMED
                ):
                    claimed.add(rule["goodId"])
    return claimed


def grant_opening_crisis_reward(player_data, reward, items, *, good_id=None):
    if good_id and good_id in crisis_claimed_goods(player_data):
        return
    if reward["type"] == "CRS_SHOP_COIN_V2":
        wallet = crisis_wallet(player_data)
        wallet["coin"] += reward["count"]
        items.append({"type": reward["type"], "id": reward["id"], "count": reward["count"]})
    else:
        grant_mission_reward(player_data, reward, items)
    if good_id:
        player_data.extra_save.save_obj.setdefault(CRISIS_GOOD_CLAIMS, {})[good_id] = 1


def _mission_requests(map_data, requested):
    if not isinstance(requested, list):
        return None
    missions = []
    for selection in requested:
        if not isinstance(selection, dict):
            return None
        kind = selection.get("type")
        if type(kind) is int and 0 <= kind < len(MISSION_TYPES):
            kind = MISSION_TYPES[kind]
        mission_id = selection.get("id")
        if (
            not isinstance(kind, str)
            or kind not in MISSION_FIELDS
            or not isinstance(mission_id, str)
            or mission_id not in map_data[MISSION_FIELDS[kind][0]]
        ):
            return None
        missions.append((kind, mission_id))
    return missions


def claim_opening_crisis_missions(player_data, request):
    if not isinstance(request, dict):
        return {"result": 1, "error": "invalid_crisis_missions"}
    catalog = refresh_opening_crisis(player_data)
    if catalog is None:
        return {"result": 1, "error": "crisis_not_open"}

    map_id = request.get("mapId")
    if not isinstance(map_id, str) or map_id not in catalog["mapDetailDataMap"]:
        return {"result": 1, "error": "unknown_crisis_map"}
    map_data = catalog["mapDetailDataMap"][map_id]
    missions = _mission_requests(map_data, request.get("missions"))
    if missions is None:
        return {"result": 1, "error": "invalid_crisis_missions"}

    progress = crisis_map_progress(player_data, catalog, map_id)
    items = []
    for kind, mission_id in missions:
        table, bucket_name = MISSION_FIELDS[kind]
        bucket = progress[bucket_name]
        if mission_id not in bucket:
            continue
        definition = map_data[table][mission_id]
        if kind == "TREASURE":
            node = bucket[mission_id]
            if node["state"] != CLAIMABLE:
                continue
            grant_opening_crisis_reward(
                player_data, definition["reward"], items, good_id=definition["goodId"]
            )
            node["state"] = CLAIMED
        else:
            if bucket[mission_id] != CLAIMABLE:
                continue
            if kind == "CHALLENGE":
                for _, item in definition["rewardList"]:
                    grant_opening_crisis_reward(player_data, item["reward"], items)
            else:
                for _, reward in definition["slotPackRewards"]:
                    grant_opening_crisis_reward(player_data, reward, items)
            bucket[mission_id] = CLAIMED
    if classic.is_classic(map_id):
        classic.project_progress(player_data, player_data.extra_save.save_obj[classic.CLASSIC_MAP])
    else:
        judge_crisis_medals(player_data, int(faketime()))
    return {"rewards": items}
