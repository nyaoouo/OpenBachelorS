"""Client table layouts of the vendored activity, stage, zone and arkvent table schema revisions. Generated; never edit.

Derived from FBS/activity_table.fbs, FBS/stage_table.fbs, FBS/zone_table.fbs, FBS/arkvent_table.fbs of
OpenArknightsFBS (https://github.com/MooncellWiki/OpenArknightsFBS), at these commits:
  f05471a  f05471ac6d2f2d5a9e249dc7b6cf8cde30880bb0
That repository carries no licence file (its README has no licence section); the layouts are vendored
with attribution, and the licence question is recorded, not resolved.
Regenerate: PYTHONPATH=src python -B -m openbachelors.tool.gen_table_schemas
  --fbs <OpenArknightsFBS checkout> --garrison
"""

REVISIONS = ("f05471a",)
SOURCE = {
    "repository": "https://github.com/MooncellWiki/OpenArknightsFBS",
    "paths": {
        "activity": "FBS/activity_table.fbs",
        "stage": "FBS/stage_table.fbs",
        "zone": "FBS/zone_table.fbs",
        "arkvent": "FBS/arkvent_table.fbs",
    },
    "commits": {
        "f05471a": "f05471ac6d2f2d5a9e249dc7b6cf8cde30880bb0",
    },
}

# table name -> distinct ordered ((field, type), ...) layouts;
# a type is a scalar, string, table or enum name, or [type]
TABLES = {
    "clz_Torappu_StageUnlockParam": (
        (
            ("stageId", "string"),
        ),
    ),
    "clz_Torappu_CharUnlockParam": (
        (
            ("charId", "string"),
        ),
    ),
    "clz_Torappu_CommonAvailCheck": (
        (
            ("startTs", "long"), ("endTs", "long"), ("type", "enum__Torappu_CommonUnlockType"), ("rate", "float"),
            ("stageUnlockParam", "clz_Torappu_StageUnlockParam"), ("charUnlockParam", "clz_Torappu_CharUnlockParam"),
        ),
    ),
    "clz_Torappu_ActivityTable_PicGroup": (
        (
            ("sortIndex", "int"), ("picId", "string"), ("availCheck", "clz_Torappu_CommonAvailCheck"),
        ),
    ),
    "clz_Torappu_ActivityTable_BasicData": (
        (
            ("id", "string"), ("type", "enum__Torappu_ActivityType"),
            ("displayType", "enum__Torappu_ActivityDisplayType"), ("name", "string"), ("startTime", "long"),
            ("endTime", "long"), ("rewardEndTime", "long"), ("displayOnHome", "bool"), ("hasStage", "bool"),
            ("templateShopId", "string"), ("medalGroupId", "string"), ("ungroupedMedalIds", "[string]"),
            ("isReplicate", "bool"), ("needFixedSync", "bool"), ("trapDomainId", "string"),
            ("recType", "enum__Torappu_ActivityCompleteType"), ("isPageEntry", "bool"), ("isMagnify", "bool"),
            ("picGroup", "[clz_Torappu_ActivityTable_PicGroup]"), ("usePicGroup", "bool"),
        ),
    ),
    "dict__string__clz_Torappu_ActivityTable_BasicData": (
        (
            ("key", "string"), ("value", "clz_Torappu_ActivityTable_BasicData"),
        ),
    ),
    "clz_Torappu_ActivityTable_HomeActivityConfig": (
        (
            ("actId", "string"), ("isPopupAfterCheckin", "bool"), ("showTopBarMenu", "bool"),
            ("actTopBarColor", "string"), ("actTopBarText", "string"),
        ),
    ),
    "dict__string__clz_Torappu_ActivityTable_HomeActivityConfig": (
        (
            ("key", "string"), ("value", "clz_Torappu_ActivityTable_HomeActivityConfig"),
        ),
    ),
    "dict__string__string": (
        (
            ("key", "string"), ("value", "string"),
        ),
    ),
    "dict__string__long": (
        (
            ("key", "string"), ("value", "long"),
        ),
    ),
    "clz_Torappu_MissionDisplayRewards": (
        (
            ("type", "enum__Torappu_ItemType"), ("id", "string"), ("count", "int"),
        ),
    ),
    "clz_Torappu_MissionData": (
        (
            ("id", "string"), ("sortId", "int"), ("description", "string"), ("type", "enum__Torappu_MissionType"),
            ("itemBgType", "enum__Torappu_MissionItemBgType"), ("preMissionIds", "[string]"), ("template", "string"),
            ("templateType", "string"), ("param", "[string]"), ("unlockCondition", "string"),
            ("unlockParam", "[string]"), ("missionGroup", "string"), ("toPage", "string"), ("periodicalPoint", "int"),
            ("rewards", "[clz_Torappu_MissionDisplayRewards]"), ("backImagePath", "string"), ("foldId", "string"),
            ("haveSubMissionToUnlock", "bool"), ("countEndTs", "long"),
        ),
    ),
    "clz_Torappu_MissionGroup": (
        (
            ("id", "string"), ("title", "string"), ("type", "enum__Torappu_MissionType"),
            ("preMissionGroup", "string"), ("period", "[int]"), ("rewards", "[clz_Torappu_MissionDisplayRewards]"),
            ("missionIds", "[string]"), ("startTs", "long"), ("endTs", "long"),
        ),
    ),
    "clz_Torappu_DefaultZoneData": (
        (
            ("zoneId", "string"), ("zoneIndex", "string"), ("zoneName", "string"), ("zoneDesc", "string"),
            ("itemDropList", "[string]"),
        ),
    ),
    "clz_Torappu_ItemBundle": (
        (
            ("id", "string"), ("count", "int"), ("type", "enum__Torappu_ItemType"),
        ),
    ),
    "clz_Torappu_DefaultShopData": (
        (
            ("goodId", "string"), ("slotId", "int"), ("price", "int"), ("availCount", "int"),
            ("overrideName", "string"), ("item", "clz_Torappu_ItemBundle"),
        ),
    ),
    "clz_Torappu_DefaultFirstData": (
        (
            ("zoneList", "[clz_Torappu_DefaultZoneData]"), ("shopList", "[clz_Torappu_DefaultShopData]"),
        ),
    ),
    "dict__string__clz_Torappu_DefaultFirstData": (
        (
            ("key", "string"), ("value", "clz_Torappu_DefaultFirstData"),
        ),
    ),
    "clz_Torappu_DefaultCheckInData_CheckInDailyInfo": (
        (
            ("itemList", "[clz_Torappu_ItemBundle]"), ("order", "int"), ("color", "int"), ("keyItem", "int"),
            ("showItemOrder", "int"), ("isDynItem", "bool"),
        ),
    ),
    "dict__int__clz_Torappu_DefaultCheckInData_CheckInDailyInfo": (
        (
            ("key", "int"), ("value", "clz_Torappu_DefaultCheckInData_CheckInDailyInfo"),
        ),
    ),
    "clz_Torappu_DefaultCheckInData_DynCheckInDailyInfo": (
        (
            ("questionDesc", "string"), ("preOption", "string"), ("optionList", "[string]"), ("showDay", "int"),
            ("spOrderIconId", "string"), ("spOrderDesc", "string"), ("spOrderCompleteDesc", "string"),
        ),
    ),
    "dict__string__clz_Torappu_DefaultCheckInData_DynCheckInDailyInfo": (
        (
            ("key", "string"), ("value", "clz_Torappu_DefaultCheckInData_DynCheckInDailyInfo"),
        ),
    ),
    "clz_Torappu_DefaultCheckInData_OptionInfo": (
        (
            ("optionDesc", "string"), ("showImageId1", "string"), ("showImageId2", "string"),
            ("optionCompleteDesc", "string"), ("isStart", "bool"),
        ),
    ),
    "dict__string__clz_Torappu_DefaultCheckInData_OptionInfo": (
        (
            ("key", "string"), ("value", "clz_Torappu_DefaultCheckInData_OptionInfo"),
        ),
    ),
    "dict__string__list_clz_Torappu_ItemBundle": (
        (
            ("key", "string"), ("value", "[clz_Torappu_ItemBundle]"),
        ),
    ),
    "clz_Torappu_DefaultCheckInData_DynamicCheckInConsts": (
        (
            ("firstQuestionDesc", "string"), ("firstQuestionTipsDesc", "string"), ("expirationDesc", "string"),
            ("firstQuestionConfirmDesc", "string"),
        ),
    ),
    "clz_Torappu_DefaultCheckInData_DynamicCheckInData": (
        (
            ("dynCheckInDict", "[dict__string__clz_Torappu_DefaultCheckInData_DynCheckInDailyInfo]"),
            ("dynOptionDict", "[dict__string__clz_Torappu_DefaultCheckInData_OptionInfo]"),
            ("dynItemDict", "[dict__string__list_clz_Torappu_ItemBundle]"),
            ("constData", "clz_Torappu_DefaultCheckInData_DynamicCheckInConsts"), ("initOption", "string"),
        ),
    ),
    "clz_Torappu_DefaultCheckInData_ExtraCheckinDailyInfo": (
        (
            ("order", "int"), ("blessing", "string"), ("absolutData", "long"), ("adTip", "string"),
            ("relativeData", "int"), ("itemList", "[clz_Torappu_ItemBundle]"),
        ),
    ),
    "clz_Torappu_DefaultCheckInData": (
        (
            ("checkInList", "[dict__int__clz_Torappu_DefaultCheckInData_CheckInDailyInfo]"),
            ("apSupplyOutOfDateDict", "[dict__string__long]"),
            ("dynCheckInData", "clz_Torappu_DefaultCheckInData_DynamicCheckInData"),
            ("extraCheckinList", "[clz_Torappu_DefaultCheckInData_ExtraCheckinDailyInfo]"),
        ),
    ),
    "dict__string__clz_Torappu_DefaultCheckInData": (
        (
            ("key", "string"), ("value", "clz_Torappu_DefaultCheckInData"),
        ),
    ),
    "clz_Torappu_AllPlayerCheckinData_DailyInfo": (
        (
            ("itemList", "[clz_Torappu_ItemBundle]"), ("order", "int"), ("keyItem", "bool"), ("showItemOrder", "int"),
        ),
    ),
    "dict__int__clz_Torappu_AllPlayerCheckinData_DailyInfo": (
        (
            ("key", "int"), ("value", "clz_Torappu_AllPlayerCheckinData_DailyInfo"),
        ),
    ),
    "clz_Torappu_AllPlayerCheckinData_PublicBehaviour": (
        (
            ("sortId", "int"), ("allBehaviorId", "string"), ("displayOrder", "int"), ("allBehaviorDesc", "string"),
            ("requiringValue", "int"), ("requireRepeatCompletion", "bool"), ("rewardReceivedDesc", "string"),
            ("rewards", "[clz_Torappu_ItemBundle]"),
        ),
    ),
    "dict__string__clz_Torappu_AllPlayerCheckinData_PublicBehaviour": (
        (
            ("key", "string"), ("value", "clz_Torappu_AllPlayerCheckinData_PublicBehaviour"),
        ),
    ),
    "clz_Torappu_AllPlayerCheckinData_PersonalBehaviour": (
        (
            ("sortId", "int"), ("personalBehaviorId", "string"), ("displayOrder", "int"),
            ("requireRepeatCompletion", "bool"), ("desc", "string"),
        ),
    ),
    "dict__string__clz_Torappu_AllPlayerCheckinData_PersonalBehaviour": (
        (
            ("key", "string"), ("value", "clz_Torappu_AllPlayerCheckinData_PersonalBehaviour"),
        ),
    ),
    "clz_Torappu_AllPlayerCheckinData_ConstData": (
        (
            ("characterName", "string"), ("skinName", "string"),
        ),
    ),
    "clz_Torappu_AllPlayerCheckinData": (
        (
            ("checkInList", "[dict__int__clz_Torappu_AllPlayerCheckinData_DailyInfo]"),
            ("apSupplyOutOfDateDict", "[dict__string__long]"),
            ("pubBhvs", "[dict__string__clz_Torappu_AllPlayerCheckinData_PublicBehaviour]"),
            ("personalBhvs", "[dict__string__clz_Torappu_AllPlayerCheckinData_PersonalBehaviour]"),
            ("constData", "clz_Torappu_AllPlayerCheckinData_ConstData"),
        ),
    ),
    "dict__string__clz_Torappu_AllPlayerCheckinData": (
        (
            ("key", "string"), ("value", "clz_Torappu_AllPlayerCheckinData"),
        ),
    ),
    "clz_Torappu_VersusCheckInData_DailyInfo": (
        (
            ("rewardList", "[clz_Torappu_ItemBundle]"), ("order", "int"),
        ),
    ),
    "dict__int__clz_Torappu_VersusCheckInData_DailyInfo": (
        (
            ("key", "int"), ("value", "clz_Torappu_VersusCheckInData_DailyInfo"),
        ),
    ),
    "clz_Torappu_VersusCheckInData_VoteData": (
        (
            ("plSweetNum", "int"), ("plSaltyNum", "int"), ("plTaste", "int"),
        ),
    ),
    "clz_Torappu_VersusCheckInData_TasteInfoData": (
        (
            ("plTaste", "int"), ("tasteType", "enum__Torappu_VersusCheckInData_TasteType"), ("tasteText", "string"),
        ),
    ),
    "dict__int__clz_Torappu_VersusCheckInData_TasteInfoData": (
        (
            ("key", "int"), ("value", "clz_Torappu_VersusCheckInData_TasteInfoData"),
        ),
    ),
    "clz_Torappu_VersusCheckInData_TasteRewardData": (
        (
            ("tasteType", "enum__Torappu_VersusCheckInData_TasteType"), ("rewardItem", "clz_Torappu_ItemBundle"),
        ),
    ),
    "dict__enum__Torappu_VersusCheckInData_TasteType__clz_Torappu_VersusCheckInData_TasteRewardData": (
        (
            ("key", "enum__Torappu_VersusCheckInData_TasteType"),
            ("value", "clz_Torappu_VersusCheckInData_TasteRewardData"),
        ),
    ),
    "clz_Torappu_VersusCheckInData": (
        (
            ("checkInDict", "[dict__int__clz_Torappu_VersusCheckInData_DailyInfo]"),
            ("voteTasteList", "[clz_Torappu_VersusCheckInData_VoteData]"),
            ("tasteInfoDict", "[dict__int__clz_Torappu_VersusCheckInData_TasteInfoData]"),
            ("tasteRewardDict", "[dict__enum__Torappu_VersusCheckInData_TasteType__clz_Torappu_VersusCheckInData_TasteRewardData]"),
            ("apSupplyOutOfDateDict", "[dict__string__long]"), ("versusTotalDays", "int"), ("ruleText", "string"),
        ),
    ),
    "dict__string__clz_Torappu_VersusCheckInData": (
        (
            ("key", "string"), ("value", "clz_Torappu_VersusCheckInData"),
        ),
    ),
    "clz_Torappu_Act3D0Data_CampBasicInfo": (
        (
            ("campId", "string"), ("campName", "string"), ("campDesc", "string"), ("rewardDesc", "string"),
        ),
    ),
    "dict__string__clz_Torappu_Act3D0Data_CampBasicInfo": (
        (
            ("key", "string"), ("value", "clz_Torappu_Act3D0Data_CampBasicInfo"),
        ),
    ),
    "clz_Torappu_Act3D0Data_LimitedPoolDetailInfo_PoolItemInfo": (
        (
            ("goodId", "string"), ("itemInfo", "clz_Torappu_ItemBundle"),
            ("goodType", "enum__Torappu_Act3D0Data_GoodType"), ("perCount", "int"), ("totalCount", "int"),
            ("weight", "int"), ("type", "string"), ("orderId", "int"),
        ),
    ),
    "clz_Torappu_Act3D0Data_LimitedPoolDetailInfo": (
        (
            ("poolId", "string"), ("poolItemInfo", "[clz_Torappu_Act3D0Data_LimitedPoolDetailInfo_PoolItemInfo]"),
        ),
    ),
    "dict__string__clz_Torappu_Act3D0Data_LimitedPoolDetailInfo": (
        (
            ("key", "string"), ("value", "clz_Torappu_Act3D0Data_LimitedPoolDetailInfo"),
        ),
    ),
    "clz_Torappu_Act3D0Data_InfinitePoolDetailInfo_PoolItemInfo": (
        (
            ("goodId", "string"), ("goodType", "enum__Torappu_Act3D0Data_GoodType"),
            ("itemInfo", "clz_Torappu_ItemBundle"), ("perCount", "int"), ("weight", "int"), ("type", "string"),
            ("orderId", "int"),
        ),
    ),
    "clz_Torappu_Act3D0Data_InfinitePoolDetailInfo": (
        (
            ("poolId", "string"), ("poolItemInfo", "[clz_Torappu_Act3D0Data_InfinitePoolDetailInfo_PoolItemInfo]"),
        ),
    ),
    "dict__string__clz_Torappu_Act3D0Data_InfinitePoolDetailInfo": (
        (
            ("key", "string"), ("value", "clz_Torappu_Act3D0Data_InfinitePoolDetailInfo"),
        ),
    ),
    "dict__string__int": (
        (
            ("key", "string"), ("value", "int"),
        ),
    ),
    "clz_Torappu_Act3D0Data_InfinitePoolPercent": (
        (
            ("percentDict", "[dict__string__int]"),
        ),
    ),
    "dict__string__clz_Torappu_Act3D0Data_InfinitePoolPercent": (
        (
            ("key", "string"), ("value", "clz_Torappu_Act3D0Data_InfinitePoolPercent"),
        ),
    ),
    "dict__string__clz_Torappu_ItemBundle": (
        (
            ("key", "string"), ("value", "clz_Torappu_ItemBundle"),
        ),
    ),
    "clz_Torappu_Act3D0Data_CampItemMapInfo": (
        (
            ("goodId", "string"), ("itemDict", "[dict__string__clz_Torappu_ItemBundle]"),
        ),
    ),
    "dict__string__clz_Torappu_Act3D0Data_CampItemMapInfo": (
        (
            ("key", "string"), ("value", "clz_Torappu_Act3D0Data_CampItemMapInfo"),
        ),
    ),
    "clz_Torappu_Act3D0Data_ClueInfo": (
        (
            ("itemId", "string"), ("campId", "string"), ("orderId", "int"), ("imageId", "string"),
        ),
    ),
    "dict__string__clz_Torappu_Act3D0Data_ClueInfo": (
        (
            ("key", "string"), ("value", "clz_Torappu_Act3D0Data_ClueInfo"),
        ),
    ),
    "clz_Torappu_Act3D0Data_MileStoneInfo": (
        (
            ("mileStoneId", "string"), ("orderId", "int"), ("mileStoneType", "enum__Torappu_Act3D0Data_GoodType"),
            ("normalItem", "clz_Torappu_ItemBundle"), ("specialItemDict", "[dict__string__clz_Torappu_ItemBundle]"),
            ("tokenNum", "int"),
        ),
    ),
    "clz_Torappu_Act3D0Data_GachaBoxInfo": (
        (
            ("gachaBoxId", "string"), ("boxType", "enum__Torappu_Act3D0Data_GachaBoxType"), ("keyGoodId", "string"),
            ("tokenId", "clz_Torappu_ItemBundle"), ("tokenNumOnce", "int"), ("unlockImg", "string"),
            ("nextGachaBoxInfoId", "string"),
        ),
    ),
    "clz_Torappu_Act3D0Data_CampInfo": (
        (
            ("campId", "string"), ("campChineseName", "string"),
        ),
    ),
    "dict__string__clz_Torappu_Act3D0Data_CampInfo": (
        (
            ("key", "string"), ("value", "clz_Torappu_Act3D0Data_CampInfo"),
        ),
    ),
    "clz_Torappu_Act3D0Data_ZoneDescInfo": (
        (
            ("zoneId", "string"), ("lockedText", "string"),
        ),
    ),
    "dict__string__clz_Torappu_Act3D0Data_ZoneDescInfo": (
        (
            ("key", "string"), ("value", "clz_Torappu_Act3D0Data_ZoneDescInfo"),
        ),
    ),
    "clz_Torappu_CommonFavorUpInfo": (
        (
            ("charId", "string"), ("displayStartTime", "long"), ("displayEndTime", "long"),
        ),
    ),
    "dict__string__clz_Torappu_CommonFavorUpInfo": (
        (
            ("key", "string"), ("value", "clz_Torappu_CommonFavorUpInfo"),
        ),
    ),
    "clz_Torappu_Act3D0Data": (
        (
            ("campBasicInfo", "[dict__string__clz_Torappu_Act3D0Data_CampBasicInfo]"),
            ("limitedPoolList", "[dict__string__clz_Torappu_Act3D0Data_LimitedPoolDetailInfo]"),
            ("infinitePoolList", "[dict__string__clz_Torappu_Act3D0Data_InfinitePoolDetailInfo]"),
            ("infinitePercent", "[dict__string__clz_Torappu_Act3D0Data_InfinitePoolPercent]"),
            ("campItemMapInfo", "[dict__string__clz_Torappu_Act3D0Data_CampItemMapInfo]"),
            ("clueInfo", "[dict__string__clz_Torappu_Act3D0Data_ClueInfo]"),
            ("mileStoneInfo", "[clz_Torappu_Act3D0Data_MileStoneInfo]"), ("mileStoneTokenId", "string"),
            ("coinTokenId", "string"), ("etTokenId", "string"),
            ("gachaBoxInfo", "[clz_Torappu_Act3D0Data_GachaBoxInfo]"),
            ("campInfo", "[dict__string__clz_Torappu_Act3D0Data_CampInfo]"),
            ("zoneDesc", "[dict__string__clz_Torappu_Act3D0Data_ZoneDescInfo]"),
            ("favorUpList", "[dict__string__clz_Torappu_CommonFavorUpInfo]"),
        ),
    ),
    "dict__string__clz_Torappu_Act3D0Data": (
        (
            ("key", "string"), ("value", "clz_Torappu_Act3D0Data"),
        ),
    ),
    "clz_Torappu_Act4D0Data_MileStoneItemInfo": (
        (
            ("mileStoneId", "string"), ("orderId", "int"), ("tokenNum", "int"), ("item", "clz_Torappu_ItemBundle"),
        ),
    ),
    "clz_Torappu_Act4D0Data_MileStoneStoryInfo": (
        (
            ("mileStoneId", "string"), ("orderId", "int"), ("tokenNum", "int"), ("storyKey", "string"),
            ("desc", "string"),
        ),
    ),
    "clz_Torappu_Act4D0Data_StoryInfo": (
        (
            ("storyKey", "string"), ("storyId", "string"), ("storySort", "string"), ("storyName", "string"),
            ("lockDesc", "string"), ("storyDesc", "string"),
        ),
    ),
    "clz_Torappu_Act4D0Data_StageJumpInfo": (
        (
            ("stageKey", "string"), ("zoneId", "string"), ("stageId", "string"), ("unlockDesc", "string"),
            ("lockDesc", "string"),
        ),
    ),
    "clz_Torappu_Act4D0Data": (
        (
            ("mileStoneItemList", "[clz_Torappu_Act4D0Data_MileStoneItemInfo]"),
            ("mileStoneStoryList", "[clz_Torappu_Act4D0Data_MileStoneStoryInfo]"),
            ("storyInfoList", "[clz_Torappu_Act4D0Data_StoryInfo]"),
            ("stageInfo", "[clz_Torappu_Act4D0Data_StageJumpInfo]"), ("tokenItem", "clz_Torappu_ItemBundle"),
            ("charStoneId", "string"), ("apSupplyOutOfDateDict", "[dict__string__long]"),
            ("extraDropZones", "[string]"),
        ),
    ),
    "dict__string__clz_Torappu_Act4D0Data": (
        (
            ("key", "string"), ("value", "clz_Torappu_Act4D0Data"),
        ),
    ),
    "clz_Torappu_MileStoneInfo": (
        (
            ("mileStoneId", "string"), ("orderId", "int"), ("tokenNum", "int"),
            ("mileStoneType", "enum__Torappu_MileStoneInfo_GoodType"), ("normalItem", "clz_Torappu_ItemBundle"),
            ("IsBonus", "int"),
        ),
    ),
    "clz_Torappu_Act5D0Data_ZoneDescInfo": (
        (
            ("zoneId", "string"), ("lockedText", "string"),
        ),
    ),
    "dict__string__clz_Torappu_Act5D0Data_ZoneDescInfo": (
        (
            ("key", "string"), ("value", "clz_Torappu_Act5D0Data_ZoneDescInfo"),
        ),
    ),
    "clz_Torappu_Act5D0Data_MissionExtraInfo": (
        (
            ("difficultLevel", "int"), ("levelDesc", "string"), ("sortId", "int"),
        ),
    ),
    "dict__string__clz_Torappu_Act5D0Data_MissionExtraInfo": (
        (
            ("key", "string"), ("value", "clz_Torappu_Act5D0Data_MissionExtraInfo"),
        ),
    ),
    "clz_Torappu_Act5D0Data": (
        (
            ("mileStoneInfo", "[clz_Torappu_MileStoneInfo]"), ("mileStoneTokenId", "string"),
            ("zoneDesc", "[dict__string__clz_Torappu_Act5D0Data_ZoneDescInfo]"),
            ("missionExtraList", "[dict__string__clz_Torappu_Act5D0Data_MissionExtraInfo]"), ("spReward", "string"),
        ),
    ),
    "dict__string__clz_Torappu_Act5D0Data": (
        (
            ("key", "string"), ("value", "clz_Torappu_Act5D0Data"),
        ),
    ),
    "clz_Torappu_Act5D1Data_RuneStageData": (
        (
            ("stageId", "string"), ("levelId", "string"), ("code", "string"), ("name", "string"),
            ("loadingPicId", "string"), ("description", "string"), ("picId", "string"),
        ),
    ),
    "clz_Torappu_Act5D1Data_RuneRecurrentStateData": (
        (
            ("runeReId", "string"), ("stageId", "string"), ("slotId", "int"), ("startTime", "long"),
            ("endTime", "long"), ("runeList", "[string]"), ("isAvail", "bool"), ("warningPoint", "int"),
        ),
    ),
    "clz_Torappu_Act5D1Data_RuneUnlockData": (
        (
            ("runeId", "string"), ("priceItem", "clz_Torappu_ItemBundle"), ("runeName", "string"),
            ("bgPic", "string"), ("runeDesc", "string"), ("sortId", "int"), ("iconId", "string"),
        ),
    ),
    "dict__string__list_clz_Torappu_Act5D1Data_RuneUnlockData": (
        (
            ("key", "string"), ("value", "[clz_Torappu_Act5D1Data_RuneUnlockData]"),
        ),
    ),
    "clz_Torappu_Act5D1Data_RuneReleaseData": (
        (
            ("runeId", "string"), ("stageId", "string"), ("releaseTime", "long"),
        ),
    ),
    "dict__string__bool": (
        (
            ("key", "string"), ("value", "bool"),
        ),
    ),
    "clz_Torappu_Act5D1Data_ShopGood": (
        (
            ("goodId", "string"), ("slotId", "int"), ("price", "int"), ("availCount", "int"),
            ("item", "clz_Torappu_ItemBundle"), ("progressGoodId", "string"),
            ("goodType", "enum__Torappu_Act5D1Data_GoodType"), ("rarity", "string"),
        ),
    ),
    "dict__string__clz_Torappu_Act5D1Data_ShopGood": (
        (
            ("key", "string"), ("value", "clz_Torappu_Act5D1Data_ShopGood"),
        ),
    ),
    "clz_Torappu_Act5D1Data_ProgessGoodItem": (
        (
            ("order", "int"), ("price", "int"), ("displayName", "string"), ("item", "clz_Torappu_ItemBundle"),
        ),
    ),
    "dict__string__list_clz_Torappu_Act5D1Data_ProgessGoodItem": (
        (
            ("key", "string"), ("value", "[clz_Torappu_Act5D1Data_ProgessGoodItem]"),
        ),
    ),
    "clz_Torappu_Act5D1Data_ShopData": (
        (
            ("shopGoods", "[dict__string__clz_Torappu_Act5D1Data_ShopGood]"),
            ("progressGoods", "[dict__string__list_clz_Torappu_Act5D1Data_ProgessGoodItem]"),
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
    "clz_Torappu_RuneTable_RuneStageExtraData": (
        (
            ("stageId", "string"), ("runes", "[clz_Torappu_RuneTable_PackedRuneData]"),
        ),
    ),
    "clz_Torappu_Act5D1Data": (
        (
            ("stageCommonData", "[clz_Torappu_Act5D1Data_RuneStageData]"),
            ("runeStageData", "[clz_Torappu_Act5D1Data_RuneRecurrentStateData]"),
            ("runeUnlockDict", "[dict__string__list_clz_Torappu_Act5D1Data_RuneUnlockData]"),
            ("runeReleaseData", "[clz_Torappu_Act5D1Data_RuneReleaseData]"),
            ("missionData", "[clz_Torappu_MissionData]"), ("missionGroup", "[clz_Torappu_MissionGroup]"),
            ("useBenefitMissionDict", "[dict__string__bool]"), ("shopData", "clz_Torappu_Act5D1Data_ShopData"),
            ("coinItemId", "string"), ("ptItemId", "string"),
            ("stageRune", "[clz_Torappu_RuneTable_RuneStageExtraData]"), ("showRuneMissionList", "[string]"),
        ),
    ),
    "dict__string__clz_Torappu_Act5D1Data": (
        (
            ("key", "string"), ("value", "clz_Torappu_Act5D1Data"),
        ),
    ),
    "clz_Torappu_ActivityCollectionData_CollectionInfo": (
        (
            ("id", "int"), ("itemType", "enum__Torappu_ItemType"), ("itemId", "string"), ("itemCnt", "int"),
            ("pointId", "string"), ("pointCnt", "int"), ("isBonus", "bool"), ("pngName", "string"),
            ("pngSort", "int"), ("isShow", "bool"), ("showInList", "bool"), ("showIconBG", "bool"),
            ("isBonusShow", "bool"),
        ),
    ),
    "clz_Torappu_ActivityCollectionData_Consts": (
        (
            ("showJumpBtn", "bool"), ("jumpBtnType", "enum__Torappu_ActivityCollectionData_JumpType"),
            ("jumpBtnParam1", "string"), ("jumpBtnParam2", "string"), ("dailyTaskDisabled", "bool"),
            ("dailyTaskStartTime", "long"), ("isSimpleMode", "bool"),
        ),
    ),
    "clz_Torappu_ActivityCollectionData": (
        (
            ("collections", "[clz_Torappu_ActivityCollectionData_CollectionInfo]"),
            ("apSupplyOutOfDateDict", "[dict__string__long]"),
            ("consts", "clz_Torappu_ActivityCollectionData_Consts"),
        ),
    ),
    "dict__string__clz_Torappu_ActivityCollectionData": (
        (
            ("key", "string"), ("value", "clz_Torappu_ActivityCollectionData"),
        ),
    ),
    "clz_Torappu_Act9D0Data_ZoneDescInfo": (
        (
            ("zoneId", "string"), ("unlockText", "string"), ("displayStartTime", "long"),
        ),
    ),
    "dict__string__clz_Torappu_Act9D0Data_ZoneDescInfo": (
        (
            ("key", "string"), ("value", "clz_Torappu_Act9D0Data_ZoneDescInfo"),
        ),
    ),
    "clz_Torappu_Act9D0Data_FavorUpInfo": (
        (
            ("charId", "string"), ("displayStartTime", "long"), ("displayEndTime", "long"),
        ),
    ),
    "dict__string__clz_Torappu_Act9D0Data_FavorUpInfo": (
        (
            ("key", "string"), ("value", "clz_Torappu_Act9D0Data_FavorUpInfo"),
        ),
    ),
    "clz_Torappu_Act9D0Data_SubMissionInfo": (
        (
            ("missionId", "string"), ("missionTitle", "string"), ("sortId", "int"), ("missionIndex", "string"),
        ),
    ),
    "dict__string__clz_Torappu_Act9D0Data_SubMissionInfo": (
        (
            ("key", "string"), ("value", "clz_Torappu_Act9D0Data_SubMissionInfo"),
        ),
    ),
    "clz_Torappu_Act9D0Data_ActivityNewsStyleInfo": (
        (
            ("typeId", "string"), ("typeName", "string"), ("typeLogo", "string"), ("typeMainLogo", "string"),
        ),
    ),
    "clz_Torappu_Act9D0Data_ActivityNewsLine": (
        (
            ("lineType", "enum__Torappu_Act9D0Data_ActivityNewsLineType"), ("content", "string"),
        ),
    ),
    "clz_Torappu_Act9D0Data_ActivityNewsInfo": (
        (
            ("newsId", "string"), ("newsSortId", "int"),
            ("styleInfo", "clz_Torappu_Act9D0Data_ActivityNewsStyleInfo"), ("preposedStage", "string"),
            ("titlePic", "string"), ("newsTitle", "string"), ("newsInfShow", "int"), ("newsFrom", "string"),
            ("newsText", "string"), ("newsParam1", "int"), ("newsParam2", "int"), ("newsParam3", "float"),
            ("newsLines", "[clz_Torappu_Act9D0Data_ActivityNewsLine]"),
        ),
    ),
    "dict__string__clz_Torappu_Act9D0Data_ActivityNewsInfo": (
        (
            ("key", "string"), ("value", "clz_Torappu_Act9D0Data_ActivityNewsInfo"),
        ),
    ),
    "clz_Torappu_Act9D0Data_ActivityNewsServerInfo": (
        (
            ("newsId", "string"), ("preposedStage", "string"),
        ),
    ),
    "dict__string__clz_Torappu_Act9D0Data_ActivityNewsServerInfo": (
        (
            ("key", "string"), ("value", "clz_Torappu_Act9D0Data_ActivityNewsServerInfo"),
        ),
    ),
    "clz_Torappu_Act9D0Data_Act9D0ConstData": (
        (
            ("campaignEnemyCnt", "int"), ("campaignStageId", "string"),
        ),
    ),
    "clz_Torappu_Act9D0Data": (
        (
            ("tokenItemId", "string"), ("zoneDescList", "[dict__string__clz_Torappu_Act9D0Data_ZoneDescInfo]"),
            ("favorUpList", "[dict__string__clz_Torappu_Act9D0Data_FavorUpInfo]"),
            ("subMissionInfo", "[dict__string__clz_Torappu_Act9D0Data_SubMissionInfo]"), ("hasSubMission", "bool"),
            ("apSupplyOutOfDateDict", "[dict__string__long]"),
            ("newsInfoList", "[dict__string__clz_Torappu_Act9D0Data_ActivityNewsInfo]"),
            ("newsServerInfoList", "[dict__string__clz_Torappu_Act9D0Data_ActivityNewsServerInfo]"),
            ("miscHub", "[dict__string__string]"), ("constData", "clz_Torappu_Act9D0Data_Act9D0ConstData"),
        ),
    ),
    "dict__string__clz_Torappu_Act9D0Data": (
        (
            ("key", "string"), ("value", "clz_Torappu_Act9D0Data"),
        ),
    ),
    "clz_Torappu_Act12SideData_ConstData": (
        (
            ("recycleRewardThreshold", "int"), ("charmRepoUnlockStageId", "string"), ("recycleLowThreshold", "int"),
            ("recycleMediumThreshold", "int"), ("recycleHighThreshold", "int"), ("autoGetCharmId", "string"),
            ("fogStageId", "string"), ("fogUnlockStageId", "string"), ("fogUnlockTs", "long"),
            ("fogUnlockDesc", "string"),
        ),
    ),
    "clz_Torappu_Act12SideData_ZoneAdditionData": (
        (
            ("zoneId", "string"), ("unlockText", "string"), ("zoneClass", "enum__Torappu_Act12SideData_ActZoneClass"),
        ),
    ),
    "clz_Torappu_Act12SideData_MissionDescInfo": (
        (
            ("zoneClass", "enum__Torappu_Act12SideData_ActZoneClass"), ("specialMissionDesc", "string"),
            ("needLock", "bool"), ("unlockHint", "string"), ("unlockStage", "string"),
        ),
    ),
    "dict__string__clz_Torappu_Act12SideData_MissionDescInfo": (
        (
            ("key", "string"), ("value", "clz_Torappu_Act12SideData_MissionDescInfo"),
        ),
    ),
    "clz_Torappu_Act12SideData_MileStoneInfo": (
        (
            ("mileStoneId", "string"), ("orderId", "int"), ("tokenNum", "int"), ("item", "clz_Torappu_ItemBundle"),
            ("isPrecious", "bool"), ("mileStoneStage", "int"),
        ),
    ),
    "clz_Torappu_Act12SideData_PhotoInfo": (
        (
            ("picId", "string"), ("picName", "string"), ("mileStoneId", "string"), ("picDesc", "string"),
            ("jumpStageId", "string"),
        ),
    ),
    "dict__string__clz_Torappu_Act12SideData_PhotoInfo": (
        (
            ("key", "string"), ("value", "clz_Torappu_Act12SideData_PhotoInfo"),
        ),
    ),
    "clz_Torappu_Act12SideData_RecycleDialogData": (
        (
            ("dialogType", "enum__Torappu_Act12SideData_RecycleDialogType"), ("dialog", "string"),
            ("dialogExpress", "enum__Torappu_Act12SideData_RecycleAnimationState"),
        ),
    ),
    "dict__enum__Torappu_Act12SideData_RecycleDialogType__list_clz_Torappu_Act12SideData_RecycleDialogData": (
        (
            ("key", "enum__Torappu_Act12SideData_RecycleDialogType"),
            ("value", "[clz_Torappu_Act12SideData_RecycleDialogData]"),
        ),
    ),
    "clz_Torappu_Act12SideData": (
        (
            ("constData", "clz_Torappu_Act12SideData_ConstData"),
            ("zoneAdditionDataList", "[clz_Torappu_Act12SideData_ZoneAdditionData]"),
            ("missionDescList", "[dict__string__clz_Torappu_Act12SideData_MissionDescInfo]"),
            ("mileStoneInfoList", "[clz_Torappu_Act12SideData_MileStoneInfo]"),
            ("photoList", "[dict__string__clz_Torappu_Act12SideData_PhotoInfo]"),
            ("recycleDialogDict", "[dict__enum__Torappu_Act12SideData_RecycleDialogType__list_clz_Torappu_Act12SideData_RecycleDialogData]"),
        ),
    ),
    "dict__string__clz_Torappu_Act12SideData": (
        (
            ("key", "string"), ("value", "clz_Torappu_Act12SideData"),
        ),
    ),
    "list_int": (
        (
            ("values", "[int]"),
        ),
    ),
    "clz_Torappu_Act13SideData_ConstData": (
        (
            ("prestigeDescList", "[string]"), ("dailyRandomCount", "[list_int]"), ("dailyWeightInitial", "int"),
            ("dailyWeightComplete", "int"), ("agendaRecover", "int"), ("agendaMax", "int"), ("agendaHint", "int"),
            ("missionPoolMax", "int"), ("missionBoardMax", "int"), ("itemRandomList", "[clz_Torappu_ItemBundle]"),
            ("unlockPrestigeCond", "string"), ("hotSpotShowFlag", "long"),
        ),
    ),
    "clz_Torappu_Act13SideData_PrestigeData": (
        (
            ("rank", "enum__Torappu_Act13SideData_PrestigeRank"), ("threshold", "int"),
            ("reward", "clz_Torappu_ItemBundle"), ("newsCount", "int"), ("archiveCount", "int"), ("avgCount", "int"),
        ),
    ),
    "dict__int__clz_Torappu_ItemBundle": (
        (
            ("key", "int"), ("value", "clz_Torappu_ItemBundle"),
        ),
    ),
    "clz_Torappu_Act13SideData_LongTermMissionGroupData": (
        (
            ("groupId", "string"), ("groupName", "string"), ("orgId", "string"), ("missionList", "[string]"),
        ),
    ),
    "clz_Torappu_Act13SideData_OrgSectionData": (
        (
            ("sectionName", "string"), ("sortId", "int"),
            ("groupData", "clz_Torappu_Act13SideData_LongTermMissionGroupData"),
        ),
    ),
    "clz_Torappu_Act13SideData_OrgData": (
        (
            ("orgId", "string"), ("orgName", "string"), ("orgEnName", "string"), ("openTime", "long"),
            ("principalIdList", "[string]"), ("prestigeList", "[clz_Torappu_Act13SideData_PrestigeData]"),
            ("agendaCount2PrestigeItemMap", "[dict__int__clz_Torappu_ItemBundle]"),
            ("orgSectionList", "[clz_Torappu_Act13SideData_OrgSectionData]"),
            ("prestigeItem", "clz_Torappu_ItemBundle"),
        ),
    ),
    "dict__string__clz_Torappu_Act13SideData_OrgData": (
        (
            ("key", "string"), ("value", "clz_Torappu_Act13SideData_OrgData"),
        ),
    ),
    "clz_Torappu_Act13SideData_PrincipalData": (
        (
            ("principalId", "string"), ("principalName", "string"), ("principalEnName", "string"),
            ("avgCharId", "string"), ("principalDescList", "[string]"),
        ),
    ),
    "dict__string__clz_Torappu_Act13SideData_PrincipalData": (
        (
            ("key", "string"), ("value", "clz_Torappu_Act13SideData_PrincipalData"),
        ),
    ),
    "clz_Torappu_Act13SideData_LongTermMissionData": (
        (
            ("missionName", "string"), ("groupId", "string"), ("principalId", "string"), ("finishedDesc", "string"),
            ("sectionSortId", "int"), ("haveStageBtn", "bool"), ("jumpStageId", "string"),
        ),
    ),
    "dict__string__clz_Torappu_Act13SideData_LongTermMissionData": (
        (
            ("key", "string"), ("value", "clz_Torappu_Act13SideData_LongTermMissionData"),
        ),
    ),
    "clz_Torappu_Act13SideData_DailyMissionData": (
        (
            ("id", "string"), ("sortId", "int"), ("description", "string"), ("missionName", "string"),
            ("template", "string"), ("templateType", "string"), ("param", "[string]"),
            ("rewards", "[clz_Torappu_MissionDisplayRewards]"), ("orgPool", "[string]"), ("rewardPool", "[string]"),
            ("jumpStageId", "string"), ("agendaCount", "int"),
        ),
    ),
    "clz_Torappu_Act13SideData_DailyMissionRewardGroupData": (
        (
            ("groupId", "string"), ("rewards", "[clz_Torappu_ItemBundle]"),
        ),
    ),
    "dict__string__clz_Torappu_Act13SideData_DailyMissionRewardGroupData": (
        (
            ("key", "string"), ("value", "clz_Torappu_Act13SideData_DailyMissionRewardGroupData"),
        ),
    ),
    "clz_Torappu_Act13SideData_ArchiveItemUnlockData": (
        (
            ("itemId", "string"), ("itemType", "enum__Torappu_ActArchiveType"),
            ("unlockCondition", "enum__Torappu_Act13SideData_UnlockCondition"), ("param1", "string"),
            ("param2", "string"),
        ),
    ),
    "dict__string__clz_Torappu_Act13SideData_ArchiveItemUnlockData": (
        (
            ("key", "string"), ("value", "clz_Torappu_Act13SideData_ArchiveItemUnlockData"),
        ),
    ),
    "clz_Torappu_ActivityTable_ActHiddenAreaPreposeStageData": (
        (
            ("stageId", "string"), ("unlockRank", "enum__Torappu_PlayerBattleRank"),
        ),
    ),
    "clz_Torappu_ActivityTable_ActivityHiddenAreaData": (
        (
            ("name", "string"), ("desc", "string"),
            ("preposedStage", "[clz_Torappu_ActivityTable_ActHiddenAreaPreposeStageData]"), ("preposedTime", "long"),
        ),
    ),
    "dict__string__clz_Torappu_ActivityTable_ActivityHiddenAreaData": (
        (
            ("key", "string"), ("value", "clz_Torappu_ActivityTable_ActivityHiddenAreaData"),
        ),
    ),
    "clz_Torappu_Act13SideData_ZoneAdditionData": (
        (
            ("unlockText", "string"), ("zoneClass", "enum__Torappu_Act13SideData_ActZoneClass"),
        ),
    ),
    "dict__string__clz_Torappu_Act13SideData_ZoneAdditionData": (
        (
            ("key", "string"), ("value", "clz_Torappu_Act13SideData_ZoneAdditionData"),
        ),
    ),
    "clz_Torappu_Act13SideData": (
        (
            ("constData", "clz_Torappu_Act13SideData_ConstData"),
            ("orgDataMap", "[dict__string__clz_Torappu_Act13SideData_OrgData]"),
            ("principalDataMap", "[dict__string__clz_Torappu_Act13SideData_PrincipalData]"),
            ("longTermMissionDataMap", "[dict__string__clz_Torappu_Act13SideData_LongTermMissionData]"),
            ("dailyMissionDataList", "[clz_Torappu_Act13SideData_DailyMissionData]"),
            ("dailyRewardGroupDataMap", "[dict__string__clz_Torappu_Act13SideData_DailyMissionRewardGroupData]"),
            ("archiveItemUnlockData", "[dict__string__clz_Torappu_Act13SideData_ArchiveItemUnlockData]"),
            ("hiddenAreaData", "[dict__string__clz_Torappu_ActivityTable_ActivityHiddenAreaData]"),
            ("zoneAddtionDataMap", "[dict__string__clz_Torappu_Act13SideData_ZoneAdditionData]"),
        ),
    ),
    "dict__string__clz_Torappu_Act13SideData": (
        (
            ("key", "string"), ("value", "clz_Torappu_Act13SideData"),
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
    "clz_Torappu_ActivityLoginData": (
        (
            ("description", "string"), ("itemList", "[clz_Torappu_ItemBundle]"),
            ("apSupplyOutOfDateDict", "[dict__string__long]"),
        ),
    ),
    "dict__string__clz_Torappu_ActivityLoginData": (
        (
            ("key", "string"), ("value", "clz_Torappu_ActivityLoginData"),
        ),
    ),
    "clz_Torappu_ActivitySwitchCheckinConstData": (
        (
            ("activityTime", "string"), ("activityRule", "string"),
        ),
    ),
    "clz_Torappu_ActivitySwitchCheckinRewardItemShowData": (
        (
            ("itemBundle", "clz_Torappu_ItemBundle"), ("isMainReward", "bool"),
        ),
    ),
    "clz_Torappu_ActivitySwitchCheckinMainRewardShowData": (
        (
            ("mainRewardPicId", "string"), ("mainRewardName", "string"), ("mainRewardCount", "int"),
            ("hasTip", "bool"), ("tipItemBundle", "clz_Torappu_ItemBundle"),
        ),
    ),
    "clz_Torappu_ActivitySwitchCheckinRewardShowData": (
        (
            ("checkinId", "string"), ("rewardsTitle", "string"),
            ("rewardShowItemDatas", "[clz_Torappu_ActivitySwitchCheckinRewardItemShowData]"),
            ("mainRewardShowData", "clz_Torappu_ActivitySwitchCheckinMainRewardShowData"),
        ),
    ),
    "dict__string__clz_Torappu_ActivitySwitchCheckinRewardShowData": (
        (
            ("key", "string"), ("value", "clz_Torappu_ActivitySwitchCheckinRewardShowData"),
        ),
    ),
    "clz_Torappu_ActivitySwitchCheckinData": (
        (
            ("constData", "clz_Torappu_ActivitySwitchCheckinConstData"),
            ("rewards", "[dict__string__list_clz_Torappu_ItemBundle]"),
            ("rewardShowDatas", "[dict__string__clz_Torappu_ActivitySwitchCheckinRewardShowData]"),
            ("apSupplyOutOfDateDict", "[dict__string__long]"), ("sortIdDict", "[dict__string__int]"),
        ),
    ),
    "dict__string__clz_Torappu_ActivitySwitchCheckinData": (
        (
            ("key", "string"), ("value", "clz_Torappu_ActivitySwitchCheckinData"),
        ),
    ),
    "clz_Torappu_ActivityMiniStoryData_ZoneDescInfo": (
        (
            ("zoneId", "string"), ("unlockText", "string"),
        ),
    ),
    "dict__string__clz_Torappu_ActivityMiniStoryData_ZoneDescInfo": (
        (
            ("key", "string"), ("value", "clz_Torappu_ActivityMiniStoryData_ZoneDescInfo"),
        ),
    ),
    "clz_Torappu_ActivityMiniStoryData_FavorUpInfo": (
        (
            ("charId", "string"), ("displayStartTime", "long"), ("displayEndTime", "long"),
        ),
    ),
    "dict__string__clz_Torappu_ActivityMiniStoryData_FavorUpInfo": (
        (
            ("key", "string"), ("value", "clz_Torappu_ActivityMiniStoryData_FavorUpInfo"),
        ),
    ),
    "clz_Torappu_ActivityMiniStoryData": (
        (
            ("tokenItemId", "string"),
            ("zoneDescList", "[dict__string__clz_Torappu_ActivityMiniStoryData_ZoneDescInfo]"),
            ("favorUpList", "[dict__string__clz_Torappu_ActivityMiniStoryData_FavorUpInfo]"),
            ("extraDropZoneList", "[string]"),
        ),
    ),
    "dict__string__clz_Torappu_ActivityMiniStoryData": (
        (
            ("key", "string"), ("value", "clz_Torappu_ActivityMiniStoryData"),
        ),
    ),
    "clz_Torappu_ActivityRoguelikeData_OuterBuffUnlockInfo": (
        (
            ("buffLevel", "int"), ("name", "string"), ("iconId", "string"), ("description", "string"),
            ("usage", "string"), ("itemId", "string"), ("itemType", "enum__Torappu_ItemType"), ("cost", "int"),
        ),
    ),
    "dict__int__clz_Torappu_ActivityRoguelikeData_OuterBuffUnlockInfo": (
        (
            ("key", "int"), ("value", "clz_Torappu_ActivityRoguelikeData_OuterBuffUnlockInfo"),
        ),
    ),
    "clz_Torappu_ActivityRoguelikeData_OuterBuffUnlockInfoData": (
        (
            ("buffId", "string"),
            ("buffUnlockInfos", "[dict__int__clz_Torappu_ActivityRoguelikeData_OuterBuffUnlockInfo]"),
        ),
    ),
    "dict__string__clz_Torappu_ActivityRoguelikeData_OuterBuffUnlockInfoData": (
        (
            ("key", "string"), ("value", "clz_Torappu_ActivityRoguelikeData_OuterBuffUnlockInfoData"),
        ),
    ),
    "clz_Torappu_ActivityRoguelikeData_MileStoneItemInfo": (
        (
            ("mileStoneId", "string"), ("orderId", "int"), ("tokenNum", "int"), ("item", "clz_Torappu_ItemBundle"),
        ),
    ),
    "clz_Torappu_ActivityTable_CustomUnlockCond": (
        (
            ("actId", "string"), ("stageId", "string"),
        ),
    ),
    "clz_Torappu_ActivityRoguelikeData": (
        (
            ("outBuffInfos", "[dict__string__clz_Torappu_ActivityRoguelikeData_OuterBuffUnlockInfoData]"),
            ("apSupplyOutOfDateDict", "[dict__string__long]"), ("outerBuffToken", "string"), ("shopToken", "string"),
            ("relicUnlockTime", "long"), ("milestoneTokenRatio", "float"), ("outerBuffTokenRatio", "float"),
            ("relicTokenRatio", "float"), ("relicOuterBuffTokenRatio", "float"), ("reOpenCoolDown", "int"),
            ("tokenItem", "clz_Torappu_ItemBundle"), ("charStoneId", "string"),
            ("milestone", "[clz_Torappu_ActivityRoguelikeData_MileStoneItemInfo]"),
            ("unlockConds", "[clz_Torappu_ActivityTable_CustomUnlockCond]"),
        ),
    ),
    "dict__string__clz_Torappu_ActivityRoguelikeData": (
        (
            ("key", "string"), ("value", "clz_Torappu_ActivityRoguelikeData"),
        ),
    ),
    "clz_Torappu_ActivityInterlockData_StageAdditionData": (
        (
            ("stageId", "string"), ("stageType", "enum__Torappu_ActivityInterlockData_InterlockStageType"),
            ("lockStageKey", "string"), ("lockSortIndex", "int"),
        ),
    ),
    "dict__string__clz_Torappu_ActivityInterlockData_StageAdditionData": (
        (
            ("key", "string"), ("value", "clz_Torappu_ActivityInterlockData_StageAdditionData"),
        ),
    ),
    "clz_Torappu_ActivityInterlockData_TreasureMonsterData": (
        (
            ("lockStageKey", "string"), ("enemyId", "string"), ("enemyName", "string"), ("enemyIcon", "string"),
            ("enemyDescription", "string"),
        ),
    ),
    "dict__string__clz_Torappu_ActivityInterlockData_TreasureMonsterData": (
        (
            ("key", "string"), ("value", "clz_Torappu_ActivityInterlockData_TreasureMonsterData"),
        ),
    ),
    "clz_Torappu_SharedCharData_SharedCharSkillData": (
        (
            ("skillId", "string"), ("specializeLevel", "int"),
        ),
    ),
    "clz_Torappu_SharedCharData_CharEquipInfo": (
        (
            ("locked", "bool"), ("level", "int"),
        ),
    ),
    "dict__string__clz_Torappu_SharedCharData_CharEquipInfo": (
        (
            ("key", "string"), ("value", "clz_Torappu_SharedCharData_CharEquipInfo"),
        ),
    ),
    "clz_Torappu_SharedCharData_TmplData": (
        (
            ("skillIndex", "int"), ("skinId", "string"),
            ("skills", "[clz_Torappu_SharedCharData_SharedCharSkillData]"), ("currentEquip", "string"),
            ("equip", "[dict__string__clz_Torappu_SharedCharData_CharEquipInfo]"),
        ),
    ),
    "dict__string__clz_Torappu_SharedCharData_TmplData": (
        (
            ("key", "string"), ("value", "clz_Torappu_SharedCharData_TmplData"),
        ),
    ),
    "clz_Torappu_SharedCharData": (
        (
            ("charId", "string"), ("potentialRank", "int"), ("skillIndex", "int"), ("skinId", "string"),
            ("skills", "[clz_Torappu_SharedCharData_SharedCharSkillData]"), ("currentEquip", "string"),
            ("equip", "[dict__string__clz_Torappu_SharedCharData_CharEquipInfo]"), ("mainSkillLvl", "int"),
            ("evolvePhase", "int"), ("level", "int"), ("favorPoint", "int"), ("crisisRecord", "[dict__string__int]"),
            ("crisisV2Record", "[dict__string__int]"), ("currentTmpl", "string"),
            ("tmpl", "[dict__string__clz_Torappu_SharedCharData_TmplData]"),
        ),
    ),
    "clz_Torappu_ActivityInterlockData_MileStoneItemInfo": (
        (
            ("mileStoneId", "string"), ("orderId", "int"), ("tokenNum", "int"), ("item", "clz_Torappu_ItemBundle"),
        ),
    ),
    "clz_Torappu_ActivityInterlockData_FinalStageProgressData": (
        (
            ("stageId", "string"), ("killCnt", "int"), ("apCost", "int"), ("favor", "int"), ("exp", "int"),
            ("gold", "int"),
        ),
    ),
    "dict__string__list_clz_Torappu_ActivityInterlockData_FinalStageProgressData": (
        (
            ("key", "string"), ("value", "[clz_Torappu_ActivityInterlockData_FinalStageProgressData]"),
        ),
    ),
    "clz_Torappu_ActivityInterlockData": (
        (
            ("stageAdditionInfoMap", "[dict__string__clz_Torappu_ActivityInterlockData_StageAdditionData]"),
            ("treasureMonsterMap", "[dict__string__clz_Torappu_ActivityInterlockData_TreasureMonsterData]"),
            ("specialAssistData", "clz_Torappu_SharedCharData"),
            ("mileStoneItemList", "[clz_Torappu_ActivityInterlockData_MileStoneItemInfo]"),
            ("finalStageProgressMap", "[dict__string__list_clz_Torappu_ActivityInterlockData_FinalStageProgressData]"),
        ),
    ),
    "dict__string__clz_Torappu_ActivityInterlockData": (
        (
            ("key", "string"), ("value", "clz_Torappu_ActivityInterlockData"),
        ),
    ),
    "clz_Torappu_ActivityBossRushData_ZoneAdditionData": (
        (
            ("unlockText", "string"), ("displayStartTime", "long"),
        ),
    ),
    "dict__string__clz_Torappu_ActivityBossRushData_ZoneAdditionData": (
        (
            ("key", "string"), ("value", "clz_Torappu_ActivityBossRushData_ZoneAdditionData"),
        ),
    ),
    "dict__enum__Torappu_ActivityBossRushData_BossRushStageType__string": (
        (
            ("key", "enum__Torappu_ActivityBossRushData_BossRushStageType"), ("value", "string"),
        ),
    ),
    "list_string": (
        (
            ("values", "[string]"),
        ),
    ),
    "clz_Torappu_ActivityBossRushData_BossRushStageGroupData": (
        (
            ("stageGroupId", "string"), ("sortId", "int"), ("stageGroupName", "string"),
            ("stageIdMap", "[dict__enum__Torappu_ActivityBossRushData_BossRushStageType__string]"),
            ("waveBossInfo", "[list_string]"), ("normalStageCount", "int"), ("isHardStageGroup", "bool"),
            ("unlockCondtion", "string"),
        ),
    ),
    "dict__string__clz_Torappu_ActivityBossRushData_BossRushStageGroupData": (
        (
            ("key", "string"), ("value", "clz_Torappu_ActivityBossRushData_BossRushStageGroupData"),
        ),
    ),
    "clz_Torappu_ActivityBossRushData_BossRushStageAdditionData": (
        (
            ("stageId", "string"), ("stageType", "enum__Torappu_ActivityBossRushData_BossRushStageType"),
            ("stageGroupId", "string"), ("teamIdList", "[string]"), ("unlockText", "string"),
        ),
    ),
    "dict__string__clz_Torappu_ActivityBossRushData_BossRushStageAdditionData": (
        (
            ("key", "string"), ("value", "clz_Torappu_ActivityBossRushData_BossRushStageAdditionData"),
        ),
    ),
    "clz_Torappu_ActivityBossRushData_DisplayDetailRewards": (
        (
            ("occPercent", "enum__Torappu_OccPer"), ("dropCount", "int"), ("type", "enum__Torappu_ItemType"),
            ("id", "string"), ("dropType", "enum__Torappu_StageDropType"),
        ),
    ),
    "clz_Torappu_ActivityBossRushData_BossRushDropInfo": (
        (
            ("clearWaveCount", "int"),
            ("displayDetailRewards", "[clz_Torappu_ActivityBossRushData_DisplayDetailRewards]"),
            ("firstPassRewards", "[clz_Torappu_ItemBundle]"), ("passRewards", "[clz_Torappu_ItemBundle]"),
        ),
    ),
    "dict__int__clz_Torappu_ActivityBossRushData_BossRushDropInfo": (
        (
            ("key", "int"), ("value", "clz_Torappu_ActivityBossRushData_BossRushDropInfo"),
        ),
    ),
    "dict__string__list_dict__int__clz_Torappu_ActivityBossRushData_BossRushDropInfo": (
        (
            ("key", "string"), ("value", "[dict__int__clz_Torappu_ActivityBossRushData_BossRushDropInfo]"),
        ),
    ),
    "clz_Torappu_ActivityBossRushData_BossRushMissionAdditionData": (
        (
            ("missionId", "string"), ("isRelicTask", "bool"),
        ),
    ),
    "dict__string__clz_Torappu_ActivityBossRushData_BossRushMissionAdditionData": (
        (
            ("key", "string"), ("value", "clz_Torappu_ActivityBossRushData_BossRushMissionAdditionData"),
        ),
    ),
    "clz_Torappu_ActivityBossRushData_BossRushTeamData": (
        (
            ("teamId", "string"), ("teamName", "string"), ("charIdList", "[string]"), ("teamBuffName", "string"),
            ("teamBuffDes", "string"), ("teamBuffId", "string"), ("maxCharNum", "int"),
            ("runeData", "clz_Torappu_RuneTable_PackedRuneData"),
        ),
    ),
    "dict__string__clz_Torappu_ActivityBossRushData_BossRushTeamData": (
        (
            ("key", "string"), ("value", "clz_Torappu_ActivityBossRushData_BossRushTeamData"),
        ),
    ),
    "clz_Torappu_ActivityBossRushData_RelicData": (
        (
            ("relicId", "string"), ("sortId", "int"), ("name", "string"), ("icon", "string"),
            ("relicTaskId", "string"),
        ),
    ),
    "clz_Torappu_ActivityBossRushData_RelicLevelInfo": (
        (
            ("level", "int"), ("effectDesc", "string"), ("runeData", "clz_Torappu_RuneTable_PackedRuneData"),
            ("needItemCount", "int"),
        ),
    ),
    "dict__int__clz_Torappu_ActivityBossRushData_RelicLevelInfo": (
        (
            ("key", "int"), ("value", "clz_Torappu_ActivityBossRushData_RelicLevelInfo"),
        ),
    ),
    "clz_Torappu_ActivityBossRushData_RelicLevelInfoData": (
        (
            ("relicId", "string"), ("levelInfos", "[dict__int__clz_Torappu_ActivityBossRushData_RelicLevelInfo]"),
        ),
    ),
    "dict__string__clz_Torappu_ActivityBossRushData_RelicLevelInfoData": (
        (
            ("key", "string"), ("value", "clz_Torappu_ActivityBossRushData_RelicLevelInfoData"),
        ),
    ),
    "clz_Torappu_ActivityBossRushData_BossRushMileStoneData": (
        (
            ("mileStoneId", "string"), ("mileStoneLvl", "int"), ("needPointCnt", "int"),
            ("rewardItem", "clz_Torappu_ItemBundle"),
        ),
    ),
    "clz_Torappu_ActivityBossRushData_ConstData": (
        (
            ("maxProvidedCharNum", "int"), ("textMilestoneItemLevelDesc", "string"), ("milestonePointId", "string"),
            ("relicUpgradeItemId", "string"), ("defaultRelictList", "[string]"), ("rewardSkinId", "string"),
        ),
    ),
    "clz_Torappu_ActivityBossRushData": (
        (
            ("zoneAdditionDataMap", "[dict__string__clz_Torappu_ActivityBossRushData_ZoneAdditionData]"),
            ("stageGroupMap", "[dict__string__clz_Torappu_ActivityBossRushData_BossRushStageGroupData]"),
            ("stageAdditionDataMap", "[dict__string__clz_Torappu_ActivityBossRushData_BossRushStageAdditionData]"),
            ("stageDropDataMap", "[dict__string__list_dict__int__clz_Torappu_ActivityBossRushData_BossRushDropInfo]"),
            ("missionAdditionDataMap", "[dict__string__clz_Torappu_ActivityBossRushData_BossRushMissionAdditionData]"),
            ("teamDataMap", "[dict__string__clz_Torappu_ActivityBossRushData_BossRushTeamData]"),
            ("relicList", "[clz_Torappu_ActivityBossRushData_RelicData]"),
            ("relicLevelInfoDataMap", "[dict__string__clz_Torappu_ActivityBossRushData_RelicLevelInfoData]"),
            ("mileStoneList", "[clz_Torappu_ActivityBossRushData_BossRushMileStoneData]"),
            ("bestWaveRuneList", "[clz_Torappu_RuneTable_PackedRuneData]"),
            ("constData", "clz_Torappu_ActivityBossRushData_ConstData"),
        ),
    ),
    "dict__string__clz_Torappu_ActivityBossRushData": (
        (
            ("key", "string"), ("value", "clz_Torappu_ActivityBossRushData"),
        ),
    ),
    "clz_Torappu_ActivityFloatParadeData_ConstData": (
        (
            ("cityName", "string"), ("cityNamePic", "string"), ("lowStandard", "float"), ("variationTitle", "string"),
            ("ruleDesc", "string"),
        ),
    ),
    "clz_Torappu_ActivityFloatParadeData_DailyData": (
        (
            ("dayIndex", "int"), ("dateName", "string"), ("placeName", "string"), ("placeEnName", "string"),
            ("placePic", "string"), ("eventGroupId", "string"), ("extReward", "clz_Torappu_ItemBundle"),
        ),
    ),
    "clz_Torappu_ActivityFloatParadeData_RewardPool": (
        (
            ("grpId", "string"), ("id", "string"), ("type", "string"), ("name", "string"), ("desc", "string"),
            ("reward", "clz_Torappu_ItemBundle"),
        ),
    ),
    "dict__string__clz_Torappu_ActivityFloatParadeData_RewardPool": (
        (
            ("key", "string"), ("value", "clz_Torappu_ActivityFloatParadeData_RewardPool"),
        ),
    ),
    "dict__string__list_dict__string__clz_Torappu_ActivityFloatParadeData_RewardPool": (
        (
            ("key", "string"), ("value", "[dict__string__clz_Torappu_ActivityFloatParadeData_RewardPool]"),
        ),
    ),
    "dict__string__float": (
        (
            ("key", "string"), ("value", "float"),
        ),
    ),
    "clz_Torappu_ActivityFloatParadeData_Tactic": (
        (
            ("id", "int"), ("name", "string"), ("packName", "string"), ("briefName", "string"),
            ("rewardVar", "[dict__string__float]"),
        ),
    ),
    "clz_Torappu_ActivityFloatParadeData_GroupData": (
        (
            ("groupId", "string"), ("name", "string"), ("startDay", "int"), ("endDay", "int"),
            ("extRewardDay", "int"), ("extRewardCount", "int"),
        ),
    ),
    "dict__string__clz_Torappu_ActivityFloatParadeData_GroupData": (
        (
            ("key", "string"), ("value", "clz_Torappu_ActivityFloatParadeData_GroupData"),
        ),
    ),
    "clz_Torappu_ActivityFloatParadeData": (
        (
            ("constData", "clz_Torappu_ActivityFloatParadeData_ConstData"),
            ("dailyDataDic", "[clz_Torappu_ActivityFloatParadeData_DailyData]"),
            ("rewardPools", "[dict__string__list_dict__string__clz_Torappu_ActivityFloatParadeData_RewardPool]"),
            ("tacticList", "[clz_Torappu_ActivityFloatParadeData_Tactic]"),
            ("groupInfos", "[dict__string__clz_Torappu_ActivityFloatParadeData_GroupData]"),
        ),
    ),
    "dict__string__clz_Torappu_ActivityFloatParadeData": (
        (
            ("key", "string"), ("value", "clz_Torappu_ActivityFloatParadeData"),
        ),
    ),
    "clz_Torappu_ActivityMainlineBuffData_MissionGroupData": (
        (
            ("id", "string"), ("bindBanner", "string"), ("sortId", "int"), ("zoneId", "string"),
            ("missionIdList", "[string]"),
        ),
    ),
    "dict__string__clz_Torappu_ActivityMainlineBuffData_MissionGroupData": (
        (
            ("key", "string"), ("value", "clz_Torappu_ActivityMainlineBuffData_MissionGroupData"),
        ),
    ),
    "clz_Torappu_ActivityMainlineBuffData_PeriodData_StepData": (
        (
            ("isBlock", "bool"), ("favorUpDesc", "string"), ("unlockDesc", "string"), ("bindStageId", "string"),
            ("blockDesc", "string"),
        ),
    ),
    "clz_Torappu_ActivityMainlineBuffData_PeriodData": (
        (
            ("id", "string"), ("startTime", "long"), ("endTime", "long"), ("favorUpCharDesc", "string"),
            ("favorUpImgName", "string"), ("newChapterImgName", "string"), ("newChapterZoneId", "string"),
            ("stepDataList", "[clz_Torappu_ActivityMainlineBuffData_PeriodData_StepData]"),
        ),
    ),
    "clz_Torappu_ActivityMainlineBuffData_ConstData": (
        (
            ("favorUpStageRange", "string"),
        ),
    ),
    "clz_Torappu_ActivityMainlineBuffData": (
        (
            ("missionGroupList", "[dict__string__clz_Torappu_ActivityMainlineBuffData_MissionGroupData]"),
            ("periodDataList", "[clz_Torappu_ActivityMainlineBuffData_PeriodData]"),
            ("apSupplyOutOfDateDict", "[dict__string__long]"),
            ("constData", "clz_Torappu_ActivityMainlineBuffData_ConstData"),
        ),
    ),
    "dict__string__clz_Torappu_ActivityMainlineBuffData": (
        (
            ("key", "string"), ("value", "clz_Torappu_ActivityMainlineBuffData"),
        ),
    ),
    "clz_Torappu_Act24SideData_ToolData": (
        (
            ("toolId", "string"), ("sortId", "int"), ("toolName", "string"), ("toolDesc", "string"),
            ("toolIcon1", "string"), ("toolIcon2", "string"), ("toolUnlockDesc", "string"), ("toolBuffId", "string"),
            ("runeData", "clz_Torappu_RuneTable_PackedRuneData"), ("toolStageId", "string"),
        ),
    ),
    "dict__string__clz_Torappu_Act24SideData_ToolData": (
        (
            ("key", "string"), ("value", "clz_Torappu_Act24SideData_ToolData"),
        ),
    ),
    "clz_Torappu_Act24SideData_MealData": (
        (
            ("mealId", "string"), ("sortId", "int"), ("mealName", "string"), ("mealEffectDesc", "string"),
            ("mealDesc", "string"), ("mealIcon", "string"), ("mealCost", "int"), ("mealRewardAP", "int"),
            ("mealRewardItemInfo", "clz_Torappu_ItemBundle"),
        ),
    ),
    "dict__string__clz_Torappu_Act24SideData_MealData": (
        (
            ("key", "string"), ("value", "clz_Torappu_Act24SideData_MealData"),
        ),
    ),
    "clz_Torappu_Act24SideData_MeldingItemData": (
        (
            ("meldingId", "string"), ("bgId", "string"), ("sortId", "int"), ("meldingPrice", "int"),
            ("rarity", "enum__Torappu_Act24SideData_MeldingItemRarityType"),
        ),
    ),
    "dict__string__clz_Torappu_Act24SideData_MeldingItemData": (
        (
            ("key", "string"), ("value", "clz_Torappu_Act24SideData_MeldingItemData"),
        ),
    ),
    "clz_Torappu_Act24SideData_MeldingGachaBoxData": (
        (
            ("gachaBoxId", "string"), ("gachaSortId", "int"), ("gachaIcon", "string"), ("gachaBoxName", "string"),
            ("gachaCost", "int"), ("gachaTimesLimit", "int"), ("themeColor", "string"),
            ("remainItemBgColor", "string"),
        ),
    ),
    "dict__string__clz_Torappu_Act24SideData_MeldingGachaBoxData": (
        (
            ("key", "string"), ("value", "clz_Torappu_Act24SideData_MeldingGachaBoxData"),
        ),
    ),
    "clz_Torappu_Act24SideData_MeldingGachaBoxGoodData": (
        (
            ("goodId", "string"), ("gachaBoxId", "string"), ("orderId", "int"), ("itemId", "string"),
            ("itemType", "enum__Torappu_ItemType"),
            ("displayType", "enum__Torappu_Act24SideData_MeldingGoodDisplayType"), ("perCount", "int"),
            ("totalCount", "int"), ("gachaType", "enum__Torappu_Act24SideData_MeldingGoodGachaType"),
            ("weight", "int"), ("gachaOrderId", "int"), ("gachaNum", "int"),
        ),
    ),
    "dict__string__list_clz_Torappu_Act24SideData_MeldingGachaBoxGoodData": (
        (
            ("key", "string"), ("value", "[clz_Torappu_Act24SideData_MeldingGachaBoxGoodData]"),
        ),
    ),
    "clz_Torappu_Act24SideData_ZoneAdditionData": (
        (
            ("zoneId", "string"), ("zoneIcon", "string"), ("unlockText", "string"), ("displayTime", "string"),
        ),
    ),
    "dict__string__clz_Torappu_Act24SideData_ZoneAdditionData": (
        (
            ("key", "string"), ("value", "clz_Torappu_Act24SideData_ZoneAdditionData"),
        ),
    ),
    "clz_Torappu_QuestStageData": (
        (
            ("stageId", "string"), ("stageRank", "int"), ("sortId", "int"), ("isUrgentStage", "bool"),
            ("isDragonStage", "bool"),
        ),
    ),
    "clz_Torappu_Act24SideData_MissionExtraData": (
        (
            ("taskTypeName", "string"), ("taskTypeIcon", "string"),
            ("taskType", "enum__Torappu_Act24SideData_MissionType"), ("taskTitle", "string"),
            ("taskClient", "string"), ("taskClientDesc", "string"),
        ),
    ),
    "dict__string__clz_Torappu_Act24SideData_MissionExtraData": (
        (
            ("key", "string"), ("value", "clz_Torappu_Act24SideData_MissionExtraData"),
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
    "dict__string__clz_Torappu_StageData_StageDropInfo": (
        (
            ("key", "string"), ("value", "clz_Torappu_StageData_StageDropInfo"),
        ),
    ),
    "dict__string__list_string": (
        (
            ("key", "string"), ("value", "[string]"),
        ),
    ),
    "clz_Torappu_Act24SideData_HuntDatabaseData": (
        (
            ("id", "string"), ("name", "string"), ("sortId", "int"), ("level", "int"), ("isBoss", "bool"),
            ("bossPicId", "string"), ("iconSmallId", "string"), ("iconLargeId", "string"), ("basicDesc", "string"),
            ("rideIcon", "string"), ("rideDesc", "string"), ("secretTaskId", "string"),
            ("secretTaskItemId", "string"), ("secretTaskDesc", "string"), ("secretContent", "string"),
        ),
    ),
    "dict__string__clz_Torappu_Act24SideData_HuntDatabaseData": (
        (
            ("key", "string"), ("value", "clz_Torappu_Act24SideData_HuntDatabaseData"),
        ),
    ),
    "clz_Torappu_Act24SideData_ConstData": (
        (
            ("stageUnlockToolDesc", "string"), ("mealLackMoney", "string"), ("mealDayTimesLimit", "int"),
            ("toolMaximum", "int"), ("stageCanNotUseToTool", "[string]"), ("hunterGuideRewardItemId", "string"),
            ("hunterGuideRewardItemType", "string"), ("hunterGuideRewardItemCount", "int"),
            ("hunterGuideDetailTabPosition", "int"), ("taskRewardItemNoIconDisplayId", "string"),
            ("specialLevelUnlockTaskId", "string"), ("missionProgressFormat", "string"),
            ("gachaDefaultProb", "float"), ("gachaExtraProb", "float"),
        ),
    ),
    "clz_Torappu_Act24SideData": (
        (
            ("toolDataList", "[dict__string__clz_Torappu_Act24SideData_ToolData]"),
            ("mealDataList", "[dict__string__clz_Torappu_Act24SideData_MealData]"),
            ("meldingDict", "[dict__string__clz_Torappu_Act24SideData_MeldingItemData]"),
            ("meldingGachaBoxDataList", "[dict__string__clz_Torappu_Act24SideData_MeldingGachaBoxData]"),
            ("meldingGachaBoxGoodDataMap", "[dict__string__list_clz_Torappu_Act24SideData_MeldingGachaBoxGoodData]"),
            ("mealWelcomeTxtDataMap", "[dict__string__string]"),
            ("zoneAdditionDataMap", "[dict__string__clz_Torappu_Act24SideData_ZoneAdditionData]"),
            ("questStageList", "[clz_Torappu_QuestStageData]"),
            ("missionDataList", "[dict__string__clz_Torappu_Act24SideData_MissionExtraData]"),
            ("meldingDropDict", "[dict__string__clz_Torappu_StageData_StageDropInfo]"),
            ("stageMapPreviewDict", "[dict__string__list_string]"),
            ("huntDatabaseDict", "[dict__string__clz_Torappu_Act24SideData_HuntDatabaseData]"),
            ("stageIdToUnlockItemIdDict", "[dict__string__string]"),
            ("constData", "clz_Torappu_Act24SideData_ConstData"),
        ),
    ),
    "dict__string__clz_Torappu_Act24SideData": (
        (
            ("key", "string"), ("value", "clz_Torappu_Act24SideData"),
        ),
    ),
    "clz_Torappu_Act25SideData_ConstData": (
        (
            ("getDailyCount", "int"), ("costName", "string"), ("costDesc", "string"), ("costLimit", "int"),
            ("rewardLimit", "int"), ("researchUnlockText", "string"), ("harvestReward", "clz_Torappu_ItemBundle"),
            ("costCount", "int"), ("costCountLimit", "int"), ("basicProgress", "int"), ("harvestDesc", "string"),
        ),
    ),
    "clz_Torappu_Act25SideData_ZoneDescInfo": (
        (
            ("zoneId", "string"), ("unlockText", "string"), ("displayStartTime", "long"),
        ),
    ),
    "dict__string__clz_Torappu_Act25SideData_ZoneDescInfo": (
        (
            ("key", "string"), ("value", "clz_Torappu_Act25SideData_ZoneDescInfo"),
        ),
    ),
    "clz_Torappu_Act25SideData_ArchiveItemData": (
        (
            ("itemId", "string"), ("itemType", "enum__Torappu_Act25SideData_Act25SideArchiveItemType"),
            ("itemUnlockType", "enum__Torappu_Act25SideData_Act25SideArchiveItemUnlockType"),
            ("itemUnlockParam", "string"), ("unlockDesc", "string"), ("iconId", "string"), ("itemName", "string"),
        ),
    ),
    "dict__string__clz_Torappu_Act25SideData_ArchiveItemData": (
        (
            ("key", "string"), ("value", "clz_Torappu_Act25SideData_ArchiveItemData"),
        ),
    ),
    "clz_Torappu_Act25SideData_ArchiveMapInfoData": (
        (
            ("objectId", "string"), ("type", "enum__Torappu_Act25SideData_Act25SideArchiveItemType"),
            ("numberId", "string"), ("areaId", "string"), ("sortId", "int"), ("position", "int"), ("hasDot", "bool"),
        ),
    ),
    "dict__string__clz_Torappu_Act25SideData_ArchiveMapInfoData": (
        (
            ("key", "string"), ("value", "clz_Torappu_Act25SideData_ArchiveMapInfoData"),
        ),
    ),
    "clz_Torappu_Act25SideData_AreaInfoData": (
        (
            ("areaId", "string"), ("sortId", "int"), ("areaIcon", "string"), ("areaName", "string"),
            ("unlockText", "string"), ("preposedStage", "string"), ("areaInitialDesc", "string"),
            ("areaEndingDesc", "string"), ("areaEndingAud", "string"), ("reward", "clz_Torappu_ItemBundle"),
            ("finalId", "string"), ("areaNewIcon", "bool"),
        ),
    ),
    "dict__string__clz_Torappu_Act25SideData_AreaInfoData": (
        (
            ("key", "string"), ("value", "clz_Torappu_Act25SideData_AreaInfoData"),
        ),
    ),
    "clz_Torappu_Act25SideData_AreaMissionData": (
        (
            ("id", "string"), ("areaId", "string"), ("preposedMissionId", "string"), ("sortId", "int"),
            ("isZone", "bool"), ("stageId", "string"), ("costCount", "int"), ("transform", "int"),
            ("progress", "int"), ("progressPicId", "string"), ("template", "string"), ("templateType", "int"),
            ("desc", "string"), ("param", "[string]"), ("rewards", "[clz_Torappu_ItemBundle]"),
            ("archiveItems", "[string]"),
        ),
    ),
    "dict__string__clz_Torappu_Act25SideData_AreaMissionData": (
        (
            ("key", "string"), ("value", "clz_Torappu_Act25SideData_AreaMissionData"),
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
    "clz_Torappu_Act25SideData_KeyData": (
        (
            ("keyId", "string"), ("keyName", "string"), ("keyIcon", "string"), ("toastText", "string"),
        ),
    ),
    "dict__string__clz_Torappu_Act25SideData_KeyData": (
        (
            ("key", "string"), ("value", "clz_Torappu_Act25SideData_KeyData"),
        ),
    ),
    "clz_Torappu_Act25SideData_FogUnlockData": (
        (
            ("lockId", "string"), ("lockedCollectionIconId", "string"), ("unlockedCollectionIconId", "string"),
        ),
    ),
    "dict__string__clz_Torappu_Act25SideData_FogUnlockData": (
        (
            ("key", "string"), ("value", "clz_Torappu_Act25SideData_FogUnlockData"),
        ),
    ),
    "clz_Torappu_Act25SideData_DailyFarmData": (
        (
            ("transform", "int"), ("unitTime", "long"),
        ),
    ),
    "clz_Torappu_Act25SideData": (
        (
            ("tokenItemId", "string"), ("constData", "clz_Torappu_Act25SideData_ConstData"),
            ("zoneDescList", "[dict__string__clz_Torappu_Act25SideData_ZoneDescInfo]"),
            ("archiveItemData", "[dict__string__clz_Torappu_Act25SideData_ArchiveItemData]"),
            ("arcMapInfoData", "[dict__string__clz_Torappu_Act25SideData_ArchiveMapInfoData]"),
            ("areaInfoData", "[dict__string__clz_Torappu_Act25SideData_AreaInfoData]"),
            ("areaMissionData", "[dict__string__clz_Torappu_Act25SideData_AreaMissionData]"),
            ("battlePerformanceData", "[dict__string__clz_Torappu_Act25SideData_BattlePerformanceData]"),
            ("keyData", "[dict__string__clz_Torappu_Act25SideData_KeyData]"),
            ("fogUnlockData", "[dict__string__clz_Torappu_Act25SideData_FogUnlockData]"),
            ("farmList", "[clz_Torappu_Act25SideData_DailyFarmData]"),
        ),
    ),
    "dict__string__clz_Torappu_Act25SideData": (
        (
            ("key", "string"), ("value", "clz_Torappu_Act25SideData"),
        ),
    ),
    "clz_Torappu_Act27SideData_Act27SideGoodData": (
        (
            ("id", "string"), ("name", "string"), ("typeDesc", "string"), ("iconId", "string"),
            ("launchIconId", "string"), ("purchasePrice", "[int]"), ("sellingPriceList", "[int]"),
            ("sellShopList", "[string]"), ("isPermanent", "bool"),
        ),
    ),
    "dict__string__clz_Torappu_Act27SideData_Act27SideGoodData": (
        (
            ("key", "string"), ("value", "clz_Torappu_Act27SideData_Act27SideGoodData"),
        ),
    ),
    "clz_Torappu_Act27SideData_Act27SideMileStoneData": (
        (
            ("mileStoneId", "string"), ("mileStoneLvl", "int"), ("needPointCnt", "int"),
            ("rewardItem", "clz_Torappu_ItemBundle"),
        ),
    ),
    "clz_Torappu_Act27SideData_Act27SideGoodLaunchData": (
        (
            ("groupId", "string"), ("startTime", "long"), ("stageId", "string"), ("code", "string"),
            ("drinkId", "string"), ("foodId", "string"), ("souvenirId", "string"),
        ),
    ),
    "clz_Torappu_Act27SideData_Act27SideShopData": (
        (
            ("shopId", "string"), ("sortId", "int"), ("name", "string"), ("iconId", "string"),
        ),
    ),
    "dict__string__clz_Torappu_Act27SideData_Act27SideShopData": (
        (
            ("key", "string"), ("value", "clz_Torappu_Act27SideData_Act27SideShopData"),
        ),
    ),
    "clz_Torappu_Act27SideData_Act27SideInquireData": (
        (
            ("mileStonePt", "int"), ("inquireCount", "int"),
        ),
    ),
    "clz_Torappu_Act27SideData_Act27SideDynEntrySwitchData": (
        (
            ("entryId", "string"), ("startHour", "int"), ("signalId", "string"),
        ),
    ),
    "clz_Torappu_Act27SideData_Act27sideZoneAdditionData": (
        (
            ("zoneId", "string"), ("unlockText", "string"), ("displayTime", "string"),
        ),
    ),
    "dict__string__clz_Torappu_Act27SideData_Act27sideZoneAdditionData": (
        (
            ("key", "string"), ("value", "clz_Torappu_Act27SideData_Act27sideZoneAdditionData"),
        ),
    ),
    "clz_Torappu_Act27SideData_Act27SideMileStoneFurniRewardData": (
        (
            ("furniId", "string"), ("pointNum", "int"),
        ),
    ),
    "clz_Torappu_Act27SideData_Act27SideConstData": (
        (
            ("stageId", "string"), ("stageCode", "string"), ("purchasePriceName", "[string]"),
            ("furniRewardList", "[clz_Torappu_Act27SideData_Act27SideMileStoneFurniRewardData]"),
            ("prizeText", "string"), ("playerShopId", "string"), ("milestonePointName", "string"),
            ("inquirePanelTitle", "string"), ("inquirePanelDesc", "string"), ("gain123", "[float]"),
            ("gain113", "[float]"), ("gain122", "[float]"), ("gain111", "[float]"), ("gain11None", "[float]"),
            ("gain12None", "[float]"), ("campaignEnemyCnt", "int"),
        ),
    ),
    "clz_Torappu_Act27SideData": (
        (
            ("goodDataMap", "[dict__string__clz_Torappu_Act27SideData_Act27SideGoodData]"),
            ("mileStoneList", "[clz_Torappu_Act27SideData_Act27SideMileStoneData]"),
            ("goodLaunchDataList", "[clz_Torappu_Act27SideData_Act27SideGoodLaunchData]"),
            ("shopDataMap", "[dict__string__clz_Torappu_Act27SideData_Act27SideShopData]"),
            ("inquireDataList", "[clz_Torappu_Act27SideData_Act27SideInquireData]"),
            ("dynEntrySwitchData", "[clz_Torappu_Act27SideData_Act27SideDynEntrySwitchData]"),
            ("zoneAdditionDataMap", "[dict__string__clz_Torappu_Act27SideData_Act27sideZoneAdditionData]"),
            ("constData", "clz_Torappu_Act27SideData_Act27SideConstData"),
        ),
    ),
    "dict__string__clz_Torappu_Act27SideData": (
        (
            ("key", "string"), ("value", "clz_Torappu_Act27SideData"),
        ),
    ),
    "clz_Torappu_Act42D0Data_Act42D0AreaInfoData": (
        (
            ("areaId", "string"), ("sortId", "int"), ("areaCode", "string"), ("areaName", "string"),
            ("difficulty", "enum__Torappu_Act42D0Data_Act42D0AreaDifficulty"), ("areaDesc", "string"),
            ("costLimit", "int"), ("bossIcon", "string"), ("bossId", "string"), ("nextAreaStage", "string"),
        ),
    ),
    "dict__string__clz_Torappu_Act42D0Data_Act42D0AreaInfoData": (
        (
            ("key", "string"), ("value", "clz_Torappu_Act42D0Data_Act42D0AreaInfoData"),
        ),
    ),
    "clz_Torappu_Act42D0Data_Act42D0StageInfoData": (
        (
            ("stageId", "string"), ("areaId", "string"), ("stageCode", "string"), ("sortId", "int"),
            ("stageDesc", "[string]"), ("levelId", "string"), ("code", "string"), ("name", "string"),
            ("loadingPicId", "string"),
        ),
    ),
    "dict__string__clz_Torappu_Act42D0Data_Act42D0StageInfoData": (
        (
            ("key", "string"), ("value", "clz_Torappu_Act42D0Data_Act42D0StageInfoData"),
        ),
    ),
    "clz_Torappu_Act42D0Data_Act42D0EffectGroupInfoData": (
        (
            ("effectGroupId", "string"), ("sortId", "int"), ("effectGroupName", "string"),
        ),
    ),
    "dict__string__clz_Torappu_Act42D0Data_Act42D0EffectGroupInfoData": (
        (
            ("key", "string"), ("value", "clz_Torappu_Act42D0Data_Act42D0EffectGroupInfoData"),
        ),
    ),
    "clz_Torappu_Act42D0Data_Act42D0EffectInfoData": (
        (
            ("effectId", "string"), ("effectGroupId", "string"), ("row", "int"), ("col", "int"),
            ("effectName", "string"), ("effectIcon", "string"), ("cost", "int"), ("effectDesc", "string"),
            ("unlockTime", "long"), ("runeData", "clz_Torappu_RuneTable_PackedRuneData"),
        ),
    ),
    "dict__string__clz_Torappu_Act42D0Data_Act42D0EffectInfoData": (
        (
            ("key", "string"), ("value", "clz_Torappu_Act42D0Data_Act42D0EffectInfoData"),
        ),
    ),
    "clz_Torappu_Act42D0Data_Act42D0ChallengeMissionData": (
        (
            ("missionId", "string"), ("sortId", "int"), ("stageId", "string"), ("missionDesc", "string"),
            ("milestoneCount", "int"),
        ),
    ),
    "clz_Torappu_Act42D0Data_Act42D0ChallengeInfoData": (
        (
            ("stageId", "string"), ("stageDesc", "string"), ("startTs", "long"), ("endTs", "long"),
            ("levelId", "string"), ("code", "string"), ("name", "string"), ("loadingPicId", "string"),
            ("challengeMissionData", "[clz_Torappu_Act42D0Data_Act42D0ChallengeMissionData]"),
        ),
    ),
    "dict__string__clz_Torappu_Act42D0Data_Act42D0ChallengeInfoData": (
        (
            ("key", "string"), ("value", "clz_Torappu_Act42D0Data_Act42D0ChallengeInfoData"),
        ),
    ),
    "clz_Torappu_Act42D0Data_Act42D0RatingInfoData": (
        (
            ("ratingLevel", "int"), ("costUpLimit", "int"), ("achivement", "string"), ("icon", "string"),
            ("milestoneCount", "int"),
        ),
    ),
    "clz_Torappu_Act42D0Data_Act42D0StageRatingInfoData": (
        (
            ("stageId", "string"), ("areaId", "string"),
            ("milestoneData", "[clz_Torappu_Act42D0Data_Act42D0RatingInfoData]"),
        ),
    ),
    "dict__string__clz_Torappu_Act42D0Data_Act42D0StageRatingInfoData": (
        (
            ("key", "string"), ("value", "clz_Torappu_Act42D0Data_Act42D0StageRatingInfoData"),
        ),
    ),
    "clz_Torappu_Act42D0Data_Act42D0MilestoneData": (
        (
            ("milestoneId", "string"), ("orderId", "int"), ("tokenNum", "int"), ("item", "clz_Torappu_ItemBundle"),
        ),
    ),
    "clz_Torappu_Act42D0Data_Act42D0ConstData": (
        (
            ("milestoneId", "string"), ("strifeName", "string"), ("strifeDesc", "string"), ("unlockDesc", "string"),
            ("rewardDesc", "string"), ("traumaDesc", "string"), ("milestoneAreaName", "string"),
            ("traumaName", "string"),
        ),
    ),
    "clz_Torappu_Act42D0Data": (
        (
            ("areaInfoData", "[dict__string__clz_Torappu_Act42D0Data_Act42D0AreaInfoData]"),
            ("stageInfoData", "[dict__string__clz_Torappu_Act42D0Data_Act42D0StageInfoData]"),
            ("effectGroupInfoData", "[dict__string__clz_Torappu_Act42D0Data_Act42D0EffectGroupInfoData]"),
            ("effectInfoData", "[dict__string__clz_Torappu_Act42D0Data_Act42D0EffectInfoData]"),
            ("challengeInfoData", "[dict__string__clz_Torappu_Act42D0Data_Act42D0ChallengeInfoData]"),
            ("stageRatingInfoData", "[dict__string__clz_Torappu_Act42D0Data_Act42D0StageRatingInfoData]"),
            ("milestoneData", "[clz_Torappu_Act42D0Data_Act42D0MilestoneData]"),
            ("constData", "clz_Torappu_Act42D0Data_Act42D0ConstData"), ("trackPointPeriodData", "[long]"),
        ),
    ),
    "dict__string__clz_Torappu_Act42D0Data": (
        (
            ("key", "string"), ("value", "clz_Torappu_Act42D0Data"),
        ),
    ),
    "clz_Torappu_Act29SideData_Act29SideFragData": (
        (
            ("fragId", "string"), ("sortId", "int"), ("fragName", "string"), ("fragIcon", "string"),
            ("fragStoreIcon", "string"),
        ),
    ),
    "dict__string__clz_Torappu_Act29SideData_Act29SideFragData": (
        (
            ("key", "string"), ("value", "clz_Torappu_Act29SideData_Act29SideFragData"),
        ),
    ),
    "clz_Torappu_Act29SideData_Act29SideOrcheData": (
        (
            ("id", "string"), ("name", "string"), ("desc", "string"), ("icon", "string"), ("sortId", "int"),
            ("orcheType", "enum__Torappu_Act29SideData_Act29SideOrcheType"),
        ),
    ),
    "dict__string__clz_Torappu_Act29SideData_Act29SideOrcheData": (
        (
            ("key", "string"), ("value", "clz_Torappu_Act29SideData_Act29SideOrcheData"),
        ),
    ),
    "clz_Torappu_Act29SideData_Act29SideProductGroupData": (
        (
            ("groupId", "string"), ("groupName", "string"), ("groupIcon", "string"), ("groupDesc", "string"),
            ("defaultBgmSignal", "string"), ("productList", "[string]"), ("groupEngName", "string"),
            ("groupSmallName", "string"), ("groupTypeIcon", "string"), ("groupStoreIconId", "string"),
            ("groupTypeBasePic", "string"), ("groupTypeEyeIcon", "string"), ("groupSortId", "int"),
            ("formList", "[string]"), ("sheetId", "string"), ("sheetNum", "int"), ("sheetRotateSpd", "float"),
            ("productType", "enum__Torappu_Act29SideData_Act29SideProductType"), ("productDescColor", "string"),
            ("playTintColor", "string"), ("confirmTintColor", "string"), ("confirmDescColor", "string"),
            ("bagThemeColor", "string"),
        ),
    ),
    "dict__string__clz_Torappu_Act29SideData_Act29SideProductGroupData": (
        (
            ("key", "string"), ("value", "clz_Torappu_Act29SideData_Act29SideProductGroupData"),
        ),
    ),
    "clz_Torappu_Act29SideData_Act29SideProductData": (
        (
            ("id", "string"), ("orcheId", "string"), ("groupId", "string"), ("formId", "string"),
            ("musicId", "string"),
        ),
    ),
    "dict__string__clz_Torappu_Act29SideData_Act29SideProductData": (
        (
            ("key", "string"), ("value", "clz_Torappu_Act29SideData_Act29SideProductData"),
        ),
    ),
    "clz_Torappu_Act29SideData_Act29SideFormData": (
        (
            ("formId", "string"), ("fragIdList", "[string]"), ("formDesc", "string"),
            ("productIdDict", "[dict__string__string]"), ("withoutOrcheProductId", "string"), ("groupId", "string"),
            ("formSortId", "int"),
        ),
    ),
    "dict__string__clz_Torappu_Act29SideData_Act29SideFormData": (
        (
            ("key", "string"), ("value", "clz_Torappu_Act29SideData_Act29SideFormData"),
        ),
    ),
    "clz_Torappu_Act29SideData_Act29SideInvestResultData": (
        (
            ("resultId", "string"), ("resultTitle", "string"), ("resultDesc1", "string"), ("resultDesc2", "string"),
        ),
    ),
    "dict__string__clz_Torappu_Act29SideData_Act29SideInvestResultData": (
        (
            ("key", "string"), ("value", "clz_Torappu_Act29SideData_Act29SideInvestResultData"),
        ),
    ),
    "clz_Torappu_Act29SideData_Act29SideInvestData": (
        (
            ("investId", "string"), ("investType", "enum__Torappu_Act29SideData_Act29SideInvestType"),
            ("investNpcName", "string"), ("storyId", "string"), ("investNpcPic", "string"),
            ("investNpcAvatarPic", "string"), ("majorNpcPic", "string"), ("majorNpcBlackPic", "string"),
            ("reward", "clz_Torappu_ItemBundle"), ("investSucResultId", "string"), ("investFailResultId", "string"),
            ("investRareResultId", "string"),
        ),
    ),
    "dict__string__clz_Torappu_Act29SideData_Act29SideInvestData": (
        (
            ("key", "string"), ("value", "clz_Torappu_Act29SideData_Act29SideInvestData"),
        ),
    ),
    "clz_Torappu_Act29SideData_Act29SideConstData": (
        (
            ("majorInvestUnlockItemName", "string"), ("wrongTipsTriggerTime", "int"),
            ("majorInvestCompleteImgId", "string"), ("majorInvestUnknownAvatarId", "string"),
            ("majorInvestDetailDesc1", "string"), ("majorInvestDetailDesc2", "string"),
            ("majorInvestDetailDesc3", "string"), ("majorInvestDetailDesc4", "string"),
            ("hiddenInvestImgId", "string"), ("hiddenInvestHeadImgId", "string"), ("hiddenInvestNpcName", "string"),
            ("unlockLevelId", "string"), ("investResultHint", "string"), ("investUnlockText", "string"),
            ("noOrcheDesc", "string"), ("investTrackId", "string"),
        ),
    ),
    "clz_Torappu_Act29SideData_Act29SideZoneAdditionData": (
        (
            ("zoneId", "string"), ("unlockText", "string"),
        ),
    ),
    "dict__string__clz_Torappu_Act29SideData_Act29SideZoneAdditionData": (
        (
            ("key", "string"), ("value", "clz_Torappu_Act29SideData_Act29SideZoneAdditionData"),
        ),
    ),
    "clz_Torappu_Act29SideData_Act29SideMusicData": (
        (
            ("groupId", "string"), ("orcheId", "string"), ("musicId", "string"),
        ),
    ),
    "clz_Torappu_Act29SideData": (
        (
            ("fragDataMap", "[dict__string__clz_Torappu_Act29SideData_Act29SideFragData]"),
            ("orcheDataMap", "[dict__string__clz_Torappu_Act29SideData_Act29SideOrcheData]"),
            ("productGroupDataMap", "[dict__string__clz_Torappu_Act29SideData_Act29SideProductGroupData]"),
            ("productDataMap", "[dict__string__clz_Torappu_Act29SideData_Act29SideProductData]"),
            ("formDataMap", "[dict__string__clz_Torappu_Act29SideData_Act29SideFormData]"),
            ("investResultDataMap", "[dict__string__clz_Torappu_Act29SideData_Act29SideInvestResultData]"),
            ("investDataMap", "[dict__string__clz_Torappu_Act29SideData_Act29SideInvestData]"),
            ("majorInvestIdList", "[string]"), ("rareInvestIdList", "[string]"),
            ("constData", "clz_Torappu_Act29SideData_Act29SideConstData"),
            ("zoneAdditionDataMap", "[dict__string__clz_Torappu_Act29SideData_Act29SideZoneAdditionData]"),
            ("musicDataMap", "[clz_Torappu_Act29SideData_Act29SideMusicData]"),
        ),
    ),
    "dict__string__clz_Torappu_Act29SideData": (
        (
            ("key", "string"), ("value", "clz_Torappu_Act29SideData"),
        ),
    ),
    "clz_Torappu_ActivityYear5GeneralConstData": (
        (
            ("rewPoint", "int"), ("rewMainDesc", "string"), ("rewApDesc", "string"), ("rewEndDesc", "string"),
            ("actPrimaryDesc", "string"), ("actEntryDesc", "string"), ("actSecondaryDesc", "string"),
            ("actRewardDesc", "string"), ("missionArchiveTopicId", "string"), ("missionArchiveUnlockDesc", "string"),
        ),
    ),
    "clz_Torappu_ActivityYear5GeneralUnlimitedApRewardData": (
        (
            ("rewardIndex", "int"), ("rewardItem", "clz_Torappu_ItemBundle"),
        ),
    ),
    "clz_Torappu_ActivityYear5GeneralData": (
        (
            ("constData", "clz_Torappu_ActivityYear5GeneralConstData"),
            ("unlimitedApRewards", "[clz_Torappu_ActivityYear5GeneralUnlimitedApRewardData]"),
        ),
    ),
    "dict__string__clz_Torappu_ActivityYear5GeneralData": (
        (
            ("key", "string"), ("value", "clz_Torappu_ActivityYear5GeneralData"),
        ),
    ),
    "clz_Torappu_Act35SideData_Act35SideChallengeData": (
        (
            ("challengeId", "string"), ("challengeName", "string"), ("challengeDesc", "string"), ("sortId", "int"),
            ("challengePicId", "string"), ("challengeIconId", "string"), ("openTime", "long"),
            ("preposedChallengeId", "string"), ("passRound", "int"), ("passRoundScore", "int"),
            ("roundIdList", "[string]"),
        ),
    ),
    "dict__string__clz_Torappu_Act35SideData_Act35SideChallengeData": (
        (
            ("key", "string"), ("value", "clz_Torappu_Act35SideData_Act35SideChallengeData"),
        ),
    ),
    "clz_Torappu_Act35SideData_Act35SideRoundData": (
        (
            ("roundId", "string"), ("challengeId", "string"), ("round", "int"), ("roundPassRating", "int"),
            ("isMaterialRandom", "bool"), ("fixedMaterialList", "[dict__string__int]"), ("passRoundCoin", "int"),
        ),
    ),
    "dict__string__clz_Torappu_Act35SideData_Act35SideRoundData": (
        (
            ("key", "string"), ("value", "clz_Torappu_Act35SideData_Act35SideRoundData"),
        ),
    ),
    "clz_Torappu_Act35SideData_Act35SideChallengeTaskData": (
        (
            ("taskId", "string"), ("taskDesc", "string"), ("materialId", "string"), ("materialNum", "int"),
            ("passTaskCoin", "int"),
        ),
    ),
    "dict__string__clz_Torappu_Act35SideData_Act35SideChallengeTaskData": (
        (
            ("key", "string"), ("value", "clz_Torappu_Act35SideData_Act35SideChallengeTaskData"),
        ),
    ),
    "clz_Torappu_Act35SideData_Act35sideCardMaterialData": (
        (
            ("materialId", "string"), ("count", "int"),
        ),
    ),
    "clz_Torappu_Act35SideData_Act35SideCardLevelData": (
        (
            ("cardLevel", "int"), ("cardName", "string"), ("cardDesc", "string"),
            ("inputMaterialList", "[clz_Torappu_Act35SideData_Act35sideCardMaterialData]"),
            ("outputMaterialList", "[clz_Torappu_Act35SideData_Act35sideCardMaterialData]"),
        ),
    ),
    "clz_Torappu_Act35SideData_Act35SideCardData": (
        (
            ("cardId", "string"), ("sortId", "int"), ("rank", "int"), ("cardFace", "string"), ("cardPic", "string"),
            ("levelDataList", "[clz_Torappu_Act35SideData_Act35SideCardLevelData]"),
        ),
    ),
    "dict__string__clz_Torappu_Act35SideData_Act35SideCardData": (
        (
            ("key", "string"), ("value", "clz_Torappu_Act35SideData_Act35SideCardData"),
        ),
    ),
    "clz_Torappu_Act35SideData_Act35SideMaterialData": (
        (
            ("materialId", "string"), ("sortId", "int"), ("materialIcon", "string"), ("materialName", "string"),
            ("materialRating", "int"),
        ),
    ),
    "dict__string__clz_Torappu_Act35SideData_Act35SideMaterialData": (
        (
            ("key", "string"), ("value", "clz_Torappu_Act35SideData_Act35SideMaterialData"),
        ),
    ),
    "clz_Torappu_Act35SideData_Act35SideDialogueData": (
        (
            ("sortId", "int"), ("iconId", "string"), ("name", "string"), ("content", "string"),
            ("bgType", "enum__Torappu_Act35SideData_DialogueNameBgType"),
        ),
    ),
    "clz_Torappu_Act35SideData_Act35SideDialogueGroupData": (
        (
            ("type", "enum__Torappu_Act35SideData_DialogueType"),
            ("dialogDataList", "[clz_Torappu_Act35SideData_Act35SideDialogueData]"),
        ),
    ),
    "dict__string__clz_Torappu_Act35SideData_Act35SideDialogueGroupData": (
        (
            ("key", "string"), ("value", "clz_Torappu_Act35SideData_Act35SideDialogueGroupData"),
        ),
    ),
    "clz_Torappu_Act35SideData_Act35SideMileStoneGrandRewardInfo": (
        (
            ("itemName", "string"), ("level", "int"),
        ),
    ),
    "clz_Torappu_Act35SideData_Act35SideConstData": (
        (
            ("campaignStageId", "string"), ("campaignEnemyCnt", "int"),
            ("milestoneGrandRewardInfoList", "[clz_Torappu_Act35SideData_Act35SideMileStoneGrandRewardInfo]"),
            ("unlockLevelId", "string"), ("birdSpineLowRate", "float"), ("birdSpineHighRate", "float"),
            ("cardMaxLevel", "int"), ("maxSlotCnt", "int"), ("cardRefreshNum", "int"), ("initSlotCnt", "int"),
            ("bonusMaterialId", "string"), ("introRoundIdList", "[string]"), ("challengeUnlockText", "string"),
            ("slotUnlockText", "string"), ("estimateRatio", "int"), ("carvingUnlockToastText", "string"),
        ),
    ),
    "clz_Torappu_Act35SideData_Act35SideMileStoneData": (
        (
            ("mileStoneId", "string"), ("mileStoneLvl", "int"), ("needPointCnt", "int"),
            ("rewardItem", "clz_Torappu_ItemBundle"),
        ),
    ),
    "clz_Torappu_Act35SideData_Act35SideZoneAdditionData": (
        (
            ("zoneId", "string"), ("unlockText", "string"),
        ),
    ),
    "dict__string__clz_Torappu_Act35SideData_Act35SideZoneAdditionData": (
        (
            ("key", "string"), ("value", "clz_Torappu_Act35SideData_Act35SideZoneAdditionData"),
        ),
    ),
    "clz_Torappu_Act35SideData": (
        (
            ("challengeDataMap", "[dict__string__clz_Torappu_Act35SideData_Act35SideChallengeData]"),
            ("roundDataMap", "[dict__string__clz_Torappu_Act35SideData_Act35SideRoundData]"),
            ("taskDataMap", "[dict__string__clz_Torappu_Act35SideData_Act35SideChallengeTaskData]"),
            ("cardDataMap", "[dict__string__clz_Torappu_Act35SideData_Act35SideCardData]"),
            ("materialDataMap", "[dict__string__clz_Torappu_Act35SideData_Act35SideMaterialData]"),
            ("dialogueGroupDataMap", "[dict__string__clz_Torappu_Act35SideData_Act35SideDialogueGroupData]"),
            ("constData", "clz_Torappu_Act35SideData_Act35SideConstData"),
            ("mileStoneList", "[clz_Torappu_Act35SideData_Act35SideMileStoneData]"),
            ("zoneAdditionDataMap", "[dict__string__clz_Torappu_Act35SideData_Act35SideZoneAdditionData]"),
        ),
    ),
    "dict__string__clz_Torappu_Act35SideData": (
        (
            ("key", "string"), ("value", "clz_Torappu_Act35SideData"),
        ),
    ),
    "clz_Torappu_ActVecBreakV2BossData": (
        (
            ("enemyId", "string"), ("name", "string"), ("desc", "string"), ("level", "int"), ("iconId", "string"),
            ("levelDecoFigureId", "string"), ("levelDecoSignId", "string"), ("decoId", "string"),
        ),
    ),
    "clz_Torappu_ActVecBreakV2OffenseStageData": (
        (
            ("stageId", "string"), ("level", "int"), ("levelLayout", "string"), ("storyDesc", "string"),
            ("particleType", "enum__Torappu_ActVecBreakV2ParticleType"),
            ("bossData", "clz_Torappu_ActVecBreakV2BossData"),
        ),
    ),
    "dict__string__clz_Torappu_ActVecBreakV2OffenseStageData": (
        (
            ("key", "string"), ("value", "clz_Torappu_ActVecBreakV2OffenseStageData"),
        ),
    ),
    "clz_Torappu_ActVecBreakV2HardStageData": (
        (
            ("stageId", "string"), ("orderType", "enum__Torappu_ActVecBreakV2StageOrderType"),
            ("storyDesc", "string"), ("bossData", "clz_Torappu_ActVecBreakV2BossData"),
        ),
    ),
    "dict__string__clz_Torappu_ActVecBreakV2HardStageData": (
        (
            ("key", "string"), ("value", "clz_Torappu_ActVecBreakV2HardStageData"),
        ),
    ),
    "clz_Torappu_ActVecBreakV2DefenseBasicData": (
        (
            ("stageId", "string"), ("groupId", "string"), ("sortId", "int"), ("startTs", "long"),
        ),
    ),
    "dict__string__clz_Torappu_ActVecBreakV2DefenseBasicData": (
        (
            ("key", "string"), ("value", "clz_Torappu_ActVecBreakV2DefenseBasicData"),
        ),
    ),
    "clz_Torappu_ActVecBreakV2DefenseDetailData": (
        (
            ("stageId", "string"), ("buffId", "string"), ("defenseCharLimit", "int"), ("bossIconId", "string"),
        ),
    ),
    "dict__string__clz_Torappu_ActVecBreakV2DefenseDetailData": (
        (
            ("key", "string"), ("value", "clz_Torappu_ActVecBreakV2DefenseDetailData"),
        ),
    ),
    "clz_Torappu_ActVecBreakV2ZoneData": (
        (
            ("zoneId", "string"), ("stageLockHint", "string"),
        ),
    ),
    "dict__string__clz_Torappu_ActVecBreakV2ZoneData": (
        (
            ("key", "string"), ("value", "clz_Torappu_ActVecBreakV2ZoneData"),
        ),
    ),
    "clz_Torappu_ActVecBreakV2DefenseGroupData": (
        (
            ("groupId", "string"), ("sortId", "int"), ("orderedStageList", "[string]"),
        ),
    ),
    "dict__string__clz_Torappu_ActVecBreakV2DefenseGroupData": (
        (
            ("key", "string"), ("value", "clz_Torappu_ActVecBreakV2DefenseGroupData"),
        ),
    ),
    "clz_Torappu_ActVecBreakV2BattleBuffData": (
        (
            ("buffId", "string"), ("name", "string"), ("desc", "string"), ("iconId", "string"),
            ("runeData", "clz_Torappu_RuneTable_PackedRuneData"),
        ),
    ),
    "dict__string__clz_Torappu_ActVecBreakV2BattleBuffData": (
        (
            ("key", "string"), ("value", "clz_Torappu_ActVecBreakV2BattleBuffData"),
        ),
    ),
    "clz_Torappu_ActVecBreakV2MilestoneItemData": (
        (
            ("milestoneId", "string"), ("orderId", "int"), ("tokenNum", "int"), ("reward", "clz_Torappu_ItemBundle"),
            ("availTime", "long"),
        ),
    ),
    "clz_Torappu_ActVecBreakV2StageRewardData_LimitedRewardData": (
        (
            ("startTs", "long"), ("endTs", "long"), ("rewardCnt", "int"),
        ),
    ),
    "clz_Torappu_ActVecBreakV2StageRewardData": (
        (
            ("stageId", "string"), ("completeRewardCnt", "int"), ("normalRewardCnt", "int"),
            ("limitReward", "clz_Torappu_ActVecBreakV2StageRewardData_LimitedRewardData"),
        ),
    ),
    "dict__string__clz_Torappu_ActVecBreakV2StageRewardData": (
        (
            ("key", "string"), ("value", "clz_Torappu_ActVecBreakV2StageRewardData"),
        ),
    ),
    "clz_Torappu_ActVecBreakV2ConstData": (
        (
            ("defenseDesc", "string"), ("defenseOverviewName", "string"), ("milestoneName", "string"),
            ("milestoneItemId", "string"), ("bossDescTitle", "string"), ("defenseUnlockRequireStageId", "string"),
            ("offenseNavLockToastStageId", "string"), ("offenseNavLockToastStr", "string"),
            ("offenseHardUnlockToast", "string"), ("hardUnlockStageId", "string"),
            ("defenseRetreatSingleText", "string"), ("defenseRetreatMultipleText", "string"),
            ("defenseReplaceText", "string"), ("defenseEquipBuffLimit", "int"), ("displayMedalId", "string"),
            ("defenseAddBuffToast", "string"), ("defenseRemoveBuffToast", "string"),
            ("defenseReplaceBuffToast", "string"), ("defenseBuffExceedToast", "string"),
            ("defendSameGroupHint", "string"), ("defendOtherHint", "string"), ("defenseBuffLockToast", "string"),
            ("offenseBuffSelectUnsaveHint", "string"), ("defenceBattleFinishEquipText", "string"),
            ("defenceBattleFinishActivateText", "string"), ("defenceBattleFinishSquadText", "string"),
            ("milestoneTrackId", "string"), ("themeColor", "string"), ("subTitleName", "string"),
        ),
    ),
    "clz_Torappu_ActVecBreakV2ScheduleBlockData": (
        (
            ("startTs", "long"), ("endTs", "long"),
        ),
    ),
    "clz_Torappu_ActVecBreakV2Data": (
        (
            ("offenseStageDict", "[dict__string__clz_Torappu_ActVecBreakV2OffenseStageData]"),
            ("hardStageDict", "[dict__string__clz_Torappu_ActVecBreakV2HardStageData]"),
            ("defenseBasicDict", "[dict__string__clz_Torappu_ActVecBreakV2DefenseBasicData]"),
            ("defenseDetailDict", "[dict__string__clz_Torappu_ActVecBreakV2DefenseDetailData]"),
            ("zoneDict", "[dict__string__clz_Torappu_ActVecBreakV2ZoneData]"),
            ("defenseGroupDict", "[dict__string__clz_Torappu_ActVecBreakV2DefenseGroupData]"),
            ("battleBuffDict", "[dict__string__clz_Torappu_ActVecBreakV2BattleBuffData]"),
            ("milestoneList", "[clz_Torappu_ActVecBreakV2MilestoneItemData]"),
            ("stageRewardDict", "[dict__string__clz_Torappu_ActVecBreakV2StageRewardData]"),
            ("constData", "clz_Torappu_ActVecBreakV2ConstData"), ("squadBuffAvailStageList", "[string]"),
            ("scheduleBlockList", "[clz_Torappu_ActVecBreakV2ScheduleBlockData]"), ("defenseZoneId", "string"),
            ("offenseZoneId", "string"), ("hardZoneId", "string"), ("firstDefenseStageId", "string"),
        ),
    ),
    "dict__string__clz_Torappu_ActVecBreakV2Data": (
        (
            ("key", "string"), ("value", "clz_Torappu_ActVecBreakV2Data"),
        ),
    ),
    "clz_Torappu_Act36SideData_Act36SideZoneAdditionData": (
        (
            ("zoneId", "string"), ("zoneIconId", "string"), ("unlockText", "string"), ("displayTime", "long"),
        ),
    ),
    "dict__string__clz_Torappu_Act36SideData_Act36SideZoneAdditionData": (
        (
            ("key", "string"), ("value", "clz_Torappu_Act36SideData_Act36SideZoneAdditionData"),
        ),
    ),
    "clz_Torappu_Act36SideData_Act36SideEnemyHandbookData": (
        (
            ("enemyHandbookId", "string"), ("spriteId", "string"), ("sortId", "int"), ("foodTypeId", "string"),
            ("foodAmountId", "string"),
        ),
    ),
    "dict__string__clz_Torappu_Act36SideData_Act36SideEnemyHandbookData": (
        (
            ("key", "string"), ("value", "clz_Torappu_Act36SideData_Act36SideEnemyHandbookData"),
        ),
    ),
    "clz_Torappu_Act36SideData_Act36SideTokenHandbookData": (
        (
            ("tokenHandbookId", "string"), ("spriteId", "string"), ("sortId", "int"), ("tokenAbility", "string"),
            ("tokenDescrption", "string"),
        ),
    ),
    "dict__string__clz_Torappu_Act36SideData_Act36SideTokenHandbookData": (
        (
            ("key", "string"), ("value", "clz_Torappu_Act36SideData_Act36SideTokenHandbookData"),
        ),
    ),
    "clz_Torappu_Act36SideData_Act36SideConstData": (
        (
            ("rewardFailed", "string"), ("rewardReceiveNumber", "int"),
        ),
    ),
    "clz_Torappu_Act36SideData": (
        (
            ("zoneAdditionData", "[dict__string__clz_Torappu_Act36SideData_Act36SideZoneAdditionData]"),
            ("enemyHandbookData", "[dict__string__clz_Torappu_Act36SideData_Act36SideEnemyHandbookData]"),
            ("tokenHandbookData", "[dict__string__clz_Torappu_Act36SideData_Act36SideTokenHandbookData]"),
            ("constData", "clz_Torappu_Act36SideData_Act36SideConstData"),
        ),
    ),
    "dict__string__clz_Torappu_Act36SideData": (
        (
            ("key", "string"), ("value", "clz_Torappu_Act36SideData"),
        ),
    ),
    "clz_Torappu_Act38SideData_Act38SideZoneAdditionData": (
        (
            ("zoneId", "string"), ("unlockText", "string"),
        ),
    ),
    "dict__string__clz_Torappu_Act38SideData_Act38SideZoneAdditionData": (
        (
            ("key", "string"), ("value", "clz_Torappu_Act38SideData_Act38SideZoneAdditionData"),
        ),
    ),
    "clz_Torappu_Act38SideData_Act38SidePuzzleInfo": (
        (
            ("puzzleId", "string"), ("sortId", "int"), ("startTime", "long"), ("puzzleGroupId", "string"),
        ),
    ),
    "dict__string__clz_Torappu_Act38SideData_Act38SidePuzzleInfo": (
        (
            ("key", "string"), ("value", "clz_Torappu_Act38SideData_Act38SidePuzzleInfo"),
        ),
    ),
    "clz_Torappu_Act38SideData_Act38SideNpcDialogData": (
        (
            ("desc", "string"), ("dialogType", "enum__Torappu_Act38SideData_NpcDialogType"),
            ("emoSpineName", "string"),
        ),
    ),
    "clz_Torappu_Act38SideData_ConstData": (
        (
            ("npcIdleSpineName", "string"), ("puzzleMapAnimGroupId", "string"), ("puzzleCrossDayTrackId", "string"),
            ("puzzleListText", "string"), ("puzzleRewardNum", "int"),
        ),
    ),
    "clz_Torappu_Act38SideData_Act38SidePuzzleGroupFocusData": (
        (
            ("puzzleGroupId", "string"), ("xAxisFocusPos", "float"),
        ),
    ),
    "dict__string__clz_Torappu_Act38SideData_Act38SidePuzzleGroupFocusData": (
        (
            ("key", "string"), ("value", "clz_Torappu_Act38SideData_Act38SidePuzzleGroupFocusData"),
        ),
    ),
    "clz_Torappu_Act38SideData": (
        (
            ("zoneAdditionDataMap", "[dict__string__clz_Torappu_Act38SideData_Act38SideZoneAdditionData]"),
            ("puzzleInfoMap", "[dict__string__clz_Torappu_Act38SideData_Act38SidePuzzleInfo]"),
            ("npcDialogList", "[clz_Torappu_Act38SideData_Act38SideNpcDialogData]"),
            ("constData", "clz_Torappu_Act38SideData_ConstData"),
            ("puzzleGroupFocusDataMap", "[dict__string__clz_Torappu_Act38SideData_Act38SidePuzzleGroupFocusData]"),
        ),
    ),
    "dict__string__clz_Torappu_Act38SideData": (
        (
            ("key", "string"), ("value", "clz_Torappu_Act38SideData"),
        ),
    ),
    "clz_Torappu_ActArcadeData_ArcadeStageRankRewardLevelData": (
        (
            ("rank", "enum__Torappu_ActArcadeData_Rank"), ("rankScore", "int"), ("coinCnt", "int"),
        ),
    ),
    "clz_Torappu_ActArcadeData_ArcadeStageRankRewardData": (
        (
            ("stageId", "string"), ("maxRewardRank", "enum__Torappu_ActArcadeData_Rank"),
            ("rankRewardLevelDatas", "[clz_Torappu_ActArcadeData_ArcadeStageRankRewardLevelData]"),
        ),
    ),
    "clz_Torappu_ActArcadeData_ArcadeStageAdditionalData": (
        (
            ("stageId", "string"), ("zoneId", "string"), ("mechDescription", "string"), ("sortId", "int"),
            ("maxSlot", "int"), ("rankRewardData", "clz_Torappu_ActArcadeData_ArcadeStageRankRewardData"),
        ),
    ),
    "dict__string__clz_Torappu_ActArcadeData_ArcadeStageAdditionalData": (
        (
            ("key", "string"), ("value", "clz_Torappu_ActArcadeData_ArcadeStageAdditionalData"),
        ),
    ),
    "clz_Torappu_ActArcadeData_ArcadeZoneAdditionalData": (
        (
            ("zoneId", "string"), ("sortId", "int"), ("zoneName", "string"), ("startTs", "long"), ("endTs", "long"),
            ("stages", "[string]"), ("subModeType", "enum__Torappu_ActArcadeData_SubModeType"),
            ("zoneDesc", "string"),
        ),
    ),
    "dict__string__clz_Torappu_ActArcadeData_ArcadeZoneAdditionalData": (
        (
            ("key", "string"), ("value", "clz_Torappu_ActArcadeData_ArcadeZoneAdditionalData"),
        ),
    ),
    "clz_Torappu_ActArcadeData_ArcadeBadgeTierData": (
        (
            ("badgeTierId", "string"), ("sortId", "int"), ("badgeTierIconId", "string"),
            ("badgeTierShareIconId", "string"), ("badgeTierEffectId", "string"), ("title", "string"),
            ("desc", "string"), ("buffId", "string"), ("unlockDesc", "string"),
            ("runeData", "clz_Torappu_RuneTable_PackedRuneData"),
        ),
    ),
    "dict__string__clz_Torappu_ActArcadeData_ArcadeBadgeTierData": (
        (
            ("key", "string"), ("value", "clz_Torappu_ActArcadeData_ArcadeBadgeTierData"),
        ),
    ),
    "clz_Torappu_ActArcadeData_ArcadeBadgeData": (
        (
            ("badgeId", "string"), ("badgeType", "enum__Torappu_ActArcadeData_BadgeType"), ("sortId", "int"),
            ("badgeName", "string"), ("buffRangeDesc", "string"), ("hasScore", "bool"), ("scoreZone", "string"),
            ("tiers", "[dict__string__clz_Torappu_ActArcadeData_ArcadeBadgeTierData]"),
        ),
    ),
    "dict__string__clz_Torappu_ActArcadeData_ArcadeBadgeData": (
        (
            ("key", "string"), ("value", "clz_Torappu_ActArcadeData_ArcadeBadgeData"),
        ),
    ),
    "clz_Torappu_ActArcadeData_ArcadeBadgeTypeData": (
        (
            ("badgeType", "enum__Torappu_ActArcadeData_BadgeType"), ("badgeTypeName", "string"), ("sortId", "int"),
            ("buffRangeDesc", "string"),
        ),
    ),
    "dict__string__clz_Torappu_ActArcadeData_ArcadeBadgeTypeData": (
        (
            ("key", "string"), ("value", "clz_Torappu_ActArcadeData_ArcadeBadgeTypeData"),
        ),
    ),
    "clz_Torappu_ActArcadeData_ArcadeMilestoneItemData": (
        (
            ("mileStoneId", "string"), ("mileStoneLvl", "int"), ("needPointCnt", "int"),
            ("reward", "clz_Torappu_ItemBundle"),
        ),
    ),
    "clz_Torappu_ActArcadeData_ArcadeConstData": (
        (
            ("milestoneName", "string"), ("milestoneNameEN", "string"), ("milestoneItemId", "string"),
            ("rewardHomeThemeId", "string"), ("rewardHomeThemeText", "string"), ("rewardAvatarId", "string"),
            ("rewardAvatarText", "string"), ("rewardBackgroundId", "string"), ("rewardBackgroundText", "string"),
            ("badgeCollectionName", "string"), ("collectionEntryRelatedBadge", "string"),
            ("zoneEntryUnlockToast", "string"), ("zoneEntryEndText", "string"), ("zoneEntryEndToast", "string"),
            ("rankUnlockNextStage", "string"), ("stageScoreDisplayLimit", "int"),
            ("zoneUltiScoreDisplayLimit", "int"), ("enemyHudScore", "[string]"),
            ("trapNotBuildableInRest", "[string]"),
        ),
    ),
    "clz_Torappu_ActArcadeData": (
        (
            ("stageAdditionDataDict", "[dict__string__clz_Torappu_ActArcadeData_ArcadeStageAdditionalData]"),
            ("zoneAdditionalDataDict", "[dict__string__clz_Torappu_ActArcadeData_ArcadeZoneAdditionalData]"),
            ("badgeDataDict", "[dict__string__clz_Torappu_ActArcadeData_ArcadeBadgeData]"),
            ("tireBadgeIdDict", "[dict__string__string]"),
            ("badgeTypeDataDict", "[dict__string__clz_Torappu_ActArcadeData_ArcadeBadgeTypeData]"),
            ("milestoneList", "[clz_Torappu_ActArcadeData_ArcadeMilestoneItemData]"),
            ("constData", "clz_Torappu_ActArcadeData_ArcadeConstData"),
        ),
    ),
    "dict__string__clz_Torappu_ActArcadeData": (
        (
            ("key", "string"), ("value", "clz_Torappu_ActArcadeData"),
        ),
    ),
    "clz_Torappu_ActMultiV3SelectStepData": (
        (
            ("stepType", "enum__Torappu_ActMultiV3PrepareStepType"), ("sortId", "int"), ("time", "int"),
            ("hintTime", "int"), ("title", "string"), ("desc", "string"),
        ),
    ),
    "clz_Torappu_ActMultiV3SquadInfoData": (
        (
            ("id", "string"), ("sortId", "int"), ("name", "string"),
            ("modeType", "enum__Torappu_ActMultiV3MapModeType"),
        ),
    ),
    "clz_Torappu_ActMultiV3IdentityData": (
        (
            ("id", "string"), ("sortId", "int"), ("picId", "string"),
            ("type", "enum__Torappu_ActMultiV3IdentityType"), ("maxNum", "int"), ("color", "string"),
        ),
    ),
    "clz_Torappu_ActMultiV3SquadEffectData_Token": (
        (
            ("name", "string"), ("desc", "string"), ("iconId", "string"),
        ),
    ),
    "clz_Torappu_ActMultiV3SquadEffectData": (
        (
            ("id", "string"), ("iconId", "string"), ("sortId", "int"), ("name", "string"), ("themeColor", "string"),
            ("buffDesc", "string"), ("debuffDesc", "string"),
            ("token", "clz_Torappu_ActMultiV3SquadEffectData_Token"),
            ("runeData", "clz_Torappu_RuneTable_PackedRuneData"), ("isInitial", "bool"),
        ),
    ),
    "clz_Torappu_ActMultiV3TargetMissionData": (
        (
            ("id", "string"), ("sortId", "int"), ("title", "string"), ("battleDesc", "string"),
            ("description", "string"),
        ),
    ),
    "dict__string__clz_Torappu_ActMultiV3TargetMissionData": (
        (
            ("key", "string"), ("value", "clz_Torappu_ActMultiV3TargetMissionData"),
        ),
    ),
    "clz_Torappu_ActMultiV3MapTypeData": (
        (
            ("modeId", "string"), ("mode", "enum__Torappu_ActMultiV3MapModeType"),
            ("difficulty", "enum__Torappu_ActMultiV3MapDiffType"), ("isDefaultSelectInQuickMatch", "bool"),
            ("squadMax", "int"), ("matchUnlockModeId", "string"), ("matchUnlockParam", "int"),
            ("stageIdInModeList", "[string]"), ("unlockHint", "string"),
        ),
    ),
    "dict__string__clz_Torappu_ActMultiV3MapTypeData": (
        (
            ("key", "string"), ("value", "clz_Torappu_ActMultiV3MapTypeData"),
        ),
    ),
    "clz_Torappu_ActMultiV3MapData": (
        (
            ("stageId", "string"), ("modeId", "string"), ("sortId", "int"), ("missionIdList", "[string]"),
            ("displayEnemyIdList", "[string]"), ("previewIconId", "string"),
        ),
    ),
    "dict__string__clz_Torappu_ActMultiV3MapData": (
        (
            ("key", "string"), ("value", "clz_Torappu_ActMultiV3MapData"),
        ),
    ),
    "clz_Torappu_ActMultiV3MapModeData": (
        (
            ("modeType", "enum__Torappu_ActMultiV3MapModeType"), ("name", "string"), ("iconId", "string"),
            ("color", "string"), ("quickMatchSortId", "int"), ("stageOverviewSortId", "int"), ("unlockTs", "long"),
            ("unlockPageTitle", "string"), ("unlockPageDesc", "string"),
        ),
    ),
    "dict__string__clz_Torappu_ActMultiV3MapModeData": (
        (
            ("key", "string"), ("value", "clz_Torappu_ActMultiV3MapModeData"),
        ),
    ),
    "clz_Torappu_ActMultiV3MapDiffData": (
        (
            ("diffType", "enum__Torappu_ActMultiV3MapDiffType"), ("name", "string"),
        ),
    ),
    "dict__string__clz_Torappu_ActMultiV3MapDiffData": (
        (
            ("key", "string"), ("value", "clz_Torappu_ActMultiV3MapDiffData"),
        ),
    ),
    "clz_Torappu_ActMultiV3TitleData": (
        (
            ("order", "int"), ("titleDesc", "string"), ("isBack", "bool"),
        ),
    ),
    "dict__string__clz_Torappu_ActMultiV3TitleData": (
        (
            ("key", "string"), ("value", "clz_Torappu_ActMultiV3TitleData"),
        ),
    ),
    "clz_Torappu_ActMultiV3PhotoSlotData": (
        (
            ("slotPosX", "float"), ("slotPosY", "float"), ("slotRotZ", "int"), ("slotScale", "float"),
            ("slotAnimName", "string"),
        ),
    ),
    "clz_Torappu_ActMultiV3PhotoTypeData": (
        (
            ("photoTypeName", "string"), ("sortId", "int"), ("background", "string"), ("photoDesc", "string"),
            ("slots", "[clz_Torappu_ActMultiV3PhotoSlotData]"),
        ),
    ),
    "dict__string__clz_Torappu_ActMultiV3PhotoTypeData": (
        (
            ("key", "string"), ("value", "clz_Torappu_ActMultiV3PhotoTypeData"),
        ),
    ),
    "clz_Torappu_ActMultiV3WeeklyPhotoRewardData": (
        (
            ("order", "int"), ("titleDesc", "string"), ("unlockTime", "long"),
            ("rewards", "[clz_Torappu_ItemBundle]"),
        ),
    ),
    "dict__string__clz_Torappu_ActMultiV3WeeklyPhotoRewardData": (
        (
            ("key", "string"), ("value", "clz_Torappu_ActMultiV3WeeklyPhotoRewardData"),
        ),
    ),
    "clz_Torappu_ActMultiV3MatchPosUnlockCond": (
        (
            ("diff", "enum__Torappu_ActMultiV3MapDiffType"), ("completeMapCount", "int"), ("requireMapStar", "int"),
            ("unlockHint", "string"),
        ),
    ),
    "clz_Torappu_ActMultiV3MatchPosData": (
        (
            ("matchPos", "enum__Torappu_ActMultiV3MatchPosType"), ("sortId", "int"), ("name", "string"),
            ("desc", "string"), ("posToast", "string"), ("matchDesc", "string"),
            ("unlockCond", "clz_Torappu_ActMultiV3MatchPosUnlockCond"),
        ),
    ),
    "dict__string__clz_Torappu_ActMultiV3MatchPosData": (
        (
            ("key", "string"), ("value", "clz_Torappu_ActMultiV3MatchPosData"),
        ),
    ),
    "clz_Torappu_ActMultiV3StarRewardData": (
        (
            ("starNum", "int"), ("rewards", "[clz_Torappu_ItemBundle]"), ("dailyMissionPoint", "int"),
        ),
    ),
    "clz_Torappu_ActMultiV3DiffStarRewardData": (
        (
            ("diffType", "enum__Torappu_ActMultiV3MapDiffType"),
            ("starRewardDatas", "[clz_Torappu_ActMultiV3StarRewardData]"),
        ),
    ),
    "dict__string__clz_Torappu_ActMultiV3DiffStarRewardData": (
        (
            ("key", "string"), ("value", "clz_Torappu_ActMultiV3DiffStarRewardData"),
        ),
    ),
    "clz_Torappu_ActMultiV3MilestoneData": (
        (
            ("id", "string"), ("level", "int"), ("needPointCnt", "int"), ("rewardItem", "clz_Torappu_ItemBundle"),
            ("availTime", "long"),
        ),
    ),
    "clz_Torappu_ActMultiV3TipsData": (
        (
            ("id", "string"), ("txt", "string"), ("weight", "int"),
        ),
    ),
    "clz_Torappu_CommonReportPlayerData": (
        (
            ("id", "string"), ("sortId", "int"), ("txt", "string"), ("desc", "string"),
        ),
    ),
    "clz_Torappu_ActMultiV3TempCharData": (
        (
            ("charId", "string"), ("level", "int"), ("evolvePhase", "enum__Torappu_EvolvePhase"),
            ("mainSkillLevel", "int"), ("specializeLevel", "int"), ("potentialRank", "int"), ("favorPoint", "int"),
            ("skinId", "string"),
        ),
    ),
    "clz_Torappu_ActMultiV3ConstToastData": (
        (
            ("noRoom", "string"), ("fullRoom", "string"), ("roomIdFormatError", "string"),
            ("roomIdCopySuccess", "string"), ("banned", "string"), ("serverOverload", "string"),
            ("matchAliveFailed", "string"), ("createRoomAliveFailed", "string"), ("joinRoomAliveFailed", "string"),
            ("roomOwnerReviseMap", "string"), ("roomCollaboratorReviseMap", "string"),
            ("roomCollaboratorJoinRoom", "string"), ("roomCollaboratorExitRoom", "string"),
            ("roomOwnerReviseMode", "string"), ("roomCollaboratorReviseMode", "string"),
            ("continuousClicks", "string"), ("matchNoProject", "string"), ("otherModeTrainingLock", "string"),
            ("teamLock", "string"), ("mentorLockTips", "string"), ("unlockMentorInMatch", "string"),
            ("unlockInverseMode", "string"), ("unlockNewMapType", "string"), ("teamFullLow", "string"),
            ("teamFullHigh", "string"), ("difficultUnlock", "string"), ("weeklyAlbumTimeUnlock", "string"),
            ("weeklyAlbumCommitUnlock", "string"), ("squadLockHint", "string"), ("squadEffectEditHint", "string"),
            ("inverseModeUnlockHint", "string"), ("noPhotoInTemplateHint", "string"),
            ("cannotResubmitHint", "string"), ("cannotSaveTitleChange", "string"),
            ("matchPrepareRoomClose", "string"), ("stageListViewTimeLockToast", "string"),
        ),
    ),
    "clz_Torappu_ActMultiV3ConstData_PingCond": (
        (
            ("cond", "int"), ("txt", "string"),
        ),
    ),
    "clz_Torappu_ActMultiV3InverseUnlockCond": (
        (
            ("diff", "enum__Torappu_ActMultiV3MapDiffType"), ("requireStarCnt", "int"),
        ),
    ),
    "clz_Torappu_ActMultiV3ConstData": (
        (
            ("milestoneId", "string"), ("roomNumCopyDesc", "string"), ("noMapRoomNumCopyDesc", "string"),
            ("randomMapRoomNumCopyDesc", "string"), ("targetCd", "int"), ("squadMinNum", "int"),
            ("squadMaxNum", "int"), ("defenseTraMax", "int"), ("defenseOrdMax", "int"), ("defenseDifMax", "int"),
            ("stageChooseAnimRandomStageIdList", "[string]"), ("requireStarsPerBuffKey", "int"),
            ("maxUnlockNum", "int"), ("mapUnlockDesc1", "string"), ("mapUnlockDesc2", "string"),
            ("mapUnlockDesc3", "string"), ("mapUnlockDesc4", "string"), ("mapUnlockDesc5", "string"),
            ("mapUnlockDesc6", "string"), ("mapUnlockDesc7", "string"), ("difUnlockCond", "int"),
            ("ordRewardStageId", "string"), ("difRewardStageId", "string"), ("maxMatchTime", "int"),
            ("tipsSwitchTime", "int"), ("pingConds", "[clz_Torappu_ActMultiV3ConstData_PingCond]"), ("chatCd", "int"),
            ("chatTime", "int"), ("markCd", "int"), ("markCond1", "int"), ("markCond2", "int"),
            ("dailyMissionParam", "int"), ("dailyMissionName", "string"), ("dailyMissionDesc", "string"),
            ("dailyMissionRule", "string"), ("missionDesc", "string"),
            ("dailyMissionRewardItem", "clz_Torappu_ItemBundle"), ("normalGreatVoiceStar", "int"),
            ("footballGreatVoiceNum", "int"), ("defenceGreatVoiceWave", "int"), ("reportMaxNum", "int"),
            ("reward1Id", "string"), ("reward1Text", "string"), ("reward2Id", "string"), ("reward2Text", "string"),
            ("maxRetryTimeInTeamRoom", "int"), ("maxRetryTimeInMatchRoom", "int"), ("maxRetryTimeInBattle", "int"),
            ("maxOperatorDelay", "double"), ("maxPlaySpeed", "int"), ("delayTimeNeedTip", "int"),
            ("settleRetryTime", "int"), ("playerDisplayTimeMax", "float"), ("isMatchDefaultInverse", "bool"),
            ("inverseUnlockCond", "clz_Torappu_ActMultiV3InverseUnlockCond"), ("inverseModeHint", "string"),
            ("teamUnlockStageId", "string"), ("teamUnlockParam", "int"), ("trainPartnerCharId", "string"),
            ("trainPartnerCharSkinId", "string"), ("trainPartnerPlayerName", "string"),
            ("trainPartnerPlayerLevel", "int"), ("trainPartnerBuffId", "string"),
            ("trainPartnerAvatarGroupType", "enum__Torappu_PlayerAvatarGroupType"),
            ("trainPartnerAvatarId", "string"), ("trainPartnerTitleList", "[string]"),
            ("trainPartnerNameCardSkinId", "string"), ("trainPartnerNameCardSkinTmpl", "int"),
            ("maxPhotoPerType", "int"), ("checkFriendStateTime", "int"), ("photoCharacterDefaultAct", "string"),
            ("trainingStageConfirmDesc", "string"), ("joinRoomLongTimeThreshold", "double"),
            ("invitationSendCd", "int"), ("boatMapReachableSize", "int"), ("boatMapSizeMax", "int"),
            ("boatExitMapOffset", "int"), ("boatEnterTranOffset", "int"), ("boatCollisionLossSpeedFactor", "float"),
            ("boatAirFactor", "float"), ("boatFrictionFactor", "float"), ("boatForceInterval", "float"),
            ("boatExchangeDamageMax", "int"), ("boatExchangeDamageMin", "int"), ("boatExchangeForceMax", "int"),
            ("boatExchangeForceMin", "int"), ("waterSpeedFactor", "float"),
        ),
    ),
    "clz_Torappu_ActMultiV3SailBoatLevelPoolData": (
        (
            ("stageId", "string"), ("startBlockPool", "string"), ("midBlockPool", "string"),
            ("endBlockPool", "string"),
        ),
    ),
    "dict__string__clz_Torappu_ActMultiV3SailBoatLevelPoolData": (
        (
            ("key", "string"), ("value", "clz_Torappu_ActMultiV3SailBoatLevelPoolData"),
        ),
    ),
    "clz_Torappu_ActMultiV3SailBoatBlockPoolData": (
        (
            ("blockPool", "string"), ("blockId", "string"), ("startDirType", "enum__Torappu_ActMultiV3BlockDirType"),
            ("endDirType", "enum__Torappu_ActMultiV3BlockDirType"), ("weight", "int"),
        ),
    ),
    "dict__string__list_clz_Torappu_ActMultiV3SailBoatBlockPoolData": (
        (
            ("key", "string"), ("value", "[clz_Torappu_ActMultiV3SailBoatBlockPoolData]"),
        ),
    ),
    "clz_Torappu_ActMultiV3SailBoatBlockInfoData": (
        (
            ("blockId", "string"), ("blockLevelId", "string"),
            ("startDirType", "enum__Torappu_ActMultiV3BlockDirType"),
            ("endDirType", "enum__Torappu_ActMultiV3BlockDirType"),
            ("blockType", "enum__Torappu_ActMultiV3BlockType"),
        ),
    ),
    "dict__string__clz_Torappu_ActMultiV3SailBoatBlockInfoData": (
        (
            ("key", "string"), ("value", "clz_Torappu_ActMultiV3SailBoatBlockInfoData"),
        ),
    ),
    "clz_Torappu_ActMultiV3Data": (
        (
            ("selectStepDataList", "[clz_Torappu_ActMultiV3SelectStepData]"),
            ("squadInfoList", "[clz_Torappu_ActMultiV3SquadInfoData]"),
            ("identityDataList", "[clz_Torappu_ActMultiV3IdentityData]"),
            ("squadEffectList", "[clz_Torappu_ActMultiV3SquadEffectData]"),
            ("targetMissionDataDict", "[dict__string__clz_Torappu_ActMultiV3TargetMissionData]"),
            ("mapTypeDataDict", "[dict__string__clz_Torappu_ActMultiV3MapTypeData]"),
            ("mapDataDict", "[dict__string__clz_Torappu_ActMultiV3MapData]"),
            ("mapModeDataDict", "[dict__string__clz_Torappu_ActMultiV3MapModeData]"),
            ("mapDiffDataDict", "[dict__string__clz_Torappu_ActMultiV3MapDiffData]"),
            ("missionTitleDict", "[dict__string__string]"),
            ("titleDataDict", "[dict__string__clz_Torappu_ActMultiV3TitleData]"),
            ("photoTypeDataDict", "[dict__string__clz_Torappu_ActMultiV3PhotoTypeData]"),
            ("photoWeeklyRewardDataDict", "[dict__string__clz_Torappu_ActMultiV3WeeklyPhotoRewardData]"),
            ("matchPosDataDict", "[dict__string__clz_Torappu_ActMultiV3MatchPosData]"),
            ("enabledEmoticonThemeIdList", "[string]"),
            ("diffStarRewardDict", "[dict__string__clz_Torappu_ActMultiV3DiffStarRewardData]"),
            ("milestoneList", "[clz_Torappu_ActMultiV3MilestoneData]"),
            ("tipsDataList", "[clz_Torappu_ActMultiV3TipsData]"),
            ("reportDataList", "[clz_Torappu_CommonReportPlayerData]"),
            ("tempCharDataList", "[clz_Torappu_ActMultiV3TempCharData]"),
            ("constToastData", "clz_Torappu_ActMultiV3ConstToastData"),
            ("constData", "clz_Torappu_ActMultiV3ConstData"),
            ("sailBoatLevelPoolDict", "[dict__string__clz_Torappu_ActMultiV3SailBoatLevelPoolData]"),
            ("sailBoatBlockPoolDict", "[dict__string__list_clz_Torappu_ActMultiV3SailBoatBlockPoolData]"),
            ("sailBoatBlockInfoList", "[dict__string__clz_Torappu_ActMultiV3SailBoatBlockInfoData]"),
        ),
    ),
    "dict__string__clz_Torappu_ActMultiV3Data": (
        (
            ("key", "string"), ("value", "clz_Torappu_ActMultiV3Data"),
        ),
    ),
    "clz_Torappu_ActMainSSZoneAdditionData": (
        (
            ("unlockTip", "string"), ("unlockTipAfterRetro", "string"),
        ),
    ),
    "dict__string__clz_Torappu_ActMainSSZoneAdditionData": (
        (
            ("key", "string"), ("value", "clz_Torappu_ActMainSSZoneAdditionData"),
        ),
    ),
    "clz_Torappu_ActMainSSData": (
        (
            ("zoneAdditionDataMap", "[dict__string__clz_Torappu_ActMainSSZoneAdditionData]"),
        ),
    ),
    "dict__string__clz_Torappu_ActMainSSData": (
        (
            ("key", "string"), ("value", "clz_Torappu_ActMainSSData"),
        ),
    ),
    "clz_Torappu_ActivityEnemyDuelMilestoneItemData": (
        (
            ("milestoneId", "string"), ("orderId", "int"), ("tokenNum", "int"), ("reward", "clz_Torappu_ItemBundle"),
            ("availTime", "long"),
        ),
    ),
    "clz_Torappu_ActivityEnemyDuelModeData": (
        (
            ("modeId", "string"), ("isMultiPlayer", "bool"), ("isRoom", "bool"),
            ("modeType", "enum__Torappu_EnemyDuelModeType"), ("stageIds", "[string]"), ("pageId", "int"),
            ("innerSortId", "int"), ("modeName", "string"), ("modeShortName", "string"), ("modeEnName", "string"),
            ("maxPlayer", "int"), ("preposedMode", "string"), ("startTs", "long"), ("endTs", "long"),
            ("entryPicId", "string"), ("titlePics", "[string]"), ("modeTarget", "string"), ("modeDesc", "string"),
            ("modeRecordDesc", "string"), ("extraTag", "bool"), ("modeAvatarPicId", "string"),
            ("modeAvatarName", "string"), ("modeAvatarText", "string"), ("hasUnlockToast", "bool"),
        ),
    ),
    "dict__string__clz_Torappu_ActivityEnemyDuelModeData": (
        (
            ("key", "string"), ("value", "clz_Torappu_ActivityEnemyDuelModeData"),
        ),
    ),
    "clz_Torappu_ActivityEnemyDuelRoundData": (
        (
            ("roundId", "string"), ("modeId", "string"), ("guessTime", "int"), ("round", "int"),
            ("enemyPredefined", "bool"), ("roundScore", "int"), ("enemyScore", "float"),
            ("enemyScoreRandom", "float"), ("enemySideMinLeft", "int"), ("enemySideMaxLeft", "int"),
            ("enemySideMinRight", "int"), ("enemySideMaxRight", "int"), ("enemyPoolLeft", "string"),
            ("enemyPoolRight", "string"), ("canSkip", "bool"), ("canAllIn", "bool"),
        ),
    ),
    "dict__string__clz_Torappu_ActivityEnemyDuelRoundData": (
        (
            ("key", "string"), ("value", "clz_Torappu_ActivityEnemyDuelRoundData"),
        ),
    ),
    "clz_Torappu_ActivityEnemyDuelPoolData": (
        (
            ("enemyId", "string"), ("poolNormal", "float"), ("poolSmallEnemy", "float"), ("poolBoss", "float"),
            ("poolMusic", "float"), ("poolNoSurpriseEnemy", "float"), ("poolGiantBoss", "float"),
            ("poolAntiGiantBoss", "float"),
        ),
    ),
    "dict__string__clz_Torappu_ActivityEnemyDuelPoolData": (
        (
            ("key", "string"), ("value", "clz_Torappu_ActivityEnemyDuelPoolData"),
        ),
    ),
    "clz_Torappu_ActivityEnemyDuelNpcData": (
        (
            ("npcId", "string"), ("avatarId", "string"), ("name", "string"), ("priority", "float"),
            ("specialStrategy", "enum__Torappu_EnemyDuelBetStrategy"), ("npcProb", "float"),
            ("defaultEnemyScore", "float"), ("allinProb", "float"),
        ),
    ),
    "dict__string__clz_Torappu_ActivityEnemyDuelNpcData": (
        (
            ("key", "string"), ("value", "clz_Torappu_ActivityEnemyDuelNpcData"),
        ),
    ),
    "clz_Torappu_ActivityEnemyDuelNpcSelectorData": (
        (
            ("enemyId", "string"), ("score", "float"),
        ),
    ),
    "clz_Torappu_ActivityEnemyDuelNpcSelectorGroupData": (
        (
            ("npcId", "string"), ("data", "[clz_Torappu_ActivityEnemyDuelNpcSelectorData]"),
        ),
    ),
    "dict__string__clz_Torappu_ActivityEnemyDuelNpcSelectorGroupData": (
        (
            ("key", "string"), ("value", "clz_Torappu_ActivityEnemyDuelNpcSelectorGroupData"),
        ),
    ),
    "clz_Torappu_ActivityEnemyDuelEnemyData": (
        (
            ("enemyId", "string"), ("originalEnemyId", "string"), ("tagType", "string"),
        ),
    ),
    "dict__string__clz_Torappu_ActivityEnemyDuelEnemyData": (
        (
            ("key", "string"), ("value", "clz_Torappu_ActivityEnemyDuelEnemyData"),
        ),
    ),
    "clz_Torappu_ActivityEnemyDuelExtraScoreData": (
        (
            ("rankMin", "int"), ("rankMax", "int"), ("tokenNum", "int"),
        ),
    ),
    "clz_Torappu_ActivityEnemyDuelExtraScoreGroupData": (
        (
            ("modeId", "string"), ("data", "[clz_Torappu_ActivityEnemyDuelExtraScoreData]"),
        ),
    ),
    "dict__string__clz_Torappu_ActivityEnemyDuelExtraScoreGroupData": (
        (
            ("key", "string"), ("value", "clz_Torappu_ActivityEnemyDuelExtraScoreGroupData"),
        ),
    ),
    "clz_Torappu_ActivityEnemyDuelAnnounceData": (
        (
            ("startTs", "long"), ("endTs", "long"), ("announceText", "string"), ("showNew", "bool"),
        ),
    ),
    "clz_Torappu_ActivityEnemyDuelSingleCommentData": (
        (
            ("commentId", "string"), ("priority", "int"), ("template", "string"), ("param", "[string]"),
            ("commentText", "string"),
        ),
    ),
    "dict__string__clz_Torappu_ActivityEnemyDuelSingleCommentData": (
        (
            ("key", "string"), ("value", "clz_Torappu_ActivityEnemyDuelSingleCommentData"),
        ),
    ),
    "dict__string__list_dict__string__clz_Torappu_ActivityEnemyDuelSingleCommentData": (
        (
            ("key", "string"), ("value", "[dict__string__clz_Torappu_ActivityEnemyDuelSingleCommentData]"),
        ),
    ),
    "clz_Torappu_ActivityEnemyDuelConstData_PingCond": (
        (
            ("cond", "int"), ("txt", "string"),
        ),
    ),
    "clz_Torappu_ActivityEnemyDuelConstData": (
        (
            ("maxLoadingTime", "float"), ("maxRetryTimeInBattle", "float"), ("maxMatchTime", "float"),
            ("maxRoomTime", "float"), ("maxRetryTimeInTeamRoom", "float"), ("roomReserveTime", "float"),
            ("minRoomNum", "int"), ("roomFinishWaitingTime", "int"), ("roomMasterRestartWaitingTime", "int"),
            ("pingConds", "[clz_Torappu_ActivityEnemyDuelConstData_PingCond]"), ("chatCd", "float"),
            ("chatTime", "float"), ("dailyMissionParam", "int"), ("dailyMissionReward", "clz_Torappu_ItemBundle"),
            ("dailyMissionName", "string"), ("dailyMissionDesc", "string"), ("maxOperatorDelay", "float"),
            ("maxPlaySpeed", "float"), ("delayTimeNeedTip", "float"), ("netBlockTimeNeedTip", "float"),
            ("stageTimeMax", "float"), ("npcCorrectProb", "float"), ("winStreakRoundNum", "int"),
            ("settlementPicNum", "int"), ("timeBeforeSelectAfterRoundBegin", "int"),
            ("npcMaxCorrectCountInStand", "int"), ("battlePhaseTimeMax", "int"),
            ("battleFinishToSettleTimeMax", "int"), ("minBetCd", "float"), ("defaultEmoticonItemId", "string"),
            ("defaultEmoticonPicId", "string"), ("defaultEnemyTag", "string"), ("modeOperationRoundNumber", "int"),
            ("modeOperationInitialScore", "int"), ("modeOperationMaxScore", "int"),
            ("modeOperationSelectTime", "int"), ("modeOperationSelectTimeLast", "int"),
            ("modeOperationSkipParam", "float"), ("modeOperationBetParam", "float"),
            ("modeOperationAllinParam", "float"), ("modeOperationTopRank", "int"), ("modeOperationRankTime", "int"),
            ("modeSoloOperationRankTime", "int"), ("modeOperationRewardMultiplier", "int"),
            ("modeOperationRewardMultiplierAllin", "int"), ("modeOperationHotRoundNumber", "int"),
            ("modeSoloOperationSelectTime", "int"), ("modeStandRoundNumber", "int"), ("modeStandShieldTurn", "int"),
            ("modeStandSelectTime", "int"), ("modeStandSelectTimeLast", "int"), ("modeStandAllinParam", "float"),
            ("modeStandTopRank", "int"), ("modeStandRankTime", "int"), ("modeStandHotRoundNumber", "int"),
            ("milestoneName", "string"), ("milestoneItemId", "string"), ("milestoneItemName", "string"),
            ("milestoneItemText", "string"), ("milestoneTrackId", "string"), ("entryVideoId", "string"),
            ("entryTabText", "string"), ("matchTabText", "string"), ("modeOperationId", "string"),
            ("modeStandId", "string"), ("multiPreposedModeId", "string"), ("entryMusicName", "string"),
            ("milestonePlanName", "string"), ("modeCondLockText", "string"), ("modeTimeLockText", "string"),
            ("titlePicRotateTime", "float"), ("titlePicId", "string"),
        ),
    ),
    "clz_Torappu_ActivityEnemyDuelConstToastData": (
        (
            ("createRoomAliveFailed", "string"), ("joinRoomAliveFailed", "string"), ("roomIdFormatError", "string"),
            ("emptyRoomId", "string"), ("noRoom", "string"), ("continuousClicks", "string"),
            ("matchAliveFailed", "string"), ("serverOverloaded", "string"), ("matchTimeout", "string"),
            ("unlockMultiMode", "string"), ("unlockRoomMode", "string"), ("addFriendInRoom", "string"),
            ("roomIdCopySuccess", "string"), ("entryModeLock", "string"),
        ),
    ),
    "clz_Torappu_ActivityEnemyDuelTipsData": (
        (
            ("id", "string"), ("txt", "string"), ("weight", "int"), ("modeIds", "[string]"),
        ),
    ),
    "clz_Torappu_ActivityEnemyDuelData": (
        (
            ("milestoneList", "[clz_Torappu_ActivityEnemyDuelMilestoneItemData]"),
            ("modeData", "[dict__string__clz_Torappu_ActivityEnemyDuelModeData]"),
            ("roundData", "[dict__string__clz_Torappu_ActivityEnemyDuelRoundData]"),
            ("poolData", "[dict__string__clz_Torappu_ActivityEnemyDuelPoolData]"),
            ("npcData", "[dict__string__clz_Torappu_ActivityEnemyDuelNpcData]"),
            ("npcSelectorData", "[dict__string__clz_Torappu_ActivityEnemyDuelNpcSelectorGroupData]"),
            ("enemyData", "[dict__string__clz_Torappu_ActivityEnemyDuelEnemyData]"),
            ("extraScoreData", "[dict__string__clz_Torappu_ActivityEnemyDuelExtraScoreGroupData]"),
            ("basicScores", "[int]"), ("announceData", "[clz_Torappu_ActivityEnemyDuelAnnounceData]"),
            ("commentData", "[dict__string__list_dict__string__clz_Torappu_ActivityEnemyDuelSingleCommentData]"),
            ("constData", "clz_Torappu_ActivityEnemyDuelConstData"),
            ("constToastData", "clz_Torappu_ActivityEnemyDuelConstToastData"),
            ("tipsData", "[clz_Torappu_ActivityEnemyDuelTipsData]"), ("enabledEmoticonThemeIdList", "[string]"),
        ),
    ),
    "dict__string__clz_Torappu_ActivityEnemyDuelData": (
        (
            ("key", "string"), ("value", "clz_Torappu_ActivityEnemyDuelData"),
        ),
    ),
    "clz_Torappu_Act42SideData_Act42SideTrustorData": (
        (
            ("trustorId", "string"), ("sortId", "int"), ("trustorName", "string"), ("trustorIconSmall", "string"),
            ("trustorIconLarge", "string"), ("gunId", "string"), ("taskList", "[string]"),
        ),
    ),
    "dict__string__clz_Torappu_Act42SideData_Act42SideTrustorData": (
        (
            ("key", "string"), ("value", "clz_Torappu_Act42SideData_Act42SideTrustorData"),
        ),
    ),
    "clz_Torappu_Act42SideData_Act42SideTaskData": (
        (
            ("taskId", "string"), ("preposedTaskId", "string"), ("trustorId", "string"), ("trustorName", "string"),
            ("sortId", "int"), ("taskName", "string"), ("taskContent", "string"), ("afterTaskContent", "string"),
            ("beforeTaskItemIcon", "string"), ("afterTaskItemIcon", "string"), ("stageId", "string"),
            ("taskDesc", "string"), ("rewards", "[clz_Torappu_ItemBundle]"),
        ),
    ),
    "dict__string__clz_Torappu_Act42SideData_Act42SideTaskData": (
        (
            ("key", "string"), ("value", "clz_Torappu_Act42SideData_Act42SideTaskData"),
        ),
    ),
    "clz_Torappu_Act42SideData_Act42SideGunData": (
        (
            ("gunId", "string"), ("gunName", "string"), ("trustorName", "string"), ("gunContent", "string"),
            ("gunSmallIcon", "string"), ("gunWhiteIcon", "string"), ("gunColorIcon", "string"),
        ),
    ),
    "dict__string__clz_Torappu_Act42SideData_Act42SideGunData": (
        (
            ("key", "string"), ("value", "clz_Torappu_Act42SideData_Act42SideGunData"),
        ),
    ),
    "clz_Torappu_Act42SideData_Act42SideFileData": (
        (
            ("contentId", "string"), ("sortId", "int"),
        ),
    ),
    "dict__string__clz_Torappu_Act42SideData_Act42SideFileData": (
        (
            ("key", "string"), ("value", "clz_Torappu_Act42SideData_Act42SideFileData"),
        ),
    ),
    "clz_Torappu_Act42SideData_Act42SideDailyRewardData": (
        (
            ("completedCnt", "int"), ("reward", "clz_Torappu_ItemBundle"),
        ),
    ),
    "clz_Torappu_Act42SideData_Act42SideConstData": (
        (
            ("coffeeName", "string"), ("dailyCoffee", "int"), ("coffeeLimit", "int"), ("coffeeContent", "string"),
            ("minGunTaskDisplay", "string"), ("unlockStageId", "string"), ("toastGunTaskCompleted", "string"),
            ("toastGunTaskLocked", "string"), ("toastStageBlock", "string"), ("toastEntryLocked", "string"),
            ("toastFileLocked", "string"), ("toastGunLocked", "string"), ("toastNoCoffee", "string"),
            ("toastOuterUnlock", "string"),
        ),
    ),
    "clz_Torappu_Act42SideData_Act42SideZoneAdditionData": (
        (
            ("zoneId", "string"), ("unlockText", "string"),
        ),
    ),
    "dict__string__clz_Torappu_Act42SideData_Act42SideZoneAdditionData": (
        (
            ("key", "string"), ("value", "clz_Torappu_Act42SideData_Act42SideZoneAdditionData"),
        ),
    ),
    "clz_Torappu_Act42SideData": (
        (
            ("trustorData", "[dict__string__clz_Torappu_Act42SideData_Act42SideTrustorData]"),
            ("taskData", "[dict__string__clz_Torappu_Act42SideData_Act42SideTaskData]"),
            ("gunData", "[dict__string__clz_Torappu_Act42SideData_Act42SideGunData]"),
            ("fileData", "[dict__string__clz_Torappu_Act42SideData_Act42SideFileData]"),
            ("dailyRewardList", "[clz_Torappu_Act42SideData_Act42SideDailyRewardData]"),
            ("constData", "clz_Torappu_Act42SideData_Act42SideConstData"),
            ("zoneAdditionDataMap", "[dict__string__clz_Torappu_Act42SideData_Act42SideZoneAdditionData]"),
        ),
    ),
    "dict__string__clz_Torappu_Act42SideData": (
        (
            ("key", "string"), ("value", "clz_Torappu_Act42SideData"),
        ),
    ),
    "clz_Torappu_Act44SideData_Act44SideZoneAdditionData": (
        (
            ("zoneId", "string"), ("unlockText", "string"),
        ),
    ),
    "dict__string__clz_Torappu_Act44SideData_Act44SideZoneAdditionData": (
        (
            ("key", "string"), ("value", "clz_Torappu_Act44SideData_Act44SideZoneAdditionData"),
        ),
    ),
    "clz_Torappu_Act44SideData_Act44SideCustomerData": (
        (
            ("id", "string"), ("name", "string"), ("imgId", "string"), ("iconId", "string"), ("isSp", "bool"),
            ("description", "string"),
        ),
    ),
    "dict__string__clz_Torappu_Act44SideData_Act44SideCustomerData": (
        (
            ("key", "string"), ("value", "clz_Torappu_Act44SideData_Act44SideCustomerData"),
        ),
    ),
    "clz_Torappu_Act44SideData_Act44SideTagData": (
        (
            ("id", "string"), ("name", "string"), ("isSp", "bool"), ("description", "string"),
        ),
    ),
    "dict__string__clz_Torappu_Act44SideData_Act44SideTagData": (
        (
            ("key", "string"), ("value", "clz_Torappu_Act44SideData_Act44SideTagData"),
        ),
    ),
    "clz_Torappu_Act44SideData_Act44SideChoiceData": (
        (
            ("id", "string"), ("imgId", "string"), ("attentionArrow", "int"), ("trustArrow", "int"),
            ("attentionValue", "int"), ("trustValue", "int"), ("patienceValue", "int"),
        ),
    ),
    "dict__string__clz_Torappu_Act44SideData_Act44SideChoiceData": (
        (
            ("key", "string"), ("value", "clz_Torappu_Act44SideData_Act44SideChoiceData"),
        ),
    ),
    "clz_Torappu_Act44SideData_Act44SideNewsData": (
        (
            ("id", "string"), ("title", "string"), ("desc1", "string"), ("desc2", "string"), ("imgId", "string"),
        ),
    ),
    "dict__string__clz_Torappu_Act44SideData_Act44SideNewsData": (
        (
            ("key", "string"), ("value", "clz_Torappu_Act44SideData_Act44SideNewsData"),
        ),
    ),
    "clz_Torappu_Act44SideData_Act44SideInsightData": (
        (
            ("type", "enum__Torappu_Act44SideData_InsightType"), ("lowerDesc", "string"), ("recommendDesc", "string"),
            ("maxDesc", "string"),
        ),
    ),
    "dict__string__clz_Torappu_Act44SideData_Act44SideInsightData": (
        (
            ("key", "string"), ("value", "clz_Torappu_Act44SideData_Act44SideInsightData"),
        ),
    ),
    "clz_Torappu_Act44SideData_Act44SideMileStoneData": (
        (
            ("mileStoneId", "string"), ("mileStoneLvl", "int"), ("needPointCnt", "int"),
            ("rewardItem", "clz_Torappu_ItemBundle"),
        ),
    ),
    "clz_Torappu_Act44SideData_Act44SideMilestoneSpecialRewardInfo": (
        (
            ("itemName", "string"), ("point", "int"),
        ),
    ),
    "clz_Torappu_Act44SideData_Act44SideConstData": (
        (
            ("informantUnlockStageId", "string"), ("informantItemId", "string"),
            ("informantItemType", "enum__Torappu_ItemType"), ("informantItemCount", "int"),
            ("milestoneItemId", "string"), ("attentionMax", "int"), ("trustMax", "int"), ("attentionMin", "int"),
            ("trustMin", "int"), ("patienceRCRoundNum", "int"), ("beginnerPatienceRCRoundNum", "int"),
            ("specialCustomerListId", "[string]"),
            ("milestoneRewardList", "[clz_Torappu_Act44SideData_Act44SideMilestoneSpecialRewardInfo]"),
            ("forCountBigSuccess", "int"), ("outerOpenUnlock", "string"), ("customerTagFormat", "string"),
        ),
    ),
    "clz_Torappu_Act44SideData": (
        (
            ("zoneAdditionDataMap", "[dict__string__clz_Torappu_Act44SideData_Act44SideZoneAdditionData]"),
            ("customerDataMap", "[dict__string__clz_Torappu_Act44SideData_Act44SideCustomerData]"),
            ("tagDataMap", "[dict__string__clz_Torappu_Act44SideData_Act44SideTagData]"),
            ("choiceDataMap", "[dict__string__clz_Torappu_Act44SideData_Act44SideChoiceData]"),
            ("customerDialogMap", "[dict__string__string]"), ("keeperDialogMap", "[dict__string__string]"),
            ("newsDataMap", "[dict__string__clz_Torappu_Act44SideData_Act44SideNewsData]"),
            ("insightDescMap", "[dict__string__clz_Torappu_Act44SideData_Act44SideInsightData]"),
            ("mileStoneList", "[clz_Torappu_Act44SideData_Act44SideMileStoneData]"),
            ("constData", "clz_Torappu_Act44SideData_Act44SideConstData"),
        ),
    ),
    "dict__string__clz_Torappu_Act44SideData": (
        (
            ("key", "string"), ("value", "clz_Torappu_Act44SideData"),
        ),
    ),
    "clz_Torappu_Act1VHalfIdleGachaPoolData_ConsumeData": (
        (
            ("gachaTimes", "int"), ("consume", "int"),
        ),
    ),
    "clz_Torappu_Act1VHalfIdleGachaPoolData": (
        (
            ("poolId", "string"), ("itemId", "string"), ("poolType", "enum__Torappu_Act1VHalfIdleGachaPoolType"),
            ("sortId", "int"), ("name", "string"), ("charData", "[string]"),
            ("consumeData", "[clz_Torappu_Act1VHalfIdleGachaPoolData_ConsumeData]"),
        ),
    ),
    "dict__string__clz_Torappu_Act1VHalfIdleGachaPoolData": (
        (
            ("key", "string"), ("value", "clz_Torappu_Act1VHalfIdleGachaPoolData"),
        ),
    ),
    "clz_Torappu_Act1VHalfIdleGachaCharData": (
        (
            ("charId", "string"), ("isLinkageChar", "bool"),
        ),
    ),
    "dict__string__clz_Torappu_Act1VHalfIdleGachaCharData": (
        (
            ("key", "string"), ("value", "clz_Torappu_Act1VHalfIdleGachaCharData"),
        ),
    ),
    "dict__string__list_int": (
        (
            ("key", "string"), ("value", "[int]"),
        ),
    ),
    "clz_Torappu_Act1VHalfIdlePlotTypeData": (
        (
            ("plotType", "enum__Torappu_Act1VHalfIdlePlotType"), ("typeName", "string"),
            ("plotSquadLimit", "[dict__string__list_int]"),
        ),
    ),
    "dict__string__clz_Torappu_Act1VHalfIdlePlotTypeData": (
        (
            ("key", "string"), ("value", "clz_Torappu_Act1VHalfIdlePlotTypeData"),
        ),
    ),
    "clz_Torappu_Act1VHalfIdlePlotData_ItemDropData": (
        (
            ("itemId", "string"), ("itemDropDesc", "string"),
        ),
    ),
    "clz_Torappu_Act1VHalfIdlePlotData_PlotCombineData_CombineItemData": (
        (
            ("plotId", "string"), ("plotCount", "int"),
        ),
    ),
    "clz_Torappu_Act1VHalfIdlePlotData_PlotCombineData": (
        (
            ("combineType", "enum__Torappu_Act1VHalfIdlePlotCombineType"),
            ("plots", "[clz_Torappu_Act1VHalfIdlePlotData_PlotCombineData_CombineItemData]"),
        ),
    ),
    "clz_Torappu_Act1VHalfIdlePlotData": (
        (
            ("plotId", "string"), ("plotName", "string"), ("plotType", "enum__Torappu_Act1VHalfIdlePlotType"),
            ("trapId", "string"), ("initUnlock", "bool"), ("rarity", "int"), ("sortId", "int"),
            ("isBasePlot", "bool"), ("iconId", "string"), ("funcDesc", "string"), ("flavorDesc", "string"),
            ("enemyIds", "[string]"), ("enemyDesc", "string"), ("itemIdShown", "string"),
            ("itemDropData", "[clz_Torappu_Act1VHalfIdlePlotData_ItemDropData]"),
            ("prevCombineData", "clz_Torappu_Act1VHalfIdlePlotData_PlotCombineData"), ("derivedPlots", "[string]"),
        ),
    ),
    "dict__string__clz_Torappu_Act1VHalfIdlePlotData": (
        (
            ("key", "string"), ("value", "clz_Torappu_Act1VHalfIdlePlotData"),
        ),
    ),
    "clz_Torappu_Act1VHalfIdleStageProductionData_ItemProductionData": (
        (
            ("itemId", "string"), ("efficiencyMax", "int"), ("isFixed", "bool"), ("maxDropValue", "int"),
        ),
    ),
    "dict__string__clz_Torappu_Act1VHalfIdleStageProductionData_ItemProductionData": (
        (
            ("key", "string"), ("value", "clz_Torappu_Act1VHalfIdleStageProductionData_ItemProductionData"),
        ),
    ),
    "clz_Torappu_Act1VHalfIdleStageProductionData": (
        (
            ("stageId", "string"), ("fixedProduction", "[string]"),
            ("productionData", "[dict__string__clz_Torappu_Act1VHalfIdleStageProductionData_ItemProductionData]"),
        ),
    ),
    "dict__string__clz_Torappu_Act1VHalfIdleStageProductionData": (
        (
            ("key", "string"), ("value", "clz_Torappu_Act1VHalfIdleStageProductionData"),
        ),
    ),
    "clz_Torappu_Act1VHalfIdleCharRankData_CharRankData": (
        (
            ("level", "int"), ("accumulatedExp", "int"), ("exp", "int"),
        ),
    ),
    "clz_Torappu_Act1VHalfIdleCharRankData": (
        (
            ("evolvePhase", "enum__Torappu_EvolvePhase"),
            ("expData", "[clz_Torappu_Act1VHalfIdleCharRankData_CharRankData]"),
        ),
    ),
    "dict__string__clz_Torappu_Act1VHalfIdleCharRankData": (
        (
            ("key", "string"), ("value", "clz_Torappu_Act1VHalfIdleCharRankData"),
        ),
    ),
    "clz_Torappu_Act1VHalfIdleCharEvolveData_EvolveData": (
        (
            ("evolvePhase", "enum__Torappu_EvolvePhase"), ("itemId", "string"), ("itemCount", "int"),
            ("rebateItemId", "string"), ("rebateItemCount", "int"),
        ),
    ),
    "dict__string__clz_Torappu_Act1VHalfIdleCharEvolveData_EvolveData": (
        (
            ("key", "string"), ("value", "clz_Torappu_Act1VHalfIdleCharEvolveData_EvolveData"),
        ),
    ),
    "clz_Torappu_Act1VHalfIdleCharEvolveData_ProfessionCharEvolveData": (
        (
            ("profession", "enum__Torappu_ProfessionCategory"),
            ("evolveData", "[dict__string__clz_Torappu_Act1VHalfIdleCharEvolveData_EvolveData]"),
        ),
    ),
    "dict__string__clz_Torappu_Act1VHalfIdleCharEvolveData_ProfessionCharEvolveData": (
        (
            ("key", "string"), ("value", "clz_Torappu_Act1VHalfIdleCharEvolveData_ProfessionCharEvolveData"),
        ),
    ),
    "clz_Torappu_Act1VHalfIdleCharEvolveData": (
        (
            ("rarity", "enum__Torappu_RarityRank"),
            ("professionEvolveData", "[dict__string__clz_Torappu_Act1VHalfIdleCharEvolveData_ProfessionCharEvolveData]"),
        ),
    ),
    "dict__string__clz_Torappu_Act1VHalfIdleCharEvolveData": (
        (
            ("key", "string"), ("value", "clz_Torappu_Act1VHalfIdleCharEvolveData"),
        ),
    ),
    "clz_Torappu_Act1VHalfIdleCharMaxRankData_MaxRankData": (
        (
            ("evolvePhase", "enum__Torappu_EvolvePhase"), ("maxLevel", "int"), ("maxSkillRank", "int"),
        ),
    ),
    "dict__string__clz_Torappu_Act1VHalfIdleCharMaxRankData_MaxRankData": (
        (
            ("key", "string"), ("value", "clz_Torappu_Act1VHalfIdleCharMaxRankData_MaxRankData"),
        ),
    ),
    "clz_Torappu_Act1VHalfIdleCharMaxRankData": (
        (
            ("rarity", "enum__Torappu_RarityRank"),
            ("maxRankData", "[dict__string__clz_Torappu_Act1VHalfIdleCharMaxRankData_MaxRankData]"),
            ("maxEvolvePhase", "enum__Torappu_EvolvePhase"),
        ),
    ),
    "dict__string__clz_Torappu_Act1VHalfIdleCharMaxRankData": (
        (
            ("key", "string"), ("value", "clz_Torappu_Act1VHalfIdleCharMaxRankData"),
        ),
    ),
    "clz_Torappu_Act1VHalfIdleCharSkillRankData_SkillRankData": (
        (
            ("skillLevel", "int"), ("cost", "int"), ("accumulatedCost", "int"),
        ),
    ),
    "clz_Torappu_Act1VHalfIdleCharSkillRankData": (
        (
            ("rarity", "enum__Torappu_RarityRank"),
            ("skillRankData", "[clz_Torappu_Act1VHalfIdleCharSkillRankData_SkillRankData]"),
        ),
    ),
    "dict__string__clz_Torappu_Act1VHalfIdleCharSkillRankData": (
        (
            ("key", "string"), ("value", "clz_Torappu_Act1VHalfIdleCharSkillRankData"),
        ),
    ),
    "clz_Torappu_Act1VHalfIdleTechTreeData_Effect": (
        (
            ("desc", "string"), ("title", "string"), ("iconId", "string"),
            ("runeDatas", "[clz_Torappu_RuneTable_PackedRuneData]"),
        ),
    ),
    "clz_Torappu_Act1VHalfIdleTechTreeData": (
        (
            ("nodeId", "string"), ("nodeType", "enum__Torappu_Act1VHalfIdleTechTreeNodeType"),
            ("prevNodeId", "[string]"), ("tokenCost", "int"), ("name", "string"), ("iconId", "string"),
            ("showPrevLockTips", "bool"), ("effect", "[clz_Torappu_Act1VHalfIdleTechTreeData_Effect]"),
        ),
    ),
    "dict__string__clz_Torappu_Act1VHalfIdleTechTreeData": (
        (
            ("key", "string"), ("value", "clz_Torappu_Act1VHalfIdleTechTreeData"),
        ),
    ),
    "clz_Torappu_Act1VHalfIdleCharBuffInfo": (
        (
            ("id", "string"), ("level", "int"), ("charCount", "int"), ("desc", "string"),
            ("runeData", "clz_Torappu_RuneTable_PackedRuneData"),
        ),
    ),
    "clz_Torappu_Act1VHalfIdleCharBuffData": (
        (
            ("prof", "enum__Torappu_ProfessionCategory"), ("buffInfos", "[clz_Torappu_Act1VHalfIdleCharBuffInfo]"),
        ),
    ),
    "clz_Torappu_Act1VHalfIdleMilestoneItemData": (
        (
            ("milestoneId", "string"), ("orderId", "int"), ("tokenNum", "int"), ("reward", "clz_Torappu_ItemBundle"),
            ("availTime", "long"),
        ),
    ),
    "clz_Torappu_Act1VHalfIdleGachaPoolTypeData": (
        (
            ("poolType", "enum__Torappu_Act1VHalfIdleGachaPoolType"), ("typeName", "string"), ("desc", "string"),
            ("sortId", "int"),
        ),
    ),
    "clz_Torappu_Act1VHalfIdleEnemyPreloadMeta": (
        (
            ("enemyId", "string"), ("level", "int"),
        ),
    ),
    "clz_Torappu_Act1VHalfIdleConstData_ProfessionDesc": (
        (
            ("profession", "enum__Torappu_ProfessionCategory"), ("desc", "string"),
        ),
    ),
    "clz_Torappu_Act1VHalfIdleConstData": (
        (
            ("incomeProductionItems", "[string]"), ("milestoneId", "string"), ("discount", "[int]"),
            ("skillLevels", "[int]"), ("levelExpItemId", "string"), ("skillExpItemId", "string"),
            ("normalStageIds", "[string]"), ("hardStageIds", "[string]"), ("techCostItemId", "string"),
            ("assistBaseNum", "int"), ("preloadEnemy", "[clz_Torappu_Act1VHalfIdleEnemyPreloadMeta]"),
            ("preloadTrap", "[string]"), ("defaultMaxDiscountSkillLevel", "int"), ("npcMaxDiscountSkillLevel", "int"),
            ("forbiddenAssistCharIds", "[string]"), ("maxEvolvePhase", "int"), ("maxSafeEnemyDuration", "int"),
            ("overloadLoseLifePoint", "int"), ("trapModifyBossTriggerTime", "int"), ("normalEnemyOverloadCnt", "int"),
            ("eliteEnemyOverloadCnt", "int"), ("bossEnemyOverloadCnt", "int"), ("maxEquipNumInBag", "int"),
            ("bossBranchName", "string"), ("bossPreviewBranchName", "string"),
            ("enemyCapacityIdWhiteList", "[string]"), ("unlockStageId", "string"),
            ("professionDesc", "[clz_Torappu_Act1VHalfIdleConstData_ProfessionDesc]"),
            ("productMaxEfficiencyDict", "[dict__string__int]"), ("efficiencyDurationMax", "int"),
            ("produceCd", "int"), ("harvestHintThresholdTime", "int"),
            ("constRuneDatas", "[clz_Torappu_RuneTable_PackedRuneData]"), ("milestoneTrackId", "string"),
            ("maxDeckCardNum", "int"), ("tutorialStageId", "string"), ("predefinedPlotIds", "[string]"),
            ("predefinedCharIds", "[string]"), ("enemyOverloadWarningRatio", "float"),
            ("battleFinishWarningTime", "int"), ("gachaNumMax", "int"), ("battleCustomTileHighlightColor", "string"),
            ("battleCustomTileEmissionColor", "string"), ("battleEquipLevelColors", "[string]"),
            ("battleFailHintStr", "[string]"), ("trapDropWeightStep", "int"), ("unlockSpecialPlot", "[string]"),
            ("bossEnterBgmKey", "string"),
        ),
    ),
    "clz_UnityEngine_Vector2": (
        (
            ("x", "float"), ("y", "float"),
        ),
    ),
    "clz_Torappu_Act1VHalfIdleDiagramData_PointPosData": (
        (
            ("pos", "clz_UnityEngine_Vector2"),
        ),
    ),
    "dict__string__clz_Torappu_Act1VHalfIdleDiagramData_PointPosData": (
        (
            ("key", "string"), ("value", "clz_Torappu_Act1VHalfIdleDiagramData_PointPosData"),
        ),
    ),
    "clz_Torappu_Act1VHalfIdleDiagramData_LinePosData": (
        (
            ("startPos", "clz_UnityEngine_Vector2"), ("endPos", "clz_UnityEngine_Vector2"),
        ),
    ),
    "dict__string__clz_Torappu_Act1VHalfIdleDiagramData_LinePosData": (
        (
            ("key", "string"), ("value", "clz_Torappu_Act1VHalfIdleDiagramData_LinePosData"),
        ),
    ),
    "clz_Torappu_Act1VHalfIdleDiagramData_LineRelationData": (
        (
            ("startPointList", "[string]"), ("endPointList", "[string]"),
        ),
    ),
    "dict__string__clz_Torappu_Act1VHalfIdleDiagramData_LineRelationData": (
        (
            ("key", "string"), ("value", "clz_Torappu_Act1VHalfIdleDiagramData_LineRelationData"),
        ),
    ),
    "clz_Torappu_Act1VHalfIdleDiagramData_NodePointData": (
        (
            ("nodeId", "string"),
        ),
    ),
    "dict__string__clz_Torappu_Act1VHalfIdleDiagramData_NodePointData": (
        (
            ("key", "string"), ("value", "clz_Torappu_Act1VHalfIdleDiagramData_NodePointData"),
        ),
    ),
    "clz_Torappu_Act1VHalfIdleDiagramData": (
        (
            ("width", "float"), ("height", "float"),
            ("pointPosDataMap", "[dict__string__clz_Torappu_Act1VHalfIdleDiagramData_PointPosData]"),
            ("linePosDataMap", "[dict__string__clz_Torappu_Act1VHalfIdleDiagramData_LinePosData]"),
            ("lineRelationDataMap", "[dict__string__clz_Torappu_Act1VHalfIdleDiagramData_LineRelationData]"),
            ("nodePointDataMap", "[dict__string__clz_Torappu_Act1VHalfIdleDiagramData_NodePointData]"),
        ),
    ),
    "clz_Torappu_Act1VHalfIdleEnemyDropBundle": (
        (
            ("exp", "int"), ("mileStoneCnt", "int"), ("battleItemDropPool", "string"),
            ("resourceItemDropPool", "string"),
        ),
    ),
    "dict__string__clz_Torappu_Act1VHalfIdleEnemyDropBundle": (
        (
            ("key", "string"), ("value", "clz_Torappu_Act1VHalfIdleEnemyDropBundle"),
        ),
    ),
    "clz_Torappu_Act1VWeightedBattleItemPool": (
        (
            ("poolKey", "string"), ("type", "enum__Torappu_Act1VHalfIdleBattleItemType"), ("weight", "float"),
        ),
    ),
    "clz_Torappu_Act1VBattleItemDropSlot": (
        (
            ("prob", "float"), ("itemPools", "[clz_Torappu_Act1VWeightedBattleItemPool]"),
        ),
    ),
    "dict__string__list_clz_Torappu_Act1VBattleItemDropSlot": (
        (
            ("key", "string"), ("value", "[clz_Torappu_Act1VBattleItemDropSlot]"),
        ),
    ),
    "clz_Torappu_Act1VWeightedResItemBundle": (
        (
            ("weight", "float"), ("resources", "[dict__string__int]"),
        ),
    ),
    "dict__string__list_clz_Torappu_Act1VWeightedResItemBundle": (
        (
            ("key", "string"), ("value", "[clz_Torappu_Act1VWeightedResItemBundle]"),
        ),
    ),
    "clz_Torappu_Act1VHalfIdleWeightedBattleEquip": (
        (
            ("weight", "float"), ("equipId", "string"), ("level", "int"), ("alias", "string"),
        ),
    ),
    "dict__string__list_clz_Torappu_Act1VHalfIdleWeightedBattleEquip": (
        (
            ("key", "string"), ("value", "[clz_Torappu_Act1VHalfIdleWeightedBattleEquip]"),
        ),
    ),
    "clz_Torappu_Act1VHalfIdleEquipData": (
        (
            ("equipId", "string"), ("alias", "string"), ("iconId", "string"), ("name", "string"), ("level", "int"),
            ("equipType", "enum__Torappu_Act1VHalfIdleEquipType"),
            ("runeData", "clz_Torappu_RuneTable_PackedRuneData"),
        ),
    ),
    "dict__int__list_clz_Torappu_Act1VHalfIdleEquipData": (
        (
            ("key", "int"), ("value", "[clz_Torappu_Act1VHalfIdleEquipData]"),
        ),
    ),
    "dict__string__list_dict__int__list_clz_Torappu_Act1VHalfIdleEquipData": (
        (
            ("key", "string"), ("value", "[dict__int__list_clz_Torappu_Act1VHalfIdleEquipData]"),
        ),
    ),
    "clz_Torappu_Act1VHalfIdleTrapMeta": (
        (
            ("trapType", "enum__Torappu_Act1VHalfIdlePlotType"),
            ("buildType", "enum__Torappu_HalfIdleTrapBuildableType"), ("skillIndex", "int"), ("dropWeight", "float"),
            ("defaultPlotId", "string"),
        ),
    ),
    "dict__string__clz_Torappu_Act1VHalfIdleTrapMeta": (
        (
            ("key", "string"), ("value", "clz_Torappu_Act1VHalfIdleTrapMeta"),
        ),
    ),
    "clz_Torappu_Act1VHalfIdleData": (
        (
            ("gachaPoolData", "[dict__string__clz_Torappu_Act1VHalfIdleGachaPoolData]"),
            ("gachaCharData", "[dict__string__clz_Torappu_Act1VHalfIdleGachaCharData]"),
            ("plotTypeData", "[dict__string__clz_Torappu_Act1VHalfIdlePlotTypeData]"),
            ("plotData", "[dict__string__clz_Torappu_Act1VHalfIdlePlotData]"),
            ("stageProductionData", "[dict__string__clz_Torappu_Act1VHalfIdleStageProductionData]"),
            ("charRankData", "[dict__string__clz_Torappu_Act1VHalfIdleCharRankData]"),
            ("charEvolveData", "[dict__string__clz_Torappu_Act1VHalfIdleCharEvolveData]"),
            ("charMaxRankData", "[dict__string__clz_Torappu_Act1VHalfIdleCharMaxRankData]"),
            ("charSkillRankData", "[dict__string__clz_Torappu_Act1VHalfIdleCharSkillRankData]"),
            ("techTreeData", "[dict__string__clz_Torappu_Act1VHalfIdleTechTreeData]"),
            ("charBuffData", "[clz_Torappu_Act1VHalfIdleCharBuffData]"),
            ("milestoneList", "[clz_Torappu_Act1VHalfIdleMilestoneItemData]"),
            ("poolTypeData", "[clz_Torappu_Act1VHalfIdleGachaPoolTypeData]"), ("stageIds", "[string]"),
            ("zoneId", "string"), ("constData", "clz_Torappu_Act1VHalfIdleConstData"),
            ("diagramList", "[clz_Torappu_Act1VHalfIdleDiagramData]"),
            ("enemyItemDropPoolDict", "[dict__string__clz_Torappu_Act1VHalfIdleEnemyDropBundle]"),
            ("battleItemPoolDict", "[dict__string__list_clz_Torappu_Act1VBattleItemDropSlot]"),
            ("resourceItemPoolDict", "[dict__string__list_clz_Torappu_Act1VWeightedResItemBundle]"),
            ("equipItemPoolDict", "[dict__string__list_clz_Torappu_Act1VHalfIdleWeightedBattleEquip]"),
            ("trapItemPoolDict", "[dict__string__list_string]"),
            ("equipItemData", "[dict__string__list_dict__int__list_clz_Torappu_Act1VHalfIdleEquipData]"),
            ("trapMetaDict", "[dict__string__clz_Torappu_Act1VHalfIdleTrapMeta]"),
            ("plotShowCombineHighlightDict", "[dict__string__list_string]"),
        ),
    ),
    "dict__string__clz_Torappu_Act1VHalfIdleData": (
        (
            ("key", "string"), ("value", "clz_Torappu_Act1VHalfIdleData"),
        ),
    ),
    "clz_Torappu_Act45SideData_Act45SideCharData": (
        (
            ("charId", "string"), ("sortId", "int"), ("charIllustId", "string"), ("charCardId", "string"),
            ("charName", "string"), ("unlockStageId", "string"),
        ),
    ),
    "dict__string__clz_Torappu_Act45SideData_Act45SideCharData": (
        (
            ("key", "string"), ("value", "clz_Torappu_Act45SideData_Act45SideCharData"),
        ),
    ),
    "clz_Torappu_Act45SideData_Act45SideMailData": (
        (
            ("mailId", "string"), ("sortId", "int"), ("charName", "string"), ("picId", "string"),
            ("mailTitle", "string"), ("mailContent", "string"), ("sendTime", "long"),
            ("rewards", "[clz_Torappu_ItemBundle]"),
        ),
    ),
    "dict__string__clz_Torappu_Act45SideData_Act45SideMailData": (
        (
            ("key", "string"), ("value", "clz_Torappu_Act45SideData_Act45SideMailData"),
        ),
    ),
    "clz_Torappu_Act45SideData_Act45SideConstData": (
        (
            ("entryStageId", "string"), ("toastCharUnlock", "string"), ("toastLivePageUnlock", "string"),
            ("toastLivePageLocked", "string"), ("textCharLocked", "string"), ("textMailTime", "string"),
            ("textBtnMailTime", "string"), ("gameTVSizeMusicId", "string"), ("gameFullSizeMusicId", "string"),
            ("entryMusicId", "string"),
        ),
    ),
    "clz_Torappu_Act45SideData_Act45SideZoneAdditionData": (
        (
            ("zoneId", "string"), ("unlockText", "string"),
        ),
    ),
    "dict__string__clz_Torappu_Act45SideData_Act45SideZoneAdditionData": (
        (
            ("key", "string"), ("value", "clz_Torappu_Act45SideData_Act45SideZoneAdditionData"),
        ),
    ),
    "clz_Torappu_Act45SideData": (
        (
            ("charData", "[dict__string__clz_Torappu_Act45SideData_Act45SideCharData]"),
            ("mailData", "[dict__string__clz_Torappu_Act45SideData_Act45SideMailData]"),
            ("constData", "clz_Torappu_Act45SideData_Act45SideConstData"),
            ("zoneAdditionDataMap", "[dict__string__clz_Torappu_Act45SideData_Act45SideZoneAdditionData]"),
        ),
    ),
    "dict__string__clz_Torappu_Act45SideData": (
        (
            ("key", "string"), ("value", "clz_Torappu_Act45SideData"),
        ),
    ),
    "clz_Torappu_ActRecruitOnlyData_RecruitOnlyItemData": (
        (
            ("id", "string"), ("phaseNum", "int"), ("tagId", "int"), ("tagTimes", "int"), ("startTime", "long"),
            ("endTime", "long"), ("startTimeDesc", "string"), ("endTimeDesc", "string"), ("desc1", "string"),
            ("desc2", "string"),
        ),
    ),
    "clz_Torappu_ActRecruitOnlyData": (
        (
            ("recruitData", "clz_Torappu_ActRecruitOnlyData_RecruitOnlyItemData"),
            ("previewData", "clz_Torappu_ActRecruitOnlyData_RecruitOnlyItemData"),
        ),
    ),
    "dict__string__clz_Torappu_ActRecruitOnlyData": (
        (
            ("key", "string"), ("value", "clz_Torappu_ActRecruitOnlyData"),
        ),
    ),
    "clz_Torappu_Act46SideData_Act46SideZoneAdditionData": (
        (
            ("zoneId", "string"), ("unlockText", "string"),
        ),
    ),
    "dict__string__clz_Torappu_Act46SideData_Act46SideZoneAdditionData": (
        (
            ("key", "string"), ("value", "clz_Torappu_Act46SideData_Act46SideZoneAdditionData"),
        ),
    ),
    "clz_Torappu_Act46SideData_Act46SideMonopolyStageData": (
        (
            ("stageId", "string"), ("sortId", "int"), ("startTs", "long"), ("stageName", "string"),
            ("stageDesc", "string"), ("taskRequiredAmount", "int"), ("rewardList", "[clz_Torappu_ItemBundle]"),
            ("buffIdList", "[string]"), ("bgSpriteId", "string"), ("maxTurn", "int"),
            ("nodeIconStyleIndexList", "[int]"), ("validResourceIdList", "[string]"),
        ),
    ),
    "dict__string__clz_Torappu_Act46SideData_Act46SideMonopolyStageData": (
        (
            ("key", "string"), ("value", "clz_Torappu_Act46SideData_Act46SideMonopolyStageData"),
        ),
    ),
    "clz_Torappu_Act46SideData_Act46SideMonopolyBuffData": (
        (
            ("buffId", "string"), ("buffIconId", "string"), ("buffName", "string"), ("buffDesc", "string"),
        ),
    ),
    "dict__string__clz_Torappu_Act46SideData_Act46SideMonopolyBuffData": (
        (
            ("key", "string"), ("value", "clz_Torappu_Act46SideData_Act46SideMonopolyBuffData"),
        ),
    ),
    "clz_Torappu_Act46SideData_Act46SideSettleDialogData": (
        (
            ("characterAvatarId", "string"), ("dialogText", "string"),
        ),
    ),
    "dict__string__list_clz_Torappu_Act46SideData_Act46SideSettleDialogData": (
        (
            ("key", "string"), ("value", "[clz_Torappu_Act46SideData_Act46SideSettleDialogData]"),
        ),
    ),
    "dict__string__list_dict__string__list_clz_Torappu_Act46SideData_Act46SideSettleDialogData": (
        (
            ("key", "string"), ("value", "[dict__string__list_clz_Torappu_Act46SideData_Act46SideSettleDialogData]"),
        ),
    ),
    "clz_Torappu_Act46SideData_Act46SideConstData": (
        (
            ("trainingStageId", "string"), ("excellentRate", "[int]"), ("entryRequirement", "string"),
            ("businessUnlockText", "string"), ("mapNodeStartIcon", "string"), ("comboTaskProgressCount", "int"),
        ),
    ),
    "clz_Torappu_Act46SideData_Act46SideMonopolyResourceItemData": (
        (
            ("resourceId", "string"), ("sortId", "int"),
        ),
    ),
    "dict__string__clz_Torappu_Act46SideData_Act46SideMonopolyResourceItemData": (
        (
            ("key", "string"), ("value", "clz_Torappu_Act46SideData_Act46SideMonopolyResourceItemData"),
        ),
    ),
    "clz_Torappu_Act46SideData": (
        (
            ("zoneAdditionDataMap", "[dict__string__clz_Torappu_Act46SideData_Act46SideZoneAdditionData]"),
            ("monopolyStageDataMap", "[dict__string__clz_Torappu_Act46SideData_Act46SideMonopolyStageData]"),
            ("buffDataMap", "[dict__string__clz_Torappu_Act46SideData_Act46SideMonopolyBuffData]"),
            ("settleDialogDataMap", "[dict__string__list_dict__string__list_clz_Torappu_Act46SideData_Act46SideSettleDialogData]"),
            ("constData", "clz_Torappu_Act46SideData_Act46SideConstData"),
            ("resourceItemDataMap", "[dict__string__clz_Torappu_Act46SideData_Act46SideMonopolyResourceItemData]"),
        ),
    ),
    "dict__string__clz_Torappu_Act46SideData": (
        (
            ("key", "string"), ("value", "clz_Torappu_Act46SideData"),
        ),
    ),
    "clz_Torappu_ActAutoChessData_ActAutoChessModeData": (
        (
            ("modeId", "string"), ("name", "string"), ("code", "string"), ("sortId", "int"),
            ("backgroundId", "string"), ("desc", "string"), ("difficulty", "int"), ("factor", "float"),
            ("difficultyDesc", "string"), ("trophyDesc", "string"), ("eventIds", "[string]"),
            ("unlockText", "string"), ("loadingPicId", "string"), ("modeType", "enum__Torappu_ActAutoChessModeType"),
            ("modeDifficulty", "enum__Torappu_ActAutoChessModeDifficultyType"), ("modeIconId", "string"),
            ("modeColor", "string"), ("specialPhaseTime", "int"), ("activeBondIdList", "[string]"),
            ("inactiveBondIdList", "[string]"), ("inactiveEnemyKey", "[string]"), ("startTime", "long"),
            ("unlockDiffierentModeId", "string"), ("groupList", "[enum__Torappu_ActAutoChessModeGroupType]"),
        ),
    ),
    "dict__string__clz_Torappu_ActAutoChessData_ActAutoChessModeData": (
        (
            ("key", "string"), ("value", "clz_Torappu_ActAutoChessData_ActAutoChessModeData"),
        ),
    ),
    "clz_Torappu_ActAutoChessData_ActAutoChessModeGroupData": (
        (
            ("groupType", "enum__Torappu_ActAutoChessModeGroupType"),
            ("modeType", "enum__Torappu_ActAutoChessMultiModeSubType"), ("willExpand", "bool"),
            ("modeIds", "[string]"),
        ),
    ),
    "dict__string__clz_Torappu_ActAutoChessData_ActAutoChessModeGroupData": (
        (
            ("key", "string"), ("value", "clz_Torappu_ActAutoChessData_ActAutoChessModeGroupData"),
        ),
    ),
    "dict__string__enum__Torappu_RarityRank": (
        (
            ("key", "string"), ("value", "enum__Torappu_RarityRank"),
        ),
    ),
    "clz_Torappu_ActAutoChessData_ActAutoChessShopLevelDisplayData": (
        (
            ("shopLevel", "int"), ("levelTagBgColor", "string"), ("isLevelCharChessEmpty", "bool"),
            ("isLevelTrapChessEmpty", "bool"), ("charChessDiySlotIdList", "[string]"),
        ),
    ),
    "dict__int__clz_Torappu_ActAutoChessData_ActAutoChessShopLevelDisplayData": (
        (
            ("key", "int"), ("value", "clz_Torappu_ActAutoChessData_ActAutoChessShopLevelDisplayData"),
        ),
    ),
    "clz_Torappu_ActAutoChessData_ActAutoChessStageData": (
        (
            ("stageId", "string"), ("mode", "[string]"), ("weight", "int"),
        ),
    ),
    "dict__string__clz_Torappu_ActAutoChessData_ActAutoChessStageData": (
        (
            ("key", "string"), ("value", "clz_Torappu_ActAutoChessData_ActAutoChessStageData"),
        ),
    ),
    "clz_Torappu_ActAutoChessData_ActAutochessSpecialEnemyTypeEntry": (
        (
            ("count", "int"), ("countSingle", "int"), ("weight", "int"), ("showEnemyId", "string"),
        ),
    ),
    "dict__string__clz_Torappu_ActAutoChessData_ActAutochessSpecialEnemyTypeEntry": (
        (
            ("key", "string"), ("value", "clz_Torappu_ActAutoChessData_ActAutochessSpecialEnemyTypeEntry"),
        ),
    ),
    "clz_Torappu_ActivityCommonMilestoneData": (
        (
            ("milestoneId", "string"), ("milestoneLvl", "int"), ("tokenNum", "int"),
            ("rewardItem", "clz_Torappu_ItemBundle"), ("availableTime", "long"),
        ),
    ),
    "clz_Torappu_ActivityPeriodicalRewardConf": (
        (
            ("id", "string"), ("periodicalPointCost", "int"), ("sortIndex", "int"),
            ("rewards", "[clz_Torappu_MissionDisplayRewards]"),
        ),
    ),
    "dict__string__clz_Torappu_ActivityPeriodicalRewardConf": (
        (
            ("key", "string"), ("value", "clz_Torappu_ActivityPeriodicalRewardConf"),
        ),
    ),
    "clz_Torappu_ActAutoChessData_ActAutoChessPlayerTitleData": (
        (
            ("id", "string"), ("type", "string"), ("point", "int"), ("rank", "int"), ("picId", "string"),
            ("txt", "string"),
        ),
    ),
    "dict__string__clz_Torappu_ActAutoChessData_ActAutoChessPlayerTitleData": (
        (
            ("key", "string"), ("value", "clz_Torappu_ActAutoChessData_ActAutoChessPlayerTitleData"),
        ),
    ),
    "clz_Torappu_ActAutoChessData_ActAutoChessShopCharChessInfoData": (
        (
            ("chessLevel", "int"), ("isGolden", "bool"), ("evolvePhase", "enum__Torappu_EvolvePhase"),
            ("charLevel", "int"), ("skillLevel", "int"), ("favorPoint", "int"), ("equipLevel", "int"),
            ("purchasePrice", "int"), ("chessSoldPrice", "int"), ("eliteIconId", "string"),
        ),
    ),
    "dict__int__list_clz_Torappu_ActAutoChessData_ActAutoChessShopCharChessInfoData": (
        (
            ("key", "int"), ("value", "[clz_Torappu_ActAutoChessData_ActAutoChessShopCharChessInfoData]"),
        ),
    ),
    "dict__int__int": (
        (
            ("key", "int"), ("value", "int"),
        ),
    ),
    "clz_Torappu_ActAutoChessData_ActAutoChessConstData": (
        (
            ("shopRefreshPrice", "int"), ("maxDeckChessCnt", "int"), ("maxDeckEquipmentChessCnt", "int"),
            ("maxBattleChessCnt", "int"), ("fallbackBondId", "string"), ("storeCntMax", "int"),
            ("costPlayerHpLimit", "int"), ("borrowCount", "int"), ("milestoneId", "string"),
            ("dailyMissionParam", "int"), ("dailyMissionName", "string"), ("dailyMissionRule", "string"),
            ("milestoneTrackId", "string"), ("escapedBattleTemplateMapSinglePlayer", "string"),
            ("escapedBattleTemplateMapMultiPlayer", "string"), ("webBusType", "string"),
            ("webUpdateLogBusType", "string"), ("itemMaxCount", "int"), ("diyCharLimitForLevels", "[dict__int__int]"),
            ("permShopLogoId", "string"), ("contentUpdateTime", "long"), ("systemCustomChar", "[string]"),
            ("bossIconId", "string"), ("modeWarningDiff", "int"), ("perfectBattleVoiceRound", "int"),
            ("loseHpVoiceRound", "int"), ("bondVoiceLayers", "[int]"), ("shopTagWarmUpId", "string"),
        ),
    ),
    "clz_Torappu_UI_TemplateShop_TemplateShopData_ShopGood": (
        (
            ("goodId", "string"), ("displayName", "string"), ("sortId", "int"),
            ("goodType", "enum__Torappu_UI_TemplateShop_TemplateShopData_GoodType"),
            ("item", "clz_Torappu_ItemBundle"), ("progressGoodId", "string"), ("price", "int"), ("availCount", "int"),
        ),
    ),
    "dict__string__clz_Torappu_UI_TemplateShop_TemplateShopData_ShopGood": (
        (
            ("key", "string"), ("value", "clz_Torappu_UI_TemplateShop_TemplateShopData_ShopGood"),
        ),
    ),
    "clz_Torappu_UI_TemplateShop_TemplateShopData_ProgessGoodItem": (
        (
            ("order", "int"), ("price", "int"), ("displayName", "string"), ("item", "clz_Torappu_ItemBundle"),
        ),
    ),
    "dict__string__list_clz_Torappu_UI_TemplateShop_TemplateShopData_ProgessGoodItem": (
        (
            ("key", "string"), ("value", "[clz_Torappu_UI_TemplateShop_TemplateShopData_ProgessGoodItem]"),
        ),
    ),
    "clz_Torappu_UI_TemplateShop_TemplateShopData_TShopGroup": (
        (
            ("shopGroupId", "string"), ("sortId", "int"), ("preGroup", "string"), ("bkgIconId", "string"),
            ("lockDesc", "string"),
            ("shopGood", "[dict__string__clz_Torappu_UI_TemplateShop_TemplateShopData_ShopGood]"),
            ("progressGoods", "[dict__string__list_clz_Torappu_UI_TemplateShop_TemplateShopData_ProgessGoodItem]"),
        ),
    ),
    "dict__string__clz_Torappu_UI_TemplateShop_TemplateShopData_TShopGroup": (
        (
            ("key", "string"), ("value", "clz_Torappu_UI_TemplateShop_TemplateShopData_TShopGroup"),
        ),
    ),
    "clz_Torappu_UI_TemplateShop_TemplateShopData_GroupShopExtraData": (
        (
            ("inTimeText", "string"), ("allEndText", "string"),
        ),
    ),
    "clz_Torappu_UI_TemplateShop_TemplateShopData_ShopAccumulativePrizeItem": (
        (
            ("prizeId", "string"), ("sortId", "int"), ("picId", "string"), ("itemId", "string"),
            ("itemType", "enum__Torappu_ItemType"), ("count", "int"), ("costTotal", "int"),
            ("acquireTitle", "string"), ("displayName", "string"), ("displayDiscription", "string"),
        ),
    ),
    "dict__string__clz_Torappu_UI_TemplateShop_TemplateShopData_ShopAccumulativePrizeItem": (
        (
            ("key", "string"), ("value", "clz_Torappu_UI_TemplateShop_TemplateShopData_ShopAccumulativePrizeItem"),
        ),
    ),
    "clz_Torappu_UI_TemplateShop_TemplateShopData": (
        (
            ("shopId", "string"), ("shopName", "string"),
            ("type", "enum__Torappu_UI_TemplateShop_TemplateShopData_TShopType"), ("price", "clz_Torappu_ItemBundle"),
            ("shopGroup", "[dict__string__clz_Torappu_UI_TemplateShop_TemplateShopData_TShopGroup]"),
            ("iconColorCodes", "string"), ("buttonColorCodes", "string"), ("startTime", "long"), ("endTime", "long"),
            ("groupExtraData", "clz_Torappu_UI_TemplateShop_TemplateShopData_GroupShopExtraData"),
            ("accumulativePrizeGoods", "[dict__string__clz_Torappu_UI_TemplateShop_TemplateShopData_ShopAccumulativePrizeItem]"),
        ),
    ),
    "clz_Torappu_ActAutoChessData_ActAutoChessBandData": (
        (
            ("bandId", "string"), ("sortId", "int"), ("bandType", "enum__Torappu_AutoChessBandType"),
            ("inactiveModeIdList", "[string]"), ("bandDesc", "string"), ("totalHp", "int"), ("effectId", "string"),
            ("victorCount", "int"), ("masterVictorCount", "int"), ("bandRewardModulus", "float"),
            ("offseasonPriority", "int"), ("relateBondList", "[string]"),
        ),
    ),
    "dict__string__clz_Torappu_ActAutoChessData_ActAutoChessBandData": (
        (
            ("key", "string"), ("value", "clz_Torappu_ActAutoChessData_ActAutoChessBandData"),
        ),
    ),
    "clz_Torappu_ActAutoChessData_ActAutoChessBondInfo": (
        (
            ("bondId", "string"), ("name", "string"), ("desc", "string"), ("iconId", "string"),
            ("activeCount", "int"), ("activeCondition", "enum__Torappu_ActAutoChessBondActiveConditionType"),
            ("activeConditionTemplate", "string"), ("activeParamList", "[string]"), ("effectId", "string"),
            ("activeType", "enum__Torappu_ActAutoChessBondActiveType"), ("identifier", "int"), ("weight", "int"),
            ("isActiveInDeck", "bool"), ("maxInactiveBondCount", "int"), ("noStack", "bool"), ("noSelect", "bool"),
            ("chessIdList", "[string]"),
        ),
    ),
    "dict__string__clz_Torappu_ActAutoChessData_ActAutoChessBondInfo": (
        (
            ("key", "string"), ("value", "clz_Torappu_ActAutoChessData_ActAutoChessBondInfo"),
        ),
    ),
    "clz_Torappu_ActAutoChessData_ActAutoChessGarrisonData": (
        (
            ("garrisonDesc", "string"), ("eventType", "string"), ("eventTypeDesc", "string"),
            ("eventTypeIcon", "string"), ("eventTypeSmallIcon", "string"), ("eventEffect", "string"),
            ("effectType", "string"), ("charLevel", "int"), ("battleRuneKey", "string"),
            ("blackboard", "[clz_Torappu_Blackboard_DataPair]"), ("description", "string"),
        ),
    ),
    "dict__string__clz_Torappu_ActAutoChessData_ActAutoChessGarrisonData": (
        (
            ("key", "string"), ("value", "clz_Torappu_ActAutoChessData_ActAutoChessGarrisonData"),
        ),
    ),
    "clz_Torappu_ActAutoChessData_ActAutoChessEffectDescParamInfo": (
        (
            ("descParamBase", "string"), ("descParamPerStack", "string"), ("descParamMax", "float"),
        ),
    ),
    "clz_Torappu_ActAutoChessData_ActAutoChessEffectDescParamData": (
        (
            ("descParamInfos", "[clz_Torappu_ActAutoChessData_ActAutoChessEffectDescParamInfo]"),
            ("phaseType", "enum__Torappu_ActAutoChessBondPhaseType"), ("bondPhaseCountList", "[int]"),
        ),
    ),
    "dict__string__clz_Torappu_ActAutoChessData_ActAutoChessEffectDescParamData": (
        (
            ("key", "string"), ("value", "clz_Torappu_ActAutoChessData_ActAutoChessEffectDescParamData"),
        ),
    ),
    "clz_Torappu_ActAutoChessData_ActAutoChessEffectInfoData": (
        (
            ("effectId", "string"), ("effectType", "enum__Torappu_AutoChessEffectType"),
            ("effectCounterType", "enum__Torappu_AutoChessEffectCounterType"), ("continuedRound", "int"),
            ("effectName", "string"), ("effectDesc", "string"), ("effectDecoIconId", "string"), ("enemyPrice", "int"),
            ("showTag", "string"), ("displayInHUD", "bool"),
        ),
    ),
    "dict__string__clz_Torappu_ActAutoChessData_ActAutoChessEffectInfoData": (
        (
            ("key", "string"), ("value", "clz_Torappu_ActAutoChessData_ActAutoChessEffectInfoData"),
        ),
    ),
    "clz_Torappu_ActAutoChessData_ActAutoChessSkillInfoData": (
        (
            ("effectId", "string"), ("skillDesc", "string"), ("skillType", "enum__Torappu_AutoChessSkillType"),
            ("skillCost", "int"), ("skillAvailType", "enum__Torappu_AutoChessSkillAvailType"),
            ("skillAvailCount", "int"), ("unlockType", "string"), ("unlockParam", "[string]"),
            ("minorUnlock", "bool"), ("unlockEffectId", "string"), ("targetType", "string"),
            ("targetFilterType", "string"), ("targetTip", "string"), ("isUnusableAtSpecialRecruit", "bool"),
            ("bandId", "string"),
        ),
    ),
    "dict__string__clz_Torappu_ActAutoChessData_ActAutoChessSkillInfoData": (
        (
            ("key", "string"), ("value", "clz_Torappu_ActAutoChessData_ActAutoChessSkillInfoData"),
        ),
    ),
    "clz_Torappu_ActAutoChessData_ActAutoChessBuffInfoData": (
        (
            ("key", "string"), ("blackboard", "[clz_Torappu_Blackboard_DataPair]"),
        ),
    ),
    "dict__string__list_clz_Torappu_ActAutoChessData_ActAutoChessBuffInfoData": (
        (
            ("key", "string"), ("value", "[clz_Torappu_ActAutoChessData_ActAutoChessBuffInfoData]"),
        ),
    ),
    "clz_Torappu_ActAutoChessData_ActAutoChessShopLevelData": (
        (
            ("shopLevel", "int"), ("initialUpgradePrice", "int"), ("charChessCount", "int"), ("itemCount", "int"),
            ("levelTagBgColor", "string"),
        ),
    ),
    "dict__int__clz_Torappu_ActAutoChessData_ActAutoChessShopLevelData": (
        (
            ("key", "int"), ("value", "clz_Torappu_ActAutoChessData_ActAutoChessShopLevelData"),
        ),
    ),
    "dict__string__list_dict__int__clz_Torappu_ActAutoChessData_ActAutoChessShopLevelData": (
        (
            ("key", "string"), ("value", "[dict__int__clz_Torappu_ActAutoChessData_ActAutoChessShopLevelData]"),
        ),
    ),
    "clz_Torappu_ActAutoChessData_ActAutoChessCharChessStatusData": (
        (
            ("evolvePhase", "enum__Torappu_EvolvePhase"), ("charLevel", "int"), ("skillLevel", "int"),
            ("favorPoint", "int"), ("equipLevel", "int"),
        ),
    ),
    "clz_Torappu_ActAutoChessData_ActAutoChessCharChessData": (
        (
            ("chessId", "string"), ("identifier", "int"), ("isGolden", "bool"),
            ("status", "clz_Torappu_ActAutoChessData_ActAutoChessCharChessStatusData"), ("upgradeChessId", "string"),
            ("upgradeNum", "int"), ("equipSlotNum", "int"), ("showTag", "string"), ("bondIds", "[string]"),
            ("garrisonIds", "[string]"), ("desc", "string"),
        ),
    ),
    "dict__string__clz_Torappu_ActAutoChessData_ActAutoChessCharChessData": (
        (
            ("key", "string"), ("value", "clz_Torappu_ActAutoChessData_ActAutoChessCharChessData"),
        ),
    ),
    "clz_Torappu_ActAutoChessData_ActAutoChessCharShopChessData": (
        (
            ("chessId", "string"), ("goldenChessId", "string"), ("chessLevel", "int"), ("shopLevelSortId", "int"),
            ("chessType", "enum__Torappu_AutoChessChessType"), ("charId", "string"), ("tmplId", "string"),
            ("defaultSkillIndex", "int"), ("defaultUniEquipId", "string"), ("backupCharId", "string"),
            ("backupTmplId", "string"), ("backupCharSkillIndex", "int"), ("backupCharUniEquipId", "string"),
            ("backupCharPotRank", "int"), ("isHidden", "bool"),
        ),
    ),
    "dict__string__clz_Torappu_ActAutoChessData_ActAutoChessCharShopChessData": (
        (
            ("key", "string"), ("value", "clz_Torappu_ActAutoChessData_ActAutoChessCharShopChessData"),
        ),
    ),
    "clz_Torappu_ActAutoChessData_AutoChessTrapChessStatusData": (
        (
            ("evolvePhase", "enum__Torappu_EvolvePhase"), ("trapLevel", "int"), ("skillIndex", "int"),
            ("skillLevel", "int"),
        ),
    ),
    "clz_Torappu_ActAutoChessData_ActAutoChessTrapChessData": (
        (
            ("chessId", "string"), ("identifier", "int"), ("charId", "string"), ("isGolden", "bool"),
            ("purchasePrice", "int"), ("status", "clz_Torappu_ActAutoChessData_AutoChessTrapChessStatusData"),
            ("upgradeChessId", "string"), ("upgradeNum", "int"), ("trapDuration", "int"), ("effectId", "string"),
            ("giveBondId", "string"), ("canGiveBond", "bool"), ("canFuse", "bool"), ("fuseWith", "string"),
            ("fuseResult", "string"), ("itemType", "enum__Torappu_AutoChessItemType"),
        ),
    ),
    "dict__string__clz_Torappu_ActAutoChessData_ActAutoChessTrapChessData": (
        (
            ("key", "string"), ("value", "clz_Torappu_ActAutoChessData_ActAutoChessTrapChessData"),
        ),
    ),
    "clz_Torappu_ActAutoChessData_ActAutoChessTrapShopChessData": (
        (
            ("itemId", "string"), ("goldenItemId", "string"), ("hideInShop", "bool"), ("itemLevel", "int"),
            ("iconLevel", "int"), ("shopLevelSortId", "int"), ("itemType", "enum__Torappu_AutoChessItemType"),
            ("trapId", "string"),
        ),
    ),
    "dict__string__clz_Torappu_ActAutoChessData_ActAutoChessTrapShopChessData": (
        (
            ("key", "string"), ("value", "clz_Torappu_ActAutoChessData_ActAutoChessTrapShopChessData"),
        ),
    ),
    "clz_Torappu_ActAutoChessData_ActAutoChessEffectChoiceInfoData": (
        (
            ("choiceEventId", "string"), ("choiceType", "enum__Torappu_AutoChessEffectChoiceType"),
            ("effectType", "enum__Torappu_AutoChessEffectType"),
            ("selectionType", "enum__Torappu_AutoChessSelectionType"), ("name", "string"), ("desc", "string"),
        ),
    ),
    "dict__string__clz_Torappu_ActAutoChessData_ActAutoChessEffectChoiceInfoData": (
        (
            ("key", "string"), ("value", "clz_Torappu_ActAutoChessData_ActAutoChessEffectChoiceInfoData"),
        ),
    ),
    "clz_Torappu_ActAutoChessData_ActAutoChessBattleData": (
        (
            ("bossId", "string"), ("levelId", "string"), ("isSpPrepare", "bool"),
        ),
    ),
    "dict__int__list_clz_Torappu_ActAutoChessData_ActAutoChessBattleData": (
        (
            ("key", "int"), ("value", "[clz_Torappu_ActAutoChessData_ActAutoChessBattleData]"),
        ),
    ),
    "dict__string__list_dict__int__list_clz_Torappu_ActAutoChessData_ActAutoChessBattleData": (
        (
            ("key", "string"), ("value", "[dict__int__list_clz_Torappu_ActAutoChessData_ActAutoChessBattleData]"),
        ),
    ),
    "clz_Torappu_ActAutoChessData_ActAutochessBossEntry": (
        (
            ("bossId", "string"), ("sortId", "int"), ("weight", "int"), ("bloodDataDict", "[dict__string__int]"),
            ("isHidingBoss", "bool"),
        ),
    ),
    "dict__string__clz_Torappu_ActAutoChessData_ActAutochessBossEntry": (
        (
            ("key", "string"), ("value", "clz_Torappu_ActAutoChessData_ActAutochessBossEntry"),
        ),
    ),
    "clz_Torappu_ActAutoChessData_ActAutochessSpecialEnemyEntry": (
        (
            ("type", "string"), ("specialEnemyKey", "string"), ("randomWeight", "int"), ("isInFirstHalf", "bool"),
            ("attachedNormalEnemyKeys", "[string]"), ("attachedEliteEnemyKeys", "[string]"),
        ),
    ),
    "dict__string__clz_Torappu_ActAutoChessData_ActAutochessSpecialEnemyEntry": (
        (
            ("key", "string"), ("value", "clz_Torappu_ActAutoChessData_ActAutochessSpecialEnemyEntry"),
        ),
    ),
    "clz_Torappu_ActAutoChessData_ActAutoChessTrainingNpcData": (
        (
            ("npcId", "string"), ("charId", "string"), ("nameCardSkinId", "string"), ("medalCount", "int"),
            ("bandId", "string"),
        ),
    ),
    "clz_Torappu_AutoChessData_AutoChessBandData": (
        (
            ("bandId", "string"), ("bandName", "string"), ("bandIconId", "string"), ("conditionType", "string"),
            ("unlockDesc", "string"),
        ),
    ),
    "dict__string__clz_Torappu_AutoChessData_AutoChessBandData": (
        (
            ("key", "string"), ("value", "clz_Torappu_AutoChessData_AutoChessBandData"),
        ),
    ),
    "clz_Torappu_AutoChessData_AutoChessBondInfoData": (
        (
            ("bondId", "string"), ("bondType", "enum__Torappu_AutoChessBondType"), ("powerIdList", "[string]"),
            ("name", "string"), ("icon", "string"), ("isPower", "bool"), ("bondOrder", "int"),
            ("isHiddenCharList", "bool"),
        ),
    ),
    "dict__string__clz_Torappu_AutoChessData_AutoChessBondInfoData": (
        (
            ("key", "string"), ("value", "clz_Torappu_AutoChessData_AutoChessBondInfoData"),
        ),
    ),
    "clz_Torappu_AutoChessData_AutoChessBossInfoData": (
        (
            ("bossId", "string"), ("enemyId", "string"), ("handbookEnemyId", "string"),
        ),
    ),
    "dict__string__clz_Torappu_AutoChessData_AutoChessBossInfoData": (
        (
            ("key", "string"), ("value", "clz_Torappu_AutoChessData_AutoChessBossInfoData"),
        ),
    ),
    "clz_Torappu_AutoChessData_AutoChessRandomEnemyAttributeData": (
        (
            ("enemyKey", "string"), ("level", "int"), ("extraEnemyIdentifier", "int"),
            ("extraEnemyKeyList", "[string]"), ("isFlyEnemy", "bool"), ("enemyBattleEffectivenessFactor", "float"),
        ),
    ),
    "dict__string__clz_Torappu_AutoChessData_AutoChessRandomEnemyAttributeData": (
        (
            ("key", "string"), ("value", "clz_Torappu_AutoChessData_AutoChessRandomEnemyAttributeData"),
        ),
    ),
    "clz_Torappu_ActAutoChessTrainingData_AutoChessTrainingData": (
        (
            ("bandDataDict", "[dict__string__clz_Torappu_AutoChessData_AutoChessBandData]"),
            ("bondDataDict", "[dict__string__clz_Torappu_AutoChessData_AutoChessBondInfoData]"),
            ("bossInfoDict", "[dict__string__clz_Torappu_AutoChessData_AutoChessBossInfoData]"),
            ("randomEnemyAttributeDict", "[dict__string__clz_Torappu_AutoChessData_AutoChessRandomEnemyAttributeData]"),
        ),
    ),
    "clz_Torappu_ActAutoChessTrainingData_TrainingConstData": (
        (
            ("trstageBandId", "string"), ("trstageBossId", "string"), ("trStageId", "string"),
            ("trainingModeId", "string"), ("trSpecialEnemyTypes", "[string]"), ("trBondIds", "[string]"),
            ("trBannedBondIds", "[string]"), ("trStageBossHP", "int"), ("trInGameDiyChessId", "string"),
            ("trInGameBanDiyChessId", "string"),
        ),
    ),
    "clz_Torappu_ActAutoChessTrainingData_TrainingShopSlotData": (
        (
            ("slot", "int"), ("chessIds", "[string]"),
        ),
    ),
    "dict__int__list_clz_Torappu_ActAutoChessTrainingData_TrainingShopSlotData": (
        (
            ("key", "int"), ("value", "[clz_Torappu_ActAutoChessTrainingData_TrainingShopSlotData]"),
        ),
    ),
    "clz_Torappu_ActAutoChessTrainingData_TrainingRoundInfoData": (
        (
            ("round", "int"), ("isBossTurn", "bool"), ("baseGoldCnt", "int"),
        ),
    ),
    "dict__int__clz_Torappu_ActAutoChessTrainingData_TrainingRoundInfoData": (
        (
            ("key", "int"), ("value", "clz_Torappu_ActAutoChessTrainingData_TrainingRoundInfoData"),
        ),
    ),
    "clz_Torappu_ActAutoChessTrainingData_TrainingSpecialChoiceData": (
        (
            ("choiceEventId", "string"), ("round", "int"), ("slot", "int"), ("equipId", "string"),
            ("trainingNpcId", "string"),
        ),
    ),
    "dict__string__list_clz_Torappu_ActAutoChessTrainingData_TrainingSpecialChoiceData": (
        (
            ("key", "string"), ("value", "[clz_Torappu_ActAutoChessTrainingData_TrainingSpecialChoiceData]"),
        ),
    ),
    "clz_Torappu_ActAutoChessTrainingData_TrainingNpcDeployData": (
        (
            ("round", "int"), ("trainingNpcId", "string"), ("chessId", "string"),
            ("position", "clz_UnityEngine_Vector2"), ("direction", "int"), ("equipChessIds", "[string]"),
            ("garrisonLayer", "int"),
        ),
    ),
    "dict__int__list_clz_Torappu_ActAutoChessTrainingData_TrainingNpcDeployData": (
        (
            ("key", "int"), ("value", "[clz_Torappu_ActAutoChessTrainingData_TrainingNpcDeployData]"),
        ),
    ),
    "clz_Torappu_ActAutoChessTrainingData_TrainingDiyChessData": (
        (
            ("chessId", "string"), ("charId", "string"), ("tmplId", "string"), ("skinId", "string"),
            ("skillIndex", "int"), ("uniEquipId", "string"), ("potentialRank", "int"),
        ),
    ),
    "dict__string__clz_Torappu_ActAutoChessTrainingData_TrainingDiyChessData": (
        (
            ("key", "string"), ("value", "clz_Torappu_ActAutoChessTrainingData_TrainingDiyChessData"),
        ),
    ),
    "clz_Torappu_ActAutoChessTrainingData": (
        (
            ("overrideAutoChessData", "clz_Torappu_ActAutoChessTrainingData_AutoChessTrainingData"),
            ("bandDataListDict", "[dict__string__clz_Torappu_ActAutoChessData_ActAutoChessBandData]"),
            ("bondInfoDict", "[dict__string__clz_Torappu_ActAutoChessData_ActAutoChessBondInfo]"),
            ("garrisonDataDict", "[dict__string__clz_Torappu_ActAutoChessData_ActAutoChessGarrisonData]"),
            ("effectInfoDataDict", "[dict__string__clz_Torappu_ActAutoChessData_ActAutoChessEffectInfoData]"),
            ("effectDescParamDataDict", "[dict__string__clz_Torappu_ActAutoChessData_ActAutoChessEffectDescParamData]"),
            ("skillInfoDataDict", "[dict__string__clz_Torappu_ActAutoChessData_ActAutoChessSkillInfoData]"),
            ("effectBuffInfoDataDict", "[dict__string__list_clz_Torappu_ActAutoChessData_ActAutoChessBuffInfoData]"),
            ("shopLevelDataDict", "[dict__string__list_dict__int__clz_Torappu_ActAutoChessData_ActAutoChessShopLevelData]"),
            ("charChessDataDict", "[dict__string__clz_Torappu_ActAutoChessData_ActAutoChessCharChessData]"),
            ("charShopChessDatas", "[dict__string__clz_Torappu_ActAutoChessData_ActAutoChessCharShopChessData]"),
            ("trapChessDataDict", "[dict__string__clz_Torappu_ActAutoChessData_ActAutoChessTrapChessData]"),
            ("trapShopChessDatas", "[dict__string__clz_Torappu_ActAutoChessData_ActAutoChessTrapShopChessData]"),
            ("chessNormalIdLookupDict", "[dict__string__string]"),
            ("effectChoiceInfoDict", "[dict__string__clz_Torappu_ActAutoChessData_ActAutoChessEffectChoiceInfoData]"),
            ("battleDataDict", "[dict__string__list_dict__int__list_clz_Torappu_ActAutoChessData_ActAutoChessBattleData]"),
            ("bossInfoDict", "[dict__string__clz_Torappu_ActAutoChessData_ActAutochessBossEntry]"),
            ("specialEnemyInfoDict", "[dict__string__clz_Torappu_ActAutoChessData_ActAutochessSpecialEnemyEntry]"),
            ("trainingNpcList", "[clz_Torappu_ActAutoChessData_ActAutoChessTrainingNpcData]"),
            ("constData", "clz_Torappu_ActAutoChessData_ActAutoChessConstData"),
            ("trainingConstData", "clz_Torappu_ActAutoChessTrainingData_TrainingConstData"),
            ("trainingShopDict", "[dict__int__list_clz_Torappu_ActAutoChessTrainingData_TrainingShopSlotData]"),
            ("trainingRoundInfoDict", "[dict__int__clz_Torappu_ActAutoChessTrainingData_TrainingRoundInfoData]"),
            ("trainingSpecialChoiceDict", "[dict__string__list_clz_Torappu_ActAutoChessTrainingData_TrainingSpecialChoiceData]"),
            ("trainingNpcDeployDict", "[dict__int__list_clz_Torappu_ActAutoChessTrainingData_TrainingNpcDeployData]"),
            ("trainingDiyChessDict", "[dict__string__clz_Torappu_ActAutoChessTrainingData_TrainingDiyChessData]"),
            ("specialEnemyRandomTypeDict", "[dict__string__clz_Torappu_ActAutoChessData_ActAutochessSpecialEnemyTypeEntry]"),
        ),
    ),
    "clz_Torappu_ActAutoChessData": (
        (
            ("modeDataDict", "[dict__string__clz_Torappu_ActAutoChessData_ActAutoChessModeData]"),
            ("modeGroupDataDict", "[dict__string__clz_Torappu_ActAutoChessData_ActAutoChessModeGroupData]"),
            ("chessNormalIdLookupDict", "[dict__string__string]"),
            ("diyChessDict", "[dict__string__enum__Torappu_RarityRank]"),
            ("diyChessInfoDict", "[dict__string__list_string]"),
            ("shopLevelDisplayDataDict", "[dict__int__clz_Torappu_ActAutoChessData_ActAutoChessShopLevelDisplayData]"),
            ("stageDatasDict", "[dict__string__clz_Torappu_ActAutoChessData_ActAutoChessStageData]"),
            ("enemyInfoDict", "[dict__string__list_string]"),
            ("specialEnemyRandomTypeDict", "[dict__string__clz_Torappu_ActAutoChessData_ActAutochessSpecialEnemyTypeEntry]"),
            ("enemyRewardTypeDict", "[dict__string__string]"),
            ("enemyRewardTextFormatDict", "[dict__string__string]"),
            ("milestoneList", "[clz_Torappu_ActivityCommonMilestoneData]"),
            ("periodicalRewards", "[dict__string__clz_Torappu_ActivityPeriodicalRewardConf]"),
            ("modeFactorInfo", "[dict__string__float]"), ("difficultyFactorInfo", "[dict__string__float]"),
            ("playerTitleDataDict", "[dict__string__clz_Torappu_ActAutoChessData_ActAutoChessPlayerTitleData]"),
            ("shopCharChessInfoData", "[dict__int__list_clz_Torappu_ActAutoChessData_ActAutoChessShopCharChessInfoData]"),
            ("constData", "clz_Torappu_ActAutoChessData_ActAutoChessConstData"),
            ("seasonShop", "clz_Torappu_UI_TemplateShop_TemplateShopData"),
            ("bandDataListDict", "[dict__string__clz_Torappu_ActAutoChessData_ActAutoChessBandData]"),
            ("bondInfoDict", "[dict__string__clz_Torappu_ActAutoChessData_ActAutoChessBondInfo]"),
            ("garrisonDataDict", "[dict__string__clz_Torappu_ActAutoChessData_ActAutoChessGarrisonData]"),
            ("effectDescParamDataDict", "[dict__string__clz_Torappu_ActAutoChessData_ActAutoChessEffectDescParamData]"),
            ("effectInfoDataDict", "[dict__string__clz_Torappu_ActAutoChessData_ActAutoChessEffectInfoData]"),
            ("skillInfoDataDict", "[dict__string__clz_Torappu_ActAutoChessData_ActAutoChessSkillInfoData]"),
            ("effectBuffInfoDataDict", "[dict__string__list_clz_Torappu_ActAutoChessData_ActAutoChessBuffInfoData]"),
            ("shopLevelDataDict", "[dict__string__list_dict__int__clz_Torappu_ActAutoChessData_ActAutoChessShopLevelData]"),
            ("charChessDataDict", "[dict__string__clz_Torappu_ActAutoChessData_ActAutoChessCharChessData]"),
            ("charShopChessDatas", "[dict__string__clz_Torappu_ActAutoChessData_ActAutoChessCharShopChessData]"),
            ("trapChessDataDict", "[dict__string__clz_Torappu_ActAutoChessData_ActAutoChessTrapChessData]"),
            ("trapShopChessDatas", "[dict__string__clz_Torappu_ActAutoChessData_ActAutoChessTrapShopChessData]"),
            ("effectChoiceInfoDict", "[dict__string__clz_Torappu_ActAutoChessData_ActAutoChessEffectChoiceInfoData]"),
            ("battleDataDict", "[dict__string__list_dict__int__list_clz_Torappu_ActAutoChessData_ActAutoChessBattleData]"),
            ("bossInfoDict", "[dict__string__clz_Torappu_ActAutoChessData_ActAutochessBossEntry]"),
            ("specialEnemyInfoDict", "[dict__string__clz_Torappu_ActAutoChessData_ActAutochessSpecialEnemyEntry]"),
            ("trainingNpcList", "[clz_Torappu_ActAutoChessData_ActAutoChessTrainingNpcData]"),
            ("trainingData", "clz_Torappu_ActAutoChessTrainingData"),
        ),
    ),
    "dict__string__clz_Torappu_ActAutoChessData": (
        (
            ("key", "string"), ("value", "clz_Torappu_ActAutoChessData"),
        ),
    ),
    "dict__string__list_dict__string__clz_Torappu_ActAutoChessData": (
        (
            ("key", "string"), ("value", "[dict__string__clz_Torappu_ActAutoChessData]"),
        ),
    ),
    "clz_Torappu_ActFootballData_ActFootballZoneAdditionData": (
        (
            ("zoneId", "string"), ("unlockText", "string"),
        ),
    ),
    "dict__string__clz_Torappu_ActFootballData_ActFootballZoneAdditionData": (
        (
            ("key", "string"), ("value", "clz_Torappu_ActFootballData_ActFootballZoneAdditionData"),
        ),
    ),
    "clz_Torappu_ActFootballData_ActFootballStageAdditionData": (
        (
            ("stageId", "string"), ("selfTeamIcon", "string"), ("selfTeamName", "string"),
            ("enemyTeamIcon", "string"), ("enemyTeamName", "string"), ("unlockBuffId", "string"),
            ("unlockBuffIcon", "string"), ("unlockBuffName", "string"), ("unlockBuffDesc", "string"),
            ("firstCompletePoint", "int"), ("completePoint", "int"),
        ),
    ),
    "dict__string__clz_Torappu_ActFootballData_ActFootballStageAdditionData": (
        (
            ("key", "string"), ("value", "clz_Torappu_ActFootballData_ActFootballStageAdditionData"),
        ),
    ),
    "clz_Torappu_ActFootballData_ActFootballMilestoneItemData": (
        (
            ("milestoneId", "string"), ("orderId", "int"), ("tokenNum", "int"), ("reward", "clz_Torappu_ItemBundle"),
            ("availTime", "long"),
        ),
    ),
    "clz_Torappu_ActFootballData_ActFootballNPCCharData": (
        (
            ("instId", "int"), ("charId", "string"), ("level", "int"), ("evolvePhase", "enum__Torappu_EvolvePhase"),
            ("mainSkillLevel", "int"), ("specializeLevel", "int"), ("potentialRank", "int"), ("favorPoint", "int"),
            ("skinId", "string"), ("getTime", "long"),
        ),
    ),
    "dict__int__clz_Torappu_ActFootballData_ActFootballNPCCharData": (
        (
            ("key", "int"), ("value", "clz_Torappu_ActFootballData_ActFootballNPCCharData"),
        ),
    ),
    "clz_Torappu_ActFootballData_ActFootballConstData": (
        (
            ("milestonePointId", "string"), ("milestoneTrackId", "string"),
        ),
    ),
    "clz_Torappu_ActFootballData": (
        (
            ("zoneAdditionDataMap", "[dict__string__clz_Torappu_ActFootballData_ActFootballZoneAdditionData]"),
            ("stageAdditionDataMap", "[dict__string__clz_Torappu_ActFootballData_ActFootballStageAdditionData]"),
            ("milestoneList", "[clz_Torappu_ActFootballData_ActFootballMilestoneItemData]"),
            ("npcCharDataDict", "[dict__int__clz_Torappu_ActFootballData_ActFootballNPCCharData]"),
            ("constData", "clz_Torappu_ActFootballData_ActFootballConstData"),
        ),
    ),
    "dict__string__clz_Torappu_ActFootballData": (
        (
            ("key", "string"), ("value", "clz_Torappu_ActFootballData"),
        ),
    ),
    "clz_Torappu_ArkdexModeData": (
        (
            ("modeId", "string"), ("modeNumId", "int"), ("isMultiplayer", "bool"), ("numMax", "int"),
            ("battleNpcCount", "int"), ("isMatching", "bool"), ("maxRoundNumber", "int"), ("stageTimeMax", "int"),
            ("characterLimit", "int"), ("modeType", "enum__Torappu_ArkdexModeType"), ("stageIds", "[string]"),
            ("modeName", "string"), ("modeHint", "string"), ("matchingIconId", "string"),
        ),
    ),
    "dict__string__clz_Torappu_ArkdexModeData": (
        (
            ("key", "string"), ("value", "clz_Torappu_ArkdexModeData"),
        ),
    ),
    "clz_Torappu_ArkdexCreatureData": (
        (
            ("creatureNumId", "int"), ("enemyId", "string"), ("deployedEnemyId", "string"), ("trapId", "string"),
            ("uiDisplayScale", "float"), ("followScale", "float"), ("animSpeedFollow", "float"), ("rarity", "int"),
            ("specialRarity", "bool"), ("sortId", "int"), ("orderId", "string"), ("name", "string"),
            ("creatureIcon", "string"), ("worldEntityId", "string"), ("alterNumId", "int"),
            ("upWeightTagIsShow", "bool"), ("advantageType", "string"), ("description", "string"),
            ("abilities", "[string]"), ("obtainApproach", "string"), ("hp", "float"), ("atk", "float"),
            ("def", "float"), ("mag", "float"), ("moveSpeed", "float"), ("atkSpeed", "float"), ("hpPct", "int"),
            ("atkPct", "int"), ("defPct", "int"), ("magPct", "int"), ("moveSpeedPct", "int"), ("atkSpeedPct", "int"),
        ),
    ),
    "dict__int__clz_Torappu_ArkdexCreatureData": (
        (
            ("key", "int"), ("value", "clz_Torappu_ArkdexCreatureData"),
        ),
    ),
    "clz_Torappu_ArkdexAdvantageTypeData": (
        (
            ("advantageType", "string"), ("sortId", "int"), ("name", "string"), ("typeIcon", "string"),
            ("entryEffectKey", "string"), ("damageScaleMap", "[dict__string__float]"),
        ),
    ),
    "dict__string__clz_Torappu_ArkdexAdvantageTypeData": (
        (
            ("key", "string"), ("value", "clz_Torappu_ArkdexAdvantageTypeData"),
        ),
    ),
    "clz_Torappu_ArkdexNpcInfoData": (
        (
            ("npcId", "int"), ("strategyGroupId", "string"), ("name", "string"), ("avatarId", "string"),
            ("npcProb", "int"), ("avatarType", "enum__Torappu_PlayerAvatarGroupType"), ("nameCardSkinId", "string"),
            ("nameCardSkinTmplId", "int"),
        ),
    ),
    "dict__int__clz_Torappu_ArkdexNpcInfoData": (
        (
            ("key", "int"), ("value", "clz_Torappu_ArkdexNpcInfoData"),
        ),
    ),
    "clz_Torappu_ArkdexNpcDuelCreatureData": (
        (
            ("creatureNumId", "int"), ("traitMask", "int"),
        ),
    ),
    "clz_Torappu_ArkdexNpcDuelStrategyData": (
        (
            ("strategyGroupId", "string"), ("strategyId", "string"),
            ("tileStrategy", "enum__Torappu_ArkDexNpcTileStrategy"),
            ("cardStrategy", "enum__Torappu_ArkDexNpcCardStrategy"),
            ("creatureData", "[clz_Torappu_ArkdexNpcDuelCreatureData]"), ("weight", "int"),
        ),
    ),
    "dict__string__clz_Torappu_ArkdexNpcDuelStrategyData": (
        (
            ("key", "string"), ("value", "clz_Torappu_ArkdexNpcDuelStrategyData"),
        ),
    ),
    "dict__string__list_dict__string__clz_Torappu_ArkdexNpcDuelStrategyData": (
        (
            ("key", "string"), ("value", "[dict__string__clz_Torappu_ArkdexNpcDuelStrategyData]"),
        ),
    ),
    "clz_Torappu_ArkdexItemEffectData": (
        (
            ("itemNumId", "int"), ("buff", "string"), ("activeDesc", "string"),
            ("blackboard", "[clz_Torappu_Blackboard_DataPair]"),
        ),
    ),
    "dict__int__clz_Torappu_ArkdexItemEffectData": (
        (
            ("key", "int"), ("value", "clz_Torappu_ArkdexItemEffectData"),
        ),
    ),
    "clz_Torappu_ArkdexTraitData": (
        (
            ("sortId", "int"), ("traitMask", "int"), ("traitId", "string"), ("name", "string"), ("icon", "string"),
            ("description", "string"), ("color", "string"), ("buff", "[clz_Torappu_Blackboard_DataPair]"),
        ),
    ),
    "dict__int__clz_Torappu_ArkdexTraitData": (
        (
            ("key", "int"), ("value", "clz_Torappu_ArkdexTraitData"),
        ),
    ),
    "dict__int__string": (
        (
            ("key", "int"), ("value", "string"),
        ),
    ),
    "clz_Torappu_ArkdexNpcBattleParamData": (
        (
            ("npcBattleId", "int"), ("modeId", "string"),
        ),
    ),
    "dict__int__clz_Torappu_ArkdexNpcBattleParamData": (
        (
            ("key", "int"), ("value", "clz_Torappu_ArkdexNpcBattleParamData"),
        ),
    ),
    "clz_Torappu_ArkdexNpcPixelData": (
        (
            ("npcPixelId", "string"), ("npcPixelIcon", "string"), ("npcPixelName", "string"),
            ("npcLockedToast", "string"),
        ),
    ),
    "dict__string__clz_Torappu_ArkdexNpcPixelData": (
        (
            ("key", "string"), ("value", "clz_Torappu_ArkdexNpcPixelData"),
        ),
    ),
    "clz_Torappu_ArkdexCaptureAreaData": (
        (
            ("areaId", "int"),
        ),
    ),
    "dict__int__clz_Torappu_ArkdexCaptureAreaData": (
        (
            ("key", "int"), ("value", "clz_Torappu_ArkdexCaptureAreaData"),
        ),
    ),
    "clz_Torappu_PingCond": (
        (
            ("cond", "int"), ("txt", "string"),
        ),
    ),
    "clz_UnityEngine_Vector3": (
        (
            ("x", "float"), ("y", "float"), ("z", "float"),
        ),
    ),
    "clz_Torappu_ArkventRangeData": (
        (
            ("type", "enum__Torappu_ArkventRangeType"), ("position", "clz_UnityEngine_Vector3"),
            ("bounds", "clz_UnityEngine_Vector3"),
        ),
    ),
    "clz_Torappu_ArkdexConstData": (
        (
            ("arkdexCreatureBagMaxNum", "int"), ("arkdexCreatureBagAlertNum", "int"), ("operatorTeamSize", "int"),
            ("totalSquadCnt", "int"), ("teamSlots", "int"), ("teamSize", "int"), ("maxTeamRarityCount", "int"),
            ("soloCharacterLimit", "int"), ("brawlCharacterLimit", "int"), ("buildEntryMaxTime", "float"),
            ("battleEntryMaxTime", "float"), ("settleMaxTime", "float"), ("pingConds", "[clz_Torappu_PingCond]"),
            ("maxLoadingTime", "int"), ("deployPhaseTime", "int"), ("deployPhaseHintTime", "int"),
            ("battlePhaseTimeMax", "int"), ("modeOperationRankTime", "int"), ("petFollowPanelScale", "float"),
            ("tradeRequestTime", "int"), ("creaturedDisappearAlert", "float"),
            ("creatureInteractRange", "clz_Torappu_ArkventRangeData"), ("creatureInteractStyleId", "string"),
            ("creatureDisplayNameId", "string"), ("creatureHeadUpStyleId", "string"),
        ),
    ),
    "clz_Torappu_ArkdexModuleData": (
        (
            ("modeData", "[dict__string__clz_Torappu_ArkdexModeData]"),
            ("creatureData", "[dict__int__clz_Torappu_ArkdexCreatureData]"),
            ("advantageTypeData", "[dict__string__clz_Torappu_ArkdexAdvantageTypeData]"),
            ("advantageCounterMap", "[dict__string__list_string]"),
            ("npcInfoData", "[dict__int__clz_Torappu_ArkdexNpcInfoData]"),
            ("npcDuelStrategyData", "[dict__string__list_dict__string__clz_Torappu_ArkdexNpcDuelStrategyData]"),
            ("itemEffectData", "[dict__int__clz_Torappu_ArkdexItemEffectData]"),
            ("traitData", "[dict__int__clz_Torappu_ArkdexTraitData]"), ("sceneTypeMap", "[dict__int__string]"),
            ("npcBattleParamData", "[dict__int__clz_Torappu_ArkdexNpcBattleParamData]"),
            ("npcPixelData", "[dict__string__clz_Torappu_ArkdexNpcPixelData]"),
            ("captureAreaData", "[dict__int__clz_Torappu_ArkdexCaptureAreaData]"),
            ("dexConstData", "clz_Torappu_ArkdexConstData"),
        ),
    ),
    "clz_Torappu_ArkpixelConstData": (
        (
            ("arkpixelBagNum", "int"), ("arkpixelOtherPlayerBagNum", "int"), ("maxReleaseTimesPerStage", "int"),
            ("pixelParamId", "string"), ("hiddenCreatorName", "string"), ("scenePixelDisplayRadius", "float"),
            ("pixelShowLimitConfigList", "[int]"), ("showCollectIconCount", "int"), ("maxCollectedCount", "int"),
            ("maxCollectedDisplayText", "string"),
        ),
    ),
    "clz_Torappu_ArkpixelReleaseStageData": (
        (
            ("arkpixelStage", "string"), ("startTime", "long"), ("arkpixelReleaseTimes", "int"),
        ),
    ),
    "dict__string__clz_Torappu_ArkpixelReleaseStageData": (
        (
            ("key", "string"), ("value", "clz_Torappu_ArkpixelReleaseStageData"),
        ),
    ),
    "clz_Torappu_ArkpixelModuleData": (
        (
            ("pixelConstData", "clz_Torappu_ArkpixelConstData"),
            ("releaseStageData", "[dict__string__clz_Torappu_ArkpixelReleaseStageData]"),
        ),
    ),
    "clz_Torappu_ActArkHubModuleData": (
        (
            ("arkdexModule", "clz_Torappu_ArkdexModuleData"), ("arkpixelModule", "clz_Torappu_ArkpixelModuleData"),
            ("moduleTypes", "[enum__Torappu_ActArkHubModuleType]"),
        ),
    ),
    "clz_Torappu_ActArkHubInteractiveUnitData": (
        (
            ("editorActorId", "int"), ("actorInteractPointCount", "int"), ("displayNameId", "string"),
            ("unitId", "string"), ("assetId", "string"), ("actorType", "enum__Torappu_ActArkHubActorType"),
            ("actorParam", "string"), ("avgId", "string"), ("interactionRequirements", "[string]"),
            ("position", "clz_UnityEngine_Vector3"), ("yaw", "float"), ("blockRange", "clz_Torappu_ArkventRangeData"),
            ("interactRange", "clz_Torappu_ArkventRangeData"), ("triggerCameraConfig", "string"),
            ("interactCameraConfig", "string"), ("interactBtnStyleId", "string"), ("headUpStyleId", "string"),
            ("sceneId", "int"), ("overrideAnimConfig", "[dict__string__string]"),
            ("spineFace", "enum__Torappu_ArkventSpineFaceType"), ("hasSafePos", "bool"),
            ("safePos", "clz_UnityEngine_Vector3"),
        ),
    ),
    "dict__int__clz_Torappu_ActArkHubInteractiveUnitData": (
        (
            ("key", "int"), ("value", "clz_Torappu_ActArkHubInteractiveUnitData"),
        ),
    ),
    "clz_Torappu_ActArkHubMenuData": (
        (
            ("type", "enum__Torappu_ActArkHubMenuType"), ("name", "string"), ("iconId", "string"),
            ("isPermanent", "bool"), ("sortId", "int"), ("unlockToast", "string"), ("bannedToast", "string"),
        ),
    ),
    "dict__string__clz_Torappu_ActArkHubMenuData": (
        (
            ("key", "string"), ("value", "clz_Torappu_ActArkHubMenuData"),
        ),
    ),
    "clz_Torappu_ActArkHubConstData": (
        (
            ("maxChannelPlayerLimit", "int"), ("emojiCD", "float"), ("emojiTime", "float"),
            ("runMaxStableMoveSpeed", "float"), ("walkMaxStableMoveSpeed", "float"),
            ("stableMovementSharpness", "float"), ("defaultAlpha", "float"), ("runConfiguredAnimScale", "float"),
            ("walkConfiguredAnimScale", "float"), ("minAnimScale", "float"), ("maxAnimScale", "float"),
            ("defaultMovePreset", "string"), ("defaultSpineFlip", "enum__Torappu_SpineFlipMode"),
            ("defaultSlideStopThreshold", "float"), ("reportMaxNum", "int"), ("invitationSendCd", "int"),
            ("invitationValidityPeriod", "int"), ("storyMachineCameraConfigId", "string"),
            ("pingConds", "[clz_Torappu_PingCond]"), ("btnCancelInteractStyleId", "string"),
            ("npcDefaultFx", "string"), ("npcSelectedFx", "string"), ("enterLobbyFx", "string"),
            ("interactSelectedFx", "string"), ("spraySummonFx", "string"), ("sprayFadeFx", "string"),
            ("petSummonFx", "string"), ("followDistance", "float"), ("stopDistance", "float"), ("moveSpeed", "float"),
            ("followOffset", "float"), ("colorSpineOutline", "string"), ("highQualityPetSpineCount", "int"),
            ("lowQualityPetSpineCount", "int"), ("midQualityPetSpineCount", "int"),
        ),
    ),
    "clz_Torappu_ActArkHubMoveFixData": (
        (
            ("skinId", "string"), ("runMaxStableMoveSpeed", "float"), ("walkMaxStableMoveSpeed", "float"),
            ("alpha", "float"), ("runConfiguredAnimScale", "float"), ("walkConfiguredAnimScale", "float"),
            ("slideStopThreshold", "float"), ("spineFlip", "enum__Torappu_SpineFlipMode"),
        ),
    ),
    "dict__string__clz_Torappu_ActArkHubMoveFixData": (
        (
            ("key", "string"), ("value", "clz_Torappu_ActArkHubMoveFixData"),
        ),
    ),
    "clz_Torappu_ArkventMovePresetData": (
        (
            ("presetId", "string"), ("accelEasingType", "enum__Torappu_EasingType"), ("accelDuration", "float"),
            ("accPower", "float"), ("decEasingType", "enum__Torappu_EasingType"), ("decDuration", "float"),
            ("decPower", "float"), ("turningMode", "enum__Torappu_TurningMode"), ("momentumTurnSpeed", "float"),
            ("momentumTurnSpeedLow", "float"),
        ),
    ),
    "dict__string__clz_Torappu_ArkventMovePresetData": (
        (
            ("key", "string"), ("value", "clz_Torappu_ArkventMovePresetData"),
        ),
    ),
    "clz_Torappu_ActArkHubPlayerStateInfoData": (
        (
            ("state", "enum__Torappu_ActArkHubNameCardState"), ("iconId", "string"), ("name", "string"),
        ),
    ),
    "dict__string__clz_Torappu_ActArkHubPlayerStateInfoData": (
        (
            ("key", "string"), ("value", "clz_Torappu_ActArkHubPlayerStateInfoData"),
        ),
    ),
    "clz_Torappu_ActArkHubRewardItem": (
        (
            ("itemId", "string"), ("count", "int"), ("itemType", "enum__Torappu_ActArkHubItemType"),
        ),
    ),
    "clz_Torappu_ActArkHubRewardData": (
        (
            ("rewardId", "string"), ("itemList", "[clz_Torappu_ActArkHubRewardItem]"),
        ),
    ),
    "dict__string__clz_Torappu_ActArkHubRewardData": (
        (
            ("key", "string"), ("value", "clz_Torappu_ActArkHubRewardData"),
        ),
    ),
    "clz_Torappu_ActArkhubLoadingTipData": (
        (
            ("tip", "string"), ("weight", "int"),
        ),
    ),
    "clz_Torappu_ActArkHubData": (
        (
            ("moduleData", "clz_Torappu_ActArkHubModuleData"),
            ("interactiveUnitData", "[dict__int__clz_Torappu_ActArkHubInteractiveUnitData]"),
            ("enabledEmoticonThemeIdList", "[string]"),
            ("reportPlayerDataList", "[clz_Torappu_CommonReportPlayerData]"),
            ("menuData", "[dict__string__clz_Torappu_ActArkHubMenuData]"),
            ("constData", "clz_Torappu_ActArkHubConstData"),
            ("moveFixData", "[dict__string__clz_Torappu_ActArkHubMoveFixData]"),
            ("movePresetData", "[dict__string__clz_Torappu_ArkventMovePresetData]"),
            ("skinPresetDict", "[dict__string__string]"),
            ("playerStateInfoData", "[dict__string__clz_Torappu_ActArkHubPlayerStateInfoData]"),
            ("rewardDataDict", "[dict__string__clz_Torappu_ActArkHubRewardData]"),
            ("spawnFxDurationDict", "[dict__string__float]"),
            ("loadingTipList", "[clz_Torappu_ActArkhubLoadingTipData]"),
        ),
    ),
    "dict__string__clz_Torappu_ActArkHubData": (
        (
            ("key", "string"), ("value", "clz_Torappu_ActArkHubData"),
        ),
    ),
    "clz_Torappu_Act53SideData_Act53SideZoneAdditionData": (
        (
            ("zoneId", "string"), ("unlockText", "string"),
        ),
    ),
    "dict__string__clz_Torappu_Act53SideData_Act53SideZoneAdditionData": (
        (
            ("key", "string"), ("value", "clz_Torappu_Act53SideData_Act53SideZoneAdditionData"),
        ),
    ),
    "clz_Torappu_Act53SideData_Act53SideConstData": (
        (
            ("arkOdcTopicId", "string"), ("arkOdcUnlockStageId", "string"), ("arkOdcUnlockText", "string"),
            ("arkOdcUpdateText", "string"), ("campaignStageId", "string"), ("campaignEnemyCnt", "int"),
            ("coinItemId", "string"),
        ),
    ),
    "clz_Torappu_Act53SideData": (
        (
            ("zoneAdditionDataMap", "[dict__string__clz_Torappu_Act53SideData_Act53SideZoneAdditionData]"),
            ("actOdcStageIdList", "[string]"), ("constData", "clz_Torappu_Act53SideData_Act53SideConstData"),
        ),
    ),
    "dict__string__clz_Torappu_Act53SideData": (
        (
            ("key", "string"), ("value", "clz_Torappu_Act53SideData"),
        ),
    ),
    "clz_Torappu_Act54SideData_Act54SideCardData": (
        (
            ("cardId", "string"), ("sortId", "int"), ("name", "string"), ("charName", "string"),
            ("descUpright", "string"), ("descReverse", "string"), ("unlockStageId", "string"),
        ),
    ),
    "dict__string__clz_Torappu_Act54SideData_Act54SideCardData": (
        (
            ("key", "string"), ("value", "clz_Torappu_Act54SideData_Act54SideCardData"),
        ),
    ),
    "clz_Torappu_Act54SideData_Act54SideSpreadItemInfo": (
        (
            ("sortId", "int"), ("name", "string"), ("nameEnglish", "string"),
        ),
    ),
    "clz_Torappu_Act54SideData_Act54SideSpreadData": (
        (
            ("spreadId", "string"), ("sortId", "int"), ("availTimesDivination", "int"), ("unlockStageId", "string"),
            ("unlockSpreadId", "string"), ("spreadsToUnlock", "[string]"), ("name", "string"),
            ("nameEnglish", "string"), ("spreadInfoList", "[clz_Torappu_Act54SideData_Act54SideSpreadItemInfo]"),
            ("rewards", "[clz_Torappu_ItemBundle]"),
        ),
    ),
    "dict__string__clz_Torappu_Act54SideData_Act54SideSpreadData": (
        (
            ("key", "string"), ("value", "clz_Torappu_Act54SideData_Act54SideSpreadData"),
        ),
    ),
    "clz_Torappu_Act54SideData_Act54SideSpecialZoneStageInfo": (
        (
            ("stageId", "string"), ("sortId", "int"), ("hasUrgentStage", "bool"),
        ),
    ),
    "clz_Torappu_Act54SideData_Act54SideZoneAdditionData": (
        (
            ("zoneId", "string"), ("unlockText", "string"),
        ),
    ),
    "dict__string__clz_Torappu_Act54SideData_Act54SideZoneAdditionData": (
        (
            ("key", "string"), ("value", "clz_Torappu_Act54SideData_Act54SideZoneAdditionData"),
        ),
    ),
    "clz_Torappu_Act54SideData_Act54SideConstData": (
        (
            ("divinationUnlockStageId", "string"), ("finalReward", "clz_Torappu_ItemBundle"),
            ("activityItemId", "string"), ("divinationEnterDelay", "float"),
        ),
    ),
    "clz_Torappu_Act54SideData": (
        (
            ("cards", "[dict__string__clz_Torappu_Act54SideData_Act54SideCardData]"),
            ("spreads", "[dict__string__clz_Torappu_Act54SideData_Act54SideSpreadData]"),
            ("specialZoneStageInfos", "[clz_Torappu_Act54SideData_Act54SideSpecialZoneStageInfo]"),
            ("zoneAdditionDataMap", "[dict__string__clz_Torappu_Act54SideData_Act54SideZoneAdditionData]"),
            ("constData", "clz_Torappu_Act54SideData_Act54SideConstData"),
        ),
    ),
    "dict__string__clz_Torappu_Act54SideData": (
        (
            ("key", "string"), ("value", "clz_Torappu_Act54SideData"),
        ),
    ),
    "clz_Torappu_ActVasebreakerData_ActVasebreakerZoneAdditionData": (
        (
            ("zoneId", "string"), ("unlockText", "string"),
        ),
    ),
    "dict__string__clz_Torappu_ActVasebreakerData_ActVasebreakerZoneAdditionData": (
        (
            ("key", "string"), ("value", "clz_Torappu_ActVasebreakerData_ActVasebreakerZoneAdditionData"),
        ),
    ),
    "clz_Torappu_ActVasebreakerData_ActVasebreakerStageAdditionData": (
        (
            ("stageId", "string"), ("firstCost", "int"), ("formationMostNum", "int"), ("formationLeastNum", "int"),
        ),
    ),
    "dict__string__clz_Torappu_ActVasebreakerData_ActVasebreakerStageAdditionData": (
        (
            ("key", "string"), ("value", "clz_Torappu_ActVasebreakerData_ActVasebreakerStageAdditionData"),
        ),
    ),
    "clz_Torappu_ActVasebreakerData_ActVasebreakerStageUnlockToastData": (
        (
            ("stageId", "string"), ("unlockToast", "string"),
        ),
    ),
    "dict__string__clz_Torappu_ActVasebreakerData_ActVasebreakerStageUnlockToastData": (
        (
            ("key", "string"), ("value", "clz_Torappu_ActVasebreakerData_ActVasebreakerStageUnlockToastData"),
        ),
    ),
    "clz_Torappu_ActVasebreakerData_ActVasebreakerStageDropData": (
        (
            ("stageId", "string"), ("itemType", "enum__Torappu_ItemType"), ("itemId", "string"),
            ("retryCount", "int"), ("firstCount", "int"), ("completeCount", "int"), ("onceCompleteCount", "int"),
            ("isDisplay", "bool"),
        ),
    ),
    "dict__string__clz_Torappu_ActVasebreakerData_ActVasebreakerStageDropData": (
        (
            ("key", "string"), ("value", "clz_Torappu_ActVasebreakerData_ActVasebreakerStageDropData"),
        ),
    ),
    "clz_Torappu_ActVasebreakerData_ActVasebreakerMilestoneItemData": (
        (
            ("milestoneId", "string"), ("orderId", "int"), ("tokenNum", "int"), ("reward", "clz_Torappu_ItemBundle"),
            ("availTime", "long"),
        ),
    ),
    "clz_Torappu_ActVasebreakerData_ActVasebreakerStickerData": (
        (
            ("stickerId", "string"), ("stickerIcon", "string"), ("template", "string"), ("stickerName", "string"),
            ("param", "[string]"),
        ),
    ),
    "clz_Torappu_ActVasebreakerData_ActVasebreakerConstData": (
        (
            ("milestonePointId", "string"), ("milestoneTrackId", "string"), ("levelEntranceText", "string"),
            ("rewardFurnitureId", "string"), ("rewardFurnitureText", "string"), ("rewardAvatarId", "string"),
            ("rewardAvatarText", "string"),
        ),
    ),
    "clz_Torappu_ActVasebreakerData": (
        (
            ("zoneAdditionDataMap", "[dict__string__clz_Torappu_ActVasebreakerData_ActVasebreakerZoneAdditionData]"),
            ("stageAdditionDataMap", "[dict__string__clz_Torappu_ActVasebreakerData_ActVasebreakerStageAdditionData]"),
            ("stageUnlockToastMap", "[dict__string__clz_Torappu_ActVasebreakerData_ActVasebreakerStageUnlockToastData]"),
            ("stageDropDataMap", "[dict__string__clz_Torappu_ActVasebreakerData_ActVasebreakerStageDropData]"),
            ("milestoneList", "[clz_Torappu_ActVasebreakerData_ActVasebreakerMilestoneItemData]"),
            ("stickerList", "[clz_Torappu_ActVasebreakerData_ActVasebreakerStickerData]"),
            ("constData", "clz_Torappu_ActVasebreakerData_ActVasebreakerConstData"),
        ),
    ),
    "dict__string__clz_Torappu_ActVasebreakerData": (
        (
            ("key", "string"), ("value", "clz_Torappu_ActVasebreakerData"),
        ),
    ),
    "clz_Torappu_Act55SideData_Act55SideZoneAdditionData": (
        (
            ("zoneId", "string"), ("unlockText", "string"),
        ),
    ),
    "dict__string__clz_Torappu_Act55SideData_Act55SideZoneAdditionData": (
        (
            ("key", "string"), ("value", "clz_Torappu_Act55SideData_Act55SideZoneAdditionData"),
        ),
    ),
    "clz_Torappu_Act55SideData_Act55SideNewspaperData": (
        (
            ("stageId", "string"), ("sortId", "int"), ("stageName", "string"), ("stageDesc", "string"),
            ("bgPic", "string"), ("unlockStageId", "string"), ("unlockTs", "long"),
            ("baseRewardList", "[clz_Torappu_ItemBundle]"), ("advancedRewardList", "[clz_Torappu_ItemBundle]"),
            ("basicTargetDesc", "string"), ("advancedTargetDesc", "string"), ("advancedTargetParam", "int"),
            ("initCardIdList", "[string]"), ("ratingScoreList", "[int]"), ("maxScore", "int"), ("picId", "string"),
            ("initEmptySlot", "int"), ("fixedReportIdList", "[string]"),
        ),
    ),
    "dict__string__clz_Torappu_Act55SideData_Act55SideNewspaperData": (
        (
            ("key", "string"), ("value", "clz_Torappu_Act55SideData_Act55SideNewspaperData"),
        ),
    ),
    "clz_Torappu_Act55SideData_Act55SideFixedReportData": (
        (
            ("fixedReportId", "string"), ("fixedReportTag", "string"),
        ),
    ),
    "dict__string__clz_Torappu_Act55SideData_Act55SideFixedReportData": (
        (
            ("key", "string"), ("value", "clz_Torappu_Act55SideData_Act55SideFixedReportData"),
        ),
    ),
    "clz_Torappu_Act55SideData_Act55SideHandReportData": (
        (
            ("handReportId", "string"), ("handReportPic_1", "string"), ("handReportPic_2", "string"),
            ("handReportTitleId", "string"), ("handReportSubTitleId", "string"),
            ("handReportPositiveTagList", "[string]"), ("handReportNegativeTagList", "[string]"), ("sortId", "int"),
        ),
    ),
    "dict__string__clz_Torappu_Act55SideData_Act55SideHandReportData": (
        (
            ("key", "string"), ("value", "clz_Torappu_Act55SideData_Act55SideHandReportData"),
        ),
    ),
    "clz_Torappu_Act55SideData_Act55SideHandReportColorData": (
        (
            ("handReportPic_1", "string"), ("handReportTitleColor", "string"), ("handReportSubTitleColor", "string"),
        ),
    ),
    "dict__string__clz_Torappu_Act55SideData_Act55SideHandReportColorData": (
        (
            ("key", "string"), ("value", "clz_Torappu_Act55SideData_Act55SideHandReportColorData"),
        ),
    ),
    "clz_Torappu_Act55SideData_Act55SideBattleItemLevelData": (
        (
            ("level", "int"), ("score", "int"),
        ),
    ),
    "clz_Torappu_Act55SideData_Act55SideConstData": (
        (
            ("priceItemId", "string"), ("priceItemType", "string"), ("entryRequirement", "string"),
            ("businessUnlockText", "string"), ("stageUnlockText", "string"), ("handBasicScore", "int"),
            ("handPositiveScore", "int"), ("handNegativeScore", "int"),
        ),
    ),
    "clz_Torappu_Act55SideData": (
        (
            ("zoneAdditionDataMap", "[dict__string__clz_Torappu_Act55SideData_Act55SideZoneAdditionData]"),
            ("newspaperDataMap", "[dict__string__clz_Torappu_Act55SideData_Act55SideNewspaperData]"),
            ("fixedReportDataMap", "[dict__string__clz_Torappu_Act55SideData_Act55SideFixedReportData]"),
            ("handReportDataMap", "[dict__string__clz_Torappu_Act55SideData_Act55SideHandReportData]"),
            ("handReportColorDataMap", "[dict__string__clz_Torappu_Act55SideData_Act55SideHandReportColorData]"),
            ("reportTagList", "[string]"),
            ("battleItemLevelDataList", "[clz_Torappu_Act55SideData_Act55SideBattleItemLevelData]"),
            ("constData", "clz_Torappu_Act55SideData_Act55SideConstData"),
        ),
    ),
    "dict__string__clz_Torappu_Act55SideData": (
        (
            ("key", "string"), ("value", "clz_Torappu_Act55SideData"),
        ),
    ),
    "clz_Torappu_ActivityTable_ActivityDetailTable": (
        (
            ("DEFAULT", "[dict__string__clz_Torappu_DefaultFirstData]"),
            ("CHECKIN_ONLY", "[dict__string__clz_Torappu_DefaultCheckInData]"),
            ("CHECKIN_ALL_PLAYER", "[dict__string__clz_Torappu_AllPlayerCheckinData]"),
            ("CHECKIN_VS", "[dict__string__clz_Torappu_VersusCheckInData]"),
            ("TYPE_ACT3D0", "[dict__string__clz_Torappu_Act3D0Data]"),
            ("TYPE_ACT4D0", "[dict__string__clz_Torappu_Act4D0Data]"),
            ("TYPE_ACT5D0", "[dict__string__clz_Torappu_Act5D0Data]"),
            ("TYPE_ACT5D1", "[dict__string__clz_Torappu_Act5D1Data]"),
            ("COLLECTION", "[dict__string__clz_Torappu_ActivityCollectionData]"),
            ("TYPE_ACT9D0", "[dict__string__clz_Torappu_Act9D0Data]"),
            ("TYPE_ACT12SIDE", "[dict__string__clz_Torappu_Act12SideData]"),
            ("TYPE_ACT13SIDE", "[dict__string__clz_Torappu_Act13SideData]"),
            ("TYPE_ACT17SIDE", "[dict__string__clz_Torappu_Act17sideData]"),
            ("TYPE_ACT20SIDE", "[dict__string__clz_Torappu_Act20SideData]"),
            ("TYPE_ACT21SIDE", "[dict__string__clz_Torappu_Act21SideData]"),
            ("LOGIN_ONLY", "[dict__string__clz_Torappu_ActivityLoginData]"),
            ("SWITCH_ONLY", "[dict__string__clz_Torappu_ActivitySwitchCheckinData]"),
            ("MINISTORY", "[dict__string__clz_Torappu_ActivityMiniStoryData]"),
            ("ROGUELIKE", "[dict__string__clz_Torappu_ActivityRoguelikeData]"),
            ("INTERLOCK", "[dict__string__clz_Torappu_ActivityInterlockData]"),
            ("BOSS_RUSH", "[dict__string__clz_Torappu_ActivityBossRushData]"),
            ("FLOAT_PARADE", "[dict__string__clz_Torappu_ActivityFloatParadeData]"),
            ("MAIN_BUFF", "[dict__string__clz_Torappu_ActivityMainlineBuffData]"),
            ("TYPE_ACT24SIDE", "[dict__string__clz_Torappu_Act24SideData]"),
            ("TYPE_ACT25SIDE", "[dict__string__clz_Torappu_Act25SideData]"),
            ("TYPE_ACT27SIDE", "[dict__string__clz_Torappu_Act27SideData]"),
            ("TYPE_ACT42D0", "[dict__string__clz_Torappu_Act42D0Data]"),
            ("TYPE_ACT29SIDE", "[dict__string__clz_Torappu_Act29SideData]"),
            ("YEAR_5_GENERAL", "[dict__string__clz_Torappu_ActivityYear5GeneralData]"),
            ("TYPE_ACT35SIDE", "[dict__string__clz_Torappu_Act35SideData]"),
            ("VEC_BREAK_V2", "[dict__string__clz_Torappu_ActVecBreakV2Data]"),
            ("TYPE_ACT36SIDE", "[dict__string__clz_Torappu_Act36SideData]"),
            ("TYPE_ACT38SIDE", "[dict__string__clz_Torappu_Act38SideData]"),
            ("ARCADE", "[dict__string__clz_Torappu_ActArcadeData]"),
            ("MULTIPLAY_V3", "[dict__string__clz_Torappu_ActMultiV3Data]"),
            ("TYPE_MAINSS", "[dict__string__clz_Torappu_ActMainSSData]"),
            ("ENEMY_DUEL", "[dict__string__clz_Torappu_ActivityEnemyDuelData]"),
            ("TYPE_ACT42SIDE", "[dict__string__clz_Torappu_Act42SideData]"),
            ("TYPE_ACT44SIDE", "[dict__string__clz_Torappu_Act44SideData]"),
            ("HALFIDLE_VERIFY1", "[dict__string__clz_Torappu_Act1VHalfIdleData]"),
            ("TYPE_ACT45SIDE", "[dict__string__clz_Torappu_Act45SideData]"),
            ("RECRUIT_ONLY", "[dict__string__clz_Torappu_ActRecruitOnlyData]"),
            ("TYPE_ACT46SIDE", "[dict__string__clz_Torappu_Act46SideData]"),
            ("AUTOCHESS", "[dict__string__list_dict__string__clz_Torappu_ActAutoChessData]"),
            ("ACT_FOOTBALL", "[dict__string__clz_Torappu_ActFootballData]"),
            ("ARK_HUB", "[dict__string__clz_Torappu_ActArkHubData]"),
            ("TYPE_ACT53SIDE", "[dict__string__clz_Torappu_Act53SideData]"),
            ("TYPE_ACT54SIDE", "[dict__string__clz_Torappu_Act54SideData]"),
            ("ACT_DP", "[dict__string__clz_Torappu_ActVasebreakerData]"),
            ("TYPE_ACT55SIDE", "[dict__string__clz_Torappu_Act55SideData]"),
        ),
    ),
    "clz_Torappu_ActMainlineBpExtraData_ActMainlineBpExtraPeriodData": (
        (
            ("periodId", "string"), ("startTs", "long"), ("endTs", "long"),
        ),
    ),
    "clz_Torappu_ActMainlineBpExtraData": (
        (
            ("periodDataList", "[clz_Torappu_ActMainlineBpExtraData_ActMainlineBpExtraPeriodData]"),
        ),
    ),
    "dict__string__clz_Torappu_ActMainlineBpExtraData": (
        (
            ("key", "string"), ("value", "clz_Torappu_ActMainlineBpExtraData"),
        ),
    ),
    "clz_Torappu_ActivityTable_ActivityExtraData": (
        (
            ("MAINLINE_BP", "[dict__string__clz_Torappu_ActMainlineBpExtraData]"),
        ),
    ),
    "dict__string__list_long": (
        (
            ("key", "string"), ("value", "[long]"),
        ),
    ),
    "hg__internal__JObject": (
        (
            ("base64", "string"),
        ),
    ),
    "dict__string__hg__internal__JObject": (
        (
            ("key", "string"), ("value", "hg__internal__JObject"),
        ),
    ),
    "dict__string__list_clz_Torappu_StageData_DisplayDetailRewards": (
        (
            ("key", "string"), ("value", "[clz_Torappu_StageData_DisplayDetailRewards]"),
        ),
    ),
    "clz_Torappu_ActivityStageRewardData": (
        (
            ("stageRewardsDict", "[dict__string__list_clz_Torappu_StageData_DisplayDetailRewards]"),
        ),
    ),
    "dict__string__clz_Torappu_ActivityStageRewardData": (
        (
            ("key", "string"), ("value", "clz_Torappu_ActivityStageRewardData"),
        ),
    ),
    "clz_Torappu_ActivityThemeData_TimeNode": (
        (
            ("title", "string"), ("ts", "long"),
        ),
    ),
    "clz_Torappu_ActivityThemeData_PicGroup": (
        (
            ("sortIndex", "int"), ("picId", "string"), ("availCheck", "clz_Torappu_CommonAvailCheck"),
        ),
    ),
    "clz_Torappu_ActivityThemeData": (
        (
            ("id", "string"), ("type", "enum__Torappu_ActivityThemeType"), ("funcId", "string"), ("endTs", "long"),
            ("sortId", "int"), ("itemId", "string"), ("timeNodes", "[clz_Torappu_ActivityThemeData_TimeNode]"),
            ("picGroups", "[clz_Torappu_ActivityThemeData_PicGroup]"), ("startTs", "long"),
        ),
    ),
    "clz_Torappu_StageData_ConditionDesc": (
        (
            ("stageId", "string"), ("completeState", "enum__Torappu_PlayerBattleRank"),
        ),
    ),
    "clz_Torappu_AprilFoolStageData": (
        (
            ("stageId", "string"), ("levelId", "string"), ("code", "string"), ("name", "string"),
            ("appearanceStyle", "enum__Torappu_AppearanceStyle"), ("loadingPicId", "string"),
            ("difficulty", "enum__Torappu_LevelData_Difficulty"),
            ("unlockCondition", "[clz_Torappu_StageData_ConditionDesc]"),
            ("stageDropInfo", "[clz_Torappu_ItemBundle]"),
        ),
    ),
    "dict__string__clz_Torappu_AprilFoolStageData": (
        (
            ("key", "string"), ("value", "clz_Torappu_AprilFoolStageData"),
        ),
    ),
    "clz_Torappu_AprilFoolScoreData": (
        (
            ("stageId", "string"), ("sortId", "int"), ("playerName", "string"), ("playerScore", "long"),
        ),
    ),
    "dict__string__list_clz_Torappu_AprilFoolScoreData": (
        (
            ("key", "string"), ("value", "[clz_Torappu_AprilFoolScoreData]"),
        ),
    ),
    "clz_Torappu_AprilFoolConst": (
        (
            ("battleFinishLoseDes", "string"), ("killEnemyDes", "string"), ("killBossDes", "string"),
            ("totalTime", "string"),
        ),
    ),
    "clz_Torappu_Act4funPerformGroupInfo": (
        (
            ("performGroupId", "string"), ("performIds", "[string]"),
        ),
    ),
    "dict__string__clz_Torappu_Act4funPerformGroupInfo": (
        (
            ("key", "string"), ("value", "clz_Torappu_Act4funPerformGroupInfo"),
        ),
    ),
    "clz_Torappu_Act4funPerformWordData": (
        (
            ("text", "string"), ("picId", "string"), ("backgroundId", "string"),
        ),
    ),
    "clz_Torappu_Act4funPerformInfo": (
        (
            ("performId", "string"), ("performFinishedPicId", "string"), ("fixedCmpGroup", "string"),
            ("cmpGroups", "[string]"), ("words", "[clz_Torappu_Act4funPerformWordData]"),
        ),
    ),
    "dict__string__clz_Torappu_Act4funPerformInfo": (
        (
            ("key", "string"), ("value", "clz_Torappu_Act4funPerformInfo"),
        ),
    ),
    "clz_Torappu_Act4funLiveMatEffectInfo": (
        (
            ("liveMatEffectId", "string"), ("valueId", "string"), ("performGroup", "string"),
        ),
    ),
    "dict__enum__Torappu_Act4funStageAttributeType__clz_Torappu_Act4funLiveMatEffectInfo": (
        (
            ("key", "enum__Torappu_Act4funStageAttributeType"), ("value", "clz_Torappu_Act4funLiveMatEffectInfo"),
        ),
    ),
    "clz_Torappu_Act4funLiveMatInfoData": (
        (
            ("liveMatId", "string"), ("stageId", "string"), ("name", "string"), ("picId", "string"),
            ("tagTxt", "string"), ("emojiIcon", "string"), ("selectedPerformId", "string"),
            ("effectInfos", "[dict__enum__Torappu_Act4funStageAttributeType__clz_Torappu_Act4funLiveMatEffectInfo]"),
        ),
    ),
    "dict__string__clz_Torappu_Act4funLiveMatInfoData": (
        (
            ("key", "string"), ("value", "clz_Torappu_Act4funLiveMatInfoData"),
        ),
    ),
    "clz_Torappu_Act4funSpLiveMatInfoData": (
        (
            ("spLiveMatId", "string"), ("spLiveEveId", "string"), ("stageId", "string"), ("name", "string"),
            ("picId", "string"), ("tagTxt", "string"), ("emojiIcon", "string"), ("accordingPerformId", "string"),
            ("selectedPerformId", "string"), ("valueEffectId", "string"), ("accordingSuperChatId", "string"),
        ),
    ),
    "dict__string__clz_Torappu_Act4funSpLiveMatInfoData": (
        (
            ("key", "string"), ("value", "clz_Torappu_Act4funSpLiveMatInfoData"),
        ),
    ),
    "clz_Torappu_Act4funValueEffectInfoData": (
        (
            ("valueEffectId", "string"), ("effectParams", "[dict__string__int]"),
        ),
    ),
    "dict__string__clz_Torappu_Act4funValueEffectInfoData": (
        (
            ("key", "string"), ("value", "clz_Torappu_Act4funValueEffectInfoData"),
        ),
    ),
    "clz_Torappu_Act4funLiveValueInfoData": (
        (
            ("liveValueId", "string"), ("name", "string"), ("stageId", "string"), ("iconId", "string"),
            ("highEndingId", "string"), ("lowEndingId", "string"), ("increaseToastTxt", "string"),
            ("decreaseToastTxt", "string"),
        ),
    ),
    "dict__string__clz_Torappu_Act4funLiveValueInfoData": (
        (
            ("key", "string"), ("value", "clz_Torappu_Act4funLiveValueInfoData"),
        ),
    ),
    "clz_Torappu_Act4funSuperChatInfo": (
        (
            ("superChatId", "string"), ("chatType", "enum__Torappu_Act4funSuperChatType"), ("userName", "string"),
            ("iconId", "string"), ("valueEffectId", "string"), ("performId", "string"), ("superChatTxt", "string"),
        ),
    ),
    "dict__string__clz_Torappu_Act4funSuperChatInfo": (
        (
            ("key", "string"), ("value", "clz_Torappu_Act4funSuperChatInfo"),
        ),
    ),
    "clz_Torappu_Act4funCmtInfo": (
        (
            ("iconId", "string"), ("name", "string"), ("cmtTxt", "string"),
        ),
    ),
    "clz_Torappu_Act4funCmtGroupInfo": (
        (
            ("cmtGroupId", "string"), ("cmtList", "[clz_Torappu_Act4funCmtInfo]"),
        ),
    ),
    "dict__string__clz_Torappu_Act4funCmtGroupInfo": (
        (
            ("key", "string"), ("value", "clz_Torappu_Act4funCmtGroupInfo"),
        ),
    ),
    "clz_Torappu_Act4funEndingInfo": (
        (
            ("endingId", "string"), ("endingAvg", "string"), ("endingDesc", "string"), ("stageId", "string"),
            ("isGoodEnding", "bool"),
        ),
    ),
    "dict__string__clz_Torappu_Act4funEndingInfo": (
        (
            ("key", "string"), ("value", "clz_Torappu_Act4funEndingInfo"),
        ),
    ),
    "clz_Torappu_Act4funTokenInfoData": (
        (
            ("tokenLevelId", "string"), ("levelDesc", "string"), ("skillDesc", "string"), ("tokenLevelNum", "int"),
            ("levelIconId", "string"),
        ),
    ),
    "dict__string__clz_Torappu_Act4funTokenInfoData": (
        (
            ("key", "string"), ("value", "clz_Torappu_Act4funTokenInfoData"),
        ),
    ),
    "clz_Torappu_Act4funMissionData": (
        (
            ("missionId", "string"), ("sortId", "string"), ("missionDes", "string"), ("rewardIconIds", "[string]"),
            ("rewards", "[clz_Torappu_ItemBundle]"),
        ),
    ),
    "dict__string__clz_Torappu_Act4funMissionData": (
        (
            ("key", "string"), ("value", "clz_Torappu_Act4funMissionData"),
        ),
    ),
    "clz_Torappu_Act4funConst": (
        (
            ("liveMatAmtLowerLimit", "int"), ("liveTurnUpperLimit", "int"), ("superChatCountDownNum", "int"),
            ("badEndingPerformEffectTitle", "string"), ("performEffectTitle", "string"),
            ("defaultPerformPicId", "string"), ("defaultTxtBackground", "string"), ("openingPerformGroup", "string"),
            ("forgetPerformGroup", "string"), ("runPerformGroup", "string"), ("liveMatDefaultUserIcon", "string"),
            ("liveMatAttributeIcon", "string"), ("liveMatAttribIconDiffNum", "int"), ("liveValueAbsLimit", "int"),
            ("cmtAppearTimeLowerLimit", "float"), ("cmtAppearTimeUpperLimit", "float"),
            ("subtitleIntervalTime", "float"), ("mainPageEventDes", "string"), ("spStageEndingTip", "string"),
            ("noLiveEndingTip", "string"), ("notEnoughEndingTip", "string"), ("enoughEndingTip", "string"),
            ("mainPagePersonal", "string"), ("mainPageJobDes", "string"), ("endingPageConfirmTxt", "string"),
            ("runConfirmTxt", "string"), ("mainPageDiamondMissionId", "string"), ("reconnectConfirmTxt", "string"),
            ("studyStageId", "string"), ("goodEndingToastTxt", "string"), ("tokenLevelUpToastTxt", "string"),
            ("studyStageToastTxt", "string"), ("matNotEnoughToastTxt", "string"),
            ("formalLevelUnlockToastTxt", "string"),
        ),
    ),
    "clz_Torappu_Act4funStageExtraData": (
        (
            ("description", "string"), ("valueIconId", "string"),
        ),
    ),
    "dict__string__clz_Torappu_Act4funStageExtraData": (
        (
            ("key", "string"), ("value", "clz_Torappu_Act4funStageExtraData"),
        ),
    ),
    "clz_Torappu_Act4funData": (
        (
            ("performGroupInfoDict", "[dict__string__clz_Torappu_Act4funPerformGroupInfo]"),
            ("performInfoDict", "[dict__string__clz_Torappu_Act4funPerformInfo]"),
            ("normalMatDict", "[dict__string__clz_Torappu_Act4funLiveMatInfoData]"),
            ("spMatDict", "[dict__string__clz_Torappu_Act4funSpLiveMatInfoData]"),
            ("valueEffectInfoDict", "[dict__string__clz_Torappu_Act4funValueEffectInfoData]"),
            ("liveValueInfoDict", "[dict__string__clz_Torappu_Act4funLiveValueInfoData]"),
            ("superChatInfoDict", "[dict__string__clz_Torappu_Act4funSuperChatInfo]"),
            ("cmtGroupInfoDict", "[dict__string__clz_Torappu_Act4funCmtGroupInfo]"), ("cmtUsers", "[string]"),
            ("endingDict", "[dict__string__clz_Torappu_Act4funEndingInfo]"),
            ("tokenLevelInfos", "[dict__string__clz_Torappu_Act4funTokenInfoData]"),
            ("missionDatas", "[dict__string__clz_Torappu_Act4funMissionData]"),
            ("constant", "clz_Torappu_Act4funConst"),
            ("stageExtraDatas", "[dict__string__clz_Torappu_Act4funStageExtraData]"), ("randomMsgText", "[string]"),
            ("randomUserIconId", "[string]"),
        ),
    ),
    "clz_Torappu_Act5funConst": (
        (
            ("storyStageId", "string"), ("betStageId", "string"), ("storyRoundnumber", "int"),
            ("betRoundnumber", "int"), ("initialFundStory", "int"), ("initialFundBet", "int"), ("minFundDrop", "int"),
            ("maxFund", "long"), ("selectTime", "float"), ("npcCountInRound", "int"), ("selectDescription", "string"),
            ("selectLeftDescription", "string"), ("selectRightDescription", "string"), ("fundDescription", "string"),
            ("confirmDescription", "string"), ("loadingDescription", "string"),
        ),
    ),
    "clz_Torappu_Act5FunRoundData": (
        (
            ("roundId", "string"), ("stageId", "string"), ("enemyPredefined", "bool"), ("round", "int"),
            ("enemyPoint", "float"), ("enemyScoreRandom", "float"), ("minType", "int"), ("maxType", "int"),
            ("choiceCount", "int"), ("choiceId1", "string"), ("choiceId2", "string"), ("choiceId3", "string"),
            ("choiceId4", "string"), ("enableSideTarget", "bool"),
        ),
    ),
    "dict__string__clz_Torappu_Act5FunRoundData": (
        (
            ("key", "string"), ("value", "clz_Torappu_Act5FunRoundData"),
        ),
    ),
    "clz_Torappu_Act5FunNpcData": (
        (
            ("npcId", "string"), ("avatarId", "string"), ("name", "string"), ("priority", "float"),
            ("specialStrategy", "enum__Torappu_NpcStrategy"), ("npcProb", "float"), ("defaultEnemyScore", "float"),
        ),
    ),
    "dict__string__clz_Torappu_Act5FunNpcData": (
        (
            ("key", "string"), ("value", "clz_Torappu_Act5FunNpcData"),
        ),
    ),
    "clz_Torappu_Act5FunNpcSelectorData": (
        (
            ("npcId", "string"), ("enemyId", "string"), ("score", "float"),
        ),
    ),
    "clz_Torappu_Act5FunChoiceRewardData": (
        (
            ("choiceId", "string"), ("name", "string"), ("percentage", "float"), ("isSpecialStyle", "bool"),
        ),
    ),
    "dict__string__clz_Torappu_Act5FunChoiceRewardData": (
        (
            ("key", "string"), ("value", "clz_Torappu_Act5FunChoiceRewardData"),
        ),
    ),
    "clz_Torappu_Act5FunEnemyIdMappingData": (
        (
            ("enemyId", "string"), ("originalEnemyId", "string"),
        ),
    ),
    "dict__string__clz_Torappu_Act5FunEnemyIdMappingData": (
        (
            ("key", "string"), ("value", "clz_Torappu_Act5FunEnemyIdMappingData"),
        ),
    ),
    "clz_Torappu_Act5FunData_BattleData": (
        (
            ("battleConstData", "clz_Torappu_Act5funConst"),
            ("roundData", "[dict__string__clz_Torappu_Act5FunRoundData]"),
            ("npcData", "[dict__string__clz_Torappu_Act5FunNpcData]"),
            ("npcSelectorData", "[clz_Torappu_Act5FunNpcSelectorData]"),
            ("choiceRewardData", "[dict__string__clz_Torappu_Act5FunChoiceRewardData]"),
            ("enemyIdMappingData", "[dict__string__clz_Torappu_Act5FunEnemyIdMappingData]"),
            ("battleStreak", "[float]"),
        ),
    ),
    "clz_Torappu_Act5funBasicConst": (
        (
            ("storyStageId", "string"), ("betStageId", "string"), ("storyRoundNumber", "int"),
            ("betRoundNumber", "int"), ("minFundDrop", "int"), ("maxFund", "int"),
        ),
    ),
    "clz_Torappu_Act5FunBasicNpcData": (
        (
            ("npcId", "string"), ("avatarId", "string"), ("name", "string"),
        ),
    ),
    "dict__string__clz_Torappu_Act5FunBasicNpcData": (
        (
            ("key", "string"), ("value", "clz_Torappu_Act5FunBasicNpcData"),
        ),
    ),
    "clz_Torappu_Act5FunSettleRatingData": (
        (
            ("minRating", "int"), ("maxRating", "int"), ("ratingDesc", "string"),
        ),
    ),
    "clz_Torappu_Act5FunSettleStreakData": (
        (
            ("count", "int"), ("desc", "string"),
        ),
    ),
    "clz_Torappu_Act5FunSettleSuccessData": (
        (
            ("count", "int"), ("desc", "string"),
        ),
    ),
    "clz_Torappu_Act5FunData": (
        (
            ("battleData", "clz_Torappu_Act5FunData_BattleData"), ("constData", "clz_Torappu_Act5funBasicConst"),
            ("npcData", "[dict__string__clz_Torappu_Act5FunBasicNpcData]"),
            ("ratingData", "[clz_Torappu_Act5FunSettleRatingData]"),
            ("streakData", "[clz_Torappu_Act5FunSettleStreakData]"),
            ("successData", "[clz_Torappu_Act5FunSettleSuccessData]"),
        ),
    ),
    "clz_Torappu_Act6FunStageAdditionData": (
        (
            ("description", "string"), ("npcDialogText", "string"), ("previewCharPicId", "string"),
            ("feverCoinNum", "int"), ("isHiddenStage", "bool"),
        ),
    ),
    "dict__string__clz_Torappu_Act6FunStageAdditionData": (
        (
            ("key", "string"), ("value", "clz_Torappu_Act6FunStageAdditionData"),
        ),
    ),
    "clz_Torappu_Act6FunAchievementData": (
        (
            ("achievementId", "string"), ("sortId", "int"),
            ("achievementType", "enum__Torappu_Act6FunAchievementType"), ("description", "string"),
            ("coverDesc", "string"),
        ),
    ),
    "dict__string__list_clz_Torappu_Act6FunAchievementData": (
        (
            ("key", "string"), ("value", "[clz_Torappu_Act6FunAchievementData]"),
        ),
    ),
    "clz_Torappu_Act6FunAchievementRewardData": (
        (
            ("reward", "clz_Torappu_ItemBundle"), ("sortId", "int"), ("achievementCount", "int"),
        ),
    ),
    "dict__string__clz_Torappu_Act6FunAchievementRewardData": (
        (
            ("key", "string"), ("value", "clz_Torappu_Act6FunAchievementRewardData"),
        ),
    ),
    "clz_Torappu_Act6FunConst": (
        (
            ("defaultStage", "string"), ("achievementMaxNumber", "int"), ("specialNumber", "int"),
            ("characterTipToast", "string"), ("functionToastList", "[string]"),
        ),
    ),
    "clz_Torappu_Act6FunData": (
        (
            ("stageAdditionMap", "[dict__string__clz_Torappu_Act6FunStageAdditionData]"),
            ("stageAchievementMap", "[dict__string__list_clz_Torappu_Act6FunAchievementData]"),
            ("achievementRewardList", "[dict__string__clz_Torappu_Act6FunAchievementRewardData]"),
            ("constData", "clz_Torappu_Act6FunConst"),
        ),
    ),
    "clz_Torappu_Act7FunStageAdditionData": (
        (
            ("homepageSpineGroupId", "string"), ("battleSpineGroupId", "string"), ("settleWinSpineGroupId", "string"),
            ("settleLoseSpineGroupId", "string"), ("trapMaxNum", "int"), ("trapTargetNum", "int"),
        ),
    ),
    "dict__string__clz_Torappu_Act7FunStageAdditionData": (
        (
            ("key", "string"), ("value", "clz_Torappu_Act7FunStageAdditionData"),
        ),
    ),
    "clz_Torappu_Act7FunEasterEggData": (
        (
            ("eastereggId", "string"), ("charId", "string"), ("newsDesc", "string"),
        ),
    ),
    "dict__string__clz_Torappu_Act7FunEasterEggData": (
        (
            ("key", "string"), ("value", "clz_Torappu_Act7FunEasterEggData"),
        ),
    ),
    "clz_Torappu_Act7FunSpineHolderData": (
        (
            ("holderId", "int"), ("charId", "string"), ("direction", "bool"),
        ),
    ),
    "clz_Torappu_Act7FunSpineGroupData": (
        (
            ("spineGroupId", "string"), ("holderData", "[clz_Torappu_Act7FunSpineHolderData]"),
        ),
    ),
    "dict__string__clz_Torappu_Act7FunSpineGroupData": (
        (
            ("key", "string"), ("value", "clz_Torappu_Act7FunSpineGroupData"),
        ),
    ),
    "clz_Torappu_Act7FunCharAnimData": (
        (
            ("charId", "string"), ("failAnimId", "string"), ("normalAnimIds", "[string]"),
        ),
    ),
    "dict__string__clz_Torappu_Act7FunCharAnimData": (
        (
            ("key", "string"), ("value", "clz_Torappu_Act7FunCharAnimData"),
        ),
    ),
    "clz_Torappu_Act7FunConstData": (
        (
            ("defaultStage", "string"), ("homepageSwitchStageId", "string"),
        ),
    ),
    "clz_Torappu_Act7FunData": (
        (
            ("stageAdditionMap", "[dict__string__clz_Torappu_Act7FunStageAdditionData]"),
            ("easterEggData", "[dict__string__clz_Torappu_Act7FunEasterEggData]"),
            ("spineGroupData", "[dict__string__clz_Torappu_Act7FunSpineGroupData]"),
            ("charAnimData", "[dict__string__clz_Torappu_Act7FunCharAnimData]"), ("stageRewardList", "[string]"),
            ("constData", "clz_Torappu_Act7FunConstData"),
        ),
    ),
    "clz_Torappu_AprilFoolTable": (
        (
            ("stages", "[dict__string__clz_Torappu_AprilFoolStageData]"),
            ("scoreDict", "[dict__string__list_clz_Torappu_AprilFoolScoreData]"),
            ("constant", "clz_Torappu_AprilFoolConst"), ("act4FunData", "clz_Torappu_Act4funData"),
            ("act5FunData", "clz_Torappu_Act5FunData"), ("act6FunData", "clz_Torappu_Act6FunData"),
            ("act7FunData", "clz_Torappu_Act7FunData"),
        ),
    ),
    "dict__enum__Torappu_CartComponents_CartAccessoryPos__list_string": (
        (
            ("key", "enum__Torappu_CartComponents_CartAccessoryPos"), ("value", "[string]"),
        ),
    ),
    "clz_Torappu_CartComponents": (
        (
            ("compId", "string"), ("sortId", "int"), ("type", "enum__Torappu_CartComponents_CartAccessoryType"),
            ("posList", "[enum__Torappu_CartComponents_CartAccessoryPos]"),
            ("posIdDict", "[dict__enum__Torappu_CartComponents_CartAccessoryPos__list_string]"), ("name", "string"),
            ("icon", "string"), ("showScores", "int"), ("itemUsage", "string"), ("itemDesc", "string"),
            ("itemObtain", "string"), ("rarity", "int"), ("detailDesc", "string"), ("price", "int"),
            ("specialObtain", "string"), ("obtainInRandom", "bool"), ("additiveColor", "string"),
        ),
    ),
    "dict__string__clz_Torappu_CartComponents": (
        (
            ("key", "string"), ("value", "clz_Torappu_CartComponents"),
        ),
    ),
    "dict__string__clz_Torappu_RuneTable_PackedRuneData": (
        (
            ("key", "string"), ("value", "clz_Torappu_RuneTable_PackedRuneData"),
        ),
    ),
    "clz_Torappu_CartData_CartConstData": (
        (
            ("carItemUnlockStageId", "string"), ("carItemUnlockDesc", "string"), ("spLevelUnlockItemCnt", "int"),
            ("mileStoneBaseInterval", "int"), ("spStageIds", "[string]"), ("carFrameDefaultColor", "string"),
        ),
    ),
    "clz_Torappu_CartData": (
        (
            ("carDict", "[dict__string__clz_Torappu_CartComponents]"),
            ("runeDataDict", "[dict__string__clz_Torappu_RuneTable_PackedRuneData]"), ("cartStages", "[string]"),
            ("constData", "clz_Torappu_CartData_CartConstData"),
        ),
    ),
    "clz_Torappu_SiracusaData_AreaData": (
        (
            ("areaId", "string"), ("areaName", "string"), ("areaSubName", "string"),
            ("unlockType", "enum__Torappu_SiracusaData_ZoneUnlockType"), ("unlockStage", "string"),
            ("areaIconId", "string"), ("pointList", "[string]"),
        ),
    ),
    "dict__string__clz_Torappu_SiracusaData_AreaData": (
        (
            ("key", "string"), ("value", "clz_Torappu_SiracusaData_AreaData"),
        ),
    ),
    "clz_Torappu_SiracusaData_PointData": (
        (
            ("pointId", "string"), ("areaId", "string"), ("pointName", "string"), ("pointDesc", "string"),
            ("pointIconId", "string"), ("pointItaName", "string"),
        ),
    ),
    "dict__string__clz_Torappu_SiracusaData_PointData": (
        (
            ("key", "string"), ("value", "clz_Torappu_SiracusaData_PointData"),
        ),
    ),
    "clz_Torappu_SiracusaData_CharCardData": (
        (
            ("charCardId", "string"), ("sortIndex", "int"), ("avgChar", "string"), ("avgCharOffsetY", "float"),
            ("charCardName", "string"), ("charCardItaName", "string"), ("charCardTitle", "string"),
            ("charCardDesc", "string"), ("fullCompleteDes", "string"), ("gainDesc", "string"),
            ("themeColor", "string"), ("taskRingList", "[string]"), ("operaItemId", "string"),
            ("gainType", "enum__Torappu_SiracusaData_CardGainType"), ("gainParamList", "[string]"),
        ),
    ),
    "dict__string__clz_Torappu_SiracusaData_CharCardData": (
        (
            ("key", "string"), ("value", "clz_Torappu_SiracusaData_CharCardData"),
        ),
    ),
    "clz_Torappu_SiracusaData_TaskRingData": (
        (
            ("taskRingId", "string"), ("sortIndex", "int"), ("charCardId", "string"),
            ("logicType", "enum__Torappu_SiracusaData_TaskRingLogicType"), ("ringText", "string"),
            ("item", "clz_Torappu_ItemBundle"), ("isPrecious", "bool"), ("taskIdList", "[string]"),
        ),
    ),
    "dict__string__clz_Torappu_SiracusaData_TaskRingData": (
        (
            ("key", "string"), ("value", "clz_Torappu_SiracusaData_TaskRingData"),
        ),
    ),
    "clz_Torappu_SiracusaData_TaskBasicInfoData": (
        (
            ("taskId", "string"), ("taskRingId", "string"), ("sortIndex", "int"), ("placeId", "string"),
            ("npcId", "string"), ("taskType", "enum__Torappu_SiracusaData_TaskType"),
        ),
    ),
    "dict__string__clz_Torappu_SiracusaData_TaskBasicInfoData": (
        (
            ("key", "string"), ("value", "clz_Torappu_SiracusaData_TaskBasicInfoData"),
        ),
    ),
    "clz_Torappu_SiracusaData_BattleTaskData": (
        (
            ("taskId", "string"), ("stageId", "string"), ("battleTaskDesc", "string"), ("targetType", "string"),
            ("targetTemplate", "string"), ("targetParamList", "[string]"),
        ),
    ),
    "dict__string__clz_Torappu_SiracusaData_BattleTaskData": (
        (
            ("key", "string"), ("value", "clz_Torappu_SiracusaData_BattleTaskData"),
        ),
    ),
    "clz_Torappu_SiracusaData_AVGTaskData": (
        (
            ("taskId", "string"), ("taskAvg", "string"),
        ),
    ),
    "dict__string__clz_Torappu_SiracusaData_AVGTaskData": (
        (
            ("key", "string"), ("value", "clz_Torappu_SiracusaData_AVGTaskData"),
        ),
    ),
    "clz_Torappu_SiracusaData_ItemInfoData": (
        (
            ("itemId", "string"), ("itemName", "string"), ("itemItalyName", "string"), ("itemDesc", "string"),
            ("itemIcon", "string"),
        ),
    ),
    "dict__string__clz_Torappu_SiracusaData_ItemInfoData": (
        (
            ("key", "string"), ("value", "clz_Torappu_SiracusaData_ItemInfoData"),
        ),
    ),
    "clz_Torappu_SiracusaData_ItemCardInfoData": (
        (
            ("cardId", "string"), ("cardName", "string"), ("cardDesc", "string"), ("optionScript", "string"),
        ),
    ),
    "dict__string__clz_Torappu_SiracusaData_ItemCardInfoData": (
        (
            ("key", "string"), ("value", "clz_Torappu_SiracusaData_ItemCardInfoData"),
        ),
    ),
    "clz_Torappu_SiracusaData_NavigationInfoData": (
        (
            ("entryId", "string"), ("navigationType", "enum__Torappu_SiracusaData_NavigationType"),
            ("entryIcon", "string"), ("entryName", "string"), ("entrySubName", "string"),
        ),
    ),
    "dict__string__clz_Torappu_SiracusaData_NavigationInfoData": (
        (
            ("key", "string"), ("value", "clz_Torappu_SiracusaData_NavigationInfoData"),
        ),
    ),
    "clz_Torappu_SiracusaData_OptionInfoData": (
        (
            ("optionId", "string"), ("optionDesc", "string"), ("optionScript", "string"),
            ("optionGoToScript", "string"), ("isLeaveOption", "bool"), ("needCommentLike", "bool"),
            ("requireCardId", "string"),
        ),
    ),
    "dict__string__clz_Torappu_SiracusaData_OptionInfoData": (
        (
            ("key", "string"), ("value", "clz_Torappu_SiracusaData_OptionInfoData"),
        ),
    ),
    "clz_Torappu_SiracusaData_StagePointInfoData": (
        (
            ("stageId", "string"), ("pointId", "string"), ("sortId", "int"), ("isTaskStage", "bool"),
        ),
    ),
    "clz_Torappu_SiracusaData_StoryBriefInfoData": (
        (
            ("storyId", "string"), ("stageId", "string"), ("storyInfo", "string"),
        ),
    ),
    "dict__string__clz_Torappu_SiracusaData_StoryBriefInfoData": (
        (
            ("key", "string"), ("value", "clz_Torappu_SiracusaData_StoryBriefInfoData"),
        ),
    ),
    "clz_Torappu_SiracusaData_OperaInfoData": (
        (
            ("operaId", "string"), ("sortId", "int"), ("operaName", "string"), ("operaSubName", "string"),
            ("operaScore", "string"), ("unlockTime", "long"),
        ),
    ),
    "dict__string__clz_Torappu_SiracusaData_OperaInfoData": (
        (
            ("key", "string"), ("value", "clz_Torappu_SiracusaData_OperaInfoData"),
        ),
    ),
    "clz_Torappu_SiracusaData_OperaCommentInfoData": (
        (
            ("commentId", "string"), ("referenceOperaId", "string"), ("columnIndex", "int"), ("columnSortId", "int"),
            ("commentTitle", "string"), ("score", "string"), ("commentContent", "string"),
            ("commentCharId", "string"),
        ),
    ),
    "dict__string__clz_Torappu_SiracusaData_OperaCommentInfoData": (
        (
            ("key", "string"), ("value", "clz_Torappu_SiracusaData_OperaCommentInfoData"),
        ),
    ),
    "clz_Torappu_SiracusaData_ConstData": (
        (
            ("operaDailyNum", "int"), ("operaAllUnlockTime", "long"), ("defaultFocusArea", "string"),
        ),
    ),
    "clz_Torappu_SiracusaData": (
        (
            ("areaDataMap", "[dict__string__clz_Torappu_SiracusaData_AreaData]"),
            ("pointDataMap", "[dict__string__clz_Torappu_SiracusaData_PointData]"),
            ("charCardMap", "[dict__string__clz_Torappu_SiracusaData_CharCardData]"),
            ("taskRingMap", "[dict__string__clz_Torappu_SiracusaData_TaskRingData]"),
            ("taskInfoMap", "[dict__string__clz_Torappu_SiracusaData_TaskBasicInfoData]"),
            ("battleTaskMap", "[dict__string__clz_Torappu_SiracusaData_BattleTaskData]"),
            ("avgTaskMap", "[dict__string__clz_Torappu_SiracusaData_AVGTaskData]"),
            ("itemInfoMap", "[dict__string__clz_Torappu_SiracusaData_ItemInfoData]"),
            ("itemCardInfoMap", "[dict__string__clz_Torappu_SiracusaData_ItemCardInfoData]"),
            ("navigationInfoMap", "[dict__string__clz_Torappu_SiracusaData_NavigationInfoData]"),
            ("optionInfoMap", "[dict__string__clz_Torappu_SiracusaData_OptionInfoData]"),
            ("stagePointList", "[clz_Torappu_SiracusaData_StagePointInfoData]"),
            ("storyBriefInfoDataMap", "[dict__string__clz_Torappu_SiracusaData_StoryBriefInfoData]"),
            ("operaInfoMap", "[dict__string__clz_Torappu_SiracusaData_OperaInfoData]"),
            ("operaCommentInfoMap", "[dict__string__clz_Torappu_SiracusaData_OperaCommentInfoData]"),
            ("constData", "clz_Torappu_SiracusaData_ConstData"),
        ),
    ),
    "clz_Torappu_GridPosition": (
        (
            ("row", "int"), ("col", "int"),
        ),
    ),
    "clz_Torappu_FireworkData_PlateContent": (
        (
            ("plateContent", "[clz_Torappu_GridPosition]"),
        ),
    ),
    "clz_Torappu_FireworkData_PlateData": (
        (
            ("plateId", "string"), ("sortId", "int"),
            ("directionType", "enum__Torappu_FireworkData_FireworkDirectionType"), ("unlockLevel", "string"),
            ("plateRank", "int"), ("plateContents", "[clz_Torappu_FireworkData_PlateContent]"), ("isCraft", "bool"),
        ),
    ),
    "dict__string__clz_Torappu_FireworkData_PlateData": (
        (
            ("key", "string"), ("value", "clz_Torappu_FireworkData_PlateData"),
        ),
    ),
    "clz_Torappu_FireworkData_AnimalData": (
        (
            ("animalId", "string"), ("sortId", "int"), ("animalName", "string"), ("animalBuffDesc1", "string"),
            ("animalBuffDesc2", "string"), ("unlockLevel", "string"),
            ("type", "enum__Torappu_FireworkData_FireworkType"), ("noneOutlineUnselectIconId", "[string]"),
            ("outlineIconId", "[string]"), ("noneOutlineSelectIconId", "[string]"), ("unlockToast", "string"),
            ("unlockToastIconId", "string"), ("changedToast", "string"), ("fireworkAnimalNameIconId", "string"),
        ),
    ),
    "dict__string__clz_Torappu_FireworkData_AnimalData": (
        (
            ("key", "string"), ("value", "clz_Torappu_FireworkData_AnimalData"),
        ),
    ),
    "clz_Torappu_FireworkData_LevelData": (
        (
            ("levelId", "string"), ("sortId", "int"), ("trapPosX", "int"), ("trapPosY", "int"), ("isSPLevel", "bool"),
        ),
    ),
    "dict__string__clz_Torappu_FireworkData_LevelData": (
        (
            ("key", "string"), ("value", "clz_Torappu_FireworkData_LevelData"),
        ),
    ),
    "clz_Torappu_FireworkData_ConstData": (
        (
            ("maxFireworkNum", "int"), ("maxFireworkPlateRowCount", "int"), ("unlockStageCode", "string"),
            ("dontDisplayFireworkPluginStageList", "[string]"),
        ),
    ),
    "clz_Torappu_FireworkData": (
        (
            ("plateData", "[dict__string__clz_Torappu_FireworkData_PlateData]"),
            ("animalData", "[dict__string__clz_Torappu_FireworkData_AnimalData]"),
            ("levelData", "[dict__string__clz_Torappu_FireworkData_LevelData]"),
            ("constData", "clz_Torappu_FireworkData_ConstData"),
        ),
    ),
    "clz_Torappu_Act1VHalfIdleItemData": (
        (
            ("actId", "string"), ("itemId", "string"), ("itemType", "enum__Torappu_Act1VHalfIdleItemType"),
            ("itemName", "string"), ("sortId", "int"), ("iconId", "string"), ("funcDesc", "string"),
            ("flavorDesc", "string"), ("obtainApproach", "string"), ("showInInventory", "bool"),
        ),
    ),
    "dict__string__clz_Torappu_Act1VHalfIdleItemData": (
        (
            ("key", "string"), ("value", "clz_Torappu_Act1VHalfIdleItemData"),
        ),
    ),
    "clz_Torappu_HalfIdleData": (
        (
            ("itemData", "[dict__string__clz_Torappu_Act1VHalfIdleItemData]"),
        ),
    ),
    "clz_Torappu_ArkNewsData_ArkNewsBuffItemData": (
        (
            ("level", "int"), ("desc", "string"), ("templateTrapId", "string"),
        ),
    ),
    "clz_Torappu_ArkNewsData": (
        (
            ("battleItemLevelDataList", "[clz_Torappu_ArkNewsData_ArkNewsBuffItemData]"),
        ),
    ),
    "clz_Torappu_KVSwitchInfo": (
        (
            ("isDefault", "bool"), ("displayTime", "long"), ("stageId", "string"),
            ("passState", "enum__Torappu_PlayerStageState"),
        ),
    ),
    "dict__string__clz_Torappu_KVSwitchInfo": (
        (
            ("key", "string"), ("value", "clz_Torappu_KVSwitchInfo"),
        ),
    ),
    "clz_Torappu_ActivityKVSwitchData": (
        (
            ("kvSwitchInfo", "[dict__string__clz_Torappu_KVSwitchInfo]"),
        ),
    ),
    "dict__string__clz_Torappu_ActivityKVSwitchData": (
        (
            ("key", "string"), ("value", "clz_Torappu_ActivityKVSwitchData"),
        ),
    ),
    "clz_Torappu_DynEntrySwitchInfo": (
        (
            ("entryId", "string"), ("sortId", "int"), ("stageId", "string"), ("signalId", "string"),
        ),
    ),
    "dict__string__clz_Torappu_DynEntrySwitchInfo": (
        (
            ("key", "string"), ("value", "clz_Torappu_DynEntrySwitchInfo"),
        ),
    ),
    "clz_Torappu_DynEntryAnimationInfo": (
        (
            ("animationId", "string"), ("sortId", "int"), ("isDefaultAnimation", "bool"), ("stageId", "string"),
            ("signalId", "string"),
        ),
    ),
    "dict__string__clz_Torappu_DynEntryAnimationInfo": (
        (
            ("key", "string"), ("value", "clz_Torappu_DynEntryAnimationInfo"),
        ),
    ),
    "clz_Torappu_ActivityDynEntrySwitchData": (
        (
            ("entrySwitchInfo", "[dict__string__clz_Torappu_DynEntrySwitchInfo]"),
            ("randomEntrySwitchInfo", "[dict__string__clz_Torappu_DynEntrySwitchInfo]"),
            ("entryAnimationInfo", "[dict__string__clz_Torappu_DynEntryAnimationInfo]"),
        ),
    ),
    "dict__string__clz_Torappu_ActivityDynEntrySwitchData": (
        (
            ("key", "string"), ("value", "clz_Torappu_ActivityDynEntrySwitchData"),
        ),
    ),
    "clz_Torappu_ActivityTable_ActivityHiddenStageUnlockConditionData": (
        (
            ("unlockStageId", "string"), ("unlockTemplate", "string"), ("unlockParams", "[string]"),
            ("missionStageId", "string"), ("unlockedName", "string"), ("lockedName", "string"),
            ("lockCode", "string"), ("unlockedDes", "string"), ("templateDesc", "string"), ("desc", "string"),
            ("riddle", "string"),
        ),
    ),
    "clz_Torappu_ActivityTable_ActivityHiddenStageData": (
        (
            ("stageId", "string"), ("encodedName", "string"), ("showStageId", "string"), ("rewardDiamond", "bool"),
            ("missions", "[clz_Torappu_ActivityTable_ActivityHiddenStageUnlockConditionData]"),
        ),
    ),
    "clz_Torappu_MissionArchiveVoiceClipData": (
        (
            ("charId", "string"), ("voiceId", "string"), ("index", "int"),
        ),
    ),
    "clz_Torappu_MissionArchiveNodeData": (
        (
            ("nodeId", "string"), ("title", "string"), ("unlockDesc", "string"),
            ("clips", "[clz_Torappu_MissionArchiveVoiceClipData]"),
        ),
    ),
    "clz_Torappu_MissionArchiveData": (
        (
            ("topicId", "string"), ("zones", "[string]"), ("nodes", "[clz_Torappu_MissionArchiveNodeData]"),
            ("hiddenClips", "[clz_Torappu_MissionArchiveVoiceClipData]"), ("unlockDesc", "string"),
        ),
    ),
    "dict__string__clz_Torappu_MissionArchiveData": (
        (
            ("key", "string"), ("value", "clz_Torappu_MissionArchiveData"),
        ),
    ),
    "clz_Torappu_FifthAnnivExploreGroupData": (
        (
            ("id", "string"), ("name", "string"), ("desc", "string"), ("code", "string"), ("iconId", "string"),
            ("initialValues", "[dict__string__int]"),
            ("heritageValueType", "enum__Torappu_FifthAnnivExploreValueType"),
        ),
    ),
    "dict__string__clz_Torappu_FifthAnnivExploreGroupData": (
        (
            ("key", "string"), ("value", "clz_Torappu_FifthAnnivExploreGroupData"),
        ),
    ),
    "clz_Torappu_FifthAnnivExploreStageData": (
        (
            ("id", "string"), ("name", "string"), ("desc", "string"), ("nextStageId", "string"),
            ("eventCount", "int"), ("prevNodeCount", "int"), ("stageNum", "int"), ("stageEventNum", "int"),
            ("stageDisplayNum", "string"), ("stageFailureDescription", "string"),
        ),
    ),
    "dict__string__clz_Torappu_FifthAnnivExploreStageData": (
        (
            ("key", "string"), ("value", "clz_Torappu_FifthAnnivExploreStageData"),
        ),
    ),
    "clz_Torappu_FifthAnnivExploreTargetData": (
        (
            ("id", "string"), ("linkStageId", "string"), ("targetValues", "[dict__string__int]"),
            ("requireEventId", "string"), ("lockedLevelId", "string"), ("isEnd", "bool"), ("name", "string"),
            ("endName", "string"), ("desc", "string"), ("successDesc", "string"), ("successIconId", "string"),
        ),
    ),
    "dict__string__clz_Torappu_FifthAnnivExploreTargetData": (
        (
            ("key", "string"), ("value", "clz_Torappu_FifthAnnivExploreTargetData"),
        ),
    ),
    "clz_Torappu_FifthAnnivExploreEventData": (
        (
            ("id", "string"), ("name", "string"), ("typeName", "string"), ("iconId", "string"), ("desc", "string"),
            ("choiceIds", "[string]"),
        ),
    ),
    "dict__string__clz_Torappu_FifthAnnivExploreEventData": (
        (
            ("key", "string"), ("value", "clz_Torappu_FifthAnnivExploreEventData"),
        ),
    ),
    "clz_Torappu_FifthAnnivExploreEventChoiceData": (
        (
            ("id", "string"), ("eventId", "string"), ("name", "string"), ("desc", "string"),
            ("successDesc", "string"), ("failureDesc", "string"),
        ),
    ),
    "dict__string__clz_Torappu_FifthAnnivExploreEventChoiceData": (
        (
            ("key", "string"), ("value", "clz_Torappu_FifthAnnivExploreEventChoiceData"),
        ),
    ),
    "clz_Torappu_FifthAnnivExploreBroadcastData": (
        (
            ("id", "string"), ("eventCount", "int"), ("stageId", "string"), ("content", "string"),
        ),
    ),
    "dict__string__clz_Torappu_FifthAnnivExploreBroadcastData": (
        (
            ("key", "string"), ("value", "clz_Torappu_FifthAnnivExploreBroadcastData"),
        ),
    ),
    "clz_Torappu_FifthAnnivExploreConst": (
        (
            ("prevRecordNum", "int"), ("maxBoard", "int"), ("valueMin", "int"), ("valueMax", "int"),
            ("targetStuckDesc", "string"), ("stageStuckDesc", "string"), ("missionName", "string"),
            ("missionDesc", "string"), ("choiceValueOrder", "[string]"), ("teamPassTargeDesc", "string"),
            ("teamPassEndDesc", "string"),
        ),
    ),
    "clz_Torappu_FifthAnnivExploreMissionData": (
        (
            ("progressUpLimit", "int"), ("id", "string"), ("sortId", "int"), ("description", "string"),
            ("type", "enum__Torappu_MissionType"), ("itemBgType", "enum__Torappu_MissionItemBgType"),
            ("preMissionIds", "[string]"), ("template", "string"), ("templateType", "string"), ("param", "[string]"),
            ("unlockCondition", "string"), ("unlockParam", "[string]"), ("missionGroup", "string"),
            ("toPage", "string"), ("periodicalPoint", "int"), ("rewards", "[clz_Torappu_MissionDisplayRewards]"),
            ("backImagePath", "string"), ("foldId", "string"), ("haveSubMissionToUnlock", "bool"),
            ("countEndTs", "long"),
        ),
    ),
    "dict__string__clz_Torappu_FifthAnnivExploreMissionData": (
        (
            ("key", "string"), ("value", "clz_Torappu_FifthAnnivExploreMissionData"),
        ),
    ),
    "clz_Torappu_FifthAnnivExploreData": (
        (
            ("exploreGroupData", "[dict__string__clz_Torappu_FifthAnnivExploreGroupData]"),
            ("exploreStageData", "[dict__string__clz_Torappu_FifthAnnivExploreStageData]"),
            ("exploreTargetData", "[dict__string__clz_Torappu_FifthAnnivExploreTargetData]"),
            ("exploreEventData", "[dict__string__clz_Torappu_FifthAnnivExploreEventData]"),
            ("exploreChoiceData", "[dict__string__clz_Torappu_FifthAnnivExploreEventChoiceData]"),
            ("broadcastData", "[dict__string__clz_Torappu_FifthAnnivExploreBroadcastData]"),
            ("exploreConst", "clz_Torappu_FifthAnnivExploreConst"),
            ("missionData", "[dict__string__clz_Torappu_FifthAnnivExploreMissionData]"),
        ),
    ),
    "clz_Torappu_Anniv7thClueGroupData": (
        (
            ("clueGroupId", "string"), ("sortId", "int"), ("clueGroupName", "string"), ("clueGroupSubName", "string"),
            ("clueGroupBg", "string"),
        ),
    ),
    "dict__string__clz_Torappu_Anniv7thClueGroupData": (
        (
            ("key", "string"), ("value", "clz_Torappu_Anniv7thClueGroupData"),
        ),
    ),
    "clz_Torappu_Anniv7thClueData": (
        (
            ("clueId", "string"), ("clueGroupId", "string"), ("sortId", "int"), ("clueLink", "[string]"),
            ("clueName", "string"), ("clueOwner", "string"), ("clueDesc", "string"), ("unlockDesc", "string"),
            ("clueOwnerPic", "string"), ("pageRes", "string"),
        ),
    ),
    "dict__string__clz_Torappu_Anniv7thClueData": (
        (
            ("key", "string"), ("value", "clz_Torappu_Anniv7thClueData"),
        ),
    ),
    "clz_Torappu_Anniv7thClueRewardData": (
        (
            ("clueRecordId", "string"), ("clueRecord", "int"), ("clueRecordDesc", "string"),
            ("rewards", "[clz_Torappu_ItemBundle]"),
        ),
    ),
    "clz_Torappu_Anniv7thDisplayData": (
        (
            ("sortId", "int"), ("charId", "string"), ("voiceId", "string"),
        ),
    ),
    "clz_Torappu_Anniv7thDisplayNodeData": (
        (
            ("nodeType", "enum__Torappu_Anniv7thDisplayNodeType"),
            ("displayData", "[clz_Torappu_Anniv7thDisplayData]"),
        ),
    ),
    "clz_Torappu_Anniv7thClueConstData": (
        (
            ("unlockStageId", "string"), ("unlockToast", "string"),
        ),
    ),
    "clz_Torappu_Anniv7thMainlineData": (
        (
            ("clueGroupData", "[dict__string__clz_Torappu_Anniv7thClueGroupData]"),
            ("clueData", "[dict__string__clz_Torappu_Anniv7thClueData]"),
            ("clueRewardData", "[clz_Torappu_Anniv7thClueRewardData]"),
            ("displayNodeData", "[clz_Torappu_Anniv7thDisplayNodeData]"),
            ("constData", "clz_Torappu_Anniv7thClueConstData"),
        ),
    ),
    "clz_Torappu_AutoChessData_AutoChessVersionInfoData": (
        (
            ("versionId", "string"), ("activityId", "string"), ("enrollId", "string"),
            ("periodType", "enum__Torappu_AutoChessPeriodType"),
            ("contentType", "enum__Torappu_AutoChessContentType"), ("isContentUpdated", "bool"),
            ("isShopUpdated", "bool"), ("seasonName", "string"), ("seasonYear", "string"),
            ("isActivityItemMax", "bool"), ("isActivityTaskMax", "bool"), ("isOffseason", "bool"), ("sortId", "int"),
            ("expireVersion", "int"), ("startTime", "long"), ("endTime", "long"),
        ),
    ),
    "dict__string__clz_Torappu_AutoChessData_AutoChessVersionInfoData": (
        (
            ("key", "string"), ("value", "clz_Torappu_AutoChessData_AutoChessVersionInfoData"),
        ),
    ),
    "clz_Torappu_AutoChessData_AutoChessWarmupScheduleData": (
        (
            ("warmupId", "string"), ("versionId", "string"), ("startTime", "long"), ("endTime", "long"),
            ("isMainPageUsed", "bool"),
        ),
    ),
    "dict__string__clz_Torappu_AutoChessData_AutoChessWarmupScheduleData": (
        (
            ("key", "string"), ("value", "clz_Torappu_AutoChessData_AutoChessWarmupScheduleData"),
        ),
    ),
    "clz_Torappu_AutoChessData_AutoChessStagePageDisplayData": (
        (
            ("displayId", "string"), ("versionId", "string"), ("mainDisappearTime", "long"),
            ("stagePageDisappearTime", "long"),
        ),
    ),
    "dict__string__clz_Torappu_AutoChessData_AutoChessStagePageDisplayData": (
        (
            ("key", "string"), ("value", "clz_Torappu_AutoChessData_AutoChessStagePageDisplayData"),
        ),
    ),
    "clz_Torappu_AutoChessData_AutoChessCultivateRelationData": (
        (
            ("cultivateNum", "int"), ("effectId", "string"), ("evolvePhase", "enum__Torappu_EvolvePhase"),
            ("charLevel", "int"), ("atkPer", "int"), ("defPer", "int"), ("hpPer", "int"),
        ),
    ),
    "clz_Torappu_AutoChessData_AutoChessEffectTypeData": (
        (
            ("description", "string"),
        ),
    ),
    "dict__string__clz_Torappu_AutoChessData_AutoChessEffectTypeData": (
        (
            ("key", "string"), ("value", "clz_Torappu_AutoChessData_AutoChessEffectTypeData"),
        ),
    ),
    "clz_Torappu_AutoChessData_AutoChessEnemyTypeData": (
        (
            ("type", "string"), ("sortId", "int"), ("name", "string"), ("description", "string"), ("icon", "string"),
            ("typeIdentifier", "int"), ("involveRandom", "bool"),
        ),
    ),
    "dict__string__clz_Torappu_AutoChessData_AutoChessEnemyTypeData": (
        (
            ("key", "string"), ("value", "clz_Torappu_AutoChessData_AutoChessEnemyTypeData"),
        ),
    ),
    "clz_Torappu_AutoChessData_AutoChessEnterStepData": (
        (
            ("stepType", "enum__Torappu_AutoChessPrepareStepType"), ("sortId", "int"), ("time", "int"),
            ("hintTime", "int"), ("title", "string"), ("desc", "string"),
        ),
    ),
    "clz_Torappu_AutoChessData_AutoChessShopStateTokenData": (
        (
            ("tokenId", "string"), ("tokenDisplayType", "enum__Torappu_AutoChessShopTokenDisplayType"),
        ),
    ),
    "dict__string__clz_Torappu_AutoChessData_AutoChessShopStateTokenData": (
        (
            ("key", "string"), ("value", "clz_Torappu_AutoChessData_AutoChessShopStateTokenData"),
        ),
    ),
    "clz_Torappu_AutoChessData_AutoChessSkillTriggerData": (
        (
            ("profession", "enum__Torappu_ProfessionCategory"), ("subProfessionId", "string"), ("charId", "string"),
            ("skillIndex", "int"), ("skillTriggerTypes", "[enum__Torappu_AutoChessSkillTriggerType]"),
        ),
    ),
    "clz_Torappu_AutoChessData_AutoChessPrepareStateData": (
        (
            ("effectId", "string"), ("buff", "string"), ("blackBoard", "[clz_Torappu_Blackboard_DataPair]"),
        ),
    ),
    "dict__string__clz_Torappu_AutoChessData_AutoChessPrepareStateData": (
        (
            ("key", "string"), ("value", "clz_Torappu_AutoChessData_AutoChessPrepareStateData"),
        ),
    ),
    "clz_Torappu_AutoChessData_AutoChessGameTipData": (
        (
            ("tip", "string"), ("weight", "int"),
        ),
    ),
    "clz_Torappu_AutoChessData_AutoChessMedalData": (
        (
            ("medalCount", "int"), ("medalIconId", "string"),
        ),
    ),
    "clz_Torappu_AutoChessData_AutoChessTurnInfoData": (
        (
            ("round", "int"), ("normalPhaseTime", "int"), ("isBossTurn", "bool"), ("bossTurnHpReduceTime", "int"),
        ),
    ),
    "dict__int__clz_Torappu_AutoChessData_AutoChessTurnInfoData": (
        (
            ("key", "int"), ("value", "clz_Torappu_AutoChessData_AutoChessTurnInfoData"),
        ),
    ),
    "dict__string__list_dict__int__clz_Torappu_AutoChessData_AutoChessTurnInfoData": (
        (
            ("key", "string"), ("value", "[dict__int__clz_Torappu_AutoChessData_AutoChessTurnInfoData]"),
        ),
    ),
    "clz_Torappu_AutoChessData_AutoChessRoundScoreData": (
        (
            ("round", "int"), ("score", "int"),
        ),
    ),
    "clz_Torappu_AutoChessData_AutoChessBroadcastData": (
        (
            ("id", "string"), ("idCode", "int"), ("desc", "string"), ("priority", "int"), ("commentIcon", "string"),
            ("type", "enum__Torappu_AutoChessBroadcastType"), ("paramList", "[string]"),
        ),
    ),
    "clz_Torappu_AutoChessData_AutoChessBossDamageStatsStyleData": (
        (
            ("damageThreshold", "int"), ("styleStatusId", "string"),
        ),
    ),
    "clz_Torappu_AutoChessData_AutoChessConstData": (
        (
            ("pingConds", "[clz_Torappu_PingCond]"), ("matchingTipRotateInterval", "float"),
            ("minReplacedEnemyCount", "int"), ("maxReplacedEnemyCount", "int"), ("templateEnemyNormal", "string"),
            ("templateEnemyElite", "string"), ("templateEnemySpecial", "string"),
            ("templateEnemyNormalFly", "string"), ("templateEnemyEliteFly", "string"),
            ("templateEnemySpecialFly", "string"), ("templateEnemyToken", "string"),
            ("templateEnemyTokenFly", "string"), ("maxLevelCnt", "int"), ("specialEnemyNum", "int"),
            ("specialEnemyNumSingle", "int"), ("enemyTypeIdentifierToFillRandom", "int"),
            ("enemyMaxHpFactor", "float"), ("enemyAtkFactor", "float"), ("enemyDefFactor", "float"),
            ("enemyMagicResistanceFactor", "float"), ("specialPhaseStayTime", "int"), ("hintTimeSpecialPhase", "int"),
            ("hintTimeNormalPhase", "int"), ("hintTimeFightPhase", "int"), ("invitationSendCd", "int"),
            ("discountColor", "string"), ("premiumColor", "string"), ("normalColor", "string"),
            ("reportMaxNum", "int"), ("chatCD", "float"), ("chatTime", "float"), ("broadcastBeginDelay", "float"),
            ("noMoneyTipsBand", "[string]"), ("noSkillTipsBand", "[string]"), ("bossTrailerStartRound", "int"),
            ("singleClosureStayTime", "float"), ("matchTimeMax", "float"), ("enemyDataLevelId", "string"),
            ("playerAvatarWinStreakThresholds", "[int]"), ("playerAvatarBossDamageThresholds", "[float]"),
            ("bossDamageStatsShowDelayTime", "float"),
        ),
    ),
    "clz_Torappu_AutoChessSkinTimeLimitInfo": (
        (
            ("limitId", "string"), ("id", "string"), ("availStartTime", "long"), ("availEndTime", "long"),
        ),
    ),
    "dict__string__clz_Torappu_AutoChessSkinTimeLimitInfo": (
        (
            ("key", "string"), ("value", "clz_Torappu_AutoChessSkinTimeLimitInfo"),
        ),
    ),
    "clz_Torappu_AutoChessSkinData": (
        (
            ("id", "string"), ("name", "string"), ("type", "enum__Torappu_AutoChessSkinType"),
            ("skinTrapId", "string"), ("rarity", "enum__Torappu_ItemRarity"), ("sortId", "int"),
            ("isTimeLimit", "bool"), ("thumbnailPicId", "string"), ("previewPicId", "string"),
            ("backgroundPreviewPicId", "string"), ("voicePackType", "enum__Torappu_AutoChessSkinVoicePackType"),
            ("voiceCv", "string"), ("skinStartTime", "long"), ("skinDesc", "string"), ("usageDesc", "string"),
            ("skinApproach", "string"),
            ("timeLimitInfoList", "[dict__string__clz_Torappu_AutoChessSkinTimeLimitInfo]"),
        ),
    ),
    "dict__string__clz_Torappu_AutoChessSkinData": (
        (
            ("key", "string"), ("value", "clz_Torappu_AutoChessSkinData"),
        ),
    ),
    "clz_Torappu_AutoChessSkinColorData": (
        (
            ("autochessSkinId", "string"), ("garrisonIconColor1", "string"), ("garrisonIconColor2", "string"),
            ("garrisonIconColor3", "string"), ("bondColor", "string"), ("bondIconColor", "string"),
            ("chessNameColor", "string"), ("saleColor1", "string"), ("saleColor2", "string"),
            ("destroyColor1", "string"), ("destroyColor2", "string"), ("countdownHintColor", "string"),
            ("obIconColor", "string"), ("skinDarkColor", "string"), ("skinLightColor", "string"),
        ),
    ),
    "dict__string__clz_Torappu_AutoChessSkinColorData": (
        (
            ("key", "string"), ("value", "clz_Torappu_AutoChessSkinColorData"),
        ),
    ),
    "clz_Torappu_AutoChessSkinVoiceTriggerData": (
        (
            ("trigger", "enum__Torappu_CharWordShowType"), ("probability", "float"), ("cd", "int"),
            ("priority", "int"),
        ),
    ),
    "dict__string__clz_Torappu_AutoChessSkinVoiceTriggerData": (
        (
            ("key", "string"), ("value", "clz_Torappu_AutoChessSkinVoiceTriggerData"),
        ),
    ),
    "clz_Torappu_AutoChessSkinEffectPreviewData": (
        (
            ("effectId", "string"), ("sortId", "int"), ("title", "string"), ("iconId", "string"), ("desc", "string"),
        ),
    ),
    "dict__string__list_clz_Torappu_AutoChessSkinEffectPreviewData": (
        (
            ("key", "string"), ("value", "[clz_Torappu_AutoChessSkinEffectPreviewData]"),
        ),
    ),
    "clz_Torappu_AutoChessSkinSoundPreviewData": (
        (
            ("soundId", "string"), ("sortId", "int"), ("title", "string"), ("voiceUse", "string"),
            ("voiceId", "string"), ("placeType", "enum__Torappu_CharWordShowType"), ("sfxModule", "string"),
            ("sfxPlaySignal", "string"), ("sfxSubSignal", "string"),
        ),
    ),
    "dict__string__list_clz_Torappu_AutoChessSkinSoundPreviewData": (
        (
            ("key", "string"), ("value", "[clz_Torappu_AutoChessSkinSoundPreviewData]"),
        ),
    ),
    "dict__string__list_dict__string__string": (
        (
            ("key", "string"), ("value", "[dict__string__string]"),
        ),
    ),
    "clz_Torappu_AutoChessSkinConsts": (
        (
            ("defaultAutoChessSkinId", "string"),
        ),
    ),
    "clz_Torappu_OffseasonConstData": (
        (
            ("offSeasonBandFrequency", "int"),
        ),
    ),
    "clz_Torappu_OffseasonData": (
        (
            ("offseasonId", "string"), ("versionId", "string"),
            ("offseasonConstData", "clz_Torappu_OffseasonConstData"),
        ),
    ),
    "dict__string__clz_Torappu_OffseasonData": (
        (
            ("key", "string"), ("value", "clz_Torappu_OffseasonData"),
        ),
    ),
    "dict__string__list_dict__string__clz_Torappu_OffseasonData": (
        (
            ("key", "string"), ("value", "[dict__string__clz_Torappu_OffseasonData]"),
        ),
    ),
    "clz_Torappu_AutoChessData": (
        (
            ("versionInfoDict", "[dict__string__clz_Torappu_AutoChessData_AutoChessVersionInfoData]"),
            ("warmupScheduleDict", "[dict__string__clz_Torappu_AutoChessData_AutoChessWarmupScheduleData]"),
            ("stagePageDisplayDict", "[dict__string__clz_Torappu_AutoChessData_AutoChessStagePageDisplayData]"),
            ("bandDataDict", "[dict__string__clz_Torappu_AutoChessData_AutoChessBandData]"),
            ("cultivateEffectList", "[clz_Torappu_AutoChessData_AutoChessCultivateRelationData]"),
            ("effectTypeDataDict", "[dict__string__clz_Torappu_AutoChessData_AutoChessEffectTypeData]"),
            ("bondInfoDict", "[dict__string__clz_Torappu_AutoChessData_AutoChessBondInfoData]"),
            ("bossInfoDict", "[dict__string__clz_Torappu_AutoChessData_AutoChessBossInfoData]"),
            ("enemyTypeDatas", "[dict__string__clz_Torappu_AutoChessData_AutoChessEnemyTypeData]"),
            ("enterStepList", "[clz_Torappu_AutoChessData_AutoChessEnterStepData]"),
            ("shopStateTokenDict", "[dict__string__clz_Torappu_AutoChessData_AutoChessShopStateTokenData]"),
            ("skillTriggerDataList", "[clz_Torappu_AutoChessData_AutoChessSkillTriggerData]"),
            ("skillRangeDict", "[dict__string__string]"),
            ("prepareStateDict", "[dict__string__clz_Torappu_AutoChessData_AutoChessPrepareStateData]"),
            ("randomEnemyAttributeDict", "[dict__string__clz_Torappu_AutoChessData_AutoChessRandomEnemyAttributeData]"),
            ("enabledEmoticonThemeIdList", "[string]"),
            ("gameTipsList", "[clz_Torappu_AutoChessData_AutoChessGameTipData]"),
            ("prizeShopRelationDict", "[dict__string__string]"),
            ("medalDataList", "[clz_Torappu_AutoChessData_AutoChessMedalData]"),
            ("turnInfoDataDict", "[dict__string__list_dict__int__clz_Torappu_AutoChessData_AutoChessTurnInfoData]"),
            ("roundScoreDataList", "[clz_Torappu_AutoChessData_AutoChessRoundScoreData]"),
            ("reportPlayerDataList", "[clz_Torappu_CommonReportPlayerData]"),
            ("broadcastList", "[clz_Torappu_AutoChessData_AutoChessBroadcastData]"),
            ("bossDamageStatsStyleList", "[clz_Torappu_AutoChessData_AutoChessBossDamageStatsStyleData]"),
            ("constData", "clz_Torappu_AutoChessData_AutoChessConstData"),
            ("skinDataDict", "[dict__string__clz_Torappu_AutoChessSkinData]"),
            ("skinColorDataDict", "[dict__string__clz_Torappu_AutoChessSkinColorData]"),
            ("skinVoiceTriggerDataDict", "[dict__string__clz_Torappu_AutoChessSkinVoiceTriggerData]"),
            ("skinEffectPreviewDict", "[dict__string__list_clz_Torappu_AutoChessSkinEffectPreviewData]"),
            ("skinSoundPreviewDict", "[dict__string__list_clz_Torappu_AutoChessSkinSoundPreviewData]"),
            ("skinVoiceAnimDict", "[dict__string__list_dict__string__string]"),
            ("skinConsts", "clz_Torappu_AutoChessSkinConsts"),
            ("offseasonDataDict", "[dict__string__list_dict__string__clz_Torappu_OffseasonData]"),
            ("permShopId", "string"),
        ),
    ),
    "clz_Torappu_ActArkHubItemData": (
        (
            ("itemId", "string"), ("itemNumId", "int"), ("itemType", "enum__Torappu_ActArkHubItemType"),
            ("itemName", "string"), ("itemUsage", "string"), ("itemDesc", "string"), ("obtainApproach", "string"),
            ("stackLimit", "int"), ("maxEffectCount", "int"), ("rarity", "enum__Torappu_ItemRarity"),
            ("itemSortId", "int"), ("isUsable", "bool"), ("isShow", "bool"), ("accumulateDesc", "string"),
        ),
    ),
    "dict__string__clz_Torappu_ActArkHubItemData": (
        (
            ("key", "string"), ("value", "clz_Torappu_ActArkHubItemData"),
        ),
    ),
    "clz_Torappu_ArkhubData": (
        (
            ("itemData", "[dict__string__clz_Torappu_ActArkHubItemData]"),
        ),
    ),
    "clz_Torappu_ActivityTable_TemplateTrapData": (
        (
            ("trapId", "string"), ("sortId", "int"), ("trapName", "string"), ("trapDesc", "string"),
            ("trapText", "string"), ("trapIcon1", "string"), ("trapIcon2", "string"), ("trapTaskId", "string"),
            ("trapUnlockDesc", "string"), ("trapBuffId", "string"), ("availableCount", "int"),
        ),
    ),
    "dict__string__clz_Torappu_ActivityTable_TemplateTrapData": (
        (
            ("key", "string"), ("value", "clz_Torappu_ActivityTable_TemplateTrapData"),
        ),
    ),
    "clz_Torappu_ActivityTable_ActivityTrapConstData": (
        (
            ("stageUnlockTrapDesc", "string"), ("trapMaximum", "int"), ("stageCanNotUseTrap", "[string]"),
            ("mustSelectTrap", "bool"), ("systemUnlockToast", "string"), ("squadSaveSuccessToast", "string"),
            ("lockedToast", "string"), ("showBtnBack", "bool"), ("useSpecialToast", "bool"),
        ),
    ),
    "clz_Torappu_ActivityTable_ActivityTrapsData": (
        (
            ("templateTraps", "[dict__string__clz_Torappu_ActivityTable_TemplateTrapData]"),
            ("trapConstData", "clz_Torappu_ActivityTable_ActivityTrapConstData"),
        ),
    ),
    "dict__string__clz_Torappu_ActivityTable_ActivityTrapsData": (
        (
            ("key", "string"), ("value", "clz_Torappu_ActivityTable_ActivityTrapsData"),
        ),
    ),
    "clz_Torappu_ActivityTable_TrapMissionData": (
        (
            ("id", "string"), ("description", "string"), ("type", "enum__Torappu_MissionType"),
            ("rewards", "[clz_Torappu_MissionDisplayRewards]"),
        ),
    ),
    "dict__string__clz_Torappu_ActivityTable_TrapMissionData": (
        (
            ("key", "string"), ("value", "clz_Torappu_ActivityTable_TrapMissionData"),
        ),
    ),
    "clz_Torappu_ActivityTable_ActivityTrapMissionsData": (
        (
            ("trapMissions", "[dict__string__clz_Torappu_ActivityTable_TrapMissionData]"),
        ),
    ),
    "dict__string__clz_Torappu_ActivityTable_ActivityTrapMissionsData": (
        (
            ("key", "string"), ("value", "clz_Torappu_ActivityTable_ActivityTrapMissionsData"),
        ),
    ),
    "clz_Torappu_TemplateMissionStyleData": (
        (
            ("isMissionBgCustomType", "bool"), ("bigRewardType", "enum__Torappu_TemplateMissionBigRewardType"),
            ("bigRewardParamList", "[string]"), ("isMissionListCommonType", "bool"),
            ("isMissionItemCommonType", "bool"), ("missionItemMainColor", "string"),
            ("isMissionItemCompleteUseMainColor", "bool"), ("missionItemCompleteColor", "string"),
            ("isMissionRewardItemCommonType", "bool"), ("isClaimAllBtnCommonType", "bool"),
            ("claimAllBtnMainColor", "string"), ("claimAllBtnTips", "string"),
            ("titleType", "enum__Torappu_TemplateMissionTitleType"),
            ("coinType", "enum__Torappu_TemplateMissionCoinInfoType"), ("coinBackColor", "string"),
        ),
    ),
    "dict__string__clz_Torappu_TemplateMissionStyleData": (
        (
            ("key", "string"), ("value", "clz_Torappu_TemplateMissionStyleData"),
        ),
    ),
    "clz_Torappu_CrossDayTrackData": (
        (
            ("updateEndTs", "long"), ("id", "string"),
        ),
    ),
    "dict__string__clz_Torappu_CrossDayTrackData": (
        (
            ("key", "string"), ("value", "clz_Torappu_CrossDayTrackData"),
        ),
    ),
    "clz_Torappu_CrossDayTrackTypeData": (
        (
            ("type", "string"), ("startTs", "long"), ("expireTs", "long"),
            ("dataDict", "[dict__string__clz_Torappu_CrossDayTrackData]"),
        ),
    ),
    "dict__string__clz_Torappu_CrossDayTrackTypeData": (
        (
            ("key", "string"), ("value", "clz_Torappu_CrossDayTrackTypeData"),
        ),
    ),
    "clz_Torappu_StoryReadTipsData": (
        (
            ("key", "string"), ("picId", "string"), ("mainText", "string"), ("confirmText", "string"),
            ("isAll", "bool"), ("stageIdList", "[string]"),
        ),
    ),
    "dict__string__clz_Torappu_StoryReadTipsData": (
        (
            ("key", "string"), ("value", "clz_Torappu_StoryReadTipsData"),
        ),
    ),
    "clz_Torappu_ActivityTable": (
        (
            ("basicInfo", "[dict__string__clz_Torappu_ActivityTable_BasicData]"),
            ("homeActConfig", "[dict__string__clz_Torappu_ActivityTable_HomeActivityConfig]"),
            ("zoneToActivity", "[dict__string__string]"), ("actTimeTrackPoint", "[dict__string__long]"),
            ("missionData", "[clz_Torappu_MissionData]"), ("missionGroup", "[clz_Torappu_MissionGroup]"),
            ("replicateMissions", "[dict__string__string]"),
            ("activity", "clz_Torappu_ActivityTable_ActivityDetailTable"),
            ("extraData", "clz_Torappu_ActivityTable_ActivityExtraData"),
            ("activityItems", "[dict__string__list_string]"), ("syncPoints", "[dict__string__list_long]"),
            ("dynActs", "[dict__string__hg__internal__JObject]"),
            ("stageRewardsData", "[dict__string__clz_Torappu_ActivityStageRewardData]"),
            ("actThemes", "[clz_Torappu_ActivityThemeData]"), ("actFunData", "clz_Torappu_AprilFoolTable"),
            ("carData", "clz_Torappu_CartData"), ("siracusaData", "clz_Torappu_SiracusaData"),
            ("fireworkData", "clz_Torappu_FireworkData"), ("halfIdleData", "clz_Torappu_HalfIdleData"),
            ("arkNewsData", "clz_Torappu_ArkNewsData"),
            ("kvSwitchData", "[dict__string__clz_Torappu_ActivityKVSwitchData]"),
            ("dynEntrySwitchData", "[dict__string__clz_Torappu_ActivityDynEntrySwitchData]"),
            ("hiddenStageData", "[clz_Torappu_ActivityTable_ActivityHiddenStageData]"),
            ("missionArchives", "[dict__string__clz_Torappu_MissionArchiveData]"),
            ("fifthAnnivExploreData", "clz_Torappu_FifthAnnivExploreData"),
            ("anniv7thData", "clz_Torappu_Anniv7thMainlineData"), ("autoChessData", "clz_Torappu_AutoChessData"),
            ("arkhubData", "clz_Torappu_ArkhubData"), ("stringRes", "[dict__string__list_dict__string__string]"),
            ("activityTraps", "[dict__string__clz_Torappu_ActivityTable_ActivityTrapsData]"),
            ("activityTrapMissions", "[dict__string__clz_Torappu_ActivityTable_ActivityTrapMissionsData]"),
            ("trapRuneDataDict", "[dict__string__clz_Torappu_RuneTable_PackedRuneData]"),
            ("activityTemplateMissionStyles", "[dict__string__clz_Torappu_TemplateMissionStyleData]"),
            ("activityCrossDayTrackTypeDataDict", "[dict__string__clz_Torappu_CrossDayTrackTypeData]"),
            ("activityCrossDayTrackTypeMap", "[dict__string__list_string]"),
            ("activityStoryReadTipsDatas", "[dict__string__clz_Torappu_StoryReadTipsData]"),
            ("stagesForcePlayActEntryOnFirstRead", "[dict__string__list_string]"),
        ),
    ),
    "clz_Torappu_StageData_ExtraConditionDesc": (
        (
            ("index", "int"), ("template", "string"), ("unlockParam", "[string]"),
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
    "clz_Torappu_RuneStageGroupData_RuneStageInst": (
        (
            ("stageId", "string"), ("activePackedRuneIds", "[string]"),
        ),
    ),
    "clz_Torappu_RuneStageGroupData": (
        (
            ("groupId", "string"), ("activeRuneStages", "[clz_Torappu_RuneStageGroupData_RuneStageInst]"),
            ("startTs", "long"), ("endTs", "long"),
        ),
    ),
    "dict__string__clz_Torappu_RuneStageGroupData": (
        (
            ("key", "string"), ("value", "clz_Torappu_RuneStageGroupData"),
        ),
    ),
    "clz_Torappu_MapThemeData": (
        (
            ("themeId", "string"), ("unitColor", "string"), ("buildableColor", "string"), ("themeType", "string"),
            ("trapTintColor", "string"), ("emissionColor", "string"), ("highlandBuildableColor", "string"),
            ("highlandEmissionColor", "string"),
        ),
    ),
    "dict__string__clz_Torappu_MapThemeData": (
        (
            ("key", "string"), ("value", "clz_Torappu_MapThemeData"),
        ),
    ),
    "clz_Torappu_TileAppendInfo": (
        (
            ("tileKey", "string"), ("name", "string"), ("description", "string"), ("isFunctional", "bool"),
        ),
    ),
    "dict__string__clz_Torappu_TileAppendInfo": (
        (
            ("key", "string"), ("value", "clz_Torappu_TileAppendInfo"),
        ),
    ),
    "clz_Torappu_WeeklyForceOpenTable": (
        (
            ("id", "string"), ("startTime", "long"), ("endTime", "long"), ("forceOpenList", "[string]"),
        ),
    ),
    "dict__string__clz_Torappu_WeeklyForceOpenTable": (
        (
            ("key", "string"), ("value", "clz_Torappu_WeeklyForceOpenTable"),
        ),
    ),
    "clz_Torappu_TimelyDropTimeInfo": (
        (
            ("startTs", "long"), ("endTs", "long"), ("stagePic", "string"), ("dropPicId", "string"),
            ("stageUnlock", "string"), ("entranceDownPicId", "string"), ("entranceUpPicId", "string"),
            ("timelyGroupId", "string"), ("weeklyPicId", "string"), ("isReplace", "bool"),
            ("apSupplyOutOfDateDict", "[dict__string__long]"),
        ),
    ),
    "dict__string__clz_Torappu_TimelyDropTimeInfo": (
        (
            ("key", "string"), ("value", "clz_Torappu_TimelyDropTimeInfo"),
        ),
    ),
    "clz_Torappu_OverrideDropInfo": (
        (
            ("itemId", "string"), ("startTs", "long"), ("endTs", "long"), ("zoneRange", "string"), ("times", "int"),
            ("name", "string"), ("egName", "string"), ("desc1", "string"), ("desc2", "string"), ("desc3", "string"),
            ("dropTag", "string"), ("dropTypeDesc", "string"),
            ("dropInfo", "[dict__string__clz_Torappu_StageData_StageDropInfo]"),
        ),
    ),
    "dict__string__clz_Torappu_OverrideDropInfo": (
        (
            ("key", "string"), ("value", "clz_Torappu_OverrideDropInfo"),
        ),
    ),
    "dict__string__list_clz_Torappu_StageData_ConditionDesc": (
        (
            ("key", "string"), ("value", "[clz_Torappu_StageData_ConditionDesc]"),
        ),
    ),
    "clz_Torappu_OverrideUnlockInfo": (
        (
            ("groupId", "string"), ("startTime", "long"), ("endTime", "long"),
            ("unlockDict", "[dict__string__list_clz_Torappu_StageData_ConditionDesc]"),
        ),
    ),
    "dict__string__clz_Torappu_OverrideUnlockInfo": (
        (
            ("key", "string"), ("value", "clz_Torappu_OverrideUnlockInfo"),
        ),
    ),
    "clz_Torappu_TimelyDropInfo": (
        (
            ("dropInfo", "[dict__string__clz_Torappu_StageData_StageDropInfo]"),
        ),
    ),
    "dict__string__clz_Torappu_TimelyDropInfo": (
        (
            ("key", "string"), ("value", "clz_Torappu_TimelyDropInfo"),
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
    "clz_Torappu_StageFogInfo": (
        (
            ("lockId", "string"), ("fogType", "enum__Torappu_FogType"),
            ("stageButtonInFogRenderType", "enum__Torappu_StageButtonInFogRenderType"), ("stageId", "string"),
            ("lockName", "string"), ("lockDesc", "string"), ("unlockItemId", "string"),
            ("unlockItemType", "enum__Torappu_ItemType"), ("unlockItemNum", "int"), ("preposedStageId", "string"),
            ("preposedLockId", "string"),
        ),
    ),
    "dict__string__clz_Torappu_StageFogInfo": (
        (
            ("key", "string"), ("value", "clz_Torappu_StageFogInfo"),
        ),
    ),
    "clz_Torappu_StageStartCond_RequireChar": (
        (
            ("charId", "string"), ("evolvePhase", "enum__Torappu_EvolvePhase"),
        ),
    ),
    "clz_Torappu_StageStartCond": (
        (
            ("requireChars", "[clz_Torappu_StageStartCond_RequireChar]"), ("excludeAssists", "[string]"),
            ("isNotPass", "bool"),
        ),
    ),
    "dict__string__clz_Torappu_StageStartCond": (
        (
            ("key", "string"), ("value", "clz_Torappu_StageStartCond"),
        ),
    ),
    "clz_Torappu_StageDiffGroupTable": (
        (
            ("normalId", "string"), ("toughId", "string"), ("easyId", "string"),
        ),
    ),
    "dict__string__clz_Torappu_StageDiffGroupTable": (
        (
            ("key", "string"), ("value", "clz_Torappu_StageDiffGroupTable"),
        ),
    ),
    "clz_Torappu_StoryStageShowGroup": (
        (
            ("displayRecordId", "string"), ("stageId", "string"), ("accordingStageId", "string"),
            ("diffGroup", "enum__Torappu_StageDiffGroup"),
        ),
    ),
    "dict__enum__Torappu_StageDiffGroup__clz_Torappu_StoryStageShowGroup": (
        (
            ("key", "enum__Torappu_StageDiffGroup"), ("value", "clz_Torappu_StoryStageShowGroup"),
        ),
    ),
    "dict__string__list_dict__enum__Torappu_StageDiffGroup__clz_Torappu_StoryStageShowGroup": (
        (
            ("key", "string"), ("value", "[dict__enum__Torappu_StageDiffGroup__clz_Torappu_StoryStageShowGroup]"),
        ),
    ),
    "clz_Torappu_SpecialBattleFinishStageData": (
        (
            ("stageId", "string"), ("skipAccomplishPerform", "bool"),
        ),
    ),
    "dict__string__clz_Torappu_SpecialBattleFinishStageData": (
        (
            ("key", "string"), ("value", "clz_Torappu_SpecialBattleFinishStageData"),
        ),
    ),
    "clz_Torappu_RecordRewardServerData": (
        (
            ("stageId", "string"), ("rewards", "[clz_Torappu_ItemBundle]"),
        ),
    ),
    "dict__string__clz_Torappu_RecordRewardServerData": (
        (
            ("key", "string"), ("value", "clz_Torappu_RecordRewardServerData"),
        ),
    ),
    "clz_Torappu_ApProtectZoneInfo_TimeRange": (
        (
            ("startTs", "long"), ("endTs", "long"),
        ),
    ),
    "clz_Torappu_ApProtectZoneInfo": (
        (
            ("zoneId", "string"), ("timeRanges", "[clz_Torappu_ApProtectZoneInfo_TimeRange]"),
        ),
    ),
    "dict__string__clz_Torappu_ApProtectZoneInfo": (
        (
            ("key", "string"), ("value", "clz_Torappu_ApProtectZoneInfo"),
        ),
    ),
    "clz_Torappu_ActCustomStageData": (
        (
            ("overrideGameMode", "enum__Torappu_OverrideGameMode"),
        ),
    ),
    "dict__string__clz_Torappu_ActCustomStageData": (
        (
            ("key", "string"), ("value", "clz_Torappu_ActCustomStageData"),
        ),
    ),
    "clz_Torappu_StorylineMainlineSplitData": (
        (
            ("iconId", "string"), ("subName", "string"),
        ),
    ),
    "clz_Torappu_StorylineLocationData": (
        (
            ("locationId", "string"), ("locationType", "enum__Torappu_StorylineLocationType"), ("sortId", "int"),
            ("startTime", "long"), ("presentStageId", "string"), ("unlockStageId", "string"),
            ("relevantStorySetId", "string"), ("mainlineSplitData", "clz_Torappu_StorylineMainlineSplitData"),
        ),
    ),
    "dict__string__clz_Torappu_StorylineLocationData": (
        (
            ("key", "string"), ("value", "clz_Torappu_StorylineLocationData"),
        ),
    ),
    "clz_Torappu_StorylineData": (
        (
            ("storylineId", "string"), ("storylineType", "enum__Torappu_StorylineType"), ("sortId", "int"),
            ("storylineName", "string"), ("storylineIconId", "string"), ("storylineLogoId", "string"),
            ("backgroundId", "string"), ("hasVideoToPlay", "bool"), ("startTs", "long"),
            ("locations", "[dict__string__clz_Torappu_StorylineLocationData]"),
        ),
    ),
    "dict__string__clz_Torappu_StorylineData": (
        (
            ("key", "string"), ("value", "clz_Torappu_StorylineData"),
        ),
    ),
    "clz_Torappu_StorylineMainlineData": (
        (
            ("zoneId", "string"), ("retroId", "string"), ("decoImageId", "string"), ("desc", "string"),
            ("backgroundId", "string"), ("tags", "[string]"),
        ),
    ),
    "clz_Torappu_StorylineSSData": (
        (
            ("desc", "string"), ("backgroundId", "string"), ("tags", "[string]"), ("reopenActivityId", "string"),
            ("retroActivityId", "string"), ("isRecommended", "bool"), ("recommendHideStageId", "string"),
            ("overrideStageList", "[string]"),
        ),
    ),
    "clz_Torappu_StorylineCollectData": (
        (
            ("desc", "string"), ("backgroundId", "string"),
        ),
    ),
    "clz_Torappu_StorylineStorySetData": (
        (
            ("storySetId", "string"), ("storySetType", "enum__Torappu_StorylineStorySetType"), ("sortByYear", "int"),
            ("sortWithinYear", "int"), ("kvImageId", "string"), ("titleImageId", "string"),
            ("haveVideoToPlay", "bool"), ("backgroundId", "string"), ("gameMusicId", "string"),
            ("coreRewardType", "enum__Torappu_ItemType"), ("coreRewardId", "string"),
            ("relevantActivityId", "string"), ("mainlineData", "clz_Torappu_StorylineMainlineData"),
            ("ssData", "clz_Torappu_StorylineSSData"), ("collectData", "clz_Torappu_StorylineCollectData"),
        ),
    ),
    "dict__string__clz_Torappu_StorylineStorySetData": (
        (
            ("key", "string"), ("value", "clz_Torappu_StorylineStorySetData"),
        ),
    ),
    "clz_Torappu_StorylineTagData": (
        (
            ("tagId", "string"), ("sortId", "int"), ("tagDesc", "string"), ("textColor", "string"),
            ("bkgColor", "string"),
        ),
    ),
    "dict__string__clz_Torappu_StorylineTagData": (
        (
            ("key", "string"), ("value", "clz_Torappu_StorylineTagData"),
        ),
    ),
    "clz_Torappu_StorylineConstData": (
        (
            ("recommendHideGuideGroupId", "[string]"), ("tutorialSelectStorylineId", "string"),
            ("mainlineStorylineId", "string"),
        ),
    ),
    "clz_Torappu_CGGalleryDisplayData": (
        (
            ("displayId", "string"), ("cgList", "[string]"), ("cgSource", "enum__Torappu_CGGalleryCGSource"),
            ("displayName", "string"), ("displayDesc", "string"), ("storySetId", "string"), ("sortId", "int"),
            ("relatedStoryId", "string"), ("relatedStageId", "string"),
        ),
    ),
    "dict__string__clz_Torappu_CGGalleryDisplayData": (
        (
            ("key", "string"), ("value", "clz_Torappu_CGGalleryDisplayData"),
        ),
    ),
    "clz_Torappu_CGGalleryGroupData": (
        (
            ("storySetId", "string"), ("storylineId", "string"), ("locationId", "string"), ("displays", "[string]"),
        ),
    ),
    "dict__string__clz_Torappu_CGGalleryGroupData": (
        (
            ("key", "string"), ("value", "clz_Torappu_CGGalleryGroupData"),
        ),
    ),
    "clz_Torappu_CGGalleryCGCompositeData": (
        (
            ("cgId", "string"), ("width", "int"), ("height", "int"),
        ),
    ),
    "clz_Torappu_CGGalleryCGData": (
        (
            ("cgId", "string"), ("sortId", "int"), ("compositeType", "enum__Torappu_CGGalleryCGCompositeType"),
            ("compositeList", "[clz_Torappu_CGGalleryCGCompositeData]"), ("storySetId", "string"),
        ),
    ),
    "dict__string__clz_Torappu_CGGalleryCGData": (
        (
            ("key", "string"), ("value", "clz_Torappu_CGGalleryCGData"),
        ),
    ),
    "clz_Torappu_SixStarRuneData": (
        (
            ("runeId", "string"), ("runeDesc", "string"), ("runeKey", "string"),
        ),
    ),
    "dict__string__clz_Torappu_SixStarRuneData": (
        (
            ("key", "string"), ("value", "clz_Torappu_SixStarRuneData"),
        ),
    ),
    "clz_Torappu_SixStarMilestoneItemData": (
        (
            ("id", "string"), ("sortId", "int"), ("nodePoint", "int"),
            ("rewardType", "enum__Torappu_SixStarMilestoneRewardType"), ("unlockStageFog", "string"),
            ("unlockStageId", "string"), ("unlockStageName", "string"), ("rewardList", "[clz_Torappu_ItemBundle]"),
        ),
    ),
    "clz_Torappu_SixStarMilestoneGroupData": (
        (
            ("groupId", "string"), ("stageIdList", "[string]"),
            ("milestoneDataList", "[clz_Torappu_SixStarMilestoneItemData]"),
        ),
    ),
    "dict__string__clz_Torappu_SixStarMilestoneGroupData": (
        (
            ("key", "string"), ("value", "clz_Torappu_SixStarMilestoneGroupData"),
        ),
    ),
    "clz_Torappu_SixStarLinkedStageCompatibleInfo": (
        (
            ("stageId", "string"), ("apCost", "int"), ("apFailReturn", "int"),
            ("dropType", "enum__Torappu_SixStarStageCompatibleDropType"),
        ),
    ),
    "dict__string__clz_Torappu_SixStarLinkedStageCompatibleInfo": (
        (
            ("key", "string"), ("value", "clz_Torappu_SixStarLinkedStageCompatibleInfo"),
        ),
    ),
    "clz_Torappu_ConditionalDropInfo": (
        (
            ("template", "string"), ("param", "[string]"), ("countLimit", "int"),
        ),
    ),
    "dict__string__clz_Torappu_ConditionalDropInfo": (
        (
            ("key", "string"), ("value", "clz_Torappu_ConditionalDropInfo"),
        ),
    ),
    "clz_Torappu_StageTable": (
        (
            ("stages", "[dict__string__clz_Torappu_StageData]"),
            ("runeStageGroups", "[dict__string__clz_Torappu_RuneStageGroupData]"),
            ("mapThemes", "[dict__string__clz_Torappu_MapThemeData]"),
            ("tileInfo", "[dict__string__clz_Torappu_TileAppendInfo]"),
            ("forceOpenTable", "[dict__string__clz_Torappu_WeeklyForceOpenTable]"),
            ("timelyStageDropInfo", "[dict__string__clz_Torappu_TimelyDropTimeInfo]"),
            ("overrideDropInfo", "[dict__string__clz_Torappu_OverrideDropInfo]"),
            ("overrideUnlockInfo", "[dict__string__clz_Torappu_OverrideUnlockInfo]"),
            ("timelyTable", "[dict__string__clz_Torappu_TimelyDropInfo]"),
            ("stageValidInfo", "[dict__string__clz_Torappu_StageValidInfo]"),
            ("stageFogInfo", "[dict__string__clz_Torappu_StageFogInfo]"),
            ("stageStartConds", "[dict__string__clz_Torappu_StageStartCond]"),
            ("diffGroupTable", "[dict__string__clz_Torappu_StageDiffGroupTable]"),
            ("storyStageShowGroup", "[dict__string__list_dict__enum__Torappu_StageDiffGroup__clz_Torappu_StoryStageShowGroup]"),
            ("specialBattleFinishStageData", "[dict__string__clz_Torappu_SpecialBattleFinishStageData]"),
            ("recordRewardData", "[dict__string__clz_Torappu_RecordRewardServerData]"),
            ("apProtectZoneInfo", "[dict__string__clz_Torappu_ApProtectZoneInfo]"),
            ("antiSpoilerDict", "[dict__string__list_string]"),
            ("actCustomStageDatas", "[dict__string__clz_Torappu_ActCustomStageData]"),
            ("spNormalStageIdFor4StarList", "[string]"), ("storylines", "[dict__string__clz_Torappu_StorylineData]"),
            ("storylineStorySets", "[dict__string__clz_Torappu_StorylineStorySetData]"),
            ("storylineTags", "[dict__string__clz_Torappu_StorylineTagData]"),
            ("storylineConst", "clz_Torappu_StorylineConstData"),
            ("cgGalleryDisplays", "[dict__string__clz_Torappu_CGGalleryDisplayData]"),
            ("cgGalleryGroups", "[dict__string__clz_Torappu_CGGalleryGroupData]"),
            ("cgGalleryCgs", "[dict__string__clz_Torappu_CGGalleryCGData]"),
            ("sixStarRuneData", "[dict__string__clz_Torappu_SixStarRuneData]"),
            ("sixStarMilestoneInfo", "[dict__string__clz_Torappu_SixStarMilestoneGroupData]"),
            ("sixStarCompatibleInfo", "[dict__string__clz_Torappu_SixStarLinkedStageCompatibleInfo]"),
            ("conditionalDropInfo", "[dict__string__clz_Torappu_ConditionalDropInfo]"),
        ),
    ),
    "clz_Torappu_ZoneData": (
        (
            ("zoneID", "string"), ("zoneIndex", "int"), ("type", "enum__Torappu_ZoneType"),
            ("zoneNameFirst", "string"), ("zoneNameSecond", "string"), ("zoneNameTitleCurrent", "string"),
            ("zoneNameTitleUnCurrent", "string"), ("zoneNameTitleEx", "string"), ("zoneNameThird", "string"),
            ("lockedText", "string"), ("antiSpoilerId", "string"), ("canPreview", "bool"),
            ("hasAdditionalPanel", "bool"), ("sixStarMilestoneGroupId", "string"), ("bindMainlineZoneId", "string"),
            ("bindMainlineRetroZoneId", "string"), ("diamondRewardCount", "int"),
        ),
    ),
    "dict__string__clz_Torappu_ZoneData": (
        (
            ("key", "string"), ("value", "clz_Torappu_ZoneData"),
        ),
    ),
    "clz_Torappu_WeeklyZoneData": (
        (
            ("daysOfWeek", "[int]"), ("type", "enum__Torappu_WeeklyType"),
        ),
    ),
    "dict__string__clz_Torappu_WeeklyZoneData": (
        (
            ("key", "string"), ("value", "clz_Torappu_WeeklyZoneData"),
        ),
    ),
    "clz_Torappu_ZoneValidInfo": (
        (
            ("startTs", "long"), ("endTs", "long"),
        ),
    ),
    "dict__string__clz_Torappu_ZoneValidInfo": (
        (
            ("key", "string"), ("value", "clz_Torappu_ZoneValidInfo"),
        ),
    ),
    "clz_Torappu_MainlineZoneData": (
        (
            ("zoneId", "string"), ("chapterId", "string"), ("preposedZoneId", "string"), ("zoneIndex", "int"),
            ("startStageId", "string"), ("endStageId", "string"), ("gameMusicId", "string"), ("recapId", "string"),
            ("recapPreStageId", "string"), ("buttonName", "string"),
            ("buttonStyle", "enum__Torappu_MainlineZoneData_ZoneReplayBtnType"), ("spoilAlert", "bool"),
            ("zoneOpenTime", "long"), ("diffGroup", "[enum__Torappu_StageDiffGroup]"),
        ),
    ),
    "dict__string__clz_Torappu_MainlineZoneData": (
        (
            ("key", "string"), ("value", "clz_Torappu_MainlineZoneData"),
        ),
    ),
    "clz_Torappu_RecordRewardInfo": (
        (
            ("bindStageId", "string"), ("stageDiff1", "enum__Torappu_RecordRewardStageDiff"),
            ("stageDiff", "enum__Torappu_StageDiffGroup"), ("picRes", "string"), ("textPath", "string"),
            ("textDesc", "string"), ("recordReward", "[clz_Torappu_ItemBundle]"),
        ),
    ),
    "clz_Torappu_ZoneRecordData": (
        (
            ("recordId", "string"), ("zoneId", "string"), ("recordTitleName", "string"), ("preRecordId", "string"),
            ("nodeTitle1", "string"), ("nodeTitle2", "string"), ("rewards", "[clz_Torappu_RecordRewardInfo]"),
        ),
    ),
    "clz_Torappu_ZoneRecordUnlockData": (
        (
            ("noteId", "string"), ("zoneId", "string"), ("initialName", "string"), ("finalName", "string"),
            ("accordingExposeId", "string"), ("initialDes", "string"), ("finalDes", "string"),
            ("remindDes", "string"),
        ),
    ),
    "clz_Torappu_ZoneRecordGroupData": (
        (
            ("zoneId", "string"), ("records", "[clz_Torappu_ZoneRecordData]"),
            ("unlockData", "clz_Torappu_ZoneRecordUnlockData"),
        ),
    ),
    "dict__string__clz_Torappu_ZoneRecordGroupData": (
        (
            ("key", "string"), ("value", "clz_Torappu_ZoneRecordGroupData"),
        ),
    ),
    "clz_Torappu_ZoneRecordMissionData": (
        (
            ("missionId", "string"), ("recordStageId", "string"), ("templateDesc", "string"), ("desc", "string"),
        ),
    ),
    "dict__string__clz_Torappu_ZoneRecordMissionData": (
        (
            ("key", "string"), ("value", "clz_Torappu_ZoneRecordMissionData"),
        ),
    ),
    "clz_Torappu_ZoneMetaData": (
        (
            ("ZoneRecordMissionData", "[dict__string__clz_Torappu_ZoneRecordMissionData]"),
        ),
    ),
    "clz_Torappu_ZoneTable": (
        (
            ("zones", "[dict__string__clz_Torappu_ZoneData]"),
            ("weeklyAdditionInfo", "[dict__string__clz_Torappu_WeeklyZoneData]"),
            ("zoneValidInfo", "[dict__string__clz_Torappu_ZoneValidInfo]"),
            ("mainlineAdditionInfo", "[dict__string__clz_Torappu_MainlineZoneData]"),
            ("zoneRecordGroupedData", "[dict__string__clz_Torappu_ZoneRecordGroupData]"),
            ("zoneRecordRewardData", "[dict__string__list_string]"), ("mainlineZoneIdList", "[string]"),
            ("zoneMetaData", "clz_Torappu_ZoneMetaData"),
        ),
    ),
    "clz_Torappu_ArkOdcMoveConstData": (
        (
            ("runMaxStableMoveSpeed", "float"), ("walkMaxStableMoveSpeed", "float"),
            ("stableMovementSharpness", "float"), ("defaultAlpha", "float"), ("runConfiguredAnimScale", "float"),
            ("walkConfiguredAnimScale", "float"), ("minAnimScale", "float"), ("maxAnimScale", "float"),
            ("spineFlip", "enum__Torappu_SpineFlipMode"), ("defaultSlideStopThreshold", "float"),
            ("presetData", "clz_Torappu_ArkventMovePresetData"),
        ),
    ),
    "clz_Torappu_ArkOdcLoadingData": (
        (
            ("loadingId", "string"), ("weight", "int"),
        ),
    ),
    "dict__string__clz_Torappu_ArkOdcLoadingData": (
        (
            ("key", "string"), ("value", "clz_Torappu_ArkOdcLoadingData"),
        ),
    ),
    "clz_Torappu_ArkOdcConstData": (
        (
            ("defaultSceneId", "string"), ("defaultLoadingId", "string"), ("playerSpineName", "string"),
            ("idleSpecialAnimName", "string"), ("idleSpecialAnimInterval", "float"), ("resetExpIds", "[string]"),
            ("npcSelectedFx", "string"), ("interactSelectedFx", "string"), ("sceneValidPositionY", "float"),
        ),
    ),
    "clz_Torappu_ArkOdcTaskTrackingConstData": (
        (
            ("taskTrackerHeightThreshold", "float"), ("distanceUnitScale", "float"), ("taskTrackerYOffset", "float"),
        ),
    ),
    "clz_Torappu_ArkOdcTaskTrackingEntryData": (
        (
            ("trackEntryId", "string"), ("questId", "string"), ("stage", "int"), ("slot", "int"),
            ("slotOrder", "int"), ("description", "string"), ("trackActorId", "string"), ("enableCompass", "bool"),
            ("triggerCondIds", "[string]"), ("completeCondId", "string"), ("progressCompleteFlags", "[string]"),
            ("progressCount", "int"),
        ),
    ),
    "dict__string__clz_Torappu_ArkOdcTaskTrackingEntryData": (
        (
            ("key", "string"), ("value", "clz_Torappu_ArkOdcTaskTrackingEntryData"),
        ),
    ),
    "clz_Torappu_ArkOdcTaskTrackingMainData": (
        (
            ("questId", "string"), ("priority", "int"), ("title", "string"), ("startBannerDesc", "string"),
            ("completeBannerDesc", "string"),
            ("entryDict", "[dict__string__clz_Torappu_ArkOdcTaskTrackingEntryData]"),
        ),
    ),
    "dict__string__clz_Torappu_ArkOdcTaskTrackingMainData": (
        (
            ("key", "string"), ("value", "clz_Torappu_ArkOdcTaskTrackingMainData"),
        ),
    ),
    "clz_Torappu_ArkOdcTaskTrackingData": (
        (
            ("mainDataDict", "[dict__string__clz_Torappu_ArkOdcTaskTrackingMainData]"),
        ),
    ),
    "clz_Torappu_ArkOdcBasicData": (
        (
            ("topicId", "string"), ("rewardGroups", "[dict__string__list_clz_Torappu_ItemBundle]"),
            ("moveConstData", "clz_Torappu_ArkOdcMoveConstData"),
            ("loadingData", "[dict__string__clz_Torappu_ArkOdcLoadingData]"),
            ("constData", "clz_Torappu_ArkOdcConstData"),
            ("taskTrackingConstData", "clz_Torappu_ArkOdcTaskTrackingConstData"),
            ("clientTrackingData", "clz_Torappu_ArkOdcTaskTrackingData"),
        ),
    ),
    "dict__string__clz_Torappu_ArkOdcBasicData": (
        (
            ("key", "string"), ("value", "clz_Torappu_ArkOdcBasicData"),
        ),
    ),
    "clz_Torappu_ArkventTaskShowCondition": (
        (
            ("conditionType", "string"), ("varSeqList", "[string]"),
            ("type", "enum__Torappu_ArkventTaskVarSeqCompareOperation"), ("value", "int"),
        ),
    ),
    "clz_Torappu_ArkventTaskActorTriggerOperation": (
        (
            ("operationId", "string"), ("operationTemplate", "string"), ("operationParams", "[dict__string__string]"),
            ("finishOperation", "bool"), ("preserveBlackout", "bool"),
        ),
    ),
    "dict__string__list_clz_Torappu_ArkventTaskActorTriggerOperation": (
        (
            ("key", "string"), ("value", "[clz_Torappu_ArkventTaskActorTriggerOperation]"),
        ),
    ),
    "clz_Torappu_ArkventTaskActorData": (
        (
            ("actorId", "string"), ("actorNameId", "string"), ("actorEnvLineId", "string"), ("sceneId", "int"),
            ("isGlobal", "bool"), ("charId", "string"), ("skinId", "string"), ("arkventSpineId", "string"),
            ("npcSpineType", "enum__Torappu_ArkventNPCSpineType"), ("overrideAnimConfig", "[dict__string__string]"),
            ("furnitureAssetId", "string"), ("actorType", "enum__Torappu_ArkventTaskActorType"),
            ("actorPosition", "clz_UnityEngine_Vector3"), ("actorYaw", "float"),
            ("actorShowCondition", "[clz_Torappu_ArkventTaskShowCondition]"),
            ("actorTriggerType", "enum__Torappu_ArkventTaskActorTriggerType"),
            ("actorTriggerOperations", "[dict__string__list_clz_Torappu_ArkventTaskActorTriggerOperation]"),
            ("triggerRange", "clz_Torappu_ArkventRangeData"), ("colliderRange", "clz_Torappu_ArkventRangeData"),
            ("interactRange", "clz_Torappu_ArkventRangeData"), ("triggerCameraConfig", "string"),
            ("interactCameraConfig", "string"), ("sceneStatusDriverId", "string"), ("sceneObjectStatus", "string"),
            ("effectId", "string"), ("effectOffsetY", "float"), ("interactBtnStyleId", "string"),
            ("interactingBtnStyleId", "string"), ("interactSoundFx", "string"), ("headUpStyleId", "string"),
            ("spineFace", "enum__Torappu_ArkventSpineFaceType"), ("persistFaceWhenInteract", "bool"),
            ("hasSafePos", "bool"), ("safePos", "clz_UnityEngine_Vector3"),
        ),
    ),
    "dict__string__clz_Torappu_ArkventTaskActorData": (
        (
            ("key", "string"), ("value", "clz_Torappu_ArkventTaskActorData"),
        ),
    ),
    "clz_Torappu_ArkventCameraPlatformConfig": (
        (
            ("blendDuration", "float"), ("blendStyle", "enum__Torappu_ArkventCameraBlendStyle"), ("pitch", "float"),
            ("cameraDistance", "float"), ("lookAheadTime", "float"), ("lookAheadSmoothing", "float"),
            ("screenX", "float"), ("screenY", "float"), ("trackedObjectOffset", "clz_UnityEngine_Vector3"),
            ("deadZoneWidth", "float"), ("deadZoneHeight", "float"), ("deadZoneDepth", "float"),
            ("softZoneWidth", "float"), ("softZoneHeight", "float"), ("biasX", "float"), ("biasY", "float"),
            ("xDamping", "float"), ("yDamping", "float"), ("zDamping", "float"),
        ),
    ),
    "clz_Torappu_ArkventCameraConfigData": (
        (
            ("pcConfig", "clz_Torappu_ArkventCameraPlatformConfig"),
            ("mobileConfig", "clz_Torappu_ArkventCameraPlatformConfig"),
        ),
    ),
    "dict__string__clz_Torappu_ArkventCameraConfigData": (
        (
            ("key", "string"), ("value", "clz_Torappu_ArkventCameraConfigData"),
        ),
    ),
    "clz_Torappu_ArkventTaskData": (
        (
            ("topicId", "string"), ("actorData", "[dict__string__clz_Torappu_ArkventTaskActorData]"),
            ("varSeqData", "[string]"), ("cameraConfigData", "[dict__string__clz_Torappu_ArkventCameraConfigData]"),
        ),
    ),
    "clz_Torappu_ArkventSceneData": (
        (
            ("sceneId", "string"), ("sceneIdHash", "int"), ("sceneName", "string"), ("assetId", "string"),
            ("spawnPos", "clz_UnityEngine_Vector3"), ("spawnRadius", "float"), ("moveCameraConfigId", "string"),
            ("idleCameraConfigId", "string"),
        ),
    ),
    "dict__int__clz_Torappu_ArkventSceneData": (
        (
            ("key", "int"), ("value", "clz_Torappu_ArkventSceneData"),
        ),
    ),
    "clz_Torappu_ArkventNameMappingData": (
        (
            ("displayNameMap", "[dict__string__string]"),
        ),
    ),
    "clz_Torappu_ArkventInteractBtnStyleData": (
        (
            ("id", "string"), ("icon", "string"), ("bgStyle", "string"), ("displayText", "string"),
            ("textColorStr", "string"),
        ),
    ),
    "dict__string__clz_Torappu_ArkventInteractBtnStyleData": (
        (
            ("key", "string"), ("value", "clz_Torappu_ArkventInteractBtnStyleData"),
        ),
    ),
    "clz_Torappu_ArkventHeadUIData": (
        (
            ("id", "string"), ("icon", "string"), ("bgStyle", "string"),
        ),
    ),
    "dict__string__clz_Torappu_ArkventHeadUIData": (
        (
            ("key", "string"), ("value", "clz_Torappu_ArkventHeadUIData"),
        ),
    ),
    "clz_Torappu_ArkventBarkItemData": (
        (
            ("content", "string"), ("weight", "int"), ("duration", "float"), ("cooldown", "float"),
        ),
    ),
    "clz_Torappu_ArkventBarkPoolData": (
        (
            ("barkItemData", "[clz_Torappu_ArkventBarkItemData]"),
        ),
    ),
    "dict__string__clz_Torappu_ArkventBarkPoolData": (
        (
            ("key", "string"), ("value", "clz_Torappu_ArkventBarkPoolData"),
        ),
    ),
    "clz_Torappu_ArkventBarkData": (
        (
            ("barkAreaRadius", "float"), ("showAreaRadius", "float"),
            ("barkPoolData", "[dict__string__clz_Torappu_ArkventBarkPoolData]"),
        ),
    ),
    "clz_Torappu_ArkventAnimMixData": (
        (
            ("mixDurationMap", "[dict__string__float]"),
        ),
    ),
    "clz_Torappu_ArkventAudioSpatialProfile": (
        (
            ("type", "enum__Torappu_ArkventAudioSpatialType"), ("name", "string"),
        ),
    ),
    "clz_Torappu_ArkventAudioSourceData": (
        (
            ("id", "string"), ("positionX", "float"), ("positionY", "float"), ("positionZ", "float"),
            ("module", "string"), ("signal", "string"), ("subSignal", "string"),
            ("meta", "enum__Torappu_ArkventAudioMetaFlag"), ("soundPlaybackPolicy", "int"), ("minDist", "float"),
            ("maxDist", "float"), ("rollOffType", "enum__Torappu_ArkventAudioRollOffType"),
            ("spatialBlend", "clz_Torappu_ArkventAudioSpatialProfile"),
            ("spatialVolume", "clz_Torappu_ArkventAudioSpatialProfile"), ("volume", "float"),
            ("effectiveRange", "clz_Torappu_ArkventRangeData"),
            ("triggerMode", "enum__Torappu_ArkventAudioTriggerMode"), ("periodicFixedInterval", "float"),
            ("periodicMinInterval", "float"), ("periodicMaxInterval", "float"), ("applyIntervalOnFirstPlay", "bool"),
            ("fadeOutTime", "float"), ("mutexGroup", "string"), ("mutexOrder", "int"), ("bindActors", "[string]"),
            ("tags", "[string]"),
        ),
    ),
    "dict__int__list_clz_Torappu_ArkventAudioSourceData": (
        (
            ("key", "int"), ("value", "[clz_Torappu_ArkventAudioSourceData]"),
        ),
    ),
    "clz_Torappu_ArkventData": (
        (
            ("taskData", "clz_Torappu_ArkventTaskData"),
            ("sceneDataMap", "[dict__int__clz_Torappu_ArkventSceneData]"),
            ("nameMappingData", "clz_Torappu_ArkventNameMappingData"),
            ("interactBtnStyleDict", "[dict__string__clz_Torappu_ArkventInteractBtnStyleData]"),
            ("headUIData", "[dict__string__clz_Torappu_ArkventHeadUIData]"),
            ("barkData", "clz_Torappu_ArkventBarkData"), ("animMixData", "clz_Torappu_ArkventAnimMixData"),
            ("sceneAudioMap", "[dict__int__list_clz_Torappu_ArkventAudioSourceData]"),
        ),
    ),
    "dict__string__clz_Torappu_ArkventData": (
        (
            ("key", "string"), ("value", "clz_Torappu_ArkventData"),
        ),
    ),
    "clz_Torappu_ArkOdcTable": (
        (
            ("odcDataMap", "[dict__string__clz_Torappu_ArkOdcBasicData]"),
            ("arkventDataMap", "[dict__string__clz_Torappu_ArkventData]"),
        ),
    ),
}

# enum name -> distinct (base type, ((member, value), ...)) layouts
ENUMS = {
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
    "enum__Torappu_ActivityDisplayType": (
        ("int", (
            ("NONE", 0), ("SIDESTORY", 1), ("BRANCHLINE", 2), ("MINISTORY", 3),
        )),
    ),
    "enum__Torappu_ActivityCompleteType": (
        ("int", (
            ("SPECIAL", 0), ("CAN_COMPLETE", 1), ("CANNOT_COMPLETE", 2),
        )),
    ),
    "enum__Torappu_CommonUnlockType": (
        ("int", (
            ("STAGECLEAR", 0), ("HASCHAR", 1), ("NONE", 2),
        )),
    ),
    "enum__Torappu_MissionType": (
        ("int", (
            ("UNKNOWN", 0), ("MAIN", 1), ("DAILY", 2), ("WEEKLY", 3), ("GUIDE", 4), ("SUB", 5), ("ACTIVITY", 6),
            ("OPENSERVER", 7), ("TOWERSEASON", 8), ("RETRO", 9), ("SPECIAL_OPERATOR", 10),
            ("SPECIAL_OPERATOR_WEEKLY", 11), ("GUIDE_V3", 12),
        )),
    ),
    "enum__Torappu_MissionItemBgType": (
        ("int", (
            ("COMMON", 0), ("Equipment", 1), ("Char", 2),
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
    "enum__Torappu_VersusCheckInData_TasteType": (
        ("int", (
            ("DRAW", 0), ("SWEET", 1), ("SALT", 2),
        )),
    ),
    "enum__Torappu_Act3D0Data_GoodType": (
        ("int", (
            ("NORMAL", 0), ("SPECIAL", 1),
        )),
    ),
    "enum__Torappu_Act3D0Data_GachaBoxType": (
        ("int", (
            ("LIMITED", 0), ("UNLIMITED", 1),
        )),
    ),
    "enum__Torappu_MileStoneInfo_GoodType": (
        ("int", (
            ("NORMAL", 0), ("SPECIAL", 1),
        )),
    ),
    "enum__Torappu_Act5D1Data_GoodType": (
        ("int", (
            ("NORMAL", 0), ("PROGRESS", 1),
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
    "enum__Torappu_ActivityCollectionData_JumpType": (
        ("int", (
            ("NONE", 0), ("ROGUE", 1), ("CHAR_REPO", 2),
        )),
    ),
    "enum__Torappu_Act9D0Data_ActivityNewsLineType": (
        ("int", (
            ("TextContent", 0), ("ImageContent", 1),
        )),
    ),
    "enum__Torappu_Act12SideData_ActZoneClass": (
        ("int", (
            ("NONE", 0), ("NORMAL", 1), ("HIGHLEVEL", 2), ("SUB", 3),
        )),
    ),
    "enum__Torappu_Act12SideData_RecycleDialogType": (
        ("int", (
            ("NONE", 0), ("EMPTY", 1), ("LOW", 2), ("MEDIUM", 3), ("HIGH", 4), ("GACHA", 5),
        )),
    ),
    "enum__Torappu_Act12SideData_RecycleAnimationState": (
        ("int", (
            ("NONE", 0), ("NORMAL", 1), ("SMILE", 2),
        )),
    ),
    "enum__Torappu_Act13SideData_PrestigeRank": (
        ("int", (
            ("D", 0), ("C", 1), ("B", 2), ("A", 3), ("S", 4),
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
    "enum__Torappu_Act13SideData_UnlockCondition": (
        ("int", (
            ("NONE", 0), ("PRESTIGE", 1), ("STAGE", 2),
        )),
    ),
    "enum__Torappu_PlayerBattleRank": (
        ("int", (
            ("FAIL", 1), ("PASS", 2), ("COMPLETE", 3), ("ERR_ZERO", 0),
        )),
    ),
    "enum__Torappu_Act13SideData_ActZoneClass": (
        ("int", (
            ("NONE", 0), ("NORMAL", 1), ("HIGHLEVEL", 2), ("SUB", 3),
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
    "enum__Torappu_Act17sideData_ChapterIconType": (
        ("int", (
            ("NORMAL", 0), ("EX", 1), ("HARD", 2),
        )),
    ),
    "enum__Torappu_ActivityInterlockData_InterlockStageType": (
        ("int", (
            ("NONE", 0), ("NORMAL", 1), ("INTERLOCK", 2), ("FINAL", 3),
        )),
    ),
    "enum__Torappu_ActivityBossRushData_BossRushStageType": (
        ("int", (
            ("NONE", 0), ("NORMAL", 1), ("TEAM", 2), ("EX", 3), ("SP", 4),
        )),
    ),
    "enum__Torappu_OccPer": (
        ("int", (
            ("ALWAYS", 0), ("ALMOST", 1), ("USUAL", 2), ("OFTEN", 3), ("SOMETIMES", 4), ("NEVER", 5),
            ("DEFINITELY_BUFF", 6),
        )),
    ),
    "enum__Torappu_StageDropType": (
        ("int", (
            ("NONE", 0), ("ONCE", 1), ("NORMAL", 2), ("SPECIAL", 3), ("ADDITIONAL", 4), ("APRETURN", 5),
            ("DIAMOND_MATERIAL", 6), ("FUNITURE_DROP", 7), ("COMPLETE", 8), ("CHARM_DROP", 9), ("OVERRIDE_DROP", 10),
            ("ITEM_RETURN", 11), ("CONDITION_DROP", 12),
        )),
    ),
    "enum__Torappu_Act24SideData_MeldingItemRarityType": (
        ("int", (
            ("NONE", 0), ("RARITY_1", 1), ("RARITY_2", 2), ("RARITY_3", 3), ("RARITY_4", 4), ("RARITY_5", 5),
            ("RARITY_6", 6),
        )),
    ),
    "enum__Torappu_Act24SideData_MeldingGoodDisplayType": (
        ("int", (
            ("NONE", 0), ("RARE_1", 1), ("RARE_2", 2), ("RARE_3", 3),
        )),
    ),
    "enum__Torappu_Act24SideData_MeldingGoodGachaType": (
        ("int", (
            ("NONE", 0), ("LIMITED", 1), ("UNLIMITED", 2),
        )),
    ),
    "enum__Torappu_Act24SideData_MissionType": (
        ("int", (
            ("NONE", 0), ("HUNTING_TASK", 1), ("COLLECTION_TASK", 2), ("EXPLORATION_TASK", 3), ("MONSTER_TASK", 4),
            ("INVATION_TASK", 5),
        )),
    ),
    "enum__Torappu_Act25SideData_Act25SideArchiveItemType": (
        ("int", (
            ("PIC", 0), ("STORY", 1), ("BATTLE_PERFORMANCE", 2), ("KEY", 3), ("ENUM", 4),
        )),
    ),
    "enum__Torappu_Act25SideData_Act25SideArchiveItemUnlockType": (
        ("int", (
            ("MISSION", 0), ("STAGE", 1), ("BUFF", 2),
        )),
    ),
    "enum__Torappu_Act25SideData_Act25sideTechType": (
        ("int", (
            ("TECH_1", 0), ("TECH_2", 1), ("TECH_3", 2), ("TECH_4", 3), ("TECH_NUM", 4),
        )),
    ),
    "enum__Torappu_Act42D0Data_Act42D0AreaDifficulty": (
        ("int", (
            ("NONE", 0), ("NORMAL", 1), ("HARD", 2),
        )),
    ),
    "enum__Torappu_Act29SideData_Act29SideOrcheType": (
        ("int", (
            ("ORCHE_1", 0), ("ORCHE_2", 1), ("ORCHE_3", 2), ("ENUM", 3),
        )),
    ),
    "enum__Torappu_Act29SideData_Act29SideProductType": (
        ("int", (
            ("PRODUCT_TYPE_1", 0), ("PRODUCT_TYPE_2", 1), ("PRODUCT_TYPE_3", 2), ("PRODUCT_TYPE_4", 3),
            ("PRODUCT_TYPE_5", 4), ("ENUM", 5),
        )),
    ),
    "enum__Torappu_Act29SideData_Act29SideInvestType": (
        ("int", (
            ("MAJOR", 0), ("RARE", 1), ("NORMAL", 2),
        )),
    ),
    "enum__Torappu_Act35SideData_DialogueType": (
        ("int", (
            ("NONE", 0), ("ENTRY", 1), ("BONUS", 2), ("BUY", 3), ("PROCESS", 4),
        )),
    ),
    "enum__Torappu_Act35SideData_DialogueNameBgType": (
        ("int", (
            ("NONE", 0), ("GREEN", 1), ("BLUE", 2),
        )),
    ),
    "enum__Torappu_ActVecBreakV2ParticleType": (
        ("int", (
            ("NONE", 0), ("HARD", 1),
        )),
    ),
    "enum__Torappu_ActVecBreakV2StageOrderType": (
        ("int", (
            ("NONE", 0), ("A", 1), ("B", 2), ("C", 3), ("D", 4),
        )),
    ),
    "enum__Torappu_Act38SideData_NpcDialogType": (
        ("int", (
            ("NONE", 0), ("ENTER_PUZZLE", 1), ("PLATE_ERROR", 2), ("HINT_SUCC", 3), ("HINT_FAIL", 4),
            ("PUZZLE_SOLVED", 5),
        )),
    ),
    "enum__Torappu_ActArcadeData_Rank": (
        ("int", (
            ("B", 0), ("A", 1), ("S", 2), ("SS", 3), ("SSS", 4),
        )),
    ),
    "enum__Torappu_ActArcadeData_SubModeType": (
        ("int", (
            ("IGNORE", -1), ("MINER", 0), ("DRAW", 1), ("LINE", 2), ("CAR", 3), ("FISH", 4), ("E_NUM", 5),
        )),
    ),
    "enum__Torappu_ActArcadeData_BadgeType": (
        ("int", (
            ("COMMON", 0), ("ZONE", 1), ("ULTIMATE", 2),
        )),
    ),
    "enum__Torappu_ActMultiV3PrepareStepType": (
        ("int", (
            ("NONE", 0), ("STAGE_CHOOSE", 1), ("ENTRANCE", 2), ("CHAR_PICK", 3), ("SYS_ALLOC", 4), ("SQUAD_CHECK", 5),
        )),
    ),
    "enum__Torappu_ActMultiV3MapModeType": (
        ("int", (
            ("NONE", 0), ("NORMAL", 1), ("FOOTBALL", 2), ("DEFENCE", 3), ("RAFT", 4),
        )),
    ),
    "enum__Torappu_ActMultiV3IdentityType": (
        ("int", (
            ("NONE", 0), ("HIGH", 1), ("LOW", 2), ("TEMPORARY", 3), ("ALL", 4),
        )),
    ),
    "enum__Torappu_ActMultiV3MapDiffType": (
        ("int", (
            ("NONE", 0), ("TRAINING", 1), ("ORDINARY", 2), ("DIFFICULTY", 3), ("EXTREMELY", 4),
        )),
    ),
    "enum__Torappu_ActMultiV3MatchPosType": (
        ("int", (
            ("NORMAL", 0), ("COACH", 1), ("STUDENT", 2),
        )),
    ),
    "enum__Torappu_EvolvePhase": (
        ("int", (
            ("PHASE_0", 0), ("PHASE_1", 1), ("PHASE_2", 2), ("PHASE_3", 3), ("E_NUM", 4),
        )),
    ),
    "enum__Torappu_PlayerAvatarGroupType": (
        ("int", (
            ("NONE", 0), ("ASSISTANT", 1), ("DEFAULT", 2), ("SPECIAL", 3), ("ACTIVITY", 4), ("DYNAMIC", 5),
        )),
    ),
    "enum__Torappu_ActMultiV3BlockDirType": (
        ("int", (
            ("NONE", 0), ("UP", 1), ("RIGHT", 2), ("DOWN", 3), ("LEFT", 4),
        )),
    ),
    "enum__Torappu_ActMultiV3BlockType": (
        ("int", (
            ("NONE", 0), ("START", 1), ("END", 2), ("MID", 3),
        )),
    ),
    "enum__Torappu_EnemyDuelModeType": (
        ("int", (
            ("OPERATION", 0), ("STAND", 1),
        )),
    ),
    "enum__Torappu_EnemyDuelBetStrategy": (
        ("int", (
            ("DEFAULT", 0), ("CHOOSE_WIN", 1), ("CHOOSE_ODD", 2), ("FOLLOW_FEWER", 3), ("FOLLOW_MORE", 4),
            ("CHOOSE_ODD_ENEMY_COUNT", 5), ("CHOOSE_EVEN_ENEMY_COUNT", 6), ("ALWAYS_LEFT", 7),
        )),
    ),
    "enum__Torappu_Act44SideData_InsightType": (
        ("int", (
            ("PATIENCE", 0), ("ATTENTION", 1), ("TRUST", 2),
        )),
    ),
    "enum__Torappu_Act1VHalfIdleGachaPoolType": (
        ("int", (
            ("NONE", 0), ("GACHA_NORMAL", 1), ("GACHA_NEWPLAYER", 2), ("GACHA_PAC", 3), ("GACHA_DIRECT", 4),
        )),
    ),
    "enum__Torappu_Act1VHalfIdlePlotType": (
        ("int", (
            ("NONE", 0), ("LANDSCAPE", 1), ("ROAD", 2), ("ROADSIDE", 3), ("SPECIAL", 4),
        )),
    ),
    "enum__Torappu_Act1VHalfIdlePlotCombineType": (
        ("int", (
            ("NONE", 0), ("SINGLE", 1), ("PLUS", 2), ("PLUS_OR", 3),
        )),
    ),
    "enum__Torappu_RarityRank": (
        ("int", (
            ("TIER_1", 0), ("TIER_2", 1), ("TIER_3", 2), ("TIER_4", 3), ("TIER_5", 4), ("TIER_6", 5), ("E_NUM", 6),
        )),
    ),
    "enum__Torappu_Act1VHalfIdleTechTreeNodeType": (
        ("int", (
            ("NONE", 0), ("NORMAL", 1), ("DIFFICULTY", 2),
        )),
    ),
    "enum__Torappu_Act1VHalfIdleBattleItemType": (
        ("int", (
            ("EQUIP", 0), ("TRAP", 1),
        )),
    ),
    "enum__Torappu_Act1VHalfIdleEquipType": (
        ("int", (
            ("WEAPON", 0), ("ARMOR", 1), ("ACCESSORY", 2), ("NUM", 3),
        )),
    ),
    "enum__Torappu_HalfIdleTrapBuildableType": (
        ("int", (
            ("NONE", 0), ("HIGHLAND", 1), ("LOWLAND", 2), ("IGNORE_TILE_HEIGHT", 3), ("LHHE", 4), ("LHPLT", 5),
            ("LHRUIN", 6), ("LHBOT", 7),
        )),
    ),
    "enum__Torappu_ActAutoChessModeType": (
        ("int", (
            ("NONE", -1), ("LOCAL", 0), ("SINGLE", 1), ("MULTI", 2),
        )),
    ),
    "enum__Torappu_ActAutoChessModeDifficultyType": (
        ("int", (
            ("NONE", -1), ("TRAINING", 0), ("FUNNY", 1), ("NORMAL", 2), ("HARD", 3), ("ABYSS", 4), ("FAST", 5),
        )),
    ),
    "enum__Torappu_ActAutoChessModeGroupType": (
        ("int", (
            ("GROUP_MULTI", 0), ("GROUP_ROOM", 1), ("GROUP_SINGLE", 2), ("GROUP_FAST", 3), ("GROUP_OFFSEASON", 4),
        )),
    ),
    "enum__Torappu_ActAutoChessMultiModeSubType": (
        ("int", (
            ("NONE", 0), ("SOLO", 1), ("TEAM", 2),
        )),
    ),
    "enum__Torappu_UI_TemplateShop_TemplateShopData_TShopType": (
        ("int", (
            ("NORMAL", 0), ("SHOP_RARITY_GROUP", 1), ("SHOP_PERIOD_UNLOCK", 2), ("SHOP_MILESTONE_GROUP", 3),
            ("SHOP_PORTRAIT_GROUP", 4),
        )),
    ),
    "enum__Torappu_UI_TemplateShop_TemplateShopData_GoodType": (
        ("int", (
            ("NORMAL", 0), ("PROGRESS", 1),
        )),
    ),
    "enum__Torappu_AutoChessBandType": (
        ("int", (
            ("NONE", 0), ("GENERAL", 1), ("BONDRELEVANT", 2),
        )),
    ),
    "enum__Torappu_ActAutoChessBondActiveConditionType": (
        ("int", (
            ("BOARD", 0), ("BOARD_AND_DECK", 1), ("DECK", 2), ("BOARD_ALL_CHESS", 3),
        )),
    ),
    "enum__Torappu_ActAutoChessBondActiveType": (
        ("int", (
            ("BATTLE", 0), ("ALL", 1), ("MANI", 2),
        )),
    ),
    "enum__Torappu_ActAutoChessBondPhaseType": (
        ("int", (
            ("NONE", 0), ("PEOPLE_COUNT", 1), ("STACK_COUNT", 2),
        )),
    ),
    "enum__Torappu_AutoChessEffectType": (
        ("int", (
            ("NONE", 0), ("BAND_INITIAL", 1), ("ENEMY", 2), ("ENEMY_TEMPORARY", 3), ("ALLY", 4), ("EQUIP", 5),
            ("MAGIC", 6), ("CHAR_MAP", 7), ("BOND", 8), ("ENEMY_GAIN", 9), ("BUFF_GAIN", 10), ("GARRISON", 11),
            ("BAND_SKILL", 12),
        )),
    ),
    "enum__Torappu_AutoChessEffectCounterType": (
        ("int", (
            ("NONE", 0), ("TURN_COUNT", 1), ("TRIGGER_COUNT", 2), ("CHAR_COUNT", 3), ("STACK_COUNT", 4),
            ("COIN_JAR", 5),
        )),
    ),
    "enum__Torappu_AutoChessSkillType": (
        ("int", (
            ("NONE", 0), ("PASSIVE", 1), ("ACTIVE", 2),
        )),
    ),
    "enum__Torappu_AutoChessSkillAvailType": (
        ("int", (
            ("DEFAULT", 0), ("ROUND_RESET", 1), ("ALL_LIMIT", 2), ("COOLDOWN", 3),
        )),
    ),
    "enum__Torappu_AutoChessChessType": (
        ("int", (
            ("NORMAL", 0), ("DIY", 1), ("PRESET", 2),
        )),
    ),
    "enum__Torappu_AutoChessItemType": (
        ("int", (
            ("CHAR", 0), ("EQUIP", 1), ("MAGIC", 2), ("TOKEN", 3),
        )),
    ),
    "enum__Torappu_AutoChessEffectChoiceType": (
        ("int", (
            ("EQUIP_FREE", 0), ("EQUIP_PAID", 1), ("BOUNTY_HUNT", 2), ("BUFF_SELECT", 3), ("PERSONAL_CHOOSE", 4),
            ("SKILL_CHANGE", 5),
        )),
    ),
    "enum__Torappu_AutoChessSelectionType": (
        ("int", (
            ("ROBIN", 0), ("SHARED", 1),
        )),
    ),
    "enum__Torappu_AutoChessBondType": (
        ("int", (
            ("NONE", 0), ("REGULAR", 1), ("SEASON", 2),
        )),
    ),
    "enum__Torappu_ArkdexModeType": (
        ("int", (
            ("NONE", 0), ("ARKDEX_DUEL_SINGLEROUND", 1), ("ARKDEX_DUEL_BO3", 2), ("ARKDEX_DUEL_4PLAYER", 3),
        )),
    ),
    "enum__Torappu_ArkDexNpcTileStrategy": (
        ("int", (
            ("RANDOM", 0), ("PREFER_NEAR_SELF", 1), ("PREFER_FAR_SELF", 2), ("RANGED_NEAR_MELEE_FAR", 3),
            ("PREFER_MIDDLE", 4), ("RANDOM_FROM_ALL", 5),
        )),
    ),
    "enum__Torappu_ArkDexNpcCardStrategy": (
        ("int", (
            ("RANDOM", 0), ("FIXED_ORDER", 1), ("PREFER_ELEMENT_0", 2), ("PREFER_ELEMENT_1", 3),
            ("PREFER_ELEMENT_2", 4), ("PREFER_RANGED", 5), ("PREFER_RARITY", 6), ("COUNTER_PLAYER_MAJOR", 7),
            ("COUNTERED_BY_PLAYER_MAJOR", 8), ("BAG_MIN_ELEMENT", 9), ("BAG_MAX_ELEMENT", 10),
            ("RANDOM_FROM_ALL", 11),
        )),
    ),
    "enum__Torappu_ArkventRangeType": (
        ("int", (
            ("NONE", 0), ("CIRCLE", 1), ("RECT", 2),
        )),
    ),
    "enum__Torappu_ActArkHubModuleType": (
        ("int", (
            ("NONE", 0), ("ARKDEX", 1), ("ARKPIXEL", 2),
        )),
    ),
    "enum__Torappu_ActArkHubActorType": (
        ("int", (
            ("FURNI", 0), ("LOGIN_REWARDS", 1), ("ARKDEX_DUEL", 2), ("ARKDEX_PLAYER", 3),
        )),
    ),
    "enum__Torappu_ArkventSpineFaceType": (
        ("int", (
            ("RIGHT", 0), ("LEFT", 1),
        )),
    ),
    "enum__Torappu_ActArkHubMenuType": (
        ("int", (
            ("NONE", 0), ("INVITE_FRIEND", 1), ("MESSAGE", 2), ("SETTING", 3), ("ARKDEX_CREATURE", 4),
            ("ARKDEX_ITEM", 5), ("ARKDEX_ALBUM", 6), ("ARKPIXEL", 7), ("ARKDEX_TRADE", 8),
        )),
    ),
    "enum__Torappu_SpineFlipMode": (
        ("int", (
            ("INPUT", 0), ("VELOCITY", 1),
        )),
    ),
    "enum__Torappu_EasingType": (
        ("int", (
            ("INSTANT", 0), ("LINEAR", 1), ("EASE_IN", 2), ("EASE_OUT", 3), ("EASE_IN_OUT", 4), ("EXPONENTIAL", 5),
        )),
    ),
    "enum__Torappu_TurningMode": (
        ("int", (
            ("INSTANT", 0), ("MOMENTUM", 1),
        )),
    ),
    "enum__Torappu_ActArkHubNameCardState": (
        ("int", (
            ("NONE", -1), ("BATTLE", 0), ("CAPTURE", 1), ("MATCH", 2), ("PIXEL", 3), ("INTERACT", 4),
        )),
    ),
    "enum__Torappu_ActArkHubItemType": (
        ("int", (
            ("NONE", 0), ("ACTIVITY_COIN", 1), ("COIN", 2), ("ARKDEX", 3), ("PIXEL", 4),
        )),
    ),
    "enum__Torappu_ActivityThemeType": (
        ("int", (
            ("NONE", 0), ("ACTIVITY", 1), ("CRISIS", 2), ("MAINLINE", 3), ("ROGUELIKE", 4), ("CRISISV2", 5),
            ("SANDBOX_PERM", 6), ("ACTIVITY_COMP", 7),
        )),
    ),
    "enum__Torappu_AppearanceStyle": (
        ("int", (
            ("MAIN_NORMAL", 0), ("MAIN_PREDEFINED", 1), ("SUB", 2), ("TRAINING", 3), ("HIGH_DIFFICULTY", 4),
            ("MIST_OPS", 5), ("SPECIAL_STORY", 6),
        )),
    ),
    "enum__Torappu_LevelData_Difficulty": (
        ("int", (
            ("NONE", 0), ("NORMAL", 1), ("FOUR_STAR", 2), ("EASY", 4), ("SIX_STAR", 8), ("ALL", 15),
        )),
    ),
    "enum__Torappu_Act4funStageAttributeType": (
        ("int", (
            ("POS", 0), ("NEG", 1),
        )),
    ),
    "enum__Torappu_Act4funSuperChatType": (
        ("int", (
            ("ROLLED", 0), ("RELATED", 1),
        )),
    ),
    "enum__Torappu_NpcStrategy": (
        ("int", (
            ("DEFAULT", 0), ("CHOOSE_WIN", 1), ("CHOOSE_ODD", 2), ("FOLLOW_FEWER", 3), ("FOLLOW_MORE", 4),
        )),
    ),
    "enum__Torappu_Act6FunAchievementType": (
        ("int", (
            ("NORMAL", 0), ("EX", 1),
        )),
    ),
    "enum__Torappu_CartComponents_CartAccessoryType": (
        ("int", (
            ("NONE", 0), ("ROOF", 1), ("HEADSTOCK", 2), ("TRUNK", 3), ("CAR_OS", 4),
        )),
    ),
    "enum__Torappu_CartComponents_CartAccessoryPos": (
        ("int", (
            ("NONE", 0), ("ROOF", 1), ("HEADSTOCK", 2), ("TRUNK_01", 3), ("TRUNK_02", 4), ("CAR_OS_01", 5),
            ("CAR_OS_02", 6),
        )),
    ),
    "enum__Torappu_SiracusaData_ZoneUnlockType": (
        ("int", (
            ("NONE", 0), ("STAGE_UNLOCK", 1), ("TASK_UNLOCK", 2),
        )),
    ),
    "enum__Torappu_SiracusaData_CardGainType": (
        ("int", (
            ("NONE", 0), ("STAGE_GAIN", 1), ("TASK_GAIN", 2),
        )),
    ),
    "enum__Torappu_SiracusaData_TaskRingLogicType": (
        ("int", (
            ("NONE", 0), ("LINEAR", 1), ("AND", 2), ("OR", 3),
        )),
    ),
    "enum__Torappu_SiracusaData_TaskType": (
        ("int", (
            ("NONE", 0), ("BATTLE", 1), ("AVG", 2),
        )),
    ),
    "enum__Torappu_SiracusaData_NavigationType": (
        ("int", (
            ("NONE", 0), ("AVG", 1), ("LEVEL", 2), ("CHAR_CARD", 3),
        )),
    ),
    "enum__Torappu_FireworkData_FireworkDirectionType": (
        ("int", (
            ("TWO_DIR", 0), ("FOUR_DIR", 1),
        )),
    ),
    "enum__Torappu_FireworkData_FireworkType": (
        ("int", (
            ("RED", 0), ("BLUE", 1), ("YELLOW", 2), ("GREEN", 3),
        )),
    ),
    "enum__Torappu_Act1VHalfIdleItemType": (
        ("int", (
            ("NONE", 0), ("LEVEL_EXP", 1), ("SKILL_EXP", 2), ("STRATEGY_POINT", 3), ("ASC", 4), ("GACHA", 5),
            ("MODEL", 6), ("ACTIVITY_ITEM", 7),
        )),
    ),
    "enum__Torappu_PlayerStageState": (
        ("int", (
            ("UNLOCKED", 0), ("PLAYED", 1), ("PASS", 2), ("COMPLETE", 3),
        )),
    ),
    "enum__Torappu_FifthAnnivExploreValueType": (
        ("int", (
            ("TEAMVALUE_1", 0), ("TEAMVALUE_2", 1), ("TEAMVALUE_3", 2),
        )),
    ),
    "enum__Torappu_Anniv7thDisplayNodeType": (
        ("int", (
            ("LETTER", 0), ("TYPE_WRITER", 1), ("RECORD", 2), ("SIGN", 3),
        )),
    ),
    "enum__Torappu_AutoChessPeriodType": (
        ("int", (
            ("SEASON", 0), ("OFFSEASON", 1), ("SUSPENSION", 2),
        )),
    ),
    "enum__Torappu_AutoChessContentType": (
        ("int", (
            ("NONE", 0), ("BASIC", 1), ("EXPAND", 2),
        )),
    ),
    "enum__Torappu_AutoChessPrepareStepType": (
        ("int", (
            ("NONE", 0), ("INFO_CHECK", 1), ("BAND_CHECK", 2), ("CUSTOM_CHECK", 3), ("BATTLE_CHECK", 4),
        )),
    ),
    "enum__Torappu_AutoChessShopTokenDisplayType": (
        ("int", (
            ("DEFAULT", 0), ("HIDDEN", 1),
        )),
    ),
    "enum__Torappu_AutoChessSkillTriggerType": (
        ("int", (
            ("ALWAYS", 0), ("ON_TAKE_DAMAGE", 1), ("ATTACK_RANGE_ENEMY", 2), ("SKILL_RANGE_ENEMY", 3),
            ("CUSTOM_RANGE_ENEMY", 4), ("ATTACK_RANGE_ALLY", 5), ("SKILL_RANGE_ALLY", 6), ("CUSTOM_RANGE_ALLY", 7),
            ("COMBAT_OR_ATTACK", 8), ("GLOBAL_RANGE_ENEMY", 9), ("AUTO_STOP", 10), ("MLYSS_S", 11), ("MARCIL_S2", 12),
            ("APHRIS_S3", 13), ("INVALID_IN_SKILL", 14),
        )),
    ),
    "enum__Torappu_AutoChessBroadcastType": (
        ("int", (
            ("NONE", 0), ("GOLDEN_CHAR", 1), ("SHOP_LEVEL", 2), ("BOSS_HIT", 3), ("CHAR_DAMAGE", 4), ("CHAR_GIFT", 5),
            ("BOND_EFFECT", 6), ("GARRISON_EXECUTED", 7), ("PERFECT_BATTLE", 8), ("SKILL_EXECUTED", 9),
            ("RESTORE_HEALTH", 10), ("BAND_SKILL_FAILED", 11),
        )),
    ),
    "enum__Torappu_AutoChessSkinType": (
        ("int", (
            ("ACTIVITY", 0), ("SPECIAL", 1),
        )),
    ),
    "enum__Torappu_ItemRarity": (
        ("int", (
            ("TIER_1", 0), ("TIER_2", 1), ("TIER_3", 2), ("TIER_4", 3), ("TIER_5", 4), ("TIER_6", 5), ("E_NUM", 6),
        )),
    ),
    "enum__Torappu_AutoChessSkinVoicePackType": (
        ("int", (
            ("NONE", 0), ("SINGLE", 1), ("MULTI", 2),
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
    "enum__Torappu_TemplateMissionBigRewardType": (
        ("int", (
            ("NONE", 0), ("ILLUST_CHAR_REWARD", 1), ("CUSTOM", 2), ("PIC_REWARD", 3), ("SKIN_REWARD", 4),
            ("POINT_REWARD_LIST", 5),
        )),
    ),
    "enum__Torappu_TemplateMissionTitleType": (
        ("int", (
            ("COMMON", 0), ("CUSTOM", 1),
        )),
    ),
    "enum__Torappu_TemplateMissionCoinInfoType": (
        ("int", (
            ("COMMON", 0), ("CUSTOM", 1),
        )),
    ),
    "enum__Torappu_StageType": (
        ("int", (
            ("MAIN", 0), ("DAILY", 1), ("TRAINING", 2), ("ACTIVITY", 3), ("GUIDE", 4), ("SUB", 5), ("CAMPAIGN", 6),
            ("SPECIAL_STORY", 7), ("HANDBOOK_BATTLE", 8), ("CLIMB_TOWER", 9), ("ENUM", 10),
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
    "enum__Torappu_StageData_SpecialStageUnlockProgressType": (
        ("int", (
            ("ONCE", 0), ("PROGRESS", 1),
        )),
    ),
    "enum__Torappu_FogType": (
        ("int", (
            ("ZONE", 0), ("STAGE", 1),
        )),
    ),
    "enum__Torappu_StageButtonInFogRenderType": (
        ("int", (
            ("HIDE", 0), ("SHOW_WITH_FOG_SIX_STAR", 1),
        )),
    ),
    "enum__Torappu_OverrideGameMode": (
        ("int", (
            ("NONE", 0), ("ACT27SIDE", 1),
        )),
    ),
    "enum__Torappu_StorylineType": (
        ("int", (
            ("CONTINUE", 0), ("DISCRETE", 1),
        )),
    ),
    "enum__Torappu_StorylineLocationType": (
        ("int", (
            ("STORY_SET", 0), ("BEFORE", 1), ("AFTER", 2), ("MAINLINE_SPLIT", 3),
        )),
    ),
    "enum__Torappu_StorylineStorySetType": (
        ("int", (
            ("MAINLINE", 0), ("SS", 1), ("COLLECT", 2),
        )),
    ),
    "enum__Torappu_CGGalleryCGSource": (
        ("int", (
            ("IMAGE", 0), ("BACKGROUND", 1), ("ITEM", 2),
        )),
    ),
    "enum__Torappu_CGGalleryCGCompositeType": (
        ("int", (
            ("NONE", 0), ("HORIZONTAL", 1), ("VERTICAL", 2), ("GRID", 3),
        )),
    ),
    "enum__Torappu_SixStarMilestoneRewardType": (
        ("int", (
            ("UNLOCK_STAGE", 0), ("REWARD", 1),
        )),
    ),
    "enum__Torappu_SixStarStageCompatibleDropType": (
        ("int", (
            ("COMPLETE_ONLY", 0),
        )),
    ),
    "enum__Torappu_ZoneType": (
        ("int", (
            ("NONE", 0), ("MAINLINE", 1), ("WEEKLY", 2), ("ACTIVITY", 3), ("GUIDE", 4), ("TRAINING", 5),
            ("CAMPAIGN", 6), ("SIDESTORY", 7), ("BRANCHLINE", 8), ("ROGUELIKE", 9), ("CLIMB_TOWER", 10),
            ("MAINLINE_ACTIVITY", 11), ("MAINLINE_RETRO", 12),
        )),
    ),
    "enum__Torappu_WeeklyType": (
        ("int", (
            ("NONE", 0), ("MATERIAL", 1), ("SPECIAL", 2), ("EVOLVE", 3),
        )),
    ),
    "enum__Torappu_MainlineZoneData_ZoneReplayBtnType": (
        ("int", (
            ("NONE", 0), ("RECAP", 1), ("REPLAY", 2),
        )),
    ),
    "enum__Torappu_RecordRewardStageDiff": (
        ("int", (
            ("NONE", 0), ("EASY", 1), ("NORMAL", 2), ("TOUGH", 3), ("PREDEFINED", 4), ("HARD", 5),
        )),
    ),
    "enum__Torappu_ArkventNPCSpineType": (
        ("int", (
            ("BUILDING", 0), ("ARKVENT", 1),
        )),
    ),
    "enum__Torappu_ArkventTaskActorType": (
        ("int", (
            ("NONE", 0), ("NPC", 1), ("FURNITURE", 2), ("TRIGGER", 3), ("COLLIDER", 4), ("VIRTUAL", 5),
            ("NPC_SHOW_ONLY", 6), ("FURNITURE_SHOW_ONLY", 7), ("TRIGGER_SHOW_ONLY", 8), ("SCENE_OBJECT_CONTROL", 9),
            ("EFFECT", 10), ("FLAG_EXPRESSION", 99),
        )),
    ),
    "enum__Torappu_ArkventTaskVarSeqCompareOperation": (
        ("int", (
            ("NONE", 0), ("GT", 1), ("GE", 2), ("EQ", 3), ("NEQ", 4), ("LE", 5), ("LT", 6),
        )),
    ),
    "enum__Torappu_ArkventTaskActorTriggerType": (
        ("int", (
            ("NONE", 0), ("AUTO", 1), ("ENTER", 2), ("INTERACT", 3), ("AUTO_ONCE", 4),
        )),
    ),
    "enum__Torappu_ArkventCameraBlendStyle": (
        ("int", (
            ("Default", 0), ("Cut", 1), ("EaseInOut", 2), ("EaseIn", 3), ("EaseOut", 4), ("HardIn", 5),
            ("HardOut", 6), ("Linear", 7),
        )),
    ),
    "enum__Torappu_ArkventAudioMetaFlag": (
        ("int", (
            ("NONE", 0), ("MUSIC", 1), ("LOOP", 2),
        )),
    ),
    "enum__Torappu_ArkventAudioRollOffType": (
        ("int", (
            ("LINEAR", 0), ("LOGARITHMIC", 1), ("THIRD_PARTY", 2),
        )),
    ),
    "enum__Torappu_ArkventAudioSpatialType": (
        ("int", (
            ("NONE", 0), ("OFFSET_Z", 1), ("DISTANCE", 2),
        )),
    ),
    "enum__Torappu_ArkventAudioTriggerMode": (
        ("int", (
            ("NONE", 0), ("ONE_SHOT", 1), ("PERIODIC", 2), ("EXIT", 3),
        )),
    ),
}

# revision -> logical table -> (root table, {table name: TABLES variant}, {enum name: ENUMS variant})
LAYOUTS = {
    "f05471a": {
        "activity": (
            "clz_Torappu_ActivityTable",
            {
                "clz_Torappu_StageUnlockParam": 0, "clz_Torappu_CharUnlockParam": 0,
                "clz_Torappu_CommonAvailCheck": 0, "clz_Torappu_ActivityTable_PicGroup": 0,
                "clz_Torappu_ActivityTable_BasicData": 0, "dict__string__clz_Torappu_ActivityTable_BasicData": 0,
                "clz_Torappu_ActivityTable_HomeActivityConfig": 0,
                "dict__string__clz_Torappu_ActivityTable_HomeActivityConfig": 0, "dict__string__string": 0,
                "dict__string__long": 0, "clz_Torappu_MissionDisplayRewards": 0, "clz_Torappu_MissionData": 0,
                "clz_Torappu_MissionGroup": 0, "clz_Torappu_DefaultZoneData": 0, "clz_Torappu_ItemBundle": 0,
                "clz_Torappu_DefaultShopData": 0, "clz_Torappu_DefaultFirstData": 0,
                "dict__string__clz_Torappu_DefaultFirstData": 0, "clz_Torappu_DefaultCheckInData_CheckInDailyInfo": 0,
                "dict__int__clz_Torappu_DefaultCheckInData_CheckInDailyInfo": 0,
                "clz_Torappu_DefaultCheckInData_DynCheckInDailyInfo": 0,
                "dict__string__clz_Torappu_DefaultCheckInData_DynCheckInDailyInfo": 0,
                "clz_Torappu_DefaultCheckInData_OptionInfo": 0,
                "dict__string__clz_Torappu_DefaultCheckInData_OptionInfo": 0,
                "dict__string__list_clz_Torappu_ItemBundle": 0,
                "clz_Torappu_DefaultCheckInData_DynamicCheckInConsts": 0,
                "clz_Torappu_DefaultCheckInData_DynamicCheckInData": 0,
                "clz_Torappu_DefaultCheckInData_ExtraCheckinDailyInfo": 0, "clz_Torappu_DefaultCheckInData": 0,
                "dict__string__clz_Torappu_DefaultCheckInData": 0, "clz_Torappu_AllPlayerCheckinData_DailyInfo": 0,
                "dict__int__clz_Torappu_AllPlayerCheckinData_DailyInfo": 0,
                "clz_Torappu_AllPlayerCheckinData_PublicBehaviour": 0,
                "dict__string__clz_Torappu_AllPlayerCheckinData_PublicBehaviour": 0,
                "clz_Torappu_AllPlayerCheckinData_PersonalBehaviour": 0,
                "dict__string__clz_Torappu_AllPlayerCheckinData_PersonalBehaviour": 0,
                "clz_Torappu_AllPlayerCheckinData_ConstData": 0, "clz_Torappu_AllPlayerCheckinData": 0,
                "dict__string__clz_Torappu_AllPlayerCheckinData": 0, "clz_Torappu_VersusCheckInData_DailyInfo": 0,
                "dict__int__clz_Torappu_VersusCheckInData_DailyInfo": 0, "clz_Torappu_VersusCheckInData_VoteData": 0,
                "clz_Torappu_VersusCheckInData_TasteInfoData": 0,
                "dict__int__clz_Torappu_VersusCheckInData_TasteInfoData": 0,
                "clz_Torappu_VersusCheckInData_TasteRewardData": 0,
                "dict__enum__Torappu_VersusCheckInData_TasteType__clz_Torappu_VersusCheckInData_TasteRewardData": 0,
                "clz_Torappu_VersusCheckInData": 0, "dict__string__clz_Torappu_VersusCheckInData": 0,
                "clz_Torappu_Act3D0Data_CampBasicInfo": 0, "dict__string__clz_Torappu_Act3D0Data_CampBasicInfo": 0,
                "clz_Torappu_Act3D0Data_LimitedPoolDetailInfo_PoolItemInfo": 0,
                "clz_Torappu_Act3D0Data_LimitedPoolDetailInfo": 0,
                "dict__string__clz_Torappu_Act3D0Data_LimitedPoolDetailInfo": 0,
                "clz_Torappu_Act3D0Data_InfinitePoolDetailInfo_PoolItemInfo": 0,
                "clz_Torappu_Act3D0Data_InfinitePoolDetailInfo": 0,
                "dict__string__clz_Torappu_Act3D0Data_InfinitePoolDetailInfo": 0, "dict__string__int": 0,
                "clz_Torappu_Act3D0Data_InfinitePoolPercent": 0,
                "dict__string__clz_Torappu_Act3D0Data_InfinitePoolPercent": 0,
                "dict__string__clz_Torappu_ItemBundle": 0, "clz_Torappu_Act3D0Data_CampItemMapInfo": 0,
                "dict__string__clz_Torappu_Act3D0Data_CampItemMapInfo": 0, "clz_Torappu_Act3D0Data_ClueInfo": 0,
                "dict__string__clz_Torappu_Act3D0Data_ClueInfo": 0, "clz_Torappu_Act3D0Data_MileStoneInfo": 0,
                "clz_Torappu_Act3D0Data_GachaBoxInfo": 0, "clz_Torappu_Act3D0Data_CampInfo": 0,
                "dict__string__clz_Torappu_Act3D0Data_CampInfo": 0, "clz_Torappu_Act3D0Data_ZoneDescInfo": 0,
                "dict__string__clz_Torappu_Act3D0Data_ZoneDescInfo": 0, "clz_Torappu_CommonFavorUpInfo": 0,
                "dict__string__clz_Torappu_CommonFavorUpInfo": 0, "clz_Torappu_Act3D0Data": 0,
                "dict__string__clz_Torappu_Act3D0Data": 0, "clz_Torappu_Act4D0Data_MileStoneItemInfo": 0,
                "clz_Torappu_Act4D0Data_MileStoneStoryInfo": 0, "clz_Torappu_Act4D0Data_StoryInfo": 0,
                "clz_Torappu_Act4D0Data_StageJumpInfo": 0, "clz_Torappu_Act4D0Data": 0,
                "dict__string__clz_Torappu_Act4D0Data": 0, "clz_Torappu_MileStoneInfo": 0,
                "clz_Torappu_Act5D0Data_ZoneDescInfo": 0, "dict__string__clz_Torappu_Act5D0Data_ZoneDescInfo": 0,
                "clz_Torappu_Act5D0Data_MissionExtraInfo": 0,
                "dict__string__clz_Torappu_Act5D0Data_MissionExtraInfo": 0, "clz_Torappu_Act5D0Data": 0,
                "dict__string__clz_Torappu_Act5D0Data": 0, "clz_Torappu_Act5D1Data_RuneStageData": 0,
                "clz_Torappu_Act5D1Data_RuneRecurrentStateData": 0, "clz_Torappu_Act5D1Data_RuneUnlockData": 0,
                "dict__string__list_clz_Torappu_Act5D1Data_RuneUnlockData": 0,
                "clz_Torappu_Act5D1Data_RuneReleaseData": 0, "dict__string__bool": 0,
                "clz_Torappu_Act5D1Data_ShopGood": 0, "dict__string__clz_Torappu_Act5D1Data_ShopGood": 0,
                "clz_Torappu_Act5D1Data_ProgessGoodItem": 0,
                "dict__string__list_clz_Torappu_Act5D1Data_ProgessGoodItem": 0, "clz_Torappu_Act5D1Data_ShopData": 0,
                "clz_Torappu_RuneData_Selector": 0, "clz_Torappu_Blackboard_DataPair": 0, "clz_Torappu_RuneData": 0,
                "clz_Torappu_RuneTable_PackedRuneData": 0, "clz_Torappu_RuneTable_RuneStageExtraData": 0,
                "clz_Torappu_Act5D1Data": 0, "dict__string__clz_Torappu_Act5D1Data": 0,
                "clz_Torappu_ActivityCollectionData_CollectionInfo": 0,
                "clz_Torappu_ActivityCollectionData_Consts": 0, "clz_Torappu_ActivityCollectionData": 0,
                "dict__string__clz_Torappu_ActivityCollectionData": 0, "clz_Torappu_Act9D0Data_ZoneDescInfo": 0,
                "dict__string__clz_Torappu_Act9D0Data_ZoneDescInfo": 0, "clz_Torappu_Act9D0Data_FavorUpInfo": 0,
                "dict__string__clz_Torappu_Act9D0Data_FavorUpInfo": 0, "clz_Torappu_Act9D0Data_SubMissionInfo": 0,
                "dict__string__clz_Torappu_Act9D0Data_SubMissionInfo": 0,
                "clz_Torappu_Act9D0Data_ActivityNewsStyleInfo": 0, "clz_Torappu_Act9D0Data_ActivityNewsLine": 0,
                "clz_Torappu_Act9D0Data_ActivityNewsInfo": 0,
                "dict__string__clz_Torappu_Act9D0Data_ActivityNewsInfo": 0,
                "clz_Torappu_Act9D0Data_ActivityNewsServerInfo": 0,
                "dict__string__clz_Torappu_Act9D0Data_ActivityNewsServerInfo": 0,
                "clz_Torappu_Act9D0Data_Act9D0ConstData": 0, "clz_Torappu_Act9D0Data": 0,
                "dict__string__clz_Torappu_Act9D0Data": 0, "clz_Torappu_Act12SideData_ConstData": 0,
                "clz_Torappu_Act12SideData_ZoneAdditionData": 0, "clz_Torappu_Act12SideData_MissionDescInfo": 0,
                "dict__string__clz_Torappu_Act12SideData_MissionDescInfo": 0,
                "clz_Torappu_Act12SideData_MileStoneInfo": 0, "clz_Torappu_Act12SideData_PhotoInfo": 0,
                "dict__string__clz_Torappu_Act12SideData_PhotoInfo": 0,
                "clz_Torappu_Act12SideData_RecycleDialogData": 0,
                "dict__enum__Torappu_Act12SideData_RecycleDialogType__list_clz_Torappu_Act12SideData_RecycleDialogData": 0,
                "clz_Torappu_Act12SideData": 0, "dict__string__clz_Torappu_Act12SideData": 0, "list_int": 0,
                "clz_Torappu_Act13SideData_ConstData": 0, "clz_Torappu_Act13SideData_PrestigeData": 0,
                "dict__int__clz_Torappu_ItemBundle": 0, "clz_Torappu_Act13SideData_LongTermMissionGroupData": 0,
                "clz_Torappu_Act13SideData_OrgSectionData": 0, "clz_Torappu_Act13SideData_OrgData": 0,
                "dict__string__clz_Torappu_Act13SideData_OrgData": 0, "clz_Torappu_Act13SideData_PrincipalData": 0,
                "dict__string__clz_Torappu_Act13SideData_PrincipalData": 0,
                "clz_Torappu_Act13SideData_LongTermMissionData": 0,
                "dict__string__clz_Torappu_Act13SideData_LongTermMissionData": 0,
                "clz_Torappu_Act13SideData_DailyMissionData": 0,
                "clz_Torappu_Act13SideData_DailyMissionRewardGroupData": 0,
                "dict__string__clz_Torappu_Act13SideData_DailyMissionRewardGroupData": 0,
                "clz_Torappu_Act13SideData_ArchiveItemUnlockData": 0,
                "dict__string__clz_Torappu_Act13SideData_ArchiveItemUnlockData": 0,
                "clz_Torappu_ActivityTable_ActHiddenAreaPreposeStageData": 0,
                "clz_Torappu_ActivityTable_ActivityHiddenAreaData": 0,
                "dict__string__clz_Torappu_ActivityTable_ActivityHiddenAreaData": 0,
                "clz_Torappu_Act13SideData_ZoneAdditionData": 0,
                "dict__string__clz_Torappu_Act13SideData_ZoneAdditionData": 0, "clz_Torappu_Act13SideData": 0,
                "dict__string__clz_Torappu_Act13SideData": 0, "clz_Torappu_Act17sideData_PlaceData": 0,
                "dict__string__clz_Torappu_Act17sideData_PlaceData": 0, "clz_Torappu_Act17sideData_NodeInfoData": 0,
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
                "dict__string__clz_Torappu_Act17sideData_TechTreeData": 0,
                "clz_Torappu_Act17sideData_TechTreeBranchData": 0,
                "dict__string__clz_Torappu_Act17sideData_TechTreeBranchData": 0,
                "clz_Torappu_Act17sideData_MainlineChapterData": 0,
                "dict__string__clz_Torappu_Act17sideData_MainlineChapterData": 0,
                "clz_Torappu_Act17sideData_MainlineData": 0,
                "dict__string__clz_Torappu_Act17sideData_MainlineData": 0, "clz_Torappu_Act17sideData_ZoneData": 0,
                "clz_Torappu_Act17sideData_ConstData": 0, "clz_Torappu_Act17sideData": 0,
                "dict__string__clz_Torappu_Act17sideData": 0, "clz_Torappu_Act20SideData_ResidentCartData": 0,
                "dict__string__clz_Torappu_Act20SideData_ResidentCartData": 0, "clz_Torappu_Act20SideData": 0,
                "dict__string__clz_Torappu_Act20SideData": 0, "clz_Torappu_Act21SideData_ZoneAddtionData": 0,
                "dict__string__clz_Torappu_Act21SideData_ZoneAddtionData": 0,
                "clz_Torappu_Act21SideData_ConstData": 0, "clz_Torappu_Act21SideData": 0,
                "dict__string__clz_Torappu_Act21SideData": 0, "clz_Torappu_ActivityLoginData": 0,
                "dict__string__clz_Torappu_ActivityLoginData": 0, "clz_Torappu_ActivitySwitchCheckinConstData": 0,
                "clz_Torappu_ActivitySwitchCheckinRewardItemShowData": 0,
                "clz_Torappu_ActivitySwitchCheckinMainRewardShowData": 0,
                "clz_Torappu_ActivitySwitchCheckinRewardShowData": 0,
                "dict__string__clz_Torappu_ActivitySwitchCheckinRewardShowData": 0,
                "clz_Torappu_ActivitySwitchCheckinData": 0, "dict__string__clz_Torappu_ActivitySwitchCheckinData": 0,
                "clz_Torappu_ActivityMiniStoryData_ZoneDescInfo": 0,
                "dict__string__clz_Torappu_ActivityMiniStoryData_ZoneDescInfo": 0,
                "clz_Torappu_ActivityMiniStoryData_FavorUpInfo": 0,
                "dict__string__clz_Torappu_ActivityMiniStoryData_FavorUpInfo": 0,
                "clz_Torappu_ActivityMiniStoryData": 0, "dict__string__clz_Torappu_ActivityMiniStoryData": 0,
                "clz_Torappu_ActivityRoguelikeData_OuterBuffUnlockInfo": 0,
                "dict__int__clz_Torappu_ActivityRoguelikeData_OuterBuffUnlockInfo": 0,
                "clz_Torappu_ActivityRoguelikeData_OuterBuffUnlockInfoData": 0,
                "dict__string__clz_Torappu_ActivityRoguelikeData_OuterBuffUnlockInfoData": 0,
                "clz_Torappu_ActivityRoguelikeData_MileStoneItemInfo": 0,
                "clz_Torappu_ActivityTable_CustomUnlockCond": 0, "clz_Torappu_ActivityRoguelikeData": 0,
                "dict__string__clz_Torappu_ActivityRoguelikeData": 0,
                "clz_Torappu_ActivityInterlockData_StageAdditionData": 0,
                "dict__string__clz_Torappu_ActivityInterlockData_StageAdditionData": 0,
                "clz_Torappu_ActivityInterlockData_TreasureMonsterData": 0,
                "dict__string__clz_Torappu_ActivityInterlockData_TreasureMonsterData": 0,
                "clz_Torappu_SharedCharData_SharedCharSkillData": 0, "clz_Torappu_SharedCharData_CharEquipInfo": 0,
                "dict__string__clz_Torappu_SharedCharData_CharEquipInfo": 0, "clz_Torappu_SharedCharData_TmplData": 0,
                "dict__string__clz_Torappu_SharedCharData_TmplData": 0, "clz_Torappu_SharedCharData": 0,
                "clz_Torappu_ActivityInterlockData_MileStoneItemInfo": 0,
                "clz_Torappu_ActivityInterlockData_FinalStageProgressData": 0,
                "dict__string__list_clz_Torappu_ActivityInterlockData_FinalStageProgressData": 0,
                "clz_Torappu_ActivityInterlockData": 0, "dict__string__clz_Torappu_ActivityInterlockData": 0,
                "clz_Torappu_ActivityBossRushData_ZoneAdditionData": 0,
                "dict__string__clz_Torappu_ActivityBossRushData_ZoneAdditionData": 0,
                "dict__enum__Torappu_ActivityBossRushData_BossRushStageType__string": 0, "list_string": 0,
                "clz_Torappu_ActivityBossRushData_BossRushStageGroupData": 0,
                "dict__string__clz_Torappu_ActivityBossRushData_BossRushStageGroupData": 0,
                "clz_Torappu_ActivityBossRushData_BossRushStageAdditionData": 0,
                "dict__string__clz_Torappu_ActivityBossRushData_BossRushStageAdditionData": 0,
                "clz_Torappu_ActivityBossRushData_DisplayDetailRewards": 0,
                "clz_Torappu_ActivityBossRushData_BossRushDropInfo": 0,
                "dict__int__clz_Torappu_ActivityBossRushData_BossRushDropInfo": 0,
                "dict__string__list_dict__int__clz_Torappu_ActivityBossRushData_BossRushDropInfo": 0,
                "clz_Torappu_ActivityBossRushData_BossRushMissionAdditionData": 0,
                "dict__string__clz_Torappu_ActivityBossRushData_BossRushMissionAdditionData": 0,
                "clz_Torappu_ActivityBossRushData_BossRushTeamData": 0,
                "dict__string__clz_Torappu_ActivityBossRushData_BossRushTeamData": 0,
                "clz_Torappu_ActivityBossRushData_RelicData": 0, "clz_Torappu_ActivityBossRushData_RelicLevelInfo": 0,
                "dict__int__clz_Torappu_ActivityBossRushData_RelicLevelInfo": 0,
                "clz_Torappu_ActivityBossRushData_RelicLevelInfoData": 0,
                "dict__string__clz_Torappu_ActivityBossRushData_RelicLevelInfoData": 0,
                "clz_Torappu_ActivityBossRushData_BossRushMileStoneData": 0,
                "clz_Torappu_ActivityBossRushData_ConstData": 0, "clz_Torappu_ActivityBossRushData": 0,
                "dict__string__clz_Torappu_ActivityBossRushData": 0,
                "clz_Torappu_ActivityFloatParadeData_ConstData": 0,
                "clz_Torappu_ActivityFloatParadeData_DailyData": 0,
                "clz_Torappu_ActivityFloatParadeData_RewardPool": 0,
                "dict__string__clz_Torappu_ActivityFloatParadeData_RewardPool": 0,
                "dict__string__list_dict__string__clz_Torappu_ActivityFloatParadeData_RewardPool": 0,
                "dict__string__float": 0, "clz_Torappu_ActivityFloatParadeData_Tactic": 0,
                "clz_Torappu_ActivityFloatParadeData_GroupData": 0,
                "dict__string__clz_Torappu_ActivityFloatParadeData_GroupData": 0,
                "clz_Torappu_ActivityFloatParadeData": 0, "dict__string__clz_Torappu_ActivityFloatParadeData": 0,
                "clz_Torappu_ActivityMainlineBuffData_MissionGroupData": 0,
                "dict__string__clz_Torappu_ActivityMainlineBuffData_MissionGroupData": 0,
                "clz_Torappu_ActivityMainlineBuffData_PeriodData_StepData": 0,
                "clz_Torappu_ActivityMainlineBuffData_PeriodData": 0,
                "clz_Torappu_ActivityMainlineBuffData_ConstData": 0, "clz_Torappu_ActivityMainlineBuffData": 0,
                "dict__string__clz_Torappu_ActivityMainlineBuffData": 0, "clz_Torappu_Act24SideData_ToolData": 0,
                "dict__string__clz_Torappu_Act24SideData_ToolData": 0, "clz_Torappu_Act24SideData_MealData": 0,
                "dict__string__clz_Torappu_Act24SideData_MealData": 0, "clz_Torappu_Act24SideData_MeldingItemData": 0,
                "dict__string__clz_Torappu_Act24SideData_MeldingItemData": 0,
                "clz_Torappu_Act24SideData_MeldingGachaBoxData": 0,
                "dict__string__clz_Torappu_Act24SideData_MeldingGachaBoxData": 0,
                "clz_Torappu_Act24SideData_MeldingGachaBoxGoodData": 0,
                "dict__string__list_clz_Torappu_Act24SideData_MeldingGachaBoxGoodData": 0,
                "clz_Torappu_Act24SideData_ZoneAdditionData": 0,
                "dict__string__clz_Torappu_Act24SideData_ZoneAdditionData": 0, "clz_Torappu_QuestStageData": 0,
                "clz_Torappu_Act24SideData_MissionExtraData": 0,
                "dict__string__clz_Torappu_Act24SideData_MissionExtraData": 0, "clz_Torappu_WeightItemBundle": 0,
                "list_clz_Torappu_WeightItemBundle": 0, "clz_Torappu_StageData_DisplayRewards": 0,
                "clz_Torappu_StageData_DisplayDetailRewards": 0, "clz_Torappu_StageData_StageDropInfo": 0,
                "dict__string__clz_Torappu_StageData_StageDropInfo": 0, "dict__string__list_string": 0,
                "clz_Torappu_Act24SideData_HuntDatabaseData": 0,
                "dict__string__clz_Torappu_Act24SideData_HuntDatabaseData": 0,
                "clz_Torappu_Act24SideData_ConstData": 0, "clz_Torappu_Act24SideData": 0,
                "dict__string__clz_Torappu_Act24SideData": 0, "clz_Torappu_Act25SideData_ConstData": 0,
                "clz_Torappu_Act25SideData_ZoneDescInfo": 0,
                "dict__string__clz_Torappu_Act25SideData_ZoneDescInfo": 0,
                "clz_Torappu_Act25SideData_ArchiveItemData": 0,
                "dict__string__clz_Torappu_Act25SideData_ArchiveItemData": 0,
                "clz_Torappu_Act25SideData_ArchiveMapInfoData": 0,
                "dict__string__clz_Torappu_Act25SideData_ArchiveMapInfoData": 0,
                "clz_Torappu_Act25SideData_AreaInfoData": 0,
                "dict__string__clz_Torappu_Act25SideData_AreaInfoData": 0,
                "clz_Torappu_Act25SideData_AreaMissionData": 0,
                "dict__string__clz_Torappu_Act25SideData_AreaMissionData": 0,
                "clz_Torappu_Act25SideData_BattlePerformanceData": 0,
                "dict__string__clz_Torappu_Act25SideData_BattlePerformanceData": 0,
                "clz_Torappu_Act25SideData_KeyData": 0, "dict__string__clz_Torappu_Act25SideData_KeyData": 0,
                "clz_Torappu_Act25SideData_FogUnlockData": 0,
                "dict__string__clz_Torappu_Act25SideData_FogUnlockData": 0,
                "clz_Torappu_Act25SideData_DailyFarmData": 0, "clz_Torappu_Act25SideData": 0,
                "dict__string__clz_Torappu_Act25SideData": 0, "clz_Torappu_Act27SideData_Act27SideGoodData": 0,
                "dict__string__clz_Torappu_Act27SideData_Act27SideGoodData": 0,
                "clz_Torappu_Act27SideData_Act27SideMileStoneData": 0,
                "clz_Torappu_Act27SideData_Act27SideGoodLaunchData": 0,
                "clz_Torappu_Act27SideData_Act27SideShopData": 0,
                "dict__string__clz_Torappu_Act27SideData_Act27SideShopData": 0,
                "clz_Torappu_Act27SideData_Act27SideInquireData": 0,
                "clz_Torappu_Act27SideData_Act27SideDynEntrySwitchData": 0,
                "clz_Torappu_Act27SideData_Act27sideZoneAdditionData": 0,
                "dict__string__clz_Torappu_Act27SideData_Act27sideZoneAdditionData": 0,
                "clz_Torappu_Act27SideData_Act27SideMileStoneFurniRewardData": 0,
                "clz_Torappu_Act27SideData_Act27SideConstData": 0, "clz_Torappu_Act27SideData": 0,
                "dict__string__clz_Torappu_Act27SideData": 0, "clz_Torappu_Act42D0Data_Act42D0AreaInfoData": 0,
                "dict__string__clz_Torappu_Act42D0Data_Act42D0AreaInfoData": 0,
                "clz_Torappu_Act42D0Data_Act42D0StageInfoData": 0,
                "dict__string__clz_Torappu_Act42D0Data_Act42D0StageInfoData": 0,
                "clz_Torappu_Act42D0Data_Act42D0EffectGroupInfoData": 0,
                "dict__string__clz_Torappu_Act42D0Data_Act42D0EffectGroupInfoData": 0,
                "clz_Torappu_Act42D0Data_Act42D0EffectInfoData": 0,
                "dict__string__clz_Torappu_Act42D0Data_Act42D0EffectInfoData": 0,
                "clz_Torappu_Act42D0Data_Act42D0ChallengeMissionData": 0,
                "clz_Torappu_Act42D0Data_Act42D0ChallengeInfoData": 0,
                "dict__string__clz_Torappu_Act42D0Data_Act42D0ChallengeInfoData": 0,
                "clz_Torappu_Act42D0Data_Act42D0RatingInfoData": 0,
                "clz_Torappu_Act42D0Data_Act42D0StageRatingInfoData": 0,
                "dict__string__clz_Torappu_Act42D0Data_Act42D0StageRatingInfoData": 0,
                "clz_Torappu_Act42D0Data_Act42D0MilestoneData": 0, "clz_Torappu_Act42D0Data_Act42D0ConstData": 0,
                "clz_Torappu_Act42D0Data": 0, "dict__string__clz_Torappu_Act42D0Data": 0,
                "clz_Torappu_Act29SideData_Act29SideFragData": 0,
                "dict__string__clz_Torappu_Act29SideData_Act29SideFragData": 0,
                "clz_Torappu_Act29SideData_Act29SideOrcheData": 0,
                "dict__string__clz_Torappu_Act29SideData_Act29SideOrcheData": 0,
                "clz_Torappu_Act29SideData_Act29SideProductGroupData": 0,
                "dict__string__clz_Torappu_Act29SideData_Act29SideProductGroupData": 0,
                "clz_Torappu_Act29SideData_Act29SideProductData": 0,
                "dict__string__clz_Torappu_Act29SideData_Act29SideProductData": 0,
                "clz_Torappu_Act29SideData_Act29SideFormData": 0,
                "dict__string__clz_Torappu_Act29SideData_Act29SideFormData": 0,
                "clz_Torappu_Act29SideData_Act29SideInvestResultData": 0,
                "dict__string__clz_Torappu_Act29SideData_Act29SideInvestResultData": 0,
                "clz_Torappu_Act29SideData_Act29SideInvestData": 0,
                "dict__string__clz_Torappu_Act29SideData_Act29SideInvestData": 0,
                "clz_Torappu_Act29SideData_Act29SideConstData": 0,
                "clz_Torappu_Act29SideData_Act29SideZoneAdditionData": 0,
                "dict__string__clz_Torappu_Act29SideData_Act29SideZoneAdditionData": 0,
                "clz_Torappu_Act29SideData_Act29SideMusicData": 0, "clz_Torappu_Act29SideData": 0,
                "dict__string__clz_Torappu_Act29SideData": 0, "clz_Torappu_ActivityYear5GeneralConstData": 0,
                "clz_Torappu_ActivityYear5GeneralUnlimitedApRewardData": 0, "clz_Torappu_ActivityYear5GeneralData": 0,
                "dict__string__clz_Torappu_ActivityYear5GeneralData": 0,
                "clz_Torappu_Act35SideData_Act35SideChallengeData": 0,
                "dict__string__clz_Torappu_Act35SideData_Act35SideChallengeData": 0,
                "clz_Torappu_Act35SideData_Act35SideRoundData": 0,
                "dict__string__clz_Torappu_Act35SideData_Act35SideRoundData": 0,
                "clz_Torappu_Act35SideData_Act35SideChallengeTaskData": 0,
                "dict__string__clz_Torappu_Act35SideData_Act35SideChallengeTaskData": 0,
                "clz_Torappu_Act35SideData_Act35sideCardMaterialData": 0,
                "clz_Torappu_Act35SideData_Act35SideCardLevelData": 0,
                "clz_Torappu_Act35SideData_Act35SideCardData": 0,
                "dict__string__clz_Torappu_Act35SideData_Act35SideCardData": 0,
                "clz_Torappu_Act35SideData_Act35SideMaterialData": 0,
                "dict__string__clz_Torappu_Act35SideData_Act35SideMaterialData": 0,
                "clz_Torappu_Act35SideData_Act35SideDialogueData": 0,
                "clz_Torappu_Act35SideData_Act35SideDialogueGroupData": 0,
                "dict__string__clz_Torappu_Act35SideData_Act35SideDialogueGroupData": 0,
                "clz_Torappu_Act35SideData_Act35SideMileStoneGrandRewardInfo": 0,
                "clz_Torappu_Act35SideData_Act35SideConstData": 0,
                "clz_Torappu_Act35SideData_Act35SideMileStoneData": 0,
                "clz_Torappu_Act35SideData_Act35SideZoneAdditionData": 0,
                "dict__string__clz_Torappu_Act35SideData_Act35SideZoneAdditionData": 0,
                "clz_Torappu_Act35SideData": 0, "dict__string__clz_Torappu_Act35SideData": 0,
                "clz_Torappu_ActVecBreakV2BossData": 0, "clz_Torappu_ActVecBreakV2OffenseStageData": 0,
                "dict__string__clz_Torappu_ActVecBreakV2OffenseStageData": 0,
                "clz_Torappu_ActVecBreakV2HardStageData": 0,
                "dict__string__clz_Torappu_ActVecBreakV2HardStageData": 0,
                "clz_Torappu_ActVecBreakV2DefenseBasicData": 0,
                "dict__string__clz_Torappu_ActVecBreakV2DefenseBasicData": 0,
                "clz_Torappu_ActVecBreakV2DefenseDetailData": 0,
                "dict__string__clz_Torappu_ActVecBreakV2DefenseDetailData": 0, "clz_Torappu_ActVecBreakV2ZoneData": 0,
                "dict__string__clz_Torappu_ActVecBreakV2ZoneData": 0, "clz_Torappu_ActVecBreakV2DefenseGroupData": 0,
                "dict__string__clz_Torappu_ActVecBreakV2DefenseGroupData": 0,
                "clz_Torappu_ActVecBreakV2BattleBuffData": 0,
                "dict__string__clz_Torappu_ActVecBreakV2BattleBuffData": 0,
                "clz_Torappu_ActVecBreakV2MilestoneItemData": 0,
                "clz_Torappu_ActVecBreakV2StageRewardData_LimitedRewardData": 0,
                "clz_Torappu_ActVecBreakV2StageRewardData": 0,
                "dict__string__clz_Torappu_ActVecBreakV2StageRewardData": 0, "clz_Torappu_ActVecBreakV2ConstData": 0,
                "clz_Torappu_ActVecBreakV2ScheduleBlockData": 0, "clz_Torappu_ActVecBreakV2Data": 0,
                "dict__string__clz_Torappu_ActVecBreakV2Data": 0,
                "clz_Torappu_Act36SideData_Act36SideZoneAdditionData": 0,
                "dict__string__clz_Torappu_Act36SideData_Act36SideZoneAdditionData": 0,
                "clz_Torappu_Act36SideData_Act36SideEnemyHandbookData": 0,
                "dict__string__clz_Torappu_Act36SideData_Act36SideEnemyHandbookData": 0,
                "clz_Torappu_Act36SideData_Act36SideTokenHandbookData": 0,
                "dict__string__clz_Torappu_Act36SideData_Act36SideTokenHandbookData": 0,
                "clz_Torappu_Act36SideData_Act36SideConstData": 0, "clz_Torappu_Act36SideData": 0,
                "dict__string__clz_Torappu_Act36SideData": 0,
                "clz_Torappu_Act38SideData_Act38SideZoneAdditionData": 0,
                "dict__string__clz_Torappu_Act38SideData_Act38SideZoneAdditionData": 0,
                "clz_Torappu_Act38SideData_Act38SidePuzzleInfo": 0,
                "dict__string__clz_Torappu_Act38SideData_Act38SidePuzzleInfo": 0,
                "clz_Torappu_Act38SideData_Act38SideNpcDialogData": 0, "clz_Torappu_Act38SideData_ConstData": 0,
                "clz_Torappu_Act38SideData_Act38SidePuzzleGroupFocusData": 0,
                "dict__string__clz_Torappu_Act38SideData_Act38SidePuzzleGroupFocusData": 0,
                "clz_Torappu_Act38SideData": 0, "dict__string__clz_Torappu_Act38SideData": 0,
                "clz_Torappu_ActArcadeData_ArcadeStageRankRewardLevelData": 0,
                "clz_Torappu_ActArcadeData_ArcadeStageRankRewardData": 0,
                "clz_Torappu_ActArcadeData_ArcadeStageAdditionalData": 0,
                "dict__string__clz_Torappu_ActArcadeData_ArcadeStageAdditionalData": 0,
                "clz_Torappu_ActArcadeData_ArcadeZoneAdditionalData": 0,
                "dict__string__clz_Torappu_ActArcadeData_ArcadeZoneAdditionalData": 0,
                "clz_Torappu_ActArcadeData_ArcadeBadgeTierData": 0,
                "dict__string__clz_Torappu_ActArcadeData_ArcadeBadgeTierData": 0,
                "clz_Torappu_ActArcadeData_ArcadeBadgeData": 0,
                "dict__string__clz_Torappu_ActArcadeData_ArcadeBadgeData": 0,
                "clz_Torappu_ActArcadeData_ArcadeBadgeTypeData": 0,
                "dict__string__clz_Torappu_ActArcadeData_ArcadeBadgeTypeData": 0,
                "clz_Torappu_ActArcadeData_ArcadeMilestoneItemData": 0,
                "clz_Torappu_ActArcadeData_ArcadeConstData": 0, "clz_Torappu_ActArcadeData": 0,
                "dict__string__clz_Torappu_ActArcadeData": 0, "clz_Torappu_ActMultiV3SelectStepData": 0,
                "clz_Torappu_ActMultiV3SquadInfoData": 0, "clz_Torappu_ActMultiV3IdentityData": 0,
                "clz_Torappu_ActMultiV3SquadEffectData_Token": 0, "clz_Torappu_ActMultiV3SquadEffectData": 0,
                "clz_Torappu_ActMultiV3TargetMissionData": 0,
                "dict__string__clz_Torappu_ActMultiV3TargetMissionData": 0, "clz_Torappu_ActMultiV3MapTypeData": 0,
                "dict__string__clz_Torappu_ActMultiV3MapTypeData": 0, "clz_Torappu_ActMultiV3MapData": 0,
                "dict__string__clz_Torappu_ActMultiV3MapData": 0, "clz_Torappu_ActMultiV3MapModeData": 0,
                "dict__string__clz_Torappu_ActMultiV3MapModeData": 0, "clz_Torappu_ActMultiV3MapDiffData": 0,
                "dict__string__clz_Torappu_ActMultiV3MapDiffData": 0, "clz_Torappu_ActMultiV3TitleData": 0,
                "dict__string__clz_Torappu_ActMultiV3TitleData": 0, "clz_Torappu_ActMultiV3PhotoSlotData": 0,
                "clz_Torappu_ActMultiV3PhotoTypeData": 0, "dict__string__clz_Torappu_ActMultiV3PhotoTypeData": 0,
                "clz_Torappu_ActMultiV3WeeklyPhotoRewardData": 0,
                "dict__string__clz_Torappu_ActMultiV3WeeklyPhotoRewardData": 0,
                "clz_Torappu_ActMultiV3MatchPosUnlockCond": 0, "clz_Torappu_ActMultiV3MatchPosData": 0,
                "dict__string__clz_Torappu_ActMultiV3MatchPosData": 0, "clz_Torappu_ActMultiV3StarRewardData": 0,
                "clz_Torappu_ActMultiV3DiffStarRewardData": 0,
                "dict__string__clz_Torappu_ActMultiV3DiffStarRewardData": 0, "clz_Torappu_ActMultiV3MilestoneData": 0,
                "clz_Torappu_ActMultiV3TipsData": 0, "clz_Torappu_CommonReportPlayerData": 0,
                "clz_Torappu_ActMultiV3TempCharData": 0, "clz_Torappu_ActMultiV3ConstToastData": 0,
                "clz_Torappu_ActMultiV3ConstData_PingCond": 0, "clz_Torappu_ActMultiV3InverseUnlockCond": 0,
                "clz_Torappu_ActMultiV3ConstData": 0, "clz_Torappu_ActMultiV3SailBoatLevelPoolData": 0,
                "dict__string__clz_Torappu_ActMultiV3SailBoatLevelPoolData": 0,
                "clz_Torappu_ActMultiV3SailBoatBlockPoolData": 0,
                "dict__string__list_clz_Torappu_ActMultiV3SailBoatBlockPoolData": 0,
                "clz_Torappu_ActMultiV3SailBoatBlockInfoData": 0,
                "dict__string__clz_Torappu_ActMultiV3SailBoatBlockInfoData": 0, "clz_Torappu_ActMultiV3Data": 0,
                "dict__string__clz_Torappu_ActMultiV3Data": 0, "clz_Torappu_ActMainSSZoneAdditionData": 0,
                "dict__string__clz_Torappu_ActMainSSZoneAdditionData": 0, "clz_Torappu_ActMainSSData": 0,
                "dict__string__clz_Torappu_ActMainSSData": 0, "clz_Torappu_ActivityEnemyDuelMilestoneItemData": 0,
                "clz_Torappu_ActivityEnemyDuelModeData": 0, "dict__string__clz_Torappu_ActivityEnemyDuelModeData": 0,
                "clz_Torappu_ActivityEnemyDuelRoundData": 0,
                "dict__string__clz_Torappu_ActivityEnemyDuelRoundData": 0, "clz_Torappu_ActivityEnemyDuelPoolData": 0,
                "dict__string__clz_Torappu_ActivityEnemyDuelPoolData": 0, "clz_Torappu_ActivityEnemyDuelNpcData": 0,
                "dict__string__clz_Torappu_ActivityEnemyDuelNpcData": 0,
                "clz_Torappu_ActivityEnemyDuelNpcSelectorData": 0,
                "clz_Torappu_ActivityEnemyDuelNpcSelectorGroupData": 0,
                "dict__string__clz_Torappu_ActivityEnemyDuelNpcSelectorGroupData": 0,
                "clz_Torappu_ActivityEnemyDuelEnemyData": 0,
                "dict__string__clz_Torappu_ActivityEnemyDuelEnemyData": 0,
                "clz_Torappu_ActivityEnemyDuelExtraScoreData": 0,
                "clz_Torappu_ActivityEnemyDuelExtraScoreGroupData": 0,
                "dict__string__clz_Torappu_ActivityEnemyDuelExtraScoreGroupData": 0,
                "clz_Torappu_ActivityEnemyDuelAnnounceData": 0, "clz_Torappu_ActivityEnemyDuelSingleCommentData": 0,
                "dict__string__clz_Torappu_ActivityEnemyDuelSingleCommentData": 0,
                "dict__string__list_dict__string__clz_Torappu_ActivityEnemyDuelSingleCommentData": 0,
                "clz_Torappu_ActivityEnemyDuelConstData_PingCond": 0, "clz_Torappu_ActivityEnemyDuelConstData": 0,
                "clz_Torappu_ActivityEnemyDuelConstToastData": 0, "clz_Torappu_ActivityEnemyDuelTipsData": 0,
                "clz_Torappu_ActivityEnemyDuelData": 0, "dict__string__clz_Torappu_ActivityEnemyDuelData": 0,
                "clz_Torappu_Act42SideData_Act42SideTrustorData": 0,
                "dict__string__clz_Torappu_Act42SideData_Act42SideTrustorData": 0,
                "clz_Torappu_Act42SideData_Act42SideTaskData": 0,
                "dict__string__clz_Torappu_Act42SideData_Act42SideTaskData": 0,
                "clz_Torappu_Act42SideData_Act42SideGunData": 0,
                "dict__string__clz_Torappu_Act42SideData_Act42SideGunData": 0,
                "clz_Torappu_Act42SideData_Act42SideFileData": 0,
                "dict__string__clz_Torappu_Act42SideData_Act42SideFileData": 0,
                "clz_Torappu_Act42SideData_Act42SideDailyRewardData": 0,
                "clz_Torappu_Act42SideData_Act42SideConstData": 0,
                "clz_Torappu_Act42SideData_Act42SideZoneAdditionData": 0,
                "dict__string__clz_Torappu_Act42SideData_Act42SideZoneAdditionData": 0,
                "clz_Torappu_Act42SideData": 0, "dict__string__clz_Torappu_Act42SideData": 0,
                "clz_Torappu_Act44SideData_Act44SideZoneAdditionData": 0,
                "dict__string__clz_Torappu_Act44SideData_Act44SideZoneAdditionData": 0,
                "clz_Torappu_Act44SideData_Act44SideCustomerData": 0,
                "dict__string__clz_Torappu_Act44SideData_Act44SideCustomerData": 0,
                "clz_Torappu_Act44SideData_Act44SideTagData": 0,
                "dict__string__clz_Torappu_Act44SideData_Act44SideTagData": 0,
                "clz_Torappu_Act44SideData_Act44SideChoiceData": 0,
                "dict__string__clz_Torappu_Act44SideData_Act44SideChoiceData": 0,
                "clz_Torappu_Act44SideData_Act44SideNewsData": 0,
                "dict__string__clz_Torappu_Act44SideData_Act44SideNewsData": 0,
                "clz_Torappu_Act44SideData_Act44SideInsightData": 0,
                "dict__string__clz_Torappu_Act44SideData_Act44SideInsightData": 0,
                "clz_Torappu_Act44SideData_Act44SideMileStoneData": 0,
                "clz_Torappu_Act44SideData_Act44SideMilestoneSpecialRewardInfo": 0,
                "clz_Torappu_Act44SideData_Act44SideConstData": 0, "clz_Torappu_Act44SideData": 0,
                "dict__string__clz_Torappu_Act44SideData": 0, "clz_Torappu_Act1VHalfIdleGachaPoolData_ConsumeData": 0,
                "clz_Torappu_Act1VHalfIdleGachaPoolData": 0,
                "dict__string__clz_Torappu_Act1VHalfIdleGachaPoolData": 0,
                "clz_Torappu_Act1VHalfIdleGachaCharData": 0,
                "dict__string__clz_Torappu_Act1VHalfIdleGachaCharData": 0, "dict__string__list_int": 0,
                "clz_Torappu_Act1VHalfIdlePlotTypeData": 0, "dict__string__clz_Torappu_Act1VHalfIdlePlotTypeData": 0,
                "clz_Torappu_Act1VHalfIdlePlotData_ItemDropData": 0,
                "clz_Torappu_Act1VHalfIdlePlotData_PlotCombineData_CombineItemData": 0,
                "clz_Torappu_Act1VHalfIdlePlotData_PlotCombineData": 0, "clz_Torappu_Act1VHalfIdlePlotData": 0,
                "dict__string__clz_Torappu_Act1VHalfIdlePlotData": 0,
                "clz_Torappu_Act1VHalfIdleStageProductionData_ItemProductionData": 0,
                "dict__string__clz_Torappu_Act1VHalfIdleStageProductionData_ItemProductionData": 0,
                "clz_Torappu_Act1VHalfIdleStageProductionData": 0,
                "dict__string__clz_Torappu_Act1VHalfIdleStageProductionData": 0,
                "clz_Torappu_Act1VHalfIdleCharRankData_CharRankData": 0, "clz_Torappu_Act1VHalfIdleCharRankData": 0,
                "dict__string__clz_Torappu_Act1VHalfIdleCharRankData": 0,
                "clz_Torappu_Act1VHalfIdleCharEvolveData_EvolveData": 0,
                "dict__string__clz_Torappu_Act1VHalfIdleCharEvolveData_EvolveData": 0,
                "clz_Torappu_Act1VHalfIdleCharEvolveData_ProfessionCharEvolveData": 0,
                "dict__string__clz_Torappu_Act1VHalfIdleCharEvolveData_ProfessionCharEvolveData": 0,
                "clz_Torappu_Act1VHalfIdleCharEvolveData": 0,
                "dict__string__clz_Torappu_Act1VHalfIdleCharEvolveData": 0,
                "clz_Torappu_Act1VHalfIdleCharMaxRankData_MaxRankData": 0,
                "dict__string__clz_Torappu_Act1VHalfIdleCharMaxRankData_MaxRankData": 0,
                "clz_Torappu_Act1VHalfIdleCharMaxRankData": 0,
                "dict__string__clz_Torappu_Act1VHalfIdleCharMaxRankData": 0,
                "clz_Torappu_Act1VHalfIdleCharSkillRankData_SkillRankData": 0,
                "clz_Torappu_Act1VHalfIdleCharSkillRankData": 0,
                "dict__string__clz_Torappu_Act1VHalfIdleCharSkillRankData": 0,
                "clz_Torappu_Act1VHalfIdleTechTreeData_Effect": 0, "clz_Torappu_Act1VHalfIdleTechTreeData": 0,
                "dict__string__clz_Torappu_Act1VHalfIdleTechTreeData": 0, "clz_Torappu_Act1VHalfIdleCharBuffInfo": 0,
                "clz_Torappu_Act1VHalfIdleCharBuffData": 0, "clz_Torappu_Act1VHalfIdleMilestoneItemData": 0,
                "clz_Torappu_Act1VHalfIdleGachaPoolTypeData": 0, "clz_Torappu_Act1VHalfIdleEnemyPreloadMeta": 0,
                "clz_Torappu_Act1VHalfIdleConstData_ProfessionDesc": 0, "clz_Torappu_Act1VHalfIdleConstData": 0,
                "clz_UnityEngine_Vector2": 0, "clz_Torappu_Act1VHalfIdleDiagramData_PointPosData": 0,
                "dict__string__clz_Torappu_Act1VHalfIdleDiagramData_PointPosData": 0,
                "clz_Torappu_Act1VHalfIdleDiagramData_LinePosData": 0,
                "dict__string__clz_Torappu_Act1VHalfIdleDiagramData_LinePosData": 0,
                "clz_Torappu_Act1VHalfIdleDiagramData_LineRelationData": 0,
                "dict__string__clz_Torappu_Act1VHalfIdleDiagramData_LineRelationData": 0,
                "clz_Torappu_Act1VHalfIdleDiagramData_NodePointData": 0,
                "dict__string__clz_Torappu_Act1VHalfIdleDiagramData_NodePointData": 0,
                "clz_Torappu_Act1VHalfIdleDiagramData": 0, "clz_Torappu_Act1VHalfIdleEnemyDropBundle": 0,
                "dict__string__clz_Torappu_Act1VHalfIdleEnemyDropBundle": 0,
                "clz_Torappu_Act1VWeightedBattleItemPool": 0, "clz_Torappu_Act1VBattleItemDropSlot": 0,
                "dict__string__list_clz_Torappu_Act1VBattleItemDropSlot": 0,
                "clz_Torappu_Act1VWeightedResItemBundle": 0,
                "dict__string__list_clz_Torappu_Act1VWeightedResItemBundle": 0,
                "clz_Torappu_Act1VHalfIdleWeightedBattleEquip": 0,
                "dict__string__list_clz_Torappu_Act1VHalfIdleWeightedBattleEquip": 0,
                "clz_Torappu_Act1VHalfIdleEquipData": 0, "dict__int__list_clz_Torappu_Act1VHalfIdleEquipData": 0,
                "dict__string__list_dict__int__list_clz_Torappu_Act1VHalfIdleEquipData": 0,
                "clz_Torappu_Act1VHalfIdleTrapMeta": 0, "dict__string__clz_Torappu_Act1VHalfIdleTrapMeta": 0,
                "clz_Torappu_Act1VHalfIdleData": 0, "dict__string__clz_Torappu_Act1VHalfIdleData": 0,
                "clz_Torappu_Act45SideData_Act45SideCharData": 0,
                "dict__string__clz_Torappu_Act45SideData_Act45SideCharData": 0,
                "clz_Torappu_Act45SideData_Act45SideMailData": 0,
                "dict__string__clz_Torappu_Act45SideData_Act45SideMailData": 0,
                "clz_Torappu_Act45SideData_Act45SideConstData": 0,
                "clz_Torappu_Act45SideData_Act45SideZoneAdditionData": 0,
                "dict__string__clz_Torappu_Act45SideData_Act45SideZoneAdditionData": 0,
                "clz_Torappu_Act45SideData": 0, "dict__string__clz_Torappu_Act45SideData": 0,
                "clz_Torappu_ActRecruitOnlyData_RecruitOnlyItemData": 0, "clz_Torappu_ActRecruitOnlyData": 0,
                "dict__string__clz_Torappu_ActRecruitOnlyData": 0,
                "clz_Torappu_Act46SideData_Act46SideZoneAdditionData": 0,
                "dict__string__clz_Torappu_Act46SideData_Act46SideZoneAdditionData": 0,
                "clz_Torappu_Act46SideData_Act46SideMonopolyStageData": 0,
                "dict__string__clz_Torappu_Act46SideData_Act46SideMonopolyStageData": 0,
                "clz_Torappu_Act46SideData_Act46SideMonopolyBuffData": 0,
                "dict__string__clz_Torappu_Act46SideData_Act46SideMonopolyBuffData": 0,
                "clz_Torappu_Act46SideData_Act46SideSettleDialogData": 0,
                "dict__string__list_clz_Torappu_Act46SideData_Act46SideSettleDialogData": 0,
                "dict__string__list_dict__string__list_clz_Torappu_Act46SideData_Act46SideSettleDialogData": 0,
                "clz_Torappu_Act46SideData_Act46SideConstData": 0,
                "clz_Torappu_Act46SideData_Act46SideMonopolyResourceItemData": 0,
                "dict__string__clz_Torappu_Act46SideData_Act46SideMonopolyResourceItemData": 0,
                "clz_Torappu_Act46SideData": 0, "dict__string__clz_Torappu_Act46SideData": 0,
                "clz_Torappu_ActAutoChessData_ActAutoChessModeData": 0,
                "dict__string__clz_Torappu_ActAutoChessData_ActAutoChessModeData": 0,
                "clz_Torappu_ActAutoChessData_ActAutoChessModeGroupData": 0,
                "dict__string__clz_Torappu_ActAutoChessData_ActAutoChessModeGroupData": 0,
                "dict__string__enum__Torappu_RarityRank": 0,
                "clz_Torappu_ActAutoChessData_ActAutoChessShopLevelDisplayData": 0,
                "dict__int__clz_Torappu_ActAutoChessData_ActAutoChessShopLevelDisplayData": 0,
                "clz_Torappu_ActAutoChessData_ActAutoChessStageData": 0,
                "dict__string__clz_Torappu_ActAutoChessData_ActAutoChessStageData": 0,
                "clz_Torappu_ActAutoChessData_ActAutochessSpecialEnemyTypeEntry": 0,
                "dict__string__clz_Torappu_ActAutoChessData_ActAutochessSpecialEnemyTypeEntry": 0,
                "clz_Torappu_ActivityCommonMilestoneData": 0, "clz_Torappu_ActivityPeriodicalRewardConf": 0,
                "dict__string__clz_Torappu_ActivityPeriodicalRewardConf": 0,
                "clz_Torappu_ActAutoChessData_ActAutoChessPlayerTitleData": 0,
                "dict__string__clz_Torappu_ActAutoChessData_ActAutoChessPlayerTitleData": 0,
                "clz_Torappu_ActAutoChessData_ActAutoChessShopCharChessInfoData": 0,
                "dict__int__list_clz_Torappu_ActAutoChessData_ActAutoChessShopCharChessInfoData": 0,
                "dict__int__int": 0, "clz_Torappu_ActAutoChessData_ActAutoChessConstData": 0,
                "clz_Torappu_UI_TemplateShop_TemplateShopData_ShopGood": 0,
                "dict__string__clz_Torappu_UI_TemplateShop_TemplateShopData_ShopGood": 0,
                "clz_Torappu_UI_TemplateShop_TemplateShopData_ProgessGoodItem": 0,
                "dict__string__list_clz_Torappu_UI_TemplateShop_TemplateShopData_ProgessGoodItem": 0,
                "clz_Torappu_UI_TemplateShop_TemplateShopData_TShopGroup": 0,
                "dict__string__clz_Torappu_UI_TemplateShop_TemplateShopData_TShopGroup": 0,
                "clz_Torappu_UI_TemplateShop_TemplateShopData_GroupShopExtraData": 0,
                "clz_Torappu_UI_TemplateShop_TemplateShopData_ShopAccumulativePrizeItem": 0,
                "dict__string__clz_Torappu_UI_TemplateShop_TemplateShopData_ShopAccumulativePrizeItem": 0,
                "clz_Torappu_UI_TemplateShop_TemplateShopData": 0,
                "clz_Torappu_ActAutoChessData_ActAutoChessBandData": 0,
                "dict__string__clz_Torappu_ActAutoChessData_ActAutoChessBandData": 0,
                "clz_Torappu_ActAutoChessData_ActAutoChessBondInfo": 0,
                "dict__string__clz_Torappu_ActAutoChessData_ActAutoChessBondInfo": 0,
                "clz_Torappu_ActAutoChessData_ActAutoChessGarrisonData": 0,
                "dict__string__clz_Torappu_ActAutoChessData_ActAutoChessGarrisonData": 0,
                "clz_Torappu_ActAutoChessData_ActAutoChessEffectDescParamInfo": 0,
                "clz_Torappu_ActAutoChessData_ActAutoChessEffectDescParamData": 0,
                "dict__string__clz_Torappu_ActAutoChessData_ActAutoChessEffectDescParamData": 0,
                "clz_Torappu_ActAutoChessData_ActAutoChessEffectInfoData": 0,
                "dict__string__clz_Torappu_ActAutoChessData_ActAutoChessEffectInfoData": 0,
                "clz_Torappu_ActAutoChessData_ActAutoChessSkillInfoData": 0,
                "dict__string__clz_Torappu_ActAutoChessData_ActAutoChessSkillInfoData": 0,
                "clz_Torappu_ActAutoChessData_ActAutoChessBuffInfoData": 0,
                "dict__string__list_clz_Torappu_ActAutoChessData_ActAutoChessBuffInfoData": 0,
                "clz_Torappu_ActAutoChessData_ActAutoChessShopLevelData": 0,
                "dict__int__clz_Torappu_ActAutoChessData_ActAutoChessShopLevelData": 0,
                "dict__string__list_dict__int__clz_Torappu_ActAutoChessData_ActAutoChessShopLevelData": 0,
                "clz_Torappu_ActAutoChessData_ActAutoChessCharChessStatusData": 0,
                "clz_Torappu_ActAutoChessData_ActAutoChessCharChessData": 0,
                "dict__string__clz_Torappu_ActAutoChessData_ActAutoChessCharChessData": 0,
                "clz_Torappu_ActAutoChessData_ActAutoChessCharShopChessData": 0,
                "dict__string__clz_Torappu_ActAutoChessData_ActAutoChessCharShopChessData": 0,
                "clz_Torappu_ActAutoChessData_AutoChessTrapChessStatusData": 0,
                "clz_Torappu_ActAutoChessData_ActAutoChessTrapChessData": 0,
                "dict__string__clz_Torappu_ActAutoChessData_ActAutoChessTrapChessData": 0,
                "clz_Torappu_ActAutoChessData_ActAutoChessTrapShopChessData": 0,
                "dict__string__clz_Torappu_ActAutoChessData_ActAutoChessTrapShopChessData": 0,
                "clz_Torappu_ActAutoChessData_ActAutoChessEffectChoiceInfoData": 0,
                "dict__string__clz_Torappu_ActAutoChessData_ActAutoChessEffectChoiceInfoData": 0,
                "clz_Torappu_ActAutoChessData_ActAutoChessBattleData": 0,
                "dict__int__list_clz_Torappu_ActAutoChessData_ActAutoChessBattleData": 0,
                "dict__string__list_dict__int__list_clz_Torappu_ActAutoChessData_ActAutoChessBattleData": 0,
                "clz_Torappu_ActAutoChessData_ActAutochessBossEntry": 0,
                "dict__string__clz_Torappu_ActAutoChessData_ActAutochessBossEntry": 0,
                "clz_Torappu_ActAutoChessData_ActAutochessSpecialEnemyEntry": 0,
                "dict__string__clz_Torappu_ActAutoChessData_ActAutochessSpecialEnemyEntry": 0,
                "clz_Torappu_ActAutoChessData_ActAutoChessTrainingNpcData": 0,
                "clz_Torappu_AutoChessData_AutoChessBandData": 0,
                "dict__string__clz_Torappu_AutoChessData_AutoChessBandData": 0,
                "clz_Torappu_AutoChessData_AutoChessBondInfoData": 0,
                "dict__string__clz_Torappu_AutoChessData_AutoChessBondInfoData": 0,
                "clz_Torappu_AutoChessData_AutoChessBossInfoData": 0,
                "dict__string__clz_Torappu_AutoChessData_AutoChessBossInfoData": 0,
                "clz_Torappu_AutoChessData_AutoChessRandomEnemyAttributeData": 0,
                "dict__string__clz_Torappu_AutoChessData_AutoChessRandomEnemyAttributeData": 0,
                "clz_Torappu_ActAutoChessTrainingData_AutoChessTrainingData": 0,
                "clz_Torappu_ActAutoChessTrainingData_TrainingConstData": 0,
                "clz_Torappu_ActAutoChessTrainingData_TrainingShopSlotData": 0,
                "dict__int__list_clz_Torappu_ActAutoChessTrainingData_TrainingShopSlotData": 0,
                "clz_Torappu_ActAutoChessTrainingData_TrainingRoundInfoData": 0,
                "dict__int__clz_Torappu_ActAutoChessTrainingData_TrainingRoundInfoData": 0,
                "clz_Torappu_ActAutoChessTrainingData_TrainingSpecialChoiceData": 0,
                "dict__string__list_clz_Torappu_ActAutoChessTrainingData_TrainingSpecialChoiceData": 0,
                "clz_Torappu_ActAutoChessTrainingData_TrainingNpcDeployData": 0,
                "dict__int__list_clz_Torappu_ActAutoChessTrainingData_TrainingNpcDeployData": 0,
                "clz_Torappu_ActAutoChessTrainingData_TrainingDiyChessData": 0,
                "dict__string__clz_Torappu_ActAutoChessTrainingData_TrainingDiyChessData": 0,
                "clz_Torappu_ActAutoChessTrainingData": 0, "clz_Torappu_ActAutoChessData": 0,
                "dict__string__clz_Torappu_ActAutoChessData": 0,
                "dict__string__list_dict__string__clz_Torappu_ActAutoChessData": 0,
                "clz_Torappu_ActFootballData_ActFootballZoneAdditionData": 0,
                "dict__string__clz_Torappu_ActFootballData_ActFootballZoneAdditionData": 0,
                "clz_Torappu_ActFootballData_ActFootballStageAdditionData": 0,
                "dict__string__clz_Torappu_ActFootballData_ActFootballStageAdditionData": 0,
                "clz_Torappu_ActFootballData_ActFootballMilestoneItemData": 0,
                "clz_Torappu_ActFootballData_ActFootballNPCCharData": 0,
                "dict__int__clz_Torappu_ActFootballData_ActFootballNPCCharData": 0,
                "clz_Torappu_ActFootballData_ActFootballConstData": 0, "clz_Torappu_ActFootballData": 0,
                "dict__string__clz_Torappu_ActFootballData": 0, "clz_Torappu_ArkdexModeData": 0,
                "dict__string__clz_Torappu_ArkdexModeData": 0, "clz_Torappu_ArkdexCreatureData": 0,
                "dict__int__clz_Torappu_ArkdexCreatureData": 0, "clz_Torappu_ArkdexAdvantageTypeData": 0,
                "dict__string__clz_Torappu_ArkdexAdvantageTypeData": 0, "clz_Torappu_ArkdexNpcInfoData": 0,
                "dict__int__clz_Torappu_ArkdexNpcInfoData": 0, "clz_Torappu_ArkdexNpcDuelCreatureData": 0,
                "clz_Torappu_ArkdexNpcDuelStrategyData": 0, "dict__string__clz_Torappu_ArkdexNpcDuelStrategyData": 0,
                "dict__string__list_dict__string__clz_Torappu_ArkdexNpcDuelStrategyData": 0,
                "clz_Torappu_ArkdexItemEffectData": 0, "dict__int__clz_Torappu_ArkdexItemEffectData": 0,
                "clz_Torappu_ArkdexTraitData": 0, "dict__int__clz_Torappu_ArkdexTraitData": 0, "dict__int__string": 0,
                "clz_Torappu_ArkdexNpcBattleParamData": 0, "dict__int__clz_Torappu_ArkdexNpcBattleParamData": 0,
                "clz_Torappu_ArkdexNpcPixelData": 0, "dict__string__clz_Torappu_ArkdexNpcPixelData": 0,
                "clz_Torappu_ArkdexCaptureAreaData": 0, "dict__int__clz_Torappu_ArkdexCaptureAreaData": 0,
                "clz_Torappu_PingCond": 0, "clz_UnityEngine_Vector3": 0, "clz_Torappu_ArkventRangeData": 0,
                "clz_Torappu_ArkdexConstData": 0, "clz_Torappu_ArkdexModuleData": 0,
                "clz_Torappu_ArkpixelConstData": 0, "clz_Torappu_ArkpixelReleaseStageData": 0,
                "dict__string__clz_Torappu_ArkpixelReleaseStageData": 0, "clz_Torappu_ArkpixelModuleData": 0,
                "clz_Torappu_ActArkHubModuleData": 0, "clz_Torappu_ActArkHubInteractiveUnitData": 0,
                "dict__int__clz_Torappu_ActArkHubInteractiveUnitData": 0, "clz_Torappu_ActArkHubMenuData": 0,
                "dict__string__clz_Torappu_ActArkHubMenuData": 0, "clz_Torappu_ActArkHubConstData": 0,
                "clz_Torappu_ActArkHubMoveFixData": 0, "dict__string__clz_Torappu_ActArkHubMoveFixData": 0,
                "clz_Torappu_ArkventMovePresetData": 0, "dict__string__clz_Torappu_ArkventMovePresetData": 0,
                "clz_Torappu_ActArkHubPlayerStateInfoData": 0,
                "dict__string__clz_Torappu_ActArkHubPlayerStateInfoData": 0, "clz_Torappu_ActArkHubRewardItem": 0,
                "clz_Torappu_ActArkHubRewardData": 0, "dict__string__clz_Torappu_ActArkHubRewardData": 0,
                "clz_Torappu_ActArkhubLoadingTipData": 0, "clz_Torappu_ActArkHubData": 0,
                "dict__string__clz_Torappu_ActArkHubData": 0,
                "clz_Torappu_Act53SideData_Act53SideZoneAdditionData": 0,
                "dict__string__clz_Torappu_Act53SideData_Act53SideZoneAdditionData": 0,
                "clz_Torappu_Act53SideData_Act53SideConstData": 0, "clz_Torappu_Act53SideData": 0,
                "dict__string__clz_Torappu_Act53SideData": 0, "clz_Torappu_Act54SideData_Act54SideCardData": 0,
                "dict__string__clz_Torappu_Act54SideData_Act54SideCardData": 0,
                "clz_Torappu_Act54SideData_Act54SideSpreadItemInfo": 0,
                "clz_Torappu_Act54SideData_Act54SideSpreadData": 0,
                "dict__string__clz_Torappu_Act54SideData_Act54SideSpreadData": 0,
                "clz_Torappu_Act54SideData_Act54SideSpecialZoneStageInfo": 0,
                "clz_Torappu_Act54SideData_Act54SideZoneAdditionData": 0,
                "dict__string__clz_Torappu_Act54SideData_Act54SideZoneAdditionData": 0,
                "clz_Torappu_Act54SideData_Act54SideConstData": 0, "clz_Torappu_Act54SideData": 0,
                "dict__string__clz_Torappu_Act54SideData": 0,
                "clz_Torappu_ActVasebreakerData_ActVasebreakerZoneAdditionData": 0,
                "dict__string__clz_Torappu_ActVasebreakerData_ActVasebreakerZoneAdditionData": 0,
                "clz_Torappu_ActVasebreakerData_ActVasebreakerStageAdditionData": 0,
                "dict__string__clz_Torappu_ActVasebreakerData_ActVasebreakerStageAdditionData": 0,
                "clz_Torappu_ActVasebreakerData_ActVasebreakerStageUnlockToastData": 0,
                "dict__string__clz_Torappu_ActVasebreakerData_ActVasebreakerStageUnlockToastData": 0,
                "clz_Torappu_ActVasebreakerData_ActVasebreakerStageDropData": 0,
                "dict__string__clz_Torappu_ActVasebreakerData_ActVasebreakerStageDropData": 0,
                "clz_Torappu_ActVasebreakerData_ActVasebreakerMilestoneItemData": 0,
                "clz_Torappu_ActVasebreakerData_ActVasebreakerStickerData": 0,
                "clz_Torappu_ActVasebreakerData_ActVasebreakerConstData": 0, "clz_Torappu_ActVasebreakerData": 0,
                "dict__string__clz_Torappu_ActVasebreakerData": 0,
                "clz_Torappu_Act55SideData_Act55SideZoneAdditionData": 0,
                "dict__string__clz_Torappu_Act55SideData_Act55SideZoneAdditionData": 0,
                "clz_Torappu_Act55SideData_Act55SideNewspaperData": 0,
                "dict__string__clz_Torappu_Act55SideData_Act55SideNewspaperData": 0,
                "clz_Torappu_Act55SideData_Act55SideFixedReportData": 0,
                "dict__string__clz_Torappu_Act55SideData_Act55SideFixedReportData": 0,
                "clz_Torappu_Act55SideData_Act55SideHandReportData": 0,
                "dict__string__clz_Torappu_Act55SideData_Act55SideHandReportData": 0,
                "clz_Torappu_Act55SideData_Act55SideHandReportColorData": 0,
                "dict__string__clz_Torappu_Act55SideData_Act55SideHandReportColorData": 0,
                "clz_Torappu_Act55SideData_Act55SideBattleItemLevelData": 0,
                "clz_Torappu_Act55SideData_Act55SideConstData": 0, "clz_Torappu_Act55SideData": 0,
                "dict__string__clz_Torappu_Act55SideData": 0, "clz_Torappu_ActivityTable_ActivityDetailTable": 0,
                "clz_Torappu_ActMainlineBpExtraData_ActMainlineBpExtraPeriodData": 0,
                "clz_Torappu_ActMainlineBpExtraData": 0, "dict__string__clz_Torappu_ActMainlineBpExtraData": 0,
                "clz_Torappu_ActivityTable_ActivityExtraData": 0, "dict__string__list_long": 0,
                "hg__internal__JObject": 0, "dict__string__hg__internal__JObject": 0,
                "dict__string__list_clz_Torappu_StageData_DisplayDetailRewards": 0,
                "clz_Torappu_ActivityStageRewardData": 0, "dict__string__clz_Torappu_ActivityStageRewardData": 0,
                "clz_Torappu_ActivityThemeData_TimeNode": 0, "clz_Torappu_ActivityThemeData_PicGroup": 0,
                "clz_Torappu_ActivityThemeData": 0, "clz_Torappu_StageData_ConditionDesc": 0,
                "clz_Torappu_AprilFoolStageData": 0, "dict__string__clz_Torappu_AprilFoolStageData": 0,
                "clz_Torappu_AprilFoolScoreData": 0, "dict__string__list_clz_Torappu_AprilFoolScoreData": 0,
                "clz_Torappu_AprilFoolConst": 0, "clz_Torappu_Act4funPerformGroupInfo": 0,
                "dict__string__clz_Torappu_Act4funPerformGroupInfo": 0, "clz_Torappu_Act4funPerformWordData": 0,
                "clz_Torappu_Act4funPerformInfo": 0, "dict__string__clz_Torappu_Act4funPerformInfo": 0,
                "clz_Torappu_Act4funLiveMatEffectInfo": 0,
                "dict__enum__Torappu_Act4funStageAttributeType__clz_Torappu_Act4funLiveMatEffectInfo": 0,
                "clz_Torappu_Act4funLiveMatInfoData": 0, "dict__string__clz_Torappu_Act4funLiveMatInfoData": 0,
                "clz_Torappu_Act4funSpLiveMatInfoData": 0, "dict__string__clz_Torappu_Act4funSpLiveMatInfoData": 0,
                "clz_Torappu_Act4funValueEffectInfoData": 0,
                "dict__string__clz_Torappu_Act4funValueEffectInfoData": 0, "clz_Torappu_Act4funLiveValueInfoData": 0,
                "dict__string__clz_Torappu_Act4funLiveValueInfoData": 0, "clz_Torappu_Act4funSuperChatInfo": 0,
                "dict__string__clz_Torappu_Act4funSuperChatInfo": 0, "clz_Torappu_Act4funCmtInfo": 0,
                "clz_Torappu_Act4funCmtGroupInfo": 0, "dict__string__clz_Torappu_Act4funCmtGroupInfo": 0,
                "clz_Torappu_Act4funEndingInfo": 0, "dict__string__clz_Torappu_Act4funEndingInfo": 0,
                "clz_Torappu_Act4funTokenInfoData": 0, "dict__string__clz_Torappu_Act4funTokenInfoData": 0,
                "clz_Torappu_Act4funMissionData": 0, "dict__string__clz_Torappu_Act4funMissionData": 0,
                "clz_Torappu_Act4funConst": 0, "clz_Torappu_Act4funStageExtraData": 0,
                "dict__string__clz_Torappu_Act4funStageExtraData": 0, "clz_Torappu_Act4funData": 0,
                "clz_Torappu_Act5funConst": 0, "clz_Torappu_Act5FunRoundData": 0,
                "dict__string__clz_Torappu_Act5FunRoundData": 0, "clz_Torappu_Act5FunNpcData": 0,
                "dict__string__clz_Torappu_Act5FunNpcData": 0, "clz_Torappu_Act5FunNpcSelectorData": 0,
                "clz_Torappu_Act5FunChoiceRewardData": 0, "dict__string__clz_Torappu_Act5FunChoiceRewardData": 0,
                "clz_Torappu_Act5FunEnemyIdMappingData": 0, "dict__string__clz_Torappu_Act5FunEnemyIdMappingData": 0,
                "clz_Torappu_Act5FunData_BattleData": 0, "clz_Torappu_Act5funBasicConst": 0,
                "clz_Torappu_Act5FunBasicNpcData": 0, "dict__string__clz_Torappu_Act5FunBasicNpcData": 0,
                "clz_Torappu_Act5FunSettleRatingData": 0, "clz_Torappu_Act5FunSettleStreakData": 0,
                "clz_Torappu_Act5FunSettleSuccessData": 0, "clz_Torappu_Act5FunData": 0,
                "clz_Torappu_Act6FunStageAdditionData": 0, "dict__string__clz_Torappu_Act6FunStageAdditionData": 0,
                "clz_Torappu_Act6FunAchievementData": 0, "dict__string__list_clz_Torappu_Act6FunAchievementData": 0,
                "clz_Torappu_Act6FunAchievementRewardData": 0,
                "dict__string__clz_Torappu_Act6FunAchievementRewardData": 0, "clz_Torappu_Act6FunConst": 0,
                "clz_Torappu_Act6FunData": 0, "clz_Torappu_Act7FunStageAdditionData": 0,
                "dict__string__clz_Torappu_Act7FunStageAdditionData": 0, "clz_Torappu_Act7FunEasterEggData": 0,
                "dict__string__clz_Torappu_Act7FunEasterEggData": 0, "clz_Torappu_Act7FunSpineHolderData": 0,
                "clz_Torappu_Act7FunSpineGroupData": 0, "dict__string__clz_Torappu_Act7FunSpineGroupData": 0,
                "clz_Torappu_Act7FunCharAnimData": 0, "dict__string__clz_Torappu_Act7FunCharAnimData": 0,
                "clz_Torappu_Act7FunConstData": 0, "clz_Torappu_Act7FunData": 0, "clz_Torappu_AprilFoolTable": 0,
                "dict__enum__Torappu_CartComponents_CartAccessoryPos__list_string": 0,
                "clz_Torappu_CartComponents": 0, "dict__string__clz_Torappu_CartComponents": 0,
                "dict__string__clz_Torappu_RuneTable_PackedRuneData": 0, "clz_Torappu_CartData_CartConstData": 0,
                "clz_Torappu_CartData": 0, "clz_Torappu_SiracusaData_AreaData": 0,
                "dict__string__clz_Torappu_SiracusaData_AreaData": 0, "clz_Torappu_SiracusaData_PointData": 0,
                "dict__string__clz_Torappu_SiracusaData_PointData": 0, "clz_Torappu_SiracusaData_CharCardData": 0,
                "dict__string__clz_Torappu_SiracusaData_CharCardData": 0, "clz_Torappu_SiracusaData_TaskRingData": 0,
                "dict__string__clz_Torappu_SiracusaData_TaskRingData": 0,
                "clz_Torappu_SiracusaData_TaskBasicInfoData": 0,
                "dict__string__clz_Torappu_SiracusaData_TaskBasicInfoData": 0,
                "clz_Torappu_SiracusaData_BattleTaskData": 0,
                "dict__string__clz_Torappu_SiracusaData_BattleTaskData": 0, "clz_Torappu_SiracusaData_AVGTaskData": 0,
                "dict__string__clz_Torappu_SiracusaData_AVGTaskData": 0, "clz_Torappu_SiracusaData_ItemInfoData": 0,
                "dict__string__clz_Torappu_SiracusaData_ItemInfoData": 0,
                "clz_Torappu_SiracusaData_ItemCardInfoData": 0,
                "dict__string__clz_Torappu_SiracusaData_ItemCardInfoData": 0,
                "clz_Torappu_SiracusaData_NavigationInfoData": 0,
                "dict__string__clz_Torappu_SiracusaData_NavigationInfoData": 0,
                "clz_Torappu_SiracusaData_OptionInfoData": 0,
                "dict__string__clz_Torappu_SiracusaData_OptionInfoData": 0,
                "clz_Torappu_SiracusaData_StagePointInfoData": 0, "clz_Torappu_SiracusaData_StoryBriefInfoData": 0,
                "dict__string__clz_Torappu_SiracusaData_StoryBriefInfoData": 0,
                "clz_Torappu_SiracusaData_OperaInfoData": 0,
                "dict__string__clz_Torappu_SiracusaData_OperaInfoData": 0,
                "clz_Torappu_SiracusaData_OperaCommentInfoData": 0,
                "dict__string__clz_Torappu_SiracusaData_OperaCommentInfoData": 0,
                "clz_Torappu_SiracusaData_ConstData": 0, "clz_Torappu_SiracusaData": 0, "clz_Torappu_GridPosition": 0,
                "clz_Torappu_FireworkData_PlateContent": 0, "clz_Torappu_FireworkData_PlateData": 0,
                "dict__string__clz_Torappu_FireworkData_PlateData": 0, "clz_Torappu_FireworkData_AnimalData": 0,
                "dict__string__clz_Torappu_FireworkData_AnimalData": 0, "clz_Torappu_FireworkData_LevelData": 0,
                "dict__string__clz_Torappu_FireworkData_LevelData": 0, "clz_Torappu_FireworkData_ConstData": 0,
                "clz_Torappu_FireworkData": 0, "clz_Torappu_Act1VHalfIdleItemData": 0,
                "dict__string__clz_Torappu_Act1VHalfIdleItemData": 0, "clz_Torappu_HalfIdleData": 0,
                "clz_Torappu_ArkNewsData_ArkNewsBuffItemData": 0, "clz_Torappu_ArkNewsData": 0,
                "clz_Torappu_KVSwitchInfo": 0, "dict__string__clz_Torappu_KVSwitchInfo": 0,
                "clz_Torappu_ActivityKVSwitchData": 0, "dict__string__clz_Torappu_ActivityKVSwitchData": 0,
                "clz_Torappu_DynEntrySwitchInfo": 0, "dict__string__clz_Torappu_DynEntrySwitchInfo": 0,
                "clz_Torappu_DynEntryAnimationInfo": 0, "dict__string__clz_Torappu_DynEntryAnimationInfo": 0,
                "clz_Torappu_ActivityDynEntrySwitchData": 0,
                "dict__string__clz_Torappu_ActivityDynEntrySwitchData": 0,
                "clz_Torappu_ActivityTable_ActivityHiddenStageUnlockConditionData": 0,
                "clz_Torappu_ActivityTable_ActivityHiddenStageData": 0, "clz_Torappu_MissionArchiveVoiceClipData": 0,
                "clz_Torappu_MissionArchiveNodeData": 0, "clz_Torappu_MissionArchiveData": 0,
                "dict__string__clz_Torappu_MissionArchiveData": 0, "clz_Torappu_FifthAnnivExploreGroupData": 0,
                "dict__string__clz_Torappu_FifthAnnivExploreGroupData": 0,
                "clz_Torappu_FifthAnnivExploreStageData": 0,
                "dict__string__clz_Torappu_FifthAnnivExploreStageData": 0,
                "clz_Torappu_FifthAnnivExploreTargetData": 0,
                "dict__string__clz_Torappu_FifthAnnivExploreTargetData": 0,
                "clz_Torappu_FifthAnnivExploreEventData": 0,
                "dict__string__clz_Torappu_FifthAnnivExploreEventData": 0,
                "clz_Torappu_FifthAnnivExploreEventChoiceData": 0,
                "dict__string__clz_Torappu_FifthAnnivExploreEventChoiceData": 0,
                "clz_Torappu_FifthAnnivExploreBroadcastData": 0,
                "dict__string__clz_Torappu_FifthAnnivExploreBroadcastData": 0,
                "clz_Torappu_FifthAnnivExploreConst": 0, "clz_Torappu_FifthAnnivExploreMissionData": 0,
                "dict__string__clz_Torappu_FifthAnnivExploreMissionData": 0, "clz_Torappu_FifthAnnivExploreData": 0,
                "clz_Torappu_Anniv7thClueGroupData": 0, "dict__string__clz_Torappu_Anniv7thClueGroupData": 0,
                "clz_Torappu_Anniv7thClueData": 0, "dict__string__clz_Torappu_Anniv7thClueData": 0,
                "clz_Torappu_Anniv7thClueRewardData": 0, "clz_Torappu_Anniv7thDisplayData": 0,
                "clz_Torappu_Anniv7thDisplayNodeData": 0, "clz_Torappu_Anniv7thClueConstData": 0,
                "clz_Torappu_Anniv7thMainlineData": 0, "clz_Torappu_AutoChessData_AutoChessVersionInfoData": 0,
                "dict__string__clz_Torappu_AutoChessData_AutoChessVersionInfoData": 0,
                "clz_Torappu_AutoChessData_AutoChessWarmupScheduleData": 0,
                "dict__string__clz_Torappu_AutoChessData_AutoChessWarmupScheduleData": 0,
                "clz_Torappu_AutoChessData_AutoChessStagePageDisplayData": 0,
                "dict__string__clz_Torappu_AutoChessData_AutoChessStagePageDisplayData": 0,
                "clz_Torappu_AutoChessData_AutoChessCultivateRelationData": 0,
                "clz_Torappu_AutoChessData_AutoChessEffectTypeData": 0,
                "dict__string__clz_Torappu_AutoChessData_AutoChessEffectTypeData": 0,
                "clz_Torappu_AutoChessData_AutoChessEnemyTypeData": 0,
                "dict__string__clz_Torappu_AutoChessData_AutoChessEnemyTypeData": 0,
                "clz_Torappu_AutoChessData_AutoChessEnterStepData": 0,
                "clz_Torappu_AutoChessData_AutoChessShopStateTokenData": 0,
                "dict__string__clz_Torappu_AutoChessData_AutoChessShopStateTokenData": 0,
                "clz_Torappu_AutoChessData_AutoChessSkillTriggerData": 0,
                "clz_Torappu_AutoChessData_AutoChessPrepareStateData": 0,
                "dict__string__clz_Torappu_AutoChessData_AutoChessPrepareStateData": 0,
                "clz_Torappu_AutoChessData_AutoChessGameTipData": 0,
                "clz_Torappu_AutoChessData_AutoChessMedalData": 0,
                "clz_Torappu_AutoChessData_AutoChessTurnInfoData": 0,
                "dict__int__clz_Torappu_AutoChessData_AutoChessTurnInfoData": 0,
                "dict__string__list_dict__int__clz_Torappu_AutoChessData_AutoChessTurnInfoData": 0,
                "clz_Torappu_AutoChessData_AutoChessRoundScoreData": 0,
                "clz_Torappu_AutoChessData_AutoChessBroadcastData": 0,
                "clz_Torappu_AutoChessData_AutoChessBossDamageStatsStyleData": 0,
                "clz_Torappu_AutoChessData_AutoChessConstData": 0, "clz_Torappu_AutoChessSkinTimeLimitInfo": 0,
                "dict__string__clz_Torappu_AutoChessSkinTimeLimitInfo": 0, "clz_Torappu_AutoChessSkinData": 0,
                "dict__string__clz_Torappu_AutoChessSkinData": 0, "clz_Torappu_AutoChessSkinColorData": 0,
                "dict__string__clz_Torappu_AutoChessSkinColorData": 0, "clz_Torappu_AutoChessSkinVoiceTriggerData": 0,
                "dict__string__clz_Torappu_AutoChessSkinVoiceTriggerData": 0,
                "clz_Torappu_AutoChessSkinEffectPreviewData": 0,
                "dict__string__list_clz_Torappu_AutoChessSkinEffectPreviewData": 0,
                "clz_Torappu_AutoChessSkinSoundPreviewData": 0,
                "dict__string__list_clz_Torappu_AutoChessSkinSoundPreviewData": 0,
                "dict__string__list_dict__string__string": 0, "clz_Torappu_AutoChessSkinConsts": 0,
                "clz_Torappu_OffseasonConstData": 0, "clz_Torappu_OffseasonData": 0,
                "dict__string__clz_Torappu_OffseasonData": 0,
                "dict__string__list_dict__string__clz_Torappu_OffseasonData": 0, "clz_Torappu_AutoChessData": 0,
                "clz_Torappu_ActArkHubItemData": 0, "dict__string__clz_Torappu_ActArkHubItemData": 0,
                "clz_Torappu_ArkhubData": 0, "clz_Torappu_ActivityTable_TemplateTrapData": 0,
                "dict__string__clz_Torappu_ActivityTable_TemplateTrapData": 0,
                "clz_Torappu_ActivityTable_ActivityTrapConstData": 0,
                "clz_Torappu_ActivityTable_ActivityTrapsData": 0,
                "dict__string__clz_Torappu_ActivityTable_ActivityTrapsData": 0,
                "clz_Torappu_ActivityTable_TrapMissionData": 0,
                "dict__string__clz_Torappu_ActivityTable_TrapMissionData": 0,
                "clz_Torappu_ActivityTable_ActivityTrapMissionsData": 0,
                "dict__string__clz_Torappu_ActivityTable_ActivityTrapMissionsData": 0,
                "clz_Torappu_TemplateMissionStyleData": 0, "dict__string__clz_Torappu_TemplateMissionStyleData": 0,
                "clz_Torappu_CrossDayTrackData": 0, "dict__string__clz_Torappu_CrossDayTrackData": 0,
                "clz_Torappu_CrossDayTrackTypeData": 0, "dict__string__clz_Torappu_CrossDayTrackTypeData": 0,
                "clz_Torappu_StoryReadTipsData": 0, "dict__string__clz_Torappu_StoryReadTipsData": 0,
                "clz_Torappu_ActivityTable": 0,
            },
            {
                "enum__Torappu_ActivityType": 0, "enum__Torappu_ActivityDisplayType": 0,
                "enum__Torappu_ActivityCompleteType": 0, "enum__Torappu_CommonUnlockType": 0,
                "enum__Torappu_MissionType": 0, "enum__Torappu_MissionItemBgType": 0, "enum__Torappu_ItemType": 0,
                "enum__Torappu_VersusCheckInData_TasteType": 0, "enum__Torappu_Act3D0Data_GoodType": 0,
                "enum__Torappu_Act3D0Data_GachaBoxType": 0, "enum__Torappu_MileStoneInfo_GoodType": 0,
                "enum__Torappu_Act5D1Data_GoodType": 0, "enum__Torappu_ProfessionCategory": 0,
                "enum__Torappu_BuildableType": 0, "enum__Torappu_PlayerSideMask": 0, "enum__Torappu_MapLayerMask": 0,
                "enum__Torappu_Battle_SideType": 0, "enum__Torappu_TileData_HeightTypeMask": 0,
                "enum__Torappu_ActivityCollectionData_JumpType": 0,
                "enum__Torappu_Act9D0Data_ActivityNewsLineType": 0, "enum__Torappu_Act12SideData_ActZoneClass": 0,
                "enum__Torappu_Act12SideData_RecycleDialogType": 0,
                "enum__Torappu_Act12SideData_RecycleAnimationState": 0, "enum__Torappu_Act13SideData_PrestigeRank": 0,
                "enum__Torappu_ActArchiveType": 0, "enum__Torappu_Act13SideData_UnlockCondition": 0,
                "enum__Torappu_PlayerBattleRank": 0, "enum__Torappu_Act13SideData_ActZoneClass": 0,
                "enum__Torappu_Act17sideData_NodeType": 0, "enum__Torappu_Act17sideData_TrackPointType": 0,
                "enum__Torappu_Act17sideData_TreasureType": 0,
                "enum__Torappu_Act17sideData_ArchiveItemUnlockCondition": 0,
                "enum__Torappu_Act17sideData_ArchiveItemStageUnlockParam": 0,
                "enum__Torappu_Act17sideData_ChapterIconType": 0,
                "enum__Torappu_ActivityInterlockData_InterlockStageType": 0,
                "enum__Torappu_ActivityBossRushData_BossRushStageType": 0, "enum__Torappu_OccPer": 0,
                "enum__Torappu_StageDropType": 0, "enum__Torappu_Act24SideData_MeldingItemRarityType": 0,
                "enum__Torappu_Act24SideData_MeldingGoodDisplayType": 0,
                "enum__Torappu_Act24SideData_MeldingGoodGachaType": 0, "enum__Torappu_Act24SideData_MissionType": 0,
                "enum__Torappu_Act25SideData_Act25SideArchiveItemType": 0,
                "enum__Torappu_Act25SideData_Act25SideArchiveItemUnlockType": 0,
                "enum__Torappu_Act25SideData_Act25sideTechType": 0,
                "enum__Torappu_Act42D0Data_Act42D0AreaDifficulty": 0,
                "enum__Torappu_Act29SideData_Act29SideOrcheType": 0,
                "enum__Torappu_Act29SideData_Act29SideProductType": 0,
                "enum__Torappu_Act29SideData_Act29SideInvestType": 0, "enum__Torappu_Act35SideData_DialogueType": 0,
                "enum__Torappu_Act35SideData_DialogueNameBgType": 0, "enum__Torappu_ActVecBreakV2ParticleType": 0,
                "enum__Torappu_ActVecBreakV2StageOrderType": 0, "enum__Torappu_Act38SideData_NpcDialogType": 0,
                "enum__Torappu_ActArcadeData_Rank": 0, "enum__Torappu_ActArcadeData_SubModeType": 0,
                "enum__Torappu_ActArcadeData_BadgeType": 0, "enum__Torappu_ActMultiV3PrepareStepType": 0,
                "enum__Torappu_ActMultiV3MapModeType": 0, "enum__Torappu_ActMultiV3IdentityType": 0,
                "enum__Torappu_ActMultiV3MapDiffType": 0, "enum__Torappu_ActMultiV3MatchPosType": 0,
                "enum__Torappu_EvolvePhase": 0, "enum__Torappu_PlayerAvatarGroupType": 0,
                "enum__Torappu_ActMultiV3BlockDirType": 0, "enum__Torappu_ActMultiV3BlockType": 0,
                "enum__Torappu_EnemyDuelModeType": 0, "enum__Torappu_EnemyDuelBetStrategy": 0,
                "enum__Torappu_Act44SideData_InsightType": 0, "enum__Torappu_Act1VHalfIdleGachaPoolType": 0,
                "enum__Torappu_Act1VHalfIdlePlotType": 0, "enum__Torappu_Act1VHalfIdlePlotCombineType": 0,
                "enum__Torappu_RarityRank": 0, "enum__Torappu_Act1VHalfIdleTechTreeNodeType": 0,
                "enum__Torappu_Act1VHalfIdleBattleItemType": 0, "enum__Torappu_Act1VHalfIdleEquipType": 0,
                "enum__Torappu_HalfIdleTrapBuildableType": 0, "enum__Torappu_ActAutoChessModeType": 0,
                "enum__Torappu_ActAutoChessModeDifficultyType": 0, "enum__Torappu_ActAutoChessModeGroupType": 0,
                "enum__Torappu_ActAutoChessMultiModeSubType": 0,
                "enum__Torappu_UI_TemplateShop_TemplateShopData_TShopType": 0,
                "enum__Torappu_UI_TemplateShop_TemplateShopData_GoodType": 0, "enum__Torappu_AutoChessBandType": 0,
                "enum__Torappu_ActAutoChessBondActiveConditionType": 0, "enum__Torappu_ActAutoChessBondActiveType": 0,
                "enum__Torappu_ActAutoChessBondPhaseType": 0, "enum__Torappu_AutoChessEffectType": 0,
                "enum__Torappu_AutoChessEffectCounterType": 0, "enum__Torappu_AutoChessSkillType": 0,
                "enum__Torappu_AutoChessSkillAvailType": 0, "enum__Torappu_AutoChessChessType": 0,
                "enum__Torappu_AutoChessItemType": 0, "enum__Torappu_AutoChessEffectChoiceType": 0,
                "enum__Torappu_AutoChessSelectionType": 0, "enum__Torappu_AutoChessBondType": 0,
                "enum__Torappu_ArkdexModeType": 0, "enum__Torappu_ArkDexNpcTileStrategy": 0,
                "enum__Torappu_ArkDexNpcCardStrategy": 0, "enum__Torappu_ArkventRangeType": 0,
                "enum__Torappu_ActArkHubModuleType": 0, "enum__Torappu_ActArkHubActorType": 0,
                "enum__Torappu_ArkventSpineFaceType": 0, "enum__Torappu_ActArkHubMenuType": 0,
                "enum__Torappu_SpineFlipMode": 0, "enum__Torappu_EasingType": 0, "enum__Torappu_TurningMode": 0,
                "enum__Torappu_ActArkHubNameCardState": 0, "enum__Torappu_ActArkHubItemType": 0,
                "enum__Torappu_ActivityThemeType": 0, "enum__Torappu_AppearanceStyle": 0,
                "enum__Torappu_LevelData_Difficulty": 0, "enum__Torappu_Act4funStageAttributeType": 0,
                "enum__Torappu_Act4funSuperChatType": 0, "enum__Torappu_NpcStrategy": 0,
                "enum__Torappu_Act6FunAchievementType": 0, "enum__Torappu_CartComponents_CartAccessoryType": 0,
                "enum__Torappu_CartComponents_CartAccessoryPos": 0, "enum__Torappu_SiracusaData_ZoneUnlockType": 0,
                "enum__Torappu_SiracusaData_CardGainType": 0, "enum__Torappu_SiracusaData_TaskRingLogicType": 0,
                "enum__Torappu_SiracusaData_TaskType": 0, "enum__Torappu_SiracusaData_NavigationType": 0,
                "enum__Torappu_FireworkData_FireworkDirectionType": 0, "enum__Torappu_FireworkData_FireworkType": 0,
                "enum__Torappu_Act1VHalfIdleItemType": 0, "enum__Torappu_PlayerStageState": 0,
                "enum__Torappu_FifthAnnivExploreValueType": 0, "enum__Torappu_Anniv7thDisplayNodeType": 0,
                "enum__Torappu_AutoChessPeriodType": 0, "enum__Torappu_AutoChessContentType": 0,
                "enum__Torappu_AutoChessPrepareStepType": 0, "enum__Torappu_AutoChessShopTokenDisplayType": 0,
                "enum__Torappu_AutoChessSkillTriggerType": 0, "enum__Torappu_AutoChessBroadcastType": 0,
                "enum__Torappu_AutoChessSkinType": 0, "enum__Torappu_ItemRarity": 0,
                "enum__Torappu_AutoChessSkinVoicePackType": 0, "enum__Torappu_CharWordShowType": 0,
                "enum__Torappu_TemplateMissionBigRewardType": 0, "enum__Torappu_TemplateMissionTitleType": 0,
                "enum__Torappu_TemplateMissionCoinInfoType": 0,
            },
        ),
        "stage": (
            "clz_Torappu_StageTable",
            {
                "clz_Torappu_StageData_ConditionDesc": 0, "clz_Torappu_ItemBundle": 0,
                "clz_Torappu_WeightItemBundle": 0, "list_clz_Torappu_WeightItemBundle": 0,
                "clz_Torappu_StageData_DisplayRewards": 0, "clz_Torappu_StageData_DisplayDetailRewards": 0,
                "clz_Torappu_StageData_StageDropInfo": 0, "clz_Torappu_StageData_ExtraConditionDesc": 0,
                "dict__int__string": 0, "clz_Torappu_StageData_SpecialProgressInfo": 0,
                "clz_Torappu_StageData_SpecialStoryInfo": 0, "clz_Torappu_StageData": 0,
                "dict__string__clz_Torappu_StageData": 0, "clz_Torappu_RuneStageGroupData_RuneStageInst": 0,
                "clz_Torappu_RuneStageGroupData": 0, "dict__string__clz_Torappu_RuneStageGroupData": 0,
                "clz_Torappu_MapThemeData": 0, "dict__string__clz_Torappu_MapThemeData": 0,
                "clz_Torappu_TileAppendInfo": 0, "dict__string__clz_Torappu_TileAppendInfo": 0,
                "clz_Torappu_WeeklyForceOpenTable": 0, "dict__string__clz_Torappu_WeeklyForceOpenTable": 0,
                "dict__string__long": 0, "clz_Torappu_TimelyDropTimeInfo": 0,
                "dict__string__clz_Torappu_TimelyDropTimeInfo": 0,
                "dict__string__clz_Torappu_StageData_StageDropInfo": 0, "clz_Torappu_OverrideDropInfo": 0,
                "dict__string__clz_Torappu_OverrideDropInfo": 0,
                "dict__string__list_clz_Torappu_StageData_ConditionDesc": 0, "clz_Torappu_OverrideUnlockInfo": 0,
                "dict__string__clz_Torappu_OverrideUnlockInfo": 0, "clz_Torappu_TimelyDropInfo": 0,
                "dict__string__clz_Torappu_TimelyDropInfo": 0, "clz_Torappu_StageValidInfo": 0,
                "dict__string__clz_Torappu_StageValidInfo": 0, "clz_Torappu_StageFogInfo": 0,
                "dict__string__clz_Torappu_StageFogInfo": 0, "clz_Torappu_StageStartCond_RequireChar": 0,
                "clz_Torappu_StageStartCond": 0, "dict__string__clz_Torappu_StageStartCond": 0,
                "clz_Torappu_StageDiffGroupTable": 0, "dict__string__clz_Torappu_StageDiffGroupTable": 0,
                "clz_Torappu_StoryStageShowGroup": 0,
                "dict__enum__Torappu_StageDiffGroup__clz_Torappu_StoryStageShowGroup": 0,
                "dict__string__list_dict__enum__Torappu_StageDiffGroup__clz_Torappu_StoryStageShowGroup": 0,
                "clz_Torappu_SpecialBattleFinishStageData": 0,
                "dict__string__clz_Torappu_SpecialBattleFinishStageData": 0, "clz_Torappu_RecordRewardServerData": 0,
                "dict__string__clz_Torappu_RecordRewardServerData": 0, "clz_Torappu_ApProtectZoneInfo_TimeRange": 0,
                "clz_Torappu_ApProtectZoneInfo": 0, "dict__string__clz_Torappu_ApProtectZoneInfo": 0,
                "dict__string__list_string": 0, "clz_Torappu_ActCustomStageData": 0,
                "dict__string__clz_Torappu_ActCustomStageData": 0, "clz_Torappu_StorylineMainlineSplitData": 0,
                "clz_Torappu_StorylineLocationData": 0, "dict__string__clz_Torappu_StorylineLocationData": 0,
                "clz_Torappu_StorylineData": 0, "dict__string__clz_Torappu_StorylineData": 0,
                "clz_Torappu_StorylineMainlineData": 0, "clz_Torappu_StorylineSSData": 0,
                "clz_Torappu_StorylineCollectData": 0, "clz_Torappu_StorylineStorySetData": 0,
                "dict__string__clz_Torappu_StorylineStorySetData": 0, "clz_Torappu_StorylineTagData": 0,
                "dict__string__clz_Torappu_StorylineTagData": 0, "clz_Torappu_StorylineConstData": 0,
                "clz_Torappu_CGGalleryDisplayData": 0, "dict__string__clz_Torappu_CGGalleryDisplayData": 0,
                "clz_Torappu_CGGalleryGroupData": 0, "dict__string__clz_Torappu_CGGalleryGroupData": 0,
                "clz_Torappu_CGGalleryCGCompositeData": 0, "clz_Torappu_CGGalleryCGData": 0,
                "dict__string__clz_Torappu_CGGalleryCGData": 0, "clz_Torappu_SixStarRuneData": 0,
                "dict__string__clz_Torappu_SixStarRuneData": 0, "clz_Torappu_SixStarMilestoneItemData": 0,
                "clz_Torappu_SixStarMilestoneGroupData": 0, "dict__string__clz_Torappu_SixStarMilestoneGroupData": 0,
                "clz_Torappu_SixStarLinkedStageCompatibleInfo": 0,
                "dict__string__clz_Torappu_SixStarLinkedStageCompatibleInfo": 0, "clz_Torappu_ConditionalDropInfo": 0,
                "dict__string__clz_Torappu_ConditionalDropInfo": 0, "clz_Torappu_StageTable": 0,
            },
            {
                "enum__Torappu_StageType": 0, "enum__Torappu_LevelData_Difficulty": 0,
                "enum__Torappu_StageData_PerformanceStageFlag": 0, "enum__Torappu_StageDiffGroup": 0,
                "enum__Torappu_PlayerBattleRank": 0, "enum__Torappu_AppearanceStyle": 0, "enum__Torappu_ItemType": 0,
                "enum__Torappu_StageDropType": 0, "enum__Torappu_OccPer": 0,
                "enum__Torappu_StageData_SpecialStageUnlockProgressType": 0, "enum__Torappu_FogType": 0,
                "enum__Torappu_StageButtonInFogRenderType": 0, "enum__Torappu_EvolvePhase": 0,
                "enum__Torappu_OverrideGameMode": 0, "enum__Torappu_StorylineType": 0,
                "enum__Torappu_StorylineLocationType": 0, "enum__Torappu_StorylineStorySetType": 0,
                "enum__Torappu_CGGalleryCGSource": 0, "enum__Torappu_CGGalleryCGCompositeType": 0,
                "enum__Torappu_SixStarMilestoneRewardType": 0, "enum__Torappu_SixStarStageCompatibleDropType": 0,
            },
        ),
        "zone": (
            "clz_Torappu_ZoneTable",
            {
                "clz_Torappu_ZoneData": 0, "dict__string__clz_Torappu_ZoneData": 0, "clz_Torappu_WeeklyZoneData": 0,
                "dict__string__clz_Torappu_WeeklyZoneData": 0, "clz_Torappu_ZoneValidInfo": 0,
                "dict__string__clz_Torappu_ZoneValidInfo": 0, "clz_Torappu_MainlineZoneData": 0,
                "dict__string__clz_Torappu_MainlineZoneData": 0, "clz_Torappu_ItemBundle": 0,
                "clz_Torappu_RecordRewardInfo": 0, "clz_Torappu_ZoneRecordData": 0,
                "clz_Torappu_ZoneRecordUnlockData": 0, "clz_Torappu_ZoneRecordGroupData": 0,
                "dict__string__clz_Torappu_ZoneRecordGroupData": 0, "dict__string__list_string": 0,
                "clz_Torappu_ZoneRecordMissionData": 0, "dict__string__clz_Torappu_ZoneRecordMissionData": 0,
                "clz_Torappu_ZoneMetaData": 0, "clz_Torappu_ZoneTable": 0,
            },
            {
                "enum__Torappu_ZoneType": 0, "enum__Torappu_WeeklyType": 0,
                "enum__Torappu_MainlineZoneData_ZoneReplayBtnType": 0, "enum__Torappu_StageDiffGroup": 0,
                "enum__Torappu_RecordRewardStageDiff": 0, "enum__Torappu_ItemType": 0,
            },
        ),
        "arkvent": (
            "clz_Torappu_ArkOdcTable",
            {
                "clz_Torappu_ItemBundle": 0, "dict__string__list_clz_Torappu_ItemBundle": 0,
                "clz_Torappu_ArkventMovePresetData": 0, "clz_Torappu_ArkOdcMoveConstData": 0,
                "clz_Torappu_ArkOdcLoadingData": 0, "dict__string__clz_Torappu_ArkOdcLoadingData": 0,
                "clz_Torappu_ArkOdcConstData": 0, "clz_Torappu_ArkOdcTaskTrackingConstData": 0,
                "clz_Torappu_ArkOdcTaskTrackingEntryData": 0,
                "dict__string__clz_Torappu_ArkOdcTaskTrackingEntryData": 0,
                "clz_Torappu_ArkOdcTaskTrackingMainData": 0,
                "dict__string__clz_Torappu_ArkOdcTaskTrackingMainData": 0, "clz_Torappu_ArkOdcTaskTrackingData": 0,
                "clz_Torappu_ArkOdcBasicData": 0, "dict__string__clz_Torappu_ArkOdcBasicData": 0,
                "dict__string__string": 0, "clz_UnityEngine_Vector3": 0, "clz_Torappu_ArkventTaskShowCondition": 0,
                "clz_Torappu_ArkventTaskActorTriggerOperation": 0,
                "dict__string__list_clz_Torappu_ArkventTaskActorTriggerOperation": 0,
                "clz_Torappu_ArkventRangeData": 0, "clz_Torappu_ArkventTaskActorData": 0,
                "dict__string__clz_Torappu_ArkventTaskActorData": 0, "clz_Torappu_ArkventCameraPlatformConfig": 0,
                "clz_Torappu_ArkventCameraConfigData": 0, "dict__string__clz_Torappu_ArkventCameraConfigData": 0,
                "clz_Torappu_ArkventTaskData": 0, "clz_Torappu_ArkventSceneData": 0,
                "dict__int__clz_Torappu_ArkventSceneData": 0, "clz_Torappu_ArkventNameMappingData": 0,
                "clz_Torappu_ArkventInteractBtnStyleData": 0,
                "dict__string__clz_Torappu_ArkventInteractBtnStyleData": 0, "clz_Torappu_ArkventHeadUIData": 0,
                "dict__string__clz_Torappu_ArkventHeadUIData": 0, "clz_Torappu_ArkventBarkItemData": 0,
                "clz_Torappu_ArkventBarkPoolData": 0, "dict__string__clz_Torappu_ArkventBarkPoolData": 0,
                "clz_Torappu_ArkventBarkData": 0, "dict__string__float": 0, "clz_Torappu_ArkventAnimMixData": 0,
                "clz_Torappu_ArkventAudioSpatialProfile": 0, "clz_Torappu_ArkventAudioSourceData": 0,
                "dict__int__list_clz_Torappu_ArkventAudioSourceData": 0, "clz_Torappu_ArkventData": 0,
                "dict__string__clz_Torappu_ArkventData": 0, "clz_Torappu_ArkOdcTable": 0,
            },
            {
                "enum__Torappu_ItemType": 0, "enum__Torappu_SpineFlipMode": 0, "enum__Torappu_EasingType": 0,
                "enum__Torappu_TurningMode": 0, "enum__Torappu_ArkventNPCSpineType": 0,
                "enum__Torappu_ArkventTaskActorType": 0, "enum__Torappu_ArkventTaskVarSeqCompareOperation": 0,
                "enum__Torappu_ArkventTaskActorTriggerType": 0, "enum__Torappu_ArkventRangeType": 0,
                "enum__Torappu_ArkventSpineFaceType": 0, "enum__Torappu_ArkventCameraBlendStyle": 0,
                "enum__Torappu_ArkventAudioMetaFlag": 0, "enum__Torappu_ArkventAudioRollOffType": 0,
                "enum__Torappu_ArkventAudioSpatialType": 0, "enum__Torappu_ArkventAudioTriggerMode": 0,
            },
        ),
    },
}
