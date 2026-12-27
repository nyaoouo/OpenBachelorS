"""经典赛季的地图: a map of the seasons before crisis_v2, as an extra rotating map of the open season.

The client has no page of the classic system any more, so the map is laid out on the current one.
Its list of rotating maps shows five rows and does not scroll, so one classic map is open at a time.
"""
from functools import cache

from ..const.filepath import CRISIS_TABLE
from ..modes.season_choice import season_choice
from ..util.const_json_loader import ConstJson, const_json_loader


CLASSIC_MAPS = "data/crisis_v1_maps.json"
CLASSIC_MAP = "opening_classic_map"
CLASSIC_ARCHIVE = "opening_classic_archive"
# The six score dimensions; a contract belongs to one by its id.
DIMENSIONS = {"enemy": 0, "char": 1, "global": 2, "level": 2}
DIMENSION_NAMES = ("敌方", "我方", "全局", "—", "—", "—")
SELECTOR = {
    "professionMask": 0, "buildableMask": 0, "playerSideMask": 0, "charIdFilter": None, "charIdExcludeFilter": None,
    "enemyIdFilter": None, "enemyIdExcludeFilter": None, "enemyLevelTypeFilter": None,
    "enemyActionHiddenGroupFilter": None, "skillIdFilter": None, "tileKeyFilter": None, "groupTagFilter": None,
    "filterTagFilter": None, "filterTagExcludeFilter": None, "subProfessionExcludeFilter": None,
    "mapTagFilter": None, "heightTypeMask": 3,
}
# Distances of the official maps: a start node, its exclusive group beside it, two of these in a row.
VIEW_WIDTH, COLUMNS, TOP, LINE = 885, (60, 480), -195, 135
FIRST, STEP = 105, 75


def _rune(rune):
    return {
        "key": rune["key"], "selector": SELECTOR | rune.get("selector", {}),
        "blackboard": [
            {"key": key, "valueStr" if isinstance(value, str) else "value": value}
            for key, value in rune["blackboard"].items()
        ],
    }


def _dimension(contract):
    return DIMENSIONS[contract["id"].split("_")[0]]


def _node(kind, adjacent, rune_id=None, group=None):
    return {
        "runeId": rune_id, "slotPackId": None, "nodeType": kind, "mutualExclusionGroup": group,
        "adjacentNodeList": adjacent,
    }


def _map_detail(definition):
    """Every group of exclusive contracts hangs on a start node of its own, so all combinations can be chosen."""
    nodes, runes, exclusions, relations = {}, {}, {}, {}
    positions, boxes, roads = {}, {}, {}
    sort_id = 0
    for index, contracts in enumerate(definition["contracts"]):
        left, y = COLUMNS[index % 2], TOP - LINE * (index // 2)
        start, group = f"start_{index}", f"group_{index}" if len(contracts) > 1 else None
        nodes[start] = _node("START", [contract["id"] for contract in contracts])
        positions[start] = {"position": {"x": left, "y": y}}
        for column, contract in enumerate(contracts):
            rune_id, sort_id = contract["id"], sort_id + 1
            nodes[rune_id] = _node("NORMAL", [start], rune_id, group)
            positions[rune_id] = {"position": {"x": left + FIRST + STEP * column, "y": y}}
            road = f"road_{rune_id}"
            relations[road] = {"start": {"type": "NODE", "id": start}, "end": {"type": "NODE", "id": rune_id}}
            roads[road] = {
                "id": road, "centerPos": {"x": left + 30, "y": y}, "size": {"x": 69, "y": 9},
                "startPos": {"x": -30, "y": 0}, "endPos": {"x": 30, "y": 0}, "inflectionList": [],
            }
            runes[rune_id] = {
                "runeId": rune_id, "runeGroupId": None, "runeIcon": contract["icon"], "runeName": contract["name"],
                "score": contract["level"], "dimension": _dimension(contract), "sortId": sort_id,
                "packedRune": {
                    "id": rune_id, "points": contract["level"], "mutexGroupKey": group,
                    "description": contract["description"], "runes": [_rune(rune) for rune in contract["runes"]],
                },
            }
        if group is not None:
            exclusions[group] = {"defaultSlotId": None}
            boxes[group] = {
                "id": group, "pos": {"x": left + FIRST + STEP * (len(contracts) - 1) / 2, "y": y + 7.5},
                "size": {"x": STEP * (len(contracts) - 1) + 90, "y": 105},
            }

    # Three goals fit across the map at the prototype spacing.
    y = TOP - LINE * ((len(definition["contracts"]) + 1) // 2)
    goals = {}
    for index, goal in enumerate(definition["challenges"], 1):
        column = (index - 1) % 3
        if index > 1 and not column:
            y -= LINE
        goal_id = f"keypoint_{index}"
        nodes[goal_id] = _node("KEYPOINT", [])
        positions[goal_id] = {"position": {"x": COLUMNS[0] + FIRST * 2 * (column + 1), "y": y}}
        goals[goal_id] = {
            "missionType": "PassWithDimScore", "missionParamList": ["0;1;2;3;4;5", str(goal["risk"])],
            "slotId": goal_id, "previewTitle": f"危机等级{goal['risk']}",
            "previewDesc": f"完成一次作战，同时危机等级达到{goal['risk']}", "missionSortId": 9 + index,
            "rewardList": [{"reward": reward, "isTimeLimit": False} for reward in goal["rewardList"]],
            "requiredSlotCount": 0, "slotIdList": [],
        }
    highest = [
        sum(max((c["level"] for c in contracts if _dimension(c) == dimension), default=0)
            for contracts in definition["contracts"])
        for dimension in range(6)
    ]
    return {
        "commentDataMap": {}, "challengeNodeDataMap": goals, "groupDescDataMap": {},
        "roadRelationDataMap": relations, "bagRoadDataMap": {},
        "nodeViewData": {
            "width": VIEW_WIDTH, "height": 250 - y, "bagPosMap": {}, "roadPosMap": roads, "nodePosMap": positions,
            "exclusionDataMap": boxes,
        },
        "bagViewData": None, "bagDataMap": {}, "exclusionDataMap": exclusions,
        "dimensionItemList": [
            {"desc": name, "maxScore": score or 1} for name, score in zip(DIMENSION_NAMES, highest)
        ],
        "rewardNodeDataMap": {}, "dailyRuneUnlcokDataMap": {}, "nodeDataMap": nodes, "runeDataMap": runes,
    }


def season_choices():
    names = {row["seasonId"]: row["name"] for _, row in const_json_loader[CRISIS_TABLE]["seasonInfo"]}
    return [
        {"id": map_id, "name": f"{names[row['seasonId']]} · {row['stage']['name']}", "available": True, "reason": None}
        for map_id, row in const_json_loader[CLASSIC_MAPS]
    ]


def is_classic(map_id):
    return map_id in const_json_loader[CLASSIC_MAPS]


def map_progress(player_data, map_id):
    archive = player_data.extra_save.save_obj.setdefault(CLASSIC_ARCHIVE, {})
    return archive.setdefault(map_id, {"state": 0, "rune": {}, "challenge": {}, "scoreTotal": [0] * 6})


def project_progress(player_data, map_id):
    crisis = player_data["crisisV2"]
    current = crisis["seasons"][crisis["current"]]["temporary"]
    if map_id in current:
        current[map_id] = map_progress(player_data, map_id)


def session_catalog(player_data, catalog, login):
    """Only the current season carries a client copy of the account's classic records."""
    extra = player_data.extra_save.save_obj
    if not login and CLASSIC_MAP in extra:
        return with_classic_map(catalog, extra[CLASSIC_MAP])
    extra[CLASSIC_MAP] = season_choice("crisis")
    combined = with_classic_map(catalog, extra[CLASSIC_MAP])
    for season_id, season in player_data["crisisV2"]["seasons"]:
        if "temporary" not in season:
            continue
        temporary = season["temporary"]
        for map_id, _ in const_json_loader[CLASSIC_MAPS]:
            if season_id == catalog["seasonId"] and map_id in combined["mapStageDataMap"]:
                temporary[map_id] = map_progress(player_data, map_id)
            elif map_id in temporary:
                del temporary[map_id]
    return combined


@cache
def with_classic_map(catalog, map_id):
    """A season's catalogue with a classic map behind its own."""
    if map_id not in const_json_loader[CLASSIC_MAPS]:
        return catalog
    season, definition = catalog.copy(), const_json_loader[CLASSIC_MAPS][map_id].copy()
    # The client loads the map's preview picture by its map id.
    season["mapStageDataMap"][map_id] = {
        "stageId": map_id, "mapId": map_id, "stageType": "TEMPORARY", **definition["stage"],
        "startTime": 0, "rewardEndTime": 0, "showTip": True,
    }
    season["mapDetailDataMap"][map_id] = _map_detail(definition)
    return ConstJson(season)
