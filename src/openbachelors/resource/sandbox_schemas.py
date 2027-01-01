"""Client table layouts of the vendored sandbox_perm table schema revisions. Generated; never edit.

Derived from FBS/sandbox_perm_table.fbs of
OpenArknightsFBS (https://github.com/MooncellWiki/OpenArknightsFBS), at these commits:
  f05471a  f05471ac6d2f2d5a9e249dc7b6cf8cde30880bb0
That repository carries no licence file (its README has no licence section); the layouts are vendored
with attribution, and the licence question is recorded, not resolved.
Regenerate: PYTHONPATH=src python -B -m openbachelors.tool.gen_table_schemas
  --fbs <OpenArknightsFBS checkout> --sandbox
"""

REVISIONS = ("f05471a",)
SOURCE = {
    "repository": "https://github.com/MooncellWiki/OpenArknightsFBS",
    "paths": {
        "sandbox_perm": "FBS/sandbox_perm_table.fbs",
    },
    "commits": {
        "f05471a": "f05471ac6d2f2d5a9e249dc7b6cf8cde30880bb0",
    },
}

# table name -> distinct ordered ((field, type), ...) layouts;
# a type is a scalar, string, table or enum name, or [type]
TABLES = {
    "clz_Torappu_SandboxPermBasicData_HomeEntryDisplayData": (
        (
            ("displayId", "string"), ("topicId", "string"), ("startTs", "long"), ("endTs", "long"),
        ),
    ),
    "clz_Torappu_SandboxPermEnrollPointData": (
        (
            ("enrollPointId", "string"), ("enrollTime", "long"),
        ),
    ),
    "dict__string__clz_Torappu_SandboxPermEnrollPointData": (
        (
            ("key", "string"), ("value", "clz_Torappu_SandboxPermEnrollPointData"),
        ),
    ),
    "clz_Torappu_SandboxPermBasicData": (
        (
            ("topicId", "string"), ("topicTemplate", "enum__Torappu_SandboxPermTemplateType"),
            ("topicName", "string"), ("topicStartTime", "long"), ("fullStoredTime", "long"), ("sortId", "int"),
            ("priceItemId", "string"), ("templateShopId", "string"),
            ("homeEntryDisplayData", "[clz_Torappu_SandboxPermBasicData_HomeEntryDisplayData]"),
            ("webBusType", "string"), ("medalGroupId", "string"), ("showMedalId", "string"),
            ("description", "string"), ("enrollPoints", "[dict__string__clz_Torappu_SandboxPermEnrollPointData]"),
        ),
    ),
    "dict__string__clz_Torappu_SandboxPermBasicData": (
        (
            ("key", "string"), ("value", "clz_Torappu_SandboxPermBasicData"),
        ),
    ),
    "clz_Torappu_SandboxV2NodeData": (
        (
            ("minDistance", "float"),
        ),
    ),
    "dict__string__clz_Torappu_SandboxV2NodeData": (
        (
            ("key", "string"), ("value", "clz_Torappu_SandboxV2NodeData"),
        ),
    ),
    "clz_UnityEngine_Vector2": (
        (
            ("x", "float"), ("y", "float"),
        ),
    ),
    "list_int": (
        (
            ("values", "[int]"),
        ),
    ),
    "clz_Torappu_SandboxV2MapZoneData": (
        (
            ("zoneId", "string"), ("center", "clz_UnityEngine_Vector2"), ("vertices", "[clz_UnityEngine_Vector2]"),
            ("triangles", "[list_int]"), ("hasBorder", "bool"),
        ),
    ),
    "dict__string__clz_Torappu_SandboxV2MapZoneData": (
        (
            ("key", "string"), ("value", "clz_Torappu_SandboxV2MapZoneData"),
        ),
    ),
    "clz_Torappu_SandboxV2MapConfig": (
        (
            ("isRift", "bool"), ("isGuide", "bool"), ("cameraBoundMin", "clz_UnityEngine_Vector2"),
            ("cameraBoundMax", "clz_UnityEngine_Vector2"), ("cameraMaxNormalizedZoom", "float"),
            ("backgroundId", "string"),
        ),
    ),
    "clz_Torappu_SandboxV2MapData": (
        (
            ("nodes", "[dict__string__clz_Torappu_SandboxV2NodeData]"),
            ("zones", "[dict__string__clz_Torappu_SandboxV2MapZoneData]"),
            ("mapConfig", "clz_Torappu_SandboxV2MapConfig"), ("centerNodeId", "string"),
            ("monthModeNodeId", "string"),
        ),
    ),
    "dict__string__clz_Torappu_SandboxV2MapData": (
        (
            ("key", "string"), ("value", "clz_Torappu_SandboxV2MapData"),
        ),
    ),
    "clz_Torappu_SandboxV2ItemTrapData": (
        (
            ("itemId", "string"), ("trapId", "string"), ("trapPhase", "int"), ("trapLevel", "int"),
            ("skillIndex", "int"), ("skillLevel", "int"), ("buildingLevel", "int"), ("updatedItemId", "string"),
            ("minLevelItemId", "string"), ("baseItemName", "string"),
            ("itemType", "enum__Torappu_SandboxV2TrapItemType"), ("itemTag", "enum__Torappu_SandboxV2ItemTrapTag"),
            ("buffId", "string"),
        ),
    ),
    "dict__string__clz_Torappu_SandboxV2ItemTrapData": (
        (
            ("key", "string"), ("value", "clz_Torappu_SandboxV2ItemTrapData"),
        ),
    ),
    "clz_Torappu_SandboxV2ItemTrapTagData": (
        (
            ("tag", "enum__Torappu_SandboxV2ItemTrapTag"), ("tagName", "string"), ("tagPic", "string"),
            ("sortId", "int"),
        ),
    ),
    "dict__string__clz_Torappu_SandboxV2ItemTrapTagData": (
        (
            ("key", "string"), ("value", "clz_Torappu_SandboxV2ItemTrapTagData"),
        ),
    ),
    "clz_Torappu_SandboxBuildingItemData": (
        (
            ("itemId", "string"), ("itemRarity", "int"),
        ),
    ),
    "dict__string__clz_Torappu_SandboxBuildingItemData": (
        (
            ("key", "string"), ("value", "clz_Torappu_SandboxBuildingItemData"),
        ),
    ),
    "dict__string__int": (
        (
            ("key", "string"), ("value", "int"),
        ),
    ),
    "clz_Torappu_SandboxV2CraftItemData": (
        (
            ("itemId", "string"), ("type", "enum__Torappu_SandboxV2CraftItemType"), ("buildingUnlockDesc", "string"),
            ("materialItems", "[dict__string__int]"), ("upgradeItems", "[dict__string__int]"), ("outputRatio", "int"),
            ("withdrawRatio", "int"), ("repairCost", "int"), ("isHidden", "bool"), ("craftGroupId", "string"),
            ("recipeLevel", "int"),
        ),
    ),
    "dict__string__clz_Torappu_SandboxV2CraftItemData": (
        (
            ("key", "string"), ("value", "clz_Torappu_SandboxV2CraftItemData"),
        ),
    ),
    "clz_Torappu_SandboxV2LivestockData": (
        (
            ("livestockItemId", "string"), ("shinyLivestockItemId", "string"), ("livestockEnemyId", "string"),
            ("targetFenceId", "string"),
        ),
    ),
    "dict__string__clz_Torappu_SandboxV2LivestockData": (
        (
            ("key", "string"), ("value", "clz_Torappu_SandboxV2LivestockData"),
        ),
    ),
    "clz_Torappu_SandboxV2CraftGroupData": (
        (
            ("items", "[string]"),
        ),
    ),
    "dict__string__clz_Torappu_SandboxV2CraftGroupData": (
        (
            ("key", "string"), ("value", "clz_Torappu_SandboxV2CraftGroupData"),
        ),
    ),
    "clz_Torappu_SandboxV2AlchemyMaterialData": (
        (
            ("itemId", "string"), ("count", "int"),
        ),
    ),
    "clz_Torappu_SandboxV2AlchemyRecipeData": (
        (
            ("recipeId", "string"), ("materials", "[clz_Torappu_SandboxV2AlchemyMaterialData]"), ("itemId", "string"),
            ("onceAlchemyRatio", "int"), ("recipeLevel", "int"), ("unlockDesc", "string"),
        ),
    ),
    "dict__string__clz_Torappu_SandboxV2AlchemyRecipeData": (
        (
            ("key", "string"), ("value", "clz_Torappu_SandboxV2AlchemyRecipeData"),
        ),
    ),
    "clz_Torappu_SandboxV2DrinkMatData": (
        (
            ("id", "string"), ("type", "enum__Torappu_SandboxPermItemType"), ("count", "int"),
        ),
    ),
    "dict__string__clz_Torappu_SandboxV2DrinkMatData": (
        (
            ("key", "string"), ("value", "clz_Torappu_SandboxV2DrinkMatData"),
        ),
    ),
    "clz_Torappu_SandboxFoodMatData": (
        (
            ("id", "string"), ("type", "enum__Torappu_SandboxFoodMatType"),
            ("attribute", "enum__Torappu_SandboxFoodAttribute"),
            ("variantType", "enum__Torappu_SandboxFoodVariantType"), ("bonusDuration", "int"), ("buffDesc", "string"),
            ("sortId", "int"),
        ),
    ),
    "dict__string__clz_Torappu_SandboxFoodMatData": (
        (
            ("key", "string"), ("value", "clz_Torappu_SandboxFoodMatData"),
        ),
    ),
    "clz_Torappu_SandboxFoodRecipeData": (
        (
            ("foodId", "string"), ("mats", "[string]"),
        ),
    ),
    "clz_Torappu_SandboxFoodVariantData": (
        (
            ("type", "enum__Torappu_SandboxFoodVariantType"), ("name", "string"), ("usage", "string"),
        ),
    ),
    "clz_Torappu_SandboxFoodData": (
        (
            ("id", "string"), ("attributes", "[enum__Torappu_SandboxFoodAttribute]"),
            ("recipes", "[clz_Torappu_SandboxFoodRecipeData]"), ("variants", "[clz_Torappu_SandboxFoodVariantData]"),
            ("duration", "int"), ("sortId", "int"),
        ),
    ),
    "dict__string__clz_Torappu_SandboxFoodData": (
        (
            ("key", "string"), ("value", "clz_Torappu_SandboxFoodData"),
        ),
    ),
    "clz_Torappu_SandboxV2NodeTypeData": (
        (
            ("nodeType", "enum__Torappu_SandboxV2NodeType"), ("name", "string"), ("iconId", "string"),
        ),
    ),
    "dict__string__clz_Torappu_SandboxV2NodeTypeData": (
        (
            ("key", "string"), ("value", "clz_Torappu_SandboxV2NodeTypeData"),
        ),
    ),
    "clz_Torappu_SandboxV2NodeUpgradeData": (
        (
            ("nodeUpgradeId", "string"), ("name", "string"), ("description", "string"), ("upgradeDesc", "string"),
            ("upgradeTips", "string"), ("itemType", "enum__Torappu_SandboxPermItemType"),
            ("itemTag", "enum__Torappu_SandboxV2ItemTrapTag"), ("itemCnt", "int"), ("itemRarity", "int"),
        ),
    ),
    "dict__string__clz_Torappu_SandboxV2NodeUpgradeData": (
        (
            ("key", "string"), ("value", "clz_Torappu_SandboxV2NodeUpgradeData"),
        ),
    ),
    "clz_Torappu_SandboxV2WeatherData": (
        (
            ("weatherId", "string"), ("name", "string"), ("weatherLevel", "int"),
            ("weatherType", "enum__Torappu_SandboxV2WeatherType"), ("weatherTypeName", "string"),
            ("weatherIconId", "string"), ("functionDesc", "string"), ("description", "string"), ("buffId", "string"),
        ),
    ),
    "dict__string__clz_Torappu_SandboxV2WeatherData": (
        (
            ("key", "string"), ("value", "clz_Torappu_SandboxV2WeatherData"),
        ),
    ),
    "clz_Torappu_SandboxV2StageData": (
        (
            ("stageId", "string"), ("levelId", "string"), ("code", "string"), ("name", "string"),
            ("description", "string"), ("actionCost", "int"), ("actionCostEnemyRush", "int"),
        ),
    ),
    "dict__string__clz_Torappu_SandboxV2StageData": (
        (
            ("key", "string"), ("value", "clz_Torappu_SandboxV2StageData"),
        ),
    ),
    "clz_Torappu_SandboxV2ZoneData": (
        (
            ("zoneId", "string"), ("zoneName", "string"), ("displayName", "bool"), ("appellation", "string"),
        ),
    ),
    "dict__string__clz_Torappu_SandboxV2ZoneData": (
        (
            ("key", "string"), ("value", "clz_Torappu_SandboxV2ZoneData"),
        ),
    ),
    "clz_Torappu_SandboxV2NodeBuffData": (
        (
            ("runeId", "string"), ("name", "string"), ("description", "string"), ("extra", "string"),
            ("iconId", "string"),
        ),
    ),
    "dict__string__clz_Torappu_SandboxV2NodeBuffData": (
        (
            ("key", "string"), ("value", "clz_Torappu_SandboxV2NodeBuffData"),
        ),
    ),
    "clz_Torappu_SandboxV2RewardItemConfigData": (
        (
            ("rewardItem", "string"), ("rewardType", "enum__Torappu_SandboxPermItemType"),
        ),
    ),
    "clz_Torappu_SandboxV2RewardData": (
        (
            ("rewardList", "[clz_Torappu_SandboxV2RewardItemConfigData]"),
        ),
    ),
    "dict__string__clz_Torappu_SandboxV2RewardData": (
        (
            ("key", "string"), ("value", "clz_Torappu_SandboxV2RewardData"),
        ),
    ),
    "clz_Torappu_SandboxV2RewardCommonConfig": (
        (
            ("rewardItemId", "string"), ("rewardItemType", "enum__Torappu_SandboxPermItemType"), ("count", "int"),
        ),
    ),
    "dict__string__clz_Torappu_SandboxV2RewardCommonConfig": (
        (
            ("key", "string"), ("value", "clz_Torappu_SandboxV2RewardCommonConfig"),
        ),
    ),
    "clz_Torappu_SandboxV2RewardConfigGroupData": (
        (
            ("stageMapPreviewRewardDict", "[dict__string__clz_Torappu_SandboxV2RewardData]"),
            ("stageDetailPreviewRewardDict", "[dict__string__clz_Torappu_SandboxV2RewardData]"),
            ("trapRewardDict", "[dict__string__clz_Torappu_SandboxV2RewardCommonConfig]"),
            ("enemyRewardDict", "[dict__string__clz_Torappu_SandboxV2RewardCommonConfig]"),
            ("unitPreviewRewardDict", "[dict__string__clz_Torappu_SandboxV2RewardData]"),
            ("stageRewardDict", "[dict__string__clz_Torappu_SandboxV2RewardData]"),
            ("rushPreviewRewardDict", "[dict__string__clz_Torappu_SandboxV2RewardData]"),
        ),
    ),
    "clz_Torappu_SandboxV2FloatIconData": (
        (
            ("picId", "string"), ("picName", "string"),
        ),
    ),
    "dict__string__clz_Torappu_SandboxV2FloatIconData": (
        (
            ("key", "string"), ("value", "clz_Torappu_SandboxV2FloatIconData"),
        ),
    ),
    "clz_Torappu_SandboxV2EnemyRushTypeData": (
        (
            ("type", "enum__Torappu_SandboxV2EnemyRushType"), ("description", "string"), ("sortId", "int"),
        ),
    ),
    "dict__string__clz_Torappu_SandboxV2EnemyRushTypeData": (
        (
            ("key", "string"), ("value", "clz_Torappu_SandboxV2EnemyRushTypeData"),
        ),
    ),
    "clz_Torappu_SandboxV2BattleRushEnemyConfig": (
        (
            ("enemyKey", "string"), ("branchId", "string"), ("count", "int"), ("interval", "float"),
            ("preDelay", "float"),
        ),
    ),
    "clz_Torappu_SandboxV2BattleRushEnemyGroupConfig": (
        (
            ("enemyGroupKey", "string"), ("enemy", "[clz_Torappu_SandboxV2BattleRushEnemyConfig]"),
            ("dynamicEnemy", "[string]"),
        ),
    ),
    "dict__enum__Torappu_SandboxV2EnemyRushType__list_clz_Torappu_SandboxV2BattleRushEnemyGroupConfig": (
        (
            ("key", "enum__Torappu_SandboxV2EnemyRushType"),
            ("value", "[clz_Torappu_SandboxV2BattleRushEnemyGroupConfig]"),
        ),
    ),
    "clz_Torappu_SandboxV2BattleRushEnemyData_RushEnemyDBRef": (
        (
            ("id", "string"), ("level", "int"),
        ),
    ),
    "clz_Torappu_SandboxV2BattleRushEnemyData": (
        (
            ("rushEnemyGroupConfigs", "[dict__enum__Torappu_SandboxV2EnemyRushType__list_clz_Torappu_SandboxV2BattleRushEnemyGroupConfig]"),
            ("rushEnemyDbRef", "[clz_Torappu_SandboxV2BattleRushEnemyData_RushEnemyDBRef]"),
        ),
    ),
    "clz_Torappu_SandboxV2GameConst": (
        (
            ("mainMapId", "string"), ("baseTrapId", "string"), ("portableTrapId", "string"), ("doorTrapId", "string"),
            ("mineTrapId", "string"), ("neutralBossEnemyId", "[string]"), ("nestTrapId", "string"),
            ("shopNpcName", "string"), ("daysBetweenAssessment", "int"), ("portableConstructUnlockLevel", "int"),
            ("outpostConstructUnlockLevel", "int"), ("maxEnemyCountSameTimeInRush", "int"),
            ("maxPreDelayTimeInRush", "float"), ("maxSaveCnt", "int"), ("firstSeasonDuration", "int"),
            ("seasonTransitionLoop", "[enum__Torappu_SandboxV2SeasonType]"), ("seasonDurationLoop", "[int]"),
            ("firstSeasonStartAngle", "float"), ("seasonTransitionAngleLoop", "[float]"), ("seasonAngle", "float"),
            ("battleItemDesc", "string"), ("foodDesc", "string"), ("multipleSurvivalDayDesc", "string"),
            ("multipleTips", "string"), ("techProgressScore", "int"), ("otherEnemyRushName", "string"),
            ("surviveDayText", "string"), ("survivePeriodText", "string"), ("surviveScoreText", "string"),
            ("actionPointScoreText", "string"), ("nodeExploreDesc", "string"), ("dungeonExploreDesc", "string"),
            ("nodeCompleteDesc", "string"), ("noRiftDungeonDesc", "string"), ("baseRushedDesc", "string"),
            ("riftBaseDesc", "string"), ("riftBaseRushedDesc", "string"),
            ("dungeonTriggeredGuideQuestList", "[string]"), ("noLogInEnemyStatsEnemyId", "[string]"),
        ),
    ),
    "clz_Torappu_ItemBundle": (
        (
            ("id", "string"), ("count", "int"), ("type", "enum__Torappu_ItemType"),
        ),
    ),
    "dict__string__string": (
        (
            ("key", "string"), ("value", "string"),
        ),
    ),
    "clz_Torappu_SandboxV2DiffModeData": (
        (
            ("title", "string"), ("desc", "string"), ("buffList", "[string]"), ("detailList", "string"),
            ("sortId", "int"),
        ),
    ),
    "clz_Torappu_SandboxV2BasicConst": (
        (
            ("staminaItemId", "string"), ("goldItemId", "string"), ("dimensioncoinItemId", "string"),
            ("alwaysShowItemIdsConstruct", "[string]"), ("alwaysShowItemIds", "[string]"),
            ("bagBottomBarResType", "[string]"), ("failedCookFood", "string"), ("maxFoodDuration", "int"),
            ("drinkCostOnce", "int"), ("drinkMakeLimit", "int"), ("specialMatWater", "string"),
            ("workbenchMakeLimit", "int"), ("logisticsPosLimit", "int"), ("logisticsUnlockLevel", "int"),
            ("logisticsDrinkCost", "int"), ("logisticsEvacuateTips", "string"),
            ("logisticsEvacuateWarning", "string"), ("baseRepairCost", "int"), ("portRepairCost", "int"),
            ("unitFenceLimit", "int"), ("unitRareFenceLimit", "int"), ("cageId", "string"), ("fenceId", "string"),
            ("rareFenceId", "string"), ("monthlyRushEntryText1", "string"), ("monthlyEntryUnlockText", "string"),
            ("monthlyEntryRiftText", "string"), ("monthlyRushIntro", "string"),
            ("monthlyCoin", "clz_Torappu_ItemBundle"), ("charRarityColorList", "[string]"),
            ("squadCharCapacity", "int"), ("totalSquadCnt", "int"), ("toolboxCapacity", "int"),
            ("toolCntLimitInSquad", "int"), ("miniSquadCharCapacity", "int"), ("miniSquadDrinkCost", "int"),
            ("normalSquadDrinkCost", "int"), ("emptySquadDrinkCost", "int"), ("achieveTypeAll", "string"),
            ("constructModeBgmHome", "string"), ("battleBgmCollect", "string"), ("battleBgmHunt", "string"),
            ("battleBgmEnemyRush", "string"), ("battleBgmBossRush", "string"), ("imgLoadingNormalName", "string"),
            ("imgLoadingBaseName", "string"), ("imgUnloadingBaseName", "string"), ("isChallengeOpen", "bool"),
            ("isRacingOpen", "bool"), ("hasExploreMode", "bool"), ("exploreModeBuffDescs", "[string]"),
            ("modeSelectTips", "string"), ("stringRes", "[dict__string__string]"),
            ("diffList", "[clz_Torappu_SandboxV2DiffModeData]"), ("battlePreloadEnemies", "[string]"),
            ("battleExcludedTrapsInRush", "[string]"),
        ),
    ),
    "clz_Torappu_SandboxV2RiftConst": (
        (
            ("refreshRate", "int"), ("randomDungeonId", "string"), ("huntDungeonId", "string"),
            ("subTargetRewardId", "string"), ("preyQuestRewardId", "string"),
            ("dungeonSeasonId", "enum__Torappu_SandboxV2SeasonType"), ("fixedDungeonTypeName", "string"),
            ("randomDungeonTypeName", "string"), ("preyDungeonTypeName", "string"), ("noTeamDescription", "string"),
            ("noTeamName", "string"), ("noTeamBackgroundId", "string"), ("noTeamSmallIconId", "string"),
            ("noTeamBigIconId", "string"), ("messengerEnemyId", "string"), ("riftRushEnemyGroupLimit", "int"),
            ("riftRushSpawnCd", "int"),
        ),
    ),
    "clz_Torappu_SandboxV2DevelopmentConst": (
        (
            ("techPointsTotal", "int"),
        ),
    ),
    "clz_Torappu_TipData": (
        (
            ("tip", "string"), ("weight", "float"), ("category", "enum__Torappu_TipData_Category"),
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
    "dict__string__clz_Torappu_RuneTable_PackedRuneData": (
        (
            ("key", "string"), ("value", "clz_Torappu_RuneTable_PackedRuneData"),
        ),
    ),
    "clz_Torappu_LegacyInLevelRuneData": (
        (
            ("difficultyMask", "enum__Torappu_LevelData_Difficulty"), ("key", "string"),
            ("professionMask", "enum__Torappu_ProfessionCategory"), ("buildableMask", "enum__Torappu_BuildableType"),
            ("blackboard", "[clz_Torappu_Blackboard_DataPair]"),
        ),
    ),
    "dict__string__list_clz_Torappu_LegacyInLevelRuneData": (
        (
            ("key", "string"), ("value", "[clz_Torappu_LegacyInLevelRuneData]"),
        ),
    ),
    "clz_Torappu_SandboxV2QuestData": (
        (
            ("questId", "string"), ("questLine", "string"), ("questTitle", "string"), ("questDesc", "string"),
            ("questTargetDesc", "string"), ("isDisplay", "bool"),
            ("questRouteType", "enum__Torappu_SandboxV2QuestRouteType"),
            ("questLineType", "enum__Torappu_SandboxV2QuestLineType"), ("questRouteParam", "string"),
            ("showProgressIndex", "int"),
        ),
    ),
    "dict__string__clz_Torappu_SandboxV2QuestData": (
        (
            ("key", "string"), ("value", "clz_Torappu_SandboxV2QuestData"),
        ),
    ),
    "dict__enum__Torappu_BattleDialogType__string": (
        (
            ("key", "enum__Torappu_BattleDialogType"), ("value", "string"),
        ),
    ),
    "clz_Torappu_SandboxV2NpcData": (
        (
            ("npcId", "string"), ("trapId", "string"), ("npcType", "enum__Torappu_SandboxV2NpcType"),
            ("dialogIds", "[dict__enum__Torappu_BattleDialogType__string]"), ("npcLocation", "[int]"),
            ("npcOrientation", "enum__Torappu_SharedConsts_Direction"), ("picId", "string"), ("picName", "string"),
            ("showPic", "bool"), ("reactSkillIndex", "int"),
        ),
    ),
    "dict__string__clz_Torappu_SandboxV2NpcData": (
        (
            ("key", "string"), ("value", "clz_Torappu_SandboxV2NpcData"),
        ),
    ),
    "clz_Torappu_SandboxV2DialogData": (
        (
            ("dialogId", "string"), ("avgId", "string"),
        ),
    ),
    "dict__string__clz_Torappu_SandboxV2DialogData": (
        (
            ("key", "string"), ("value", "clz_Torappu_SandboxV2DialogData"),
        ),
    ),
    "clz_Torappu_SandboxV2QuestLineData": (
        (
            ("questLineId", "string"), ("questLineTitle", "string"),
            ("questLineType", "enum__Torappu_SandboxV2QuestLineType"),
            ("questLineBadgeType", "enum__Torappu_SandboxV2QuestLineBadgeType"),
            ("questLineScopeType", "enum__Torappu_SandboxV2QuestLineScopeType"), ("questLineDesc", "string"),
            ("sortId", "int"),
        ),
    ),
    "dict__string__clz_Torappu_SandboxV2QuestLineData": (
        (
            ("key", "string"), ("value", "clz_Torappu_SandboxV2QuestLineData"),
        ),
    ),
    "clz_Torappu_SandboxV2GuideQuestData": (
        (
            ("questId", "string"), ("storyId", "string"), ("triggerKey", "string"),
        ),
    ),
    "dict__string__clz_Torappu_SandboxV2GuideQuestData": (
        (
            ("key", "string"), ("value", "clz_Torappu_SandboxV2GuideQuestData"),
        ),
    ),
    "clz_Torappu_SandboxDevelopmentData": (
        (
            ("techId", "string"), ("techType", "enum__Torappu_SandboxDevelopmentType"), ("positionX", "int"),
            ("positionY", "int"), ("frontNodeId", "string"), ("nextNodeIds", "[string]"), ("limitBaseLevel", "int"),
            ("tokenCost", "int"), ("techName", "string"), ("techIconId", "string"), ("nodeTitle", "string"),
            ("rawDesc", "string"), ("canBuffReserch", "bool"),
        ),
    ),
    "dict__string__clz_Torappu_SandboxDevelopmentData": (
        (
            ("key", "string"), ("value", "clz_Torappu_SandboxDevelopmentData"),
        ),
    ),
    "clz_Torappu_SandboxV2EventData": (
        (
            ("eventId", "string"), ("type", "enum__Torappu_SandboxV2EventType"), ("iconId", "string"),
            ("iconName", "string"), ("enterSceneId", "string"),
        ),
    ),
    "dict__string__clz_Torappu_SandboxV2EventData": (
        (
            ("key", "string"), ("value", "clz_Torappu_SandboxV2EventData"),
        ),
    ),
    "clz_Torappu_SandboxV2EventSceneData": (
        (
            ("eventSceneId", "string"), ("title", "string"), ("desc", "string"), ("choiceIds", "[string]"),
        ),
    ),
    "dict__string__clz_Torappu_SandboxV2EventSceneData": (
        (
            ("key", "string"), ("value", "clz_Torappu_SandboxV2EventSceneData"),
        ),
    ),
    "clz_Torappu_SandboxV2EventChoiceData": (
        (
            ("choiceId", "string"), ("type", "enum__Torappu_SandboxV2EventChoiceType"), ("costAction", "int"),
            ("title", "string"), ("desc", "string"), ("expeditionId", "string"),
        ),
    ),
    "dict__string__clz_Torappu_SandboxV2EventChoiceData": (
        (
            ("key", "string"), ("value", "clz_Torappu_SandboxV2EventChoiceData"),
        ),
    ),
    "clz_Torappu_SandboxV2ExpeditionData": (
        (
            ("expeditionId", "string"), ("desc", "string"), ("effectDesc", "string"), ("costAction", "int"),
            ("costDrink", "int"), ("charCnt", "int"), ("profession", "enum__Torappu_ProfessionCategory"),
            ("professions", "[enum__Torappu_ProfessionID]"), ("minEliteRank", "int"), ("duration", "int"),
        ),
    ),
    "dict__string__clz_Torappu_SandboxV2ExpeditionData": (
        (
            ("key", "string"), ("value", "clz_Torappu_SandboxV2ExpeditionData"),
        ),
    ),
    "clz_Torappu_SandboxV2EventEffectData": (
        (
            ("eventEffectId", "string"), ("buffId", "string"), ("duration", "int"), ("desc", "string"),
        ),
    ),
    "dict__string__clz_Torappu_SandboxV2EventEffectData": (
        (
            ("key", "string"), ("value", "clz_Torappu_SandboxV2EventEffectData"),
        ),
    ),
    "clz_Torappu_SandboxShopGoodData": (
        (
            ("goodId", "string"), ("itemId", "string"), ("count", "int"),
            ("coinType", "enum__Torappu_SandboxShopCoinType"), ("value", "int"), ("itemPoolId", "string"),
            ("stock", "int"), ("weight", "int"),
        ),
    ),
    "dict__string__clz_Torappu_SandboxShopGoodData": (
        (
            ("key", "string"), ("value", "clz_Torappu_SandboxShopGoodData"),
        ),
    ),
    "dict__string__list_string": (
        (
            ("key", "string"), ("value", "[string]"),
        ),
    ),
    "clz_Torappu_SandboxV2ShopDialogData": (
        (
            ("seasonDialogs", "[dict__string__list_string]"), ("afterBuyDialogs", "[string]"),
            ("shopEmptyDialogs", "[string]"),
        ),
    ),
    "clz_Torappu_SandboxV2LogisticsData": (
        (
            ("id", "string"), ("desc", "string"), ("noBuffDesc", "string"), ("iconId", "string"),
            ("profession", "enum__Torappu_ProfessionCategory"), ("sortId", "int"), ("levelParams", "[string]"),
        ),
    ),
    "clz_Torappu_SandboxV2LogisticsCharData": (
        (
            ("levelUpperLimit", "int"), ("charUpperLimit", "int"),
        ),
    ),
    "dict__int__list_clz_Torappu_SandboxV2LogisticsCharData": (
        (
            ("key", "int"), ("value", "[clz_Torappu_SandboxV2LogisticsCharData]"),
        ),
    ),
    "dict__int__list_dict__int__list_clz_Torappu_SandboxV2LogisticsCharData": (
        (
            ("key", "int"), ("value", "[dict__int__list_clz_Torappu_SandboxV2LogisticsCharData]"),
        ),
    ),
    "clz_Torappu_SandboxV2MonthRushData": (
        (
            ("monthlyRushId", "string"), ("startTime", "long"), ("endTime", "long"), ("isLast", "bool"),
            ("sortId", "int"), ("rushGroupKey", "string"), ("monthlyRushName", "string"),
            ("monthlyRushDes", "string"), ("weatherId", "string"), ("nodeId", "string"), ("conditionGroup", "string"),
            ("conditionDesc", "string"), ("rewardItemList", "[clz_Torappu_ItemBundle]"),
        ),
    ),
    "clz_Torappu_SandboxV2RiftParamData": (
        (
            ("id", "string"), ("desc", "string"), ("iconId", "string"), ("bkColor", "string"),
        ),
    ),
    "dict__string__clz_Torappu_SandboxV2RiftParamData": (
        (
            ("key", "string"), ("value", "clz_Torappu_SandboxV2RiftParamData"),
        ),
    ),
    "clz_Torappu_SandboxV2RiftSubTargetData": (
        (
            ("id", "string"), ("name", "string"), ("desc", "string"),
        ),
    ),
    "dict__string__clz_Torappu_SandboxV2RiftSubTargetData": (
        (
            ("key", "string"), ("value", "clz_Torappu_SandboxV2RiftSubTargetData"),
        ),
    ),
    "clz_Torappu_SandboxV2RiftMainTargetData": (
        (
            ("id", "string"), ("title", "string"), ("desc", "string"), ("storyDesc", "string"),
            ("targetDayCount", "int"), ("targetType", "enum__Torappu_SandboxV2RiftMainTargetType"),
            ("questIconId", "string"), ("questIconName", "string"),
        ),
    ),
    "dict__string__clz_Torappu_SandboxV2RiftMainTargetData": (
        (
            ("key", "string"), ("value", "clz_Torappu_SandboxV2RiftMainTargetData"),
        ),
    ),
    "clz_Torappu_SandboxV2RiftGlobalEffectData": (
        (
            ("id", "string"), ("desc", "string"),
        ),
    ),
    "dict__string__clz_Torappu_SandboxV2RiftGlobalEffectData": (
        (
            ("key", "string"), ("value", "clz_Torappu_SandboxV2RiftGlobalEffectData"),
        ),
    ),
    "clz_Torappu_SandboxV2FixedRiftData": (
        (
            ("riftId", "string"), ("riftName", "string"), ("rewardGroupId", "string"),
        ),
    ),
    "dict__string__clz_Torappu_SandboxV2FixedRiftData": (
        (
            ("key", "string"), ("value", "clz_Torappu_SandboxV2FixedRiftData"),
        ),
    ),
    "clz_Torappu_SandboxV2RiftTeamBuffData": (
        (
            ("teamId", "string"), ("teamName", "string"), ("buffLevel", "int"), ("buffDesc", "string"),
            ("teamSmallIconId", "string"), ("teamBigIconId", "string"), ("teamDesc", "string"),
            ("teamBgId", "string"),
        ),
    ),
    "dict__string__list_clz_Torappu_SandboxV2RiftTeamBuffData": (
        (
            ("key", "string"), ("value", "[clz_Torappu_SandboxV2RiftTeamBuffData]"),
        ),
    ),
    "clz_Torappu_SandboxV2RiftDifficultyData": (
        (
            ("id", "string"), ("riftId", "string"), ("desc", "string"), ("difficultyLevel", "int"),
            ("rewardGroupId", "string"),
        ),
    ),
    "dict__string__clz_Torappu_SandboxV2RiftDifficultyData": (
        (
            ("key", "string"), ("value", "clz_Torappu_SandboxV2RiftDifficultyData"),
        ),
    ),
    "dict__string__list_dict__string__string": (
        (
            ("key", "string"), ("value", "[dict__string__string]"),
        ),
    ),
    "clz_Torappu_SandboxArchiveQuestAvgData": (
        (
            ("avgId", "string"), ("avgName", "string"),
        ),
    ),
    "clz_Torappu_SandboxArchiveQuestCgData": (
        (
            ("cgId", "string"), ("cgTitle", "string"), ("cgDesc", "string"), ("cgPath", "string"),
        ),
    ),
    "clz_Torappu_SandboxArchiveQuestZoneData": (
        (
            ("zoneId", "string"), ("zoneName", "string"), ("zoneBgPicId", "string"), ("zoneNameIdEn", "string"),
        ),
    ),
    "clz_Torappu_SandboxArchiveQuestData": (
        (
            ("id", "string"), ("sortId", "int"), ("questType", "enum__Torappu_SandboxArchiveQuestType"),
            ("name", "string"), ("desc", "string"), ("avgDataList", "[clz_Torappu_SandboxArchiveQuestAvgData]"),
            ("cgDataList", "[clz_Torappu_SandboxArchiveQuestCgData]"), ("npcPicIdList", "[string]"),
            ("zoneData", "clz_Torappu_SandboxArchiveQuestZoneData"),
        ),
    ),
    "dict__string__clz_Torappu_SandboxArchiveQuestData": (
        (
            ("key", "string"), ("value", "clz_Torappu_SandboxArchiveQuestData"),
        ),
    ),
    "clz_Torappu_SandboxArchiveAchievementData": (
        (
            ("id", "string"), ("achievementType", "[string]"), ("raritySortId", "int"), ("sortId", "int"),
            ("name", "string"), ("desc", "string"),
        ),
    ),
    "dict__string__clz_Torappu_SandboxArchiveAchievementData": (
        (
            ("key", "string"), ("value", "clz_Torappu_SandboxArchiveAchievementData"),
        ),
    ),
    "clz_Torappu_SandboxArchiveAchievementTypeData": (
        (
            ("achievementType", "string"), ("name", "string"), ("sortId", "int"),
        ),
    ),
    "dict__string__clz_Torappu_SandboxArchiveAchievementTypeData": (
        (
            ("key", "string"), ("value", "clz_Torappu_SandboxArchiveAchievementTypeData"),
        ),
    ),
    "clz_Torappu_SandboxArchiveQuestTypeData": (
        (
            ("type", "enum__Torappu_SandboxArchiveQuestType"), ("name", "string"), ("iconId", "string"),
        ),
    ),
    "dict__string__clz_Torappu_SandboxArchiveQuestTypeData": (
        (
            ("key", "string"), ("value", "clz_Torappu_SandboxArchiveQuestTypeData"),
        ),
    ),
    "clz_Torappu_SandboxArchiveMusicUnlockData": (
        (
            ("musicId", "string"), ("unlockCondDesc", "string"),
        ),
    ),
    "dict__string__clz_Torappu_SandboxArchiveMusicUnlockData": (
        (
            ("key", "string"), ("value", "clz_Torappu_SandboxArchiveMusicUnlockData"),
        ),
    ),
    "clz_Torappu_SandboxV2BaseUpdateCondition": (
        (
            ("desc", "string"), ("limitCond", "string"), ("param", "[string]"),
        ),
    ),
    "clz_Torappu_SandboxV2BaseUpdateFunctionPreviewDetailData": (
        (
            ("funcId", "string"), ("unlockType", "enum__Torappu_SandboxV2BaseUnlockFuncType"),
            ("typeTitle", "string"), ("desc", "string"), ("icon", "string"), ("darkMode", "bool"), ("sortId", "int"),
            ("displayType", "enum__Torappu_SandboxV2BaseUnlockFuncDisplayType"),
        ),
    ),
    "clz_Torappu_SandboxV2BaseFunctionPreviewData": (
        (
            ("previewId", "string"), ("previewValue", "int"),
            ("detailData", "clz_Torappu_SandboxV2BaseUpdateFunctionPreviewDetailData"),
        ),
    ),
    "clz_Torappu_SandboxV2BaseUpdateData": (
        (
            ("baseLevelId", "string"), ("baseLevel", "int"),
            ("conditions", "[clz_Torappu_SandboxV2BaseUpdateCondition]"), ("items", "[dict__string__int]"),
            ("previewDatas", "[clz_Torappu_SandboxV2BaseFunctionPreviewData]"), ("scoreFactor", "string"),
            ("portableRepairCost", "int"), ("entryCount", "int"), ("repairCost", "int"),
        ),
    ),
    "clz_Torappu_SandboxDevelopmentLineSegmentData": (
        (
            ("fromNodeId", "string"), ("passingNodeIds", "[string]"), ("fromAxisPosX", "int"),
            ("fromAxisPosY", "int"), ("toAxisPosX", "int"), ("toAxisPosY", "int"),
            ("lineStyle", "enum__Torappu_SandboxDevelopmentLineStyle"), ("unlockBasementLevel", "int"),
        ),
    ),
    "clz_Torappu_SandboxV2BuildingNodeScoreData": (
        (
            ("nodeId", "string"), ("sortId", "int"), ("limitScore", "int"),
        ),
    ),
    "dict__string__clz_Torappu_SandboxV2BuildingNodeScoreData": (
        (
            ("key", "string"), ("value", "clz_Torappu_SandboxV2BuildingNodeScoreData"),
        ),
    ),
    "clz_Torappu_SandboxV2SeasonData": (
        (
            ("seasonType", "enum__Torappu_SandboxV2SeasonType"), ("name", "string"), ("functionDesc", "string"),
            ("description", "string"), ("color", "string"),
        ),
    ),
    "dict__string__clz_Torappu_SandboxV2SeasonData": (
        (
            ("key", "string"), ("value", "clz_Torappu_SandboxV2SeasonData"),
        ),
    ),
    "clz_Torappu_SandboxV2ConfirmIconData": (
        (
            ("iconType", "enum__Torappu_SandboxV2ConfirmIconType"), ("iconPicId", "string"),
        ),
    ),
    "clz_Torappu_SandboxV2TutorialRepoCharData": (
        (
            ("instId", "int"), ("charId", "string"), ("evolvePhase", "enum__Torappu_EvolvePhase"), ("level", "int"),
            ("favorPoint", "int"), ("potentialRank", "int"), ("mainSkillLv", "int"), ("specSkillList", "[int]"),
        ),
    ),
    "dict__int__clz_Torappu_SandboxV2TutorialRepoCharData": (
        (
            ("key", "int"), ("value", "clz_Torappu_SandboxV2TutorialRepoCharData"),
        ),
    ),
    "clz_Torappu_SandboxV2TutorialBasicConst": (
        (
            ("trainingQuestList", "[string]"),
        ),
    ),
    "clz_Torappu_SandboxV2TutorialData": (
        (
            ("charRepoData", "[dict__int__clz_Torappu_SandboxV2TutorialRepoCharData]"),
            ("questData", "[dict__string__clz_Torappu_SandboxV2QuestData]"),
            ("guideQuestData", "[dict__string__clz_Torappu_SandboxV2GuideQuestData]"),
            ("questLineData", "[dict__string__clz_Torappu_SandboxV2QuestLineData]"),
            ("basicConst", "clz_Torappu_SandboxV2TutorialBasicConst"),
        ),
    ),
    "clz_Torappu_SandboxV2RacerBasicInfo": (
        (
            ("racerId", "string"), ("sortId", "int"), ("racerName", "string"), ("itemId", "string"),
            ("attributeMaxValue", "[int]"),
        ),
    ),
    "dict__string__clz_Torappu_SandboxV2RacerBasicInfo": (
        (
            ("key", "string"), ("value", "clz_Torappu_SandboxV2RacerBasicInfo"),
        ),
    ),
    "clz_Torappu_SandboxV2RacerTalentInfo": (
        (
            ("talentId", "string"), ("talentType", "enum__Torappu_SandboxV2RacerTalentType"),
            ("talentIconId", "string"), ("desc", "string"),
        ),
    ),
    "dict__string__clz_Torappu_SandboxV2RacerTalentInfo": (
        (
            ("key", "string"), ("value", "clz_Torappu_SandboxV2RacerTalentInfo"),
        ),
    ),
    "clz_Torappu_SandboxV2RacerNameInfo": (
        (
            ("nameId", "string"), ("nameType", "enum__Torappu_SandboxV2RacerNameType"), ("nameDesc", "string"),
        ),
    ),
    "dict__string__clz_Torappu_SandboxV2RacerNameInfo": (
        (
            ("key", "string"), ("value", "clz_Torappu_SandboxV2RacerNameInfo"),
        ),
    ),
    "clz_Torappu_SandboxV2RacerMedalInfo": (
        (
            ("medalId", "string"), ("sortId", "int"), ("name", "string"), ("desc", "string"), ("iconId", "string"),
            ("smallIconId", "string"),
        ),
    ),
    "dict__string__clz_Torappu_SandboxV2RacerMedalInfo": (
        (
            ("key", "string"), ("value", "clz_Torappu_SandboxV2RacerMedalInfo"),
        ),
    ),
    "clz_Torappu_SandboxV2RacingItemInfo": (
        (
            ("racerItemId", "string"), ("name", "string"), ("iconId", "string"),
            ("blackboard", "[clz_Torappu_Blackboard_DataPair]"),
        ),
    ),
    "dict__string__clz_Torappu_SandboxV2RacingItemInfo": (
        (
            ("key", "string"), ("value", "clz_Torappu_SandboxV2RacingItemInfo"),
        ),
    ),
    "clz_Torappu_SandboxV2RacingConstData": (
        (
            ("attributeNameList", "[string]"), ("racerMaxValue", "[int]"), ("bagFullHintPercent", "float"),
            ("tempBagFullHintPercent", "float"), ("bagName", "string"), ("tempBagName", "string"),
            ("bagEmptyLeftDesc", "string"), ("bagEmptyRightDesc", "string"), ("tempBagEmptyLeftDesc", "string"),
            ("tempBagEmptyRightDesc", "string"), ("bornTalentIconId", "string"), ("bornTalentTitle", "string"),
            ("learnedTalentIconId", "string"), ("learnedTalentTitle", "string"), ("talentEmptyDesc", "string"),
            ("slugItemId", "string"), ("racingHpFactor", "float"), ("racingSpeedFactor", "float"),
            ("racingAccelerationFactor", "float"), ("recoverMoveSpeed", "float"), ("recoverHpFactor", "float"),
            ("bleedingFactor", "float"), ("maxSteeringFactor", "float"), ("steeringMassLevelFactor", "float"),
            ("steeringMoveSpeedFactor", "float"), ("safeAngleCos", "float"), ("safeCollisionForceLevel", "float"),
            ("tileCollisionFactor", "float"), ("collisionForceSector", "[float]"), ("collisionForceLevel", "[float]"),
            ("collisionSpeedLoss", "[float]"), ("collisionHpLoss", "[float]"), ("tileCollisionSpeedLoss", "[float]"),
            ("tileCollisionHpLoss", "[float]"), ("autoUseItemTimeRange", "[float]"), ("recoverAcceleration", "float"),
        ),
    ),
    "clz_Torappu_SandboxV2RacingData": (
        (
            ("racerBasicInfo", "[dict__string__clz_Torappu_SandboxV2RacerBasicInfo]"),
            ("racerTalentInfo", "[dict__string__clz_Torappu_SandboxV2RacerTalentInfo]"),
            ("racerNameInfo", "[dict__string__clz_Torappu_SandboxV2RacerNameInfo]"),
            ("racerMedalInfo", "[dict__string__clz_Torappu_SandboxV2RacerMedalInfo]"),
            ("enemyItemMap", "[dict__string__string]"),
            ("racingItemInfo", "[dict__string__clz_Torappu_SandboxV2RacingItemInfo]"),
            ("constData", "clz_Torappu_SandboxV2RacingConstData"),
        ),
    ),
    "clz_Torappu_SandboxV2ChallengeConst": (
        (
            ("challengeModeDesc", "string"), ("dailyTitleDesc", "string"), ("debuffCountdownDesc", "string"),
            ("gainAllDebuffDesc", "string"), ("dailyUpAttributeDesc", "string"),
        ),
    ),
    "clz_Torappu_SandboxV2ChallengeModeUnlockData": (
        (
            ("unlockId", "string"), ("sortId", "int"), ("conditionDesc", "string"),
        ),
    ),
    "dict__string__clz_Torappu_SandboxV2ChallengeModeUnlockData": (
        (
            ("key", "string"), ("value", "clz_Torappu_SandboxV2ChallengeModeUnlockData"),
        ),
    ),
    "clz_Torappu_SandboxV2ChallengeModeRewardData": (
        (
            ("rewardId", "string"), ("sortId", "int"), ("rewardDay", "int"),
            ("rewardItemList", "[clz_Torappu_ItemBundle]"),
        ),
    ),
    "dict__string__clz_Torappu_SandboxV2ChallengeModeRewardData": (
        (
            ("key", "string"), ("value", "clz_Torappu_SandboxV2ChallengeModeRewardData"),
        ),
    ),
    "clz_Torappu_SandboxV2ChallengeModeDifficultyData": (
        (
            ("challengeDay", "int"), ("diffDesc", "string"),
        ),
    ),
    "clz_Torappu_SandboxV2ChallengeModeData": (
        (
            ("challengeConst", "clz_Torappu_SandboxV2ChallengeConst"),
            ("challengeModeUnlockData", "[dict__string__clz_Torappu_SandboxV2ChallengeModeUnlockData]"),
            ("challengeModeRewardData", "[dict__string__clz_Torappu_SandboxV2ChallengeModeRewardData]"),
            ("challengeModeDifficultyData", "[clz_Torappu_SandboxV2ChallengeModeDifficultyData]"),
        ),
    ),
    "clz_Torappu_SandboxV2Data": (
        (
            ("mapData", "[dict__string__clz_Torappu_SandboxV2MapData]"),
            ("itemTrapData", "[dict__string__clz_Torappu_SandboxV2ItemTrapData]"),
            ("itemTrapTagData", "[dict__string__clz_Torappu_SandboxV2ItemTrapTagData]"),
            ("buildingItemData", "[dict__string__clz_Torappu_SandboxBuildingItemData]"),
            ("craftItemData", "[dict__string__clz_Torappu_SandboxV2CraftItemData]"),
            ("livestockProduceData", "[dict__string__clz_Torappu_SandboxV2LivestockData]"),
            ("craftGroupData", "[dict__string__clz_Torappu_SandboxV2CraftGroupData]"),
            ("alchemyRecipeData", "[dict__string__clz_Torappu_SandboxV2AlchemyRecipeData]"),
            ("drinkMatData", "[dict__string__clz_Torappu_SandboxV2DrinkMatData]"),
            ("foodMatData", "[dict__string__clz_Torappu_SandboxFoodMatData]"),
            ("foodData", "[dict__string__clz_Torappu_SandboxFoodData]"),
            ("nodeTypeData", "[dict__string__clz_Torappu_SandboxV2NodeTypeData]"),
            ("nodeUpgradeData", "[dict__string__clz_Torappu_SandboxV2NodeUpgradeData]"),
            ("weatherData", "[dict__string__clz_Torappu_SandboxV2WeatherData]"),
            ("stageData", "[dict__string__clz_Torappu_SandboxV2StageData]"),
            ("zoneData", "[dict__string__clz_Torappu_SandboxV2ZoneData]"),
            ("nodeBuffData", "[dict__string__clz_Torappu_SandboxV2NodeBuffData]"),
            ("rewardConfigData", "clz_Torappu_SandboxV2RewardConfigGroupData"),
            ("floatIconData", "[dict__string__clz_Torappu_SandboxV2FloatIconData]"),
            ("enemyRushTypeData", "[dict__string__clz_Torappu_SandboxV2EnemyRushTypeData]"),
            ("rushEnemyData", "clz_Torappu_SandboxV2BattleRushEnemyData"),
            ("gameConst", "clz_Torappu_SandboxV2GameConst"), ("basicConst", "clz_Torappu_SandboxV2BasicConst"),
            ("riftConst", "clz_Torappu_SandboxV2RiftConst"),
            ("developmentConst", "clz_Torappu_SandboxV2DevelopmentConst"),
            ("battleLoadingTips", "[clz_Torappu_TipData]"),
            ("runeDatas", "[dict__string__clz_Torappu_RuneTable_PackedRuneData]"),
            ("itemRuneList", "[dict__string__list_clz_Torappu_LegacyInLevelRuneData]"),
            ("questData", "[dict__string__clz_Torappu_SandboxV2QuestData]"),
            ("npcData", "[dict__string__clz_Torappu_SandboxV2NpcData]"),
            ("dialogData", "[dict__string__clz_Torappu_SandboxV2DialogData]"),
            ("questLineData", "[dict__string__clz_Torappu_SandboxV2QuestLineData]"),
            ("questLineStoryData", "[dict__string__string]"),
            ("guideQuestData", "[dict__string__clz_Torappu_SandboxV2GuideQuestData]"),
            ("developmentData", "[dict__string__clz_Torappu_SandboxDevelopmentData]"),
            ("eventData", "[dict__string__clz_Torappu_SandboxV2EventData]"),
            ("eventSceneData", "[dict__string__clz_Torappu_SandboxV2EventSceneData]"),
            ("eventChoiceData", "[dict__string__clz_Torappu_SandboxV2EventChoiceData]"),
            ("expeditionData", "[dict__string__clz_Torappu_SandboxV2ExpeditionData]"),
            ("eventEffectData", "[dict__string__clz_Torappu_SandboxV2EventEffectData]"),
            ("shopGoodData", "[dict__string__clz_Torappu_SandboxShopGoodData]"),
            ("shopDialogData", "clz_Torappu_SandboxV2ShopDialogData"),
            ("logisticsData", "[clz_Torappu_SandboxV2LogisticsData]"),
            ("logisticsCharMapping", "[dict__int__list_dict__int__list_clz_Torappu_SandboxV2LogisticsCharData]"),
            ("materialKeywordData", "[dict__string__string]"),
            ("monthRushData", "[clz_Torappu_SandboxV2MonthRushData]"),
            ("riftTerrainParamData", "[dict__string__clz_Torappu_SandboxV2RiftParamData]"),
            ("riftClimateParamData", "[dict__string__clz_Torappu_SandboxV2RiftParamData]"),
            ("riftEnemyParamData", "[dict__string__clz_Torappu_SandboxV2RiftParamData]"),
            ("riftSubTargetData", "[dict__string__clz_Torappu_SandboxV2RiftSubTargetData]"),
            ("riftMainTargetData", "[dict__string__clz_Torappu_SandboxV2RiftMainTargetData]"),
            ("riftGlobalEffectData", "[dict__string__clz_Torappu_SandboxV2RiftGlobalEffectData]"),
            ("fixedRiftData", "[dict__string__clz_Torappu_SandboxV2FixedRiftData]"),
            ("riftTeamBuffData", "[dict__string__list_clz_Torappu_SandboxV2RiftTeamBuffData]"),
            ("riftDifficultyData", "[dict__string__clz_Torappu_SandboxV2RiftDifficultyData]"),
            ("riftRewardDisplayData", "[dict__string__list_string]"),
            ("enemyReplaceData", "[dict__string__list_dict__string__string]"),
            ("archiveQuestData", "[dict__string__clz_Torappu_SandboxArchiveQuestData]"),
            ("achievementData", "[dict__string__clz_Torappu_SandboxArchiveAchievementData]"),
            ("achievementTypeData", "[dict__string__clz_Torappu_SandboxArchiveAchievementTypeData]"),
            ("archiveQuestTypeData", "[dict__string__clz_Torappu_SandboxArchiveQuestTypeData]"),
            ("archiveMusicUnlockData", "[dict__string__clz_Torappu_SandboxArchiveMusicUnlockData]"),
            ("baseUpdate", "[clz_Torappu_SandboxV2BaseUpdateData]"),
            ("developmentLineSegmentDatas", "[clz_Torappu_SandboxDevelopmentLineSegmentData]"),
            ("buildingNodeScoreData", "[dict__string__clz_Torappu_SandboxV2BuildingNodeScoreData]"),
            ("seasonData", "[dict__string__clz_Torappu_SandboxV2SeasonData]"),
            ("confirmIconData", "[clz_Torappu_SandboxV2ConfirmIconData]"), ("shopUpdateTimeData", "[long]"),
            ("tutorialData", "clz_Torappu_SandboxV2TutorialData"), ("racingData", "clz_Torappu_SandboxV2RacingData"),
            ("challengeModeData", "clz_Torappu_SandboxV2ChallengeModeData"),
        ),
    ),
    "dict__string__clz_Torappu_SandboxV2Data": (
        (
            ("key", "string"), ("value", "clz_Torappu_SandboxV2Data"),
        ),
    ),
    "clz_Torappu_SandboxV3ModeData": (
        (
            ("modeId", "string"), ("modeName", "string"), ("sortId", "int"), ("modeDescription", "string"),
            ("modeDescriptionDetail", "string"), ("difficultyFactor", "float"), ("runeIdList", "[string]"),
        ),
    ),
    "dict__string__clz_Torappu_SandboxV3ModeData": (
        (
            ("key", "string"), ("value", "clz_Torappu_SandboxV3ModeData"),
        ),
    ),
    "clz_Torappu_SandboxV3MapGridPos": (
        (
            ("x", "int"), ("y", "int"),
        ),
    ),
    "clz_Torappu_SandboxV3MapTileData": (
        (
            ("tileId", "string"), ("tileType", "enum__Torappu_SandboxV3MapTileType"),
            ("gridPos", "clz_Torappu_SandboxV3MapGridPos"), ("tileResId", "string"), ("tileResRotateZ", "int"),
            ("tileDecoId", "string"), ("tileDecoRotateZ", "int"), ("height", "int"), ("nodeId", "string"),
        ),
    ),
    "dict__string__clz_Torappu_SandboxV3MapTileData": (
        (
            ("key", "string"), ("value", "clz_Torappu_SandboxV3MapTileData"),
        ),
    ),
    "clz_Torappu_SandboxV3MapNodeData": (
        (
            ("nodeId", "string"), ("nodeType", "enum__Torappu_SandboxV3NodeType"), ("stageId", "string"),
            ("zoneId", "string"), ("frontNodeId", "string"), ("unlockTileIdList", "[string]"),
            ("gridPos", "clz_Torappu_SandboxV3MapGridPos"), ("onTileId", "string"), ("height", "int"),
        ),
    ),
    "dict__string__clz_Torappu_SandboxV3MapNodeData": (
        (
            ("key", "string"), ("value", "clz_Torappu_SandboxV3MapNodeData"),
        ),
    ),
    "clz_Torappu_SandboxV3ZoneData": (
        (
            ("zoneId", "string"), ("name", "string"), ("sortId", "int"), ("displayName", "bool"),
            ("appellation", "string"), ("gridPos", "clz_Torappu_SandboxV3MapGridPos"),
        ),
    ),
    "dict__string__clz_Torappu_SandboxV3ZoneData": (
        (
            ("key", "string"), ("value", "clz_Torappu_SandboxV3ZoneData"),
        ),
    ),
    "clz_Torappu_SandboxV3MapConfig": (
        (
            ("maxSpringBackRadius", "float"), ("minSpringBackRadius", "float"),
        ),
    ),
    "clz_Torappu_SandboxV3MapData": (
        (
            ("tiles", "[dict__string__clz_Torappu_SandboxV3MapTileData]"),
            ("nodes", "[dict__string__clz_Torappu_SandboxV3MapNodeData]"),
            ("zones", "[dict__string__clz_Torappu_SandboxV3ZoneData]"),
            ("mapConfig", "clz_Torappu_SandboxV3MapConfig"),
        ),
    ),
    "clz_Torappu_SandboxV3NodeTypeData": (
        (
            ("nodeType", "enum__Torappu_SandboxV3NodeType"), ("name", "string"),
        ),
    ),
    "dict__string__clz_Torappu_SandboxV3NodeTypeData": (
        (
            ("key", "string"), ("value", "clz_Torappu_SandboxV3NodeTypeData"),
        ),
    ),
    "clz_Torappu_SandboxV3PowerMilestoneData": (
        (
            ("milestoneId", "string"), ("stage", "enum__Torappu_SandboxV3MilestoneStage"),
            ("targetPowerValue", "int"), ("choiceSlotCnt", "int"), ("allowRefresh", "bool"),
            ("allowGiveUpChoice", "bool"), ("defaultPool", "string"), ("refreshPool", "string"),
        ),
    ),
    "dict__string__clz_Torappu_SandboxV3PowerMilestoneData": (
        (
            ("key", "string"), ("value", "clz_Torappu_SandboxV3PowerMilestoneData"),
        ),
    ),
    "clz_Torappu_SandboxV3StageInitialItemData": (
        (
            ("itemId", "string"), ("count", "int"),
        ),
    ),
    "clz_Torappu_SandboxV3StageData": (
        (
            ("stageId", "string"), ("code", "string"), ("name", "string"), ("description", "string"),
            ("maxDay", "int"), ("maxPlayTime", "float"), ("jumpTime", "float"), ("targetPowerValue", "int"),
            ("dayTargetValues", "[int]"), ("taskPool", "[string]"), ("questPoolByDifficulty", "int"),
            ("statParams", "string"), ("milestones", "[dict__string__clz_Torappu_SandboxV3PowerMilestoneData]"),
            ("taskSlots", "[string]"), ("initialItemData", "[clz_Torappu_SandboxV3StageInitialItemData]"),
            ("squadMax", "int"), ("initialRecruitNum", "int"), ("dayPassRecruitNum", "int"), ("levelRune", "string"),
            ("firstDayDescription", "string"), ("levelBgm", "string"), ("isFormationSaved", "bool"),
        ),
    ),
    "dict__string__clz_Torappu_SandboxV3StageData": (
        (
            ("key", "string"), ("value", "clz_Torappu_SandboxV3StageData"),
        ),
    ),
    "clz_Torappu_SandboxV3StoryStageData": (
        (
            ("stageId", "string"), ("subStageIdList", "[string]"), ("initialSubStageIndexList", "[int]"),
        ),
    ),
    "dict__string__clz_Torappu_SandboxV3StoryStageData": (
        (
            ("key", "string"), ("value", "clz_Torappu_SandboxV3StoryStageData"),
        ),
    ),
    "clz_Torappu_SandboxV3ExploreStageData": (
        (
            ("stageId", "string"), ("subStagePoolId", "string"), ("stageDifficultyMax", "int"),
            ("displayEnemyIdList", "[string]"),
        ),
    ),
    "dict__string__clz_Torappu_SandboxV3ExploreStageData": (
        (
            ("key", "string"), ("value", "clz_Torappu_SandboxV3ExploreStageData"),
        ),
    ),
    "clz_Torappu_SandboxV3ExploreStageDifficultyData": (
        (
            ("difficultyId", "string"), ("difficultyLevel", "int"), ("unlockCondDescList", "[string]"),
            ("difficultyDesc", "string"), ("difficultyFactor", "float"), ("runeIdList", "[string]"),
        ),
    ),
    "dict__string__clz_Torappu_SandboxV3ExploreStageDifficultyData": (
        (
            ("key", "string"), ("value", "clz_Torappu_SandboxV3ExploreStageDifficultyData"),
        ),
    ),
    "clz_Torappu_SandboxV3SubStageData": (
        (
            ("subStageId", "string"), ("levelId", "string"), ("typeMask", "int"), ("mapPreviewId", "string"),
        ),
    ),
    "dict__string__clz_Torappu_SandboxV3SubStageData": (
        (
            ("key", "string"), ("value", "clz_Torappu_SandboxV3SubStageData"),
        ),
    ),
    "dict__string__float": (
        (
            ("key", "string"), ("value", "float"),
        ),
    ),
    "clz_Torappu_SandboxV3StageDropData": (
        (
            ("stageId", "string"), ("rewardFirstItems", "[dict__string__int]"),
            ("rewardNormalItems", "[dict__string__float]"), ("rewardHardItems", "[dict__string__float]"),
        ),
    ),
    "dict__string__clz_Torappu_SandboxV3StageDropData": (
        (
            ("key", "string"), ("value", "clz_Torappu_SandboxV3StageDropData"),
        ),
    ),
    "clz_Torappu_SandboxV3ItemTypeData": (
        (
            ("itemType", "enum__Torappu_SandboxPermItemType"), ("itemTypeName", "string"), ("isShopSell", "bool"),
            ("isBagShow", "bool"), ("bagItemType", "enum__Torappu_SandboxV3BagItemType"),
        ),
    ),
    "dict__string__clz_Torappu_SandboxV3ItemTypeData": (
        (
            ("key", "string"), ("value", "clz_Torappu_SandboxV3ItemTypeData"),
        ),
    ),
    "clz_Torappu_SandboxV3BagItemTypeData": (
        (
            ("bagItemType", "enum__Torappu_SandboxV3BagItemType"), ("bagItemTypeName", "string"), ("sortId", "int"),
            ("bagItemTypePic", "string"),
        ),
    ),
    "dict__string__clz_Torappu_SandboxV3BagItemTypeData": (
        (
            ("key", "string"), ("value", "clz_Torappu_SandboxV3BagItemTypeData"),
        ),
    ),
    "clz_Torappu_SandboxV3ToolkitContentData": (
        (
            ("contentItemId", "string"), ("contentCntMin", "int"), ("contentCntMax", "int"),
        ),
    ),
    "dict__string__clz_Torappu_SandboxV3ToolkitContentData": (
        (
            ("key", "string"), ("value", "clz_Torappu_SandboxV3ToolkitContentData"),
        ),
    ),
    "clz_Torappu_SandboxV3ItemRandomPoolData_Item": (
        (
            ("itemId", "string"), ("count", "int"), ("weight", "int"),
        ),
    ),
    "clz_Torappu_SandboxV3ItemRandomPoolData": (
        (
            ("normalItemList", "[clz_Torappu_SandboxV3ItemRandomPoolData_Item]"),
            ("guaranteeItemList", "[clz_Torappu_SandboxV3ItemRandomPoolData_Item]"),
        ),
    ),
    "dict__string__clz_Torappu_SandboxV3ItemRandomPoolData": (
        (
            ("key", "string"), ("value", "clz_Torappu_SandboxV3ItemRandomPoolData"),
        ),
    ),
    "clz_Torappu_SandboxV3RandomItemData": (
        (
            ("poolId", "string"),
        ),
    ),
    "dict__string__clz_Torappu_SandboxV3RandomItemData": (
        (
            ("key", "string"), ("value", "clz_Torappu_SandboxV3RandomItemData"),
        ),
    ),
    "clz_Torappu_SandboxV3ItemExtraData": (
        (
            ("itemId", "string"), ("itemType", "enum__Torappu_SandboxPermItemType"), ("trapCfgId", "string"),
            ("recipeCfgId", "string"), ("relicCfgId", "string"), ("itemRarity", "int"), ("itemSortId1", "int"),
            ("itemSortId2", "int"), ("isBagPreview", "bool"),
        ),
    ),
    "dict__string__clz_Torappu_SandboxV3ItemExtraData": (
        (
            ("key", "string"), ("value", "clz_Torappu_SandboxV3ItemExtraData"),
        ),
    ),
    "clz_Torappu_SandboxV3DefendScoreData": (
        (
            ("rarity", "int"), ("evolvePhase", "int"), ("level", "int"), ("grade", "int"),
        ),
    ),
    "clz_Torappu_SandboxV3ZoneDefendRewardData": (
        (
            ("grade", "int"), ("rewards", "[dict__string__int]"),
        ),
    ),
    "clz_Torappu_SandboxV3ZoneDefendData": (
        (
            ("zoneId", "string"), ("iconId", "string"), ("titleIconId", "string"),
            ("rewardDataList", "[clz_Torappu_SandboxV3ZoneDefendRewardData]"),
        ),
    ),
    "dict__string__clz_Torappu_SandboxV3ZoneDefendData": (
        (
            ("key", "string"), ("value", "clz_Torappu_SandboxV3ZoneDefendData"),
        ),
    ),
    "clz_Torappu_SandboxV3BasementUpdateCondition": (
        (
            ("desc", "string"), ("limitCond", "string"), ("param", "[string]"),
        ),
    ),
    "clz_Torappu_SandboxV3BasementFunctionPreviewData": (
        (
            ("previewId", "string"), ("previewValue", "int"),
        ),
    ),
    "clz_Torappu_SandboxV3BasementUpdateData": (
        (
            ("baseLevelId", "string"), ("baseLevel", "int"), ("baseDesc", "string"), ("levelId", "string"),
            ("wonderId", "string"), ("conditions", "[clz_Torappu_SandboxV3BasementUpdateCondition]"),
            ("items", "[dict__string__int]"), ("previewDatas", "[clz_Torappu_SandboxV3BasementFunctionPreviewData]"),
            ("rewards", "[clz_Torappu_ItemBundle]"),
        ),
    ),
    "clz_Torappu_SandboxV3BasementUpdateFunctionPreviewDetailData": (
        (
            ("funcId", "string"), ("unlockType", "enum__Torappu_SandboxV3BasementUnlockFuncType"),
            ("typeTitle", "string"), ("desc", "string"), ("icon", "string"), ("darkMode", "bool"), ("sortId", "int"),
            ("displayType", "enum__Torappu_SandboxV3BasementUnlockFuncDisplayType"),
        ),
    ),
    "dict__string__clz_Torappu_SandboxV3BasementUpdateFunctionPreviewDetailData": (
        (
            ("key", "string"), ("value", "clz_Torappu_SandboxV3BasementUpdateFunctionPreviewDetailData"),
        ),
    ),
    "clz_Torappu_SandboxV3WonderData": (
        (
            ("wonderId", "string"), ("wonderName", "string"), ("sortId", "int"),
        ),
    ),
    "dict__string__clz_Torappu_SandboxV3WonderData": (
        (
            ("key", "string"), ("value", "clz_Torappu_SandboxV3WonderData"),
        ),
    ),
    "clz_Torappu_SandboxV3BuildScoreGroupData": (
        (
            ("sortId", "int"), ("scoreGroupType", "enum__Torappu_ScoreGroupType"),
        ),
    ),
    "dict__string__clz_Torappu_SandboxV3BuildScoreGroupData": (
        (
            ("key", "string"), ("value", "clz_Torappu_SandboxV3BuildScoreGroupData"),
        ),
    ),
    "clz_Torappu_SandboxV3QuestData": (
        (
            ("questId", "string"), ("questLine", "string"), ("sortId", "int"), ("questTitle", "string"),
            ("questDesc", "string"), ("questTargetDesc", "string"), ("isDisplay", "bool"),
            ("questRouteParam", "string"), ("showProgressIndex", "int"),
        ),
    ),
    "dict__string__clz_Torappu_SandboxV3QuestData": (
        (
            ("key", "string"), ("value", "clz_Torappu_SandboxV3QuestData"),
        ),
    ),
    "clz_Torappu_SandboxV3NpcData": (
        (
            ("npcId", "string"), ("trapId", "string"), ("sortId", "int"),
            ("npcType", "enum__Torappu_SandboxV3NpcType"),
            ("dialogIds", "[dict__enum__Torappu_BattleDialogType__string]"), ("npcLocation", "[int]"),
            ("npcOrientation", "enum__Torappu_SharedConsts_Direction"), ("picId", "string"), ("picName", "string"),
            ("showPic", "bool"), ("reactSkillIndex", "int"),
        ),
    ),
    "dict__string__clz_Torappu_SandboxV3NpcData": (
        (
            ("key", "string"), ("value", "clz_Torappu_SandboxV3NpcData"),
        ),
    ),
    "clz_Torappu_SandboxV3EnemyNpcData": (
        (
            ("npcId", "string"), ("battleRuneId", "string"),
        ),
    ),
    "dict__string__clz_Torappu_SandboxV3EnemyNpcData": (
        (
            ("key", "string"), ("value", "clz_Torappu_SandboxV3EnemyNpcData"),
        ),
    ),
    "clz_Torappu_SandboxV3DialogData": (
        (
            ("dialogId", "string"), ("avgId", "string"),
        ),
    ),
    "dict__string__clz_Torappu_SandboxV3DialogData": (
        (
            ("key", "string"), ("value", "clz_Torappu_SandboxV3DialogData"),
        ),
    ),
    "clz_Torappu_SandboxV3QuestLineData": (
        (
            ("questLineId", "string"), ("questLineTitle", "string"),
            ("questLineBadgeType", "enum__Torappu_SandboxV3QuestLineBadgeType"), ("questLineDesc", "string"),
            ("sortId", "int"),
        ),
    ),
    "dict__string__clz_Torappu_SandboxV3QuestLineData": (
        (
            ("key", "string"), ("value", "clz_Torappu_SandboxV3QuestLineData"),
        ),
    ),
    "clz_Torappu_SandboxV3GuideQuestData": (
        (
            ("questId", "string"), ("storyId", "string"), ("triggerKey", "string"),
        ),
    ),
    "dict__string__clz_Torappu_SandboxV3GuideQuestData": (
        (
            ("key", "string"), ("value", "clz_Torappu_SandboxV3GuideQuestData"),
        ),
    ),
    "clz_Torappu_SandboxV3CookbookData": (
        (
            ("itemId", "string"), ("attrList", "[string]"), ("mainMatList", "[string]"), ("itemUsage", "string"),
            ("itemName", "string"), ("runeData", "clz_Torappu_RuneTable_PackedRuneData"),
        ),
    ),
    "dict__string__clz_Torappu_SandboxV3CookbookData": (
        (
            ("key", "string"), ("value", "clz_Torappu_SandboxV3CookbookData"),
        ),
    ),
    "clz_Torappu_SandboxV3CookSpiceData": (
        (
            ("itemId", "string"), ("buffDesc", "string"), ("attrType", "enum__Torappu_SandboxFoodAttribute"),
            ("runeData", "clz_Torappu_RuneTable_PackedRuneData"),
        ),
    ),
    "dict__string__clz_Torappu_SandboxV3CookSpiceData": (
        (
            ("key", "string"), ("value", "clz_Torappu_SandboxV3CookSpiceData"),
        ),
    ),
    "clz_Torappu_SandboxV3BaseShopGoodExtraData": (
        (
            ("unlockDesc", "string"),
        ),
    ),
    "dict__string__clz_Torappu_SandboxV3BaseShopGoodExtraData": (
        (
            ("key", "string"), ("value", "clz_Torappu_SandboxV3BaseShopGoodExtraData"),
        ),
    ),
    "clz_Torappu_SandboxPermShopGoodData": (
        (
            ("goodId", "string"), ("itemId", "string"), ("count", "int"),
            ("coinType", "enum__Torappu_SandboxShopCoinType"), ("value", "int"), ("stock", "int"),
        ),
    ),
    "dict__string__clz_Torappu_SandboxPermShopGoodData": (
        (
            ("key", "string"), ("value", "clz_Torappu_SandboxPermShopGoodData"),
        ),
    ),
    "clz_Torappu_SandboxPermShopSellData": (
        (
            ("itemId", "string"), ("countInUnit", "int"), ("sellCoinType", "enum__Torappu_SandboxShopCoinType"),
            ("sellVal", "int"),
        ),
    ),
    "dict__string__clz_Torappu_SandboxPermShopSellData": (
        (
            ("key", "string"), ("value", "clz_Torappu_SandboxPermShopSellData"),
        ),
    ),
    "clz_Torappu_SandboxV3StageShopData": (
        (
            ("shopId", "string"), ("stageId", "string"), ("shopType", "enum__Torappu_SandboxV3ShopType"),
            ("priority", "int"), ("canRefresh", "bool"), ("displaySlot", "int"),
        ),
    ),
    "dict__string__list_clz_Torappu_SandboxV3StageShopData": (
        (
            ("key", "string"), ("value", "[clz_Torappu_SandboxV3StageShopData]"),
        ),
    ),
    "clz_Torappu_SandboxShopSlotData": (
        (
            ("slotId", "int"), ("sortId", "int"), ("itemPoolId", "string"), ("priceModifier", "float"),
        ),
    ),
    "clz_Torappu_SandboxV3ShopDetailData": (
        (
            ("slotDataList", "[clz_Torappu_SandboxShopSlotData]"),
        ),
    ),
    "dict__string__clz_Torappu_SandboxV3ShopDetailData": (
        (
            ("key", "string"), ("value", "clz_Torappu_SandboxV3ShopDetailData"),
        ),
    ),
    "clz_Torappu_SandboxV3ShopGoodPoolItemData": (
        (
            ("goodId", "string"), ("weight", "int"),
        ),
    ),
    "clz_Torappu_SandboxV3ShopGoodPoolData": (
        (
            ("itemPoolId", "string"), ("normalItemList", "[clz_Torappu_SandboxV3ShopGoodPoolItemData]"),
            ("guaranteeItemList", "[clz_Torappu_SandboxV3ShopGoodPoolItemData]"),
        ),
    ),
    "dict__string__clz_Torappu_SandboxV3ShopGoodPoolData": (
        (
            ("key", "string"), ("value", "clz_Torappu_SandboxV3ShopGoodPoolData"),
        ),
    ),
    "clz_Torappu_SandboxShopCoinTypeData": (
        (
            ("coinTye", "enum__Torappu_SandboxShopCoinType"), ("itemId", "string"), ("coinIcon", "string"),
            ("coinColorStr", "string"),
        ),
    ),
    "dict__string__clz_Torappu_SandboxShopCoinTypeData": (
        (
            ("key", "string"), ("value", "clz_Torappu_SandboxShopCoinTypeData"),
        ),
    ),
    "clz_Torappu_SandboxV3EventSceneData": (
        (
            ("sceneId", "string"), ("title", "string"), ("desc", "string"), ("choiceIdList", "[string]"),
        ),
    ),
    "dict__string__clz_Torappu_SandboxV3EventSceneData": (
        (
            ("key", "string"), ("value", "clz_Torappu_SandboxV3EventSceneData"),
        ),
    ),
    "clz_Torappu_SandboxV3EventChoiceData": (
        (
            ("choiceId", "string"), ("title", "string"), ("desc", "string"), ("expeditionId", "string"),
        ),
    ),
    "dict__string__clz_Torappu_SandboxV3EventChoiceData": (
        (
            ("key", "string"), ("value", "clz_Torappu_SandboxV3EventChoiceData"),
        ),
    ),
    "clz_Torappu_SandboxV3EventExpeditionData": (
        (
            ("expeditionId", "string"), ("charCount", "int"),
            ("requiredProfession", "enum__Torappu_ProfessionCategory"), ("minEliteRank", "int"),
        ),
    ),
    "dict__string__clz_Torappu_SandboxV3EventExpeditionData": (
        (
            ("key", "string"), ("value", "clz_Torappu_SandboxV3EventExpeditionData"),
        ),
    ),
    "clz_Torappu_SandboxV3TrapData": (
        (
            ("trapCfgId", "string"), ("trapId", "string"), ("trapPhase", "int"), ("trapLevel", "int"),
            ("skillIndex", "int"), ("skillLevel", "int"), ("itemId", "string"),
            ("trapType", "enum__Torappu_SandboxV3TrapType"), ("trapIcon", "string"), ("prosperity", "int"),
            ("aesthetics", "int"), ("trapGroup", "string"), ("overrideMaxDeployCnt", "int"),
            ("handCoverItemId", "string"),
        ),
    ),
    "dict__string__clz_Torappu_SandboxV3TrapData": (
        (
            ("key", "string"), ("value", "clz_Torappu_SandboxV3TrapData"),
        ),
    ),
    "clz_Torappu_SandboxV3TrapTypeData": (
        (
            ("trapType", "enum__Torappu_SandboxV3TrapType"), ("typeName", "string"), ("typeImg", "string"),
            ("sortId", "int"), ("tagColor", "string"),
        ),
    ),
    "dict__string__clz_Torappu_SandboxV3TrapTypeData": (
        (
            ("key", "string"), ("value", "clz_Torappu_SandboxV3TrapTypeData"),
        ),
    ),
    "clz_Torappu_SandboxV3BaseTrapData": (
        (
            ("trapCfgId", "string"), ("trapId", "string"), ("trapPhase", "int"), ("trapLevel", "int"),
            ("skillIndex", "int"), ("skillLevel", "int"), ("itemId", "string"), ("upgradeItemId", "string"),
            ("trapType", "enum__Torappu_SandboxV3BaseTrapType"),
            ("buildType", "enum__Torappu_SandboxV3BaseBuildType"), ("buildScore", "int"),
            ("derivedBuildType", "[string]"), ("derivedItemNMaxCnt", "[dict__string__int]"),
        ),
    ),
    "dict__string__clz_Torappu_SandboxV3BaseTrapData": (
        (
            ("key", "string"), ("value", "clz_Torappu_SandboxV3BaseTrapData"),
        ),
    ),
    "clz_Torappu_GridPosition": (
        (
            ("row", "int"), ("col", "int"),
        ),
    ),
    "clz_Torappu_RangeData": (
        (
            ("id", "string"), ("direction", "enum__Torappu_SharedConsts_Direction"),
            ("grids", "[clz_Torappu_GridPosition]"),
        ),
    ),
    "clz_Torappu_SandboxV3ElectricTransferData": (
        (
            ("itemId", "string"), ("calType", "enum__Torappu_SandboxV3ElectricTransferType"),
            ("attackRange", "string"), ("attackRangeData", "clz_Torappu_RangeData"), ("skillParam", "string"),
            ("supplyType", "[string]"), ("powerOutput", "[dict__string__float]"),
        ),
    ),
    "dict__string__clz_Torappu_SandboxV3ElectricTransferData": (
        (
            ("key", "string"), ("value", "clz_Torappu_SandboxV3ElectricTransferData"),
        ),
    ),
    "clz_Torappu_SandboxV3BaseTrapTypeData": (
        (
            ("trapType", "enum__Torappu_SandboxV3BaseTrapType"), ("typeName", "string"), ("iconId", "string"),
            ("sortId", "int"),
        ),
    ),
    "dict__string__clz_Torappu_SandboxV3BaseTrapTypeData": (
        (
            ("key", "string"), ("value", "clz_Torappu_SandboxV3BaseTrapTypeData"),
        ),
    ),
    "clz_Torappu_SandboxV3BuildRuleData": (
        (
            ("buildType1", "enum__Torappu_SandboxV3BaseBuildType"), ("buildType2", "[string]"),
            ("extraBuildScore", "int"), ("extraScoreDesc", "string"), ("sortId", "int"),
        ),
    ),
    "clz_Torappu_SandboxV3BuildScoreData": (
        (
            ("itemId", "string"), ("paramType", "enum__Torappu_SandboxV3BuildScoreType"), ("buildScore", "int"),
            ("sortId", "int"),
        ),
    ),
    "dict__string__clz_Torappu_SandboxV3BuildScoreData": (
        (
            ("key", "string"), ("value", "clz_Torappu_SandboxV3BuildScoreData"),
        ),
    ),
    "clz_Torappu_SandboxV3CoinCostData": (
        (
            ("coinType", "enum__Torappu_SandboxShopCoinType"), ("coinCount", "int"),
        ),
    ),
    "clz_Torappu_SandboxV3BaseTrapUpgradeData": (
        (
            ("itemId", "string"), ("upgradeItemId", "string"),
            ("costCoinList", "[clz_Torappu_SandboxV3CoinCostData]"), ("upgradeDesc", "string"),
            ("upgradeCondition", "string"), ("upgradeParamList", "[string]"),
        ),
    ),
    "dict__string__clz_Torappu_SandboxV3BaseTrapUpgradeData": (
        (
            ("key", "string"), ("value", "clz_Torappu_SandboxV3BaseTrapUpgradeData"),
        ),
    ),
    "clz_Torappu_SandboxV3BuildAnimalData": (
        (
            ("itemId", "string"), ("enemyId", "string"), ("isLegend", "bool"), ("isShiny", "bool"),
        ),
    ),
    "dict__string__clz_Torappu_SandboxV3BuildAnimalData": (
        (
            ("key", "string"), ("value", "clz_Torappu_SandboxV3BuildAnimalData"),
        ),
    ),
    "clz_Torappu_SandboxV3BaseTrapDeployData": (
        (
            ("baseLevel", "int"), ("maxDeployCnt", "int"),
        ),
    ),
    "dict__string__list_clz_Torappu_SandboxV3BaseTrapDeployData": (
        (
            ("key", "string"), ("value", "[clz_Torappu_SandboxV3BaseTrapDeployData]"),
        ),
    ),
    "clz_Torappu_SandboxV3ProcessRecipeData": (
        (
            ("recipeCfgId", "string"), ("recipeLevel", "int"), ("recipeItemId", "string"),
            ("materials", "[dict__string__int]"), ("outputItemId", "string"), ("outputCnt", "int"),
            ("outputProsperity", "int"), ("recipeName", "string"), ("outputSkillIcon", "string"),
        ),
    ),
    "dict__string__clz_Torappu_SandboxV3ProcessRecipeData": (
        (
            ("key", "string"), ("value", "clz_Torappu_SandboxV3ProcessRecipeData"),
        ),
    ),
    "clz_Torappu_SandboxV3BuildRecipeData": (
        (
            ("recipeCfgId", "string"), ("recipeItemId", "string"), ("materials", "[dict__string__int]"),
            ("outputItemId", "string"), ("outputTrapType", "enum__Torappu_SandboxV3TrapType"),
            ("withdrawRatio", "int"), ("outputCnt", "int"),
        ),
    ),
    "dict__string__clz_Torappu_SandboxV3BuildRecipeData": (
        (
            ("key", "string"), ("value", "clz_Torappu_SandboxV3BuildRecipeData"),
        ),
    ),
    "clz_Torappu_SandboxV3EnemyRewardItem": (
        (
            ("itemId", "string"), ("count", "int"), ("rewardType", "enum__Torappu_SandboxV3EnemyRewardType"),
            ("weight", "int"),
        ),
    ),
    "dict__int__list_clz_Torappu_SandboxV3EnemyRewardItem": (
        (
            ("key", "int"), ("value", "[clz_Torappu_SandboxV3EnemyRewardItem]"),
        ),
    ),
    "clz_Torappu_SandboxV3EnemyRewardData": (
        (
            ("sourceId", "string"), ("slotDict", "[dict__int__list_clz_Torappu_SandboxV3EnemyRewardItem]"),
        ),
    ),
    "dict__string__clz_Torappu_SandboxV3EnemyRewardData": (
        (
            ("key", "string"), ("value", "clz_Torappu_SandboxV3EnemyRewardData"),
        ),
    ),
    "clz_Torappu_SandboxV3EnemyLevelRewardData": (
        (
            ("enemyLevelType", "string"), ("slotDict", "[dict__int__list_clz_Torappu_SandboxV3EnemyRewardItem]"),
        ),
    ),
    "dict__string__clz_Torappu_SandboxV3EnemyLevelRewardData": (
        (
            ("key", "string"), ("value", "clz_Torappu_SandboxV3EnemyLevelRewardData"),
        ),
    ),
    "dict__string__list_dict__string__int": (
        (
            ("key", "string"), ("value", "[dict__string__int]"),
        ),
    ),
    "clz_Torappu_SandboxV3ProsParam": (
        (
            ("threshold", "int"), ("plusValue", "float"), ("level", "int"),
        ),
    ),
    "dict__int__float": (
        (
            ("key", "int"), ("value", "float"),
        ),
    ),
    "clz_Torappu_SandboxV3StatParamData": (
        (
            ("statId", "string"), ("prosParams", "[clz_Torappu_SandboxV3ProsParam]"),
            ("aesthParams", "[dict__int__float]"),
        ),
    ),
    "dict__string__clz_Torappu_SandboxV3StatParamData": (
        (
            ("key", "string"), ("value", "clz_Torappu_SandboxV3StatParamData"),
        ),
    ),
    "clz_Torappu_SandboxV3WeatherData": (
        (
            ("weatherId", "string"), ("name", "string"), ("runeId", "string"), ("exRuneId", "string"),
            ("funcDesc", "string"), ("desc", "string"), ("enableFog", "bool"), ("screenEffectId", "string"),
        ),
    ),
    "dict__string__clz_Torappu_SandboxV3WeatherData": (
        (
            ("key", "string"), ("value", "clz_Torappu_SandboxV3WeatherData"),
        ),
    ),
    "clz_Torappu_SandboxV3RelicPart": (
        (
            ("key", "string"), ("selector", "string"), ("allowMultiple", "bool"),
            ("blackboard", "[clz_Torappu_Blackboard_DataPair]"),
        ),
    ),
    "clz_Torappu_SandboxV3RelicData": (
        (
            ("relicId", "string"), ("parts", "[clz_Torappu_SandboxV3RelicPart]"),
        ),
    ),
    "dict__string__clz_Torappu_SandboxV3RelicData": (
        (
            ("key", "string"), ("value", "clz_Torappu_SandboxV3RelicData"),
        ),
    ),
    "clz_Torappu_SandboxV3BandLevelData": (
        (
            ("level", "int"), ("effectDesc", "string"), ("unlockCondDesc", "string"),
        ),
    ),
    "clz_Torappu_SandboxV3BandData": (
        (
            ("bandId", "string"), ("name", "string"), ("sortId", "int"), ("bandIcon", "string"),
            ("levelList", "[clz_Torappu_SandboxV3BandLevelData]"),
        ),
    ),
    "dict__string__clz_Torappu_SandboxV3BandData": (
        (
            ("key", "string"), ("value", "clz_Torappu_SandboxV3BandData"),
        ),
    ),
    "clz_Torappu_SandboxV3TaskSlotData": (
        (
            ("slotId", "string"), ("stageId", "string"), ("unlockDay", "int"), ("isFixed", "bool"),
            ("fixedTasks", "[string]"), ("taskLevel", "int"),
        ),
    ),
    "dict__string__clz_Torappu_SandboxV3TaskSlotData": (
        (
            ("key", "string"), ("value", "clz_Torappu_SandboxV3TaskSlotData"),
        ),
    ),
    "clz_Torappu_SandboxV3TaskPoolWeightItem": (
        (
            ("taskId", "string"), ("weight", "int"),
        ),
    ),
    "clz_Torappu_SandboxV3TaskPoolData": (
        (
            ("poolId", "string"), ("taskWeights", "[clz_Torappu_SandboxV3TaskPoolWeightItem]"),
        ),
    ),
    "dict__string__clz_Torappu_SandboxV3TaskPoolData": (
        (
            ("key", "string"), ("value", "clz_Torappu_SandboxV3TaskPoolData"),
        ),
    ),
    "list_string": (
        (
            ("values", "[string]"),
        ),
    ),
    "clz_Torappu_SandboxV3TaskData": (
        (
            ("taskId", "string"), ("taskBaseDesc", "string"), ("taskDesc", "string"), ("taskLevel", "int"),
            ("difficulty", "enum__Torappu_SandboxV3TaskDifficultyType"),
            ("taskType", "enum__Torappu_SandboxV3TaskType"), ("taskTypeDesc", "string"), ("strParams", "[string]"),
            ("intParams", "[int]"), ("powerValue", "int"), ("rewards", "[string]"), ("typeMask", "int"),
            ("checkRecipes", "[list_string]"), ("taskGroup", "string"), ("preTaskGroupChain", "[string]"),
        ),
    ),
    "dict__string__clz_Torappu_SandboxV3TaskData": (
        (
            ("key", "string"), ("value", "clz_Torappu_SandboxV3TaskData"),
        ),
    ),
    "clz_Torappu_SandboxV3AvgPostTaskData": (
        (
            ("taskId", "string"), ("avgId", "string"), ("questId", "string"),
        ),
    ),
    "dict__string__clz_Torappu_SandboxV3AvgPostTaskData": (
        (
            ("key", "string"), ("value", "clz_Torappu_SandboxV3AvgPostTaskData"),
        ),
    ),
    "clz_Torappu_SandboxV3LivestockData": (
        (
            ("enemyId", "string"), ("livestockItemId", "string"), ("livestockEnemyId", "string"),
            ("shinyLivestockItemId", "string"), ("shinyLivestockEnemyId", "string"), ("shinyRate", "float"),
            ("isLegend", "bool"),
        ),
    ),
    "dict__string__clz_Torappu_SandboxV3LivestockData": (
        (
            ("key", "string"), ("value", "clz_Torappu_SandboxV3LivestockData"),
        ),
    ),
    "clz_Torappu_SandboxV3GameConst": (
        (
            ("basementGoldItemId", "string"), ("basementGoldExItemId", "string"), ("maxDefendCount", "int"),
            ("defendProgressVolume", "int"), ("defaultModeId", "string"), ("defaultDifficultyId", "string"),
            ("hardDifficultyLevel", "int"), ("basementMapUnlockLevel", "int"), ("defendUnlockLevel", "int"),
            ("highBgmBaseLevel", "int"), ("buildModeBgmHome", "string"), ("collectionBaseGoldId", "string"),
            ("collectionBaseGoldCount", "int"), ("collectionMinTime", "long"), ("collectionMaxTime", "long"),
            ("baseCoinMax", "int"), ("developmentPointsTotal", "int"), ("recruitBuyTime", "int"),
            ("recruitStartPrice", "int"), ("recruitPriceMultiply", "float"), ("recruitName", "string"),
            ("recruitUsage", "string"), ("shopDiscountRate", "float"), ("shopDiscountNumMin", "int"),
            ("shopDiscountNumMax", "int"), ("shopDiscountValueMin", "float"), ("shopDiscountValueMax", "float"),
            ("refreshPrice", "int"), ("multiplyFactor", "float"), ("maxRefreshPrice", "int"),
            ("refreshCoinType", "enum__Torappu_SandboxShopCoinType"),
            ("recruitCoinType", "enum__Torappu_SandboxShopCoinType"), ("characterLimit", "int"),
            ("maxLifePoint", "int"), ("initialCost", "int"), ("maxCost", "int"), ("giveUpRewardItemId", "string"),
            ("giveUpRewardItemCnt", "int"), ("recipeOriginRefreshTimes", "int"), ("recipeRepeatDamp", "float"),
            ("taskOptionCnt", "int"), ("taskRepeatDamp", "float"), ("taskOriginRefreshTimes", "int"),
            ("taskNotAllowRefreshStage", "[string]"), ("taskTimeStampType", "enum__Torappu_SandboxV3TaskType"),
            ("aestheticsRewardItem", "string"), ("repeatRelicConvertId", "string"),
            ("repeatRecipeConvertId", "string"), ("repeatRecipeConvertCount", "int"), ("bagPreviewCnt", "int"),
            ("bagPreviewFixedItems", "[string]"), ("bagPreviewFixedCnt", "int"), ("charRarityColorList", "[string]"),
            ("spicedFoodNameFmt", "string"), ("essentialFoodMatItemId", "string"), ("baseCleanerItemId", "string"),
            ("baseStartPointLocation", "string"), ("electricPowerMax", "int"), ("basementNodeId", "string"),
            ("recipeRefreshPriceInit", "int"), ("recipeRefreshPriceAdd", "int"), ("recipeRefreshPriceMax", "int"),
            ("recipeRefreshItemId", "string"), ("dayPassRecruitRefreshItemId", "string"),
            ("dayPassRecruitRefreshCount", "[int]"), ("dayPassRecruitSubProfessionCount", "int"),
            ("dayPassRecruitProfessionCount", "int"), ("tempRecruitPercentage", "float"),
            ("shopNpcRefreshStatus", "string"), ("imgLoadingNormalName", "string"), ("techTokenRatio", "float"),
            ("luckyRewardMax", "int"), ("bandAchievementScore", "int"), ("generalTrademanSkillIndex", "int"),
            ("generalTrademanAVGPath", "string"), ("hideCookEntryNodeIds", "[string]"),
            ("hideShopEntryNodeIds", "[string]"), ("showProcessorNotWorkingInterval", "int"),
            ("neutralBossEnemyId", "[string]"), ("specialBossEnemyId", "[string]"),
            ("taskPredecessorRampUp", "float"), ("rainbowShinyAnimalRateMul", "float"),
            ("enemyKillBlacklist", "[string]"),
        ),
    ),
    "clz_Torappu_SandboxV3SubStageRoomConstraint": (
        (
            ("top", "[dict__string__int]"), ("bottom", "[dict__string__int]"), ("left", "[dict__string__int]"),
            ("right", "[dict__string__int]"),
        ),
    ),
    "dict__string__clz_Torappu_SandboxV3SubStageRoomConstraint": (
        (
            ("key", "string"), ("value", "clz_Torappu_SandboxV3SubStageRoomConstraint"),
        ),
    ),
    "clz_Torappu_SandboxV3RandomMapPool": (
        (
            ("elements", "[dict__string__clz_Torappu_SandboxV3SubStageRoomConstraint]"),
        ),
    ),
    "dict__string__clz_Torappu_SandboxV3RandomMapPool": (
        (
            ("key", "string"), ("value", "clz_Torappu_SandboxV3RandomMapPool"),
        ),
    ),
    "clz_Torappu_SandboxV3Data": (
        (
            ("modeDatas", "[dict__string__clz_Torappu_SandboxV3ModeData]"),
            ("mainMapData", "clz_Torappu_SandboxV3MapData"),
            ("nodeTypeData", "[dict__string__clz_Torappu_SandboxV3NodeTypeData]"),
            ("stageData", "[dict__string__clz_Torappu_SandboxV3StageData]"),
            ("storyStageData", "[dict__string__clz_Torappu_SandboxV3StoryStageData]"),
            ("exploreStageData", "[dict__string__clz_Torappu_SandboxV3ExploreStageData]"),
            ("exploreStageDifficultyData", "[dict__string__clz_Torappu_SandboxV3ExploreStageDifficultyData]"),
            ("subStageData", "[dict__string__clz_Torappu_SandboxV3SubStageData]"),
            ("stageDropData", "[dict__string__clz_Torappu_SandboxV3StageDropData]"),
            ("navigationNodeIds", "[string]"), ("itemTypeData", "[dict__string__clz_Torappu_SandboxV3ItemTypeData]"),
            ("bagItemTypeData", "[dict__string__clz_Torappu_SandboxV3BagItemTypeData]"),
            ("toolkitContentData", "[dict__string__clz_Torappu_SandboxV3ToolkitContentData]"),
            ("itemRandomPoolData", "[dict__string__clz_Torappu_SandboxV3ItemRandomPoolData]"),
            ("randomItemData", "[dict__string__clz_Torappu_SandboxV3RandomItemData]"),
            ("itemExtraData", "[dict__string__clz_Torappu_SandboxV3ItemExtraData]"),
            ("developmentData", "[dict__string__clz_Torappu_SandboxDevelopmentData]"),
            ("developmentLineSegmentDatas", "[clz_Torappu_SandboxDevelopmentLineSegmentData]"),
            ("defendScoreData", "[clz_Torappu_SandboxV3DefendScoreData]"),
            ("zoneDefendDatas", "[dict__string__clz_Torappu_SandboxV3ZoneDefendData]"),
            ("basementUpdateDatas", "[clz_Torappu_SandboxV3BasementUpdateData]"),
            ("basementPreviewDatas", "[dict__string__clz_Torappu_SandboxV3BasementUpdateFunctionPreviewDetailData]"),
            ("wonderDatas", "[dict__string__clz_Torappu_SandboxV3WonderData]"),
            ("buildScoreGroupDatas", "[dict__string__clz_Torappu_SandboxV3BuildScoreGroupData]"),
            ("basementWeatherWeights", "[dict__string__int]"),
            ("questData", "[dict__string__clz_Torappu_SandboxV3QuestData]"),
            ("npcData", "[dict__string__clz_Torappu_SandboxV3NpcData]"),
            ("enemyNpcData", "[dict__string__clz_Torappu_SandboxV3EnemyNpcData]"),
            ("dialogData", "[dict__string__clz_Torappu_SandboxV3DialogData]"),
            ("questLineData", "[dict__string__clz_Torappu_SandboxV3QuestLineData]"),
            ("questLineStoryData", "[dict__string__string]"),
            ("guideQuestData", "[dict__string__clz_Torappu_SandboxV3GuideQuestData]"),
            ("cookbookData", "[dict__string__clz_Torappu_SandboxV3CookbookData]"),
            ("cookSpiceData", "[dict__string__clz_Torappu_SandboxV3CookSpiceData]"),
            ("baseShopGoodExtraData", "[dict__string__clz_Torappu_SandboxV3BaseShopGoodExtraData]"),
            ("baseShopGoodData", "[dict__string__clz_Torappu_SandboxPermShopGoodData]"),
            ("baseShopSellData", "[dict__string__clz_Torappu_SandboxPermShopSellData]"),
            ("baseShopCoinList", "[string]"), ("baseTrapItemListMap", "[dict__string__list_string]"),
            ("stageShopListData", "[dict__string__list_clz_Torappu_SandboxV3StageShopData]"),
            ("shopDetailData", "[dict__string__clz_Torappu_SandboxV3ShopDetailData]"),
            ("shopTypeCoinMap", "[dict__string__list_string]"),
            ("shopGoodPoolData", "[dict__string__clz_Torappu_SandboxV3ShopGoodPoolData]"),
            ("shopGoodData", "[dict__string__clz_Torappu_SandboxPermShopGoodData]"),
            ("shopSellData", "[dict__string__clz_Torappu_SandboxPermShopSellData]"),
            ("shopCoinTypeData", "[dict__string__clz_Torappu_SandboxShopCoinTypeData]"),
            ("eventSceneData", "[dict__string__clz_Torappu_SandboxV3EventSceneData]"),
            ("eventChoiceData", "[dict__string__clz_Torappu_SandboxV3EventChoiceData]"),
            ("eventExpeditionData", "[dict__string__clz_Torappu_SandboxV3EventExpeditionData]"),
            ("trapData", "[dict__string__clz_Torappu_SandboxV3TrapData]"),
            ("trapTypeData", "[dict__string__clz_Torappu_SandboxV3TrapTypeData]"),
            ("baseTrapData", "[dict__string__clz_Torappu_SandboxV3BaseTrapData]"),
            ("electricTransferData", "[dict__string__clz_Torappu_SandboxV3ElectricTransferData]"),
            ("electricBuildingList", "[string]"),
            ("baseTrapTypeData", "[dict__string__clz_Torappu_SandboxV3BaseTrapTypeData]"),
            ("buildRuleData", "[clz_Torappu_SandboxV3BuildRuleData]"),
            ("buildScoreData", "[dict__string__clz_Torappu_SandboxV3BuildScoreData]"),
            ("baseTrapUpgradeData", "[dict__string__clz_Torappu_SandboxV3BaseTrapUpgradeData]"),
            ("buildAnimalData", "[dict__string__clz_Torappu_SandboxV3BuildAnimalData]"),
            ("baseTrapDeployMap", "[dict__string__list_clz_Torappu_SandboxV3BaseTrapDeployData]"),
            ("processRecipeData", "[dict__string__clz_Torappu_SandboxV3ProcessRecipeData]"),
            ("buildRecipeData", "[dict__string__clz_Torappu_SandboxV3BuildRecipeData]"),
            ("buildTipData", "[clz_Torappu_TipData]"),
            ("enemyRewardData", "[dict__string__clz_Torappu_SandboxV3EnemyRewardData]"),
            ("enemyLevelRewardData", "[dict__string__clz_Torappu_SandboxV3EnemyLevelRewardData]"),
            ("milestoneRewardPools", "[dict__string__list_string]"),
            ("recipeWeight", "[dict__string__list_dict__string__int]"),
            ("paramData", "[dict__string__clz_Torappu_SandboxV3StatParamData]"),
            ("weatherData", "[dict__string__clz_Torappu_SandboxV3WeatherData]"),
            ("runeDatas", "[dict__string__clz_Torappu_RuneTable_PackedRuneData]"),
            ("relicData", "[dict__string__clz_Torappu_SandboxV3RelicData]"),
            ("bandDataMap", "[dict__string__clz_Torappu_SandboxV3BandData]"),
            ("modeType2BandIdListMap", "[dict__string__list_string]"),
            ("taskSlotData", "[dict__string__clz_Torappu_SandboxV3TaskSlotData]"),
            ("taskPoolData", "[dict__string__clz_Torappu_SandboxV3TaskPoolData]"),
            ("taskData", "[dict__string__clz_Torappu_SandboxV3TaskData]"),
            ("avgPostTaskData", "[dict__string__clz_Torappu_SandboxV3AvgPostTaskData]"),
            ("livestockData", "[dict__string__clz_Torappu_SandboxV3LivestockData]"),
            ("achievementData", "[dict__string__clz_Torappu_SandboxArchiveAchievementData]"),
            ("achievementTypeData", "[dict__string__clz_Torappu_SandboxArchiveAchievementTypeData]"),
            ("archiveQuestData", "[dict__string__clz_Torappu_SandboxArchiveQuestData]"),
            ("archiveQuestTypeData", "[dict__string__clz_Torappu_SandboxArchiveQuestTypeData]"),
            ("archiveMusicUnlockData", "[dict__string__clz_Torappu_SandboxArchiveMusicUnlockData]"),
            ("gameConst", "clz_Torappu_SandboxV3GameConst"), ("shopUpdateTimeData", "[long]"),
            ("extraLoadEnemies", "[string]"), ("randomMapPool", "[dict__string__clz_Torappu_SandboxV3RandomMapPool]"),
        ),
    ),
    "dict__string__clz_Torappu_SandboxV3Data": (
        (
            ("key", "string"), ("value", "clz_Torappu_SandboxV3Data"),
        ),
    ),
    "clz_Torappu_SandboxPermDetailData": (
        (
            ("SANDBOX_V2", "[dict__string__clz_Torappu_SandboxV2Data]"),
            ("SANDBOX_V3", "[dict__string__clz_Torappu_SandboxV3Data]"),
        ),
    ),
    "clz_Torappu_SandboxPermItemData": (
        (
            ("itemId", "string"), ("itemType", "enum__Torappu_SandboxPermItemType"), ("itemName", "string"),
            ("itemUsage", "string"), ("itemDesc", "string"), ("itemRarity", "int"), ("sortId", "int"),
            ("obtainApproach", "string"),
        ),
    ),
    "dict__string__clz_Torappu_SandboxPermItemData": (
        (
            ("key", "string"), ("value", "clz_Torappu_SandboxPermItemData"),
        ),
    ),
    "clz_Torappu_SandboxPermTable": (
        (
            ("basicInfo", "[dict__string__clz_Torappu_SandboxPermBasicData]"),
            ("detail", "clz_Torappu_SandboxPermDetailData"),
            ("itemData", "[dict__string__clz_Torappu_SandboxPermItemData]"),
        ),
    ),
}

# enum name -> distinct (base type, ((member, value), ...)) layouts
ENUMS = {
    "enum__Torappu_SandboxPermTemplateType": (
        ("int", (
            ("NONE", 0), ("SANDBOX_V2", 1), ("SANDBOX_V3", 2),
        )),
    ),
    "enum__Torappu_SandboxV2TrapItemType": (
        ("int", (
            ("NONE", 0), ("BATTLE", 1), ("TACTICAL", 2), ("FUNCTION", 3), ("ANIMAL", 4),
        )),
    ),
    "enum__Torappu_SandboxV2ItemTrapTag": (
        ("int", (
            ("OUTPUT", 0), ("COLLECTION", 1), ("IMPAIR", 2), ("ENHANCE", 3), ("EXPLORE", 4), ("SPECTACLE", 5),
            ("DECORATE", 6), ("DEFEND", 7), ("SCOUT", 8),
        )),
    ),
    "enum__Torappu_SandboxV2CraftItemType": (
        ("int", (
            ("BASE_BUILDING", 0), ("TACTICAL", 1), ("COMBAT_BUILDING", 2),
        )),
    ),
    "enum__Torappu_SandboxPermItemType": (
        ("int", (
            ("NONE", 0), ("TACTICAL", 1), ("BUILDING", 2), ("BUILDINGMAT", 3), ("FOOD", 4), ("FOODMAT", 5),
            ("SPECIALMAT", 6), ("COIN", 9), ("CRAFT", 10), ("PLACEHOLDER", 11), ("STAMINAPOT", 12), ("ANIMAL", 13),
            ("INSECT", 14), ("SLUGITEM", 15), ("RELIC", 16), ("RECIPE", 17), ("PRODUCT", 18), ("TOOLKIT", 19),
            ("RANDRELIC", 20), ("RANDRECIPE", 21), ("CURRENCY", 22), ("COOKBOOK", 23), ("BASEBUILDING", 24),
            ("BASECOIN", 25), ("BASEANIMAL", 26), ("BASETACTICAL", 27), ("TECHPOINT", 28),
        )),
    ),
    "enum__Torappu_SandboxFoodMatType": (
        ("int", (
            ("MAIN", 0), ("SUB", 1),
        )),
    ),
    "enum__Torappu_SandboxFoodAttribute": (
        ("int", (
            ("NONE", 0), ("SURVIVE", 1), ("COST", 2), ("ATTACK", 3), ("COOLDOWN", 4), ("SKILL_POINT", 5),
            ("SPECIAL", 6), ("ENHANCED", 7), ("FUNCTION", 8),
        )),
    ),
    "enum__Torappu_SandboxFoodVariantType": (
        ("int", (
            ("NONE", 0), ("ALPHA", 1), ("BETA", 2), ("GAMMA", 3),
        )),
    ),
    "enum__Torappu_SandboxV2NodeType": (
        ("int", (
            ("NONE", 0), ("HOME", 1), ("HOME_OUTPOST", 2), ("BATTLE", 3), ("NEST", 4), ("COLLECT", 5), ("HUNT", 6),
            ("CAVE", 7), ("MINE", 8), ("ENCOUNTER", 9), ("EXPEDITION", 10), ("SHOP", 11), ("GATE", 12),
            ("MARKET", 13), ("HOME_PORTABLE", 14), ("HOME_PORTABLE_RIFT", 15), ("SELECTION", 16), ("RACING", 17),
        )),
    ),
    "enum__Torappu_SandboxV2WeatherType": (
        ("int", (
            ("NORMAL", 0), ("RAINFOREST", 1), ("VOLCANO", 2), ("DESERT", 3),
        )),
    ),
    "enum__Torappu_SandboxV2EnemyRushType": (
        ("int", (
            ("NORMAL", 0), ("ELITE", 1), ("BOSS", 2), ("BANDIT", 3), ("RALLY", 4), ("THIEF", 5), ("MESSENGER", 6),
            ("INSECT", 7),
        )),
    ),
    "enum__Torappu_SandboxV2SeasonType": (
        ("int", (
            ("NONE", 0), ("DRY", 1), ("RAINY", 2), ("CHALLENGE", 3),
        )),
    ),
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
    "enum__Torappu_TipData_Category": (
        ("int", (
            ("NONE", 0), ("BATTLE", 1), ("UI", 2), ("BUILDING", 4), ("GACHA", 8), ("MISC", 16), ("ALL", 31),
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
    "enum__Torappu_LevelData_Difficulty": (
        ("int", (
            ("NONE", 0), ("NORMAL", 1), ("FOUR_STAR", 2), ("EASY", 4), ("SIX_STAR", 8), ("ALL", 15),
        )),
    ),
    "enum__Torappu_SandboxV2QuestRouteType": (
        ("int", (
            ("NONE", 0), ("ENEMY_RUSH", 1), ("EVENT", 2), ("NODE", 3), ("NPC", 4),
        )),
    ),
    "enum__Torappu_SandboxV2QuestLineType": (
        ("int", (
            ("NONE", 0), ("MAIN", 1), ("SIDE", 2), ("GUIDE", 3), ("TRAINING", 4),
        )),
    ),
    "enum__Torappu_SandboxV2NpcType": (
        ("int", (
            ("NORMAL", 0), ("FIXED_RIFT", 1), ("RANDOM_RIFT", 2), ("PREY_RIFT", 3),
        )),
    ),
    "enum__Torappu_BattleDialogType": (
        ("int", (
            ("NONE", 0), ("BEFORE", 1), ("REACT", 2), ("AFTER", 3), ("ENUM", 4),
        )),
    ),
    "enum__Torappu_SharedConsts_Direction": (
        ("int", (
            ("UP", 0), ("RIGHT", 1), ("DOWN", 2), ("LEFT", 3), ("E_NUM", 4), ("INVALID", 4),
        )),
    ),
    "enum__Torappu_SandboxV2QuestLineBadgeType": (
        ("int", (
            ("NONE", 0), ("SIDE", 1), ("GUIDE", 2), ("MAIN", 3), ("RIFT", 4),
        )),
    ),
    "enum__Torappu_SandboxV2QuestLineScopeType": (
        ("int", (
            ("MAIN", 0), ("RIFT", 1), ("ALL", 2),
        )),
    ),
    "enum__Torappu_SandboxDevelopmentType": (
        ("int", (
            ("NONE", 0), ("SURVIVE", 1), ("COLLECT", 2), ("SHOP", 3), ("BATTLE", 4), ("DUNGEON", 5), ("EXPLORE", 6),
            ("RESOURCE", 7), ("INITIAL", 8),
        )),
    ),
    "enum__Torappu_SandboxV2EventType": (
        ("int", (
            ("NONE", 0), ("EVENT", 1), ("MISSION", 2), ("QUEST_EVENT", 3), ("QUEST_MISSION", 4),
        )),
    ),
    "enum__Torappu_SandboxV2EventChoiceType": (
        ("int", (
            ("NONE", 0), ("NEXT", 1), ("LEAVE", 2), ("MISSION", 3),
        )),
    ),
    "enum__Torappu_ProfessionID": (
        ("int", (
            ("WARRIOR", 0), ("SNIPER", 1), ("TANK", 2), ("MEDIC", 3), ("SUPPORT", 4), ("CASTER", 5), ("SPECIAL", 6),
            ("PIONEER", 9), ("TOKEN", 7), ("TRAP", 8),
        )),
    ),
    "enum__Torappu_SandboxShopCoinType": (
        ("int", (
            ("DIMENSION_COIN", 0), ("GOLD", 1), ("BASE_GOLD", 2), ("BASE_GOLDEX", 3),
        )),
    ),
    "enum__Torappu_SandboxV2RiftMainTargetType": (
        ("int", (
            ("NONE", 0), ("FIND", 1), ("BOSS_HUNT", 2), ("WILD_HUNT", 3), ("PROTECT", 4), ("FIGHT", 5),
            ("CATCH_THIEF", 6), ("PREY_HUNT", 7),
        )),
    ),
    "enum__Torappu_SandboxArchiveQuestType": (
        ("int", (
            ("NONE", 0), ("MAIN", 1), ("SIDE", 2),
        )),
    ),
    "enum__Torappu_SandboxV2BaseUnlockFuncType": (
        ("int", (
            ("NONE", 0), ("HOME_PUTPOST", 1), ("HOME_PORTABLE", 2), ("REWARDSHOP", 3), ("TECH", 4), ("REAR", 5),
            ("BUILD", 6), ("SHOP", 7), ("RACING", 8),
        )),
    ),
    "enum__Torappu_SandboxV2BaseUnlockFuncDisplayType": (
        ("int", (
            ("NONE", 0), ("NEW", 1), ("UPDATE", 2), ("NUMBER", 3),
        )),
    ),
    "enum__Torappu_SandboxDevelopmentLineStyle": (
        ("int", (
            ("EMPTY", 0), ("LEVEL_PASS", 1), ("LEVEL_BLOCK", 2),
        )),
    ),
    "enum__Torappu_SandboxV2ConfirmIconType": (
        ("int", (
            ("COMMON", 0), ("EMERGENCY", 1), ("QUIT", 2), ("EVACUATE", 3), ("EVACUATELOSS", 4), ("NORMAL", 5),
            ("COMBAT", 6), ("CONSTRUCT", 7), ("NEXTDAY", 8), ("RIFT_EXIT", 9), ("LOAD_ARCHIVE", 10),
        )),
    ),
    "enum__Torappu_EvolvePhase": (
        ("int", (
            ("PHASE_0", 0), ("PHASE_1", 1), ("PHASE_2", 2), ("PHASE_3", 3), ("E_NUM", 4),
        )),
    ),
    "enum__Torappu_SandboxV2RacerTalentType": (
        ("int", (
            ("BORN", 0), ("LEARNED", 1),
        )),
    ),
    "enum__Torappu_SandboxV2RacerNameType": (
        ("int", (
            ("PREFIX", 0), ("SUFFIX", 1),
        )),
    ),
    "enum__Torappu_SandboxV3MapTileType": (
        ("int", (
            ("NONE", 0), ("TEXTURE", 1), ("BUILDING", 2),
        )),
    ),
    "enum__Torappu_SandboxV3NodeType": (
        ("int", (
            ("NONE", 0), ("HOME", 1), ("STORY", 2), ("EXPLORE", 3),
        )),
    ),
    "enum__Torappu_SandboxV3MilestoneStage": (
        ("int", (
            ("EARLY", 0), ("MIDDLE", 1), ("LATE", 2),
        )),
    ),
    "enum__Torappu_SandboxV3BagItemType": (
        ("int", (
            ("NONE", 0), ("MATERIALBAG", 1), ("RELICBAG", 2),
        )),
    ),
    "enum__Torappu_SandboxV3BasementUnlockFuncType": (
        ("int", (
            ("NONE", 0), ("HOME_PUTPOST", 1), ("TECH", 2), ("MAP", 3),
        )),
    ),
    "enum__Torappu_SandboxV3BasementUnlockFuncDisplayType": (
        ("int", (
            ("NONE", 0), ("NEW", 1), ("UPDATE", 2), ("NUMBER", 3),
        )),
    ),
    "enum__Torappu_ScoreGroupType": (
        ("int", (
            ("WONDER", 0), ("DEBRIS_CLEAN", 1), ("NPC_RECRUIT", 2), ("TRAP_BUILD", 3), ("TRAP_RULE", 4),
        )),
    ),
    "enum__Torappu_SandboxV3NpcType": (
        ("int", (
            ("NORMAL", 0), ("BASE", 1),
        )),
    ),
    "enum__Torappu_SandboxV3QuestLineBadgeType": (
        ("int", (
            ("NONE", 0), ("MAIN", 1), ("SIDE", 2), ("GUIDE", 3),
        )),
    ),
    "enum__Torappu_SandboxV3ShopType": (
        ("int", (
            ("NONE", 0), ("REST", 1), ("BATTLE", 2),
        )),
    ),
    "enum__Torappu_SandboxV3TrapType": (
        ("int", (
            ("PRODUCER", 0), ("INFRASTRUCTURE", 1), ("PROCESSOR", 2), ("SERVICE", 3), ("AESTHETICS", 4),
            ("TACTICAL", 5),
        )),
    ),
    "enum__Torappu_SandboxV3BaseTrapType": (
        ("int", (
            ("NONE", 0), ("PATH", 1), ("AGRICULTURE", 2), ("SETTLEMENT", 3), ("PDLINE", 4), ("DECORATION", 5),
            ("OTHER", 6),
        )),
    ),
    "enum__Torappu_SandboxV3BaseBuildType": (
        ("int", (
            ("NONE", 0), ("ROAD", 1), ("CANAL", 2), ("RAILWAY", 3), ("PRODUCTION", 4), ("HOUSE", 5), ("POWER", 6),
            ("BEAUTY", 7),
        )),
    ),
    "enum__Torappu_SandboxV3ElectricTransferType": (
        ("int", (
            ("NONE", 0), ("FUNCTION", 1), ("SUPPLY", 2), ("ADDITION", 3), ("AMPLIFY", 4),
        )),
    ),
    "enum__Torappu_SandboxV3BuildScoreType": (
        ("int", (
            ("NONE", 0), ("NPC", 1), ("TRAP", 2), ("LEVEL", 3), ("ENPC", 4),
        )),
    ),
    "enum__Torappu_SandboxV3EnemyRewardType": (
        ("int", (
            ("NONE", 0), ("ITEM", 1), ("POWER", 2), ("LUCKYDROP", 3),
        )),
    ),
    "enum__Torappu_SandboxV3TaskDifficultyType": (
        ("int", (
            ("NONE", 0), ("EASY", 1), ("NORMAL", 2), ("HARD", 3),
        )),
    ),
    "enum__Torappu_SandboxV3TaskType": (
        ("int", (
            ("DEPLOY_TRAP_BY_GROUP", 0), ("CONSTRUCT_TRAP_BY_GROUP", 1), ("OWN_TRAP_BY_GROUP", 2),
            ("OWN_TRAP_AND_DELIVER", 3), ("OWN_TRAP_BY_TYPE", 4), ("ITEM_DELIVERY", 5), ("GATHER", 6),
            ("KILL_ENEMY", 7), ("KILL_ENEMY_FILTER_BY_TAG", 8), ("KILL_ENEMY_FILTER_BY_LEVELTYPE", 9),
            ("UNLOCK_ROOM_BY_MASK", 10), ("UNLOCK_ROOM_CULMULATIVE", 11), ("CATCH_ANIMAL", 12),
            ("PROSPERITY_KEEP", 13), ("AESTHETICS_REACH", 14), ("PROSPERITY_REACH", 15), ("AESTHETICS_INCREASE", 16),
            ("PROSPERITY_INCREASE", 17), ("TRADE_IN_SALE", 18), ("CHARACTER_CHECK", 19), ("RAILWAY_CHECK", 20),
        )),
    ),
}

# revision -> logical table -> (root table, {table name: TABLES variant}, {enum name: ENUMS variant})
LAYOUTS = {
    "f05471a": {
        "sandbox_perm": (
            "clz_Torappu_SandboxPermTable",
            {
                "clz_Torappu_SandboxPermBasicData_HomeEntryDisplayData": 0,
                "clz_Torappu_SandboxPermEnrollPointData": 0,
                "dict__string__clz_Torappu_SandboxPermEnrollPointData": 0, "clz_Torappu_SandboxPermBasicData": 0,
                "dict__string__clz_Torappu_SandboxPermBasicData": 0, "clz_Torappu_SandboxV2NodeData": 0,
                "dict__string__clz_Torappu_SandboxV2NodeData": 0, "clz_UnityEngine_Vector2": 0, "list_int": 0,
                "clz_Torappu_SandboxV2MapZoneData": 0, "dict__string__clz_Torappu_SandboxV2MapZoneData": 0,
                "clz_Torappu_SandboxV2MapConfig": 0, "clz_Torappu_SandboxV2MapData": 0,
                "dict__string__clz_Torappu_SandboxV2MapData": 0, "clz_Torappu_SandboxV2ItemTrapData": 0,
                "dict__string__clz_Torappu_SandboxV2ItemTrapData": 0, "clz_Torappu_SandboxV2ItemTrapTagData": 0,
                "dict__string__clz_Torappu_SandboxV2ItemTrapTagData": 0, "clz_Torappu_SandboxBuildingItemData": 0,
                "dict__string__clz_Torappu_SandboxBuildingItemData": 0, "dict__string__int": 0,
                "clz_Torappu_SandboxV2CraftItemData": 0, "dict__string__clz_Torappu_SandboxV2CraftItemData": 0,
                "clz_Torappu_SandboxV2LivestockData": 0, "dict__string__clz_Torappu_SandboxV2LivestockData": 0,
                "clz_Torappu_SandboxV2CraftGroupData": 0, "dict__string__clz_Torappu_SandboxV2CraftGroupData": 0,
                "clz_Torappu_SandboxV2AlchemyMaterialData": 0, "clz_Torappu_SandboxV2AlchemyRecipeData": 0,
                "dict__string__clz_Torappu_SandboxV2AlchemyRecipeData": 0, "clz_Torappu_SandboxV2DrinkMatData": 0,
                "dict__string__clz_Torappu_SandboxV2DrinkMatData": 0, "clz_Torappu_SandboxFoodMatData": 0,
                "dict__string__clz_Torappu_SandboxFoodMatData": 0, "clz_Torappu_SandboxFoodRecipeData": 0,
                "clz_Torappu_SandboxFoodVariantData": 0, "clz_Torappu_SandboxFoodData": 0,
                "dict__string__clz_Torappu_SandboxFoodData": 0, "clz_Torappu_SandboxV2NodeTypeData": 0,
                "dict__string__clz_Torappu_SandboxV2NodeTypeData": 0, "clz_Torappu_SandboxV2NodeUpgradeData": 0,
                "dict__string__clz_Torappu_SandboxV2NodeUpgradeData": 0, "clz_Torappu_SandboxV2WeatherData": 0,
                "dict__string__clz_Torappu_SandboxV2WeatherData": 0, "clz_Torappu_SandboxV2StageData": 0,
                "dict__string__clz_Torappu_SandboxV2StageData": 0, "clz_Torappu_SandboxV2ZoneData": 0,
                "dict__string__clz_Torappu_SandboxV2ZoneData": 0, "clz_Torappu_SandboxV2NodeBuffData": 0,
                "dict__string__clz_Torappu_SandboxV2NodeBuffData": 0, "clz_Torappu_SandboxV2RewardItemConfigData": 0,
                "clz_Torappu_SandboxV2RewardData": 0, "dict__string__clz_Torappu_SandboxV2RewardData": 0,
                "clz_Torappu_SandboxV2RewardCommonConfig": 0,
                "dict__string__clz_Torappu_SandboxV2RewardCommonConfig": 0,
                "clz_Torappu_SandboxV2RewardConfigGroupData": 0, "clz_Torappu_SandboxV2FloatIconData": 0,
                "dict__string__clz_Torappu_SandboxV2FloatIconData": 0, "clz_Torappu_SandboxV2EnemyRushTypeData": 0,
                "dict__string__clz_Torappu_SandboxV2EnemyRushTypeData": 0,
                "clz_Torappu_SandboxV2BattleRushEnemyConfig": 0, "clz_Torappu_SandboxV2BattleRushEnemyGroupConfig": 0,
                "dict__enum__Torappu_SandboxV2EnemyRushType__list_clz_Torappu_SandboxV2BattleRushEnemyGroupConfig": 0,
                "clz_Torappu_SandboxV2BattleRushEnemyData_RushEnemyDBRef": 0,
                "clz_Torappu_SandboxV2BattleRushEnemyData": 0, "clz_Torappu_SandboxV2GameConst": 0,
                "clz_Torappu_ItemBundle": 0, "dict__string__string": 0, "clz_Torappu_SandboxV2DiffModeData": 0,
                "clz_Torappu_SandboxV2BasicConst": 0, "clz_Torappu_SandboxV2RiftConst": 0,
                "clz_Torappu_SandboxV2DevelopmentConst": 0, "clz_Torappu_TipData": 0,
                "clz_Torappu_RuneData_Selector": 0, "clz_Torappu_Blackboard_DataPair": 0, "clz_Torappu_RuneData": 0,
                "clz_Torappu_RuneTable_PackedRuneData": 0, "dict__string__clz_Torappu_RuneTable_PackedRuneData": 0,
                "clz_Torappu_LegacyInLevelRuneData": 0, "dict__string__list_clz_Torappu_LegacyInLevelRuneData": 0,
                "clz_Torappu_SandboxV2QuestData": 0, "dict__string__clz_Torappu_SandboxV2QuestData": 0,
                "dict__enum__Torappu_BattleDialogType__string": 0, "clz_Torappu_SandboxV2NpcData": 0,
                "dict__string__clz_Torappu_SandboxV2NpcData": 0, "clz_Torappu_SandboxV2DialogData": 0,
                "dict__string__clz_Torappu_SandboxV2DialogData": 0, "clz_Torappu_SandboxV2QuestLineData": 0,
                "dict__string__clz_Torappu_SandboxV2QuestLineData": 0, "clz_Torappu_SandboxV2GuideQuestData": 0,
                "dict__string__clz_Torappu_SandboxV2GuideQuestData": 0, "clz_Torappu_SandboxDevelopmentData": 0,
                "dict__string__clz_Torappu_SandboxDevelopmentData": 0, "clz_Torappu_SandboxV2EventData": 0,
                "dict__string__clz_Torappu_SandboxV2EventData": 0, "clz_Torappu_SandboxV2EventSceneData": 0,
                "dict__string__clz_Torappu_SandboxV2EventSceneData": 0, "clz_Torappu_SandboxV2EventChoiceData": 0,
                "dict__string__clz_Torappu_SandboxV2EventChoiceData": 0, "clz_Torappu_SandboxV2ExpeditionData": 0,
                "dict__string__clz_Torappu_SandboxV2ExpeditionData": 0, "clz_Torappu_SandboxV2EventEffectData": 0,
                "dict__string__clz_Torappu_SandboxV2EventEffectData": 0, "clz_Torappu_SandboxShopGoodData": 0,
                "dict__string__clz_Torappu_SandboxShopGoodData": 0, "dict__string__list_string": 0,
                "clz_Torappu_SandboxV2ShopDialogData": 0, "clz_Torappu_SandboxV2LogisticsData": 0,
                "clz_Torappu_SandboxV2LogisticsCharData": 0,
                "dict__int__list_clz_Torappu_SandboxV2LogisticsCharData": 0,
                "dict__int__list_dict__int__list_clz_Torappu_SandboxV2LogisticsCharData": 0,
                "clz_Torappu_SandboxV2MonthRushData": 0, "clz_Torappu_SandboxV2RiftParamData": 0,
                "dict__string__clz_Torappu_SandboxV2RiftParamData": 0, "clz_Torappu_SandboxV2RiftSubTargetData": 0,
                "dict__string__clz_Torappu_SandboxV2RiftSubTargetData": 0,
                "clz_Torappu_SandboxV2RiftMainTargetData": 0,
                "dict__string__clz_Torappu_SandboxV2RiftMainTargetData": 0,
                "clz_Torappu_SandboxV2RiftGlobalEffectData": 0,
                "dict__string__clz_Torappu_SandboxV2RiftGlobalEffectData": 0, "clz_Torappu_SandboxV2FixedRiftData": 0,
                "dict__string__clz_Torappu_SandboxV2FixedRiftData": 0, "clz_Torappu_SandboxV2RiftTeamBuffData": 0,
                "dict__string__list_clz_Torappu_SandboxV2RiftTeamBuffData": 0,
                "clz_Torappu_SandboxV2RiftDifficultyData": 0,
                "dict__string__clz_Torappu_SandboxV2RiftDifficultyData": 0,
                "dict__string__list_dict__string__string": 0, "clz_Torappu_SandboxArchiveQuestAvgData": 0,
                "clz_Torappu_SandboxArchiveQuestCgData": 0, "clz_Torappu_SandboxArchiveQuestZoneData": 0,
                "clz_Torappu_SandboxArchiveQuestData": 0, "dict__string__clz_Torappu_SandboxArchiveQuestData": 0,
                "clz_Torappu_SandboxArchiveAchievementData": 0,
                "dict__string__clz_Torappu_SandboxArchiveAchievementData": 0,
                "clz_Torappu_SandboxArchiveAchievementTypeData": 0,
                "dict__string__clz_Torappu_SandboxArchiveAchievementTypeData": 0,
                "clz_Torappu_SandboxArchiveQuestTypeData": 0,
                "dict__string__clz_Torappu_SandboxArchiveQuestTypeData": 0,
                "clz_Torappu_SandboxArchiveMusicUnlockData": 0,
                "dict__string__clz_Torappu_SandboxArchiveMusicUnlockData": 0,
                "clz_Torappu_SandboxV2BaseUpdateCondition": 0,
                "clz_Torappu_SandboxV2BaseUpdateFunctionPreviewDetailData": 0,
                "clz_Torappu_SandboxV2BaseFunctionPreviewData": 0, "clz_Torappu_SandboxV2BaseUpdateData": 0,
                "clz_Torappu_SandboxDevelopmentLineSegmentData": 0, "clz_Torappu_SandboxV2BuildingNodeScoreData": 0,
                "dict__string__clz_Torappu_SandboxV2BuildingNodeScoreData": 0, "clz_Torappu_SandboxV2SeasonData": 0,
                "dict__string__clz_Torappu_SandboxV2SeasonData": 0, "clz_Torappu_SandboxV2ConfirmIconData": 0,
                "clz_Torappu_SandboxV2TutorialRepoCharData": 0,
                "dict__int__clz_Torappu_SandboxV2TutorialRepoCharData": 0,
                "clz_Torappu_SandboxV2TutorialBasicConst": 0, "clz_Torappu_SandboxV2TutorialData": 0,
                "clz_Torappu_SandboxV2RacerBasicInfo": 0, "dict__string__clz_Torappu_SandboxV2RacerBasicInfo": 0,
                "clz_Torappu_SandboxV2RacerTalentInfo": 0, "dict__string__clz_Torappu_SandboxV2RacerTalentInfo": 0,
                "clz_Torappu_SandboxV2RacerNameInfo": 0, "dict__string__clz_Torappu_SandboxV2RacerNameInfo": 0,
                "clz_Torappu_SandboxV2RacerMedalInfo": 0, "dict__string__clz_Torappu_SandboxV2RacerMedalInfo": 0,
                "clz_Torappu_SandboxV2RacingItemInfo": 0, "dict__string__clz_Torappu_SandboxV2RacingItemInfo": 0,
                "clz_Torappu_SandboxV2RacingConstData": 0, "clz_Torappu_SandboxV2RacingData": 0,
                "clz_Torappu_SandboxV2ChallengeConst": 0, "clz_Torappu_SandboxV2ChallengeModeUnlockData": 0,
                "dict__string__clz_Torappu_SandboxV2ChallengeModeUnlockData": 0,
                "clz_Torappu_SandboxV2ChallengeModeRewardData": 0,
                "dict__string__clz_Torappu_SandboxV2ChallengeModeRewardData": 0,
                "clz_Torappu_SandboxV2ChallengeModeDifficultyData": 0, "clz_Torappu_SandboxV2ChallengeModeData": 0,
                "clz_Torappu_SandboxV2Data": 0, "dict__string__clz_Torappu_SandboxV2Data": 0,
                "clz_Torappu_SandboxV3ModeData": 0, "dict__string__clz_Torappu_SandboxV3ModeData": 0,
                "clz_Torappu_SandboxV3MapGridPos": 0, "clz_Torappu_SandboxV3MapTileData": 0,
                "dict__string__clz_Torappu_SandboxV3MapTileData": 0, "clz_Torappu_SandboxV3MapNodeData": 0,
                "dict__string__clz_Torappu_SandboxV3MapNodeData": 0, "clz_Torappu_SandboxV3ZoneData": 0,
                "dict__string__clz_Torappu_SandboxV3ZoneData": 0, "clz_Torappu_SandboxV3MapConfig": 0,
                "clz_Torappu_SandboxV3MapData": 0, "clz_Torappu_SandboxV3NodeTypeData": 0,
                "dict__string__clz_Torappu_SandboxV3NodeTypeData": 0, "clz_Torappu_SandboxV3PowerMilestoneData": 0,
                "dict__string__clz_Torappu_SandboxV3PowerMilestoneData": 0,
                "clz_Torappu_SandboxV3StageInitialItemData": 0, "clz_Torappu_SandboxV3StageData": 0,
                "dict__string__clz_Torappu_SandboxV3StageData": 0, "clz_Torappu_SandboxV3StoryStageData": 0,
                "dict__string__clz_Torappu_SandboxV3StoryStageData": 0, "clz_Torappu_SandboxV3ExploreStageData": 0,
                "dict__string__clz_Torappu_SandboxV3ExploreStageData": 0,
                "clz_Torappu_SandboxV3ExploreStageDifficultyData": 0,
                "dict__string__clz_Torappu_SandboxV3ExploreStageDifficultyData": 0,
                "clz_Torappu_SandboxV3SubStageData": 0, "dict__string__clz_Torappu_SandboxV3SubStageData": 0,
                "dict__string__float": 0, "clz_Torappu_SandboxV3StageDropData": 0,
                "dict__string__clz_Torappu_SandboxV3StageDropData": 0, "clz_Torappu_SandboxV3ItemTypeData": 0,
                "dict__string__clz_Torappu_SandboxV3ItemTypeData": 0, "clz_Torappu_SandboxV3BagItemTypeData": 0,
                "dict__string__clz_Torappu_SandboxV3BagItemTypeData": 0, "clz_Torappu_SandboxV3ToolkitContentData": 0,
                "dict__string__clz_Torappu_SandboxV3ToolkitContentData": 0,
                "clz_Torappu_SandboxV3ItemRandomPoolData_Item": 0, "clz_Torappu_SandboxV3ItemRandomPoolData": 0,
                "dict__string__clz_Torappu_SandboxV3ItemRandomPoolData": 0, "clz_Torappu_SandboxV3RandomItemData": 0,
                "dict__string__clz_Torappu_SandboxV3RandomItemData": 0, "clz_Torappu_SandboxV3ItemExtraData": 0,
                "dict__string__clz_Torappu_SandboxV3ItemExtraData": 0, "clz_Torappu_SandboxV3DefendScoreData": 0,
                "clz_Torappu_SandboxV3ZoneDefendRewardData": 0, "clz_Torappu_SandboxV3ZoneDefendData": 0,
                "dict__string__clz_Torappu_SandboxV3ZoneDefendData": 0,
                "clz_Torappu_SandboxV3BasementUpdateCondition": 0,
                "clz_Torappu_SandboxV3BasementFunctionPreviewData": 0, "clz_Torappu_SandboxV3BasementUpdateData": 0,
                "clz_Torappu_SandboxV3BasementUpdateFunctionPreviewDetailData": 0,
                "dict__string__clz_Torappu_SandboxV3BasementUpdateFunctionPreviewDetailData": 0,
                "clz_Torappu_SandboxV3WonderData": 0, "dict__string__clz_Torappu_SandboxV3WonderData": 0,
                "clz_Torappu_SandboxV3BuildScoreGroupData": 0,
                "dict__string__clz_Torappu_SandboxV3BuildScoreGroupData": 0, "clz_Torappu_SandboxV3QuestData": 0,
                "dict__string__clz_Torappu_SandboxV3QuestData": 0, "clz_Torappu_SandboxV3NpcData": 0,
                "dict__string__clz_Torappu_SandboxV3NpcData": 0, "clz_Torappu_SandboxV3EnemyNpcData": 0,
                "dict__string__clz_Torappu_SandboxV3EnemyNpcData": 0, "clz_Torappu_SandboxV3DialogData": 0,
                "dict__string__clz_Torappu_SandboxV3DialogData": 0, "clz_Torappu_SandboxV3QuestLineData": 0,
                "dict__string__clz_Torappu_SandboxV3QuestLineData": 0, "clz_Torappu_SandboxV3GuideQuestData": 0,
                "dict__string__clz_Torappu_SandboxV3GuideQuestData": 0, "clz_Torappu_SandboxV3CookbookData": 0,
                "dict__string__clz_Torappu_SandboxV3CookbookData": 0, "clz_Torappu_SandboxV3CookSpiceData": 0,
                "dict__string__clz_Torappu_SandboxV3CookSpiceData": 0,
                "clz_Torappu_SandboxV3BaseShopGoodExtraData": 0,
                "dict__string__clz_Torappu_SandboxV3BaseShopGoodExtraData": 0,
                "clz_Torappu_SandboxPermShopGoodData": 0, "dict__string__clz_Torappu_SandboxPermShopGoodData": 0,
                "clz_Torappu_SandboxPermShopSellData": 0, "dict__string__clz_Torappu_SandboxPermShopSellData": 0,
                "clz_Torappu_SandboxV3StageShopData": 0, "dict__string__list_clz_Torappu_SandboxV3StageShopData": 0,
                "clz_Torappu_SandboxShopSlotData": 0, "clz_Torappu_SandboxV3ShopDetailData": 0,
                "dict__string__clz_Torappu_SandboxV3ShopDetailData": 0,
                "clz_Torappu_SandboxV3ShopGoodPoolItemData": 0, "clz_Torappu_SandboxV3ShopGoodPoolData": 0,
                "dict__string__clz_Torappu_SandboxV3ShopGoodPoolData": 0, "clz_Torappu_SandboxShopCoinTypeData": 0,
                "dict__string__clz_Torappu_SandboxShopCoinTypeData": 0, "clz_Torappu_SandboxV3EventSceneData": 0,
                "dict__string__clz_Torappu_SandboxV3EventSceneData": 0, "clz_Torappu_SandboxV3EventChoiceData": 0,
                "dict__string__clz_Torappu_SandboxV3EventChoiceData": 0,
                "clz_Torappu_SandboxV3EventExpeditionData": 0,
                "dict__string__clz_Torappu_SandboxV3EventExpeditionData": 0, "clz_Torappu_SandboxV3TrapData": 0,
                "dict__string__clz_Torappu_SandboxV3TrapData": 0, "clz_Torappu_SandboxV3TrapTypeData": 0,
                "dict__string__clz_Torappu_SandboxV3TrapTypeData": 0, "clz_Torappu_SandboxV3BaseTrapData": 0,
                "dict__string__clz_Torappu_SandboxV3BaseTrapData": 0, "clz_Torappu_GridPosition": 0,
                "clz_Torappu_RangeData": 0, "clz_Torappu_SandboxV3ElectricTransferData": 0,
                "dict__string__clz_Torappu_SandboxV3ElectricTransferData": 0,
                "clz_Torappu_SandboxV3BaseTrapTypeData": 0, "dict__string__clz_Torappu_SandboxV3BaseTrapTypeData": 0,
                "clz_Torappu_SandboxV3BuildRuleData": 0, "clz_Torappu_SandboxV3BuildScoreData": 0,
                "dict__string__clz_Torappu_SandboxV3BuildScoreData": 0, "clz_Torappu_SandboxV3CoinCostData": 0,
                "clz_Torappu_SandboxV3BaseTrapUpgradeData": 0,
                "dict__string__clz_Torappu_SandboxV3BaseTrapUpgradeData": 0,
                "clz_Torappu_SandboxV3BuildAnimalData": 0, "dict__string__clz_Torappu_SandboxV3BuildAnimalData": 0,
                "clz_Torappu_SandboxV3BaseTrapDeployData": 0,
                "dict__string__list_clz_Torappu_SandboxV3BaseTrapDeployData": 0,
                "clz_Torappu_SandboxV3ProcessRecipeData": 0,
                "dict__string__clz_Torappu_SandboxV3ProcessRecipeData": 0, "clz_Torappu_SandboxV3BuildRecipeData": 0,
                "dict__string__clz_Torappu_SandboxV3BuildRecipeData": 0, "clz_Torappu_SandboxV3EnemyRewardItem": 0,
                "dict__int__list_clz_Torappu_SandboxV3EnemyRewardItem": 0, "clz_Torappu_SandboxV3EnemyRewardData": 0,
                "dict__string__clz_Torappu_SandboxV3EnemyRewardData": 0,
                "clz_Torappu_SandboxV3EnemyLevelRewardData": 0,
                "dict__string__clz_Torappu_SandboxV3EnemyLevelRewardData": 0,
                "dict__string__list_dict__string__int": 0, "clz_Torappu_SandboxV3ProsParam": 0, "dict__int__float": 0,
                "clz_Torappu_SandboxV3StatParamData": 0, "dict__string__clz_Torappu_SandboxV3StatParamData": 0,
                "clz_Torappu_SandboxV3WeatherData": 0, "dict__string__clz_Torappu_SandboxV3WeatherData": 0,
                "clz_Torappu_SandboxV3RelicPart": 0, "clz_Torappu_SandboxV3RelicData": 0,
                "dict__string__clz_Torappu_SandboxV3RelicData": 0, "clz_Torappu_SandboxV3BandLevelData": 0,
                "clz_Torappu_SandboxV3BandData": 0, "dict__string__clz_Torappu_SandboxV3BandData": 0,
                "clz_Torappu_SandboxV3TaskSlotData": 0, "dict__string__clz_Torappu_SandboxV3TaskSlotData": 0,
                "clz_Torappu_SandboxV3TaskPoolWeightItem": 0, "clz_Torappu_SandboxV3TaskPoolData": 0,
                "dict__string__clz_Torappu_SandboxV3TaskPoolData": 0, "list_string": 0,
                "clz_Torappu_SandboxV3TaskData": 0, "dict__string__clz_Torappu_SandboxV3TaskData": 0,
                "clz_Torappu_SandboxV3AvgPostTaskData": 0, "dict__string__clz_Torappu_SandboxV3AvgPostTaskData": 0,
                "clz_Torappu_SandboxV3LivestockData": 0, "dict__string__clz_Torappu_SandboxV3LivestockData": 0,
                "clz_Torappu_SandboxV3GameConst": 0, "clz_Torappu_SandboxV3SubStageRoomConstraint": 0,
                "dict__string__clz_Torappu_SandboxV3SubStageRoomConstraint": 0,
                "clz_Torappu_SandboxV3RandomMapPool": 0, "dict__string__clz_Torappu_SandboxV3RandomMapPool": 0,
                "clz_Torappu_SandboxV3Data": 0, "dict__string__clz_Torappu_SandboxV3Data": 0,
                "clz_Torappu_SandboxPermDetailData": 0, "clz_Torappu_SandboxPermItemData": 0,
                "dict__string__clz_Torappu_SandboxPermItemData": 0, "clz_Torappu_SandboxPermTable": 0,
            },
            {
                "enum__Torappu_SandboxPermTemplateType": 0, "enum__Torappu_SandboxV2TrapItemType": 0,
                "enum__Torappu_SandboxV2ItemTrapTag": 0, "enum__Torappu_SandboxV2CraftItemType": 0,
                "enum__Torappu_SandboxPermItemType": 0, "enum__Torappu_SandboxFoodMatType": 0,
                "enum__Torappu_SandboxFoodAttribute": 0, "enum__Torappu_SandboxFoodVariantType": 0,
                "enum__Torappu_SandboxV2NodeType": 0, "enum__Torappu_SandboxV2WeatherType": 0,
                "enum__Torappu_SandboxV2EnemyRushType": 0, "enum__Torappu_SandboxV2SeasonType": 0,
                "enum__Torappu_ItemType": 0, "enum__Torappu_TipData_Category": 0,
                "enum__Torappu_ProfessionCategory": 0, "enum__Torappu_BuildableType": 0,
                "enum__Torappu_PlayerSideMask": 0, "enum__Torappu_MapLayerMask": 0,
                "enum__Torappu_Battle_SideType": 0, "enum__Torappu_TileData_HeightTypeMask": 0,
                "enum__Torappu_LevelData_Difficulty": 0, "enum__Torappu_SandboxV2QuestRouteType": 0,
                "enum__Torappu_SandboxV2QuestLineType": 0, "enum__Torappu_SandboxV2NpcType": 0,
                "enum__Torappu_BattleDialogType": 0, "enum__Torappu_SharedConsts_Direction": 0,
                "enum__Torappu_SandboxV2QuestLineBadgeType": 0, "enum__Torappu_SandboxV2QuestLineScopeType": 0,
                "enum__Torappu_SandboxDevelopmentType": 0, "enum__Torappu_SandboxV2EventType": 0,
                "enum__Torappu_SandboxV2EventChoiceType": 0, "enum__Torappu_ProfessionID": 0,
                "enum__Torappu_SandboxShopCoinType": 0, "enum__Torappu_SandboxV2RiftMainTargetType": 0,
                "enum__Torappu_SandboxArchiveQuestType": 0, "enum__Torappu_SandboxV2BaseUnlockFuncType": 0,
                "enum__Torappu_SandboxV2BaseUnlockFuncDisplayType": 0, "enum__Torappu_SandboxDevelopmentLineStyle": 0,
                "enum__Torappu_SandboxV2ConfirmIconType": 0, "enum__Torappu_EvolvePhase": 0,
                "enum__Torappu_SandboxV2RacerTalentType": 0, "enum__Torappu_SandboxV2RacerNameType": 0,
                "enum__Torappu_SandboxV3MapTileType": 0, "enum__Torappu_SandboxV3NodeType": 0,
                "enum__Torappu_SandboxV3MilestoneStage": 0, "enum__Torappu_SandboxV3BagItemType": 0,
                "enum__Torappu_SandboxV3BasementUnlockFuncType": 0,
                "enum__Torappu_SandboxV3BasementUnlockFuncDisplayType": 0, "enum__Torappu_ScoreGroupType": 0,
                "enum__Torappu_SandboxV3NpcType": 0, "enum__Torappu_SandboxV3QuestLineBadgeType": 0,
                "enum__Torappu_SandboxV3ShopType": 0, "enum__Torappu_SandboxV3TrapType": 0,
                "enum__Torappu_SandboxV3BaseTrapType": 0, "enum__Torappu_SandboxV3BaseBuildType": 0,
                "enum__Torappu_SandboxV3ElectricTransferType": 0, "enum__Torappu_SandboxV3BuildScoreType": 0,
                "enum__Torappu_SandboxV3EnemyRewardType": 0, "enum__Torappu_SandboxV3TaskDifficultyType": 0,
                "enum__Torappu_SandboxV3TaskType": 0,
            },
        ),
    },
}
