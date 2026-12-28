"""Client table layouts of the vendored character, skill, skin, handbook_info and charword table schema revisions. Generated; never edit.

Derived from FBS/character_table.fbs, FBS/skill_table.fbs, FBS/skin_table.fbs, FBS/handbook_info_table.fbs, FBS/charword_table.fbs of
OpenArknightsFBS (https://github.com/MooncellWiki/OpenArknightsFBS), at these commits:
  f05471a  f05471ac6d2f2d5a9e249dc7b6cf8cde30880bb0
That repository carries no licence file (its README has no licence section); the layouts are vendored
with attribution, and the licence question is recorded, not resolved.
Regenerate: PYTHONPATH=src python -B -m openbachelors.tool.gen_table_schemas
  --fbs <OpenArknightsFBS checkout> --operator
"""

REVISIONS = ("f05471a",)
SOURCE = {
    "repository": "https://github.com/MooncellWiki/OpenArknightsFBS",
    "paths": {
        "character": "FBS/character_table.fbs",
        "skill": "FBS/skill_table.fbs",
        "skin": "FBS/skin_table.fbs",
        "handbook_info": "FBS/handbook_info_table.fbs",
        "charword": "FBS/charword_table.fbs",
    },
    "commits": {
        "f05471a": "f05471ac6d2f2d5a9e249dc7b6cf8cde30880bb0",
    },
}

# table name -> distinct ordered ((field, type), ...) layouts;
# a type is a scalar, string, table or enum name, or [type]
TABLES = {
    "clz_Torappu_CharacterData_PowerData": (
        (
            ("nationId", "string"), ("groupId", "string"), ("teamId", "string"),
        ),
    ),
    "clz_Torappu_CharacterData_UnlockCondition": (
        (
            ("phase", "enum__Torappu_EvolvePhase"), ("level", "int"),
        ),
    ),
    "clz_Torappu_Blackboard_DataPair": (
        (
            ("key", "string"), ("value", "float"), ("valueStr", "string"),
        ),
    ),
    "clz_Torappu_CharacterData_TraitData": (
        (
            ("unlockCondition", "clz_Torappu_CharacterData_UnlockCondition"), ("requiredPotentialRank", "int"),
            ("blackboard", "[clz_Torappu_Blackboard_DataPair]"), ("overrideDescripton", "string"),
            ("prefabKey", "string"), ("rangeId", "string"),
        ),
    ),
    "clz_Torappu_CharacterData_TraitDataBundle": (
        (
            ("candidates", "[clz_Torappu_CharacterData_TraitData]"),
        ),
    ),
    "clz_Torappu_AttributesData": (
        (
            ("maxHp", "int"), ("atk", "int"), ("def", "int"), ("magicResistance", "float"), ("cost", "int"),
            ("blockCnt", "int"), ("moveSpeed", "float"), ("attackSpeed", "float"), ("baseAttackTime", "float"),
            ("respawnTime", "int"), ("hpRecoveryPerSec", "float"), ("spRecoveryPerSec", "float"),
            ("maxDeployCount", "int"), ("maxDeckStackCnt", "int"), ("tauntLevel", "int"), ("massLevel", "int"),
            ("baseForceLevel", "int"), ("blockVolume", "int"), ("stunImmune", "bool"), ("silenceImmune", "bool"),
            ("sleepImmune", "bool"), ("frozenImmune", "bool"), ("levitateImmune", "bool"),
            ("disarmedCombatImmune", "bool"), ("fearedImmune", "bool"), ("palsyImmune", "bool"),
            ("attractImmune", "bool"), ("teleportImmune", "bool"), ("groundBoundImmune", "bool"),
            ("isolateImmune", "bool"),
        ),
    ),
    "clz_Torappu_KeyFrames_2_KeyFrame_Torappu_AttributesData_Torappu_AttributesData_": (
        (
            ("level", "int"), ("data", "clz_Torappu_AttributesData"),
        ),
    ),
    "clz_Torappu_ItemBundle": (
        (
            ("id", "string"), ("count", "int"), ("type", "enum__Torappu_ItemType"),
        ),
    ),
    "clz_Torappu_CharacterData_PhaseData": (
        (
            ("characterPrefabKey", "string"), ("rangeId", "string"), ("maxLevel", "int"),
            ("attributesKeyFrames", "[clz_Torappu_KeyFrames_2_KeyFrame_Torappu_AttributesData_Torappu_AttributesData_]"),
            ("evolveCost", "[clz_Torappu_ItemBundle]"),
        ),
    ),
    "clz_Torappu_CharacterData_MainSkill_SpecializeLevelData": (
        (
            ("unlockCond", "clz_Torappu_CharacterData_UnlockCondition"), ("lvlUpTime", "int"),
            ("levelUpCost", "[clz_Torappu_ItemBundle]"),
        ),
    ),
    "clz_Torappu_CharacterData_MainSkill": (
        (
            ("skillId", "string"), ("overridePrefabKey", "string"), ("overrideTokenKey", "string"),
            ("levelUpCostCond", "[clz_Torappu_CharacterData_MainSkill_SpecializeLevelData]"),
            ("unlockCond", "clz_Torappu_CharacterData_UnlockCondition"),
        ),
    ),
    "dict__string__bool": (
        (
            ("key", "string"), ("value", "bool"),
        ),
    ),
    "clz_Torappu_TalentData": (
        (
            ("unlockCondition", "clz_Torappu_CharacterData_UnlockCondition"), ("requiredPotentialRank", "int"),
            ("prefabKey", "string"), ("name", "string"), ("description", "string"), ("rangeId", "string"),
            ("blackboard", "[clz_Torappu_Blackboard_DataPair]"), ("tokenKey", "string"), ("isHideTalent", "bool"),
        ),
    ),
    "clz_Torappu_CharacterData_TalentDataBundle": (
        (
            ("candidates", "[clz_Torappu_TalentData]"),
        ),
    ),
    "clz_Torappu_AttributeModifierData_AttributeModifier": (
        (
            ("attributeType", "enum__Torappu_AttributeType"),
            ("formulaItem", "enum__Torappu_AttributeModifierData_AttributeModifier_FormulaItemType"),
            ("value", "float"), ("loadFromBlackboard", "bool"), ("fetchBaseValueFromSourceEntity", "bool"),
        ),
    ),
    "clz_Torappu_AttributeModifierData": (
        (
            ("abnormalFlags", "[enum__Torappu_AbnormalFlag]"), ("abnormalImmunes", "[enum__Torappu_AbnormalFlag]"),
            ("abnormalAntis", "[enum__Torappu_AbnormalFlag]"), ("abnormalCombos", "[enum__Torappu_AbnormalCombo]"),
            ("abnormalComboImmunes", "[enum__Torappu_AbnormalCombo]"),
            ("attributeModifiers", "[clz_Torappu_AttributeModifierData_AttributeModifier]"),
        ),
    ),
    "clz_Torappu_ExternalBuff": (
        (
            ("attributes", "clz_Torappu_AttributeModifierData"),
        ),
    ),
    "clz_Torappu_CharacterData_PotentialRank": (
        (
            ("type", "enum__Torappu_CharacterData_PotentialRank_TypeEnum"), ("description", "string"),
            ("buff", "clz_Torappu_ExternalBuff"), ("equivalentCost", "[clz_Torappu_ItemBundle]"),
        ),
    ),
    "clz_Torappu_AttributesDeltaData": (
        (
            ("maxHp", "int"), ("atk", "int"), ("def", "int"), ("magicResistance", "float"), ("cost", "int"),
            ("blockCnt", "int"), ("moveSpeed", "float"), ("attackSpeed", "float"), ("baseAttackTime", "float"),
            ("respawnTime", "int"), ("hpRecoveryPerSec", "float"), ("spRecoveryPerSec", "float"),
            ("maxDeployCount", "int"), ("maxDeckStackCnt", "int"), ("tauntLevel", "int"), ("massLevel", "int"),
            ("baseForceLevel", "int"), ("blockVolume", "int"), ("stunImmune", "bool"), ("silenceImmune", "bool"),
            ("sleepImmune", "bool"), ("frozenImmune", "bool"), ("levitateImmune", "bool"),
            ("disarmedCombatImmune", "bool"), ("fearedImmune", "bool"), ("palsyImmune", "bool"),
            ("attractImmune", "bool"), ("teleportImmune", "bool"), ("groundBoundImmune", "bool"),
            ("isolateImmune", "bool"),
        ),
    ),
    "clz_Torappu_KeyFrames_2_KeyFrame_Torappu_AttributesDeltaData_Torappu_AttributesData_": (
        (
            ("level", "int"), ("data", "clz_Torappu_AttributesDeltaData"),
        ),
    ),
    "clz_Torappu_CharacterData_SkillLevelCost": (
        (
            ("unlockCond", "clz_Torappu_CharacterData_UnlockCondition"), ("lvlUpCost", "[clz_Torappu_ItemBundle]"),
        ),
    ),
    "clz_Torappu_CharacterData": (
        (
            ("name", "string"), ("description", "string"), ("sortIndex", "int"),
            ("spTargetType", "enum__Torappu_SpecialOperatorTargetType"), ("spTargetId", "string"),
            ("canUseGeneralPotentialItem", "bool"), ("canUseActivityPotentialItem", "bool"),
            ("potentialItemId", "string"), ("activityPotentialItemId", "string"),
            ("classicPotentialItemId", "string"), ("nationId", "string"), ("groupId", "string"), ("teamId", "string"),
            ("mainPower", "clz_Torappu_CharacterData_PowerData"),
            ("subPower", "[clz_Torappu_CharacterData_PowerData]"), ("displayNumber", "string"),
            ("appellation", "string"), ("position", "enum__Torappu_BuildableType"), ("tagList", "[string]"),
            ("itemUsage", "string"), ("itemDesc", "string"), ("itemObtainApproach", "string"),
            ("isNotObtainable", "bool"), ("isSpChar", "bool"), ("maxPotentialLevel", "int"),
            ("rarity", "enum__Torappu_RarityRank"), ("profession", "enum__Torappu_ProfessionCategory"),
            ("subProfessionId", "string"), ("trait", "clz_Torappu_CharacterData_TraitDataBundle"),
            ("phases", "[clz_Torappu_CharacterData_PhaseData]"), ("skills", "[clz_Torappu_CharacterData_MainSkill]"),
            ("displayTokenDict", "[dict__string__bool]"), ("talents", "[clz_Torappu_CharacterData_TalentDataBundle]"),
            ("potentialRanks", "[clz_Torappu_CharacterData_PotentialRank]"),
            ("favorKeyFrames", "[clz_Torappu_KeyFrames_2_KeyFrame_Torappu_AttributesDeltaData_Torappu_AttributesData_]"),
            ("allSkillLvlup", "[clz_Torappu_CharacterData_SkillLevelCost]"),
        ),
    ),
    "dict__string__clz_Torappu_CharacterData": (
        (
            ("key", "string"), ("value", "clz_Torappu_CharacterData"),
        ),
    ),
    "clz_Torappu_SimpleKVTable_clz_Torappu_CharacterData": (
        (
            ("characters", "[dict__string__clz_Torappu_CharacterData]"),
        ),
    ),
    "clz_Torappu_SpData": (
        (
            ("spType", "enum__Torappu_SpType"), ("levelUpCost", "[clz_Torappu_ItemBundle]"), ("maxChargeTime", "int"),
            ("spCost", "int"), ("initSp", "int"), ("increment", "float"),
        ),
    ),
    "clz_Torappu_SkillDataBundle_LevelData": (
        (
            ("name", "string"), ("rangeId", "string"), ("description", "string"),
            ("skillType", "enum__Torappu_SkillType"), ("durationType", "enum__Torappu_SkillDurationType"),
            ("spData", "clz_Torappu_SpData"), ("prefabId", "string"), ("duration", "float"),
            ("blackboard", "[clz_Torappu_Blackboard_DataPair]"),
        ),
    ),
    "clz_Torappu_SkillDataBundle": (
        (
            ("skillId", "string"), ("iconId", "string"), ("hidden", "bool"),
            ("levels", "[clz_Torappu_SkillDataBundle_LevelData]"),
        ),
    ),
    "dict__string__clz_Torappu_SkillDataBundle": (
        (
            ("key", "string"), ("value", "clz_Torappu_SkillDataBundle"),
        ),
    ),
    "clz_Torappu_SimpleKVTable_clz_Torappu_SkillDataBundle": (
        (
            ("skills", "[dict__string__clz_Torappu_SkillDataBundle]"),
        ),
    ),
    "clz_Torappu_CharSkinData_TokenSkinInfo": (
        (
            ("tokenId", "string"), ("tokenSkinId", "string"),
        ),
    ),
    "clz_Torappu_CharSkinData_BattleSkin": (
        (
            ("overwritePrefab", "bool"), ("skinOrPrefabId", "string"),
        ),
    ),
    "clz_Torappu_CharSkinData_DisplaySkin": (
        (
            ("skinName", "string"), ("colorList", "[string]"), ("titleList", "[string]"), ("modelName", "string"),
            ("drawerList", "[string]"), ("designerList", "[string]"), ("skinGroupId", "string"),
            ("skinGroupName", "string"), ("skinGroupSortIndex", "int"), ("content", "string"), ("dialog", "string"),
            ("usage", "string"), ("description", "string"), ("obtainApproach", "string"), ("sortId", "int"),
            ("displayTagId", "string"), ("getTime", "long"), ("onYear", "int"), ("onPeriod", "int"),
        ),
    ),
    "clz_Torappu_CharSkinData": (
        (
            ("skinId", "string"), ("charId", "string"), ("tokenSkinMap", "[clz_Torappu_CharSkinData_TokenSkinInfo]"),
            ("illustId", "string"), ("spIllustId", "string"), ("dynIllustId", "string"), ("spDynIllustId", "string"),
            ("avatarId", "string"), ("spAvatarId", "string"), ("portraitId", "string"), ("spPortraitId", "string"),
            ("dynPortraitId", "string"), ("dynEntranceId", "string"), ("buildingId", "string"),
            ("battleSkin", "clz_Torappu_CharSkinData_BattleSkin"), ("isBuySkin", "bool"), ("tmplId", "string"),
            ("voiceId", "string"), ("voiceType", "enum__Torappu_SkinVoiceType"),
            ("displaySkin", "clz_Torappu_CharSkinData_DisplaySkin"),
        ),
    ),
    "dict__string__clz_Torappu_CharSkinData": (
        (
            ("key", "string"), ("value", "clz_Torappu_CharSkinData"),
        ),
    ),
    "dict__int__string": (
        (
            ("key", "int"), ("value", "string"),
        ),
    ),
    "dict__string__list_dict__int__string": (
        (
            ("key", "string"), ("value", "[dict__int__string]"),
        ),
    ),
    "dict__string__string": (
        (
            ("key", "string"), ("value", "string"),
        ),
    ),
    "dict__string__list_dict__string__string": (
        (
            ("key", "string"), ("value", "[dict__string__string]"),
        ),
    ),
    "clz_Torappu_CharSkinGroupInfo": (
        (
            ("skinGroupId", "string"), ("publishTime", "long"),
        ),
    ),
    "clz_Torappu_CharSkinKvImgInfo": (
        (
            ("kvImgId", "string"), ("linkedSkinGroupId", "string"),
        ),
    ),
    "clz_Torappu_CharSkinBrandInfo": (
        (
            ("brandId", "string"), ("groupList", "[clz_Torappu_CharSkinGroupInfo]"),
            ("kvImgIdList", "[clz_Torappu_CharSkinKvImgInfo]"), ("brandName", "string"),
            ("brandCapitalName", "string"), ("description", "string"), ("publishTime", "long"), ("sortId", "int"),
        ),
    ),
    "dict__string__clz_Torappu_CharSkinBrandInfo": (
        (
            ("key", "string"), ("value", "clz_Torappu_CharSkinBrandInfo"),
        ),
    ),
    "clz_Torappu_SpecialSkinInfo": (
        (
            ("skinId", "string"), ("startTime", "long"), ("endTime", "long"),
        ),
    ),
    "clz_Torappu_SpDynIllustInfo": (
        (
            ("skinId", "string"), ("spDynIllustId", "string"), ("spDynIllustSkinTag", "string"),
            ("spIllustId", "string"), ("spPortraitId", "string"), ("spAvatarId", "string"),
            ("spDynEntranceId", "string"),
        ),
    ),
    "dict__string__clz_Torappu_SpDynIllustInfo": (
        (
            ("key", "string"), ("value", "clz_Torappu_SpDynIllustInfo"),
        ),
    ),
    "clz_Torappu_SkinTable": (
        (
            ("charSkins", "[dict__string__clz_Torappu_CharSkinData]"),
            ("buildinEvolveMap", "[dict__string__list_dict__int__string]"),
            ("buildinPatchMap", "[dict__string__list_dict__string__string]"),
            ("brandList", "[dict__string__clz_Torappu_CharSkinBrandInfo]"),
            ("specialSkinInfoList", "[clz_Torappu_SpecialSkinInfo]"),
            ("spDynSkins", "[dict__string__clz_Torappu_SpDynIllustInfo]"),
            ("spDynIllustSkinTagsMap", "[dict__string__string]"),
        ),
    ),
    "clz_Torappu_HandBookStoryViewData_StoryText": (
        (
            ("storyText", "string"), ("unLockType", "enum__Torappu_DataUnlockType"), ("unLockParam", "string"),
            ("showType", "enum__Torappu_DataUnlockType"), ("showParam", "string"), ("unLockString", "string"),
            ("patchIdList", "[string]"),
        ),
    ),
    "clz_Torappu_HandBookStoryViewData": (
        (
            ("stories", "[clz_Torappu_HandBookStoryViewData_StoryText]"), ("storyTitle", "string"),
            ("unLockorNot", "bool"),
        ),
    ),
    "clz_Torappu_HandbookUnlockParam": (
        (
            ("unlockType", "enum__Torappu_DataUnlockType"), ("unlockParam1", "string"), ("unlockParam2", "string"),
            ("unlockParam3", "string"),
        ),
    ),
    "clz_Torappu_HandbookAvgData": (
        (
            ("storyId", "string"), ("storySetId", "string"), ("storySort", "int"), ("storyCanShow", "bool"),
            ("storyIntro", "string"), ("storyInfo", "string"), ("storyTxt", "string"),
        ),
    ),
    "clz_Torappu_HandbookAvgGroupData": (
        (
            ("storySetId", "string"), ("storySetName", "string"), ("sortId", "int"), ("storyGetTime", "long"),
            ("rewardItem", "[clz_Torappu_ItemBundle]"), ("unlockParam", "[clz_Torappu_HandbookUnlockParam]"),
            ("avgList", "[clz_Torappu_HandbookAvgData]"), ("charId", "string"),
        ),
    ),
    "clz_Torappu_HandbookInfoData": (
        (
            ("charID", "string"), ("infoName", "string"), ("isLimited", "bool"),
            ("storyTextAudio", "[clz_Torappu_HandBookStoryViewData]"),
            ("handbookAvgList", "[clz_Torappu_HandbookAvgGroupData]"),
        ),
    ),
    "dict__string__clz_Torappu_HandbookInfoData": (
        (
            ("key", "string"), ("value", "clz_Torappu_HandbookInfoData"),
        ),
    ),
    "clz_Torappu_NPCUnlock": (
        (
            ("unLockType", "enum__Torappu_DataUnlockType"), ("unLockParam", "string"), ("unLockString", "string"),
        ),
    ),
    "dict__string__clz_Torappu_NPCUnlock": (
        (
            ("key", "string"), ("value", "clz_Torappu_NPCUnlock"),
        ),
    ),
    "clz_Torappu_NPCData": (
        (
            ("npcId", "string"), ("name", "string"), ("appellation", "string"),
            ("profession", "enum__Torappu_ProfessionCategory"), ("illustList", "[string]"),
            ("designerList", "[string]"), ("cv", "string"), ("displayNumber", "string"), ("nationId", "string"),
            ("groupId", "string"), ("teamId", "string"), ("resType", "enum__Torappu_IllustNPCResType"),
            ("npcShowAudioInfoFlag", "bool"), ("unlockDict", "[dict__string__clz_Torappu_NPCUnlock]"),
        ),
    ),
    "dict__string__clz_Torappu_NPCData": (
        (
            ("key", "string"), ("value", "clz_Torappu_NPCData"),
        ),
    ),
    "clz_Torappu_HandbookTeamMission": (
        (
            ("id", "string"), ("sort", "int"), ("powerId", "string"), ("powerName", "string"),
            ("item", "clz_Torappu_ItemBundle"), ("favorPoint", "int"),
        ),
    ),
    "dict__string__clz_Torappu_HandbookTeamMission": (
        (
            ("key", "string"), ("value", "clz_Torappu_HandbookTeamMission"),
        ),
    ),
    "clz_Torappu_HandbookDisplayCondition": (
        (
            ("charId", "string"), ("conditionCharId", "string"),
            ("type", "enum__Torappu_HandbookDisplayCondition_DisplayType"),
        ),
    ),
    "dict__string__clz_Torappu_HandbookDisplayCondition": (
        (
            ("key", "string"), ("value", "clz_Torappu_HandbookDisplayCondition"),
        ),
    ),
    "clz_Torappu_HandbookStoryStageData": (
        (
            ("charId", "string"), ("stageId", "string"), ("levelId", "string"), ("zoneId", "string"),
            ("code", "string"), ("name", "string"), ("loadingPicId", "string"), ("description", "string"),
            ("unlockParam", "[clz_Torappu_HandbookUnlockParam]"), ("rewardItem", "[clz_Torappu_ItemBundle]"),
            ("stageGetTime", "long"),
        ),
    ),
    "dict__string__clz_Torappu_HandbookStoryStageData": (
        (
            ("key", "string"), ("value", "clz_Torappu_HandbookStoryStageData"),
        ),
    ),
    "clz_Torappu_HandbookStageTimeData": (
        (
            ("timestamp", "long"), ("charSet", "[string]"),
        ),
    ),
    "clz_Torappu_HandbookInfoTable": (
        (
            ("handbookDict", "[dict__string__clz_Torappu_HandbookInfoData]"),
            ("npcDict", "[dict__string__clz_Torappu_NPCData]"),
            ("teamMissionList", "[dict__string__clz_Torappu_HandbookTeamMission]"),
            ("handbookDisplayConditionList", "[dict__string__clz_Torappu_HandbookDisplayCondition]"),
            ("handbookStageData", "[dict__string__clz_Torappu_HandbookStoryStageData]"),
            ("handbookStageTime", "[clz_Torappu_HandbookStageTimeData]"),
        ),
    ),
    "clz_Torappu_CharWordUnlockParam": (
        (
            ("valueStr", "string"), ("valueInt", "int"),
        ),
    ),
    "clz_Torappu_CharWordData": (
        (
            ("charWordId", "string"), ("wordKey", "string"), ("charId", "string"), ("voiceId", "string"),
            ("voiceText", "string"), ("voiceTitle", "string"), ("voiceIndex", "int"),
            ("voiceType", "enum__Torappu_CharWordVoiceType"), ("unlockType", "enum__Torappu_DataUnlockType"),
            ("unlockParam", "[clz_Torappu_CharWordUnlockParam]"), ("lockDescription", "string"),
            ("placeType", "enum__Torappu_CharWordShowType"), ("voiceAsset", "string"),
        ),
    ),
    "dict__string__clz_Torappu_CharWordData": (
        (
            ("key", "string"), ("value", "clz_Torappu_CharWordData"),
        ),
    ),
    "clz_Torappu_CharExtraWordData": (
        (
            ("wordKey", "string"), ("charId", "string"), ("voiceId", "string"), ("voiceText", "string"),
        ),
    ),
    "dict__string__clz_Torappu_CharExtraWordData": (
        (
            ("key", "string"), ("value", "clz_Torappu_CharExtraWordData"),
        ),
    ),
    "clz_Torappu_VoiceLangInfoData": (
        (
            ("wordkey", "string"), ("voiceLangType", "enum__Torappu_VoiceLangType"), ("cvName", "[string]"),
            ("voicePath", "string"),
        ),
    ),
    "dict__enum__Torappu_VoiceLangType__clz_Torappu_VoiceLangInfoData": (
        (
            ("key", "enum__Torappu_VoiceLangType"), ("value", "clz_Torappu_VoiceLangInfoData"),
        ),
    ),
    "clz_Torappu_VoiceLangData": (
        (
            ("wordkeys", "[string]"), ("charId", "string"),
            ("dict", "[dict__enum__Torappu_VoiceLangType__clz_Torappu_VoiceLangInfoData]"),
        ),
    ),
    "dict__string__clz_Torappu_VoiceLangData": (
        (
            ("key", "string"), ("value", "clz_Torappu_VoiceLangData"),
        ),
    ),
    "clz_Torappu_VoiceLangTypeData": (
        (
            ("name", "string"), ("groupType", "enum__Torappu_VoiceLangGroupType"),
        ),
    ),
    "dict__enum__Torappu_VoiceLangType__clz_Torappu_VoiceLangTypeData": (
        (
            ("key", "enum__Torappu_VoiceLangType"), ("value", "clz_Torappu_VoiceLangTypeData"),
        ),
    ),
    "clz_Torappu_VoiceLangGroupData": (
        (
            ("name", "string"), ("members", "[enum__Torappu_VoiceLangType]"),
        ),
    ),
    "dict__enum__Torappu_VoiceLangGroupType__clz_Torappu_VoiceLangGroupData": (
        (
            ("key", "enum__Torappu_VoiceLangGroupType"), ("value", "clz_Torappu_VoiceLangGroupData"),
        ),
    ),
    "dict__string__enum__Torappu_VoiceLangType": (
        (
            ("key", "string"), ("value", "enum__Torappu_VoiceLangType"),
        ),
    ),
    "clz_Torappu_NewVoiceTimeData": (
        (
            ("timestamp", "long"), ("charSet", "[string]"),
        ),
    ),
    "dict__enum__Torappu_VoiceLangType__list_clz_Torappu_NewVoiceTimeData": (
        (
            ("key", "enum__Torappu_VoiceLangType"), ("value", "[clz_Torappu_NewVoiceTimeData]"),
        ),
    ),
    "clz_Torappu_FestivalTimeInterval": (
        (
            ("startTs", "long"), ("endTs", "long"),
        ),
    ),
    "clz_Torappu_FestivalTimeData": (
        (
            ("timeType", "enum__Torappu_FestivalVoiceTimeType"), ("interval", "clz_Torappu_FestivalTimeInterval"),
        ),
    ),
    "clz_Torappu_FestivalVoiceData": (
        (
            ("showType", "enum__Torappu_CharWordShowType"), ("timeData", "[clz_Torappu_FestivalTimeData]"),
        ),
    ),
    "dict__string__clz_Torappu_FestivalVoiceData": (
        (
            ("key", "string"), ("value", "clz_Torappu_FestivalVoiceData"),
        ),
    ),
    "clz_Torappu_FestivalVoiceWeightData": (
        (
            ("showType", "enum__Torappu_CharWordShowType"), ("weight", "float"), ("priority", "int"),
        ),
    ),
    "dict__string__clz_Torappu_FestivalVoiceWeightData": (
        (
            ("key", "string"), ("value", "clz_Torappu_FestivalVoiceWeightData"),
        ),
    ),
    "clz_Torappu_ExtraVoiceConfigData": (
        (
            ("voiceId", "string"), ("validVoiceLang", "[enum__Torappu_VoiceLangType]"),
        ),
    ),
    "dict__string__clz_Torappu_ExtraVoiceConfigData": (
        (
            ("key", "string"), ("value", "clz_Torappu_ExtraVoiceConfigData"),
        ),
    ),
    "clz_Torappu_CharWordTable": (
        (
            ("charWords", "[dict__string__clz_Torappu_CharWordData]"),
            ("charExtraWords", "[dict__string__clz_Torappu_CharExtraWordData]"),
            ("voiceLangDict", "[dict__string__clz_Torappu_VoiceLangData]"),
            ("defaultLangType", "enum__Torappu_VoiceLangType"), ("newTagList", "[string]"),
            ("voiceLangTypeDict", "[dict__enum__Torappu_VoiceLangType__clz_Torappu_VoiceLangTypeData]"),
            ("voiceLangGroupTypeDict", "[dict__enum__Torappu_VoiceLangGroupType__clz_Torappu_VoiceLangGroupData]"),
            ("charDefaultTypeDict", "[dict__string__enum__Torappu_VoiceLangType]"),
            ("startTimeWithTypeDict", "[dict__enum__Torappu_VoiceLangType__list_clz_Torappu_NewVoiceTimeData]"),
            ("displayGroupTypeList", "[enum__Torappu_VoiceLangGroupType]"),
            ("displayTypeList", "[enum__Torappu_VoiceLangType]"),
            ("playVoiceRange", "enum__Torappu_CharWordShowType"),
            ("fesVoiceData", "[dict__string__clz_Torappu_FestivalVoiceData]"),
            ("fesVoiceWeight", "[dict__string__clz_Torappu_FestivalVoiceWeightData]"),
            ("extraVoiceConfigData", "[dict__string__clz_Torappu_ExtraVoiceConfigData]"),
        ),
    ),
}

# enum name -> distinct (base type, ((member, value), ...)) layouts
ENUMS = {
    "enum__Torappu_SpecialOperatorTargetType": (
        ("int", (
            ("NONE", 0), ("ROGUE", 1),
        )),
    ),
    "enum__Torappu_BuildableType": (
        ("int", (
            ("NONE", 0), ("MELEE", 1), ("RANGED", 2), ("ALL", 3),
        )),
    ),
    "enum__Torappu_RarityRank": (
        ("int", (
            ("TIER_1", 0), ("TIER_2", 1), ("TIER_3", 2), ("TIER_4", 3), ("TIER_5", 4), ("TIER_6", 5), ("E_NUM", 6),
        )),
    ),
    "enum__Torappu_ProfessionCategory": (
        ("int", (
            ("NONE", 0), ("WARRIOR", 1), ("SNIPER", 2), ("TANK", 4), ("MEDIC", 8), ("SUPPORT", 16), ("CASTER", 32),
            ("SPECIAL", 64), ("TOKEN", 128), ("TRAP", 256), ("PIONEER", 512),
        )),
    ),
    "enum__Torappu_EvolvePhase": (
        ("int", (
            ("PHASE_0", 0), ("PHASE_1", 1), ("PHASE_2", 2), ("PHASE_3", 3), ("E_NUM", 4),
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
    "enum__Torappu_CharacterData_PotentialRank_TypeEnum": (
        ("int", (
            ("BUFF", 0), ("CUSTOM", 1),
        )),
    ),
    "enum__Torappu_AbnormalFlag": (
        ("int", (
            ("STUNNED", 0), ("SP_RECOVER_STOPPED", 1), ("TARGET_FREE", 2), ("BLOCK_FREE", 3), ("HIDDEN", 4),
            ("INVINCIBLE", 5), ("UNDEADABLE", 6), ("HEAL_FREE", 7), ("UNBALANCE_IMMUNE", 8), ("INVISIBLE", 9),
            ("UNUSED_PLACEHOLDER_2", 14), ("ALLY_TARGET_FREE", 15), ("UNUSED_PLACEHOLDER_1", 10), ("DISARMED", 11),
            ("SILENCED", 12), ("UNMOVABLE", 13), ("FROZEN", 16), ("CAMOUFLAGE", 17), ("FORCE_DISARMED", 18),
            ("STUNNED_NO_AMPLIFY_DAMAGE", 19), ("DISABLE_COMBAT", 20), ("ELEMENT_FREE_ALL", 21),
            ("UNMOVABLE_PRIVATE", 22), ("COLD", 23), ("SKILL_NOT_ACTIVATABLE", 24), ("LEVITATE", 25), ("DURANCE", 26),
            ("NOT_WITHDRAWABLE", 27), ("OUT_OF_GROUND", 28), ("SP_MODIFY_STOPPED", 29),
            ("ANTI_STATUS_RESISTABLE", 30), ("DISARMED_COMBAT", 31), ("TOWER_TARGET_FREE", 32), ("FEARED", 33),
            ("SKILL_ACTIVABLE_IN_ABNORMAL", 34), ("MOTION_TARGET_FREE", 35), ("FORCE_LEVITATE", 36),
            ("BUFF_ADD_CAN_BE_CANCELED_IF_DEFENSE", 37), ("DEFENSE_BUFF_ADD_IF_CANCELABLE_BUFF", 38), ("PALSY", 39),
            ("PALSYING", 40), ("ATTRACTED", 41), ("FEARED_PRIVATE", 42), ("DOZE", 43), ("TELEPORTED", 44),
            ("GROUND_BOUND", 45), ("E_NUM", 46),
        )),
    ),
    "enum__Torappu_AbnormalCombo": (
        ("int", (
            ("SLEEPING", 0), ("SHELTERING", 1), ("ISOLATE", 2), ("NIGHTMARE", 3), ("E_NUM", 4),
        )),
    ),
    "enum__Torappu_AttributeType": (
        ("int", (
            ("MAX_HP", 0), ("ATK", 1), ("DEF", 2), ("MAGIC_RESISTANCE", 3), ("COST", 4), ("BLOCK_CNT", 5),
            ("MOVE_SPEED", 6), ("ATTACK_SPEED", 7), ("BASE_ATTACK_TIME", 8), ("RESERVED_0", 9), ("RESERVED_1", 10),
            ("RESERVED_2", 11), ("RESERVED_3", 12), ("HP_RECOVERY_PER_SEC", 13), ("SP_RECOVERY_PER_SEC", 14),
            ("ABILITY_RANGE_FORWARD_EXTEND", 15), ("MAX_DEPLOY_COUNT", 16), ("DEF_PENETRATE", 17),
            ("MAGIC_RESIST_PENETRATE", 18), ("HP_RECOVERY_PER_SEC_BY_MAX_HP_RATIO", 19), ("TAUNT_LEVEL", 20),
            ("RESPAWN_TIME", 21), ("MAX_DECK_STACK_CNT", 22), ("MASS_LEVEL", 23), ("BASE_FORCE_LEVEL", 24),
            ("DEF_PENETRATE_FIXED", 25), ("ONE_MINUS_STATUS_RESISTANCE", 26), ("MAGIC_RESIST_PENETRATE_FIXED", 27),
            ("MAX_EP", 28), ("EP_RECOVERY_PER_SEC", 29), ("SP_RECOVER_RATIO", 30), ("EP_DAMAGE_RESISTANCE", 31),
            ("EP_RESISTANCE", 32), ("DAMAGE_HITRATE_PHYSICAL", 33), ("DAMAGE_HITRATE_MAGICAL", 34),
            ("EP_BREAK_RECOVER_SPEED", 35), ("SLOW_DOWN", 36), ("BLOCK_RADIUS_SCALE", 37), ("E_NUM", 38),
        )),
    ),
    "enum__Torappu_AttributeModifierData_AttributeModifier_FormulaItemType": (
        ("int", (
            ("ADDITION", 0), ("MULTIPLIER", 1), ("FINAL_ADDITION", 2), ("FINAL_SCALER", 3),
        )),
    ),
    "enum__Torappu_SkillType": (
        ("int", (
            ("PASSIVE", 0), ("MANUAL", 1), ("AUTO", 2),
        )),
    ),
    "enum__Torappu_SkillDurationType": (
        ("int", (
            ("NONE", 0), ("AMMO", 1),
        )),
    ),
    "enum__Torappu_SpType": (
        ("int", (
            ("NONE", 0), ("INCREASE_WITH_TIME", 1), ("INCREASE_WHEN_ATTACK", 2), ("INCREASE_WHEN_TAKEN_DAMAGE", 4),
            ("ATTACK_OR_DAMAGE", 6), ("ALL", 7),
        )),
    ),
    "enum__Torappu_SkinVoiceType": (
        ("int", (
            ("NONE", 0), ("ILLUST", 1), ("ALL", 2),
        )),
    ),
    "enum__Torappu_DataUnlockType": (
        ("int", (
            ("DIRECT", 0), ("AWAKE", 1), ("FAVOR", 2), ("STAGE", 3), ("ITEM", 4), ("NEVER", 5), ("PATCH", 6),
            ("NONE", 7),
        )),
    ),
    "enum__Torappu_IllustNPCResType": (
        ("int", (
            ("NONE", 0), ("NPC", 1), ("CHAR", 2),
        )),
    ),
    "enum__Torappu_HandbookDisplayCondition_DisplayType": (
        ("int", (
            ("DISPLAY_IF_CHAREXIST", 0), ("INVISIBLE_IF_CHAREXIST", 1),
        )),
    ),
    "enum__Torappu_CharWordVoiceType": (
        ("int", (
            ("ONLY_TEXT", 0), ("HAVE_CV", 1), ("ENUM", 2),
        )),
    ),
    "enum__Torappu_CharWordShowType": (
        ("int", (
            ("HOME_SHOW", 0), ("HOME_PLACE", 1), ("HOME_WAIT", 2), ("GACHA", 3), ("EVOLVE_ONE", 4), ("EVOLVE_TWO", 5),
            ("FOUR_STAR", 6), ("THREE_STAR", 7), ("TWO_STAR", 8), ("LOSE", 9), ("LEVEL_UP", 10), ("SQUAD", 11),
            ("SQUAD_FIRST", 12), ("BATTLE_START", 13), ("BATTLE_FACE_ENEMY", 14), ("BATTLE_SELECT", 15),
            ("BATTLE_PLACE", 16), ("BATTLE_SKILL_1", 17), ("BATTLE_SKILL_2", 18), ("BATTLE_SKILL_3", 19),
            ("BATTLE_SKILL_4", 20), ("BUILDING_PLACE", 21), ("BUILDING_DRAGGING", 22), ("BUILDING_FAVOR_BUBBLE", 23),
            ("BUILDING_TOUCHING", 24), ("LOADING_PANEL", 25), ("BIRTHDAY", 26), ("NEW_YEAR", 27), ("VALENT_DAY", 28),
            ("DRAGON_BOAT_FESTIVAL", 29), ("HALLOWEEN_DAY", 30), ("CHRISMATS_DAY", 31), ("GREETING", 32),
            ("ANNIVERSARY", 33), ("UNUSED", 34), ("AUTOCHESS_GAME_START", 35), ("AUTOCHESS_REST_NO_HP_LOSS", 36),
            ("AUTOCHESS_REST_HP_LOSS", 37), ("AUTOCHESS_REST_BOSS", 38), ("AUTOCHESS_REST_HIDDEN_BOSS", 39),
            ("AUTOCHESS_SAME_OPERATOR", 40), ("AUTOCHESS_BUY_OPERATOR_LOW", 41), ("AUTOCHESS_BUY_OPERATOR_HIGH", 42),
            ("AUTOCHESS_SHOP_UPGRADE", 43), ("AUTOCHESS_COUNTDOWN", 44), ("AUTOCHESS_MERGE_TRIPLE", 45),
            ("AUTOCHESS_ALLIANCE_LEVEL", 46), ("AUTOCHESS_FREEZE", 47), ("E_ALL", 48),
        )),
    ),
    "enum__Torappu_VoiceLangType": (
        ("int", (
            ("NONE", 0), ("JP", 1), ("CN_MANDARIN", 2), ("EN", 3), ("KR", 4), ("CN_TOPOLECT", 5), ("LINKAGE", 6),
            ("ITA", 7), ("GER", 8), ("RUS", 9), ("FRE", 10), ("SPA", 11),
        )),
    ),
    "enum__Torappu_VoiceLangGroupType": (
        ("int", (
            ("NONE", 0), ("CN_MANDARIN", 1), ("JP", 2), ("EN", 3), ("KR", 4), ("CUSTOM", 5), ("LINKAGE", 6),
        )),
    ),
    "enum__Torappu_FestivalVoiceTimeType": (
        ("int", (
            ("NONE", 0), ("FESTIVAL", 1), ("BIRTHDAY", 2),
        )),
    ),
}

# revision -> logical table -> (root table, {table name: TABLES variant}, {enum name: ENUMS variant})
LAYOUTS = {
    "f05471a": {
        "character": (
            "clz_Torappu_SimpleKVTable_clz_Torappu_CharacterData",
            {
                "clz_Torappu_CharacterData_PowerData": 0, "clz_Torappu_CharacterData_UnlockCondition": 0,
                "clz_Torappu_Blackboard_DataPair": 0, "clz_Torappu_CharacterData_TraitData": 0,
                "clz_Torappu_CharacterData_TraitDataBundle": 0, "clz_Torappu_AttributesData": 0,
                "clz_Torappu_KeyFrames_2_KeyFrame_Torappu_AttributesData_Torappu_AttributesData_": 0,
                "clz_Torappu_ItemBundle": 0, "clz_Torappu_CharacterData_PhaseData": 0,
                "clz_Torappu_CharacterData_MainSkill_SpecializeLevelData": 0,
                "clz_Torappu_CharacterData_MainSkill": 0, "dict__string__bool": 0, "clz_Torappu_TalentData": 0,
                "clz_Torappu_CharacterData_TalentDataBundle": 0,
                "clz_Torappu_AttributeModifierData_AttributeModifier": 0, "clz_Torappu_AttributeModifierData": 0,
                "clz_Torappu_ExternalBuff": 0, "clz_Torappu_CharacterData_PotentialRank": 0,
                "clz_Torappu_AttributesDeltaData": 0,
                "clz_Torappu_KeyFrames_2_KeyFrame_Torappu_AttributesDeltaData_Torappu_AttributesData_": 0,
                "clz_Torappu_CharacterData_SkillLevelCost": 0, "clz_Torappu_CharacterData": 0,
                "dict__string__clz_Torappu_CharacterData": 0,
                "clz_Torappu_SimpleKVTable_clz_Torappu_CharacterData": 0,
            },
            {
                "enum__Torappu_SpecialOperatorTargetType": 0, "enum__Torappu_BuildableType": 0,
                "enum__Torappu_RarityRank": 0, "enum__Torappu_ProfessionCategory": 0, "enum__Torappu_EvolvePhase": 0,
                "enum__Torappu_ItemType": 0, "enum__Torappu_CharacterData_PotentialRank_TypeEnum": 0,
                "enum__Torappu_AbnormalFlag": 0, "enum__Torappu_AbnormalCombo": 0, "enum__Torappu_AttributeType": 0,
                "enum__Torappu_AttributeModifierData_AttributeModifier_FormulaItemType": 0,
            },
        ),
        "skill": (
            "clz_Torappu_SimpleKVTable_clz_Torappu_SkillDataBundle",
            {
                "clz_Torappu_ItemBundle": 0, "clz_Torappu_SpData": 0, "clz_Torappu_Blackboard_DataPair": 0,
                "clz_Torappu_SkillDataBundle_LevelData": 0, "clz_Torappu_SkillDataBundle": 0,
                "dict__string__clz_Torappu_SkillDataBundle": 0,
                "clz_Torappu_SimpleKVTable_clz_Torappu_SkillDataBundle": 0,
            },
            {
                "enum__Torappu_SkillType": 0, "enum__Torappu_SkillDurationType": 0, "enum__Torappu_SpType": 0,
                "enum__Torappu_ItemType": 0,
            },
        ),
        "skin": (
            "clz_Torappu_SkinTable",
            {
                "clz_Torappu_CharSkinData_TokenSkinInfo": 0, "clz_Torappu_CharSkinData_BattleSkin": 0,
                "clz_Torappu_CharSkinData_DisplaySkin": 0, "clz_Torappu_CharSkinData": 0,
                "dict__string__clz_Torappu_CharSkinData": 0, "dict__int__string": 0,
                "dict__string__list_dict__int__string": 0, "dict__string__string": 0,
                "dict__string__list_dict__string__string": 0, "clz_Torappu_CharSkinGroupInfo": 0,
                "clz_Torappu_CharSkinKvImgInfo": 0, "clz_Torappu_CharSkinBrandInfo": 0,
                "dict__string__clz_Torappu_CharSkinBrandInfo": 0, "clz_Torappu_SpecialSkinInfo": 0,
                "clz_Torappu_SpDynIllustInfo": 0, "dict__string__clz_Torappu_SpDynIllustInfo": 0,
                "clz_Torappu_SkinTable": 0,
            },
            {
                "enum__Torappu_SkinVoiceType": 0,
            },
        ),
        "handbook_info": (
            "clz_Torappu_HandbookInfoTable",
            {
                "clz_Torappu_HandBookStoryViewData_StoryText": 0, "clz_Torappu_HandBookStoryViewData": 0,
                "clz_Torappu_ItemBundle": 0, "clz_Torappu_HandbookUnlockParam": 0, "clz_Torappu_HandbookAvgData": 0,
                "clz_Torappu_HandbookAvgGroupData": 0, "clz_Torappu_HandbookInfoData": 0,
                "dict__string__clz_Torappu_HandbookInfoData": 0, "clz_Torappu_NPCUnlock": 0,
                "dict__string__clz_Torappu_NPCUnlock": 0, "clz_Torappu_NPCData": 0,
                "dict__string__clz_Torappu_NPCData": 0, "clz_Torappu_HandbookTeamMission": 0,
                "dict__string__clz_Torappu_HandbookTeamMission": 0, "clz_Torappu_HandbookDisplayCondition": 0,
                "dict__string__clz_Torappu_HandbookDisplayCondition": 0, "clz_Torappu_HandbookStoryStageData": 0,
                "dict__string__clz_Torappu_HandbookStoryStageData": 0, "clz_Torappu_HandbookStageTimeData": 0,
                "clz_Torappu_HandbookInfoTable": 0,
            },
            {
                "enum__Torappu_DataUnlockType": 0, "enum__Torappu_ItemType": 0, "enum__Torappu_ProfessionCategory": 0,
                "enum__Torappu_IllustNPCResType": 0, "enum__Torappu_HandbookDisplayCondition_DisplayType": 0,
            },
        ),
        "charword": (
            "clz_Torappu_CharWordTable",
            {
                "clz_Torappu_CharWordUnlockParam": 0, "clz_Torappu_CharWordData": 0,
                "dict__string__clz_Torappu_CharWordData": 0, "clz_Torappu_CharExtraWordData": 0,
                "dict__string__clz_Torappu_CharExtraWordData": 0, "clz_Torappu_VoiceLangInfoData": 0,
                "dict__enum__Torappu_VoiceLangType__clz_Torappu_VoiceLangInfoData": 0, "clz_Torappu_VoiceLangData": 0,
                "dict__string__clz_Torappu_VoiceLangData": 0, "clz_Torappu_VoiceLangTypeData": 0,
                "dict__enum__Torappu_VoiceLangType__clz_Torappu_VoiceLangTypeData": 0,
                "clz_Torappu_VoiceLangGroupData": 0,
                "dict__enum__Torappu_VoiceLangGroupType__clz_Torappu_VoiceLangGroupData": 0,
                "dict__string__enum__Torappu_VoiceLangType": 0, "clz_Torappu_NewVoiceTimeData": 0,
                "dict__enum__Torappu_VoiceLangType__list_clz_Torappu_NewVoiceTimeData": 0,
                "clz_Torappu_FestivalTimeInterval": 0, "clz_Torappu_FestivalTimeData": 0,
                "clz_Torappu_FestivalVoiceData": 0, "dict__string__clz_Torappu_FestivalVoiceData": 0,
                "clz_Torappu_FestivalVoiceWeightData": 0, "dict__string__clz_Torappu_FestivalVoiceWeightData": 0,
                "clz_Torappu_ExtraVoiceConfigData": 0, "dict__string__clz_Torappu_ExtraVoiceConfigData": 0,
                "clz_Torappu_CharWordTable": 0,
            },
            {
                "enum__Torappu_CharWordVoiceType": 0, "enum__Torappu_DataUnlockType": 0,
                "enum__Torappu_CharWordShowType": 0, "enum__Torappu_VoiceLangType": 0,
                "enum__Torappu_VoiceLangGroupType": 0, "enum__Torappu_FestivalVoiceTimeType": 0,
            },
        ),
    },
}
