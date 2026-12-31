"""Client table layouts of the vendored roguelike_topic and audio table schema revisions. Generated; never edit.

Derived from FBS/roguelike_topic_table.fbs, FBS/audio_data.fbs of
OpenArknightsFBS (https://github.com/MooncellWiki/OpenArknightsFBS), at these commits:
  f05471a  f05471ac6d2f2d5a9e249dc7b6cf8cde30880bb0
That repository carries no licence file (its README has no licence section); the layouts are vendored
with attribution, and the licence question is recorded, not resolved.
Regenerate: PYTHONPATH=src python -B -m openbachelors.tool.gen_table_schemas
  --fbs <OpenArknightsFBS checkout> --roguelike
"""

REVISIONS = ("f05471a",)
SOURCE = {
    "repository": "https://github.com/MooncellWiki/OpenArknightsFBS",
    "paths": {
        "roguelike_topic": "FBS/roguelike_topic_table.fbs",
        "audio": "FBS/audio_data.fbs",
    },
    "commits": {
        "f05471a": "f05471ac6d2f2d5a9e249dc7b6cf8cde30880bb0",
    },
}

# table name -> distinct ordered ((field, type), ...) layouts;
# a type is a scalar, string, table or enum name, or [type]
TABLES = {
    "clz_Torappu_RoguelikeTopicBasicData_HomeEntryDisplayData": (
        (
            ("topicId", "string"), ("displayId", "string"), ("startTs", "long"), ("endTs", "long"),
        ),
    ),
    "clz_Torappu_RoguelikeTopicConfig": (
        (
            ("loadCharCardPlugin", "bool"), ("webBusType", "string"),
            ("monthChatTrigType", "enum__Torappu_RoguelikeMonthChatTrigType"), ("loadRewardHpDecoPlugin", "bool"),
            ("loadRewardExtraInfoPlugin", "bool"),
        ),
    ),
    "clz_Torappu_RoguelikeTopicBasicData": (
        (
            ("id", "string"), ("name", "string"), ("startTime", "long"), ("disappearTimeOnMainScreen", "long"),
            ("sort", "int"), ("showMedalId", "string"), ("medalGroupId", "string"), ("fullStoredTime", "long"),
            ("lineText", "string"),
            ("homeEntryDisplayData", "[clz_Torappu_RoguelikeTopicBasicData_HomeEntryDisplayData]"),
            ("moduleTypes", "[enum__Torappu_RoguelikeModuleType]"), ("config", "clz_Torappu_RoguelikeTopicConfig"),
        ),
    ),
    "dict__string__clz_Torappu_RoguelikeTopicBasicData": (
        (
            ("key", "string"), ("value", "clz_Torappu_RoguelikeTopicBasicData"),
        ),
    ),
    "clz_Torappu_RoguelikeTopicConst_PredefinedChar": (
        (
            ("charId", "string"), ("canBeFree", "bool"), ("uniEquipId", "string"),
            ("recruitType", "enum__Torappu_RoguelikeCharState"),
        ),
    ),
    "dict__string__clz_Torappu_RoguelikeTopicConst_PredefinedChar": (
        (
            ("key", "string"), ("value", "clz_Torappu_RoguelikeTopicConst_PredefinedChar"),
        ),
    ),
    "clz_Torappu_RoguelikeTopicConst": (
        (
            ("milestoneTokenRatio", "int"), ("outerBuffTokenRatio", "float"), ("relicTokenRatio", "int"),
            ("rogueSystemUnlockStage", "string"), ("ordiModeReOpenCoolDown", "int"),
            ("monthModeReOpenCoolDown", "int"), ("monthlyTaskUncompletedTime", "int"),
            ("monthlyTaskManualRefreshLimit", "int"), ("monthlyTeamUncompletedTime", "int"),
            ("bpPurchaseSystemUnlockTime", "long"),
            ("predefinedChars", "[dict__string__clz_Torappu_RoguelikeTopicConst_PredefinedChar]"),
        ),
    ),
    "clz_Torappu_RoguelikeTopicUpdate": (
        (
            ("updateId", "string"), ("topicUpdateTime", "long"), ("topicEndTime", "long"),
        ),
    ),
    "clz_Torappu_RoguelikeTopicEnroll": (
        (
            ("enrollId", "string"), ("enrollTime", "long"), ("enrollType", "enum__Torappu_RoguelikeEnrollType"),
            ("enrollNoticeEndTime", "long"),
        ),
    ),
    "dict__string__clz_Torappu_RoguelikeTopicEnroll": (
        (
            ("key", "string"), ("value", "clz_Torappu_RoguelikeTopicEnroll"),
        ),
    ),
    "clz_Torappu_RoguelikeTopicBP": (
        (
            ("id", "string"), ("level", "int"), ("tokenNum", "int"), ("nextTokenNum", "int"), ("itemID", "string"),
            ("itemType", "enum__Torappu_ItemType"), ("itemCount", "int"), ("isGoodPrize", "bool"),
            ("isGrandPrize", "bool"), ("isReturnDisplay", "bool"), ("returnSortId", "int"),
        ),
    ),
    "clz_Torappu_RoguelikeTopicMilestoneUpdateData": (
        (
            ("updateTime", "long"), ("endTime", "long"), ("maxBpLevel", "int"), ("maxBpCount", "int"),
            ("maxDisplayBpCount", "int"),
        ),
    ),
    "clz_Torappu_ItemBundle": (
        (
            ("id", "string"), ("count", "int"), ("type", "enum__Torappu_ItemType"),
        ),
    ),
    "clz_Torappu_RoguelikeTopicBPGrandPrize": (
        (
            ("grandPrizeDisplayId", "string"), ("sortId", "int"), ("displayUnlockYear", "int"),
            ("displayUnlockMonth", "int"), ("acquireTitle", "string"), ("purchaseTitle", "string"),
            ("displayName", "string"), ("displayDiscription", "string"), ("bpLevelId", "string"),
            ("itemBundle", "clz_Torappu_ItemBundle"), ("detailAnnounceTime", "string"),
            ("picIdAftrerUnlock", "string"),
        ),
    ),
    "clz_Torappu_RoguelikeTopicMonthMission": (
        (
            ("id", "string"), ("taskName", "string"), ("taskClass", "enum__Torappu_RoguelikeGameMonthTaskClass"),
            ("innerClassWeight", "int"), ("template", "string"), ("paramList", "[string]"), ("desc", "string"),
            ("tokenRewardNum", "int"),
        ),
    ),
    "clz_Torappu_RoguelikeTopicMonthSquadTeamChar": (
        (
            ("teamCharId", "string"), ("teamTmplId", "string"),
        ),
    ),
    "clz_Torappu_RoguelikeTopicMonthSquad": (
        (
            ("id", "string"), ("teamName", "string"), ("teamSubName", "string"), ("teamFlavorDesc", "string"),
            ("teamDes", "string"), ("teamColor", "string"), ("teamMonth", "string"), ("teamYear", "string"),
            ("teamIndex", "string"), ("teamChars", "[clz_Torappu_RoguelikeTopicMonthSquadTeamChar]"),
            ("zoneId", "string"), ("chatId", "string"), ("tokenRewardNum", "int"),
            ("items", "[clz_Torappu_ItemBundle]"), ("startTime", "long"), ("endTime", "long"), ("taskDes", "string"),
        ),
    ),
    "dict__string__clz_Torappu_RoguelikeTopicMonthSquad": (
        (
            ("key", "string"), ("value", "clz_Torappu_RoguelikeTopicMonthSquad"),
        ),
    ),
    "clz_Torappu_RoguelikeTopicChallengeTask": (
        (
            ("taskId", "string"), ("taskDes", "string"), ("completionClass", "string"),
            ("completionParams", "[string]"),
        ),
    ),
    "dict__string__clz_Torappu_RoguelikeTopicChallengeTask": (
        (
            ("key", "string"), ("value", "clz_Torappu_RoguelikeTopicChallengeTask"),
        ),
    ),
    "clz_Torappu_RoguelikeTopicChallenge": (
        (
            ("challengeId", "string"), ("sortId", "int"), ("challengeName", "string"), ("challengeGroup", "int"),
            ("challengeGroupSortId", "int"), ("challengeGroupName", "string"), ("challengeUnlockDesc", "string"),
            ("challengeUnlockToastDesc", "string"), ("challengeDes", "string"), ("challengeConditionDes", "[string]"),
            ("challengeTasks", "[dict__string__clz_Torappu_RoguelikeTopicChallengeTask]"),
            ("defaultTaskId", "string"), ("rewards", "[clz_Torappu_ItemBundle]"), ("challengeStoryId", "string"),
        ),
    ),
    "dict__string__clz_Torappu_RoguelikeTopicChallenge": (
        (
            ("key", "string"), ("value", "clz_Torappu_RoguelikeTopicChallenge"),
        ),
    ),
    "clz_Torappu_RoguelikeTopicDifficulty_RuleDescReplacement": (
        (
            ("enrollId", "string"), ("ruleDesc", "string"),
        ),
    ),
    "clz_Torappu_RoguelikeTopicDifficulty": (
        (
            ("modeDifficulty", "enum__Torappu_RoguelikeTopicMode"), ("grade", "int"), ("name", "string"),
            ("nameImage", "string"), ("subName", "string"), ("enrollId", "string"), ("haveInitialRelicIcon", "bool"),
            ("scoreFactor", "float"), ("canUnlockItem", "bool"), ("doMonthTask", "bool"), ("ruleDesc", "string"),
            ("ruleDescReplacements", "[clz_Torappu_RoguelikeTopicDifficulty_RuleDescReplacement]"),
            ("failTitle", "string"), ("failImageId", "string"), ("failForceDesc", "string"), ("sortId", "int"),
            ("equivalentGrade", "int"), ("color", "string"), ("bpValue", "int"), ("bossValue", "int"),
            ("addDesc", "string"), ("warningType", "enum__Torappu_RoguelikeTopicDifficultyWarningType"),
            ("unlockText", "string"), ("displayIconId", "string"), ("hideEndingStory", "bool"),
            ("haveLegacy", "bool"),
        ),
    ),
    "clz_Torappu_RoguelikeTopicBankReward": (
        (
            ("rewardId", "string"), ("unlockGoldCnt", "int"),
            ("rewardType", "enum__Torappu_RoguelikeTopicBankRewardType"), ("desc", "string"),
        ),
    ),
    "clz_Torappu_ActArchiveRelicItemData": (
        (
            ("relicId", "string"), ("relicSortId", "int"), ("relicGroupId", "int"), ("orderId", "string"),
            ("isSpRelic", "bool"), ("enrollId", "string"),
        ),
    ),
    "dict__string__clz_Torappu_ActArchiveRelicItemData": (
        (
            ("key", "string"), ("value", "clz_Torappu_ActArchiveRelicItemData"),
        ),
    ),
    "clz_Torappu_ActArchiveRelicData": (
        (
            ("relic", "[dict__string__clz_Torappu_ActArchiveRelicItemData]"),
        ),
    ),
    "clz_Torappu_ActArchiveCapsuleItemData": (
        (
            ("capsuleId", "string"), ("capsuleSortId", "int"), ("englishName", "string"), ("enrollId", "string"),
        ),
    ),
    "dict__string__clz_Torappu_ActArchiveCapsuleItemData": (
        (
            ("key", "string"), ("value", "clz_Torappu_ActArchiveCapsuleItemData"),
        ),
    ),
    "clz_Torappu_ActArchiveCapsuleData": (
        (
            ("capsule", "[dict__string__clz_Torappu_ActArchiveCapsuleItemData]"),
        ),
    ),
    "clz_Torappu_ActArchiveTrapItemData": (
        (
            ("trapId", "string"), ("trapSortId", "int"), ("orderId", "string"), ("enrollId", "string"),
        ),
    ),
    "dict__string__clz_Torappu_ActArchiveTrapItemData": (
        (
            ("key", "string"), ("value", "clz_Torappu_ActArchiveTrapItemData"),
        ),
    ),
    "clz_Torappu_ActArchiveTrapData": (
        (
            ("trap", "[dict__string__clz_Torappu_ActArchiveTrapItemData]"),
        ),
    ),
    "clz_Torappu_ActArchiveChatItemData": (
        (
            ("floor", "int"), ("chatZoneId", "string"), ("chatDesc", "string"), ("chatStoryId", "string"),
        ),
    ),
    "clz_Torappu_ActArchiveChatGroupData": (
        (
            ("sortId", "int"), ("chatItemList", "[clz_Torappu_ActArchiveChatItemData]"),
        ),
    ),
    "dict__string__clz_Torappu_ActArchiveChatGroupData": (
        (
            ("key", "string"), ("value", "clz_Torappu_ActArchiveChatGroupData"),
        ),
    ),
    "clz_Torappu_ActArchiveChatData": (
        (
            ("chat", "[dict__string__clz_Torappu_ActArchiveChatGroupData]"),
        ),
    ),
    "clz_Torappu_ActArchiveEndbookItemData": (
        (
            ("endBookId", "string"), ("sortId", "int"), ("enrollId", "string"), ("isLast", "bool"),
            ("endbookName", "string"), ("unlockDesc", "string"), ("textId", "string"),
        ),
    ),
    "clz_Torappu_ActArchiveEndbookGroupData": (
        (
            ("endId", "string"), ("endingId", "string"), ("sortId", "int"), ("title", "string"), ("cgId", "string"),
            ("backBlurId", "string"), ("cardId", "string"), ("hasAvg", "bool"), ("avgId", "string"),
            ("clientEndbookItemDatas", "[clz_Torappu_ActArchiveEndbookItemData]"),
        ),
    ),
    "dict__string__clz_Torappu_ActArchiveEndbookGroupData": (
        (
            ("key", "string"), ("value", "clz_Torappu_ActArchiveEndbookGroupData"),
        ),
    ),
    "clz_Torappu_ActArchiveEndbookData": (
        (
            ("endbook", "[dict__string__clz_Torappu_ActArchiveEndbookGroupData]"),
        ),
    ),
    "clz_Torappu_ActArchiveBuffItemData": (
        (
            ("buffId", "string"), ("buffGroupIndex", "int"), ("innerSortId", "int"), ("name", "string"),
            ("iconId", "string"), ("usage", "string"), ("desc", "string"), ("color", "string"),
        ),
    ),
    "dict__string__clz_Torappu_ActArchiveBuffItemData": (
        (
            ("key", "string"), ("value", "clz_Torappu_ActArchiveBuffItemData"),
        ),
    ),
    "clz_Torappu_ActArchiveBuffData": (
        (
            ("buff", "[dict__string__clz_Torappu_ActArchiveBuffItemData]"),
        ),
    ),
    "clz_Torappu_ActArchiveTotemItemData": (
        (
            ("id", "string"), ("type", "enum__Torappu_ActArchiveTotemType"), ("enrollConditionId", "string"),
            ("sortId", "int"),
        ),
    ),
    "dict__string__clz_Torappu_ActArchiveTotemItemData": (
        (
            ("key", "string"), ("value", "clz_Torappu_ActArchiveTotemItemData"),
        ),
    ),
    "clz_Torappu_ActArchiveTotemData": (
        (
            ("totem", "[dict__string__clz_Torappu_ActArchiveTotemItemData]"),
        ),
    ),
    "clz_Torappu_ActArchiveChaosItemData": (
        (
            ("id", "string"), ("isHidden", "bool"), ("enrollId", "string"), ("sortId", "int"),
        ),
    ),
    "dict__string__clz_Torappu_ActArchiveChaosItemData": (
        (
            ("key", "string"), ("value", "clz_Torappu_ActArchiveChaosItemData"),
        ),
    ),
    "clz_Torappu_ActArchiveChaosData": (
        (
            ("chaos", "[dict__string__clz_Torappu_ActArchiveChaosItemData]"),
        ),
    ),
    "clz_Torappu_ActArchiveFragmentItemData": (
        (
            ("fragmentId", "string"), ("sortId", "int"), ("enrollConditionId", "string"),
        ),
    ),
    "dict__string__clz_Torappu_ActArchiveFragmentItemData": (
        (
            ("key", "string"), ("value", "clz_Torappu_ActArchiveFragmentItemData"),
        ),
    ),
    "clz_Torappu_ActArchiveFragmentData": (
        (
            ("fragment", "[dict__string__clz_Torappu_ActArchiveFragmentItemData]"),
        ),
    ),
    "clz_Torappu_ActArchiveDisasterItemData": (
        (
            ("disasterId", "string"), ("sortId", "int"), ("enrollConditionId", "string"), ("picSmallId", "string"),
            ("picBigActiveId", "string"), ("picBigInactiveId", "string"),
        ),
    ),
    "dict__string__clz_Torappu_ActArchiveDisasterItemData": (
        (
            ("key", "string"), ("value", "clz_Torappu_ActArchiveDisasterItemData"),
        ),
    ),
    "clz_Torappu_ActArchiveDisasterData": (
        (
            ("disasters", "[dict__string__clz_Torappu_ActArchiveDisasterItemData]"),
        ),
    ),
    "clz_Torappu_ActArchiveWrathItemData": (
        (
            ("wrathId", "string"), ("sortId", "int"), ("picTitleId", "string"), ("picSmallInactiveId", "string"),
            ("picSmallActiveId", "string"), ("picBigActiveId", "string"), ("picBigInactiveId", "string"),
            ("enrollId", "string"), ("isSp", "bool"),
        ),
    ),
    "dict__string__clz_Torappu_ActArchiveWrathItemData": (
        (
            ("key", "string"), ("value", "clz_Torappu_ActArchiveWrathItemData"),
        ),
    ),
    "clz_Torappu_ActArchiveWrathData": (
        (
            ("wraths", "[dict__string__clz_Torappu_ActArchiveWrathItemData]"),
        ),
    ),
    "clz_Torappu_ActArchiveCopperItemData": (
        (
            ("id", "string"), ("displayCopperId", "string"), ("archiveType", "enum__Torappu_ActArchiveCopperType"),
            ("copperType", "enum__Torappu_RoguelikeCopperType"), ("sortId", "int"), ("enrollId", "string"),
            ("coppersInGroup", "[string]"),
        ),
    ),
    "dict__string__clz_Torappu_ActArchiveCopperItemData": (
        (
            ("key", "string"), ("value", "clz_Torappu_ActArchiveCopperItemData"),
        ),
    ),
    "clz_Torappu_ActArchiveCopperTypeData": (
        (
            ("copperType", "enum__Torappu_RoguelikeCopperType"), ("typeName", "string"), ("typeIconId", "string"),
        ),
    ),
    "dict__string__clz_Torappu_ActArchiveCopperTypeData": (
        (
            ("key", "string"), ("value", "clz_Torappu_ActArchiveCopperTypeData"),
        ),
    ),
    "clz_Torappu_ActArchiveCopperGildData": (
        (
            ("gildTypeId", "string"), ("gildName", "string"), ("gildDesc", "string"),
        ),
    ),
    "dict__string__clz_Torappu_ActArchiveCopperGildData": (
        (
            ("key", "string"), ("value", "clz_Torappu_ActArchiveCopperGildData"),
        ),
    ),
    "clz_Torappu_ActArchiveCopperLuckyLevelData": (
        (
            ("luckyLevel", "enum__Torappu_RoguelikeCopperLuckyLevel"), ("luckyName", "string"),
            ("luckyDesc", "string"), ("luckyUsage", "string"),
        ),
    ),
    "dict__string__clz_Torappu_ActArchiveCopperLuckyLevelData": (
        (
            ("key", "string"), ("value", "clz_Torappu_ActArchiveCopperLuckyLevelData"),
        ),
    ),
    "clz_Torappu_ActArchiveCopperData": (
        (
            ("coppers", "[dict__string__clz_Torappu_ActArchiveCopperItemData]"),
            ("copperTypes", "[dict__string__clz_Torappu_ActArchiveCopperTypeData]"),
            ("gilds", "[dict__string__clz_Torappu_ActArchiveCopperGildData]"),
            ("luckyLevels", "[dict__string__clz_Torappu_ActArchiveCopperLuckyLevelData]"),
        ),
    ),
    "clz_Torappu_ActArchiveScrapItemData": (
        (
            ("scrapId", "string"), ("sortId", "int"), ("enrollConditionId", "string"),
        ),
    ),
    "dict__string__clz_Torappu_ActArchiveScrapItemData": (
        (
            ("key", "string"), ("value", "clz_Torappu_ActArchiveScrapItemData"),
        ),
    ),
    "clz_Torappu_ActArchiveScrapData": (
        (
            ("scraps", "[dict__string__clz_Torappu_ActArchiveScrapItemData]"),
        ),
    ),
    "clz_Torappu_ActArchiveWeatherItemData": (
        (
            ("weatherId", "string"), ("sortId", "int"), ("enrollConditionId", "string"),
        ),
    ),
    "dict__string__clz_Torappu_ActArchiveWeatherItemData": (
        (
            ("key", "string"), ("value", "clz_Torappu_ActArchiveWeatherItemData"),
        ),
    ),
    "clz_Torappu_ActArchiveWeatherData": (
        (
            ("weathers", "[dict__string__clz_Torappu_ActArchiveWeatherItemData]"),
        ),
    ),
    "clz_Torappu_RoguelikeArchiveComponentData": (
        (
            ("relic", "clz_Torappu_ActArchiveRelicData"), ("capsule", "clz_Torappu_ActArchiveCapsuleData"),
            ("trap", "clz_Torappu_ActArchiveTrapData"), ("chat", "clz_Torappu_ActArchiveChatData"),
            ("endbook", "clz_Torappu_ActArchiveEndbookData"), ("buff", "clz_Torappu_ActArchiveBuffData"),
            ("totem", "clz_Torappu_ActArchiveTotemData"), ("chaos", "clz_Torappu_ActArchiveChaosData"),
            ("fragment", "clz_Torappu_ActArchiveFragmentData"), ("disaster", "clz_Torappu_ActArchiveDisasterData"),
            ("wrath", "clz_Torappu_ActArchiveWrathData"), ("copper", "clz_Torappu_ActArchiveCopperData"),
            ("scrap", "clz_Torappu_ActArchiveScrapData"), ("weather", "clz_Torappu_ActArchiveWeatherData"),
        ),
    ),
    "clz_Torappu_RoguelikeArchiveUnlockCondDesc": (
        (
            ("archiveType", "enum__Torappu_ActArchiveType"), ("description", "string"),
        ),
    ),
    "dict__string__clz_Torappu_RoguelikeArchiveUnlockCondDesc": (
        (
            ("key", "string"), ("value", "clz_Torappu_RoguelikeArchiveUnlockCondDesc"),
        ),
    ),
    "clz_Torappu_RoguelikeArchiveEnroll": (
        (
            ("archiveType", "enum__Torappu_ActArchiveType"), ("enrollId", "string"),
        ),
    ),
    "dict__string__clz_Torappu_RoguelikeArchiveEnroll": (
        (
            ("key", "string"), ("value", "clz_Torappu_RoguelikeArchiveEnroll"),
        ),
    ),
    "clz_Torappu_RoguelikeArchiveUnlockCondData": (
        (
            ("unlockCondDesc", "[dict__string__clz_Torappu_RoguelikeArchiveUnlockCondDesc]"),
            ("enroll", "[dict__string__clz_Torappu_RoguelikeArchiveEnroll]"),
        ),
    ),
    "clz_Torappu_RoguelikeTopicDetailConst_PlayerLevelData": (
        (
            ("exp", "int"), ("populationUp", "int"), ("squadCapacityUp", "int"), ("battleCharLimitUp", "int"),
            ("maxHpUp", "int"),
        ),
    ),
    "dict__int__clz_Torappu_RoguelikeTopicDetailConst_PlayerLevelData": (
        (
            ("key", "int"), ("value", "clz_Torappu_RoguelikeTopicDetailConst_PlayerLevelData"),
        ),
    ),
    "clz_Torappu_RoguelikeTopicDetailConst_CharUpgradeData": (
        (
            ("evolvePhase", "enum__Torappu_EvolvePhase"), ("skillLevel", "int"), ("skillSpecializeLevel", "int"),
        ),
    ),
    "dict__int__clz_Torappu_RoguelikeTopicDetailConst_CharUpgradeData": (
        (
            ("key", "int"), ("value", "clz_Torappu_RoguelikeTopicDetailConst_CharUpgradeData"),
        ),
    ),
    "dict__int__string": (
        (
            ("key", "int"), ("value", "string"),
        ),
    ),
    "clz_Torappu_RoguelikeTopicDetailConst_PredefinedPlayerLevelData": (
        (
            ("levels", "[dict__int__clz_Torappu_RoguelikeTopicDetailConst_PlayerLevelData]"),
        ),
    ),
    "dict__string__clz_Torappu_RoguelikeTopicDetailConst_PredefinedPlayerLevelData": (
        (
            ("key", "string"), ("value", "clz_Torappu_RoguelikeTopicDetailConst_PredefinedPlayerLevelData"),
        ),
    ),
    "clz_Torappu_RoguelikeTopicDetailConst": (
        (
            ("playerLevelTable", "[dict__int__clz_Torappu_RoguelikeTopicDetailConst_PlayerLevelData]"),
            ("charUpgradeTable", "[dict__int__clz_Torappu_RoguelikeTopicDetailConst_CharUpgradeData]"),
            ("difficultyUpgradeRelicDescTable", "[dict__int__string]"),
            ("predefinedLevelTable", "[dict__string__clz_Torappu_RoguelikeTopicDetailConst_PredefinedPlayerLevelData]"),
            ("tokenBpId", "string"), ("tokenOuterBuffId", "string"), ("spOperatorLockedMessage", "string"),
            ("previewedRewardsAccordingUpdateId", "string"), ("tipButtonName", "string"),
            ("collectButtonName", "string"), ("bpSystemName", "string"), ("autoSetKV", "string"),
            ("bpPurchaseActiveEnroll", "string"), ("defaultExpeditionSelectDesc", "string"),
            ("gotCharMutationBuffToast", "string"), ("gotCharEvolutionBuffToast", "string"),
            ("gotSquadBuffToast", "string"), ("loseCharBuffToast", "string"), ("monthTeamSystemName", "string"),
            ("battlePassUpdateName", "string"), ("monthCharCardTagName", "string"),
            ("monthTeamDescTagName", "string"), ("outerBuffCompleteText", "string"),
            ("outerProgressTextColor", "string"), ("challengeTaskTargetName", "string"),
            ("challengeTaskConditionName", "string"), ("challengeTaskRewardName", "string"),
            ("challengeTaskModeName", "string"), ("challengeTaskName", "string"), ("outerBuffTokenSum", "int"),
            ("needAllFrontNode", "bool"), ("showBlurBack", "bool"), ("endingIconBorderDifficulty", "int"),
            ("endingIconBorderCount", "int"), ("copySeedModeInfo", "string"), ("copySucceededTextHint", "string"),
            ("historicalRecordsCount", "int"), ("historicalRecordsStartTime", "long"),
            ("historicalRecordsMode", "enum__Torappu_RoguelikeTopicMode"),
        ),
    ),
    "clz_Torappu_RoguelikeGameInitData": (
        (
            ("modeId", "enum__Torappu_RoguelikeTopicMode"), ("modeGrade", "int"), ("predefinedId", "string"),
            ("predefinedStyle", "string"), ("initialBandRelic", "[string]"), ("initialRecruitGroup", "[string]"),
            ("initialHp", "int"), ("initialPopulation", "int"), ("initialGold", "int"),
            ("initialSquadCapacity", "int"), ("initialShield", "int"), ("initialMaxHp", "int"), ("initialKey", "int"),
        ),
    ),
    "clz_Torappu_RoguelikeGameStageData": (
        (
            ("id", "string"), ("linkedStageId", "string"), ("levelId", "string"), ("levelReplaceIds", "[string]"),
            ("code", "string"), ("name", "string"), ("loadingPicId", "string"), ("description", "string"),
            ("eliteDesc", "string"), ("isBoss", "int"), ("isElite", "int"),
            ("difficulty", "enum__Torappu_LevelData_Difficulty"), ("capsulePool", "string"), ("capsuleProb", "float"),
            ("vutresProb", "[double]"), ("boxProb", "[double]"), ("specialNodeId", "string"),
            ("redCapsulePool", "string"), ("redCapsuleProb", "float"),
        ),
    ),
    "dict__string__clz_Torappu_RoguelikeGameStageData": (
        (
            ("key", "string"), ("value", "clz_Torappu_RoguelikeGameStageData"),
        ),
    ),
    "clz_Torappu_RoguelikeGameZoneData": (
        (
            ("id", "string"), ("name", "string"), ("clockPerformance", "string"), ("displayTime", "string"),
            ("description", "string"), ("buffDescription", "string"), ("endingDescription", "string"),
            ("backgroundId", "string"), ("zoneIconId", "string"), ("isHiddenZone", "bool"), ("bgmSignal", "string"),
            ("bgmSignalWithLowSan", "string"), ("transitionEffectId", "string"),
        ),
    ),
    "dict__string__clz_Torappu_RoguelikeGameZoneData": (
        (
            ("key", "string"), ("value", "clz_Torappu_RoguelikeGameZoneData"),
        ),
    ),
    "clz_Torappu_RoguelikeZoneVariationData": (
        (

        ),
    ),
    "dict__string__clz_Torappu_RoguelikeZoneVariationData": (
        (
            ("key", "string"), ("value", "clz_Torappu_RoguelikeZoneVariationData"),
        ),
    ),
    "clz_Torappu_RoguelikeGameTrapData": (
        (
            ("itemId", "string"), ("trapId", "string"), ("trapDesc", "string"),
        ),
    ),
    "dict__string__clz_Torappu_RoguelikeGameTrapData": (
        (
            ("key", "string"), ("value", "clz_Torappu_RoguelikeGameTrapData"),
        ),
    ),
    "clz_Torappu_RoguelikeGameRecruitTicketData": (
        (
            ("id", "string"), ("profession", "enum__Torappu_ProfessionCategory"),
            ("rarity", "enum__Torappu_RarityRankMask"), ("professionList", "[enum__Torappu_ProfessionID]"),
            ("rarityList", "[enum__Torappu_RarityRank]"), ("extraEliteNum", "int"),
            ("extraFreeRarity", "[enum__Torappu_RarityRank]"), ("extraCharIds", "[string]"),
        ),
    ),
    "dict__string__clz_Torappu_RoguelikeGameRecruitTicketData": (
        (
            ("key", "string"), ("value", "clz_Torappu_RoguelikeGameRecruitTicketData"),
        ),
    ),
    "clz_Torappu_RoguelikeGameUpgradeTicketData": (
        (
            ("id", "string"), ("profession", "enum__Torappu_ProfessionCategory"),
            ("rarity", "enum__Torappu_RarityRankMask"), ("professionList", "[enum__Torappu_ProfessionID]"),
            ("rarityList", "[enum__Torappu_RarityRank]"),
        ),
    ),
    "dict__string__clz_Torappu_RoguelikeGameUpgradeTicketData": (
        (
            ("key", "string"), ("value", "clz_Torappu_RoguelikeGameUpgradeTicketData"),
        ),
    ),
    "clz_Torappu_RoguelikeGameCustomTicketData": (
        (
            ("id", "string"), ("subType", "enum__Torappu_CustomTicketType"), ("discardText", "string"),
        ),
    ),
    "dict__string__clz_Torappu_RoguelikeGameCustomTicketData": (
        (
            ("key", "string"), ("value", "clz_Torappu_RoguelikeGameCustomTicketData"),
        ),
    ),
    "clz_Torappu_RoguelikeGameStashableTicketData": (
        (
            ("ticketId", "string"), ("stashedTicketId", "string"),
        ),
    ),
    "dict__string__clz_Torappu_RoguelikeGameStashableTicketData": (
        (
            ("key", "string"), ("value", "clz_Torappu_RoguelikeGameStashableTicketData"),
        ),
    ),
    "clz_Torappu_Blackboard_DataPair": (
        (
            ("key", "string"), ("value", "float"), ("valueStr", "string"),
        ),
    ),
    "clz_Torappu_RoguelikeBuff": (
        (
            ("key", "string"), ("blackboard", "[clz_Torappu_Blackboard_DataPair]"),
        ),
    ),
    "clz_Torappu_RoguelikeGameRelicData": (
        (
            ("id", "string"), ("buffs", "[clz_Torappu_RoguelikeBuff]"),
        ),
    ),
    "dict__string__clz_Torappu_RoguelikeGameRelicData": (
        (
            ("key", "string"), ("value", "clz_Torappu_RoguelikeGameRelicData"),
        ),
    ),
    "clz_Torappu_RoguelikeGameRelicCheckParam": (
        (
            ("valueProfessionMask", "enum__Torappu_ProfessionCategory"), ("valueStrs", "[string]"),
            ("valueInt", "int"),
        ),
    ),
    "clz_Torappu_RoguelikeGameRelicParamData": (
        (
            ("id", "string"), ("checkCharBoxTypes", "[enum__Torappu_RoguelikeGameRelicCheckType]"),
            ("checkCharBoxParams", "[clz_Torappu_RoguelikeGameRelicCheckParam]"),
        ),
    ),
    "dict__string__clz_Torappu_RoguelikeGameRelicParamData": (
        (
            ("key", "string"), ("value", "clz_Torappu_RoguelikeGameRelicParamData"),
        ),
    ),
    "clz_Torappu_RoguelikeGameRecruitGrpData": (
        (
            ("id", "string"), ("iconId", "string"), ("name", "string"), ("desc", "string"), ("unlockDesc", "string"),
        ),
    ),
    "dict__string__clz_Torappu_RoguelikeGameRecruitGrpData": (
        (
            ("key", "string"), ("value", "clz_Torappu_RoguelikeGameRecruitGrpData"),
        ),
    ),
    "clz_Torappu_RoguelikeChoiceDisplayData": (
        (
            ("type", "enum__Torappu_RoguelikeChoiceDisplayType"),
            ("costHintType", "enum__Torappu_RoguelikeChoiceHintType"),
            ("effectHintType", "enum__Torappu_RoguelikeChoiceHintType"), ("funcIconId", "string"),
            ("itemId", "string"), ("difficultyUpgradeRelicGroupId", "string"), ("taskId", "string"),
            ("instId", "string"),
        ),
    ),
    "clz_Torappu_RoguelikeGameChoiceData": (
        (
            ("id", "string"), ("title", "string"), ("description", "string"), ("lockedCoverDesc", "string"),
            ("type", "enum__Torappu_RoguelikeGameChoiceType"),
            ("leftDecoType", "enum__Torappu_RoguelikeChoiceLeftDecoType"), ("nextSceneId", "string"),
            ("icon", "string"), ("displayData", "clz_Torappu_RoguelikeChoiceDisplayData"),
            ("forceShowWhenOnlyLeave", "bool"), ("isHiddenChoice", "bool"), ("sortId", "int"),
        ),
    ),
    "dict__string__clz_Torappu_RoguelikeGameChoiceData": (
        (
            ("key", "string"), ("value", "clz_Torappu_RoguelikeGameChoiceData"),
        ),
    ),
    "clz_Torappu_RoguelikeGameChoiceSceneData": (
        (
            ("id", "string"), ("title", "string"), ("description", "string"), ("background", "string"),
            ("titleIcon", "string"), ("subTypeId", "int"), ("useHiddenMusic", "bool"),
        ),
    ),
    "dict__string__clz_Torappu_RoguelikeGameChoiceSceneData": (
        (
            ("key", "string"), ("value", "clz_Torappu_RoguelikeGameChoiceSceneData"),
        ),
    ),
    "clz_Torappu_RoguelikeGameNodeTypeData": (
        (
            ("name", "string"), ("subName", "string"), ("description", "string"),
        ),
    ),
    "dict__enum__Torappu_RoguelikeEventType__clz_Torappu_RoguelikeGameNodeTypeData": (
        (
            ("key", "enum__Torappu_RoguelikeEventType"), ("value", "clz_Torappu_RoguelikeGameNodeTypeData"),
        ),
    ),
    "clz_Torappu_RoguelikeGameNodeSubTypeData": (
        (
            ("eventType", "enum__Torappu_RoguelikeEventType"), ("subTypeId", "int"), ("iconId", "string"),
            ("name", "string"), ("description", "string"),
        ),
    ),
    "clz_Torappu_RoguelikeGameVariationData": (
        (
            ("id", "string"), ("type", "enum__Torappu_RoguelikeGameVariationType"), ("outerName", "string"),
            ("innerName", "string"), ("functionDesc", "string"), ("desc", "string"), ("iconId", "string"),
            ("sound", "string"),
        ),
    ),
    "dict__string__clz_Torappu_RoguelikeGameVariationData": (
        (
            ("key", "string"), ("value", "clz_Torappu_RoguelikeGameVariationData"),
        ),
    ),
    "clz_Torappu_RoguelikeGameFusionData": (
        (
            ("id", "string"), ("type", "enum__Torappu_RoguelikeGameVariationType"), ("name", "string"),
            ("functionDesc", "string"), ("desc", "string"),
        ),
    ),
    "dict__string__clz_Torappu_RoguelikeGameFusionData": (
        (
            ("key", "string"), ("value", "clz_Torappu_RoguelikeGameFusionData"),
        ),
    ),
    "clz_Torappu_RoguelikeGameCharBuffData": (
        (
            ("id", "string"), ("buffType", "enum__Torappu_RoguelikeGameCharBuffType"), ("iconId", "string"),
            ("relatedItemId", "string"), ("outerName", "string"), ("innerName", "string"), ("functionDesc", "string"),
            ("desc", "string"), ("buffs", "[clz_Torappu_RoguelikeBuff]"),
        ),
    ),
    "dict__string__clz_Torappu_RoguelikeGameCharBuffData": (
        (
            ("key", "string"), ("value", "clz_Torappu_RoguelikeGameCharBuffData"),
        ),
    ),
    "clz_Torappu_RoguelikeGameSquadBuffData": (
        (
            ("id", "string"), ("iconId", "string"), ("outerName", "string"), ("innerName", "string"),
            ("functionDesc", "string"), ("desc", "string"), ("buffs", "[clz_Torappu_RoguelikeBuff]"),
        ),
    ),
    "dict__string__clz_Torappu_RoguelikeGameSquadBuffData": (
        (
            ("key", "string"), ("value", "clz_Torappu_RoguelikeGameSquadBuffData"),
        ),
    ),
    "clz_Torappu_RoguelikeTaskData": (
        (
            ("taskId", "string"), ("taskName", "string"), ("taskDesc", "string"), ("rewardSceneId", "string"),
            ("taskRarity", "enum__Torappu_RoguelikeTaskRarity"),
        ),
    ),
    "dict__string__clz_Torappu_RoguelikeTaskData": (
        (
            ("key", "string"), ("value", "clz_Torappu_RoguelikeTaskData"),
        ),
    ),
    "dict__enum__Torappu_RoguelikeRewardExDropTagSrcType__string": (
        (
            ("key", "enum__Torappu_RoguelikeRewardExDropTagSrcType"), ("value", "string"),
        ),
    ),
    "clz_Torappu_RoguelikeGameConst": (
        (
            ("initSceneName", "string"), ("failSceneName", "string"), ("hpItemId", "string"),
            ("goldItemId", "string"), ("populationItemId", "string"), ("squadCapacityItemId", "string"),
            ("expItemId", "string"), ("initialBandShowGradeFlag", "bool"), ("bankMaxGold", "int"),
            ("bankCostId", "string"), ("bankDrawCount", "int"), ("bankDrawLimit", "int"),
            ("bankRewardCountType", "enum__Torappu_RoguelikeBankRewardCountType"), ("spZoneShopBgmSignal", "string"),
            ("mimicEnemyIds", "[string]"), ("bossIds", "[string]"), ("goldChestTrapId", "string"),
            ("normBoxTrapId", "string"), ("rareBoxTrapId", "string"), ("badBoxTrapId", "string"),
            ("toolBoxTrapId", "string"), ("maxHpItemId", "string"), ("shieldItemId", "string"),
            ("keyItemId", "string"), ("divinationKitItemId", "string"), ("chestKeyCnt", "int"),
            ("chestKeyItemId", "string"), ("keyColorId", "string"),
            ("onceNodeTypeList", "[enum__Torappu_RoguelikeEventType]"), ("vertNodeCostDialogUseItemIconType", "bool"),
            ("gpScoreRatio", "int"), ("overflowUsageSquadBuff", "string"), ("specialTrapId", "string"),
            ("trapRewardRelicId", "string"), ("unlockRouteItemId", "string"), ("unlockRouteItemCount", "int"),
            ("hideBattleNodeName", "string"), ("hideBattleNodeDescription", "string"),
            ("hideNonBattleNodeName", "string"), ("hideNonBattleNodeDescription", "string"),
            ("charSelectExpeditionConflictToast", "string"), ("charSelectNoUpgradeConflictToast", "string"),
            ("itemDropTagDict", "[dict__enum__Torappu_RoguelikeRewardExDropTagSrcType__string]"),
            ("shopRefreshCostId", "string"), ("expeditionLeaveToastFormat", "string"),
            ("expeditionReturnDescCureUpgrade", "string"), ("expeditionReturnDescUpgrade", "string"),
            ("expeditionReturnDescCure", "string"), ("expeditionReturnDesc", "string"),
            ("expeditionSelectDescFormat", "string"), ("expeditionReturnDescItem", "string"),
            ("expedEndingRelic", "string"), ("expedEndingRelicDesc", "string"),
            ("expeditionReturnRewardBlackList", "[string]"), ("travelLeaveToastFormat", "string"),
            ("charSelectTravelConflictToast", "string"), ("travelReturnDescUpgrade", "string"),
            ("travelReturnDesc", "string"), ("travelReturnDescItem", "string"), ("traderReturnTitle", "string"),
            ("traderReturnDesc", "string"), ("candleReturnDescCandleUpgrade", "string"),
            ("candleReturnDescCandle", "string"), ("charSelectCandleConflictToast", "string"),
            ("charSelectGuidedConflictToast", "string"), ("charSelectNonGuidedConflictToast", "string"),
            ("gainBuffDiffGrade", "int"), ("dsPredictTips", "string"), ("dsBuffActiveTips", "string"),
            ("totemDesc", "string"), ("copperGildDesc", "string"), ("relicDesc", "string"), ("buffDesc", "string"),
            ("refreshNodeItemId", "string"), ("storingRecruitDesc", "string"),
            ("storingRecruitSucceedToast", "string"), ("specialRecruitReductionDesc", "string"),
            ("specialRecruitFuncDesc", "string"), ("specialRecruitDetailDesc", "string"), ("portalZones", "[string]"),
            ("treasureBuffs", "[string]"), ("diffDisplayZoneId", "string"), ("exploreExpOnKill", "string"),
            ("fusionName", "string"), ("fusionNotifyToast", "string"), ("haveCustomZone", "bool"),
            ("gotCharCandleBuffToast", "string"), ("gotCharsCandleBuffToast", "string"),
            ("stashedRecruitNodeDescription", "string"), ("stashedRecruitEmptyNodeDescription", "string"),
            ("recruitStashMaxNum", "int"), ("recruitStashMinNum", "int"), ("hasTopicCharSelectMenuButton", "bool"),
        ),
    ),
    "clz_Torappu_RoguelikeGameShopDialogGroupData": (
        (
            ("content", "[string]"),
        ),
    ),
    "dict__string__clz_Torappu_RoguelikeGameShopDialogGroupData": (
        (
            ("key", "string"), ("value", "clz_Torappu_RoguelikeGameShopDialogGroupData"),
        ),
    ),
    "clz_Torappu_RoguelikeGameShopDialogTypeData": (
        (
            ("groups", "[dict__string__clz_Torappu_RoguelikeGameShopDialogGroupData]"),
        ),
    ),
    "dict__string__clz_Torappu_RoguelikeGameShopDialogTypeData": (
        (
            ("key", "string"), ("value", "clz_Torappu_RoguelikeGameShopDialogTypeData"),
        ),
    ),
    "clz_Torappu_RoguelikeGameShopDialogData": (
        (
            ("types", "[dict__string__clz_Torappu_RoguelikeGameShopDialogTypeData]"),
        ),
    ),
    "clz_Torappu_RoguelikeTopicCapsule": (
        (
            ("itemId", "string"), ("maskType", "enum__Torappu_RoguelikeEventType"), ("innerColor", "string"),
        ),
    ),
    "dict__string__clz_Torappu_RoguelikeTopicCapsule": (
        (
            ("key", "string"), ("value", "clz_Torappu_RoguelikeTopicCapsule"),
        ),
    ),
    "clz_Torappu_RoguelikeGameEndingData_LevelIcon": (
        (
            ("level", "int"), ("iconId", "string"),
        ),
    ),
    "clz_Torappu_RoguelikeGameEndingData": (
        (
            ("id", "string"), ("familyId", "int"), ("name", "string"), ("desc", "string"), ("bgId", "string"),
            ("icons", "[clz_Torappu_RoguelikeGameEndingData_LevelIcon]"), ("priority", "int"),
            ("changeEndingDesc", "string"), ("bossIconId", "string"),
        ),
    ),
    "dict__string__clz_Torappu_RoguelikeGameEndingData": (
        (
            ("key", "string"), ("value", "clz_Torappu_RoguelikeGameEndingData"),
        ),
    ),
    "clz_Torappu_RoguelikeGameFailEndingData": (
        (
            ("id", "string"), ("name", "string"), ("desc", "string"), ("iconId", "string"), ("priority", "int"),
        ),
    ),
    "dict__string__clz_Torappu_RoguelikeGameFailEndingData": (
        (
            ("key", "string"), ("value", "clz_Torappu_RoguelikeGameFailEndingData"),
        ),
    ),
    "clz_Torappu_RoguelikeBattleSummeryDescriptionData": (
        (
            ("randomDescriptionList", "[string]"),
        ),
    ),
    "dict__enum__Torappu_RoguelikeTopicMode__clz_Torappu_RoguelikeBattleSummeryDescriptionData": (
        (
            ("key", "enum__Torappu_RoguelikeTopicMode"),
            ("value", "clz_Torappu_RoguelikeBattleSummeryDescriptionData"),
        ),
    ),
    "clz_Torappu_TipData": (
        (
            ("tip", "string"), ("weight", "float"), ("category", "enum__Torappu_TipData_Category"),
        ),
    ),
    "clz_Torappu_RoguelikeGameItemData": (
        (
            ("id", "string"), ("name", "string"), ("description", "string"), ("usage", "string"),
            ("obtainApproach", "string"), ("iconId", "string"), ("itemIconGroupId", "string"),
            ("type", "enum__Torappu_RoguelikeGameItemType"), ("subType", "enum__Torappu_RoguelikeGameItemSubType"),
            ("rarity", "enum__Torappu_RoguelikeGameItemRarity"), ("sortId", "int"), ("canSacrifice", "bool"),
            ("tinyIconColor", "string"), ("unlockCondDesc", "string"), ("shortUsage", "string"),
        ),
    ),
    "dict__string__clz_Torappu_RoguelikeGameItemData": (
        (
            ("key", "string"), ("value", "clz_Torappu_RoguelikeGameItemData"),
        ),
    ),
    "clz_Torappu_RoguelikeBandRefData": (
        (
            ("itemId", "string"), ("bandLevel", "int"), ("normalBandId", "string"),
        ),
    ),
    "dict__string__clz_Torappu_RoguelikeBandRefData": (
        (
            ("key", "string"), ("value", "clz_Torappu_RoguelikeBandRefData"),
        ),
    ),
    "clz_Torappu_RoguelikeEndingDetailText": (
        (
            ("textId", "string"), ("text", "string"), ("eventType", "enum__Torappu_RoguelikeEventType"),
            ("spZoneEvtType", "string"), ("showType", "enum__Torappu_RoguelikeEndingDetailText_Type"),
            ("choiceSceneId", "string"), ("paramList", "[string]"), ("otherPara1", "string"),
        ),
    ),
    "clz_Torappu_RoguelikeEndingRelicDetailText": (
        (
            ("relicId", "string"), ("summaryEventText", "string"),
        ),
    ),
    "clz_Torappu_RoguelikeGameTreasureData": (
        (
            ("treasureId", "string"), ("groupId", "string"), ("subIndex", "int"), ("name", "string"),
            ("usage", "string"),
        ),
    ),
    "dict__string__list_clz_Torappu_RoguelikeGameTreasureData": (
        (
            ("key", "string"), ("value", "[clz_Torappu_RoguelikeGameTreasureData]"),
        ),
    ),
    "clz_Torappu_RoguelikeDifficultyUpgradeRelicData": (
        (
            ("relicId", "string"), ("equivalentGrade", "int"),
        ),
    ),
    "clz_Torappu_RoguelikeDifficultyUpgradeRelicGroupData": (
        (
            ("relicData", "[clz_Torappu_RoguelikeDifficultyUpgradeRelicData]"),
        ),
    ),
    "dict__string__clz_Torappu_RoguelikeDifficultyUpgradeRelicGroupData": (
        (
            ("key", "string"), ("value", "clz_Torappu_RoguelikeDifficultyUpgradeRelicGroupData"),
        ),
    ),
    "clz_Torappu_RoguelikePredefinedStyleData": (
        (
            ("styleId", "string"), ("styleConfig", "int"),
        ),
    ),
    "dict__string__clz_Torappu_RoguelikePredefinedStyleData": (
        (
            ("key", "string"), ("value", "clz_Torappu_RoguelikePredefinedStyleData"),
        ),
    ),
    "dict__enum__Torappu_RoguelikeExpStyleConfigParam__string": (
        (
            ("key", "enum__Torappu_RoguelikeExpStyleConfigParam"), ("value", "string"),
        ),
    ),
    "clz_Torappu_RoguelikePredefinedExpStyleConfigData": (
        (
            ("paramDict", "[dict__enum__Torappu_RoguelikeExpStyleConfigParam__string]"),
        ),
    ),
    "clz_Torappu_RoguelikePredefinedConstStyleData": (
        (
            ("expStyleConfig", "clz_Torappu_RoguelikePredefinedExpStyleConfigData"),
        ),
    ),
    "clz_Torappu_RoguelikeGameExploreToolData": (
        (
            ("itemId", "string"), ("trapId", "string"), ("trapDesc", "string"),
        ),
    ),
    "dict__string__clz_Torappu_RoguelikeGameExploreToolData": (
        (
            ("key", "string"), ("value", "clz_Torappu_RoguelikeGameExploreToolData"),
        ),
    ),
    "clz_Torappu_RoguelikeRollNodeGroupData": (
        (
            ("nodeType", "enum__Torappu_RoguelikeEventType"),
        ),
    ),
    "dict__string__clz_Torappu_RoguelikeRollNodeGroupData": (
        (
            ("key", "string"), ("value", "clz_Torappu_RoguelikeRollNodeGroupData"),
        ),
    ),
    "clz_Torappu_RoguelikeRollNodeData": (
        (
            ("zoneId", "string"), ("groups", "[dict__string__clz_Torappu_RoguelikeRollNodeGroupData]"),
        ),
    ),
    "dict__string__clz_Torappu_RoguelikeRollNodeData": (
        (
            ("key", "string"), ("value", "clz_Torappu_RoguelikeRollNodeData"),
        ),
    ),
    "clz_Torappu_RoguelikeRelicTipsData": (
        (
            ("itemId", "string"), ("toastText", "string"),
        ),
    ),
    "dict__string__clz_Torappu_RoguelikeRelicTipsData": (
        (
            ("key", "string"), ("value", "clz_Torappu_RoguelikeRelicTipsData"),
        ),
    ),
    "clz_Torappu_RoguelikeLegacyItemData": (
        (
            ("legacyId", "string"), ("hideLegacyItem", "bool"), ("legacyGroupId", "string"),
        ),
    ),
    "dict__string__clz_Torappu_RoguelikeLegacyItemData": (
        (
            ("key", "string"), ("value", "clz_Torappu_RoguelikeLegacyItemData"),
        ),
    ),
    "clz_Torappu_RoguelikeActivityBasicData": (
        (
            ("id", "string"), ("type", "enum__Torappu_RoguelikeActivityType"), ("startTime", "long"),
            ("endTime", "long"), ("isPresentSeedMode", "bool"), ("isUnlockBadge", "bool"),
            ("validMode", "enum__Torappu_RoguelikeTopicMode"),
        ),
    ),
    "dict__string__clz_Torappu_RoguelikeActivityBasicData": (
        (
            ("key", "string"), ("value", "clz_Torappu_RoguelikeActivityBasicData"),
        ),
    ),
    "clz_Torappu_RoguelikeActivitySeedModeData_RoguelikeActivityOfficialSeedData": (
        (
            ("seed", "string"), ("sortId", "int"), ("desc", "string"),
        ),
    ),
    "clz_Torappu_RoguelikeActivitySeedModeData_RoguelikeActivitySeedModeConstData": (
        (
            ("seedModeIntro", "string"), ("emptyTextHint", "string"), ("errorTextHint", "string"),
            ("legitimateTextHint", "string"), ("seedModeConfirmReplacement", "string"),
            ("difficultyLevelTextHint", "string"), ("lockedDifficultyLevelTextHint", "string"),
            ("setDifficultyLevelTextHint", "string"), ("notEnabledTextHint", "string"), ("enabledTextHint", "string"),
            ("useSucceededTextHint", "string"), ("officialUseSucceededTextHint", "string"),
            ("seedModeLockedTextHint", "string"),
        ),
    ),
    "clz_Torappu_RoguelikeActivitySeedModeData": (
        (
            ("officialSeedDataList", "[clz_Torappu_RoguelikeActivitySeedModeData_RoguelikeActivityOfficialSeedData]"),
            ("constData", "clz_Torappu_RoguelikeActivitySeedModeData_RoguelikeActivitySeedModeConstData"),
        ),
    ),
    "dict__string__clz_Torappu_RoguelikeActivitySeedModeData": (
        (
            ("key", "string"), ("value", "clz_Torappu_RoguelikeActivitySeedModeData"),
        ),
    ),
    "clz_Torappu_RoguelikeActivityTable": (
        (
            ("SEED_MODE", "[dict__string__clz_Torappu_RoguelikeActivitySeedModeData]"),
        ),
    ),
    "clz_Torappu_RoguelikeActivityData": (
        (
            ("basicDatas", "[dict__string__clz_Torappu_RoguelikeActivityBasicData]"),
            ("activityTable", "clz_Torappu_RoguelikeActivityTable"),
        ),
    ),
    "clz_Torappu_RoguelikeTopicDetail": (
        (
            ("updates", "[clz_Torappu_RoguelikeTopicUpdate]"),
            ("enrolls", "[dict__string__clz_Torappu_RoguelikeTopicEnroll]"),
            ("milestones", "[clz_Torappu_RoguelikeTopicBP]"),
            ("milestoneUpdates", "[clz_Torappu_RoguelikeTopicMilestoneUpdateData]"),
            ("grandPrizes", "[clz_Torappu_RoguelikeTopicBPGrandPrize]"),
            ("monthMission", "[clz_Torappu_RoguelikeTopicMonthMission]"),
            ("monthSquad", "[dict__string__clz_Torappu_RoguelikeTopicMonthSquad]"),
            ("challenges", "[dict__string__clz_Torappu_RoguelikeTopicChallenge]"),
            ("difficulties", "[clz_Torappu_RoguelikeTopicDifficulty]"),
            ("bankRewards", "[clz_Torappu_RoguelikeTopicBankReward]"),
            ("archiveComp", "clz_Torappu_RoguelikeArchiveComponentData"),
            ("archiveUnlockCond", "clz_Torappu_RoguelikeArchiveUnlockCondData"),
            ("detailConst", "clz_Torappu_RoguelikeTopicDetailConst"), ("init", "[clz_Torappu_RoguelikeGameInitData]"),
            ("stages", "[dict__string__clz_Torappu_RoguelikeGameStageData]"),
            ("zones", "[dict__string__clz_Torappu_RoguelikeGameZoneData]"),
            ("variation", "[dict__string__clz_Torappu_RoguelikeZoneVariationData]"),
            ("traps", "[dict__string__clz_Torappu_RoguelikeGameTrapData]"),
            ("recruitTickets", "[dict__string__clz_Torappu_RoguelikeGameRecruitTicketData]"),
            ("upgradeTickets", "[dict__string__clz_Torappu_RoguelikeGameUpgradeTicketData]"),
            ("customTickets", "[dict__string__clz_Torappu_RoguelikeGameCustomTicketData]"),
            ("stashableTickets", "[dict__string__clz_Torappu_RoguelikeGameStashableTicketData]"),
            ("relics", "[dict__string__clz_Torappu_RoguelikeGameRelicData]"),
            ("relicParams", "[dict__string__clz_Torappu_RoguelikeGameRelicParamData]"),
            ("recruitGrps", "[dict__string__clz_Torappu_RoguelikeGameRecruitGrpData]"),
            ("choices", "[dict__string__clz_Torappu_RoguelikeGameChoiceData]"),
            ("choiceScenes", "[dict__string__clz_Torappu_RoguelikeGameChoiceSceneData]"),
            ("nodeTypeData", "[dict__enum__Torappu_RoguelikeEventType__clz_Torappu_RoguelikeGameNodeTypeData]"),
            ("subTypeData", "[clz_Torappu_RoguelikeGameNodeSubTypeData]"),
            ("variationData", "[dict__string__clz_Torappu_RoguelikeGameVariationData]"),
            ("fusionData", "[dict__string__clz_Torappu_RoguelikeGameFusionData]"),
            ("charBuffData", "[dict__string__clz_Torappu_RoguelikeGameCharBuffData]"),
            ("squadBuffData", "[dict__string__clz_Torappu_RoguelikeGameSquadBuffData]"),
            ("taskData", "[dict__string__clz_Torappu_RoguelikeTaskData]"),
            ("gameConst", "clz_Torappu_RoguelikeGameConst"),
            ("shopDialogData", "clz_Torappu_RoguelikeGameShopDialogData"),
            ("capsuleDict", "[dict__string__clz_Torappu_RoguelikeTopicCapsule]"),
            ("endings", "[dict__string__clz_Torappu_RoguelikeGameEndingData]"),
            ("failEndings", "[dict__string__clz_Torappu_RoguelikeGameFailEndingData]"),
            ("battleSummeryDescriptions", "[dict__enum__Torappu_RoguelikeTopicMode__clz_Torappu_RoguelikeBattleSummeryDescriptionData]"),
            ("battleLoadingTips", "[clz_Torappu_TipData]"),
            ("items", "[dict__string__clz_Torappu_RoguelikeGameItemData]"),
            ("bandRef", "[dict__string__clz_Torappu_RoguelikeBandRefData]"),
            ("endingDetailList", "[clz_Torappu_RoguelikeEndingDetailText]"),
            ("endingRelicDetailList", "[clz_Torappu_RoguelikeEndingRelicDetailText]"),
            ("treasures", "[dict__string__list_clz_Torappu_RoguelikeGameTreasureData]"),
            ("difficultyUpgradeRelicGroups", "[dict__string__clz_Torappu_RoguelikeDifficultyUpgradeRelicGroupData]"),
            ("styles", "[dict__string__clz_Torappu_RoguelikePredefinedStyleData]"),
            ("styleConfig", "clz_Torappu_RoguelikePredefinedConstStyleData"),
            ("exploreTools", "[dict__string__clz_Torappu_RoguelikeGameExploreToolData]"),
            ("rollNodeData", "[dict__string__clz_Torappu_RoguelikeRollNodeData]"),
            ("relicTipsData", "[dict__string__clz_Torappu_RoguelikeRelicTipsData]"),
            ("legacyItems", "[dict__string__clz_Torappu_RoguelikeLegacyItemData]"),
            ("activity", "clz_Torappu_RoguelikeActivityData"),
        ),
    ),
    "dict__string__clz_Torappu_RoguelikeTopicDetail": (
        (
            ("key", "string"), ("value", "clz_Torappu_RoguelikeTopicDetail"),
        ),
    ),
    "clz_Torappu_RoguelikeSanRangeData": (
        (
            ("sanMax", "int"), ("diceGroupId", "string"), ("description", "string"),
            ("sanDungeonEffect", "enum__Torappu_SanEffectRank"), ("sanEffectRank", "enum__Torappu_SanEffectRank"),
            ("sanEndingDesc", "string"),
        ),
    ),
    "clz_Torappu_RoguelikeSanCheckConsts": (
        (
            ("sanDecreaseToast", "string"),
        ),
    ),
    "clz_Torappu_RoguelikeSanCheckModuleData": (
        (
            ("sanRanges", "[clz_Torappu_RoguelikeSanRangeData]"),
            ("moduleConsts", "clz_Torappu_RoguelikeSanCheckConsts"),
        ),
    ),
    "clz_Torappu_RoguelikeDiceData": (
        (
            ("diceId", "string"), ("description", "string"), ("isUpgradeDice", "int"), ("upgradeDiceId", "string"),
            ("diceFaceCount", "int"), ("battleDiceId", "string"),
        ),
    ),
    "dict__string__clz_Torappu_RoguelikeDiceData": (
        (
            ("key", "string"), ("value", "clz_Torappu_RoguelikeDiceData"),
        ),
    ),
    "clz_Torappu_RoguelikeDiceRuleData": (
        (
            ("dicePointMax", "int"), ("diceResultClass", "enum__Torappu_DiceResultClass"), ("diceGroupId", "string"),
            ("diceEventId", "string"), ("resultDesc", "string"), ("showType", "enum__Torappu_DiceResultShowType"),
            ("canReroll", "bool"), ("diceEndingScene", "string"), ("diceEndingDesc", "string"), ("sound", "string"),
        ),
    ),
    "dict__string__clz_Torappu_RoguelikeDiceRuleData": (
        (
            ("key", "string"), ("value", "clz_Torappu_RoguelikeDiceRuleData"),
        ),
    ),
    "dict__string__string": (
        (
            ("key", "string"), ("value", "string"),
        ),
    ),
    "clz_Torappu_RoguelikeDiceRuleGroupData": (
        (
            ("ruleGroupId", "string"), ("minGoodNum", "int"),
        ),
    ),
    "dict__string__clz_Torappu_RoguelikeDiceRuleGroupData": (
        (
            ("key", "string"), ("value", "clz_Torappu_RoguelikeDiceRuleGroupData"),
        ),
    ),
    "clz_Torappu_RoguelikeDicePredefineData": (
        (
            ("modeId", "enum__Torappu_RoguelikeTopicMode"), ("modeGrade", "int"), ("predefinedId", "string"),
            ("initialDiceCount", "int"),
        ),
    ),
    "clz_Torappu_RoguelikeDiceModuleData": (
        (
            ("dice", "[dict__string__clz_Torappu_RoguelikeDiceData]"),
            ("diceEvents", "[dict__string__clz_Torappu_RoguelikeDiceRuleData]"),
            ("diceChoices", "[dict__string__string]"),
            ("diceRuleGroups", "[dict__string__clz_Torappu_RoguelikeDiceRuleGroupData]"),
            ("dicePredefines", "[clz_Torappu_RoguelikeDicePredefineData]"),
        ),
    ),
    "clz_Torappu_RoguelikeChaosData": (
        (
            ("chaosId", "string"), ("level", "int"), ("nextChaosId", "string"), ("prevChaosId", "string"),
            ("iconId", "string"), ("name", "string"), ("functionDesc", "string"), ("desc", "string"),
            ("sound", "string"), ("sortId", "int"),
        ),
    ),
    "dict__string__clz_Torappu_RoguelikeChaosData": (
        (
            ("key", "string"), ("value", "clz_Torappu_RoguelikeChaosData"),
        ),
    ),
    "clz_Torappu_RoguelikeChaosRangeData": (
        (
            ("chaosMax", "int"), ("chaosDungeonEffect", "enum__Torappu_ChaosEffectRank"),
        ),
    ),
    "clz_Torappu_RoguelikeChaosPredefineLevelInfo": (
        (
            ("chaosLevelBeginNum", "int"), ("chaosLevelEndNum", "int"),
        ),
    ),
    "dict__int__clz_Torappu_RoguelikeChaosPredefineLevelInfo": (
        (
            ("key", "int"), ("value", "clz_Torappu_RoguelikeChaosPredefineLevelInfo"),
        ),
    ),
    "dict__string__list_dict__int__clz_Torappu_RoguelikeChaosPredefineLevelInfo": (
        (
            ("key", "string"), ("value", "[dict__int__clz_Torappu_RoguelikeChaosPredefineLevelInfo]"),
        ),
    ),
    "clz_Torappu_RoguelikeChaosModuleConsts": (
        (
            ("maxChaosLevel", "int"), ("maxChaosSlot", "int"), ("chaosNotMaxDescription", "string"),
            ("chaosMaxDescription", "string"), ("chaosPredictDescription", "string"),
        ),
    ),
    "clz_Torappu_RoguelikeChaosModuleData": (
        (
            ("chaosDatas", "[dict__string__clz_Torappu_RoguelikeChaosData]"),
            ("chaosRanges", "[clz_Torappu_RoguelikeChaosRangeData]"),
            ("levelInfoDict", "[dict__string__list_dict__int__clz_Torappu_RoguelikeChaosPredefineLevelInfo]"),
            ("moduleConsts", "clz_Torappu_RoguelikeChaosModuleConsts"),
        ),
    ),
    "clz_Torappu_RoguelikeTotemLinkedNodeTypeData": (
        (
            ("effectiveNodeTypes", "[enum__Torappu_RoguelikeEventType]"),
            ("blurNodeTypes", "[enum__Torappu_RoguelikeTotemBlurNodeType]"),
        ),
    ),
    "clz_Torappu_RoguelikeTotemBuffData": (
        (
            ("totemId", "string"), ("color", "enum__Torappu_RoguelikeTotemColorType"),
            ("pos", "enum__Torappu_RoguelikeTotemPosType"), ("rhythm", "string"), ("normalDesc", "string"),
            ("synergyDesc", "string"), ("archiveDesc", "string"), ("combineGroupName", "string"),
            ("bgIconId", "string"), ("isManual", "bool"),
            ("linkedNodeTypeData", "clz_Torappu_RoguelikeTotemLinkedNodeTypeData"), ("distanceMin", "int"),
            ("distanceMax", "int"), ("vertPassable", "bool"), ("expandLength", "int"), ("onlyForVert", "bool"),
            ("portalLinkedNodeTypeData", "clz_Torappu_RoguelikeTotemLinkedNodeTypeData"),
        ),
    ),
    "dict__string__clz_Torappu_RoguelikeTotemBuffData": (
        (
            ("key", "string"), ("value", "clz_Torappu_RoguelikeTotemBuffData"),
        ),
    ),
    "clz_Torappu_RoguelikeTotemSubBuffData": (
        (
            ("subBuffId", "string"), ("name", "string"), ("desc", "string"), ("combinedDesc", "string"),
            ("info", "string"),
        ),
    ),
    "dict__string__clz_Torappu_RoguelikeTotemSubBuffData": (
        (
            ("key", "string"), ("value", "clz_Torappu_RoguelikeTotemSubBuffData"),
        ),
    ),
    "dict__enum__Torappu_RoguelikeTotemColorType__string": (
        (
            ("key", "enum__Torappu_RoguelikeTotemColorType"), ("value", "string"),
        ),
    ),
    "clz_Torappu_RoguelikeTotemModuleConsts": (
        (
            ("totemPredictDescription", "string"),
            ("colorCombineDesc", "[dict__enum__Torappu_RoguelikeTotemColorType__string]"),
            ("bossCombineDesc", "string"), ("battleNoPredictDescription", "string"),
            ("shopNoGoodsDescription", "string"),
        ),
    ),
    "clz_Torappu_RoguelikeTotemBuffModuleData": (
        (
            ("totemBuffDatas", "[dict__string__clz_Torappu_RoguelikeTotemBuffData]"),
            ("subBuffs", "[dict__string__clz_Torappu_RoguelikeTotemSubBuffData]"),
            ("moduleConsts", "clz_Torappu_RoguelikeTotemModuleConsts"),
        ),
    ),
    "clz_Torappu_RoguelikeVisionData": (
        (
            ("sightNum", "int"), ("level", "int"), ("canForesee", "bool"), ("dividedDis", "int"),
            ("status", "string"), ("clr", "string"), ("desc1", "string"), ("desc2", "string"), ("icon", "string"),
        ),
    ),
    "dict__int__clz_Torappu_RoguelikeVisionData": (
        (
            ("key", "int"), ("value", "clz_Torappu_RoguelikeVisionData"),
        ),
    ),
    "clz_Torappu_RoguelikeVisionModuleData_VisionChoiceConfig": (
        (
            ("value", "int"), ("type", "enum__Torappu_RoguelikeVisionModuleData_VisionChoiceCheckType"),
        ),
    ),
    "dict__string__clz_Torappu_RoguelikeVisionModuleData_VisionChoiceConfig": (
        (
            ("key", "string"), ("value", "clz_Torappu_RoguelikeVisionModuleData_VisionChoiceConfig"),
        ),
    ),
    "clz_Torappu_RoguelikeVisionModuleConsts": (
        (
            ("maxVision", "int"), ("totemBottomDescription", "string"), ("chestBottomDescription", "string"),
            ("goodsBottomDescription", "string"),
        ),
    ),
    "clz_Torappu_RoguelikeVisionModuleData": (
        (
            ("visionDatas", "[dict__int__clz_Torappu_RoguelikeVisionData]"),
            ("visionChoices", "[dict__string__clz_Torappu_RoguelikeVisionModuleData_VisionChoiceConfig]"),
            ("moduleConsts", "clz_Torappu_RoguelikeVisionModuleConsts"),
        ),
    ),
    "clz_Torappu_RoguelikeFragmentData": (
        (
            ("id", "string"), ("type", "enum__Torappu_RoguelikeFragmentType"), ("value", "int"), ("weight", "int"),
        ),
    ),
    "dict__string__clz_Torappu_RoguelikeFragmentData": (
        (
            ("key", "string"), ("value", "clz_Torappu_RoguelikeFragmentData"),
        ),
    ),
    "clz_Torappu_RoguelikeFragmentTypeData": (
        (
            ("type", "enum__Torappu_RoguelikeFragmentType"), ("typeName", "string"), ("typeDesc", "string"),
            ("typeIconId", "string"),
        ),
    ),
    "dict__string__clz_Torappu_RoguelikeFragmentTypeData": (
        (
            ("key", "string"), ("value", "clz_Torappu_RoguelikeFragmentTypeData"),
        ),
    ),
    "clz_Torappu_RoguelikeFragmentModuleConsts": (
        (
            ("weightStatusSafeDesc", "string"), ("weightStatusLimitDesc", "string"),
            ("weightStatusOverweightDesc", "string"), ("charWeightSlot", "int"), ("limitWeightThresholdValue", "int"),
            ("overWeightThresholdValue", "int"), ("maxAlchemyField", "int"), ("maxAlchemyCount", "int"),
            ("fragmentBagWeightLimitTips", "string"), ("fragmentBagWeightOverWeightTips", "string"),
            ("weightUpgradeToastFormat", "string"),
        ),
    ),
    "clz_Torappu_RoguelikeFragmentBuffData": (
        (
            ("itemId", "string"), ("maskType", "enum__Torappu_RoguelikeEventType"), ("desc", "string"),
        ),
    ),
    "dict__string__clz_Torappu_RoguelikeFragmentBuffData": (
        (
            ("key", "string"), ("value", "clz_Torappu_RoguelikeFragmentBuffData"),
        ),
    ),
    "clz_Torappu_RoguelikeAlchemyData": (
        (
            ("fragmentTypeList", "[enum__Torappu_RoguelikeFragmentType]"), ("fragmentSquareSum", "int"),
            ("poolRarity", "enum__Torappu_AlchemyPoolRarityType"), ("relicProp", "float"), ("shieldProp", "float"),
            ("populationProp", "float"), ("overrideConditionBandIds", "[string]"), ("overrideRecipeId", "string"),
        ),
    ),
    "dict__string__clz_Torappu_RoguelikeAlchemyData": (
        (
            ("key", "string"), ("value", "clz_Torappu_RoguelikeAlchemyData"),
        ),
    ),
    "clz_Torappu_RoguelikeAlchemyFormulationData": (
        (
            ("fragmentIds", "[string]"), ("rewardId", "string"), ("rewardCount", "int"),
            ("rewardItemType", "enum__Torappu_RoguelikeGameItemType"),
        ),
    ),
    "dict__string__clz_Torappu_RoguelikeAlchemyFormulationData": (
        (
            ("key", "string"), ("value", "clz_Torappu_RoguelikeAlchemyFormulationData"),
        ),
    ),
    "clz_Torappu_RoguelikeFragmentLevelRelatedData": (
        (
            ("weightUp", "int"),
        ),
    ),
    "dict__int__clz_Torappu_RoguelikeFragmentLevelRelatedData": (
        (
            ("key", "int"), ("value", "clz_Torappu_RoguelikeFragmentLevelRelatedData"),
        ),
    ),
    "clz_Torappu_RoguelikeFragmentModuleData": (
        (
            ("fragmentData", "[dict__string__clz_Torappu_RoguelikeFragmentData]"),
            ("fragmentTypeData", "[dict__string__clz_Torappu_RoguelikeFragmentTypeData]"),
            ("moduleConsts", "clz_Torappu_RoguelikeFragmentModuleConsts"),
            ("fragmentBuffData", "[dict__string__clz_Torappu_RoguelikeFragmentBuffData]"),
            ("alchemyData", "[dict__string__clz_Torappu_RoguelikeAlchemyData]"),
            ("alchemyFormulaData", "[dict__string__clz_Torappu_RoguelikeAlchemyFormulationData]"),
            ("fragmentLevelData", "[dict__int__clz_Torappu_RoguelikeFragmentLevelRelatedData]"),
        ),
    ),
    "clz_Torappu_RoguelikeDisasterData": (
        (
            ("id", "string"), ("iconId", "string"), ("toastIconId", "string"), ("level", "int"), ("name", "string"),
            ("levelName", "string"), ("type", "string"), ("functionDesc", "string"), ("desc", "string"),
            ("sound", "string"),
        ),
    ),
    "dict__string__clz_Torappu_RoguelikeDisasterData": (
        (
            ("key", "string"), ("value", "clz_Torappu_RoguelikeDisasterData"),
        ),
    ),
    "clz_Torappu_RoguelikeDisasterModuleData": (
        (
            ("disasterData", "[dict__string__clz_Torappu_RoguelikeDisasterData]"),
        ),
    ),
    "clz_Torappu_RoguelikePermNodeUpgradeItemData": (
        (
            ("upgradeId", "string"), ("nodeType", "enum__Torappu_RoguelikeEventType"), ("nodeLevel", "int"),
            ("costItemId", "string"), ("costItemCount", "int"), ("desc", "string"), ("nodeName", "string"),
        ),
    ),
    "clz_Torappu_RoguelikeTempNodeUpgradeItemData": (
        (
            ("upgradeId", "string"), ("nodeType", "enum__Torappu_RoguelikeEventType"), ("sortId", "int"),
            ("costItemId", "string"), ("costItemCount", "int"), ("desc", "string"),
        ),
    ),
    "clz_Torappu_RoguelikeNodeUpgradeData": (
        (
            ("nodeType", "enum__Torappu_RoguelikeEventType"), ("sortId", "int"),
            ("permItemList", "[clz_Torappu_RoguelikePermNodeUpgradeItemData]"),
            ("tempItemList", "[clz_Torappu_RoguelikeTempNodeUpgradeItemData]"),
        ),
    ),
    "dict__string__clz_Torappu_RoguelikeNodeUpgradeData": (
        (
            ("key", "string"), ("value", "clz_Torappu_RoguelikeNodeUpgradeData"),
        ),
    ),
    "clz_Torappu_RoguelikeNodeUpgradeModuleData": (
        (
            ("nodeUpgradeDataMap", "[dict__string__clz_Torappu_RoguelikeNodeUpgradeData]"),
        ),
    ),
    "clz_Torappu_RoguelikeCopperData": (
        (
            ("id", "string"), ("groupId", "string"), ("gildTypeId", "string"),
            ("luckyLevel", "enum__Torappu_RoguelikeCopperLuckyLevel"),
            ("buffType", "enum__Torappu_RoguelikeCopperBuffType"), ("layerCntDesc", "string"),
            ("poemList", "[string]"), ("alwaysShowCountDown", "bool"), ("buffItemIdList", "[string]"),
            ("isAllLuckyLevel", "bool"),
        ),
    ),
    "dict__string__clz_Torappu_RoguelikeCopperData": (
        (
            ("key", "string"), ("value", "clz_Torappu_RoguelikeCopperData"),
        ),
    ),
    "clz_Torappu_RoguelikeCopperDivineData": (
        (
            ("eventId", "string"), ("groupId", "string"), ("showDesc", "string"),
            ("divineType", "enum__Torappu_RoguelikeCopperDivineType"),
            ("resultType", "enum__Torappu_RoguelikeCopperDivineResultType"),
        ),
    ),
    "dict__string__clz_Torappu_RoguelikeCopperDivineData": (
        (
            ("key", "string"), ("value", "clz_Torappu_RoguelikeCopperDivineData"),
        ),
    ),
    "clz_Torappu_RoguelikeCopperGildTypeData": (
        (
            ("gildTypeId", "string"), ("gildName", "string"), ("gildDesc", "string"),
        ),
    ),
    "dict__string__clz_Torappu_RoguelikeCopperGildTypeData": (
        (
            ("key", "string"), ("value", "clz_Torappu_RoguelikeCopperGildTypeData"),
        ),
    ),
    "clz_Torappu_RoguelikeCopperModuleConsts": (
        (
            ("copperDrawMaxNum", "int"), ("copperDrawMinNum", "int"), ("copperAllLuckyLevelGildId", "string"),
            ("copperDrawFreezeCostItemId", "string"), ("copperDrawFreezeCostCount", "[int]"),
        ),
    ),
    "clz_Torappu_RoguelikeCopperModuleData": (
        (
            ("copperData", "[dict__string__clz_Torappu_RoguelikeCopperData]"),
            ("copperDivineData", "[dict__string__clz_Torappu_RoguelikeCopperDivineData]"),
            ("copperGildTypeData", "[dict__string__clz_Torappu_RoguelikeCopperGildTypeData]"),
            ("changeCopperMap", "[dict__string__string]"),
            ("moduleConsts", "clz_Torappu_RoguelikeCopperModuleConsts"),
        ),
    ),
    "clz_Torappu_RoguelikeWrathData": (
        (
            ("id", "string"), ("group", "string"), ("level", "int"), ("name", "string"), ("levelName", "string"),
            ("functionDesc", "string"), ("desc", "string"), ("isPacified", "bool"),
        ),
    ),
    "dict__string__clz_Torappu_RoguelikeWrathData": (
        (
            ("key", "string"), ("value", "clz_Torappu_RoguelikeWrathData"),
        ),
    ),
    "clz_Torappu_RoguelikeWrathModuleConsts": (
        (
            ("getWrathTransition", "string"), ("getWrathToast", "string"), ("hiddenWrathType", "string"),
            ("pacifiedWrathLevel", "int"),
        ),
    ),
    "clz_Torappu_RoguelikeWrathModuleData": (
        (
            ("wrathData", "[dict__string__clz_Torappu_RoguelikeWrathData]"),
            ("moduleConsts", "clz_Torappu_RoguelikeWrathModuleConsts"),
        ),
    ),
    "clz_Torappu_RoguelikeCandleModuleConsts": (
        (
            ("candleHolderBuffId", "string"),
        ),
    ),
    "clz_Torappu_RoguelikeCandleModuleData": (
        (
            ("candleTicketIdList", "[string]"), ("moduleConsts", "clz_Torappu_RoguelikeCandleModuleConsts"),
            ("candleBattleStageIdList", "[string]"),
        ),
    ),
    "clz_Torappu_RoguelikeSkyNodeData": (
        (
            ("evtType", "enum__Torappu_RoguelikeSkyZoneNodeType"), ("name", "string"), ("iconId", "string"),
            ("effId", "string"), ("desc", "string"), ("nameBkgClr", "string"), ("selectClr", "string"),
            ("isRepeatedly", "bool"),
        ),
    ),
    "dict__string__clz_Torappu_RoguelikeSkyNodeData": (
        (
            ("key", "string"), ("value", "clz_Torappu_RoguelikeSkyNodeData"),
        ),
    ),
    "clz_Torappu_RoguelikeSkyNodeSubTypeData": (
        (
            ("evtType", "enum__Torappu_RoguelikeSkyZoneNodeType"), ("subTypeId", "int"), ("desc", "string"),
        ),
    ),
    "clz_Torappu_RoguelikeSkyModuleConsts": (
        (
            ("skyApItemId", "string"), ("skyMaxColumns", "int"), ("skySacrificeChoiceDynamicKey", "string"),
        ),
    ),
    "clz_Torappu_RoguelikeSkyModuleData": (
        (
            ("nodeData", "[dict__string__clz_Torappu_RoguelikeSkyNodeData]"),
            ("subTypeData", "[clz_Torappu_RoguelikeSkyNodeSubTypeData]"),
            ("moduleConsts", "clz_Torappu_RoguelikeSkyModuleConsts"),
        ),
    ),
    "clz_Torappu_RoguelikeMainWeatherData": (
        (
            ("id", "string"), ("iconId", "string"), ("iconBigId", "string"), ("isPositive", "bool"), ("level", "int"),
            ("name", "string"), ("levelName", "string"), ("type", "string"), ("functionDesc", "string"),
            ("desc", "string"), ("sound", "string"),
        ),
    ),
    "dict__string__clz_Torappu_RoguelikeMainWeatherData": (
        (
            ("key", "string"), ("value", "clz_Torappu_RoguelikeMainWeatherData"),
        ),
    ),
    "clz_Torappu_RoguelikeSubWeatherData": (
        (
            ("id", "string"), ("iconId", "string"), ("isPositive", "bool"), ("name", "string"), ("type", "string"),
            ("functionDesc", "string"), ("desc", "string"), ("sound", "string"),
        ),
    ),
    "dict__string__clz_Torappu_RoguelikeSubWeatherData": (
        (
            ("key", "string"), ("value", "clz_Torappu_RoguelikeSubWeatherData"),
        ),
    ),
    "clz_Torappu_RoguelikeWeatherModuleData": (
        (
            ("mainWeatherData", "[dict__string__clz_Torappu_RoguelikeMainWeatherData]"),
            ("subWeatherData", "[dict__string__clz_Torappu_RoguelikeSubWeatherData]"),
        ),
    ),
    "clz_Torappu_RoguelikeGridZoneMissionBannerData": (
        (
            ("zoneId", "string"), ("bannerText", "string"), ("bannerIcon", "string"),
        ),
    ),
    "dict__string__clz_Torappu_RoguelikeGridZoneMissionBannerData": (
        (
            ("key", "string"), ("value", "clz_Torappu_RoguelikeGridZoneMissionBannerData"),
        ),
    ),
    "clz_Torappu_RoguelikeGridZoneFocusViewHintData": (
        (
            ("zoneId", "string"), ("hintText", "string"),
        ),
    ),
    "dict__string__clz_Torappu_RoguelikeGridZoneFocusViewHintData": (
        (
            ("key", "string"), ("value", "clz_Torappu_RoguelikeGridZoneFocusViewHintData"),
        ),
    ),
    "clz_Torappu_RoguelikeBuoyItemData": (
        (
            ("itemId", "string"), ("isVisible", "bool"),
        ),
    ),
    "dict__string__clz_Torappu_RoguelikeBuoyItemData": (
        (
            ("key", "string"), ("value", "clz_Torappu_RoguelikeBuoyItemData"),
        ),
    ),
    "dict__string__bool": (
        (
            ("key", "string"), ("value", "bool"),
        ),
    ),
    "clz_Torappu_RoguelikeGridZoneModuleConsts": (
        (
            ("savageBubble", "string"), ("secretZoneDisableBuff", "string"), ("shadvrTrapIds", "[string]"),
            ("shadvrFirstDieTrapIds", "[string]"), ("shadvrAliveEventId", "string"), ("shadvrDieEventId", "string"),
            ("shadvrFinalRelicId", "string"), ("maxBannerDifficulty", "int"),
            ("focusViewBossHintStageId", "[dict__string__bool]"),
        ),
    ),
    "clz_Torappu_RoguelikeGridZoneModuleData": (
        (
            ("zoneMissionBannerData", "[dict__string__clz_Torappu_RoguelikeGridZoneMissionBannerData]"),
            ("scrapSideBarStepZeroHintBannerData", "[dict__string__clz_Torappu_RoguelikeGridZoneFocusViewHintData]"),
            ("buoyItemDatas", "[dict__string__clz_Torappu_RoguelikeBuoyItemData]"),
            ("moduleConsts", "clz_Torappu_RoguelikeGridZoneModuleConsts"),
        ),
    ),
    "dict__string__enum__Torappu_RoguelikeScrapType": (
        (
            ("key", "string"), ("value", "enum__Torappu_RoguelikeScrapType"),
        ),
    ),
    "clz_Torappu_RoguelikeScrapTypeData": (
        (
            ("type", "enum__Torappu_RoguelikeScrapType"), ("typeName", "string"), ("typeDesc", "string"),
            ("typeIconId", "string"),
        ),
    ),
    "dict__string__clz_Torappu_RoguelikeScrapTypeData": (
        (
            ("key", "string"), ("value", "clz_Torappu_RoguelikeScrapTypeData"),
        ),
    ),
    "clz_Torappu_RoguelikeScrapMoveData": (
        (
            ("count", "int"), ("range", "string"), ("rangeType", "enum__Torappu_RoguelikeMoveScrapRangeType"),
            ("node", "[string]"), ("step", "int"), ("isRandomMove", "bool"),
            ("nodeChangeTargetType", "enum__Torappu_RoguelikeEventType"), ("scrapId", "string"),
            ("scrapDesc", "string"), ("sellPrice", "int"),
        ),
    ),
    "dict__string__clz_Torappu_RoguelikeScrapMoveData": (
        (
            ("key", "string"), ("value", "clz_Torappu_RoguelikeScrapMoveData"),
        ),
    ),
    "clz_Torappu_RoguelikeScrapGoodsData": (
        (
            ("scrapId", "string"), ("scrapDesc", "string"), ("sellPrice", "int"),
        ),
    ),
    "dict__string__clz_Torappu_RoguelikeScrapGoodsData": (
        (
            ("key", "string"), ("value", "clz_Torappu_RoguelikeScrapGoodsData"),
        ),
    ),
    "clz_Torappu_RoguelikeScrapPassiveData": (
        (
            ("node", "enum__Torappu_RoguelikeEventType"), ("buffStack", "int"), ("scrapId", "string"),
            ("scrapDesc", "string"), ("sellPrice", "int"),
        ),
    ),
    "dict__string__clz_Torappu_RoguelikeScrapPassiveData": (
        (
            ("key", "string"), ("value", "clz_Torappu_RoguelikeScrapPassiveData"),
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
    "dict__string__clz_Torappu_RangeData": (
        (
            ("key", "string"), ("value", "clz_Torappu_RangeData"),
        ),
    ),
    "clz_Torappu_RoguelikeScrapModuleConsts": (
        (
            ("identifyScrapId", "string"),
        ),
    ),
    "clz_Torappu_RoguelikeScrapModuleData": (
        (
            ("scrapItemToType", "[dict__string__enum__Torappu_RoguelikeScrapType]"),
            ("scrapTypeData", "[dict__string__clz_Torappu_RoguelikeScrapTypeData]"),
            ("moveScrapData", "[dict__string__clz_Torappu_RoguelikeScrapMoveData]"),
            ("goodsScrapData", "[dict__string__clz_Torappu_RoguelikeScrapGoodsData]"),
            ("passiveScrapData", "[dict__string__clz_Torappu_RoguelikeScrapPassiveData]"),
            ("moveScrapRangeData", "[dict__string__clz_Torappu_RangeData]"),
            ("moduleConsts", "clz_Torappu_RoguelikeScrapModuleConsts"),
        ),
    ),
    "clz_Torappu_RoguelikeModule": (
        (
            ("moduleTypes", "[enum__Torappu_RoguelikeModuleType]"),
            ("sanCheck", "clz_Torappu_RoguelikeSanCheckModuleData"), ("dice", "clz_Torappu_RoguelikeDiceModuleData"),
            ("chaos", "clz_Torappu_RoguelikeChaosModuleData"),
            ("totemBuff", "clz_Torappu_RoguelikeTotemBuffModuleData"),
            ("vision", "clz_Torappu_RoguelikeVisionModuleData"),
            ("fragment", "clz_Torappu_RoguelikeFragmentModuleData"),
            ("disaster", "clz_Torappu_RoguelikeDisasterModuleData"),
            ("nodeUpgrade", "clz_Torappu_RoguelikeNodeUpgradeModuleData"),
            ("copper", "clz_Torappu_RoguelikeCopperModuleData"), ("wrath", "clz_Torappu_RoguelikeWrathModuleData"),
            ("candle", "clz_Torappu_RoguelikeCandleModuleData"), ("sky", "clz_Torappu_RoguelikeSkyModuleData"),
            ("weather", "clz_Torappu_RoguelikeWeatherModuleData"),
            ("gridZone", "clz_Torappu_RoguelikeGridZoneModuleData"),
            ("scrap", "clz_Torappu_RoguelikeScrapModuleData"),
        ),
    ),
    "dict__string__clz_Torappu_RoguelikeModule": (
        (
            ("key", "string"), ("value", "clz_Torappu_RoguelikeModule"),
        ),
    ),
    "clz_Torappu_RoguelikeTopicDisplayItem": (
        (
            ("displayType", "string"), ("displayNum", "int"),
            ("displayForm", "enum__Torappu_RoguelikeTopicDevTokenDisplayForm"), ("tokenDesc", "string"),
            ("sortId", "int"),
        ),
    ),
    "clz_Torappu_RoguelikeTopicDev": (
        (
            ("buffId", "string"), ("sortId", "int"), ("nodeType", "enum__Torappu_RoguelikeTopicDevNodeType"),
            ("nextNodeId", "[string]"), ("frontNodeId", "[string]"), ("tokenCost", "int"), ("buffName", "string"),
            ("buffIconId", "string"), ("buffTypeName", "string"),
            ("buffDisplayInfo", "[clz_Torappu_RoguelikeTopicDisplayItem]"),
        ),
    ),
    "dict__string__clz_Torappu_RoguelikeTopicDev": (
        (
            ("key", "string"), ("value", "clz_Torappu_RoguelikeTopicDev"),
        ),
    ),
    "clz_Torappu_RoguelikeTopicDevToken": (
        (
            ("sortId", "int"), ("displayForm", "enum__Torappu_RoguelikeTopicDevTokenDisplayForm"),
            ("tokenDesc", "string"),
        ),
    ),
    "dict__string__clz_Torappu_RoguelikeTopicDevToken": (
        (
            ("key", "string"), ("value", "clz_Torappu_RoguelikeTopicDevToken"),
        ),
    ),
    "clz_Torappu_RL01EndingText": (
        (
            ("summaryVariation", "string"), ("summaryFusion", "string"), ("summaryCapsule", "string"),
            ("summaryActor", "string"), ("summaryTop", "string"), ("summaryZone", "string"),
            ("summaryEnding", "string"), ("summaryDifficultyZone", "string"), ("summaryDifficultyEnding", "string"),
            ("summaryMode", "string"), ("summaryGroup", "string"), ("summarySupport", "string"),
            ("summaryNormalRecruit", "string"), ("summaryDirectRecruit", "string"),
            ("summaryFriendRecruit", "string"), ("summaryFreeRecruit", "string"), ("summaryMonthRecruit", "string"),
            ("summaryUpgrade", "string"), ("summaryCompleteEnding", "string"), ("summaryEachZone", "string"),
            ("summaryMeetSpZone", "string"), ("summaryPerfectBattle", "string"), ("summaryMeetBattle", "string"),
            ("summaryMeetEvent", "string"), ("summaryMeetShop", "string"), ("summaryMeetTreasure", "string"),
            ("summaryMeetSecretpath", "string"), ("summaryExchangeRelic", "string"), ("summaryMeetTrade", "string"),
            ("summaryBuy", "string"), ("summaryBuyWithPriceId", "string"), ("summaryInvest", "string"),
            ("summaryGet", "string"), ("summaryRelic", "string"), ("summarySafeHouse", "string"),
            ("summaryFailEnd", "string"), ("summaryStockRecruitTicket", "string"), ("summaryDuelWin", "string"),
            ("summaryDuelTie", "string"), ("summaryDuelLose", "string"), ("summaryExpeditionGo", "string"),
            ("summaryExpeditionBack", "string"),
        ),
    ),
    "clz_Torappu_RL01DifficultyExt": (
        (
            ("modeDifficulty", "enum__Torappu_RoguelikeTopicMode"), ("grade", "int"), ("buffDesc", "[string]"),
        ),
    ),
    "clz_Torappu_RL01CustomizeData": (
        (
            ("developments", "[dict__string__clz_Torappu_RoguelikeTopicDev]"),
            ("developmentTokens", "[dict__string__clz_Torappu_RoguelikeTopicDevToken]"),
            ("endingText", "clz_Torappu_RL01EndingText"), ("difficulties", "[clz_Torappu_RL01DifficultyExt]"),
        ),
    ),
    "clz_Torappu_RL02Development": (
        (
            ("buffId", "string"), ("nodeType", "enum__Torappu_RL02DevelopmentNodeType"), ("frontNodeId", "[string]"),
            ("nextNodeId", "[string]"), ("positionP", "int"), ("positionR", "int"), ("tokenCost", "int"),
            ("buffName", "string"), ("buffIconId", "string"),
            ("effectType", "enum__Torappu_RL02DevelopmentEffectType"), ("rawDesc", "string"),
            ("buffDisplayInfo", "[clz_Torappu_RoguelikeTopicDisplayItem]"), ("enrollId", "string"),
        ),
    ),
    "dict__string__clz_Torappu_RL02Development": (
        (
            ("key", "string"), ("value", "clz_Torappu_RL02Development"),
        ),
    ),
    "clz_Torappu_RL02DevRawTextBuffGroup": (
        (
            ("nodeIdList", "[string]"), ("useLevelMark", "bool"), ("groupIconId", "string"), ("useUpBreak", "bool"),
            ("sortId", "int"),
        ),
    ),
    "clz_Torappu_RL02DevelopmentLine": (
        (
            ("fromNode", "string"), ("toNode", "string"), ("fromNodeP", "int"), ("fromNodeR", "int"),
            ("toNodeP", "int"), ("toNodeR", "int"), ("enrollId", "string"),
        ),
    ),
    "clz_Torappu_RL02EndingText": (
        (
            ("summaryMutation", "string"), ("summaryDice", "string"), ("summaryDiceResultGood", "string"),
            ("summaryDiceResultNormal", "string"), ("summaryDiceResultBad", "string"),
            ("summaryDiceResultDesc", "string"), ("summaryCommuDesc", "string"), ("summaryHiddenDesc", "string"),
            ("summaryKnightDesc", "string"), ("summaryGoldDesc", "string"), ("summaryPracticeDesc", "string"),
            ("summaryCommuEmptyDesc", "string"), ("summaryCommuNotEmptyDesc", "string"),
            ("summaryHiddenPassedDesc", "string"), ("summaryHiddenNotPassedDesc", "string"),
            ("summaryKnightPassedDesc", "string"), ("summaryKnightNotPassedDesc", "string"),
            ("summaryGoldThreshold", "int"), ("summaryGoldHighDesc", "string"), ("summaryGoldLowDesc", "string"),
            ("summaryPracticeThreshold", "int"), ("summaryPracticeHighDesc", "string"),
            ("summaryPracticeLowDesc", "string"),
        ),
    ),
    "clz_Torappu_RL02DifficultyExt": (
        (
            ("modeDifficulty", "enum__Torappu_RoguelikeTopicMode"), ("grade", "int"), ("buffDesc", "[string]"),
        ),
    ),
    "clz_Torappu_RL02CustomizeData": (
        (
            ("developments", "[dict__string__clz_Torappu_RL02Development]"),
            ("developmentTokens", "[dict__string__clz_Torappu_RoguelikeTopicDevToken]"),
            ("developmentRawTextGroup", "[clz_Torappu_RL02DevRawTextBuffGroup]"),
            ("developmentLines", "[clz_Torappu_RL02DevelopmentLine]"), ("endingText", "clz_Torappu_RL02EndingText"),
            ("difficulties", "[clz_Torappu_RL02DifficultyExt]"),
        ),
    ),
    "clz_Torappu_RL03Development": (
        (
            ("buffId", "string"), ("nodeType", "enum__Torappu_RL03DevelopmentNodeType"), ("frontNodeId", "[string]"),
            ("nextNodeId", "[string]"), ("positionRow", "int"), ("positionOrder", "int"), ("tokenCost", "int"),
            ("buffName", "string"), ("buffIconId", "string"),
            ("effectType", "enum__Torappu_RL03DevelopmentEffectType"), ("rawDesc", "[string]"),
            ("buffDisplayInfo", "[clz_Torappu_RoguelikeTopicDisplayItem]"), ("groupId", "string"),
            ("enrollId", "string"),
        ),
    ),
    "dict__string__clz_Torappu_RL03Development": (
        (
            ("key", "string"), ("value", "clz_Torappu_RL03Development"),
        ),
    ),
    "clz_Torappu_RL03DevRawTextBuffGroup": (
        (
            ("nodeIdList", "[string]"), ("useLevelMark", "bool"), ("groupIconId", "string"), ("sortId", "int"),
        ),
    ),
    "clz_Torappu_RL03DevDifficultyNodePairInfo": (
        (
            ("frontNode", "string"), ("nextNode", "string"),
        ),
    ),
    "clz_Torappu_RL03DevDifficultyNodeInfo": (
        (
            ("buffId", "string"), ("nodeMap", "[clz_Torappu_RL03DevDifficultyNodePairInfo]"), ("enableGrade", "int"),
        ),
    ),
    "dict__string__clz_Torappu_RL03DevDifficultyNodeInfo": (
        (
            ("key", "string"), ("value", "clz_Torappu_RL03DevDifficultyNodeInfo"),
        ),
    ),
    "clz_Torappu_RL03EndingText": (
        (
            ("summaryGetTotem", "string"), ("summaryDemoPointUp", "string"), ("summaryDemoPointDown", "string"),
            ("summaryDemoGradeUp", "string"), ("summaryDemoGradeDown", "string"), ("summaryVisionPointUp", "string"),
            ("summaryVisionPointDown", "string"), ("summaryVisionGradeUp", "string"),
            ("summaryVisionGradeDown", "string"), ("summaryFightWin", "string"), ("summaryFightFail", "string"),
            ("summaryExchangeTotem", "string"), ("summaryUseTotem", "string"), ("summaryVisionGrade", "string"),
            ("summaryActor", "string"), ("summaryTop", "string"), ("summaryZone", "string"),
            ("summaryEnding", "string"), ("summaryDifficultyZone", "string"), ("summaryDifficultyEnding", "string"),
            ("summaryMode", "string"), ("summaryGroup", "string"), ("summarySupport", "string"),
            ("summaryNormalRecruit", "string"), ("summaryDirectRecruit", "string"),
            ("summaryFriendRecruit", "string"), ("summaryFreeRecruit", "string"), ("summaryMonthRecruit", "string"),
            ("summaryUpgrade", "string"), ("summaryCompleteEnding", "string"), ("summaryEachZone", "string"),
            ("summaryMeetSpZone", "string"), ("summaryPerfectBattle", "string"), ("summaryMeetBattle", "string"),
            ("summaryMeetEvent", "string"), ("summaryMeetShop", "string"), ("summaryMeetTreasure", "string"),
            ("summaryMeetSecretpath", "string"), ("summaryExchangeRelic", "string"), ("summaryMeetTrade", "string"),
            ("summaryBuy", "string"), ("summaryBuyWithPriceId", "string"), ("summaryInvest", "string"),
            ("summaryGet", "string"), ("summaryRelic", "string"), ("summarySafeHouse", "string"),
            ("summaryFailEnd", "string"), ("summaryStockRecruitTicket", "string"), ("summaryDuelWin", "string"),
            ("summaryDuelTie", "string"), ("summaryDuelLose", "string"), ("summaryExpeditionGo", "string"),
            ("summaryExpeditionBack", "string"),
        ),
    ),
    "clz_Torappu_RL03DifficultyExt": (
        (
            ("modeDifficulty", "enum__Torappu_RoguelikeTopicMode"), ("grade", "int"), ("totemProb", "float"),
            ("relicDevLevel", "string"), ("buffs", "[string]"), ("buffDesc", "[string]"),
        ),
    ),
    "clz_Torappu_RL03CustomizeData": (
        (
            ("developments", "[dict__string__clz_Torappu_RL03Development]"),
            ("developmentsTokens", "[dict__string__clz_Torappu_RoguelikeTopicDevToken]"),
            ("developmentRawTextGroup", "[clz_Torappu_RL03DevRawTextBuffGroup]"),
            ("developmentsDifficultyNodeInfos", "[dict__string__clz_Torappu_RL03DevDifficultyNodeInfo]"),
            ("endingText", "clz_Torappu_RL03EndingText"), ("difficulties", "[clz_Torappu_RL03DifficultyExt]"),
        ),
    ),
    "clz_Torappu_RoguelikeCommonDevelopment": (
        (
            ("buffId", "string"), ("nodeType", "enum__Torappu_RoguelikeCommonDevelopmentNodeType"),
            ("frontNodeId", "[string]"), ("nextNodeId", "[string]"), ("positionRow", "int"), ("positionOrder", "int"),
            ("tokenCost", "int"), ("buffName", "string"), ("activeIconId", "string"), ("inactiveIconId", "string"),
            ("bottomIconId", "string"), ("effectType", "enum__Torappu_RoguelikeCommonDevelopmentEffectType"),
            ("rawDesc", "[string]"), ("buffDisplayInfo", "[clz_Torappu_RoguelikeTopicDisplayItem]"),
            ("groupId", "string"), ("enrollId", "string"),
        ),
    ),
    "dict__string__clz_Torappu_RoguelikeCommonDevelopment": (
        (
            ("key", "string"), ("value", "clz_Torappu_RoguelikeCommonDevelopment"),
        ),
    ),
    "clz_Torappu_RoguelikeCommonDevRawTextBuffGroup": (
        (
            ("nodeIdList", "[string]"), ("groupIconId", "string"), ("sortId", "int"),
        ),
    ),
    "clz_Torappu_RoguelikeCommonDevDifficultyNodePairInfo": (
        (
            ("frontNodes", "[string]"), ("nextNode", "string"),
        ),
    ),
    "clz_Torappu_RoguelikeCommonDevDifficultyNodeInfo": (
        (
            ("buffId", "string"), ("nodeMap", "[clz_Torappu_RoguelikeCommonDevDifficultyNodePairInfo]"),
            ("enableGrade", "int"), ("enableDesc", "string"), ("lightId", "string"), ("decoId", "string"),
        ),
    ),
    "dict__string__clz_Torappu_RoguelikeCommonDevDifficultyNodeInfo": (
        (
            ("key", "string"), ("value", "clz_Torappu_RoguelikeCommonDevDifficultyNodeInfo"),
        ),
    ),
    "clz_Torappu_RoguelikeCommonDevelopmentData": (
        (
            ("developments", "[dict__string__clz_Torappu_RoguelikeCommonDevelopment]"),
            ("developmentsTokens", "[dict__string__clz_Torappu_RoguelikeTopicDevToken]"),
            ("developmentRawTextGroup", "[clz_Torappu_RoguelikeCommonDevRawTextBuffGroup]"),
            ("developmentsDifficultyNodeInfos", "[dict__string__clz_Torappu_RoguelikeCommonDevDifficultyNodeInfo]"),
        ),
    ),
    "clz_Torappu_RL04DifficultyExt": (
        (
            ("modeDifficulty", "enum__Torappu_RoguelikeTopicMode"), ("grade", "int"), ("leftDisasterDesc", "string"),
            ("leftOverweightDesc", "string"), ("relicDevLevel", "string"), ("weightStatusLimitDesc", "string"),
            ("buffs", "[string]"), ("buffDesc", "[string]"),
        ),
    ),
    "clz_Torappu_RL04EndingText": (
        (
            ("summaryGetFragment", "string"), ("summaryUseIdea", "string"), ("summaryUseFood", "string"),
            ("summaryDropFragment", "string"), ("summaryMeetDisaster", "string"), ("summaryLeaveDisaster", "string"),
            ("summaryEnterAlchemy", "string"), ("summaryAlchemyOthers", "string"),
            ("summaryAlchemyFragment", "string"), ("summaryWeightOverweight", "string"),
            ("summaryWeightLimit", "string"), ("summaryWeightSafe", "string"), ("summaryPermUpgrade", "string"),
            ("summaryTempUpgrade", "string"), ("summarySellFragment", "string"), ("summaryActor", "string"),
            ("summaryTop", "string"), ("summaryZone", "string"), ("summaryEnding", "string"),
            ("summaryDifficultyZone", "string"), ("summaryDifficultyEnding", "string"), ("summaryMode", "string"),
            ("summarySupport", "string"), ("summaryGroup", "string"), ("summaryNormalRecruit", "string"),
            ("summaryDirectRecruit", "string"), ("summaryFriendRecruit", "string"), ("summaryFreeRecruit", "string"),
            ("summaryMonthRecruit", "string"), ("summaryUpgrade", "string"), ("summaryCompleteEnding", "string"),
            ("summaryEachZone", "string"), ("summaryMeetSpZone", "string"), ("summaryPerfectBattle", "string"),
            ("summaryMeetBattle", "string"), ("summaryMeetEvent", "string"), ("summaryMeetShop", "string"),
            ("summaryMeetTreasure", "string"), ("summaryMeetSecretpath", "string"),
            ("summaryExchangeRelic", "string"), ("summaryMeetTrade", "string"), ("summaryBuy", "string"),
            ("summaryBuyWithPriceId", "string"), ("summaryInvest", "string"), ("summaryGet", "string"),
            ("summaryRelic", "string"), ("summarySafeHouse", "string"), ("summaryFailEnd", "string"),
            ("summaryDuelWin", "string"), ("summaryDuelTie", "string"), ("summaryDuelLose", "string"),
            ("summaryStockRecruitTicket", "string"), ("summaryExpeditionGo", "string"),
            ("summaryExpeditionBack", "string"),
        ),
    ),
    "clz_Torappu_RL04CustomizeData": (
        (
            ("commonDevelopment", "clz_Torappu_RoguelikeCommonDevelopmentData"),
            ("difficulties", "[clz_Torappu_RL04DifficultyExt]"), ("endingText", "clz_Torappu_RL04EndingText"),
        ),
    ),
    "clz_Torappu_RL05DifficultyExt": (
        (
            ("modeDifficulty", "enum__Torappu_RoguelikeTopicMode"), ("grade", "int"), ("buffs", "[string]"),
            ("buffDesc", "[string]"), ("leftWrathDesc", "string"), ("relicDevLevel", "string"),
            ("gildProbDisplay", "string"), ("skyStepDescription", "string"),
        ),
    ),
    "clz_Torappu_RL05EndingText": (
        (
            ("summaryGetCopper", "string"), ("summaryLostCopper", "string"), ("summaryDrawCopper", "string"),
            ("summaryCopperResultGood", "string"), ("summaryCopperResultBad", "string"),
            ("summaryCopperResultNormal", "string"), ("summaryCopperCheckSuccess", "string"),
            ("summaryCopperCheckFail", "string"), ("summaryCopperCheckNormal", "string"),
            ("summaryMeetWrath", "string"), ("summaryExpeditionGoEndingFour", "string"),
            ("summaryExpeditionBackEndingFour", "string"), ("summaryExpeditionBackCandle", "string"),
            ("summaryExpeditionGoEnding", "string"), ("summaryExpeditionBackEnding", "string"),
            ("summaryHoldCandle", "string"), ("summaryHoldCandleRecruit", "string"),
            ("summaryHoldCandleUpgrade", "string"), ("summaryExpeditionEndingFourToFive", "string"),
            ("summaryExchangeSpZoneGet", "string"), ("summaryMeetShopSpZone", "string"),
            ("summaryBattleFailSpZone", "string"), ("summaryMeetEventLock", "string"),
            ("summaryTreasureSpZone", "string"), ("summaryMeetExchangeSpZone", "string"),
            ("summaryMeetTradeSpZone", "string"), ("summaryActor", "string"), ("summaryTop", "string"),
            ("summaryZone", "string"), ("summaryEnding", "string"), ("summaryDifficultyZone", "string"),
            ("summaryDifficultyEnding", "string"), ("summaryMode", "string"), ("summarySupport", "string"),
            ("summaryGroup", "string"), ("summaryNormalRecruit", "string"), ("summaryDirectRecruit", "string"),
            ("summaryFriendRecruit", "string"), ("summaryFreeRecruit", "string"), ("summaryMonthRecruit", "string"),
            ("summaryUpgrade", "string"), ("summaryCompleteEnding", "string"), ("summaryEachZone", "string"),
            ("summaryMeetSpZone", "string"), ("summaryPerfectBattle", "string"), ("summaryMeetBattle", "string"),
            ("summaryMeetEvent", "string"), ("summaryMeetShop", "string"), ("summaryMeetTreasure", "string"),
            ("summaryMeetSecretpath", "string"), ("summaryExchangeRelic", "string"), ("summaryMeetTrade", "string"),
            ("summaryBuy", "string"), ("summaryBuyWithPriceId", "string"), ("summaryInvest", "string"),
            ("summaryGet", "string"), ("summaryRelic", "string"), ("summarySafeHouse", "string"),
            ("summaryFailEnd", "string"), ("summaryStockRecruitTicket", "string"), ("summaryDuelWin", "string"),
            ("summaryDuelTie", "string"), ("summaryDuelLose", "string"), ("summaryExpeditionGo", "string"),
            ("summaryExpeditionBack", "string"),
        ),
    ),
    "clz_Torappu_RL05CustomizeData": (
        (
            ("commonDevelopment", "clz_Torappu_RoguelikeCommonDevelopmentData"),
            ("difficulties", "[clz_Torappu_RL05DifficultyExt]"),
            ("specialShopDialog", "clz_Torappu_RoguelikeGameShopDialogData"),
            ("endingText", "clz_Torappu_RL05EndingText"),
        ),
    ),
    "clz_Torappu_RL06DifficultyExt": (
        (
            ("modeDifficulty", "enum__Torappu_RoguelikeTopicMode"), ("grade", "int"), ("buffs", "[string]"),
            ("buffDesc", "[string]"), ("leftWeatherDesc", "string"), ("relicDevLevel", "string"),
        ),
    ),
    "clz_Torappu_RL06EndingText": (
        (
            ("summaryScrapGot", "string"), ("summaryScrapSold", "string"), ("summaryScrapLost", "string"),
            ("summaryScrapMove", "string"), ("summaryScrapBuff", "string"), ("summaryScrapLegacy", "string"),
            ("summaryMeetWeather", "string"), ("summaryWeatherClear", "string"), ("summaryBubbleBandit", "string"),
            ("summaryBubbleTreasure", "string"), ("summaryBubbleEvent", "string"), ("summarySavageCamp", "string"),
            ("summaryScrapShop", "string"), ("summaryScrapShopBuy", "string"), ("summaryScrapShopIdentify", "string"),
            ("summaryDoor", "string"), ("summaryTreeHole", "string"), ("summaryEvacuate", "string"),
            ("summaryEmployCamp", "string"), ("summaryEmployRecruit", "string"), ("summaryMercenaryLeave", "string"),
            ("summaryEncounterBattleWin", "string"), ("summaryEncounterBattleLose", "string"),
            ("summaryExchangeScrap", "string"), ("summaryExpeditionGoEnding", "string"),
            ("summaryExpeditionBackEnding", "string"), ("summaryActor", "string"), ("summaryTop", "string"),
            ("summaryZone", "string"), ("summaryEnding", "string"), ("summaryDifficultyZone", "string"),
            ("summaryDifficultyEnding", "string"), ("summaryMode", "string"), ("summarySupport", "string"),
            ("summaryGroup", "string"), ("summaryNormalRecruit", "string"), ("summaryDirectRecruit", "string"),
            ("summaryFriendRecruit", "string"), ("summaryFreeRecruit", "string"), ("summaryMonthRecruit", "string"),
            ("summaryUpgrade", "string"), ("summaryCompleteEnding", "string"), ("summaryEachZone", "string"),
            ("summaryMeetSpZone", "string"), ("summaryPerfectBattle", "string"), ("summaryMeetBattle", "string"),
            ("summaryMeetEvent", "string"), ("summaryMeetShop", "string"), ("summaryMeetTreasure", "string"),
            ("summaryMeetSecretpath", "string"), ("summaryExchangeRelic", "string"), ("summaryMeetTrade", "string"),
            ("summaryBuy", "string"), ("summaryBuyWithPriceId", "string"), ("summaryInvest", "string"),
            ("summaryGet", "string"), ("summaryRelic", "string"), ("summarySafeHouse", "string"),
            ("summaryFailEnd", "string"), ("summaryStockRecruitTicket", "string"), ("summaryDuelWin", "string"),
            ("summaryDuelTie", "string"), ("summaryDuelLose", "string"), ("summaryExpeditionGo", "string"),
            ("summaryExpeditionBack", "string"),
        ),
    ),
    "clz_Torappu_RL06CustomizeData": (
        (
            ("commonDevelopment", "clz_Torappu_RoguelikeCommonDevelopmentData"),
            ("difficulties", "[clz_Torappu_RL06DifficultyExt]"), ("endingText", "clz_Torappu_RL06EndingText"),
            ("scrapShopDialogData", "clz_Torappu_RoguelikeGameShopDialogData"),
            ("employShopDialogData", "clz_Torappu_RoguelikeGameShopDialogData"),
        ),
    ),
    "clz_Torappu_RoguelikeTopicCustomizeData": (
        (
            ("rogue_1", "clz_Torappu_RL01CustomizeData"), ("rogue_2", "clz_Torappu_RL02CustomizeData"),
            ("rogue_3", "clz_Torappu_RL03CustomizeData"), ("rogue_4", "clz_Torappu_RL04CustomizeData"),
            ("rogue_5", "clz_Torappu_RL05CustomizeData"), ("rogue_6", "clz_Torappu_RL06CustomizeData"),
        ),
    ),
    "clz_Torappu_RoguelikeTopicTable": (
        (
            ("topics", "[dict__string__clz_Torappu_RoguelikeTopicBasicData]"),
            ("constant", "clz_Torappu_RoguelikeTopicConst"),
            ("details", "[dict__string__clz_Torappu_RoguelikeTopicDetail]"),
            ("modules", "[dict__string__clz_Torappu_RoguelikeModule]"),
            ("customizeData", "clz_Torappu_RoguelikeTopicCustomizeData"),
        ),
    ),
    "clz_Torappu_Audio_Middleware_Data_BGMBank": (
        (
            ("intro", "string"), ("loop", "string"), ("volume", "float"), ("crossfade", "float"), ("delay", "float"),
            ("fadeStyleId", "string"), ("name", "string"),
        ),
    ),
    "clz_Torappu_Audio_Middleware_Data_SoundFXBank_SoundFX": (
        (
            ("asset", "string"), ("weight", "float"), ("important", "bool"), ("is2D", "bool"), ("delay", "float"),
            ("minPitch", "float"), ("maxPitch", "float"), ("minVolume", "float"), ("maxVolume", "float"),
            ("ignoreTimeScale", "bool"),
        ),
    ),
    "clz_Torappu_Audio_MixerDesc": (
        (
            ("category", "enum__Torappu_Audio_MixerDesc_Category"), ("customGroup", "string"), ("important", "bool"),
        ),
    ),
    "clz_Torappu_Audio_Middleware_Data_SoundFXBank": (
        (
            ("sounds", "[clz_Torappu_Audio_Middleware_Data_SoundFXBank_SoundFX]"), ("maxSoundAllowed", "int"),
            ("popOldest", "bool"), ("customMixerGroup", "string"), ("loop", "bool"), ("name", "string"),
            ("mixerDesc", "clz_Torappu_Audio_MixerDesc"),
        ),
    ),
    "clz_Torappu_Audio_Middleware_Data_SoundFXCtrlBank": (
        (
            ("targetBank", "string"), ("ctrlStop", "bool"), ("ctrlStopFadetime", "float"), ("name", "string"),
        ),
    ),
    "clz_Torappu_Audio_Middleware_Data_SnapshotBank": (
        (
            ("targetSnapshot", "string"), ("hookSoundFxBank", "string"), ("delay", "float"), ("duration", "float"),
            ("name", "string"),
        ),
    ),
    "clz_Torappu_BattleVoiceOption": (
        (
            ("voiceType", "enum__Torappu_BattleVoiceOption_BattleVoiceType"), ("priority", "int"),
            ("overlapIfSamePriority", "bool"), ("cooldown", "float"), ("delay", "float"),
        ),
    ),
    "clz_Torappu_BattleVoiceData": (
        (
            ("crossfade", "float"), ("minTimeDeltaForEnemyEncounter", "float"),
            ("minSpCostForImportantPassiveSkill", "int"), ("voiceTypeOptions", "[clz_Torappu_BattleVoiceOption]"),
        ),
    ),
    "clz_Torappu_Audio_Middleware_Data_MusicData": (
        (
            ("id", "string"), ("name", "string"), ("bank", "string"),
        ),
    ),
    "clz_Torappu_Audio_Middleware_Data_DuckingData": (
        (
            ("bank", "string"), ("volume", "float"), ("fadeTime", "float"), ("delay", "float"),
            ("fadeStyleId", "string"),
        ),
    ),
    "clz_Torappu_Audio_Middleware_Data_FadeStyleData": (
        (
            ("styleName", "string"), ("fadeinTime", "float"), ("fadeoutTime", "float"),
            ("fadeinType", "enum__Torappu_Audio_Middleware_Data_AudioFadeType"),
            ("fadeoutType", "enum__Torappu_Audio_Middleware_Data_AudioFadeType"),
        ),
    ),
    "dict__enum__Torappu_VoiceLangType__string": (
        (
            ("key", "enum__Torappu_VoiceLangType"), ("value", "string"),
        ),
    ),
    "dict__string__list_dict__enum__Torappu_VoiceLangType__string": (
        (
            ("key", "string"), ("value", "[dict__enum__Torappu_VoiceLangType__string]"),
        ),
    ),
    "dict__string__list_dict__string__list_dict__enum__Torappu_VoiceLangType__string": (
        (
            ("key", "string"), ("value", "[dict__string__list_dict__enum__Torappu_VoiceLangType__string]"),
        ),
    ),
    "clz_Torappu_Audio_Middleware_Data_TorappuAudioData": (
        (
            ("bgmBanks", "[clz_Torappu_Audio_Middleware_Data_BGMBank]"),
            ("soundFXBanks", "[clz_Torappu_Audio_Middleware_Data_SoundFXBank]"),
            ("soundFXCtrlBanks", "[clz_Torappu_Audio_Middleware_Data_SoundFXCtrlBank]"),
            ("snapshotBanks", "[clz_Torappu_Audio_Middleware_Data_SnapshotBank]"),
            ("battleVoice", "clz_Torappu_BattleVoiceData"),
            ("musics", "[clz_Torappu_Audio_Middleware_Data_MusicData]"),
            ("duckings", "[clz_Torappu_Audio_Middleware_Data_DuckingData]"),
            ("fadeStyles", "[clz_Torappu_Audio_Middleware_Data_FadeStyleData]"),
            ("soundFxVoiceLang", "[dict__string__list_dict__string__list_dict__enum__Torappu_VoiceLangType__string]"),
            ("bankAlias", "[dict__string__string]"),
        ),
    ),
}

# enum name -> distinct (base type, ((member, value), ...)) layouts
ENUMS = {
    "enum__Torappu_RoguelikeModuleType": (
        ("int", (
            ("NONE", 0), ("SANCHECK", 1), ("DICE", 2), ("CHAOS", 3), ("TOTEMBUFF", 4), ("VISION", 5), ("FRAGMENT", 6),
            ("DISASTER", 7), ("NODE_UPGRADE", 8), ("COPPER", 9), ("WRATH", 10), ("CANDLE", 11), ("SKY", 12),
            ("GRID_ZONE", 13), ("WEATHER", 14), ("SCRAP", 15),
        )),
    ),
    "enum__Torappu_RoguelikeMonthChatTrigType": (
        ("int", (
            ("NONE", 0), ("TRANSITING", 1), ("DUNGEON", 2),
        )),
    ),
    "enum__Torappu_RoguelikeCharState": (
        ("int", (
            ("NORMAL", 0), ("UPGRADE", 1), ("UPGRADE_BUFF", 2), ("UPGRADE_BONUS", 3), ("FREE", 4), ("ASSIST", 5),
            ("THIRD", 6), ("MONTHLY", 7), ("THIRD_LOW", 8), ("MERCENARY", 9),
        )),
    ),
    "enum__Torappu_RoguelikeEnrollType": (
        ("int", (
            ("DLC", 0), ("REVIEW", 1),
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
    "enum__Torappu_RoguelikeGameMonthTaskClass": (
        ("int", (
            ("NONE", 0), ("C", 1), ("B", 2), ("A", 3),
        )),
    ),
    "enum__Torappu_RoguelikeTopicMode": (
        ("int", (
            ("NONE", 0), ("EASY", 1), ("NORMAL", 2), ("HARD", 3), ("NORML_END", 4), ("MONTH_TEAM", 5),
            ("CHALLENGE", 6),
        )),
    ),
    "enum__Torappu_RoguelikeTopicDifficultyWarningType": (
        ("int", (
            ("NONE", 0), ("NORMAL", 1), ("HARD", 2),
        )),
    ),
    "enum__Torappu_RoguelikeTopicBankRewardType": (
        ("int", (
            ("NONE", 0), ("UNLOCK_ITEM", 1), ("ADD_SHOP_POS", 2), ("UNLOCK_WITHDRAW", 3), ("UNLOCK_SHOP_BATTLE", 4),
            ("UNLOCK_SHOP_REFRESH", 5),
        )),
    ),
    "enum__Torappu_ActArchiveTotemType": (
        ("int", (
            ("LOCATION", 0), ("EFFECT", 1), ("AFFIX", 2),
        )),
    ),
    "enum__Torappu_ActArchiveCopperType": (
        ("int", (
            ("LUCK", 1), ("COPPER", 2), ("GILD", 3), ("ERR_ZERO", 0),
        )),
    ),
    "enum__Torappu_RoguelikeCopperType": (
        ("int", (
            ("NONE", 0), ("BLANK", 1), ("FIGHT", 2), ("RESOURCE", 3), ("UNSOUND", 4), ("TREASURE", 5), ("SPECIAL", 6),
        )),
    ),
    "enum__Torappu_RoguelikeCopperLuckyLevel": (
        ("int", (
            ("NONE", 0), ("HIGH", 1), ("MID", 2), ("LOW", 3),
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
    "enum__Torappu_EvolvePhase": (
        ("int", (
            ("PHASE_0", 0), ("PHASE_1", 1), ("PHASE_2", 2), ("PHASE_3", 3), ("E_NUM", 4),
        )),
    ),
    "enum__Torappu_LevelData_Difficulty": (
        ("int", (
            ("NONE", 0), ("NORMAL", 1), ("FOUR_STAR", 2), ("EASY", 4), ("SIX_STAR", 8), ("ALL", 15),
        )),
    ),
    "enum__Torappu_ProfessionCategory": (
        ("int", (
            ("NONE", 0), ("WARRIOR", 1), ("SNIPER", 2), ("TANK", 4), ("MEDIC", 8), ("SUPPORT", 16), ("CASTER", 32),
            ("SPECIAL", 64), ("TOKEN", 128), ("TRAP", 256), ("PIONEER", 512),
        )),
    ),
    "enum__Torappu_RarityRankMask": (
        ("int", (
            ("NONE", 0), ("TIER_1", 1), ("TIER_2", 2), ("TIER_3", 4), ("TIER_4", 8), ("TIER_5", 16), ("TIER_6", 32),
            ("ALL", 63),
        )),
    ),
    "enum__Torappu_ProfessionID": (
        ("int", (
            ("WARRIOR", 0), ("SNIPER", 1), ("TANK", 2), ("MEDIC", 3), ("SUPPORT", 4), ("CASTER", 5), ("SPECIAL", 6),
            ("PIONEER", 9), ("TOKEN", 7), ("TRAP", 8),
        )),
    ),
    "enum__Torappu_RarityRank": (
        ("int", (
            ("TIER_1", 0), ("TIER_2", 1), ("TIER_3", 2), ("TIER_4", 3), ("TIER_5", 4), ("TIER_6", 5), ("E_NUM", 6),
        )),
    ),
    "enum__Torappu_CustomTicketType": (
        ("int", (
            ("NONE", 0), ("PURIFY", 1), ("GET_CANDLE", 2),
        )),
    ),
    "enum__Torappu_RoguelikeGameRelicCheckType": (
        ("int", (
            ("NONE", 0), ("PROFESSION", 1), ("SUB_PROFESSION", 2), ("UPGRADE", 3),
        )),
    ),
    "enum__Torappu_RoguelikeGameChoiceType": (
        ("int", (
            ("NONE", 0), ("LEAVE", 1), ("NEXT", 2), ("NEXT_PROB", 3), ("TRADE", 4), ("TRADE_PROB", 5),
            ("SACRIFICE", 6), ("TELEPORT", 7), ("EXPEDITION", 8), ("WISH", 9), ("TRADE_PROB_SHOW", 10),
            ("SACRIFICE_TOTEM", 11), ("WISH_ALL", 12), ("KILL", 13), ("USE_STASHED_TICKET", 14),
            ("EXPEDITION_ALL", 15), ("EXPEDITION_RETURN_ALL", 16), ("PACIFY_WRATH", 17), ("GILD_COPPER", 18),
            ("ITEM_REROLL", 19), ("ITEM_TOP_UP", 20), ("GILD_COPPER_ALL", 21), ("JUMP_PROB", 22), ("JUMP", 23),
            ("ZONE_END", 24), ("MOVE", 25), ("VISION", 26), ("SCRAP_PAY_SHOW", 27),
        )),
    ),
    "enum__Torappu_RoguelikeChoiceLeftDecoType": (
        ("int", (
            ("NONE", 0), ("TASK", 1), ("TASK_REWARD", 2), ("DICE", 3), ("VISION", 4),
        )),
    ),
    "enum__Torappu_RoguelikeChoiceDisplayType": (
        ("int", (
            ("NONE", 0), ("NORMAL", 1), ("ITEM", 2), ("TASK", 3),
        )),
    ),
    "enum__Torappu_RoguelikeChoiceHintType": (
        ("int", (
            ("NONE", 0), ("ITEM", 1), ("CANDLED_CHAR", 2), ("GUIDED_CHAR", 3), ("SACRIFICE", 4),
            ("SACRIFICE_TOTEM", 5), ("SACRIFICE_SCRAP", 6), ("EXPEDITION", 7), ("CANDLE", 8), ("GUIDED", 9),
            ("HP", 10), ("VISION", 11), ("STASHED_RECRUIT", 12), ("SEED_COST", 13), ("ITEM_COST", 14), ("CHAOS", 15),
            ("FRAGMENT", 16), ("SP_ZONE_AP", 17), ("COPPER_LUCK", 18), ("AP_LEFT", 19),
        )),
    ),
    "enum__Torappu_RoguelikeEventType": (
        ("int", (
            ("NONE", 0), ("BATTLE_NORMAL", 1), ("BATTLE_ELITE", 2), ("BATTLE_BOSS", 4), ("SHOP", 8), ("REST", 16),
            ("INCIDENT", 32), ("TREASURE", 64), ("ENTERTAINMENT", 128), ("UNKNOWN", 256), ("WISH", 512),
            ("SACRIFICE", 1024), ("EXPEDITION", 2048), ("BATTLE_SHOP", 4096), ("PORTAL", 8192), ("MISSION", 16384),
            ("STORY", 32768), ("STORY_HIDDEN", 65536), ("ALCHEMY", 131072), ("DUEL", 262144),
            ("STASHED_RECRUIT", 524288), ("SPECIAL_ZONE", 1048576), ("SCRAP_SHOP", 2097152), ("DOOR", 4194304),
            ("FINAL", 8388608), ("EVACUATE", 16777216), ("EMPLOY", 33554432), ("LIGHT", 67108864),
            ("BATTLE_SAVAGE", 134217728), ("EMPTY", 268435456), ("BATTLES", 134217735), ("CHOICES", 27127536),
            ("EVENTS", 402521848), ("ALL", 536739583),
        )),
    ),
    "enum__Torappu_RoguelikeGameVariationType": (
        ("int", (
            ("NONE", 0), ("MAP", 1), ("RES", 2), ("BAT", 3),
        )),
    ),
    "enum__Torappu_RoguelikeGameCharBuffType": (
        ("int", (
            ("NONE", 0), ("MUTATION", 1), ("EVOLUTION", 2), ("FROM_RELIC", 3),
        )),
    ),
    "enum__Torappu_RoguelikeTaskRarity": (
        ("int", (
            ("NORMAL", 0), ("RARE", 1), ("SUPER_RARE", 2),
        )),
    ),
    "enum__Torappu_RoguelikeBankRewardCountType": (
        ("int", (
            ("HIGHEST_RECORD", 0), ("TOTAL_SUM", 1),
        )),
    ),
    "enum__Torappu_RoguelikeRewardExDropTagSrcType": (
        ("int", (
            ("NONE", 0), ("TREASURE", 1), ("TOTEM", 2), ("EXPLORE_TOOL", 3), ("COPPER", 4), ("EVIL_TEMPLE", 5),
            ("TREASURE_MAP", 6), ("LOOP_CHIP", 7), ("STEP", 8), ("GREED", 9), ("GOLDEN_AGE", 10),
            ("ADVENTURER_EXTRA", 11),
        )),
    ),
    "enum__Torappu_TipData_Category": (
        ("int", (
            ("NONE", 0), ("BATTLE", 1), ("UI", 2), ("BUILDING", 4), ("GACHA", 8), ("MISC", 16), ("ALL", 31),
        )),
    ),
    "enum__Torappu_RoguelikeGameItemType": (
        ("int", (
            ("NONE", 0), ("HP", 1), ("HPMAX", 2), ("GOLD", 3), ("POPULATION", 4), ("EXP", 5), ("SQUAD_CAPACITY", 6),
            ("RECRUIT_TICKET", 7), ("UPGRADE_TICKET", 8), ("RELIC", 9), ("BP_POINT", 10), ("GROW_POINT", 11),
            ("BAND", 12), ("ACTIVE_TOOL", 13), ("CAPSULE", 14), ("POOL", 15), ("RL_BP", 16), ("RL_GP", 17),
            ("KEY_POINT", 18), ("SAN_POINT", 19), ("DICE_POINT", 20), ("DICE_TYPE", 21), ("SHIELD", 22),
            ("LOCKED_TREASURE", 23), ("CUSTOM_TICKET", 24), ("TOTEM", 25), ("TOTEM_EFFECT", 26), ("FEATURE", 27),
            ("VISION", 28), ("CHAOS", 29), ("CHAOS_PURIFY", 30), ("CHAOS_LEVEL", 31), ("EXPLORE_TOOL", 32),
            ("FRAGMENT", 33), ("MAX_WEIGHT", 34), ("DISASTER", 35), ("DISASTER_TYPE", 36), ("ABSTRACT_DISASTER", 37),
            ("PILL", 38), ("BIGPILL", 39), ("COPPER", 40), ("COPPER_BUFF", 41), ("DIVINATION_KIT", 42), ("WRATH", 43),
            ("SPECIAL_ZONE_AP", 44), ("COPPER_DRAW_NUM", 45), ("STASH_RECRUIT_LIMIT", 46), ("NODE_BUOY", 47),
            ("SCRAP", 48), ("LEGACY", 49), ("CHARACTER", 50),
        )),
    ),
    "enum__Torappu_RoguelikeGameItemSubType": (
        ("int", (
            ("NONE", 0), ("CURSE", 1), ("TEMP_TICKET", 2), ("TOTEM_UPPER", 4), ("TOTEM_LOWER", 8), ("SECRET", 16),
            ("SINGLE_RAND_FREE", 32), ("RED_CAPSULE", 64),
        )),
    ),
    "enum__Torappu_RoguelikeGameItemRarity": (
        ("int", (
            ("NONE", 0), ("BORN", 1), ("NORMAL", 2), ("RARE", 3), ("SUPER_RARE", 4),
        )),
    ),
    "enum__Torappu_RoguelikeEndingDetailText_Type": (
        ("int", (
            ("SHOW_CHOICE", 0), ("SHOW_RELIC", 1), ("SHOW_CAPSULE", 2), ("SHOW_ACTIVE_TOOL", 3),
            ("SHOW_ACCELERATE_CHAR", 4), ("SHOW_NORMAL_RECRUIT", 5), ("SHOW_DIRECT_RECRUIT", 6),
            ("SHOW_FRIEND_RECRUIT", 7), ("SHOW_FREE_RECRUIT", 8), ("BUY", 9), ("INVEST", 10), ("SHOW_STAGE", 11),
            ("SHOW_CONST", 12), ("SUM", 13), ("SHOW_BOSS_END", 14), ("SHOW_BATTLE", 15),
        )),
    ),
    "enum__Torappu_RoguelikeExpStyleConfigParam": (
        ("int", (
            ("BATTLE_END_HP_LOSE_TEXT", 0),
        )),
    ),
    "enum__Torappu_RoguelikeActivityType": (
        ("int", (
            ("NONE", 0), ("SEED_MODE", 1),
        )),
    ),
    "enum__Torappu_SanEffectRank": (
        ("int", (
            ("SAN_EFFECT_0", 0), ("SAN_EFFECT_1", 1), ("SAN_EFFECT_2", 2), ("SAN_EFFECT_3", 3),
        )),
    ),
    "enum__Torappu_DiceResultClass": (
        ("int", (
            ("VERYBAD", 0), ("BAD", 1), ("NORMAL", 2), ("GOOD", 3), ("GREAT", 4), ("BEST", 4),
        )),
    ),
    "enum__Torappu_DiceResultShowType": (
        ("int", (
            ("RAW_TEXT", 0), ("MUTATION", 1), ("VIRTUE", 2),
        )),
    ),
    "enum__Torappu_ChaosEffectRank": (
        ("int", (
            ("CHAOS_EFFECT_0", 0), ("CHAOS_EFFECT_1", 1), ("CHAOS_EFFECT_2", 2),
        )),
    ),
    "enum__Torappu_RoguelikeTotemColorType": (
        ("int", (
            ("NONE", 0), ("RED", 1), ("GREEN", 2), ("BLUE", 3), ("ALL", 4),
        )),
    ),
    "enum__Torappu_RoguelikeTotemPosType": (
        ("int", (
            ("LOCATION", 0), ("EFFECT", 1),
        )),
    ),
    "enum__Torappu_RoguelikeTotemBlurNodeType": (
        ("int", (
            ("NONE", 0), ("BATTLE", 1), ("NO_BATTLE", 2),
        )),
    ),
    "enum__Torappu_RoguelikeVisionModuleData_VisionChoiceCheckType": (
        ("int", (
            ("LOWER", 0), ("UPPER", 1),
        )),
    ),
    "enum__Torappu_RoguelikeFragmentType": (
        ("int", (
            ("NONE", 0), ("INSPIRATION", 1), ("WISH", 2), ("IDEA", 3),
        )),
    ),
    "enum__Torappu_AlchemyPoolRarityType": (
        ("int", (
            ("NONE", -1), ("NORMAL", 0), ("RARE", 1), ("SUPER_RARE", 2),
        )),
    ),
    "enum__Torappu_RoguelikeCopperBuffType": (
        ("int", (
            ("NONE", 0), ("REFRESH", 1), ("MOVE", 2),
        )),
    ),
    "enum__Torappu_RoguelikeCopperDivineType": (
        ("int", (
            ("NONE", 0), ("DIVINE", 1), ("EVENT", 2),
        )),
    ),
    "enum__Torappu_RoguelikeCopperDivineResultType": (
        ("int", (
            ("NONE", 0), ("GOOD", 1), ("NORMAL", 2), ("BAD", 3),
        )),
    ),
    "enum__Torappu_RoguelikeSkyZoneNodeType": (
        ("int", (
            ("NONE", 0), ("ORIGIN", 1), ("BATTLE", 2), ("TRIAL_GATE", 4), ("INCIDENT", 8), ("TREASURE", 16),
            ("SHOP", 32), ("SACRIFICE", 64), ("ENTERTAINMENT", 128), ("MARKET", 256), ("BATTLE_HARD", 512),
            ("INCIDENT_BOSS", 1024), ("INCIDENT_BOSS_ONLY", 2048), ("CHOICES", 3548), ("BATTLES", 514),
        )),
    ),
    "enum__Torappu_RoguelikeScrapType": (
        ("int", (
            ("ERROR", -1), ("NONE", 0), ("MOVE", 1), ("GOODS", 2), ("PASSIVE", 3),
        )),
    ),
    "enum__Torappu_RoguelikeMoveScrapRangeType": (
        ("int", (
            ("RANGE", 0), ("FULL_MAP", 1), ("FULL_ROW_COL", 2),
        )),
    ),
    "enum__Torappu_SharedConsts_Direction": (
        ("int", (
            ("UP", 0), ("RIGHT", 1), ("DOWN", 2), ("LEFT", 3), ("E_NUM", 4), ("INVALID", 4),
        )),
    ),
    "enum__Torappu_RoguelikeTopicDevNodeType": (
        ("int", (
            ("BRANCH", 0), ("KEY", 1), ("NONE", 10),
        )),
    ),
    "enum__Torappu_RoguelikeTopicDevTokenDisplayForm": (
        ("int", (
            ("ABSOLUTE_VAL", 0), ("PERCENTAGE", 1),
        )),
    ),
    "enum__Torappu_RL02DevelopmentNodeType": (
        ("int", (
            ("NONE", 0), ("SMALL", 1), ("NORMAL", 2), ("LARGE_RHODES", 3), ("LARGE_ABYSSAL", 4), ("LARGE_IBERIA", 5),
        )),
    ),
    "enum__Torappu_RL02DevelopmentEffectType": (
        ("int", (
            ("BUFF", 0), ("RAW_TEXT_EFFECT", 1), ("RAW_TEXT_BAND", 2), ("NONE", 10),
        )),
    ),
    "enum__Torappu_RL03DevelopmentNodeType": (
        ("int", (
            ("NONE", 0), ("NORMAL", 1), ("KEY", 2), ("DIFFICULTY", 3),
        )),
    ),
    "enum__Torappu_RL03DevelopmentEffectType": (
        ("int", (
            ("BUFF", 0), ("RAW_TEXT_EFFECT", 1), ("RAW_TEXT_BAND", 2),
        )),
    ),
    "enum__Torappu_RoguelikeCommonDevelopmentNodeType": (
        ("int", (
            ("NONE", 0), ("NORMAL", 1), ("KEY", 2), ("DIFFICULTY", 3),
        )),
    ),
    "enum__Torappu_RoguelikeCommonDevelopmentEffectType": (
        ("int", (
            ("BUFF", 0), ("RAW_TEXT_EFFECT", 1), ("RAW_TEXT_BAND", 2),
        )),
    ),
    "enum__Torappu_Audio_MixerDesc_Category": (
        ("int", (
            ("CUSTOM", 0), ("FX_UI", 1), ("FX_BATTLE", 2), ("MUSIC", 3), ("VOICE", 4), ("MASTER", 5),
        )),
    ),
    "enum__Torappu_BattleVoiceOption_BattleVoiceType": (
        ("int", (
            ("BATTLE_START", 0), ("ENCOUNTER_ENEMY", 1), ("PLACE_CHAR", 2), ("FOCUS_CHAR", 3), ("SKILL_ACTIVE", 4),
            ("SKILL_PASSIVE_IMP", 5), ("SKILL_PASSIVE_NOR", 6), ("NORMAL_ATTACK", 7), ("E_NUM", 8),
        )),
    ),
    "enum__Torappu_Audio_Middleware_Data_AudioFadeType": (
        ("int", (
            ("LINEAR", 0), ("CONCAVE", 1),
        )),
    ),
    "enum__Torappu_VoiceLangType": (
        ("int", (
            ("NONE", 0), ("JP", 1), ("CN_MANDARIN", 2), ("EN", 3), ("KR", 4), ("CN_TOPOLECT", 5), ("LINKAGE", 6),
            ("ITA", 7), ("GER", 8), ("RUS", 9), ("FRE", 10), ("SPA", 11),
        )),
    ),
}

# revision -> logical table -> (root table, {table name: TABLES variant}, {enum name: ENUMS variant})
LAYOUTS = {
    "f05471a": {
        "roguelike_topic": (
            "clz_Torappu_RoguelikeTopicTable",
            {
                "clz_Torappu_RoguelikeTopicBasicData_HomeEntryDisplayData": 0, "clz_Torappu_RoguelikeTopicConfig": 0,
                "clz_Torappu_RoguelikeTopicBasicData": 0, "dict__string__clz_Torappu_RoguelikeTopicBasicData": 0,
                "clz_Torappu_RoguelikeTopicConst_PredefinedChar": 0,
                "dict__string__clz_Torappu_RoguelikeTopicConst_PredefinedChar": 0,
                "clz_Torappu_RoguelikeTopicConst": 0, "clz_Torappu_RoguelikeTopicUpdate": 0,
                "clz_Torappu_RoguelikeTopicEnroll": 0, "dict__string__clz_Torappu_RoguelikeTopicEnroll": 0,
                "clz_Torappu_RoguelikeTopicBP": 0, "clz_Torappu_RoguelikeTopicMilestoneUpdateData": 0,
                "clz_Torappu_ItemBundle": 0, "clz_Torappu_RoguelikeTopicBPGrandPrize": 0,
                "clz_Torappu_RoguelikeTopicMonthMission": 0, "clz_Torappu_RoguelikeTopicMonthSquadTeamChar": 0,
                "clz_Torappu_RoguelikeTopicMonthSquad": 0, "dict__string__clz_Torappu_RoguelikeTopicMonthSquad": 0,
                "clz_Torappu_RoguelikeTopicChallengeTask": 0,
                "dict__string__clz_Torappu_RoguelikeTopicChallengeTask": 0, "clz_Torappu_RoguelikeTopicChallenge": 0,
                "dict__string__clz_Torappu_RoguelikeTopicChallenge": 0,
                "clz_Torappu_RoguelikeTopicDifficulty_RuleDescReplacement": 0,
                "clz_Torappu_RoguelikeTopicDifficulty": 0, "clz_Torappu_RoguelikeTopicBankReward": 0,
                "clz_Torappu_ActArchiveRelicItemData": 0, "dict__string__clz_Torappu_ActArchiveRelicItemData": 0,
                "clz_Torappu_ActArchiveRelicData": 0, "clz_Torappu_ActArchiveCapsuleItemData": 0,
                "dict__string__clz_Torappu_ActArchiveCapsuleItemData": 0, "clz_Torappu_ActArchiveCapsuleData": 0,
                "clz_Torappu_ActArchiveTrapItemData": 0, "dict__string__clz_Torappu_ActArchiveTrapItemData": 0,
                "clz_Torappu_ActArchiveTrapData": 0, "clz_Torappu_ActArchiveChatItemData": 0,
                "clz_Torappu_ActArchiveChatGroupData": 0, "dict__string__clz_Torappu_ActArchiveChatGroupData": 0,
                "clz_Torappu_ActArchiveChatData": 0, "clz_Torappu_ActArchiveEndbookItemData": 0,
                "clz_Torappu_ActArchiveEndbookGroupData": 0,
                "dict__string__clz_Torappu_ActArchiveEndbookGroupData": 0, "clz_Torappu_ActArchiveEndbookData": 0,
                "clz_Torappu_ActArchiveBuffItemData": 0, "dict__string__clz_Torappu_ActArchiveBuffItemData": 0,
                "clz_Torappu_ActArchiveBuffData": 0, "clz_Torappu_ActArchiveTotemItemData": 0,
                "dict__string__clz_Torappu_ActArchiveTotemItemData": 0, "clz_Torappu_ActArchiveTotemData": 0,
                "clz_Torappu_ActArchiveChaosItemData": 0, "dict__string__clz_Torappu_ActArchiveChaosItemData": 0,
                "clz_Torappu_ActArchiveChaosData": 0, "clz_Torappu_ActArchiveFragmentItemData": 0,
                "dict__string__clz_Torappu_ActArchiveFragmentItemData": 0, "clz_Torappu_ActArchiveFragmentData": 0,
                "clz_Torappu_ActArchiveDisasterItemData": 0,
                "dict__string__clz_Torappu_ActArchiveDisasterItemData": 0, "clz_Torappu_ActArchiveDisasterData": 0,
                "clz_Torappu_ActArchiveWrathItemData": 0, "dict__string__clz_Torappu_ActArchiveWrathItemData": 0,
                "clz_Torappu_ActArchiveWrathData": 0, "clz_Torappu_ActArchiveCopperItemData": 0,
                "dict__string__clz_Torappu_ActArchiveCopperItemData": 0, "clz_Torappu_ActArchiveCopperTypeData": 0,
                "dict__string__clz_Torappu_ActArchiveCopperTypeData": 0, "clz_Torappu_ActArchiveCopperGildData": 0,
                "dict__string__clz_Torappu_ActArchiveCopperGildData": 0,
                "clz_Torappu_ActArchiveCopperLuckyLevelData": 0,
                "dict__string__clz_Torappu_ActArchiveCopperLuckyLevelData": 0, "clz_Torappu_ActArchiveCopperData": 0,
                "clz_Torappu_ActArchiveScrapItemData": 0, "dict__string__clz_Torappu_ActArchiveScrapItemData": 0,
                "clz_Torappu_ActArchiveScrapData": 0, "clz_Torappu_ActArchiveWeatherItemData": 0,
                "dict__string__clz_Torappu_ActArchiveWeatherItemData": 0, "clz_Torappu_ActArchiveWeatherData": 0,
                "clz_Torappu_RoguelikeArchiveComponentData": 0, "clz_Torappu_RoguelikeArchiveUnlockCondDesc": 0,
                "dict__string__clz_Torappu_RoguelikeArchiveUnlockCondDesc": 0,
                "clz_Torappu_RoguelikeArchiveEnroll": 0, "dict__string__clz_Torappu_RoguelikeArchiveEnroll": 0,
                "clz_Torappu_RoguelikeArchiveUnlockCondData": 0,
                "clz_Torappu_RoguelikeTopicDetailConst_PlayerLevelData": 0,
                "dict__int__clz_Torappu_RoguelikeTopicDetailConst_PlayerLevelData": 0,
                "clz_Torappu_RoguelikeTopicDetailConst_CharUpgradeData": 0,
                "dict__int__clz_Torappu_RoguelikeTopicDetailConst_CharUpgradeData": 0, "dict__int__string": 0,
                "clz_Torappu_RoguelikeTopicDetailConst_PredefinedPlayerLevelData": 0,
                "dict__string__clz_Torappu_RoguelikeTopicDetailConst_PredefinedPlayerLevelData": 0,
                "clz_Torappu_RoguelikeTopicDetailConst": 0, "clz_Torappu_RoguelikeGameInitData": 0,
                "clz_Torappu_RoguelikeGameStageData": 0, "dict__string__clz_Torappu_RoguelikeGameStageData": 0,
                "clz_Torappu_RoguelikeGameZoneData": 0, "dict__string__clz_Torappu_RoguelikeGameZoneData": 0,
                "clz_Torappu_RoguelikeZoneVariationData": 0,
                "dict__string__clz_Torappu_RoguelikeZoneVariationData": 0, "clz_Torappu_RoguelikeGameTrapData": 0,
                "dict__string__clz_Torappu_RoguelikeGameTrapData": 0, "clz_Torappu_RoguelikeGameRecruitTicketData": 0,
                "dict__string__clz_Torappu_RoguelikeGameRecruitTicketData": 0,
                "clz_Torappu_RoguelikeGameUpgradeTicketData": 0,
                "dict__string__clz_Torappu_RoguelikeGameUpgradeTicketData": 0,
                "clz_Torappu_RoguelikeGameCustomTicketData": 0,
                "dict__string__clz_Torappu_RoguelikeGameCustomTicketData": 0,
                "clz_Torappu_RoguelikeGameStashableTicketData": 0,
                "dict__string__clz_Torappu_RoguelikeGameStashableTicketData": 0, "clz_Torappu_Blackboard_DataPair": 0,
                "clz_Torappu_RoguelikeBuff": 0, "clz_Torappu_RoguelikeGameRelicData": 0,
                "dict__string__clz_Torappu_RoguelikeGameRelicData": 0, "clz_Torappu_RoguelikeGameRelicCheckParam": 0,
                "clz_Torappu_RoguelikeGameRelicParamData": 0,
                "dict__string__clz_Torappu_RoguelikeGameRelicParamData": 0,
                "clz_Torappu_RoguelikeGameRecruitGrpData": 0,
                "dict__string__clz_Torappu_RoguelikeGameRecruitGrpData": 0,
                "clz_Torappu_RoguelikeChoiceDisplayData": 0, "clz_Torappu_RoguelikeGameChoiceData": 0,
                "dict__string__clz_Torappu_RoguelikeGameChoiceData": 0, "clz_Torappu_RoguelikeGameChoiceSceneData": 0,
                "dict__string__clz_Torappu_RoguelikeGameChoiceSceneData": 0,
                "clz_Torappu_RoguelikeGameNodeTypeData": 0,
                "dict__enum__Torappu_RoguelikeEventType__clz_Torappu_RoguelikeGameNodeTypeData": 0,
                "clz_Torappu_RoguelikeGameNodeSubTypeData": 0, "clz_Torappu_RoguelikeGameVariationData": 0,
                "dict__string__clz_Torappu_RoguelikeGameVariationData": 0, "clz_Torappu_RoguelikeGameFusionData": 0,
                "dict__string__clz_Torappu_RoguelikeGameFusionData": 0, "clz_Torappu_RoguelikeGameCharBuffData": 0,
                "dict__string__clz_Torappu_RoguelikeGameCharBuffData": 0, "clz_Torappu_RoguelikeGameSquadBuffData": 0,
                "dict__string__clz_Torappu_RoguelikeGameSquadBuffData": 0, "clz_Torappu_RoguelikeTaskData": 0,
                "dict__string__clz_Torappu_RoguelikeTaskData": 0,
                "dict__enum__Torappu_RoguelikeRewardExDropTagSrcType__string": 0, "clz_Torappu_RoguelikeGameConst": 0,
                "clz_Torappu_RoguelikeGameShopDialogGroupData": 0,
                "dict__string__clz_Torappu_RoguelikeGameShopDialogGroupData": 0,
                "clz_Torappu_RoguelikeGameShopDialogTypeData": 0,
                "dict__string__clz_Torappu_RoguelikeGameShopDialogTypeData": 0,
                "clz_Torappu_RoguelikeGameShopDialogData": 0, "clz_Torappu_RoguelikeTopicCapsule": 0,
                "dict__string__clz_Torappu_RoguelikeTopicCapsule": 0,
                "clz_Torappu_RoguelikeGameEndingData_LevelIcon": 0, "clz_Torappu_RoguelikeGameEndingData": 0,
                "dict__string__clz_Torappu_RoguelikeGameEndingData": 0, "clz_Torappu_RoguelikeGameFailEndingData": 0,
                "dict__string__clz_Torappu_RoguelikeGameFailEndingData": 0,
                "clz_Torappu_RoguelikeBattleSummeryDescriptionData": 0,
                "dict__enum__Torappu_RoguelikeTopicMode__clz_Torappu_RoguelikeBattleSummeryDescriptionData": 0,
                "clz_Torappu_TipData": 0, "clz_Torappu_RoguelikeGameItemData": 0,
                "dict__string__clz_Torappu_RoguelikeGameItemData": 0, "clz_Torappu_RoguelikeBandRefData": 0,
                "dict__string__clz_Torappu_RoguelikeBandRefData": 0, "clz_Torappu_RoguelikeEndingDetailText": 0,
                "clz_Torappu_RoguelikeEndingRelicDetailText": 0, "clz_Torappu_RoguelikeGameTreasureData": 0,
                "dict__string__list_clz_Torappu_RoguelikeGameTreasureData": 0,
                "clz_Torappu_RoguelikeDifficultyUpgradeRelicData": 0,
                "clz_Torappu_RoguelikeDifficultyUpgradeRelicGroupData": 0,
                "dict__string__clz_Torappu_RoguelikeDifficultyUpgradeRelicGroupData": 0,
                "clz_Torappu_RoguelikePredefinedStyleData": 0,
                "dict__string__clz_Torappu_RoguelikePredefinedStyleData": 0,
                "dict__enum__Torappu_RoguelikeExpStyleConfigParam__string": 0,
                "clz_Torappu_RoguelikePredefinedExpStyleConfigData": 0,
                "clz_Torappu_RoguelikePredefinedConstStyleData": 0, "clz_Torappu_RoguelikeGameExploreToolData": 0,
                "dict__string__clz_Torappu_RoguelikeGameExploreToolData": 0,
                "clz_Torappu_RoguelikeRollNodeGroupData": 0,
                "dict__string__clz_Torappu_RoguelikeRollNodeGroupData": 0, "clz_Torappu_RoguelikeRollNodeData": 0,
                "dict__string__clz_Torappu_RoguelikeRollNodeData": 0, "clz_Torappu_RoguelikeRelicTipsData": 0,
                "dict__string__clz_Torappu_RoguelikeRelicTipsData": 0, "clz_Torappu_RoguelikeLegacyItemData": 0,
                "dict__string__clz_Torappu_RoguelikeLegacyItemData": 0, "clz_Torappu_RoguelikeActivityBasicData": 0,
                "dict__string__clz_Torappu_RoguelikeActivityBasicData": 0,
                "clz_Torappu_RoguelikeActivitySeedModeData_RoguelikeActivityOfficialSeedData": 0,
                "clz_Torappu_RoguelikeActivitySeedModeData_RoguelikeActivitySeedModeConstData": 0,
                "clz_Torappu_RoguelikeActivitySeedModeData": 0,
                "dict__string__clz_Torappu_RoguelikeActivitySeedModeData": 0, "clz_Torappu_RoguelikeActivityTable": 0,
                "clz_Torappu_RoguelikeActivityData": 0, "clz_Torappu_RoguelikeTopicDetail": 0,
                "dict__string__clz_Torappu_RoguelikeTopicDetail": 0, "clz_Torappu_RoguelikeSanRangeData": 0,
                "clz_Torappu_RoguelikeSanCheckConsts": 0, "clz_Torappu_RoguelikeSanCheckModuleData": 0,
                "clz_Torappu_RoguelikeDiceData": 0, "dict__string__clz_Torappu_RoguelikeDiceData": 0,
                "clz_Torappu_RoguelikeDiceRuleData": 0, "dict__string__clz_Torappu_RoguelikeDiceRuleData": 0,
                "dict__string__string": 0, "clz_Torappu_RoguelikeDiceRuleGroupData": 0,
                "dict__string__clz_Torappu_RoguelikeDiceRuleGroupData": 0,
                "clz_Torappu_RoguelikeDicePredefineData": 0, "clz_Torappu_RoguelikeDiceModuleData": 0,
                "clz_Torappu_RoguelikeChaosData": 0, "dict__string__clz_Torappu_RoguelikeChaosData": 0,
                "clz_Torappu_RoguelikeChaosRangeData": 0, "clz_Torappu_RoguelikeChaosPredefineLevelInfo": 0,
                "dict__int__clz_Torappu_RoguelikeChaosPredefineLevelInfo": 0,
                "dict__string__list_dict__int__clz_Torappu_RoguelikeChaosPredefineLevelInfo": 0,
                "clz_Torappu_RoguelikeChaosModuleConsts": 0, "clz_Torappu_RoguelikeChaosModuleData": 0,
                "clz_Torappu_RoguelikeTotemLinkedNodeTypeData": 0, "clz_Torappu_RoguelikeTotemBuffData": 0,
                "dict__string__clz_Torappu_RoguelikeTotemBuffData": 0, "clz_Torappu_RoguelikeTotemSubBuffData": 0,
                "dict__string__clz_Torappu_RoguelikeTotemSubBuffData": 0,
                "dict__enum__Torappu_RoguelikeTotemColorType__string": 0, "clz_Torappu_RoguelikeTotemModuleConsts": 0,
                "clz_Torappu_RoguelikeTotemBuffModuleData": 0, "clz_Torappu_RoguelikeVisionData": 0,
                "dict__int__clz_Torappu_RoguelikeVisionData": 0,
                "clz_Torappu_RoguelikeVisionModuleData_VisionChoiceConfig": 0,
                "dict__string__clz_Torappu_RoguelikeVisionModuleData_VisionChoiceConfig": 0,
                "clz_Torappu_RoguelikeVisionModuleConsts": 0, "clz_Torappu_RoguelikeVisionModuleData": 0,
                "clz_Torappu_RoguelikeFragmentData": 0, "dict__string__clz_Torappu_RoguelikeFragmentData": 0,
                "clz_Torappu_RoguelikeFragmentTypeData": 0, "dict__string__clz_Torappu_RoguelikeFragmentTypeData": 0,
                "clz_Torappu_RoguelikeFragmentModuleConsts": 0, "clz_Torappu_RoguelikeFragmentBuffData": 0,
                "dict__string__clz_Torappu_RoguelikeFragmentBuffData": 0, "clz_Torappu_RoguelikeAlchemyData": 0,
                "dict__string__clz_Torappu_RoguelikeAlchemyData": 0, "clz_Torappu_RoguelikeAlchemyFormulationData": 0,
                "dict__string__clz_Torappu_RoguelikeAlchemyFormulationData": 0,
                "clz_Torappu_RoguelikeFragmentLevelRelatedData": 0,
                "dict__int__clz_Torappu_RoguelikeFragmentLevelRelatedData": 0,
                "clz_Torappu_RoguelikeFragmentModuleData": 0, "clz_Torappu_RoguelikeDisasterData": 0,
                "dict__string__clz_Torappu_RoguelikeDisasterData": 0, "clz_Torappu_RoguelikeDisasterModuleData": 0,
                "clz_Torappu_RoguelikePermNodeUpgradeItemData": 0, "clz_Torappu_RoguelikeTempNodeUpgradeItemData": 0,
                "clz_Torappu_RoguelikeNodeUpgradeData": 0, "dict__string__clz_Torappu_RoguelikeNodeUpgradeData": 0,
                "clz_Torappu_RoguelikeNodeUpgradeModuleData": 0, "clz_Torappu_RoguelikeCopperData": 0,
                "dict__string__clz_Torappu_RoguelikeCopperData": 0, "clz_Torappu_RoguelikeCopperDivineData": 0,
                "dict__string__clz_Torappu_RoguelikeCopperDivineData": 0,
                "clz_Torappu_RoguelikeCopperGildTypeData": 0,
                "dict__string__clz_Torappu_RoguelikeCopperGildTypeData": 0,
                "clz_Torappu_RoguelikeCopperModuleConsts": 0, "clz_Torappu_RoguelikeCopperModuleData": 0,
                "clz_Torappu_RoguelikeWrathData": 0, "dict__string__clz_Torappu_RoguelikeWrathData": 0,
                "clz_Torappu_RoguelikeWrathModuleConsts": 0, "clz_Torappu_RoguelikeWrathModuleData": 0,
                "clz_Torappu_RoguelikeCandleModuleConsts": 0, "clz_Torappu_RoguelikeCandleModuleData": 0,
                "clz_Torappu_RoguelikeSkyNodeData": 0, "dict__string__clz_Torappu_RoguelikeSkyNodeData": 0,
                "clz_Torappu_RoguelikeSkyNodeSubTypeData": 0, "clz_Torappu_RoguelikeSkyModuleConsts": 0,
                "clz_Torappu_RoguelikeSkyModuleData": 0, "clz_Torappu_RoguelikeMainWeatherData": 0,
                "dict__string__clz_Torappu_RoguelikeMainWeatherData": 0, "clz_Torappu_RoguelikeSubWeatherData": 0,
                "dict__string__clz_Torappu_RoguelikeSubWeatherData": 0, "clz_Torappu_RoguelikeWeatherModuleData": 0,
                "clz_Torappu_RoguelikeGridZoneMissionBannerData": 0,
                "dict__string__clz_Torappu_RoguelikeGridZoneMissionBannerData": 0,
                "clz_Torappu_RoguelikeGridZoneFocusViewHintData": 0,
                "dict__string__clz_Torappu_RoguelikeGridZoneFocusViewHintData": 0,
                "clz_Torappu_RoguelikeBuoyItemData": 0, "dict__string__clz_Torappu_RoguelikeBuoyItemData": 0,
                "dict__string__bool": 0, "clz_Torappu_RoguelikeGridZoneModuleConsts": 0,
                "clz_Torappu_RoguelikeGridZoneModuleData": 0, "dict__string__enum__Torappu_RoguelikeScrapType": 0,
                "clz_Torappu_RoguelikeScrapTypeData": 0, "dict__string__clz_Torappu_RoguelikeScrapTypeData": 0,
                "clz_Torappu_RoguelikeScrapMoveData": 0, "dict__string__clz_Torappu_RoguelikeScrapMoveData": 0,
                "clz_Torappu_RoguelikeScrapGoodsData": 0, "dict__string__clz_Torappu_RoguelikeScrapGoodsData": 0,
                "clz_Torappu_RoguelikeScrapPassiveData": 0, "dict__string__clz_Torappu_RoguelikeScrapPassiveData": 0,
                "clz_Torappu_GridPosition": 0, "clz_Torappu_RangeData": 0, "dict__string__clz_Torappu_RangeData": 0,
                "clz_Torappu_RoguelikeScrapModuleConsts": 0, "clz_Torappu_RoguelikeScrapModuleData": 0,
                "clz_Torappu_RoguelikeModule": 0, "dict__string__clz_Torappu_RoguelikeModule": 0,
                "clz_Torappu_RoguelikeTopicDisplayItem": 0, "clz_Torappu_RoguelikeTopicDev": 0,
                "dict__string__clz_Torappu_RoguelikeTopicDev": 0, "clz_Torappu_RoguelikeTopicDevToken": 0,
                "dict__string__clz_Torappu_RoguelikeTopicDevToken": 0, "clz_Torappu_RL01EndingText": 0,
                "clz_Torappu_RL01DifficultyExt": 0, "clz_Torappu_RL01CustomizeData": 0,
                "clz_Torappu_RL02Development": 0, "dict__string__clz_Torappu_RL02Development": 0,
                "clz_Torappu_RL02DevRawTextBuffGroup": 0, "clz_Torappu_RL02DevelopmentLine": 0,
                "clz_Torappu_RL02EndingText": 0, "clz_Torappu_RL02DifficultyExt": 0,
                "clz_Torappu_RL02CustomizeData": 0, "clz_Torappu_RL03Development": 0,
                "dict__string__clz_Torappu_RL03Development": 0, "clz_Torappu_RL03DevRawTextBuffGroup": 0,
                "clz_Torappu_RL03DevDifficultyNodePairInfo": 0, "clz_Torappu_RL03DevDifficultyNodeInfo": 0,
                "dict__string__clz_Torappu_RL03DevDifficultyNodeInfo": 0, "clz_Torappu_RL03EndingText": 0,
                "clz_Torappu_RL03DifficultyExt": 0, "clz_Torappu_RL03CustomizeData": 0,
                "clz_Torappu_RoguelikeCommonDevelopment": 0,
                "dict__string__clz_Torappu_RoguelikeCommonDevelopment": 0,
                "clz_Torappu_RoguelikeCommonDevRawTextBuffGroup": 0,
                "clz_Torappu_RoguelikeCommonDevDifficultyNodePairInfo": 0,
                "clz_Torappu_RoguelikeCommonDevDifficultyNodeInfo": 0,
                "dict__string__clz_Torappu_RoguelikeCommonDevDifficultyNodeInfo": 0,
                "clz_Torappu_RoguelikeCommonDevelopmentData": 0, "clz_Torappu_RL04DifficultyExt": 0,
                "clz_Torappu_RL04EndingText": 0, "clz_Torappu_RL04CustomizeData": 0,
                "clz_Torappu_RL05DifficultyExt": 0, "clz_Torappu_RL05EndingText": 0,
                "clz_Torappu_RL05CustomizeData": 0, "clz_Torappu_RL06DifficultyExt": 0,
                "clz_Torappu_RL06EndingText": 0, "clz_Torappu_RL06CustomizeData": 0,
                "clz_Torappu_RoguelikeTopicCustomizeData": 0, "clz_Torappu_RoguelikeTopicTable": 0,
            },
            {
                "enum__Torappu_RoguelikeModuleType": 0, "enum__Torappu_RoguelikeMonthChatTrigType": 0,
                "enum__Torappu_RoguelikeCharState": 0, "enum__Torappu_RoguelikeEnrollType": 0,
                "enum__Torappu_ItemType": 0, "enum__Torappu_RoguelikeGameMonthTaskClass": 0,
                "enum__Torappu_RoguelikeTopicMode": 0, "enum__Torappu_RoguelikeTopicDifficultyWarningType": 0,
                "enum__Torappu_RoguelikeTopicBankRewardType": 0, "enum__Torappu_ActArchiveTotemType": 0,
                "enum__Torappu_ActArchiveCopperType": 0, "enum__Torappu_RoguelikeCopperType": 0,
                "enum__Torappu_RoguelikeCopperLuckyLevel": 0, "enum__Torappu_ActArchiveType": 0,
                "enum__Torappu_EvolvePhase": 0, "enum__Torappu_LevelData_Difficulty": 0,
                "enum__Torappu_ProfessionCategory": 0, "enum__Torappu_RarityRankMask": 0,
                "enum__Torappu_ProfessionID": 0, "enum__Torappu_RarityRank": 0, "enum__Torappu_CustomTicketType": 0,
                "enum__Torappu_RoguelikeGameRelicCheckType": 0, "enum__Torappu_RoguelikeGameChoiceType": 0,
                "enum__Torappu_RoguelikeChoiceLeftDecoType": 0, "enum__Torappu_RoguelikeChoiceDisplayType": 0,
                "enum__Torappu_RoguelikeChoiceHintType": 0, "enum__Torappu_RoguelikeEventType": 0,
                "enum__Torappu_RoguelikeGameVariationType": 0, "enum__Torappu_RoguelikeGameCharBuffType": 0,
                "enum__Torappu_RoguelikeTaskRarity": 0, "enum__Torappu_RoguelikeBankRewardCountType": 0,
                "enum__Torappu_RoguelikeRewardExDropTagSrcType": 0, "enum__Torappu_TipData_Category": 0,
                "enum__Torappu_RoguelikeGameItemType": 0, "enum__Torappu_RoguelikeGameItemSubType": 0,
                "enum__Torappu_RoguelikeGameItemRarity": 0, "enum__Torappu_RoguelikeEndingDetailText_Type": 0,
                "enum__Torappu_RoguelikeExpStyleConfigParam": 0, "enum__Torappu_RoguelikeActivityType": 0,
                "enum__Torappu_SanEffectRank": 0, "enum__Torappu_DiceResultClass": 0,
                "enum__Torappu_DiceResultShowType": 0, "enum__Torappu_ChaosEffectRank": 0,
                "enum__Torappu_RoguelikeTotemColorType": 0, "enum__Torappu_RoguelikeTotemPosType": 0,
                "enum__Torappu_RoguelikeTotemBlurNodeType": 0,
                "enum__Torappu_RoguelikeVisionModuleData_VisionChoiceCheckType": 0,
                "enum__Torappu_RoguelikeFragmentType": 0, "enum__Torappu_AlchemyPoolRarityType": 0,
                "enum__Torappu_RoguelikeCopperBuffType": 0, "enum__Torappu_RoguelikeCopperDivineType": 0,
                "enum__Torappu_RoguelikeCopperDivineResultType": 0, "enum__Torappu_RoguelikeSkyZoneNodeType": 0,
                "enum__Torappu_RoguelikeScrapType": 0, "enum__Torappu_RoguelikeMoveScrapRangeType": 0,
                "enum__Torappu_SharedConsts_Direction": 0, "enum__Torappu_RoguelikeTopicDevNodeType": 0,
                "enum__Torappu_RoguelikeTopicDevTokenDisplayForm": 0, "enum__Torappu_RL02DevelopmentNodeType": 0,
                "enum__Torappu_RL02DevelopmentEffectType": 0, "enum__Torappu_RL03DevelopmentNodeType": 0,
                "enum__Torappu_RL03DevelopmentEffectType": 0, "enum__Torappu_RoguelikeCommonDevelopmentNodeType": 0,
                "enum__Torappu_RoguelikeCommonDevelopmentEffectType": 0,
            },
        ),
        "audio": (
            "clz_Torappu_Audio_Middleware_Data_TorappuAudioData",
            {
                "clz_Torappu_Audio_Middleware_Data_BGMBank": 0,
                "clz_Torappu_Audio_Middleware_Data_SoundFXBank_SoundFX": 0, "clz_Torappu_Audio_MixerDesc": 0,
                "clz_Torappu_Audio_Middleware_Data_SoundFXBank": 0,
                "clz_Torappu_Audio_Middleware_Data_SoundFXCtrlBank": 0,
                "clz_Torappu_Audio_Middleware_Data_SnapshotBank": 0, "clz_Torappu_BattleVoiceOption": 0,
                "clz_Torappu_BattleVoiceData": 0, "clz_Torappu_Audio_Middleware_Data_MusicData": 0,
                "clz_Torappu_Audio_Middleware_Data_DuckingData": 0,
                "clz_Torappu_Audio_Middleware_Data_FadeStyleData": 0, "dict__enum__Torappu_VoiceLangType__string": 0,
                "dict__string__list_dict__enum__Torappu_VoiceLangType__string": 0,
                "dict__string__list_dict__string__list_dict__enum__Torappu_VoiceLangType__string": 0,
                "dict__string__string": 0, "clz_Torappu_Audio_Middleware_Data_TorappuAudioData": 0,
            },
            {
                "enum__Torappu_Audio_MixerDesc_Category": 0, "enum__Torappu_BattleVoiceOption_BattleVoiceType": 0,
                "enum__Torappu_Audio_Middleware_Data_AudioFadeType": 0, "enum__Torappu_VoiceLangType": 0,
            },
        ),
    },
}
