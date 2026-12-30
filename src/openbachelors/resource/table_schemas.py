"""Client table layouts of the vendored retro, medal, item and campaign table schema revisions. Generated; never edit.

Derived from FBS/retro_table.fbs, FBS/medal_table.fbs, FBS/item_table.fbs, FBS/campaign_table.fbs of
OpenArknightsFBS (https://github.com/MooncellWiki/OpenArknightsFBS), at these commits:
  f05471a  f05471ac6d2f2d5a9e249dc7b6cf8cde30880bb0
That repository carries no licence file (its README has no licence section); the layouts are vendored
with attribution, and the licence question is recorded, not resolved.
Regenerate: PYTHONPATH=src python -B -m openbachelors.tool.gen_table_schemas
  --fbs <OpenArknightsFBS checkout>
"""

REVISIONS = ("f05471a",)
SOURCE = {
    "repository": "https://github.com/MooncellWiki/OpenArknightsFBS",
    "paths": {
        "retro": "FBS/retro_table.fbs",
        "medal": "FBS/medal_table.fbs",
        "item": "FBS/item_table.fbs",
        "campaign": "FBS/campaign_table.fbs",
    },
    "commits": {
        "f05471a": "f05471ac6d2f2d5a9e249dc7b6cf8cde30880bb0",
    },
}

# table name -> distinct ordered ((field, type), ...) layouts;
# a type is a scalar, string, table or enum name, or [type]
TABLES = {
    "dict__string__string": (
        (
            ("key", "string"), ("value", "string"),
        ),
    ),
    "clz_Torappu_StageValidInfo": (
        (
            ("startTs", "long"), ("endTs", "long"),
        ),
    ),
    "dict__string__clz_Torappu_StageValidInfo": (
        (
            ("key", "string"), ("value", "clz_Torappu_StageValidInfo"),
        ),
    ),
    "clz_Torappu_ItemBundle": (
        (
            ("id", "string"), ("count", "int"), ("type", "enum__Torappu_ItemType"),
        ),
    ),
    "clz_Torappu_WeightItemBundle": (
        (
            ("id", "string"), ("type", "enum__Torappu_ItemType"), ("dropType", "enum__Torappu_StageDropType"),
            ("count", "int"), ("weight", "int"),
        ),
    ),
    "list_clz_Torappu_WeightItemBundle": (
        (
            ("values", "[clz_Torappu_WeightItemBundle]"),
        ),
    ),
    "clz_Torappu_StageData_DisplayRewards": (
        (
            ("type", "enum__Torappu_ItemType"), ("id", "string"), ("dropType", "enum__Torappu_StageDropType"),
        ),
    ),
    "clz_Torappu_StageData_DisplayDetailRewards": (
        (
            ("occPercent", "enum__Torappu_OccPer"), ("type", "enum__Torappu_ItemType"), ("id", "string"),
            ("dropType", "enum__Torappu_StageDropType"),
        ),
    ),
    "clz_Torappu_StageData_StageDropInfo": (
        (
            ("firstPassRewards", "[clz_Torappu_ItemBundle]"), ("firstCompleteRewards", "[clz_Torappu_ItemBundle]"),
            ("passRewards", "[list_clz_Torappu_WeightItemBundle]"),
            ("completeRewards", "[list_clz_Torappu_WeightItemBundle]"),
            ("displayRewards", "[clz_Torappu_StageData_DisplayRewards]"),
            ("displayDetailRewards", "[clz_Torappu_StageData_DisplayDetailRewards]"),
        ),
    ),
    "clz_Torappu_RetroStageOverrideInfo": (
        (
            ("dropInfo", "clz_Torappu_StageData_StageDropInfo"), ("zoneId", "string"), ("apCost", "int"),
            ("apFailReturn", "int"), ("expGain", "int"), ("goldGain", "int"), ("passFavor", "int"),
            ("completeFavor", "int"), ("canMultipleBattle", "bool"),
        ),
    ),
    "dict__string__clz_Torappu_RetroStageOverrideInfo": (
        (
            ("key", "string"), ("value", "clz_Torappu_RetroStageOverrideInfo"),
        ),
    ),
    "clz_Torappu_RetroActData": (
        (
            ("retroId", "string"), ("type", "enum__Torappu_RetroType"), ("linkedActId", "[string]"),
            ("startTime", "long"), ("trailStartTime", "long"), ("index", "int"), ("name", "string"),
            ("haveTrail", "bool"), ("customActId", "string"), ("customActType", "enum__Torappu_ActivityType"),
            ("trapDomainId", "string"),
        ),
    ),
    "dict__string__clz_Torappu_RetroActData": (
        (
            ("key", "string"), ("value", "clz_Torappu_RetroActData"),
        ),
    ),
    "clz_Torappu_RetroTrailRewardItem": (
        (
            ("trailRewardId", "string"), ("starCount", "int"), ("rewardItem", "clz_Torappu_ItemBundle"),
        ),
    ),
    "clz_Torappu_RetroTrailData": (
        (
            ("retroId", "string"), ("trailStartTime", "long"),
            ("trailRewardList", "[clz_Torappu_RetroTrailRewardItem]"), ("stageList", "[string]"),
            ("relatedChar", "string"), ("relatedFullPotentialItemId", "string"), ("themeColor", "string"),
            ("fullPotentialItemId", "string"),
        ),
    ),
    "dict__string__clz_Torappu_RetroTrailData": (
        (
            ("key", "string"), ("value", "clz_Torappu_RetroTrailData"),
        ),
    ),
    "clz_Torappu_StageData_ConditionDesc": (
        (
            ("stageId", "string"), ("completeState", "enum__Torappu_PlayerBattleRank"),
        ),
    ),
    "clz_Torappu_StageData_ExtraConditionDesc": (
        (
            ("index", "int"), ("template", "string"), ("unlockParam", "[string]"),
        ),
    ),
    "dict__int__string": (
        (
            ("key", "int"), ("value", "string"),
        ),
    ),
    "clz_Torappu_StageData_SpecialProgressInfo": (
        (
            ("progressType", "enum__Torappu_StageData_SpecialStageUnlockProgressType"),
            ("descList", "[dict__int__string]"),
        ),
    ),
    "clz_Torappu_StageData_SpecialStoryInfo": (
        (
            ("stageId", "string"), ("rewards", "[clz_Torappu_ItemBundle]"),
            ("progressInfo", "clz_Torappu_StageData_SpecialProgressInfo"), ("imageId", "string"),
            ("keyItemId", "string"), ("unlockDesc", "string"),
        ),
    ),
    "clz_Torappu_StageData": (
        (
            ("stageType", "enum__Torappu_StageType"), ("difficulty", "enum__Torappu_LevelData_Difficulty"),
            ("performanceStageFlag", "enum__Torappu_StageData_PerformanceStageFlag"),
            ("diffGroup", "enum__Torappu_StageDiffGroup"),
            ("unlockCondition", "[clz_Torappu_StageData_ConditionDesc]"), ("stageId", "string"),
            ("levelId", "string"), ("zoneId", "string"), ("code", "string"), ("name", "string"),
            ("description", "string"), ("hardStagedId", "string"), ("sixStarStageId", "string"),
            ("dangerLevel", "string"), ("dangerPoint", "float"), ("loadingPicId", "string"),
            ("battleFinishLoadingPicId", "string"), ("canPractice", "bool"), ("canBattleReplay", "bool"),
            ("apCost", "int"), ("apFailReturn", "int"), ("maxSlot", "int"), ("etItemId", "string"), ("etCost", "int"),
            ("etFailReturn", "int"), ("etButtonStyle", "string"), ("apProtectTimes", "int"),
            ("diamondOnceDrop", "int"), ("practiceTicketCost", "int"), ("dailyStageDifficulty", "int"),
            ("expGain", "int"), ("goldGain", "int"), ("loseExpGain", "int"), ("loseGoldGain", "int"),
            ("passFavor", "int"), ("completeFavor", "int"), ("slProgress", "int"), ("displayMainItem", "string"),
            ("hilightMark", "bool"), ("bossMark", "bool"), ("isPredefined", "bool"), ("isHardPredefined", "bool"),
            ("isSkillSelectablePredefined", "bool"), ("isStoryOnly", "bool"),
            ("appearanceStyle", "enum__Torappu_AppearanceStyle"),
            ("stageDropInfo", "clz_Torappu_StageData_StageDropInfo"), ("levelMapId", "string"),
            ("canUseCharm", "bool"), ("canUseTech", "bool"), ("canUseTrapTool", "bool"),
            ("canUseBattlePerformance", "bool"), ("canUseFirework", "bool"), ("canMultipleBattle", "bool"),
            ("startButtonOverrideId", "string"), ("isStagePatch", "bool"), ("mainStageId", "string"),
            ("extraCondition", "[clz_Torappu_StageData_ExtraConditionDesc]"),
            ("extraInfo", "[clz_Torappu_StageData_SpecialStoryInfo]"), ("sixStarBaseDesc", "string"),
            ("sixStarDisplayRewardList", "[clz_Torappu_ItemBundle]"), ("advancedRuneIdList1", "[string]"),
            ("advancedRuneIdList2", "[string]"), ("useSpecialSizeMapPreview", "bool"),
        ),
    ),
    "dict__string__clz_Torappu_StageData": (
        (
            ("key", "string"), ("value", "clz_Torappu_StageData"),
        ),
    ),
    "clz_Torappu_RetroTrailRuleData": (
        (
            ("title", "[string]"), ("desc", "[string]"),
        ),
    ),
    "clz_Torappu_Act17sideData_PlaceData": (
        (
            ("placeId", "string"), ("placeDesc", "string"), ("lockEventId", "string"), ("zoneId", "string"),
            ("visibleCondType", "string"), ("visibleParams", "[string]"),
        ),
    ),
    "dict__string__clz_Torappu_Act17sideData_PlaceData": (
        (
            ("key", "string"), ("value", "clz_Torappu_Act17sideData_PlaceData"),
        ),
    ),
    "clz_Torappu_Act17sideData_NodeInfoData": (
        (
            ("nodeId", "string"), ("nodeType", "enum__Torappu_Act17sideData_NodeType"), ("sortId", "int"),
            ("placeId", "string"), ("isPointPlace", "bool"), ("chapterId", "string"),
            ("trackPointType", "enum__Torappu_Act17sideData_TrackPointType"), ("unlockCondType", "string"),
            ("unlockParams", "[string]"),
        ),
    ),
    "dict__string__clz_Torappu_Act17sideData_NodeInfoData": (
        (
            ("key", "string"), ("value", "clz_Torappu_Act17sideData_NodeInfoData"),
        ),
    ),
    "clz_Torappu_Act17sideData_LandmarkNodeData": (
        (
            ("nodeId", "string"), ("landmarkId", "string"), ("landmarkName", "string"), ("landmarkPic", "string"),
            ("landmarkSpecialPic", "string"), ("landmarkDesList", "[string]"),
        ),
    ),
    "dict__string__clz_Torappu_Act17sideData_LandmarkNodeData": (
        (
            ("key", "string"), ("value", "clz_Torappu_Act17sideData_LandmarkNodeData"),
        ),
    ),
    "clz_Torappu_Act17sideData_StoryNodeData": (
        (
            ("nodeId", "string"), ("storyId", "string"), ("storyKey", "string"), ("storyName", "string"),
            ("storyPic", "string"), ("confirmDes", "string"), ("storyDesList", "[string]"),
        ),
    ),
    "dict__string__clz_Torappu_Act17sideData_StoryNodeData": (
        (
            ("key", "string"), ("value", "clz_Torappu_Act17sideData_StoryNodeData"),
        ),
    ),
    "clz_Torappu_Act17sideData_BattleNodeData": (
        (
            ("nodeId", "string"), ("stageId", "string"),
        ),
    ),
    "dict__string__clz_Torappu_Act17sideData_BattleNodeData": (
        (
            ("key", "string"), ("value", "clz_Torappu_Act17sideData_BattleNodeData"),
        ),
    ),
    "clz_Torappu_Act17sideData_TreasureNodeData": (
        (
            ("nodeId", "string"), ("treasureId", "string"), ("treasureName", "string"), ("treasurePic", "string"),
            ("treasureSpecialPic", "string"), ("endEventId", "string"), ("confirmDes", "string"),
            ("treasureDesList", "[string]"), ("missionIdList", "[string]"),
            ("rewardList", "[clz_Torappu_ItemBundle]"), ("treasureType", "enum__Torappu_Act17sideData_TreasureType"),
        ),
    ),
    "dict__string__clz_Torappu_Act17sideData_TreasureNodeData": (
        (
            ("key", "string"), ("value", "clz_Torappu_Act17sideData_TreasureNodeData"),
        ),
    ),
    "clz_Torappu_Act17sideData_EventNodeData": (
        (
            ("nodeId", "string"), ("eventId", "string"), ("endEventId", "string"),
        ),
    ),
    "dict__string__clz_Torappu_Act17sideData_EventNodeData": (
        (
            ("key", "string"), ("value", "clz_Torappu_Act17sideData_EventNodeData"),
        ),
    ),
    "clz_Torappu_Act17sideData_TechNodeData": (
        (
            ("nodeId", "string"), ("techTreeId", "string"), ("techTreeName", "string"), ("techPic", "string"),
            ("techSpecialPic", "string"), ("endEventId", "string"), ("confirmDes", "string"),
            ("techDesList", "[string]"), ("missionIdList", "[string]"),
        ),
    ),
    "dict__string__clz_Torappu_Act17sideData_TechNodeData": (
        (
            ("key", "string"), ("value", "clz_Torappu_Act17sideData_TechNodeData"),
        ),
    ),
    "clz_Torappu_Act17sideData_ChoiceNodeOptionData": (
        (
            ("canRepeat", "bool"), ("eventId", "string"), ("des", "string"), ("unlockDes", "string"),
            ("unlockCondType", "string"), ("unlockParams", "[string]"),
        ),
    ),
    "clz_Torappu_Act17sideData_ChoiceNodeData": (
        (
            ("nodeId", "string"), ("choicePic", "string"), ("isDisposable", "bool"), ("choiceSpecialPic", "string"),
            ("choiceName", "string"), ("choiceDesList", "[string]"), ("cancelDes", "string"), ("choiceNum", "int"),
            ("optionList", "[clz_Torappu_Act17sideData_ChoiceNodeOptionData]"),
        ),
    ),
    "dict__string__clz_Torappu_Act17sideData_ChoiceNodeData": (
        (
            ("key", "string"), ("value", "clz_Torappu_Act17sideData_ChoiceNodeData"),
        ),
    ),
    "clz_Torappu_Act17sideData_EventData": (
        (
            ("eventId", "string"), ("eventPic", "string"), ("eventSpecialPic", "string"), ("eventTitle", "string"),
            ("eventDesList", "[string]"),
        ),
    ),
    "dict__string__clz_Torappu_Act17sideData_EventData": (
        (
            ("key", "string"), ("value", "clz_Torappu_Act17sideData_EventData"),
        ),
    ),
    "clz_Torappu_Act17sideData_ArchiveItemUnlockData": (
        (
            ("itemId", "string"), ("itemType", "enum__Torappu_ActArchiveType"),
            ("unlockCondition", "enum__Torappu_Act17sideData_ArchiveItemUnlockCondition"), ("nodeId", "string"),
            ("stageParam", "enum__Torappu_Act17sideData_ArchiveItemStageUnlockParam"), ("chapterId", "string"),
        ),
    ),
    "dict__string__clz_Torappu_Act17sideData_ArchiveItemUnlockData": (
        (
            ("key", "string"), ("value", "clz_Torappu_Act17sideData_ArchiveItemUnlockData"),
        ),
    ),
    "clz_Torappu_Act17sideData_TechTreeData": (
        (
            ("techTreeId", "string"), ("sortId", "int"), ("techTreeName", "string"), ("defaultBranchId", "string"),
            ("lockDes", "string"),
        ),
    ),
    "dict__string__clz_Torappu_Act17sideData_TechTreeData": (
        (
            ("key", "string"), ("value", "clz_Torappu_Act17sideData_TechTreeData"),
        ),
    ),
    "clz_Torappu_RuneData_Selector": (
        (
            ("professionMask", "enum__Torappu_ProfessionCategory"), ("buildableMask", "enum__Torappu_BuildableType"),
            ("playerSideMask", "enum__Torappu_PlayerSideMask"), ("mapLayerMask", "enum__Torappu_MapLayerMask"),
            ("sideType", "enum__Torappu_Battle_SideType"), ("charIdFilter", "[string]"),
            ("charIdExcludeFilter", "[string]"), ("enemyIdFilter", "[string]"), ("enemyIdExcludeFilter", "[string]"),
            ("enemyLevelTypeFilter", "[string]"), ("enemyActionHiddenGroupFilter", "[string]"),
            ("skillIdFilter", "[string]"), ("tileKeyFilter", "[string]"), ("groupTagFilter", "[string]"),
            ("filterTagFilter", "[string]"), ("filterTagExcludeFilter", "[string]"),
            ("subProfessionExcludeFilter", "[string]"), ("mapTagFilter", "[string]"),
            ("heightTypeMask", "enum__Torappu_TileData_HeightTypeMask"),
        ),
    ),
    "clz_Torappu_Blackboard_DataPair": (
        (
            ("key", "string"), ("value", "float"), ("valueStr", "string"),
        ),
    ),
    "clz_Torappu_RuneData": (
        (
            ("key", "string"), ("selector", "clz_Torappu_RuneData_Selector"),
            ("blackboard", "[clz_Torappu_Blackboard_DataPair]"),
        ),
    ),
    "clz_Torappu_RuneTable_PackedRuneData": (
        (
            ("id", "string"), ("points", "float"), ("mutexGroupKey", "string"), ("description", "string"),
            ("runes", "[clz_Torappu_RuneData]"),
        ),
    ),
    "clz_Torappu_Act17sideData_TechTreeBranchData": (
        (
            ("techTreeBranchId", "string"), ("techTreeId", "string"), ("techTreeBranchName", "string"),
            ("techTreeBranchIcon", "string"), ("techTreeBranchDesc", "string"),
            ("runeData", "clz_Torappu_RuneTable_PackedRuneData"),
        ),
    ),
    "dict__string__clz_Torappu_Act17sideData_TechTreeBranchData": (
        (
            ("key", "string"), ("value", "clz_Torappu_Act17sideData_TechTreeBranchData"),
        ),
    ),
    "clz_Torappu_Act17sideData_MainlineChapterData": (
        (
            ("chapterId", "string"), ("chapterDes", "string"),
            ("chapterIcon", "enum__Torappu_Act17sideData_ChapterIconType"), ("unlockDes", "string"), ("id", "string"),
        ),
    ),
    "dict__string__clz_Torappu_Act17sideData_MainlineChapterData": (
        (
            ("key", "string"), ("value", "clz_Torappu_Act17sideData_MainlineChapterData"),
        ),
    ),
    "clz_Torappu_Act17sideData_MainlineData": (
        (
            ("mainlineId", "string"), ("nodeId", "string"), ("sortId", "int"), ("missionSort", "string"),
            ("zoneId", "string"), ("mainlineDes", "string"), ("focusNodeId", "string"),
        ),
    ),
    "dict__string__clz_Torappu_Act17sideData_MainlineData": (
        (
            ("key", "string"), ("value", "clz_Torappu_Act17sideData_MainlineData"),
        ),
    ),
    "clz_Torappu_Act17sideData_ZoneData": (
        (
            ("zoneId", "string"), ("unlockPlaceId", "string"), ("unlockText", "string"),
        ),
    ),
    "clz_Torappu_Act17sideData_ConstData": (
        (
            ("techTreeUnlockEventId", "string"),
        ),
    ),
    "clz_Torappu_Act17sideData": (
        (
            ("placeDataMap", "[dict__string__clz_Torappu_Act17sideData_PlaceData]"),
            ("nodeInfoDataMap", "[dict__string__clz_Torappu_Act17sideData_NodeInfoData]"),
            ("landmarkNodeDataMap", "[dict__string__clz_Torappu_Act17sideData_LandmarkNodeData]"),
            ("storyNodeDataMap", "[dict__string__clz_Torappu_Act17sideData_StoryNodeData]"),
            ("battleNodeDataMap", "[dict__string__clz_Torappu_Act17sideData_BattleNodeData]"),
            ("treasureNodeDataMap", "[dict__string__clz_Torappu_Act17sideData_TreasureNodeData]"),
            ("eventNodeDataMap", "[dict__string__clz_Torappu_Act17sideData_EventNodeData]"),
            ("techNodeDataMap", "[dict__string__clz_Torappu_Act17sideData_TechNodeData]"),
            ("choiceNodeDataMap", "[dict__string__clz_Torappu_Act17sideData_ChoiceNodeData]"),
            ("eventDataMap", "[dict__string__clz_Torappu_Act17sideData_EventData]"),
            ("archiveItemUnlockDataMap", "[dict__string__clz_Torappu_Act17sideData_ArchiveItemUnlockData]"),
            ("techTreeDataMap", "[dict__string__clz_Torappu_Act17sideData_TechTreeData]"),
            ("techTreeBranchDataMap", "[dict__string__clz_Torappu_Act17sideData_TechTreeBranchData]"),
            ("mainlineChapterDataMap", "[dict__string__clz_Torappu_Act17sideData_MainlineChapterData]"),
            ("mainlineDataMap", "[dict__string__clz_Torappu_Act17sideData_MainlineData]"),
            ("zoneDataList", "[clz_Torappu_Act17sideData_ZoneData]"),
            ("constData", "clz_Torappu_Act17sideData_ConstData"),
        ),
    ),
    "dict__string__clz_Torappu_Act17sideData": (
        (
            ("key", "string"), ("value", "clz_Torappu_Act17sideData"),
        ),
    ),
    "clz_Torappu_Act25SideData_BattlePerformanceData": (
        (
            ("itemId", "string"), ("sortId", "int"), ("itemName", "string"), ("itemIcon", "string"),
            ("itemDesc", "string"), ("itemTechType", "enum__Torappu_Act25SideData_Act25sideTechType"),
            ("runeData", "clz_Torappu_RuneTable_PackedRuneData"),
        ),
    ),
    "dict__string__clz_Torappu_Act25SideData_BattlePerformanceData": (
        (
            ("key", "string"), ("value", "clz_Torappu_Act25SideData_BattlePerformanceData"),
        ),
    ),
    "clz_Torappu_ActivityCustomData_Act25sideCustomData": (
        (
            ("battlePerformanceData", "[dict__string__clz_Torappu_Act25SideData_BattlePerformanceData]"),
        ),
    ),
    "dict__string__clz_Torappu_ActivityCustomData_Act25sideCustomData": (
        (
            ("key", "string"), ("value", "clz_Torappu_ActivityCustomData_Act25sideCustomData"),
        ),
    ),
    "clz_Torappu_Act20SideData_ResidentCartData": (
        (
            ("residentPic", "string"),
        ),
    ),
    "dict__string__clz_Torappu_Act20SideData_ResidentCartData": (
        (
            ("key", "string"), ("value", "clz_Torappu_Act20SideData_ResidentCartData"),
        ),
    ),
    "clz_Torappu_Act20SideData": (
        (
            ("zoneAdditionDataMap", "[dict__string__string]"),
            ("residentCartDatas", "[dict__string__clz_Torappu_Act20SideData_ResidentCartData]"),
        ),
    ),
    "dict__string__clz_Torappu_Act20SideData": (
        (
            ("key", "string"), ("value", "clz_Torappu_Act20SideData"),
        ),
    ),
    "clz_Torappu_Act21SideData_ZoneAddtionData": (
        (
            ("zoneId", "string"), ("unlockText", "string"), ("stageUnlockText", "string"), ("entryId", "string"),
        ),
    ),
    "dict__string__clz_Torappu_Act21SideData_ZoneAddtionData": (
        (
            ("key", "string"), ("value", "clz_Torappu_Act21SideData_ZoneAddtionData"),
        ),
    ),
    "clz_Torappu_Act21SideData_ConstData": (
        (
            ("lineConnectZone", "string"),
        ),
    ),
    "clz_Torappu_Act21SideData": (
        (
            ("zoneAdditionDataMap", "[dict__string__clz_Torappu_Act21SideData_ZoneAddtionData]"),
            ("constData", "clz_Torappu_Act21SideData_ConstData"),
        ),
    ),
    "dict__string__clz_Torappu_Act21SideData": (
        (
            ("key", "string"), ("value", "clz_Torappu_Act21SideData"),
        ),
    ),
    "clz_Torappu_ActivityCustomData": (
        (
            ("TYPE_ACT17SIDE", "[dict__string__clz_Torappu_Act17sideData]"),
            ("TYPE_ACT25SIDE", "[dict__string__clz_Torappu_ActivityCustomData_Act25sideCustomData]"),
            ("TYPE_ACT20SIDE", "[dict__string__clz_Torappu_Act20SideData]"),
            ("TYPE_ACT21SIDE", "[dict__string__clz_Torappu_Act21SideData]"),
        ),
    ),
    "dict__int__int": (
        (
            ("key", "int"), ("value", "int"),
        ),
    ),
    "clz_Torappu_RetroStageTable": (
        (
            ("zoneToRetro", "[dict__string__string]"),
            ("stageValidInfo", "[dict__string__clz_Torappu_StageValidInfo]"),
            ("stages", "[dict__string__clz_Torappu_RetroStageOverrideInfo]"),
            ("retroActList", "[dict__string__clz_Torappu_RetroActData]"),
            ("retroTrailList", "[dict__string__clz_Torappu_RetroTrailData]"),
            ("stageList", "[dict__string__clz_Torappu_StageData]"), ("ruleData", "clz_Torappu_RetroTrailRuleData"),
            ("customData", "clz_Torappu_ActivityCustomData"), ("initRetroCoin", "int"), ("retroCoinPerWeek", "int"),
            ("retroCoinMaxOfLevels", "[dict__int__int]"), ("retroUnlockCost", "int"), ("retroDetail", "string"),
            ("retroPreShowTime", "long"),
        ),
    ),
    "clz_Torappu_MedalExpireTime": (
        (
            ("start", "long"), ("end", "long"), ("type", "enum__Torappu_MedalExpireType"),
        ),
    ),
    "clz_Torappu_MedalRewardGroupData": (
        (
            ("groupId", "string"), ("slotId", "int"), ("itemList", "[clz_Torappu_ItemBundle]"),
        ),
    ),
    "clz_Torappu_MedalPerData": (
        (
            ("medalId", "string"), ("medalName", "string"), ("medalType", "string"), ("medalSubType", "string"),
            ("linkId", "string"), ("slotId", "int"), ("preMedalIdList", "[string]"),
            ("rarity", "enum__Torappu_MedalRarity"), ("template", "string"), ("unlockParam", "[string]"),
            ("getMethod", "string"), ("description", "string"), ("advancedMedal", "string"),
            ("originMedal", "string"), ("displayTime", "long"), ("expireTimes", "[clz_Torappu_MedalExpireTime]"),
            ("medalRewardGroup", "[clz_Torappu_MedalRewardGroupData]"), ("isHidden", "bool"),
        ),
    ),
    "clz_Torappu_MedalSubTypeData": (
        (
            ("medalSubType", "string"), ("sortId", "int"), ("medalSubTypeName", "string"),
            ("medalParentType", "string"), ("medalIds", "[string]"),
        ),
    ),
    "clz_Torappu_MedalGroupData": (
        (
            ("groupId", "string"), ("groupName", "string"), ("groupDesc", "string"),
            ("groupType", "enum__Torappu_MedalGroupType"), ("medalId", "[string]"), ("sortId", "int"),
            ("groupBackColor", "string"), ("groupGetTime", "long"),
            ("sharedExpireTimes", "[clz_Torappu_MedalExpireTime]"), ("linkedActIds", "[string]"),
        ),
    ),
    "clz_Torappu_MedalTypeData": (
        (
            ("medalGroupId", "string"), ("sortId", "int"), ("medalName", "string"),
            ("subTypeDatas", "[clz_Torappu_MedalSubTypeData]"), ("groupData", "[clz_Torappu_MedalGroupData]"),
        ),
    ),
    "dict__string__clz_Torappu_MedalTypeData": (
        (
            ("key", "string"), ("value", "clz_Torappu_MedalTypeData"),
        ),
    ),
    "clz_Torappu_MedalLinkData": (
        (
            ("linkId", "string"), ("medalIds", "[string]"),
        ),
    ),
    "dict__string__clz_Torappu_MedalLinkData": (
        (
            ("key", "string"), ("value", "clz_Torappu_MedalLinkData"),
        ),
    ),
    "clz_Torappu_MedalGroupTypeData": (
        (
            ("groupType", "enum__Torappu_MedalGroupType"), ("groupTypeName", "string"), ("sortId", "int"),
        ),
    ),
    "dict__int__clz_Torappu_MedalGroupTypeData": (
        (
            ("key", "int"), ("value", "clz_Torappu_MedalGroupTypeData"),
        ),
    ),
    "clz_Torappu_MedalConstData": (
        (
            ("medalRemakeCountDownTime", "int"),
        ),
    ),
    "clz_Torappu_MedalData": (
        (
            ("medalList", "[clz_Torappu_MedalPerData]"),
            ("medalTypeData", "[dict__string__clz_Torappu_MedalTypeData]"),
            ("medalLinkData", "[dict__string__clz_Torappu_MedalLinkData]"),
            ("medalGroupTypeData", "[dict__int__clz_Torappu_MedalGroupTypeData]"),
            ("constData", "clz_Torappu_MedalConstData"),
        ),
    ),
    "clz_Torappu_ItemData_StageDropInfo": (
        (
            ("stageId", "string"), ("occPer", "enum__Torappu_OccPer"), ("sortId", "int"),
        ),
    ),
    "clz_Torappu_ItemData_BuildingProductInfo": (
        (
            ("roomType", "enum__Torappu_BuildingData_RoomType"), ("formulaId", "string"),
        ),
    ),
    "clz_Torappu_ItemData_VoucherRelateInfo": (
        (
            ("voucherId", "string"), ("voucherItemType", "enum__Torappu_ItemType"),
        ),
    ),
    "clz_Torappu_ItemData_ShopRelateInfo": (
        (
            ("shopType", "enum__Torappu_ItemDropShopType"), ("shopGroup", "int"), ("startTs", "long"),
        ),
    ),
    "clz_Torappu_ItemData": (
        (
            ("itemId", "string"), ("name", "string"), ("description", "string"),
            ("rarity", "enum__Torappu_ItemRarity"), ("iconId", "string"), ("overrideBkg", "string"),
            ("stackIconId", "string"), ("sortId", "int"), ("usage", "string"), ("obtainApproach", "string"),
            ("hideInItemGet", "bool"), ("reslockStatus", "enum__Torappu_ItemReslockStatus"), ("canReslock", "bool"),
            ("classifyType", "enum__Torappu_ItemClassifyType"), ("itemType", "enum__Torappu_ItemType"),
            ("stageDropList", "[clz_Torappu_ItemData_StageDropInfo]"),
            ("buildingProductList", "[clz_Torappu_ItemData_BuildingProductInfo]"),
            ("voucherRelateList", "[clz_Torappu_ItemData_VoucherRelateInfo]"),
            ("shopRelateInfoList", "[clz_Torappu_ItemData_ShopRelateInfo]"),
        ),
    ),
    "dict__string__clz_Torappu_ItemData": (
        (
            ("key", "string"), ("value", "clz_Torappu_ItemData"),
        ),
    ),
    "clz_Torappu_ExpItemFeature": (
        (
            ("id", "string"), ("gainExp", "int"),
        ),
    ),
    "dict__string__clz_Torappu_ExpItemFeature": (
        (
            ("key", "string"), ("value", "clz_Torappu_ExpItemFeature"),
        ),
    ),
    "dict__int__list_dict__string__string": (
        (
            ("key", "int"), ("value", "[dict__string__string]"),
        ),
    ),
    "clz_Torappu_ApSupplyFeature": (
        (
            ("id", "string"), ("ap", "int"), ("hasTs", "bool"),
        ),
    ),
    "dict__string__clz_Torappu_ApSupplyFeature": (
        (
            ("key", "string"), ("value", "clz_Torappu_ApSupplyFeature"),
        ),
    ),
    "clz_Torappu_CharVoucherItemFeature": (
        (
            ("id", "string"), ("displayType", "enum__Torappu_VoucherDisplayType"),
        ),
    ),
    "dict__string__clz_Torappu_CharVoucherItemFeature": (
        (
            ("key", "string"), ("value", "clz_Torappu_CharVoucherItemFeature"),
        ),
    ),
    "dict__string__int": (
        (
            ("key", "string"), ("value", "int"),
        ),
    ),
    "clz_Torappu_UniCollectionInfo": (
        (
            ("uniCollectionItemId", "string"), ("uniqueItem", "[clz_Torappu_ItemBundle]"),
        ),
    ),
    "dict__string__clz_Torappu_UniCollectionInfo": (
        (
            ("key", "string"), ("value", "clz_Torappu_UniCollectionInfo"),
        ),
    ),
    "clz_Torappu_ItemPackInfo": (
        (
            ("packId", "string"), ("content", "[clz_Torappu_ItemBundle]"),
        ),
    ),
    "dict__string__clz_Torappu_ItemPackInfo": (
        (
            ("key", "string"), ("value", "clz_Torappu_ItemPackInfo"),
        ),
    ),
    "clz_Torappu_FullPotentialCharacterInfo": (
        (
            ("itemId", "string"), ("ts", "long"),
        ),
    ),
    "dict__string__clz_Torappu_FullPotentialCharacterInfo": (
        (
            ("key", "string"), ("value", "clz_Torappu_FullPotentialCharacterInfo"),
        ),
    ),
    "clz_Torappu_ActivityPotentialCharacterInfo": (
        (
            ("charId", "string"),
        ),
    ),
    "dict__string__clz_Torappu_ActivityPotentialCharacterInfo": (
        (
            ("key", "string"), ("value", "clz_Torappu_ActivityPotentialCharacterInfo"),
        ),
    ),
    "clz_Torappu_FavorCharacterInfo": (
        (
            ("itemId", "string"), ("charId", "string"), ("favorAddAmt", "int"),
        ),
    ),
    "dict__string__clz_Torappu_FavorCharacterInfo": (
        (
            ("key", "string"), ("value", "clz_Torappu_FavorCharacterInfo"),
        ),
    ),
    "clz_Torappu_InventoryData": (
        (
            ("items", "[dict__string__clz_Torappu_ItemData]"),
            ("expItems", "[dict__string__clz_Torappu_ExpItemFeature]"),
            ("potentialItems", "[dict__int__list_dict__string__string]"),
            ("apSupplies", "[dict__string__clz_Torappu_ApSupplyFeature]"),
            ("charVoucherItems", "[dict__string__clz_Torappu_CharVoucherItemFeature]"),
            ("uniqueInfo", "[dict__string__int]"), ("itemTimeLimit", "[dict__string__int]"),
            ("uniCollectionInfo", "[dict__string__clz_Torappu_UniCollectionInfo]"),
            ("itemPackInfos", "[dict__string__clz_Torappu_ItemPackInfo]"),
            ("fullPotentialCharacters", "[dict__string__clz_Torappu_FullPotentialCharacterInfo]"),
            ("activityPotentialCharacters", "[dict__string__clz_Torappu_ActivityPotentialCharacterInfo]"),
            ("favorCharacters", "[dict__string__clz_Torappu_FavorCharacterInfo]"),
            ("itemShopNameDict", "[dict__string__string]"),
        ),
    ),
    "clz_Torappu_CampaignData_BreakRewardLadder": (
        (
            ("killCnt", "int"), ("breakFeeAdd", "int"), ("rewards", "[clz_Torappu_ItemBundle]"),
        ),
    ),
    "clz_Torappu_CampaignData_CampaignDropInfo": (
        (
            ("firstPassRewards", "[clz_Torappu_ItemBundle]"), ("passRewards", "[list_clz_Torappu_WeightItemBundle]"),
            ("displayDetailRewards", "[clz_Torappu_StageData_DisplayDetailRewards]"),
        ),
    ),
    "clz_Torappu_CampaignData_DropLadder": (
        (
            ("killCnt", "int"), ("dropInfo", "clz_Torappu_CampaignData_CampaignDropInfo"),
        ),
    ),
    "clz_Torappu_CampaignData_GainLadder": (
        (
            ("killCnt", "int"), ("apFailReturn", "int"), ("favor", "int"), ("expGain", "int"), ("goldGain", "int"),
            ("displayDiamondShdNum", "int"),
        ),
    ),
    "clz_Torappu_CampaignData_DropGainInfo": (
        (
            ("dropLadders", "[clz_Torappu_CampaignData_DropLadder]"),
            ("gainLadders", "[clz_Torappu_CampaignData_GainLadder]"),
            ("displayRewards", "[clz_Torappu_StageData_DisplayRewards]"),
            ("displayDetailRewards", "[clz_Torappu_StageData_DisplayDetailRewards]"),
        ),
    ),
    "dict__enum__Torappu_CampaignStageType__clz_Torappu_CampaignData_DropGainInfo": (
        (
            ("key", "enum__Torappu_CampaignStageType"), ("value", "clz_Torappu_CampaignData_DropGainInfo"),
        ),
    ),
    "clz_Torappu_CampaignData": (
        (
            ("stageId", "string"), ("isSmallScale", "int"),
            ("breakLadders", "[clz_Torappu_CampaignData_BreakRewardLadder]"), ("isCustomized", "bool"),
            ("dropGains", "[dict__enum__Torappu_CampaignStageType__clz_Torappu_CampaignData_DropGainInfo]"),
        ),
    ),
    "dict__string__clz_Torappu_CampaignData": (
        (
            ("key", "string"), ("value", "clz_Torappu_CampaignData"),
        ),
    ),
    "clz_Torappu_CampaignGroupData": (
        (
            ("groupId", "string"), ("activeCamps", "[string]"), ("startTs", "long"), ("endTs", "long"),
        ),
    ),
    "dict__string__clz_Torappu_CampaignGroupData": (
        (
            ("key", "string"), ("value", "clz_Torappu_CampaignGroupData"),
        ),
    ),
    "clz_Torappu_CampaignRegionData": (
        (
            ("id", "string"), ("isUnknwon", "int"),
        ),
    ),
    "dict__string__clz_Torappu_CampaignRegionData": (
        (
            ("key", "string"), ("value", "clz_Torappu_CampaignRegionData"),
        ),
    ),
    "clz_Torappu_CampaignZoneData": (
        (
            ("id", "string"), ("name", "string"), ("regionId", "string"), ("templateId", "string"),
        ),
    ),
    "dict__string__clz_Torappu_CampaignZoneData": (
        (
            ("key", "string"), ("value", "clz_Torappu_CampaignZoneData"),
        ),
    ),
    "clz_Torappu_CampaignMissionData": (
        (
            ("id", "string"), ("sortId", "int"), ("param", "[string]"), ("description", "string"),
            ("breakFeeAdd", "int"),
        ),
    ),
    "dict__string__clz_Torappu_CampaignMissionData": (
        (
            ("key", "string"), ("value", "clz_Torappu_CampaignMissionData"),
        ),
    ),
    "clz_Torappu_CampaignConstTable": (
        (
            ("systemPreposedStage", "string"), ("rotateStartTime", "long"), ("rotatePreposedStage", "string"),
            ("zoneUnlockStage", "string"), ("firstRotateRegion", "string"), ("sweepStartTime", "long"),
        ),
    ),
    "clz_Torappu_CampaignRotateOpenTimeData": (
        (
            ("groupId", "string"), ("stageId", "string"), ("mapId", "string"), ("unknownRegions", "[string]"),
            ("duration", "int"), ("startTs", "long"), ("endTs", "long"),
        ),
    ),
    "clz_Torappu_CampaignTrainingOpenTimeData": (
        (
            ("groupId", "string"), ("stages", "[string]"), ("startTs", "long"), ("endTs", "long"),
        ),
    ),
    "clz_Torappu_CampaignTrainingAllOpenTimeData": (
        (
            ("groupId", "string"), ("startTs", "long"), ("endTs", "long"),
        ),
    ),
    "clz_UnityEngine_Vector2": (
        (
            ("x", "float"), ("y", "float"),
        ),
    ),
    "clz_Torappu_CampaignStageMapData": (
        (
            ("position", "clz_UnityEngine_Vector2"),
        ),
    ),
    "dict__string__clz_Torappu_CampaignStageMapData": (
        (
            ("key", "string"), ("value", "clz_Torappu_CampaignStageMapData"),
        ),
    ),
    "dict__string__list_dict__string__clz_Torappu_CampaignStageMapData": (
        (
            ("key", "string"), ("value", "[dict__string__clz_Torappu_CampaignStageMapData]"),
        ),
    ),
    "clz_Torappu_CampaignTable": (
        (
            ("campaigns", "[dict__string__clz_Torappu_CampaignData]"),
            ("campaignGroups", "[dict__string__clz_Torappu_CampaignGroupData]"),
            ("campaignRegions", "[dict__string__clz_Torappu_CampaignRegionData]"),
            ("campaignZones", "[dict__string__clz_Torappu_CampaignZoneData]"),
            ("campaignMissions", "[dict__string__clz_Torappu_CampaignMissionData]"),
            ("stageIndexInZoneMap", "[dict__string__int]"), ("campaignConstTable", "clz_Torappu_CampaignConstTable"),
            ("campaignRotateStageOpenTimes", "[clz_Torappu_CampaignRotateOpenTimeData]"),
            ("campaignTrainingStageOpenTimes", "[clz_Torappu_CampaignTrainingOpenTimeData]"),
            ("campaignTrainingAllOpenTimes", "[clz_Torappu_CampaignTrainingAllOpenTimeData]"),
            ("campaignZoneMapData", "[dict__string__list_dict__string__clz_Torappu_CampaignStageMapData]"),
        ),
    ),
}

# enum name -> distinct (base type, ((member, value), ...)) layouts
ENUMS = {
    "enum__Torappu_ItemType": (
        ("int", (
            ("NONE", 0), ("CHAR", 1), ("CARD_EXP", 2), ("MATERIAL", 3), ("GOLD", 4), ("EXP_PLAYER", 5),
            ("TKT_TRY", 6), ("TKT_RECRUIT", 7), ("TKT_INST_FIN", 8), ("TKT_GACHA", 9), ("ACTIVITY_COIN", 10),
            ("DIAMOND", 11), ("DIAMOND_SHD", 12), ("HGG_SHD", 13), ("LGG_SHD", 14), ("FURN", 15), ("AP_GAMEPLAY", 16),
            ("AP_BASE", 17), ("SOCIAL_PT", 18), ("CHAR_SKIN", 19), ("TKT_GACHA_10", 20), ("TKT_GACHA_PRSV", 21),
            ("AP_ITEM", 22), ("AP_SUPPLY", 23), ("RENAMING_CARD", 24), ("RENAMING_CARD_2", 25), ("ET_STAGE", 26),
            ("ACTIVITY_ITEM", 27), ("VOUCHER_PICK", 28), ("VOUCHER_CGACHA", 29), ("VOUCHER_MGACHA", 30),
            ("CRS_SHOP_COIN", 31), ("CRS_RUNE_COIN", 32), ("LMTGS_COIN", 33), ("EPGS_COIN", 34),
            ("LIMITED_TKT_GACHA_10", 35), ("LIMITED_FREE_GACHA", 36), ("REP_COIN", 37), ("ROGUELIKE", 38),
            ("LINKAGE_TKT_GACHA_10", 39), ("VOUCHER_ELITE_II_4", 40), ("VOUCHER_ELITE_II_5", 41),
            ("VOUCHER_ELITE_II_6", 42), ("VOUCHER_SKIN", 43), ("RETRO_COIN", 44), ("PLAYER_AVATAR", 45),
            ("UNI_COLLECTION", 46), ("VOUCHER_FULL_POTENTIAL", 47), ("RL_COIN", 48), ("RETURN_CREDIT", 49),
            ("MEDAL", 50), ("CHARM", 51), ("HOME_BACKGROUND", 52), ("EXTERMINATION_AGENT", 53),
            ("OPTIONAL_VOUCHER_PICK", 54), ("ACT_CART_COMPONENT", 55), ("VOUCHER_LEVELMAX_6", 56),
            ("VOUCHER_LEVELMAX_5", 57), ("VOUCHER_LEVELMAX_4", 58), ("VOUCHER_SKILL_SPECIALLEVELMAX_6", 59),
            ("VOUCHER_SKILL_SPECIALLEVELMAX_5", 60), ("VOUCHER_SKILL_SPECIALLEVELMAX_4", 61),
            ("ACTIVITY_POTENTIAL", 62), ("ITEM_PACK", 63), ("SANDBOX", 64), ("FAVOR_ADD_ITEM", 65),
            ("CLASSIC_SHD", 66), ("CLASSIC_TKT_GACHA", 67), ("CLASSIC_TKT_GACHA_10", 68), ("LIMITED_BUFF", 69),
            ("CLASSIC_FES_PICK_TIER_5", 70), ("CLASSIC_FES_PICK_TIER_6", 71), ("RETURN_PROGRESS", 72),
            ("NEW_PROGRESS", 73), ("MCARD_VOUCHER", 74), ("MATERIAL_ISSUE_VOUCHER", 75), ("CRS_SHOP_COIN_V2", 76),
            ("HOME_THEME", 77), ("SANDBOX_PERM", 78), ("SANDBOX_TOKEN", 79), ("TEMPLATE_TRAP", 80),
            ("NAME_CARD_SKIN", 81), ("EMOTICON_SET", 82), ("EXCLUSIVE_TKT_GACHA", 83), ("EXCLUSIVE_TKT_GACHA_10", 84),
            ("SO_CHAR_EXP", 85), ("GIFTPACKAGE_TKT", 86), ("VOUCHER_SKIN_V2", 87), ("RANDOM_VOUCHER_SKIN", 88),
            ("ACT1VHALFIDLE_ITEM", 89), ("PLOT_ITEM", 90), ("MAGAZINE_LEAF", 91), ("STICKER", 92), ("ARKHUB", 93),
            ("LINKAGE_TKT_GACHA", 94), ("AUTOCHESS_SKIN", 95), ("AUTOCHESS_MISSION_POINT", 96),
            ("OPEN_SERVER_CREDIT", 97),
        )),
    ),
    "enum__Torappu_StageDropType": (
        ("int", (
            ("NONE", 0), ("ONCE", 1), ("NORMAL", 2), ("SPECIAL", 3), ("ADDITIONAL", 4), ("APRETURN", 5),
            ("DIAMOND_MATERIAL", 6), ("FUNITURE_DROP", 7), ("COMPLETE", 8), ("CHARM_DROP", 9), ("OVERRIDE_DROP", 10),
            ("ITEM_RETURN", 11), ("CONDITION_DROP", 12),
        )),
    ),
    "enum__Torappu_OccPer": (
        ("int", (
            ("ALWAYS", 0), ("ALMOST", 1), ("USUAL", 2), ("OFTEN", 3), ("SOMETIMES", 4), ("NEVER", 5),
            ("DEFINITELY_BUFF", 6),
        )),
    ),
    "enum__Torappu_RetroType": (
        ("int", (
            ("SIDESTORY", 0), ("BRANCHLINE", 1),
        )),
    ),
    "enum__Torappu_ActivityType": (
        ("int", (
            ("DEFAULT", 0), ("MISSION_ONLY", 1), ("CHECKIN_ONLY", 2), ("CHECKIN_ALL_PLAYER", 3), ("TYPE_ACT3D0", 4),
            ("TYPE_ACT4D0", 5), ("TYPE_ACT5D0", 6), ("TYPE_ACT5D1", 7), ("COLLECTION", 8), ("AVG_ONLY", 9),
            ("TYPE_ACT9D0", 10), ("TYPE_ACT12SIDE", 11), ("TYPE_ACT13SIDE", 12), ("TYPE_ACT17SIDE", 13),
            ("LOGIN_ONLY", 14), ("MINISTORY", 15), ("ROGUELIKE", 16), ("PRAY_ONLY", 17), ("MULTIPLAY", 18),
            ("MULTIPLAY_VERIFY2", 19), ("TYPE_ACT17D7", 20), ("GRID_GACHA", 21), ("GRID_GACHA_V2", 22),
            ("INTERLOCK", 23), ("APRIL_FOOL", 24), ("BOSS_RUSH", 25), ("TYPE_ACT20SIDE", 26), ("FLOAT_PARADE", 27),
            ("TYPE_ACT21SIDE", 28), ("MAIN_BUFF", 29), ("TYPE_ACT24SIDE", 30), ("FLIP_ONLY", 31),
            ("TYPE_ACT25SIDE", 32), ("CHECKIN_VS", 33), ("SWITCH_ONLY", 34), ("TYPE_ACT27SIDE", 35),
            ("UNIQUE_ONLY", 36), ("MAINLINE_BP", 37), ("TYPE_ACT42D0", 38), ("TYPE_ACT29SIDE", 39),
            ("BLESS_ONLY", 40), ("CHECKIN_ACCESS", 41), ("YEAR_5_GENERAL", 42), ("TYPE_ACT35SIDE", 43),
            ("VEC_BREAK", 44), ("TYPE_ACT36SIDE", 45), ("TYPE_ACT38SIDE", 46), ("AUTOCHESS_VERIFY1", 47),
            ("CHECKIN_VIDEO", 48), ("ARCADE", 49), ("MULTIPLAY_V3", 50), ("TYPE_MAINSS", 51), ("ENEMY_DUEL", 52),
            ("VEC_BREAK_V2", 53), ("TYPE_ACT42SIDE", 54), ("TYPE_ACT44SIDE", 55), ("HALFIDLE_VERIFY1", 56),
            ("TYPE_ACT45SIDE", 57), ("TEAM_QUEST", 58), ("RECRUIT_ONLY", 59), ("TYPE_ACT46SIDE", 60),
            ("AUTOCHESS_SEASON", 61), ("ARK_HUB", 62), ("ACT_FOOTBALL", 63), ("TYPE_ACT53SIDE", 64),
            ("TYPE_ACT54SIDE", 65), ("ACT_DP", 66), ("REWARD_ONLY", 67), ("AUTOCHESS", 68), ("TYPE_ACT55SIDE", 69),
            ("ENUM", 70),
        )),
    ),
    "enum__Torappu_StageType": (
        ("int", (
            ("MAIN", 0), ("DAILY", 1), ("TRAINING", 2), ("ACTIVITY", 3), ("GUIDE", 4), ("SUB", 5), ("CAMPAIGN", 6),
            ("SPECIAL_STORY", 7), ("HANDBOOK_BATTLE", 8), ("CLIMB_TOWER", 9), ("ENUM", 10),
        )),
    ),
    "enum__Torappu_LevelData_Difficulty": (
        ("int", (
            ("NONE", 0), ("NORMAL", 1), ("FOUR_STAR", 2), ("EASY", 4), ("SIX_STAR", 8), ("ALL", 15),
        )),
    ),
    "enum__Torappu_StageData_PerformanceStageFlag": (
        ("int", (
            ("NORMAL_STAGE", 0), ("PERFORMANCE_STAGE", 1),
        )),
    ),
    "enum__Torappu_StageDiffGroup": (
        ("int", (
            ("NONE", 0), ("EASY", 1), ("NORMAL", 2), ("TOUGH", 4), ("ALL", 7),
        )),
    ),
    "enum__Torappu_PlayerBattleRank": (
        ("int", (
            ("FAIL", 1), ("PASS", 2), ("COMPLETE", 3), ("ERR_ZERO", 0),
        )),
    ),
    "enum__Torappu_AppearanceStyle": (
        ("int", (
            ("MAIN_NORMAL", 0), ("MAIN_PREDEFINED", 1), ("SUB", 2), ("TRAINING", 3), ("HIGH_DIFFICULTY", 4),
            ("MIST_OPS", 5), ("SPECIAL_STORY", 6),
        )),
    ),
    "enum__Torappu_StageData_SpecialStageUnlockProgressType": (
        ("int", (
            ("ONCE", 0), ("PROGRESS", 1),
        )),
    ),
    "enum__Torappu_Act17sideData_NodeType": (
        ("int", (
            ("LANDMARK", 0), ("STORY", 1), ("BATTLE", 2), ("ENDING", 3), ("TREASURE", 4), ("EVENT", 5), ("TECH", 6),
            ("CHOICE", 7),
        )),
    ),
    "enum__Torappu_Act17sideData_TrackPointType": (
        ("int", (
            ("NONE", 0), ("MAIN", 1), ("SUB", 2),
        )),
    ),
    "enum__Torappu_Act17sideData_TreasureType": (
        ("int", (
            ("SMALL", 0), ("SPECIAL", 1),
        )),
    ),
    "enum__Torappu_ActArchiveType": (
        ("int", (
            ("NONE", 0), ("TIMELINE", 1), ("MUSIC", 2), ("PIC", 3), ("AVG", 4), ("STORY", 5), ("NEWS", 6),
            ("BUFF", 7), ("RELIC", 8), ("CAPSULE", 9), ("TRAP", 10), ("CHAT", 11), ("LANDMARK", 12), ("LOG", 13),
            ("ACTIVITY_ENTRY", 14), ("DYNAMIC_MUSIC", 15), ("DYNAMIC_PIC", 16), ("ENDBOOK", 17),
            ("DYNAMIC_STORY", 18), ("TOTEM", 19), ("CHAOS", 20), ("CHALLENGE_BOOK", 21), ("ACHIEVEMENT", 22),
            ("QUEST", 23), ("FRAGMENT", 24), ("DISASTER", 25), ("COPPER", 26), ("WRATH", 27), ("SCRAP", 28),
            ("WEATHER", 29),
        )),
    ),
    "enum__Torappu_Act17sideData_ArchiveItemUnlockCondition": (
        ("int", (
            ("NONE", 0), ("STAGE", 1), ("NODE", 2),
        )),
    ),
    "enum__Torappu_Act17sideData_ArchiveItemStageUnlockParam": (
        ("int", (
            ("NONE", 0), ("PLAYED", 1), ("PASS", 2), ("COMPLETE", 3),
        )),
    ),
    "enum__Torappu_ProfessionCategory": (
        ("int", (
            ("NONE", 0), ("WARRIOR", 1), ("SNIPER", 2), ("TANK", 4), ("MEDIC", 8), ("SUPPORT", 16), ("CASTER", 32),
            ("SPECIAL", 64), ("TOKEN", 128), ("TRAP", 256), ("PIONEER", 512),
        )),
    ),
    "enum__Torappu_BuildableType": (
        ("int", (
            ("NONE", 0), ("MELEE", 1), ("RANGED", 2), ("ALL", 3),
        )),
    ),
    "enum__Torappu_PlayerSideMask": (
        ("ubyte", (
            ("ALL", 0), ("SIDE_A", 2), ("SIDE_B", 4), ("SIDE_C", 8), ("SIDE_D", 16), ("NONE", 255),
        )),
    ),
    "enum__Torappu_MapLayerMask": (
        ("ubyte", (
            ("ALL", 0), ("LAYER_A", 2), ("LAYER_B", 4), ("LAYER_C", 8), ("LAYER_D", 16), ("NONE", 255),
        )),
    ),
    "enum__Torappu_Battle_SideType": (
        ("int", (
            ("NONE", 0), ("ALLY", 1), ("ENEMY", 2), ("BOTH_ALLY_AND_ENEMY", 3), ("NEUTRAL", 4), ("ALL", 7),
        )),
    ),
    "enum__Torappu_TileData_HeightTypeMask": (
        ("int", (
            ("NONE", 0), ("LOWLAND", 1), ("HIGHLAND", 2), ("ALL", 3),
        )),
    ),
    "enum__Torappu_Act17sideData_ChapterIconType": (
        ("int", (
            ("NORMAL", 0), ("EX", 1), ("HARD", 2),
        )),
    ),
    "enum__Torappu_Act25SideData_Act25sideTechType": (
        ("int", (
            ("TECH_1", 0), ("TECH_2", 1), ("TECH_3", 2), ("TECH_4", 3), ("TECH_NUM", 4),
        )),
    ),
    "enum__Torappu_MedalRarity": (
        ("int", (
            ("T1", 0), ("T1D5", 1), ("T2", 2), ("T2D5", 3), ("T3", 4), ("T3D5", 5),
        )),
    ),
    "enum__Torappu_MedalExpireType": (
        ("int", (
            ("NONE", 0), ("INIT", 1), ("TEMP", 2), ("PERM", 3),
        )),
    ),
    "enum__Torappu_MedalGroupType": (
        ("int", (
            ("NONE", 0), ("ALL", 1), ("PERIOD_GROUP", 2), ("EPISODES_GROUP", 3), ("LONG_TERM_GROUP", 4),
            ("ACTIVITY_GROUP", 5),
        )),
    ),
    "enum__Torappu_ItemRarity": (
        ("int", (
            ("TIER_1", 0), ("TIER_2", 1), ("TIER_3", 2), ("TIER_4", 3), ("TIER_5", 4), ("TIER_6", 5), ("E_NUM", 6),
        )),
    ),
    "enum__Torappu_ItemReslockStatus": (
        ("int", (
            ("NOT_SUPPORT_RESLOCK", 0), ("MAT_GACHA_RESLOCK_BLACKLIST", 1), ("CHAR_POTENTIAL_BLACKLIST", 2),
            ("COMMON_BLACKLIST", 999), ("CAN_RESLOCK", 1000),
        )),
    ),
    "enum__Torappu_ItemClassifyType": (
        ("int", (
            ("NONE", 0), ("CONSUME", 1), ("NORMAL", 2), ("MATERIAL", 3), ("MEMENTO", 4),
        )),
    ),
    "enum__Torappu_BuildingData_RoomType": (
        ("int", (
            ("NONE", 0), ("CONTROL", 1), ("POWER", 2), ("MANUFACTURE", 4), ("SHOP", 8), ("DORMITORY", 16),
            ("MEETING", 32), ("HIRE", 64), ("ELEVATOR", 128), ("CORRIDOR", 256), ("TRADING", 512), ("WORKSHOP", 1024),
            ("TRAINING", 2048), ("PRIVATE", 4096), ("RECYCLE", 8192), ("FUNCTIONAL", 11902), ("ALL", 16383),
        )),
    ),
    "enum__Torappu_ItemDropShopType": (
        ("int", (
            ("HGGSHD_SHOP", 0), ("LGGSHD_SHOP", 1), ("XSHD_SHOP", 2), ("EPGS_SHOP", 3), ("REP_SHOP", 4),
            ("CLASSIC_SHOP", 5),
        )),
    ),
    "enum__Torappu_VoucherDisplayType": (
        ("int", (
            ("NONE", 0), ("DIVIDE", 1),
        )),
    ),
    "enum__Torappu_CampaignStageType": (
        ("int", (
            ("NONE", 0), ("PERMANENT", 1), ("ROTATE", 2), ("TRAINING", 3),
        )),
    ),
}

# revision -> logical table -> (root table, {table name: TABLES variant}, {enum name: ENUMS variant})
LAYOUTS = {
    "f05471a": {
        "retro": (
            "clz_Torappu_RetroStageTable",
            {
                "dict__string__string": 0, "clz_Torappu_StageValidInfo": 0,
                "dict__string__clz_Torappu_StageValidInfo": 0, "clz_Torappu_ItemBundle": 0,
                "clz_Torappu_WeightItemBundle": 0, "list_clz_Torappu_WeightItemBundle": 0,
                "clz_Torappu_StageData_DisplayRewards": 0, "clz_Torappu_StageData_DisplayDetailRewards": 0,
                "clz_Torappu_StageData_StageDropInfo": 0, "clz_Torappu_RetroStageOverrideInfo": 0,
                "dict__string__clz_Torappu_RetroStageOverrideInfo": 0, "clz_Torappu_RetroActData": 0,
                "dict__string__clz_Torappu_RetroActData": 0, "clz_Torappu_RetroTrailRewardItem": 0,
                "clz_Torappu_RetroTrailData": 0, "dict__string__clz_Torappu_RetroTrailData": 0,
                "clz_Torappu_StageData_ConditionDesc": 0, "clz_Torappu_StageData_ExtraConditionDesc": 0,
                "dict__int__string": 0, "clz_Torappu_StageData_SpecialProgressInfo": 0,
                "clz_Torappu_StageData_SpecialStoryInfo": 0, "clz_Torappu_StageData": 0,
                "dict__string__clz_Torappu_StageData": 0, "clz_Torappu_RetroTrailRuleData": 0,
                "clz_Torappu_Act17sideData_PlaceData": 0, "dict__string__clz_Torappu_Act17sideData_PlaceData": 0,
                "clz_Torappu_Act17sideData_NodeInfoData": 0,
                "dict__string__clz_Torappu_Act17sideData_NodeInfoData": 0,
                "clz_Torappu_Act17sideData_LandmarkNodeData": 0,
                "dict__string__clz_Torappu_Act17sideData_LandmarkNodeData": 0,
                "clz_Torappu_Act17sideData_StoryNodeData": 0,
                "dict__string__clz_Torappu_Act17sideData_StoryNodeData": 0,
                "clz_Torappu_Act17sideData_BattleNodeData": 0,
                "dict__string__clz_Torappu_Act17sideData_BattleNodeData": 0,
                "clz_Torappu_Act17sideData_TreasureNodeData": 0,
                "dict__string__clz_Torappu_Act17sideData_TreasureNodeData": 0,
                "clz_Torappu_Act17sideData_EventNodeData": 0,
                "dict__string__clz_Torappu_Act17sideData_EventNodeData": 0,
                "clz_Torappu_Act17sideData_TechNodeData": 0,
                "dict__string__clz_Torappu_Act17sideData_TechNodeData": 0,
                "clz_Torappu_Act17sideData_ChoiceNodeOptionData": 0, "clz_Torappu_Act17sideData_ChoiceNodeData": 0,
                "dict__string__clz_Torappu_Act17sideData_ChoiceNodeData": 0, "clz_Torappu_Act17sideData_EventData": 0,
                "dict__string__clz_Torappu_Act17sideData_EventData": 0,
                "clz_Torappu_Act17sideData_ArchiveItemUnlockData": 0,
                "dict__string__clz_Torappu_Act17sideData_ArchiveItemUnlockData": 0,
                "clz_Torappu_Act17sideData_TechTreeData": 0,
                "dict__string__clz_Torappu_Act17sideData_TechTreeData": 0, "clz_Torappu_RuneData_Selector": 0,
                "clz_Torappu_Blackboard_DataPair": 0, "clz_Torappu_RuneData": 0,
                "clz_Torappu_RuneTable_PackedRuneData": 0, "clz_Torappu_Act17sideData_TechTreeBranchData": 0,
                "dict__string__clz_Torappu_Act17sideData_TechTreeBranchData": 0,
                "clz_Torappu_Act17sideData_MainlineChapterData": 0,
                "dict__string__clz_Torappu_Act17sideData_MainlineChapterData": 0,
                "clz_Torappu_Act17sideData_MainlineData": 0,
                "dict__string__clz_Torappu_Act17sideData_MainlineData": 0, "clz_Torappu_Act17sideData_ZoneData": 0,
                "clz_Torappu_Act17sideData_ConstData": 0, "clz_Torappu_Act17sideData": 0,
                "dict__string__clz_Torappu_Act17sideData": 0, "clz_Torappu_Act25SideData_BattlePerformanceData": 0,
                "dict__string__clz_Torappu_Act25SideData_BattlePerformanceData": 0,
                "clz_Torappu_ActivityCustomData_Act25sideCustomData": 0,
                "dict__string__clz_Torappu_ActivityCustomData_Act25sideCustomData": 0,
                "clz_Torappu_Act20SideData_ResidentCartData": 0,
                "dict__string__clz_Torappu_Act20SideData_ResidentCartData": 0, "clz_Torappu_Act20SideData": 0,
                "dict__string__clz_Torappu_Act20SideData": 0, "clz_Torappu_Act21SideData_ZoneAddtionData": 0,
                "dict__string__clz_Torappu_Act21SideData_ZoneAddtionData": 0,
                "clz_Torappu_Act21SideData_ConstData": 0, "clz_Torappu_Act21SideData": 0,
                "dict__string__clz_Torappu_Act21SideData": 0, "clz_Torappu_ActivityCustomData": 0,
                "dict__int__int": 0, "clz_Torappu_RetroStageTable": 0,
            },
            {
                "enum__Torappu_ItemType": 0, "enum__Torappu_StageDropType": 0, "enum__Torappu_OccPer": 0,
                "enum__Torappu_RetroType": 0, "enum__Torappu_ActivityType": 0, "enum__Torappu_StageType": 0,
                "enum__Torappu_LevelData_Difficulty": 0, "enum__Torappu_StageData_PerformanceStageFlag": 0,
                "enum__Torappu_StageDiffGroup": 0, "enum__Torappu_PlayerBattleRank": 0,
                "enum__Torappu_AppearanceStyle": 0, "enum__Torappu_StageData_SpecialStageUnlockProgressType": 0,
                "enum__Torappu_Act17sideData_NodeType": 0, "enum__Torappu_Act17sideData_TrackPointType": 0,
                "enum__Torappu_Act17sideData_TreasureType": 0, "enum__Torappu_ActArchiveType": 0,
                "enum__Torappu_Act17sideData_ArchiveItemUnlockCondition": 0,
                "enum__Torappu_Act17sideData_ArchiveItemStageUnlockParam": 0, "enum__Torappu_ProfessionCategory": 0,
                "enum__Torappu_BuildableType": 0, "enum__Torappu_PlayerSideMask": 0, "enum__Torappu_MapLayerMask": 0,
                "enum__Torappu_Battle_SideType": 0, "enum__Torappu_TileData_HeightTypeMask": 0,
                "enum__Torappu_Act17sideData_ChapterIconType": 0, "enum__Torappu_Act25SideData_Act25sideTechType": 0,
            },
        ),
        "medal": (
            "clz_Torappu_MedalData",
            {
                "clz_Torappu_MedalExpireTime": 0, "clz_Torappu_ItemBundle": 0, "clz_Torappu_MedalRewardGroupData": 0,
                "clz_Torappu_MedalPerData": 0, "clz_Torappu_MedalSubTypeData": 0, "clz_Torappu_MedalGroupData": 0,
                "clz_Torappu_MedalTypeData": 0, "dict__string__clz_Torappu_MedalTypeData": 0,
                "clz_Torappu_MedalLinkData": 0, "dict__string__clz_Torappu_MedalLinkData": 0,
                "clz_Torappu_MedalGroupTypeData": 0, "dict__int__clz_Torappu_MedalGroupTypeData": 0,
                "clz_Torappu_MedalConstData": 0, "clz_Torappu_MedalData": 0,
            },
            {
                "enum__Torappu_MedalRarity": 0, "enum__Torappu_MedalExpireType": 0, "enum__Torappu_ItemType": 0,
                "enum__Torappu_MedalGroupType": 0,
            },
        ),
        "item": (
            "clz_Torappu_InventoryData",
            {
                "clz_Torappu_ItemData_StageDropInfo": 0, "clz_Torappu_ItemData_BuildingProductInfo": 0,
                "clz_Torappu_ItemData_VoucherRelateInfo": 0, "clz_Torappu_ItemData_ShopRelateInfo": 0,
                "clz_Torappu_ItemData": 0, "dict__string__clz_Torappu_ItemData": 0, "clz_Torappu_ExpItemFeature": 0,
                "dict__string__clz_Torappu_ExpItemFeature": 0, "dict__string__string": 0,
                "dict__int__list_dict__string__string": 0, "clz_Torappu_ApSupplyFeature": 0,
                "dict__string__clz_Torappu_ApSupplyFeature": 0, "clz_Torappu_CharVoucherItemFeature": 0,
                "dict__string__clz_Torappu_CharVoucherItemFeature": 0, "dict__string__int": 0,
                "clz_Torappu_ItemBundle": 0, "clz_Torappu_UniCollectionInfo": 0,
                "dict__string__clz_Torappu_UniCollectionInfo": 0, "clz_Torappu_ItemPackInfo": 0,
                "dict__string__clz_Torappu_ItemPackInfo": 0, "clz_Torappu_FullPotentialCharacterInfo": 0,
                "dict__string__clz_Torappu_FullPotentialCharacterInfo": 0,
                "clz_Torappu_ActivityPotentialCharacterInfo": 0,
                "dict__string__clz_Torappu_ActivityPotentialCharacterInfo": 0, "clz_Torappu_FavorCharacterInfo": 0,
                "dict__string__clz_Torappu_FavorCharacterInfo": 0, "clz_Torappu_InventoryData": 0,
            },
            {
                "enum__Torappu_ItemRarity": 0, "enum__Torappu_ItemReslockStatus": 0,
                "enum__Torappu_ItemClassifyType": 0, "enum__Torappu_ItemType": 0, "enum__Torappu_OccPer": 0,
                "enum__Torappu_BuildingData_RoomType": 0, "enum__Torappu_ItemDropShopType": 0,
                "enum__Torappu_VoucherDisplayType": 0,
            },
        ),
        "campaign": (
            "clz_Torappu_CampaignTable",
            {
                "clz_Torappu_ItemBundle": 0, "clz_Torappu_CampaignData_BreakRewardLadder": 0,
                "clz_Torappu_WeightItemBundle": 0, "list_clz_Torappu_WeightItemBundle": 0,
                "clz_Torappu_StageData_DisplayDetailRewards": 0, "clz_Torappu_CampaignData_CampaignDropInfo": 0,
                "clz_Torappu_CampaignData_DropLadder": 0, "clz_Torappu_CampaignData_GainLadder": 0,
                "clz_Torappu_StageData_DisplayRewards": 0, "clz_Torappu_CampaignData_DropGainInfo": 0,
                "dict__enum__Torappu_CampaignStageType__clz_Torappu_CampaignData_DropGainInfo": 0,
                "clz_Torappu_CampaignData": 0, "dict__string__clz_Torappu_CampaignData": 0,
                "clz_Torappu_CampaignGroupData": 0, "dict__string__clz_Torappu_CampaignGroupData": 0,
                "clz_Torappu_CampaignRegionData": 0, "dict__string__clz_Torappu_CampaignRegionData": 0,
                "clz_Torappu_CampaignZoneData": 0, "dict__string__clz_Torappu_CampaignZoneData": 0,
                "clz_Torappu_CampaignMissionData": 0, "dict__string__clz_Torappu_CampaignMissionData": 0,
                "dict__string__int": 0, "clz_Torappu_CampaignConstTable": 0,
                "clz_Torappu_CampaignRotateOpenTimeData": 0, "clz_Torappu_CampaignTrainingOpenTimeData": 0,
                "clz_Torappu_CampaignTrainingAllOpenTimeData": 0, "clz_UnityEngine_Vector2": 0,
                "clz_Torappu_CampaignStageMapData": 0, "dict__string__clz_Torappu_CampaignStageMapData": 0,
                "dict__string__list_dict__string__clz_Torappu_CampaignStageMapData": 0,
                "clz_Torappu_CampaignTable": 0,
            },
            {
                "enum__Torappu_ItemType": 0, "enum__Torappu_CampaignStageType": 0, "enum__Torappu_StageDropType": 0,
                "enum__Torappu_OccPer": 0,
            },
        ),
    },
}
