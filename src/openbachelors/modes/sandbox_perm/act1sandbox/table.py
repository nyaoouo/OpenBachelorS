"""act1sandbox 沙中之火: its rows of sandbox_perm_table, for the client's table and the server's."""
from copy import deepcopy
from math import dist

from ....const.filepath import SANDBOX_PERM_TABLE
from ....util.const_json_loader import const_json_loader
from ...run_economy import economy_values


TOPIC = "act1sandbox"
TEMPLATE = "SANDBOX_V2"
DONOR = "sandbox_1"
MAIN_MAP = "act1sandbox_main_0"
SHOP_COIN = "act1sandbox_milestone_point"
ENDING_LINES = {n: f"{TOPIC}_ra_ending_{n}" for n in (1, 2, 3)}
ENDING_STORIES = {f"activities/{TOPIC}/level_{TOPIC}_ending_{n}": key for n, key in ENDING_LINES.items()}
TOPIC_DATA = "data/act1sandbox_topic.json"
MAP_DATA = "data/act1sandbox_maps.json"
# Weeks and seasons do not exist in this edition; they begin only after any run has ended.
_NEVER = 999
# Today's client keeps trees, rocks and ore shut until a rune opens them; the later edition ties those to keepsakes.
GATHER_RUNE = "sandbox_0_gather"
_GATHER_DONORS = ("sandbox_1_craft_1", "sandbox_1_craft_2", "sandbox_1_craft_3")
# Parts of the later edition that this one does not have.
_EMPTY = (
    "questData", "questLineData", "questLineStoryData", "guideQuestData", "eventEffectData", "shopGoodData", "npcData",
    "monthRushData", "riftTerrainParamData", "riftClimateParamData", "riftEnemyParamData", "riftSubTargetData",
    "riftMainTargetData", "riftGlobalEffectData", "fixedRiftData", "riftTeamBuffData", "riftDifficultyData",
    "riftRewardDisplayData", "enemyReplaceData", "archiveQuestData", "achievementData", "archiveMusicUnlockData",
)


def topic_data():
    return const_json_loader[TOPIC_DATA]


def map_data():
    """The node graphs of the maps a run may be drawn on, and the stages of their blocks."""
    return const_json_loader[MAP_DATA].copy()


def rules():
    """Official numbers of the first edition for which the client's table has no field."""
    return topic_data()["official"]["rules"]


def trap_limits(detail):
    """{trap: how many a base holds}, for every facility its page lists; the client reads it in `base.trapLimit`."""
    other = economy_values("sandbox_perm", TOPIC)["craft.unlisted_limit"]
    listed = {row["trapId"]: other for _, row in detail["itemTrapData"] if row["itemType"] in ("BATTLE", "FUNCTION")}
    return {**listed, **rules()["trapDeployLimit"].copy()}


def _basic(donor):
    return {
        **donor, **topic_data()["official"]["basic"].copy(), "topicId": TOPIC, "sortId": 0, "homeEntryDisplayData": [],
        "priceItemId": SHOP_COIN, "templateShopId": TOPIC, "webBusType": "", "medalGroupId": "",
        "showMedalId": "medal_activity_1sandbox_04",
    }


def _map(donor, local, graph):
    nodes, home = graph["nodes"], graph["nodes"][local["homeNode"]]["pos"]
    zones = {node["zone"] for node in nodes.values()}
    return {
        "nodes": {key: {"minDistance": round(dist(node["pos"], home), 3)} for key, node in nodes.items()},
        "zones": {key: zone for key, zone in donor["zones"].items() if key in zones},
        "mapConfig": {**donor["mapConfig"], "backgroundId": local["backgroundId"]},
        "centerNodeId": local["homeNode"], "monthModeNodeId": None,
    }


def _detail(donor):
    """Official rows of this edition; from the donor only the constants of the pages and what they cannot do without."""
    from .preparation import add_pages
    from .raids import add_pictures
    from .tech import adapt

    official, local = topic_data()["official"].copy(), topic_data()["local"].copy()
    maps = map_data()
    detail = deepcopy(donor)
    detail.update({key: type(detail[key])() for key in _EMPTY})
    detail.update(official["detail"])
    from .visitors import table_rows

    detail.update(table_rows())
    add_pages(detail)
    # The battle result opens stories for quest lines newly completed since battleStart.
    for number, key in ENDING_LINES.items():
        detail["questLineStoryData"][key] = key
        detail["questLineData"][key] = {
            "questLineId": key, "questLineTitle": f"结局 {number}", "questLineType": "MAIN",
            "questLineBadgeType": "MAIN", "questLineScopeType": "MAIN", "questLineDesc": "", "sortId": number,
        }
    detail["runeDatas"][GATHER_RUNE] = {
        **donor["runeDatas"][_GATHER_DONORS[0]], "id": GATHER_RUNE, "description": "允许采集木材、石材和铁矿石",
        "runes": [rune for key in _GATHER_DONORS for rune in donor["runeDatas"][key]["runes"]],
    }
    detail["stageData"][maps["stages"]["HOME"][0]]["levelId"] = local["homeLevelId"]
    game = detail["gameConst"]
    shape = donor["mapData"][game["mainMapId"]]
    detail["mapData"] = {key: _map(shape, local, graph) for key, graph in maps["maps"].items()}
    detail["zoneData"] = {
        key: {**donor["zoneData"][key], "zoneName": name, "displayName": key != local["homeZone"], "appellation": None}
        for key, name in maps["zoneNames"].items()
    }
    detail["buildingNodeScoreData"] = {local["homeNode"]: {"nodeId": local["homeNode"], "sortId": 1, "limitScore": 0}}
    detail["baseUpdate"] = donor["baseUpdate"][:1]
    add_pictures(detail)
    for kind, name in official["nodeNames"].items():
        detail["nodeTypeData"][kind]["name"] = name
    game.update({
        # The client counts down to the next multiple of this, and its settlement page shows that many days.
        "mainMapId": MAIN_MAP, "firstSeasonDuration": _NEVER, "maxSaveCnt": 0,
        "daysBetweenAssessment": economy_values("sandbox_perm", TOPIC)["run.last_day"],
        "dungeonTriggeredGuideQuestList": [], "baseTrapId": local["homeTrap"]["key"],
    })
    basic, gold = detail["basicConst"], official["basicConst"]["goldItemId"]
    basic.update(official["basicConst"])
    basic.update({
        "isChallengeOpen": False, "isRacingOpen": False, "hasExploreMode": False, "logisticsUnlockLevel": _NEVER,
        # An operator pays with stamina; the drinks refill it (world.py).
        "miniSquadDrinkCost": 0, "normalSquadDrinkCost": 0, "emptySquadDrinkCost": 0, "logisticsDrinkCost": 0,
        "alwaysShowItemIds": [gold, *local["shownItems"][:2]], "alwaysShowItemIdsConstruct": [gold, *local["shownItems"]],
        "bagBottomBarResType": local["bagItems"],
    })
    adapt(detail)
    return detail


def add_topic(table):
    """Add the topic to a table in the form of the excel file; what is there already stays."""
    if TOPIC in table["basicInfo"] or DONOR not in table["basicInfo"]:
        return
    table["basicInfo"][TOPIC] = _basic(table["basicInfo"][DONOR])
    topics = table["detail"][TEMPLATE]
    topics[TOPIC] = _detail(topics[DONOR])
    for key, row in topic_data()["official"]["itemData"].copy().items():
        table["itemData"].setdefault(key, row)


def install():
    """Let the server read the topic like an official one."""
    table = const_json_loader[SANDBOX_PERM_TABLE]
    if TOPIC not in table["basicInfo"]:
        add_topic(table.json_obj)
