"""经典赛季的地图: a map of the seasons before crisis_v2, as an extra rotating map of the open season.

The client has no page of the classic system any more, so the map is laid out on the current one.
Its list of rotating maps shows five rows and does not scroll, so one classic map is open at a time.
"""
from functools import cache, lru_cache
from typing import NamedTuple

from . import rune_icon
from ..const.filepath import CRISIS_TABLE
from ..modes.season_choice import season_choice
from ..util.const_json_loader import ConstJson, const_json_loader


CLASSIC_DATA = "data/crisis_v1"
CLASSIC_MAP = "opening_classic_map"
CLASSIC_ARCHIVE = "opening_classic_archive"
# The six score dimensions; a contract belongs to one by its id.
DIMENSIONS = {"enemy": 0, "char": 1, "global": 2, "level": 2, "trap": 2, "token": 2}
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
    sort_id = slot = 0
    for index, contracts in enumerate(definition["contracts"]):
        # Branched groups of five need a full row.
        wide = len(contracts) > 4
        if wide and slot % 2:
            slot += 1
        left, y = COLUMNS[slot % 2], TOP - LINE * (slot // 2)
        slot += 2 if wide else 1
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
                "runeId": rune_id, "runeGroupId": None, "runeIcon": rune_icon.classic_icon(rune_id, contract["icon"]),
                "runeName": contract["name"],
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
    y = TOP - LINE * ((slot + 1) // 2)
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


class ClassicMap(NamedTuple):
    season_id: str
    group: str
    map_id: str
    data: ConstJson


@cache
def _maps():
    """The first occurrence owns the bare key used by existing saves and settings."""
    choices = {}
    for _, season in const_json_loader[CRISIS_TABLE]["seasonInfo"]:
        season_id = season["seasonId"]
        path = f"{CLASSIC_DATA}/generated/{season_id}.json"
        if path not in const_json_loader:
            continue
        for map_id, row in const_json_loader[path]:
            key = map_id if map_id not in choices else f"{season_id}/{map_id}"
            choices[key] = ClassicMap(season_id, season["name"], map_id, row)
    return choices


def season_choices():
    from .season import classic_fits, crisis_catalog, selected_season

    catalog = crisis_catalog(selected_season())
    reason = None
    if not classic_fits(catalog):
        reason = "当前赛季已占满五行轮换行动，请先切换赛季。" if catalog else "当前没有可用的危机合约赛季。"
    return [
        {"id": key, "group": group, "name": row["stage"]["name"], "available": not reason, "reason": reason}
        for key, (_, group, _, row) in _maps().items()
    ]


def is_classic(map_id):
    return map_id in _maps()


def map_progress(player_data, key):
    archive = player_data.extra_save.save_obj.setdefault(CLASSIC_ARCHIVE, {})
    return archive.setdefault(key, {"state": 0, "rune": {}, "challenge": {}, "scoreTotal": [0] * 6})


def project_progress(player_data, key):
    if key != player_data.extra_save.save_obj.get(CLASSIC_MAP):
        return
    crisis = player_data["crisisV2"]
    current = crisis["seasons"][crisis["current"]]["temporary"]
    map_id = _maps()[key].map_id
    if map_id in current:
        current[map_id] = map_progress(player_data, key)


def session_catalog(player_data, catalog, login):
    """Only the current season carries a client copy of the account's classic records."""
    from .season import classic_fits

    extra = player_data.extra_save.save_obj
    if not login and CLASSIC_MAP in extra:
        return with_classic_map(catalog, extra[CLASSIC_MAP])
    key = season_choice("crisis") if classic_fits(catalog) else None
    extra[CLASSIC_MAP] = key
    for season_id, season in player_data["crisisV2"]["seasons"]:
        if "temporary" not in season:
            continue
        temporary = season["temporary"]
        # Assigning a dict merges keys. Clear the old variant before projecting another on the same map.
        for map_id, _ in list(temporary):
            if is_classic(map_id):
                del temporary[map_id]
    if key in _maps():
        map_id = _maps()[key].map_id
        current = player_data["crisisV2"]["seasons"][catalog["seasonId"]]
        current["temporary"][map_id] = map_progress(player_data, key)
    return with_classic_map(catalog, key)


def _definition(key):
    season_id, _, map_id, row = _maps()[key]
    shared = const_json_loader[f"{CLASSIC_DATA}/shared.json"]
    season = const_json_loader[f"{CLASSIC_DATA}/{season_id}.json"]

    def decision(name):
        return (season if name in season else shared)[name].copy()

    definition = row.copy()
    stage = definition["stage"]
    art = decision(f"map.{map_id}")
    definition["stage"] = {
        "levelId": stage["levelId"], "code": stage["code"], "name": stage["name"],
        "loadingPicId": art["loadingPicId"], "description": stage["description"],
        "picId": art["picId"], "logoPicId": art["logoPicId"],
    }
    for group in definition["contracts"]:
        for contract in group:
            effect = decision(contract.get("effect", contract["id"]))
            contract.update(icon=effect["icon"], runes=effect["runes"])
    goals = decision("goals.permanent" if definition["permanent"] else "goals.rotating")
    definition["challenges"] = [
        {"risk": risk, "rewardList": [{"id": "CRISIS_SHOP_COIN_V2", "count": count, "type": "CRS_SHOP_COIN_V2"}]}
        for risk, count in enumerate(goals["bounties"], goals["first"])
    ]
    return definition


def with_classic_map(catalog, key):
    """A season's catalogue with a classic map behind its own."""
    return _with_map(catalog, key, rune_icon.published()) if key in _maps() else catalog


@lru_cache(maxsize=8)
def _with_map(catalog, key, original_icons):
    map_id = _maps()[key].map_id
    season, definition = catalog.copy(), _definition(key)
    # The client loads the map's preview picture by its map id.
    season["mapStageDataMap"][map_id] = {
        "stageId": map_id, "mapId": map_id, "stageType": "TEMPORARY", **definition["stage"],
        "startTime": 0, "rewardEndTime": 0, "showTip": True,
    }
    season["mapDetailDataMap"][map_id] = _map_detail(definition)
    return ConstJson(season)
