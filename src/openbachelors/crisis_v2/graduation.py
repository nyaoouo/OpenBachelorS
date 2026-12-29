"""危机合约 (crisis_v2) at graduation: the records of every playable season."""
from ..const.filepath import CRISIS_V2_TABLE
from ..graduation import Graduation, keep_unique
from ..quest.stage import has_cleared_opening_stage
from ..util.const_json_loader import const_json_loader
from .missions import CLAIMABLE, CLAIMED
from .score import score_opening_crisis_selection
from .season import (
    CRISIS_BEST_SNAPSHOTS, crisis_catalog, crisis_open_rotations, initialize_opening_crisis_season,
    refresh_opening_crisis,
)


def _opened(player_data):
    return has_cleared_opening_stage(player_data, const_json_loader[CRISIS_V2_TABLE]["constData"]["stageId"])


def _best_score(catalog, map_id):
    """The score with every indicator, and of exclusive ones the highest."""
    detail = catalog["mapDetailDataMap"][map_id]
    selection, groups = [], {}
    for node_id, node in detail["nodeDataMap"]:
        if node["nodeType"] != "NORMAL":
            continue
        group = node["mutualExclusionGroup"]
        score = detail["runeDataMap"][node["runeId"]]["score"]
        if group is None:
            selection.append(node_id)
        elif group not in groups or score > groups[group][0]:
            groups[group] = score, node_id
    return score_opening_crisis_selection(
        catalog, map_id, selection + [node_id for _, node_id in groups.values()],
        unlocked_keypoints=[key for key, _ in detail["challengeNodeDataMap"]],
        completed_rotation_maps=crisis_open_rotations(catalog),
    )["score"]


def _finish_missions(player_data, detail, progress, timestamp):
    """Missions not reached yet count as claimed; reached ones stay claimable."""
    missions = (
        ("challengeNodeDataMap", "challenge", lambda rule: [row["reward"] for _, row in rule["rewardList"]]),
        ("bagDataMap", "runePack", lambda rule: [reward for _, reward in rule["slotPackRewards"]]),
    )
    for table, bucket, rewards in missions:
        for mission_id, rule in detail[table]:
            if mission_id not in progress[bucket] or progress[bucket][mission_id] < CLAIMABLE:
                keep_unique(player_data, [reward.copy() for reward in rewards(rule)], timestamp)
                progress[bucket][mission_id] = CLAIMED
    for treasure_id, rule in detail["rewardNodeDataMap"]:
        rows = progress["reward"]
        if treasure_id not in rows or rows[treasure_id]["state"] < CLAIMABLE:
            keep_unique(player_data, [rule["reward"].copy()], timestamp)
            rows[treasure_id] = {"state": CLAIMED, "progress": rule["requestBagCnt"]}


def _finish_map(player_data, catalog, map_id, progress, permanent, timestamp):
    """Raise the record of one map; tells whether the scores of the main map changed."""
    detail = catalog["mapDetailDataMap"][map_id]
    if progress["state"] < 1:
        progress["state"] = 1
    for node_id, node in detail["nodeDataMap"]:
        if node["nodeType"] == "NORMAL":
            bucket = progress["exRunes" if node_id in detail["dailyRuneUnlcokDataMap"] else "rune"]
            if node_id not in bucket or bucket[node_id] < 3:
                bucket[node_id] = 3
    _finish_missions(player_data, detail, progress, timestamp)

    best = _best_score(catalog, map_id)
    changed = False
    total = progress["scoreTotal"].copy()
    raised = [max(own, score) for own, score in zip(total, best)]
    if raised != total:
        progress["scoreTotal"] = raised
        changed = True
    if not permanent:
        return False
    comments = progress["comment"].copy()
    missing = [key for key, _ in detail["commentDataMap"] if key not in comments]
    if missing:
        progress["comment"] = comments + missing
    snapshots = player_data.extra_save.save_obj.get(CRISIS_BEST_SNAPSHOTS, {}).get(catalog["seasonId"], {})
    # A best run of the player's own keeps its score, or the squad saved with it would no longer be shown.
    if map_id not in snapshots and sum(progress["scoreSingle"].copy()) < sum(best):
        progress["scoreSingle"] = best
        changed = True
    return changed


def _graduate(player_data, timestamp):
    refresh_opening_crisis(player_data)
    for season_id, _ in const_json_loader[CRISIS_V2_TABLE]["seasonInfoDataMap"]:
        catalog = crisis_catalog(season_id)
        if catalog is None:
            continue
        initialize_opening_crisis_season(player_data, catalog)
        crisis = player_data["crisisV2"]
        season = crisis["seasons"][season_id]
        for map_id, stage in catalog["mapStageDataMap"]:
            permanent = stage["stageType"] == "PERMANENT"
            progress = season["permanent"] if permanent else season["temporary"][map_id]
            if _finish_map(player_data, catalog, map_id, progress, permanent, timestamp):
                # The client drops its cached best run only when this marker moves.
                if crisis["newRecordTs"] < timestamp:
                    crisis["newRecordTs"] = timestamp


ENTRY = Graduation(
    id="crisis_v2",
    name="危机合约",
    note="已有的编队记录和更高的分数不变。",
    opened=_opened,
    graduated=_graduate,
)
