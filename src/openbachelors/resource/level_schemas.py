"""Level data layouts of the vendored LevelData schema revisions. Generated; never edit by hand.

Derived from FBS/prts___levels.fbs of OpenArknightsFBS (https://github.com/MooncellWiki/OpenArknightsFBS),
at these commits:
  0cc417e  0cc417e926c511080dd2082b5cdc1b7b62754301
  3cd8398  3cd83986000ba0bd4a88d78a636558cb7505684a
  7179e14  7179e140534a75ebe5f6c44b0e0f93c4b2a6642c
  b11b249  b11b249f1feeb34ba863ae822d81f9ac2c8c3f9f
  6121fa9  6121fa94db86f4067711ea6e21025843e1654e53
  fdeb291  fdeb291d7dc96894b854355c3d1d79cb38aeb3e5
  b24069f  b24069f2c7366ad207a83659d4820689704d6c1f
  f05471a  f05471ac6d2f2d5a9e249dc7b6cf8cde30880bb0
That repository carries no licence file (its README has no licence section); the layouts are vendored
with attribution, and the licence question is recorded, not resolved.
Regenerate: PYTHONPATH=src python -B -m openbachelors.tool.gen_level_schemas
  --fbs <OpenArknightsFBS checkout>
"""

REVISIONS = ("0cc417e", "3cd8398", "7179e14", "b11b249", "6121fa9", "fdeb291", "b24069f", "f05471a")
SOURCE = {
    "repository": "https://github.com/MooncellWiki/OpenArknightsFBS",
    "path": "FBS/prts___levels.fbs",
    "commits": {
        "0cc417e": "0cc417e926c511080dd2082b5cdc1b7b62754301",
        "3cd8398": "3cd83986000ba0bd4a88d78a636558cb7505684a",
        "7179e14": "7179e140534a75ebe5f6c44b0e0f93c4b2a6642c",
        "b11b249": "b11b249f1feeb34ba863ae822d81f9ac2c8c3f9f",
        "6121fa9": "6121fa94db86f4067711ea6e21025843e1654e53",
        "fdeb291": "fdeb291d7dc96894b854355c3d1d79cb38aeb3e5",
        "b24069f": "b24069f2c7366ad207a83659d4820689704d6c1f",
        "f05471a": "f05471ac6d2f2d5a9e249dc7b6cf8cde30880bb0",
    },
}

# table name -> distinct ordered ((field, type), ...) layouts;
# a type is a scalar, string, table or enum name, or [type]
TABLES = {
    "clz_Torappu_Blackboard_DataPair": (
        (
            ("key", "string"), ("value", "float"), ("valueStr", "string"),
        ),
    ),
    "clz_Torappu_LevelData_Options": (
        (
            ("characterLimit", "int"), ("maxLifePoint", "int"), ("initialCost", "int"), ("maxCost", "int"),
            ("costIncreaseTime", "float"), ("moveMultiplier", "float"), ("steeringEnabled", "bool"),
            ("isTrainingLevel", "bool"), ("isHardTrainingLevel", "bool"), ("isPredefinedCardsSelectable", "bool"),
            ("maxPlayTime", "float"), ("functionDisableMask", "enum__Torappu_BattleFunctionDisableMask"),
            ("configBlackBoard", "[clz_Torappu_Blackboard_DataPair]"),
        ),
        (
            ("characterLimit", "int"), ("maxLifePoint", "int"), ("initialCost", "int"), ("maxCost", "int"),
            ("costIncreaseTime", "float"), ("moveMultiplier", "float"), ("steeringEnabled", "bool"),
            ("isTrainingLevel", "bool"), ("isHardTrainingLevel", "bool"), ("isPredefinedCardsSelectable", "bool"),
            ("displayRestTime", "bool"), ("maxPlayTime", "float"),
            ("functionDisableMask", "enum__Torappu_BattleFunctionDisableMask"),
            ("configBlackBoard", "[clz_Torappu_Blackboard_DataPair]"),
        ),
        (
            ("characterLimit", "int"), ("maxLifePoint", "int"), ("initialCost", "int"), ("maxCost", "int"),
            ("costIncreaseTime", "float"), ("moveMultiplier", "float"), ("steeringEnabled", "bool"),
            ("reachableCheckIgnoreStartTile", "bool"), ("isTrainingLevel", "bool"), ("isHardTrainingLevel", "bool"),
            ("isPredefinedCardsSelectable", "bool"), ("displayRestTime", "bool"), ("maxPlayTime", "float"),
            ("functionDisableMask", "enum__Torappu_BattleFunctionDisableMask"),
            ("configBlackBoard", "[clz_Torappu_Blackboard_DataPair]"),
        ),
    ),
    "hg__internal__MapData": (
        (
            ("row_size", "int"), ("column_size", "int"), ("matrix_data", "[short]"),
        ),
    ),
    "clz_UnityEngine_Vector3": (
        (
            ("x", "float"), ("y", "float"), ("z", "float"),
        ),
    ),
    "clz_Torappu_MapEffectData": (
        (
            ("key", "string"), ("offset", "clz_UnityEngine_Vector3"),
            ("direction", "enum__Torappu_SharedConsts_Direction"),
        ),
    ),
    "clz_Torappu_TileData": (
        (
            ("tileKey", "string"), ("heightType", "enum__Torappu_TileData_HeightType"),
            ("buildableType", "enum__Torappu_BuildableType"), ("passableMask", "enum__Torappu_MotionMask"),
            ("playerSideMask", "enum__Torappu_PlayerSideMask"), ("blackboard", "[clz_Torappu_Blackboard_DataPair]"),
            ("effects", "[clz_Torappu_MapEffectData]"),
        ),
    ),
    "clz_Torappu_GridPosition": (
        (
            ("row", "int"), ("col", "int"),
        ),
    ),
    "clz_Torappu_MapData_Edge": (
        (
            ("pos", "clz_Torappu_GridPosition"), ("direction", "enum__Torappu_SharedConsts_Direction"),
            ("blockMask", "enum__Torappu_MotionMask"),
        ),
    ),
    "clz_Torappu_MapData": (
        (
            ("map", "hg__internal__MapData"), ("tiles", "[clz_Torappu_TileData]"),
            ("blockEdges", "[clz_Torappu_MapData_Edge]"), ("tags", "[string]"),
            ("effects", "[clz_Torappu_MapEffectData]"), ("layerRects", "[string]"),
        ),
    ),
    "clz_Torappu_LegacyInLevelRuneData": (
        (
            ("difficultyMask", "enum__Torappu_LevelData_Difficulty"), ("key", "string"),
            ("professionMask", "enum__Torappu_ProfessionCategory"), ("buildableMask", "enum__Torappu_BuildableType"),
            ("blackboard", "[clz_Torappu_Blackboard_DataPair]"),
        ),
    ),
    "clz_Torappu_LevelData_GlobalBuffData": (
        (
            ("prefabKey", "string"), ("blackboard", "[clz_Torappu_Blackboard_DataPair]"),
            ("overrideCameraEffect", "string"), ("passProfessionMaskFlag", "bool"),
            ("professionMask", "enum__Torappu_ProfessionCategory"), ("useExtraData", "bool"),
        ),
        (
            ("prefabKey", "string"), ("blackboard", "[clz_Torappu_Blackboard_DataPair]"),
            ("overrideCameraEffect", "string"), ("passProfessionMaskFlag", "bool"),
            ("professionMask", "enum__Torappu_ProfessionCategory"),
            ("playerSideMask", "enum__Torappu_PlayerSideMask"),
        ),
    ),
    "clz_UnityEngine_Vector2": (
        (
            ("x", "float"), ("y", "float"),
        ),
    ),
    "clz_Torappu_RouteData_CheckpointData": (
        (
            ("type", "enum__Torappu_CheckpointType"), ("time", "float"), ("position", "clz_Torappu_GridPosition"),
            ("reachOffset", "clz_UnityEngine_Vector2"), ("randomizeReachOffset", "bool"), ("reachDistance", "float"),
        ),
    ),
    "clz_Torappu_RouteData": (
        (
            ("motionMode", "enum__Torappu_MotionMode"), ("startPosition", "clz_Torappu_GridPosition"),
            ("endPosition", "clz_Torappu_GridPosition"), ("spawnRandomRange", "clz_UnityEngine_Vector2"),
            ("spawnOffset", "clz_UnityEngine_Vector2"), ("checkpoints", "[clz_Torappu_RouteData_CheckpointData]"),
            ("allowDiagonalMove", "bool"), ("visitEveryTileCenter", "bool"), ("visitEveryNodeCenter", "bool"),
            ("visitEveryCheckPoint", "bool"),
        ),
    ),
    "clz_Torappu_AttributesData": (
        (
            ("maxHp", "int"), ("atk", "int"), ("def", "int"), ("magicResistance", "float"), ("cost", "int"),
            ("blockCnt", "int"), ("moveSpeed", "float"), ("attackSpeed", "float"), ("baseAttackTime", "float"),
            ("respawnTime", "int"), ("hpRecoveryPerSec", "float"), ("spRecoveryPerSec", "float"),
            ("maxDeployCount", "int"), ("maxDeckStackCnt", "int"), ("tauntLevel", "int"), ("massLevel", "int"),
            ("baseForceLevel", "int"), ("stunImmune", "bool"), ("silenceImmune", "bool"), ("sleepImmune", "bool"),
            ("frozenImmune", "bool"), ("levitateImmune", "bool"), ("disarmedCombatImmune", "bool"),
        ),
        (
            ("maxHp", "int"), ("atk", "int"), ("def", "int"), ("magicResistance", "float"), ("cost", "int"),
            ("blockCnt", "int"), ("moveSpeed", "float"), ("attackSpeed", "float"), ("baseAttackTime", "float"),
            ("respawnTime", "int"), ("hpRecoveryPerSec", "float"), ("spRecoveryPerSec", "float"),
            ("maxDeployCount", "int"), ("maxDeckStackCnt", "int"), ("tauntLevel", "int"), ("massLevel", "int"),
            ("baseForceLevel", "int"), ("stunImmune", "bool"), ("silenceImmune", "bool"), ("sleepImmune", "bool"),
            ("frozenImmune", "bool"), ("levitateImmune", "bool"), ("disarmedCombatImmune", "bool"),
            ("fearedImmune", "bool"), ("palsyImmune", "bool"), ("attractImmune", "bool"),
        ),
        (
            ("maxHp", "int"), ("atk", "int"), ("def", "int"), ("magicResistance", "float"), ("cost", "int"),
            ("blockCnt", "int"), ("moveSpeed", "float"), ("attackSpeed", "float"), ("baseAttackTime", "float"),
            ("respawnTime", "int"), ("hpRecoveryPerSec", "float"), ("spRecoveryPerSec", "float"),
            ("maxDeployCount", "int"), ("maxDeckStackCnt", "int"), ("tauntLevel", "int"), ("massLevel", "int"),
            ("baseForceLevel", "int"), ("stunImmune", "bool"), ("silenceImmune", "bool"), ("sleepImmune", "bool"),
            ("frozenImmune", "bool"), ("levitateImmune", "bool"), ("disarmedCombatImmune", "bool"),
            ("fearedImmune", "bool"), ("palsyImmune", "bool"), ("attractImmune", "bool"), ("teleportImmune", "bool"),
            ("groundBoundImmune", "bool"),
        ),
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
    "clz_Torappu_LevelData_EnemyData_ESkillData": (
        (
            ("prefabKey", "string"), ("priority", "int"), ("cooldown", "float"), ("initCooldown", "float"),
            ("spCost", "int"), ("blackboard", "[clz_Torappu_Blackboard_DataPair]"),
        ),
    ),
    "clz_Torappu_LevelData_EnemyData_ESpData": (
        (
            ("spType", "enum__Torappu_SpType"), ("maxSp", "int"), ("initSp", "int"), ("increment", "float"),
        ),
    ),
    "clz_Torappu_DynamicAbilityData": (
        (
            ("atRoot", "bool"), ("prefabKey", "string"), ("blackboard", "[clz_Torappu_Blackboard_DataPair]"),
        ),
    ),
    "clz_Torappu_LevelData_EnemyData_RuntimeData": (
        (
            ("dynamicAbilities", "[clz_Torappu_DynamicAbilityData]"), ("skinData", "[string]"),
        ),
    ),
    "clz_Torappu_LevelData_EnemyData": (
        (
            ("name", "string"), ("description", "string"), ("key", "string"),
            ("attributes", "clz_Torappu_AttributesData"), ("applyWay", "enum__Torappu_SourceApplyWay"),
            ("motion", "enum__Torappu_MotionMode"), ("enemyTags", "[string]"), ("notCountInTotal", "bool"),
            ("alias", "string"), ("lifePointReduce", "int"), ("rangeRadius", "float"), ("numOfExtraDrops", "int"),
            ("viewRadius", "float"), ("levelType", "enum__Torappu_EnemyLevelType"),
            ("talentBlackboard", "[clz_Torappu_Blackboard_DataPair]"),
            ("skills", "[clz_Torappu_LevelData_EnemyData_ESkillData]"),
            ("spData", "clz_Torappu_LevelData_EnemyData_ESpData"),
            ("m_runtimeData", "clz_Torappu_LevelData_EnemyData_RuntimeData"),
        ),
        (
            ("name", "string"), ("description", "string"), ("key", "string"),
            ("attributes", "clz_Torappu_AttributesData"), ("applyWay", "enum__Torappu_SourceApplyWay"),
            ("motion", "enum__Torappu_MotionMode"), ("enemyTags", "[string]"), ("notCountInTotal", "bool"),
            ("alias", "string"), ("lifePointReduce", "int"), ("rangeRadius", "float"), ("numOfExtraDrops", "int"),
            ("viewRadius", "float"), ("levelType", "enum__Torappu_EnemyLevelType"),
            ("talentBlackboard", "[clz_Torappu_Blackboard_DataPair]"),
            ("skills", "[clz_Torappu_LevelData_EnemyData_ESkillData]"),
            ("spData", "clz_Torappu_LevelData_EnemyData_ESpData"),
        ),
    ),
    "clz_Torappu_Undefinable_1_System_String_": (
        (
            ("m_defined", "bool"), ("m_value", "string"),
        ),
    ),
    "clz_Torappu_Undefinable_1_System_Int32_": (
        (
            ("m_defined", "bool"), ("m_value", "int"),
        ),
    ),
    "clz_Torappu_Undefinable_1_System_Single_": (
        (
            ("m_defined", "bool"), ("m_value", "float"),
        ),
    ),
    "clz_Torappu_Undefinable_1_System_Boolean_": (
        (
            ("m_defined", "bool"), ("m_value", "bool"),
        ),
    ),
    "clz_Torappu_EnemyDatabase_AttributesData": (
        (
            ("maxHp", "clz_Torappu_Undefinable_1_System_Int32_"), ("atk", "clz_Torappu_Undefinable_1_System_Int32_"),
            ("def", "clz_Torappu_Undefinable_1_System_Int32_"),
            ("magicResistance", "clz_Torappu_Undefinable_1_System_Single_"),
            ("cost", "clz_Torappu_Undefinable_1_System_Int32_"),
            ("blockCnt", "clz_Torappu_Undefinable_1_System_Int32_"),
            ("moveSpeed", "clz_Torappu_Undefinable_1_System_Single_"),
            ("attackSpeed", "clz_Torappu_Undefinable_1_System_Single_"),
            ("baseAttackTime", "clz_Torappu_Undefinable_1_System_Single_"),
            ("respawnTime", "clz_Torappu_Undefinable_1_System_Int32_"),
            ("hpRecoveryPerSec", "clz_Torappu_Undefinable_1_System_Single_"),
            ("spRecoveryPerSec", "clz_Torappu_Undefinable_1_System_Single_"),
            ("maxDeployCount", "clz_Torappu_Undefinable_1_System_Int32_"),
            ("massLevel", "clz_Torappu_Undefinable_1_System_Int32_"),
            ("baseForceLevel", "clz_Torappu_Undefinable_1_System_Int32_"),
            ("tauntLevel", "clz_Torappu_Undefinable_1_System_Int32_"),
            ("epDamageResistance", "clz_Torappu_Undefinable_1_System_Single_"),
            ("epResistance", "clz_Torappu_Undefinable_1_System_Single_"),
            ("damageHitratePhysical", "clz_Torappu_Undefinable_1_System_Single_"),
            ("damageHitrateMagical", "clz_Torappu_Undefinable_1_System_Single_"),
            ("stunImmune", "clz_Torappu_Undefinable_1_System_Boolean_"),
            ("silenceImmune", "clz_Torappu_Undefinable_1_System_Boolean_"),
            ("sleepImmune", "clz_Torappu_Undefinable_1_System_Boolean_"),
            ("frozenImmune", "clz_Torappu_Undefinable_1_System_Boolean_"),
            ("levitateImmune", "clz_Torappu_Undefinable_1_System_Boolean_"),
            ("disarmedCombatImmune", "clz_Torappu_Undefinable_1_System_Boolean_"),
        ),
        (
            ("maxHp", "clz_Torappu_Undefinable_1_System_Int32_"), ("atk", "clz_Torappu_Undefinable_1_System_Int32_"),
            ("def", "clz_Torappu_Undefinable_1_System_Int32_"),
            ("magicResistance", "clz_Torappu_Undefinable_1_System_Single_"),
            ("cost", "clz_Torappu_Undefinable_1_System_Int32_"),
            ("blockCnt", "clz_Torappu_Undefinable_1_System_Int32_"),
            ("moveSpeed", "clz_Torappu_Undefinable_1_System_Single_"),
            ("attackSpeed", "clz_Torappu_Undefinable_1_System_Single_"),
            ("baseAttackTime", "clz_Torappu_Undefinable_1_System_Single_"),
            ("respawnTime", "clz_Torappu_Undefinable_1_System_Int32_"),
            ("hpRecoveryPerSec", "clz_Torappu_Undefinable_1_System_Single_"),
            ("spRecoveryPerSec", "clz_Torappu_Undefinable_1_System_Single_"),
            ("maxDeployCount", "clz_Torappu_Undefinable_1_System_Int32_"),
            ("massLevel", "clz_Torappu_Undefinable_1_System_Int32_"),
            ("baseForceLevel", "clz_Torappu_Undefinable_1_System_Int32_"),
            ("tauntLevel", "clz_Torappu_Undefinable_1_System_Int32_"),
            ("epDamageResistance", "clz_Torappu_Undefinable_1_System_Single_"),
            ("epResistance", "clz_Torappu_Undefinable_1_System_Single_"),
            ("damageHitratePhysical", "clz_Torappu_Undefinable_1_System_Single_"),
            ("damageHitrateMagical", "clz_Torappu_Undefinable_1_System_Single_"),
            ("epBreakRecoverSpeed", "clz_Torappu_Undefinable_1_System_Single_"),
            ("stunImmune", "clz_Torappu_Undefinable_1_System_Boolean_"),
            ("silenceImmune", "clz_Torappu_Undefinable_1_System_Boolean_"),
            ("sleepImmune", "clz_Torappu_Undefinable_1_System_Boolean_"),
            ("frozenImmune", "clz_Torappu_Undefinable_1_System_Boolean_"),
            ("levitateImmune", "clz_Torappu_Undefinable_1_System_Boolean_"),
            ("disarmedCombatImmune", "clz_Torappu_Undefinable_1_System_Boolean_"),
            ("fearedImmune", "clz_Torappu_Undefinable_1_System_Boolean_"),
            ("palsyImmune", "clz_Torappu_Undefinable_1_System_Boolean_"),
            ("attractImmune", "clz_Torappu_Undefinable_1_System_Boolean_"),
        ),
        (
            ("maxHp", "clz_Torappu_Undefinable_1_System_Int32_"), ("atk", "clz_Torappu_Undefinable_1_System_Int32_"),
            ("def", "clz_Torappu_Undefinable_1_System_Int32_"),
            ("magicResistance", "clz_Torappu_Undefinable_1_System_Single_"),
            ("cost", "clz_Torappu_Undefinable_1_System_Int32_"),
            ("blockCnt", "clz_Torappu_Undefinable_1_System_Int32_"),
            ("moveSpeed", "clz_Torappu_Undefinable_1_System_Single_"),
            ("attackSpeed", "clz_Torappu_Undefinable_1_System_Single_"),
            ("baseAttackTime", "clz_Torappu_Undefinable_1_System_Single_"),
            ("respawnTime", "clz_Torappu_Undefinable_1_System_Int32_"),
            ("hpRecoveryPerSec", "clz_Torappu_Undefinable_1_System_Single_"),
            ("spRecoveryPerSec", "clz_Torappu_Undefinable_1_System_Single_"),
            ("maxDeployCount", "clz_Torappu_Undefinable_1_System_Int32_"),
            ("massLevel", "clz_Torappu_Undefinable_1_System_Int32_"),
            ("baseForceLevel", "clz_Torappu_Undefinable_1_System_Int32_"),
            ("tauntLevel", "clz_Torappu_Undefinable_1_System_Int32_"),
            ("epDamageResistance", "clz_Torappu_Undefinable_1_System_Single_"),
            ("epResistance", "clz_Torappu_Undefinable_1_System_Single_"),
            ("damageHitratePhysical", "clz_Torappu_Undefinable_1_System_Single_"),
            ("damageHitrateMagical", "clz_Torappu_Undefinable_1_System_Single_"),
            ("epBreakRecoverSpeed", "clz_Torappu_Undefinable_1_System_Single_"),
            ("stunImmune", "clz_Torappu_Undefinable_1_System_Boolean_"),
            ("silenceImmune", "clz_Torappu_Undefinable_1_System_Boolean_"),
            ("sleepImmune", "clz_Torappu_Undefinable_1_System_Boolean_"),
            ("frozenImmune", "clz_Torappu_Undefinable_1_System_Boolean_"),
            ("levitateImmune", "clz_Torappu_Undefinable_1_System_Boolean_"),
            ("disarmedCombatImmune", "clz_Torappu_Undefinable_1_System_Boolean_"),
            ("fearedImmune", "clz_Torappu_Undefinable_1_System_Boolean_"),
            ("palsyImmune", "clz_Torappu_Undefinable_1_System_Boolean_"),
            ("attractImmune", "clz_Torappu_Undefinable_1_System_Boolean_"),
            ("teleportImmune", "clz_Torappu_Undefinable_1_System_Boolean_"),
            ("groundBoundImmune", "clz_Torappu_Undefinable_1_System_Boolean_"),
        ),
        (
            ("maxHp", "clz_Torappu_Undefinable_1_System_Int32_"), ("atk", "clz_Torappu_Undefinable_1_System_Int32_"),
            ("def", "clz_Torappu_Undefinable_1_System_Int32_"),
            ("magicResistance", "clz_Torappu_Undefinable_1_System_Single_"),
            ("cost", "clz_Torappu_Undefinable_1_System_Int32_"),
            ("blockCnt", "clz_Torappu_Undefinable_1_System_Int32_"),
            ("moveSpeed", "clz_Torappu_Undefinable_1_System_Single_"),
            ("attackSpeed", "clz_Torappu_Undefinable_1_System_Single_"),
            ("baseAttackTime", "clz_Torappu_Undefinable_1_System_Single_"),
            ("respawnTime", "clz_Torappu_Undefinable_1_System_Int32_"),
            ("hpRecoveryPerSec", "clz_Torappu_Undefinable_1_System_Single_"),
            ("spRecoveryPerSec", "clz_Torappu_Undefinable_1_System_Single_"),
            ("maxDeployCount", "clz_Torappu_Undefinable_1_System_Int32_"),
            ("massLevel", "clz_Torappu_Undefinable_1_System_Int32_"),
            ("baseForceLevel", "clz_Torappu_Undefinable_1_System_Int32_"),
            ("tauntLevel", "clz_Torappu_Undefinable_1_System_Int32_"),
            ("epDamageResistance", "clz_Torappu_Undefinable_1_System_Single_"),
            ("epResistance", "clz_Torappu_Undefinable_1_System_Single_"),
            ("damageHitratePhysical", "clz_Torappu_Undefinable_1_System_Single_"),
            ("damageHitrateMagical", "clz_Torappu_Undefinable_1_System_Single_"),
            ("epBreakRecoverSpeed", "clz_Torappu_Undefinable_1_System_Single_"),
            ("blockVolume", "clz_Torappu_Undefinable_1_System_Int32_"),
            ("stunImmune", "clz_Torappu_Undefinable_1_System_Boolean_"),
            ("silenceImmune", "clz_Torappu_Undefinable_1_System_Boolean_"),
            ("sleepImmune", "clz_Torappu_Undefinable_1_System_Boolean_"),
            ("frozenImmune", "clz_Torappu_Undefinable_1_System_Boolean_"),
            ("levitateImmune", "clz_Torappu_Undefinable_1_System_Boolean_"),
            ("disarmedCombatImmune", "clz_Torappu_Undefinable_1_System_Boolean_"),
            ("fearedImmune", "clz_Torappu_Undefinable_1_System_Boolean_"),
            ("palsyImmune", "clz_Torappu_Undefinable_1_System_Boolean_"),
            ("attractImmune", "clz_Torappu_Undefinable_1_System_Boolean_"),
            ("teleportImmune", "clz_Torappu_Undefinable_1_System_Boolean_"),
            ("groundBoundImmune", "clz_Torappu_Undefinable_1_System_Boolean_"),
            ("isolateImmune", "clz_Torappu_Undefinable_1_System_Boolean_"),
        ),
    ),
    "clz_Torappu_Undefinable_1_Torappu_SourceApplyWay_": (
        (
            ("m_defined", "bool"), ("m_value", "enum__Torappu_SourceApplyWay"),
        ),
    ),
    "clz_Torappu_Undefinable_1_Torappu_MotionMode_": (
        (
            ("m_defined", "bool"), ("m_value", "enum__Torappu_MotionMode"),
        ),
    ),
    "clz_Torappu_Undefinable_1_System_String___": (
        (
            ("m_defined", "bool"), ("m_value", "[string]"),
        ),
    ),
    "clz_Torappu_Undefinable_1_Torappu_EnemyLevelType_": (
        (
            ("m_defined", "bool"), ("m_value", "enum__Torappu_EnemyLevelType"),
        ),
    ),
    "clz_Torappu_EnemyDatabase_EnemyData": (
        (
            ("name", "clz_Torappu_Undefinable_1_System_String_"),
            ("description", "clz_Torappu_Undefinable_1_System_String_"),
            ("prefabKey", "clz_Torappu_Undefinable_1_System_String_"),
            ("attributes", "clz_Torappu_EnemyDatabase_AttributesData"),
            ("applyWay", "clz_Torappu_Undefinable_1_Torappu_SourceApplyWay_"),
            ("motion", "clz_Torappu_Undefinable_1_Torappu_MotionMode_"),
            ("enemyTags", "clz_Torappu_Undefinable_1_System_String___"),
            ("lifePointReduce", "clz_Torappu_Undefinable_1_System_Int32_"),
            ("levelType", "clz_Torappu_Undefinable_1_Torappu_EnemyLevelType_"),
            ("rangeRadius", "clz_Torappu_Undefinable_1_System_Single_"),
            ("numOfExtraDrops", "clz_Torappu_Undefinable_1_System_Int32_"),
            ("viewRadius", "clz_Torappu_Undefinable_1_System_Single_"),
            ("notCountInTotal", "clz_Torappu_Undefinable_1_System_Boolean_"),
            ("talentBlackboard", "[clz_Torappu_Blackboard_DataPair]"),
            ("skills", "[clz_Torappu_LevelData_EnemyData_ESkillData]"),
            ("spData", "clz_Torappu_LevelData_EnemyData_ESpData"),
        ),
    ),
    "clz_Torappu_LevelData_EnemyDataDbReference": (
        (
            ("useDb", "bool"), ("id", "string"), ("level", "int"),
            ("overwrittenData", "clz_Torappu_EnemyDatabase_EnemyData"),
        ),
    ),
    "clz_System_Object": (
        (

        ),
    ),
    "clz_Torappu_LevelData_ActionID": (
        (
            ("waveI", "int"), ("fragI", "int"), ("actionI", "int"),
        ),
    ),
    "clz_Torappu_LevelData_WaveData_FragmentData_ActionData": (
        (
            ("actionType", "enum__Torappu_LevelData_WaveData_FragmentData_ActionData_ActionType"),
            ("managedByScheduler", "bool"), ("key", "string"), ("count", "int"), ("preDelay", "float"),
            ("interval", "float"), ("routeIndex", "int"), ("blockFragment", "bool"), ("autoPreviewRoute", "bool"),
            ("autoDisplayEnemyInfo", "bool"), ("isUnharmfulAndAlwaysCountAsKilled", "bool"),
            ("hiddenGroup", "string"), ("randomSpawnGroupKey", "string"), ("randomSpawnGroupPackKey", "string"),
            ("randomType", "enum__Torappu_LevelData_WaveData_FragmentData_ActionData_RandomType"),
            ("refreshType", "enum__Torappu_LevelData_WaveData_FragmentData_ActionData_RefreshType"),
            ("weight", "int"), ("dontBlockWave", "bool"), ("isValid", "bool"), ("extraMeta", "clz_System_Object"),
            ("actionId", "clz_Torappu_LevelData_ActionID"),
        ),
        (
            ("actionType", "enum__Torappu_LevelData_WaveData_FragmentData_ActionData_ActionType"),
            ("managedByScheduler", "bool"), ("key", "string"), ("count", "int"), ("preDelay", "float"),
            ("interval", "float"), ("routeIndex", "int"), ("blockFragment", "bool"), ("autoPreviewRoute", "bool"),
            ("autoDisplayEnemyInfo", "bool"), ("isUnharmfulAndAlwaysCountAsKilled", "bool"),
            ("hiddenGroup", "string"), ("randomSpawnGroupKey", "string"), ("randomSpawnGroupPackKey", "string"),
            ("randomType", "enum__Torappu_LevelData_WaveData_FragmentData_ActionData_RandomType"),
            ("refreshType", "enum__Torappu_LevelData_WaveData_FragmentData_ActionData_RefreshType"),
            ("weight", "int"), ("dontBlockWave", "bool"), ("forceBlockWaveInBranch", "bool"),
        ),
    ),
    "clz_Torappu_LevelData_WaveData_FragmentData": (
        (
            ("preDelay", "float"), ("actions", "[clz_Torappu_LevelData_WaveData_FragmentData_ActionData]"),
        ),
    ),
    "clz_Torappu_LevelData_WaveData": (
        (
            ("preDelay", "float"), ("postDelay", "float"), ("maxTimeWaitingForNextWave", "float"),
            ("fragments", "[clz_Torappu_LevelData_WaveData_FragmentData]"), ("advancedWaveTag", "string"),
        ),
    ),
    "dict__string__list_clz_Torappu_LevelData_WaveData_FragmentData_ActionData": (
        (
            ("key", "string"), ("value", "[clz_Torappu_LevelData_WaveData_FragmentData_ActionData]"),
        ),
    ),
    "clz_Torappu_LevelData_BranchData_PhaseData": (
        (
            ("preDelay", "float"), ("actions", "[clz_Torappu_LevelData_WaveData_FragmentData_ActionData]"),
            ("m_randomActionGroups", "[dict__string__list_clz_Torappu_LevelData_WaveData_FragmentData_ActionData]"),
            ("m_actionWithRandomSpawn", "[clz_Torappu_LevelData_WaveData_FragmentData_ActionData]"),
            ("m_validActionPackKeys", "[string]"),
        ),
        (
            ("preDelay", "float"), ("actions", "[clz_Torappu_LevelData_WaveData_FragmentData_ActionData]"),
        ),
    ),
    "clz_Torappu_LevelData_BranchData": (
        (
            ("phases", "[clz_Torappu_LevelData_BranchData_PhaseData]"),
        ),
    ),
    "dict__string__clz_Torappu_LevelData_BranchData": (
        (
            ("key", "string"), ("value", "clz_Torappu_LevelData_BranchData"),
        ),
    ),
    "clz_Torappu_CharacterData_UniqueEquipPair": (
        (
            ("key", "string"), ("level", "int"),
        ),
    ),
    "clz_Torappu_CharacterInst_Metadata": (
        (
            ("characterKey", "string"), ("level", "int"), ("phase", "enum__Torappu_EvolvePhase"),
            ("favorPoint", "int"), ("potentialRank", "int"),
        ),
    ),
    "clz_Torappu_LevelData_PredefinedData_PredefinedCharacter": (
        (
            ("position", "clz_Torappu_GridPosition"), ("direction", "enum__Torappu_SharedConsts_Direction"),
            ("hidden", "bool"), ("alias", "string"), ("uniEquipIds", "[clz_Torappu_CharacterData_UniqueEquipPair]"),
            ("inst", "clz_Torappu_CharacterInst_Metadata"), ("skillIndex", "int"), ("mainSkillLvl", "int"),
            ("skinId", "string"), ("tmplId", "string"),
            ("overrideSkillBlackboard", "[clz_Torappu_Blackboard_DataPair]"),
        ),
        (
            ("position", "clz_Torappu_GridPosition"), ("direction", "enum__Torappu_SharedConsts_Direction"),
            ("hidden", "bool"), ("alias", "string"), ("uniEquipIds", "[clz_Torappu_CharacterData_UniqueEquipPair]"),
            ("showSpIllust", "bool"), ("inst", "clz_Torappu_CharacterInst_Metadata"), ("skillIndex", "int"),
            ("mainSkillLvl", "int"), ("skinId", "string"), ("tmplId", "string"),
            ("overrideSkillBlackboard", "[clz_Torappu_Blackboard_DataPair]"),
        ),
        (
            ("position", "clz_Torappu_GridPosition"), ("direction", "enum__Torappu_SharedConsts_Direction"),
            ("hidden", "bool"), ("alias", "string"), ("uniEquipIds", "[clz_Torappu_CharacterData_UniqueEquipPair]"),
            ("showSpIllust", "bool"), ("masterInfos", "[clz_Torappu_CharacterData_MasterInfo]"),
            ("inst", "clz_Torappu_CharacterInst_Metadata"), ("skillIndex", "int"), ("mainSkillLvl", "int"),
            ("skinId", "string"), ("tmplId", "string"),
            ("overrideSkillBlackboard", "[clz_Torappu_Blackboard_DataPair]"),
        ),
        (
            ("position", "clz_Torappu_GridPosition"), ("direction", "enum__Torappu_SharedConsts_Direction"),
            ("hidden", "bool"), ("alias", "string"), ("uniEquipIds", "[clz_Torappu_CharacterData_UniqueEquipPair]"),
            ("showSpIllust", "bool"), ("masterInfos", "[clz_Torappu_CharacterData_MasterInfo]"),
            ("inst", "clz_Torappu_CharacterInst_Metadata"), ("skillIndex", "int"), ("mainSkillLvl", "int"),
            ("skinId", "string"), ("tmplId", "string"),
            ("overrideSkillBlackboard", "[clz_Torappu_Blackboard_DataPair]"),
            ("overrideTalents", "[clz_Torappu_CharacterInst_TalentInst]"),
        ),
    ),
    "clz_Torappu_LevelData_PredefinedData_PredefinedCard": (
        (
            ("hidden", "bool"), ("alias", "string"), ("uniEquipIds", "[clz_Torappu_CharacterData_UniqueEquipPair]"),
            ("inst", "clz_Torappu_CharacterInst_Metadata"), ("skillIndex", "int"), ("mainSkillLvl", "int"),
            ("skinId", "string"), ("tmplId", "string"),
            ("overrideSkillBlackboard", "[clz_Torappu_Blackboard_DataPair]"),
        ),
        (
            ("hidden", "bool"), ("alias", "string"), ("uniEquipIds", "[clz_Torappu_CharacterData_UniqueEquipPair]"),
            ("showSpIllust", "bool"), ("inst", "clz_Torappu_CharacterInst_Metadata"), ("skillIndex", "int"),
            ("mainSkillLvl", "int"), ("skinId", "string"), ("tmplId", "string"),
            ("overrideSkillBlackboard", "[clz_Torappu_Blackboard_DataPair]"),
        ),
        (
            ("hidden", "bool"), ("alias", "string"), ("uniEquipIds", "[clz_Torappu_CharacterData_UniqueEquipPair]"),
            ("showSpIllust", "bool"), ("masterInfos", "[clz_Torappu_CharacterData_MasterInfo]"),
            ("inst", "clz_Torappu_CharacterInst_Metadata"), ("skillIndex", "int"), ("mainSkillLvl", "int"),
            ("skinId", "string"), ("tmplId", "string"),
            ("overrideSkillBlackboard", "[clz_Torappu_Blackboard_DataPair]"),
        ),
        (
            ("hidden", "bool"), ("alias", "string"), ("uniEquipIds", "[clz_Torappu_CharacterData_UniqueEquipPair]"),
            ("showSpIllust", "bool"), ("masterInfos", "[clz_Torappu_CharacterData_MasterInfo]"),
            ("inst", "clz_Torappu_CharacterInst_Metadata"), ("skillIndex", "int"), ("mainSkillLvl", "int"),
            ("skinId", "string"), ("tmplId", "string"),
            ("overrideSkillBlackboard", "[clz_Torappu_Blackboard_DataPair]"),
            ("overrideTalents", "[clz_Torappu_CharacterInst_TalentInst]"),
        ),
    ),
    "clz_Torappu_LevelData_PredefinedData_PredefinedTokenCard": (
        (
            ("initialCnt", "int"), ("hidden", "bool"), ("alias", "string"),
            ("uniEquipIds", "[clz_Torappu_CharacterData_UniqueEquipPair]"),
            ("inst", "clz_Torappu_CharacterInst_Metadata"), ("skillIndex", "int"), ("mainSkillLvl", "int"),
            ("skinId", "string"), ("tmplId", "string"),
            ("overrideSkillBlackboard", "[clz_Torappu_Blackboard_DataPair]"),
        ),
        (
            ("initialCnt", "int"), ("hidden", "bool"), ("alias", "string"),
            ("uniEquipIds", "[clz_Torappu_CharacterData_UniqueEquipPair]"), ("showSpIllust", "bool"),
            ("inst", "clz_Torappu_CharacterInst_Metadata"), ("skillIndex", "int"), ("mainSkillLvl", "int"),
            ("skinId", "string"), ("tmplId", "string"),
            ("overrideSkillBlackboard", "[clz_Torappu_Blackboard_DataPair]"),
        ),
        (
            ("initialCnt", "int"), ("hidden", "bool"), ("alias", "string"),
            ("uniEquipIds", "[clz_Torappu_CharacterData_UniqueEquipPair]"), ("showSpIllust", "bool"),
            ("masterInfos", "[clz_Torappu_CharacterData_MasterInfo]"), ("inst", "clz_Torappu_CharacterInst_Metadata"),
            ("skillIndex", "int"), ("mainSkillLvl", "int"), ("skinId", "string"), ("tmplId", "string"),
            ("overrideSkillBlackboard", "[clz_Torappu_Blackboard_DataPair]"),
        ),
        (
            ("initialCnt", "int"), ("hidden", "bool"), ("alias", "string"),
            ("uniEquipIds", "[clz_Torappu_CharacterData_UniqueEquipPair]"), ("showSpIllust", "bool"),
            ("masterInfos", "[clz_Torappu_CharacterData_MasterInfo]"), ("inst", "clz_Torappu_CharacterInst_Metadata"),
            ("skillIndex", "int"), ("mainSkillLvl", "int"), ("skinId", "string"), ("tmplId", "string"),
            ("overrideSkillBlackboard", "[clz_Torappu_Blackboard_DataPair]"),
            ("overrideTalents", "[clz_Torappu_CharacterInst_TalentInst]"),
        ),
    ),
    "clz_Torappu_LevelData_PredefinedData": (
        (
            ("characterInsts", "[clz_Torappu_LevelData_PredefinedData_PredefinedCharacter]"),
            ("tokenInsts", "[clz_Torappu_LevelData_PredefinedData_PredefinedCharacter]"),
            ("characterCards", "[clz_Torappu_LevelData_PredefinedData_PredefinedCard]"),
            ("tokenCards", "[clz_Torappu_LevelData_PredefinedData_PredefinedTokenCard]"),
        ),
    ),
    "clz_Torappu_LevelData_RuntimeData": (
        (
            ("extraLoadEnemies", "[clz_Torappu_LevelData_EnemyDataDbReference]"),
        ),
    ),
    "clz_Torappu_LevelData": (
        (
            ("options", "clz_Torappu_LevelData_Options"), ("levelId", "string"), ("mapId", "string"),
            ("bgmEvent", "string"), ("environmentSe", "string"), ("mapData", "clz_Torappu_MapData"),
            ("tilesDisallowToLocate", "[clz_Torappu_GridPosition]"), ("runes", "[clz_Torappu_LegacyInLevelRuneData]"),
            ("globalBuffs", "[clz_Torappu_LevelData_GlobalBuffData]"), ("routes", "[clz_Torappu_RouteData]"),
            ("extraRoutes", "[clz_Torappu_RouteData]"), ("enemies", "[clz_Torappu_LevelData_EnemyData]"),
            ("enemyDbRefs", "[clz_Torappu_LevelData_EnemyDataDbReference]"),
            ("waves", "[clz_Torappu_LevelData_WaveData]"),
            ("branches", "[dict__string__clz_Torappu_LevelData_BranchData]"),
            ("predefines", "clz_Torappu_LevelData_PredefinedData"),
            ("hardPredefines", "clz_Torappu_LevelData_PredefinedData"), ("excludeCharIdList", "[string]"),
            ("randomSeed", "int"), ("operaConfig", "string"), ("runtimeData", "clz_Torappu_LevelData_RuntimeData"),
        ),
        (
            ("options", "clz_Torappu_LevelData_Options"), ("levelId", "string"), ("mapId", "string"),
            ("bgmEvent", "string"), ("environmentSe", "string"), ("mapData", "clz_Torappu_MapData"),
            ("tilesDisallowToLocate", "[clz_Torappu_GridPosition]"), ("runes", "[clz_Torappu_LegacyInLevelRuneData]"),
            ("optionalRunes", "[dict__string__list_clz_Torappu_LegacyInLevelRuneData]"),
            ("globalBuffs", "[clz_Torappu_LevelData_GlobalBuffData]"), ("routes", "[clz_Torappu_RouteData]"),
            ("extraRoutes", "[clz_Torappu_RouteData]"), ("enemies", "[clz_Torappu_LevelData_EnemyData]"),
            ("enemyDbRefs", "[clz_Torappu_LevelData_EnemyDataDbReference]"),
            ("waves", "[clz_Torappu_LevelData_WaveData]"),
            ("branches", "[dict__string__clz_Torappu_LevelData_BranchData]"),
            ("predefines", "clz_Torappu_LevelData_PredefinedData"),
            ("hardPredefines", "clz_Torappu_LevelData_PredefinedData"), ("excludeCharIdList", "[string]"),
            ("randomSeed", "int"), ("operaConfig", "string"), ("cameraPlugin", "string"),
        ),
    ),
    "dict__string__list_clz_Torappu_LegacyInLevelRuneData": (
        (
            ("key", "string"), ("value", "[clz_Torappu_LegacyInLevelRuneData]"),
        ),
    ),
    "clz_Torappu_CharacterData_MasterInfo": (
        (
            ("masterId", "string"), ("level", "int"),
        ),
    ),
    "clz_Torappu_CharacterInst_TalentInst": (
        (
            ("prefabKey", "string"), ("blackboard", "[clz_Torappu_Blackboard_DataPair]"),
        ),
    ),
}

# enum name -> distinct (base type, ((member, value), ...)) layouts
ENUMS = {
    "enum__Torappu_BattleFunctionDisableMask": (
        ("int", (
            ("NONE", 0), ("CARD_LIST", 1), ("CHARACTER_MENU", 2), ("CHARACTER_INFO", 4), ("SYSTEM_MENU", 8),
            ("PAUSE_BUTTON", 16), ("SPEED_SWITCHER_BUTTON", 32), ("BATTLE_STATUS", 64), ("COST_PANEL", 128),
            ("SLOW_MOTION", 256), ("PAUSE_BUTTON_INTERACT", 512), ("ALL", 1023),
        )),
        ("int", (
            ("NONE", 0), ("CARD_LIST", 1), ("CHARACTER_MENU", 2), ("CHARACTER_INFO", 4), ("SYSTEM_MENU", 8),
            ("PAUSE_BUTTON", 16), ("SPEED_SWITCHER_BUTTON", 32), ("BATTLE_STATUS", 64), ("COST_PANEL", 128),
            ("SLOW_MOTION", 256), ("PAUSE_BUTTON_INTERACT", 512), ("SYSTEM_MENU_INTERACT", 1024),
            ("SPEED_SWITCHER_BUTTON_INTERACT", 2048), ("UNIT_HUD_SKILL_CAST_MASK", 4096),
            ("WITHDRAWABLE_PANEL", 8192), ("COST_PANEL_KEEP_CHARACTERLIMIT", 16384), ("CHARACTER_LIMIT", 32768),
            ("AUTOCHESS_SELL_OR_DESTORY", 65536), ("CHARACTER_MENU_PANEL", 131072), ("ALL", 262143),
        )),
        ("int", (
            ("NONE", 0), ("CARD_LIST", 1), ("CHARACTER_MENU", 2), ("CHARACTER_INFO", 4), ("SYSTEM_MENU", 8),
            ("PAUSE_BUTTON", 16), ("SPEED_SWITCHER_BUTTON", 32), ("BATTLE_STATUS", 64), ("COST_PANEL", 128),
            ("SLOW_MOTION", 256), ("PAUSE_BUTTON_INTERACT", 512), ("SYSTEM_MENU_INTERACT", 1024),
            ("SPEED_SWITCHER_BUTTON_INTERACT", 2048), ("UNIT_HUD_SKILL_CAST_MASK", 4096),
            ("WITHDRAWABLE_PANEL", 8192), ("COST_PANEL_KEEP_CHARACTERLIMIT", 16384), ("CHARACTER_LIMIT", 32768),
            ("AUTOCHESS_SELL_OR_DESTORY", 65536), ("CHARACTER_MENU_PANEL", 131072), ("DRAG_UI_CARD", 262144),
            ("ALL", 524287),
        )),
    ),
    "enum__Torappu_TileData_HeightType": (
        ("int", (
            ("LOWLAND", 0), ("HIGHLAND", 1), ("E_NUM", 2),
        )),
    ),
    "enum__Torappu_BuildableType": (
        ("int", (
            ("NONE", 0), ("MELEE", 1), ("RANGED", 2), ("ALL", 3),
        )),
    ),
    "enum__Torappu_MotionMask": (
        ("int", (
            ("NONE", 0), ("WALK_ONLY", 1), ("FLY_ONLY", 2), ("ALL", 3),
        )),
    ),
    "enum__Torappu_PlayerSideMask": (
        ("ubyte", (
            ("ALL", 0), ("SIDE_A", 1), ("SIDE_B", 2), ("NONE", 3),
        )),
        ("ubyte", (
            ("ALL", 0), ("SIDE_A", 2), ("SIDE_B", 4), ("NONE", 255),
        )),
        ("ubyte", (
            ("ALL", 0), ("SIDE_A", 2), ("SIDE_B", 4), ("SIDE_C", 8), ("SIDE_D", 16), ("NONE", 255),
        )),
    ),
    "enum__Torappu_Battle_AdvancedBuildableMask": (
        ("int", (
            ("NONE", 0), ("DEFAULT", 1), ("DEEP_SEA", 2), ("TIDE_SEA", 4), ("NIGHT", 8), ("HIDE", 16),
            ("WOODRD_HOLE", 32), ("RIDGE_FIELD", 64),
        )),
    ),
    "enum__Torappu_SharedConsts_Direction": (
        ("int", (
            ("UP", 0), ("RIGHT", 1), ("DOWN", 2), ("LEFT", 3), ("E_NUM", 4), ("INVALID", 4),
        )),
    ),
    "enum__Torappu_LevelData_Difficulty": (
        ("int", (
            ("NONE", 0), ("NORMAL", 1), ("FOUR_STAR", 2), ("EASY", 4), ("ALL", 7),
        )),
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
    "enum__Torappu_MotionMode": (
        ("int", (
            ("WALK", 0), ("FLY", 1), ("E_NUM", 2),
        )),
    ),
    "enum__Torappu_CheckpointType": (
        ("int", (
            ("MOVE", 0), ("WAIT_FOR_SECONDS", 1), ("WAIT_FOR_PLAY_TIME", 2), ("WAIT_CURRENT_FRAGMENT_TIME", 3),
            ("WAIT_CURRENT_WAVE_TIME", 4), ("DISAPPEAR", 5), ("APPEAR_AT_POS", 6), ("ALERT", 7), ("PATROL_MOVE", 8),
            ("WAIT_BOSSRUSH_WAVE", 9), ("INVALID", 10),
        )),
        ("int", (
            ("MOVE", 0), ("WAIT_FOR_SECONDS", 1), ("WAIT_FOR_PLAY_TIME", 2), ("WAIT_CURRENT_FRAGMENT_TIME", 3),
            ("WAIT_CURRENT_WAVE_TIME", 4), ("DISAPPEAR", 5), ("APPEAR_AT_POS", 6), ("ALERT", 7), ("PATROL_MOVE", 8),
            ("WAIT_BOSSRUSH_WAVE", 9), ("MAP_OFFSET_MOVE", 10), ("INVALID", 11),
        )),
    ),
    "enum__Torappu_SourceApplyWay": (
        ("int", (
            ("NONE", 0), ("MELEE", 1), ("RANGED", 2), ("ALL", 3),
        )),
    ),
    "enum__Torappu_EnemyLevelType": (
        ("int", (
            ("NORMAL", 0), ("ELITE", 1), ("BOSS", 2), ("E_NUM", 3),
        )),
    ),
    "enum__Torappu_SpType": (
        ("int", (
            ("NONE", 0), ("INCREASE_WITH_TIME", 1), ("INCREASE_WHEN_ATTACK", 2), ("INCREASE_WHEN_TAKEN_DAMAGE", 4),
            ("ATTACK_OR_DAMAGE", 6), ("ALL", 7),
        )),
    ),
    "enum__Torappu_LevelData_WaveData_FragmentData_ActionData_ActionType": (
        ("int", (
            ("SPAWN", 0), ("PREVIEW_CURSOR", 1), ("STORY", 2), ("TUTORIAL", 3), ("PLAY_BGM", 4),
            ("DISPLAY_ENEMY_INFO", 5), ("ACTIVATE_PREDEFINED", 6), ("PLAY_OPERA", 7), ("TRIGGER_PREDEFINED", 8),
            ("BATTLE_EVENTS", 9), ("WITHDRAW_PREDEFINED", 10), ("E_NUM", 11),
        )),
        ("int", (
            ("SPAWN", 0), ("PREVIEW_CURSOR", 1), ("STORY", 2), ("TUTORIAL", 3), ("PLAY_BGM", 4),
            ("DISPLAY_ENEMY_INFO", 5), ("ACTIVATE_PREDEFINED", 6), ("PLAY_OPERA", 7), ("TRIGGER_PREDEFINED", 8),
            ("BATTLE_EVENTS", 9), ("WITHDRAW_PREDEFINED", 10), ("DIALOG", 11), ("SHOW_ALL_HIDDEN_CARDS", 12),
            ("EMPTY", 13), ("E_NUM", 14),
        )),
    ),
    "enum__Torappu_LevelData_WaveData_FragmentData_ActionData_RandomType": (
        ("int", (
            ("ALWAYS", 0), ("PER_DAY", 1), ("NEVER", 2), ("PER_SETTLE_DAY", 3), ("PER_SEASON", 4),
        )),
    ),
    "enum__Torappu_LevelData_WaveData_FragmentData_ActionData_RefreshType": (
        ("int", (
            ("ALWAYS", 0), ("PER_DAY", 1), ("NEVER", 2), ("PER_SETTLE_DAY", 3), ("PER_SEASON", 4),
        )),
    ),
    "enum__Torappu_EvolvePhase": (
        ("int", (
            ("PHASE_0", 0), ("PHASE_1", 1), ("PHASE_2", 2), ("PHASE_3", 3), ("E_NUM", 4),
        )),
    ),
}

# revision -> (root table, {table name: TABLES variant}, {enum name: ENUMS variant})
LAYOUTS = {
    "0cc417e": (
        "clz_Torappu_LevelData",
        {
            "clz_Torappu_Blackboard_DataPair": 0, "clz_Torappu_LevelData_Options": 0, "hg__internal__MapData": 0,
            "clz_UnityEngine_Vector3": 0, "clz_Torappu_MapEffectData": 0, "clz_Torappu_TileData": 0,
            "clz_Torappu_GridPosition": 0, "clz_Torappu_MapData_Edge": 0, "clz_Torappu_MapData": 0,
            "clz_Torappu_LegacyInLevelRuneData": 0, "clz_Torappu_LevelData_GlobalBuffData": 0,
            "clz_UnityEngine_Vector2": 0, "clz_Torappu_RouteData_CheckpointData": 0, "clz_Torappu_RouteData": 0,
            "clz_Torappu_AttributesData": 0, "clz_Torappu_LevelData_EnemyData_ESkillData": 0,
            "clz_Torappu_LevelData_EnemyData_ESpData": 0, "clz_Torappu_DynamicAbilityData": 0,
            "clz_Torappu_LevelData_EnemyData_RuntimeData": 0, "clz_Torappu_LevelData_EnemyData": 0,
            "clz_Torappu_Undefinable_1_System_String_": 0, "clz_Torappu_Undefinable_1_System_Int32_": 0,
            "clz_Torappu_Undefinable_1_System_Single_": 0, "clz_Torappu_Undefinable_1_System_Boolean_": 0,
            "clz_Torappu_EnemyDatabase_AttributesData": 0, "clz_Torappu_Undefinable_1_Torappu_SourceApplyWay_": 0,
            "clz_Torappu_Undefinable_1_Torappu_MotionMode_": 0, "clz_Torappu_Undefinable_1_System_String___": 0,
            "clz_Torappu_Undefinable_1_Torappu_EnemyLevelType_": 0, "clz_Torappu_EnemyDatabase_EnemyData": 0,
            "clz_Torappu_LevelData_EnemyDataDbReference": 0, "clz_System_Object": 0,
            "clz_Torappu_LevelData_ActionID": 0, "clz_Torappu_LevelData_WaveData_FragmentData_ActionData": 0,
            "clz_Torappu_LevelData_WaveData_FragmentData": 0, "clz_Torappu_LevelData_WaveData": 0,
            "dict__string__list_clz_Torappu_LevelData_WaveData_FragmentData_ActionData": 0,
            "clz_Torappu_LevelData_BranchData_PhaseData": 0, "clz_Torappu_LevelData_BranchData": 0,
            "dict__string__clz_Torappu_LevelData_BranchData": 0, "clz_Torappu_CharacterData_UniqueEquipPair": 0,
            "clz_Torappu_CharacterInst_Metadata": 0, "clz_Torappu_LevelData_PredefinedData_PredefinedCharacter": 0,
            "clz_Torappu_LevelData_PredefinedData_PredefinedCard": 0,
            "clz_Torappu_LevelData_PredefinedData_PredefinedTokenCard": 0, "clz_Torappu_LevelData_PredefinedData": 0,
            "clz_Torappu_LevelData_RuntimeData": 0, "clz_Torappu_LevelData": 0,
        },
        {
            "enum__Torappu_BattleFunctionDisableMask": 0, "enum__Torappu_TileData_HeightType": 0,
            "enum__Torappu_BuildableType": 0, "enum__Torappu_MotionMask": 0, "enum__Torappu_PlayerSideMask": 0,
            "enum__Torappu_Battle_AdvancedBuildableMask": 0, "enum__Torappu_SharedConsts_Direction": 0,
            "enum__Torappu_LevelData_Difficulty": 0, "enum__Torappu_ProfessionCategory": 0,
            "enum__Torappu_MotionMode": 0, "enum__Torappu_CheckpointType": 0, "enum__Torappu_SourceApplyWay": 0,
            "enum__Torappu_EnemyLevelType": 0, "enum__Torappu_SpType": 0,
            "enum__Torappu_LevelData_WaveData_FragmentData_ActionData_ActionType": 0,
            "enum__Torappu_LevelData_WaveData_FragmentData_ActionData_RandomType": 0,
            "enum__Torappu_LevelData_WaveData_FragmentData_ActionData_RefreshType": 0, "enum__Torappu_EvolvePhase": 0,
        },
    ),
    "3cd8398": (
        "clz_Torappu_LevelData",
        {
            "clz_Torappu_Blackboard_DataPair": 0, "clz_Torappu_LevelData_Options": 0, "hg__internal__MapData": 0,
            "clz_UnityEngine_Vector3": 0, "clz_Torappu_MapEffectData": 0, "clz_Torappu_TileData": 0,
            "clz_Torappu_GridPosition": 0, "clz_Torappu_MapData_Edge": 0, "clz_Torappu_MapData": 0,
            "clz_Torappu_LegacyInLevelRuneData": 0, "dict__string__list_clz_Torappu_LegacyInLevelRuneData": 0,
            "clz_Torappu_LevelData_GlobalBuffData": 1, "clz_UnityEngine_Vector2": 0,
            "clz_Torappu_RouteData_CheckpointData": 0, "clz_Torappu_RouteData": 0, "clz_Torappu_AttributesData": 1,
            "clz_Torappu_LevelData_EnemyData_ESkillData": 0, "clz_Torappu_LevelData_EnemyData_ESpData": 0,
            "clz_Torappu_LevelData_EnemyData": 1, "clz_Torappu_Undefinable_1_System_String_": 0,
            "clz_Torappu_Undefinable_1_System_Int32_": 0, "clz_Torappu_Undefinable_1_System_Single_": 0,
            "clz_Torappu_Undefinable_1_System_Boolean_": 0, "clz_Torappu_EnemyDatabase_AttributesData": 1,
            "clz_Torappu_Undefinable_1_Torappu_SourceApplyWay_": 0,
            "clz_Torappu_Undefinable_1_Torappu_MotionMode_": 0, "clz_Torappu_Undefinable_1_System_String___": 0,
            "clz_Torappu_Undefinable_1_Torappu_EnemyLevelType_": 0, "clz_Torappu_EnemyDatabase_EnemyData": 0,
            "clz_Torappu_LevelData_EnemyDataDbReference": 0,
            "clz_Torappu_LevelData_WaveData_FragmentData_ActionData": 1,
            "clz_Torappu_LevelData_WaveData_FragmentData": 0, "clz_Torappu_LevelData_WaveData": 0,
            "clz_Torappu_LevelData_BranchData_PhaseData": 1, "clz_Torappu_LevelData_BranchData": 0,
            "dict__string__clz_Torappu_LevelData_BranchData": 0, "clz_Torappu_CharacterData_UniqueEquipPair": 0,
            "clz_Torappu_CharacterInst_Metadata": 0, "clz_Torappu_LevelData_PredefinedData_PredefinedCharacter": 1,
            "clz_Torappu_LevelData_PredefinedData_PredefinedCard": 1,
            "clz_Torappu_LevelData_PredefinedData_PredefinedTokenCard": 1, "clz_Torappu_LevelData_PredefinedData": 0,
            "clz_Torappu_LevelData": 1,
        },
        {
            "enum__Torappu_BattleFunctionDisableMask": 1, "enum__Torappu_TileData_HeightType": 0,
            "enum__Torappu_BuildableType": 0, "enum__Torappu_MotionMask": 0, "enum__Torappu_PlayerSideMask": 1,
            "enum__Torappu_SharedConsts_Direction": 0, "enum__Torappu_LevelData_Difficulty": 1,
            "enum__Torappu_ProfessionCategory": 0, "enum__Torappu_MotionMode": 0, "enum__Torappu_CheckpointType": 0,
            "enum__Torappu_SourceApplyWay": 0, "enum__Torappu_EnemyLevelType": 0, "enum__Torappu_SpType": 0,
            "enum__Torappu_LevelData_WaveData_FragmentData_ActionData_ActionType": 1,
            "enum__Torappu_LevelData_WaveData_FragmentData_ActionData_RandomType": 0,
            "enum__Torappu_LevelData_WaveData_FragmentData_ActionData_RefreshType": 0, "enum__Torappu_EvolvePhase": 0,
        },
    ),
    "7179e14": (
        "clz_Torappu_LevelData",
        {
            "clz_Torappu_Blackboard_DataPair": 0, "clz_Torappu_LevelData_Options": 0, "hg__internal__MapData": 0,
            "clz_UnityEngine_Vector3": 0, "clz_Torappu_MapEffectData": 0, "clz_Torappu_TileData": 0,
            "clz_Torappu_GridPosition": 0, "clz_Torappu_MapData_Edge": 0, "clz_Torappu_MapData": 0,
            "clz_Torappu_LegacyInLevelRuneData": 0, "dict__string__list_clz_Torappu_LegacyInLevelRuneData": 0,
            "clz_Torappu_LevelData_GlobalBuffData": 1, "clz_UnityEngine_Vector2": 0,
            "clz_Torappu_RouteData_CheckpointData": 0, "clz_Torappu_RouteData": 0, "clz_Torappu_AttributesData": 1,
            "clz_Torappu_LevelData_EnemyData_ESkillData": 0, "clz_Torappu_LevelData_EnemyData_ESpData": 0,
            "clz_Torappu_LevelData_EnemyData": 1, "clz_Torappu_Undefinable_1_System_String_": 0,
            "clz_Torappu_Undefinable_1_System_Int32_": 0, "clz_Torappu_Undefinable_1_System_Single_": 0,
            "clz_Torappu_Undefinable_1_System_Boolean_": 0, "clz_Torappu_EnemyDatabase_AttributesData": 1,
            "clz_Torappu_Undefinable_1_Torappu_SourceApplyWay_": 0,
            "clz_Torappu_Undefinable_1_Torappu_MotionMode_": 0, "clz_Torappu_Undefinable_1_System_String___": 0,
            "clz_Torappu_Undefinable_1_Torappu_EnemyLevelType_": 0, "clz_Torappu_EnemyDatabase_EnemyData": 0,
            "clz_Torappu_LevelData_EnemyDataDbReference": 0,
            "clz_Torappu_LevelData_WaveData_FragmentData_ActionData": 1,
            "clz_Torappu_LevelData_WaveData_FragmentData": 0, "clz_Torappu_LevelData_WaveData": 0,
            "clz_Torappu_LevelData_BranchData_PhaseData": 1, "clz_Torappu_LevelData_BranchData": 0,
            "dict__string__clz_Torappu_LevelData_BranchData": 0, "clz_Torappu_CharacterData_UniqueEquipPair": 0,
            "clz_Torappu_CharacterData_MasterInfo": 0, "clz_Torappu_CharacterInst_Metadata": 0,
            "clz_Torappu_LevelData_PredefinedData_PredefinedCharacter": 2,
            "clz_Torappu_LevelData_PredefinedData_PredefinedCard": 2,
            "clz_Torappu_LevelData_PredefinedData_PredefinedTokenCard": 2, "clz_Torappu_LevelData_PredefinedData": 0,
            "clz_Torappu_LevelData": 1,
        },
        {
            "enum__Torappu_BattleFunctionDisableMask": 1, "enum__Torappu_TileData_HeightType": 0,
            "enum__Torappu_BuildableType": 0, "enum__Torappu_MotionMask": 0, "enum__Torappu_PlayerSideMask": 1,
            "enum__Torappu_SharedConsts_Direction": 0, "enum__Torappu_LevelData_Difficulty": 1,
            "enum__Torappu_ProfessionCategory": 0, "enum__Torappu_MotionMode": 0, "enum__Torappu_CheckpointType": 0,
            "enum__Torappu_SourceApplyWay": 0, "enum__Torappu_EnemyLevelType": 0, "enum__Torappu_SpType": 0,
            "enum__Torappu_LevelData_WaveData_FragmentData_ActionData_ActionType": 1,
            "enum__Torappu_LevelData_WaveData_FragmentData_ActionData_RandomType": 0,
            "enum__Torappu_LevelData_WaveData_FragmentData_ActionData_RefreshType": 0, "enum__Torappu_EvolvePhase": 0,
        },
    ),
    "b11b249": (
        "clz_Torappu_LevelData",
        {
            "clz_Torappu_Blackboard_DataPair": 0, "clz_Torappu_LevelData_Options": 1, "hg__internal__MapData": 0,
            "clz_UnityEngine_Vector3": 0, "clz_Torappu_MapEffectData": 0, "clz_Torappu_TileData": 0,
            "clz_Torappu_GridPosition": 0, "clz_Torappu_MapData_Edge": 0, "clz_Torappu_MapData": 0,
            "clz_Torappu_LegacyInLevelRuneData": 0, "dict__string__list_clz_Torappu_LegacyInLevelRuneData": 0,
            "clz_Torappu_LevelData_GlobalBuffData": 1, "clz_UnityEngine_Vector2": 0,
            "clz_Torappu_RouteData_CheckpointData": 0, "clz_Torappu_RouteData": 0, "clz_Torappu_AttributesData": 1,
            "clz_Torappu_LevelData_EnemyData_ESkillData": 0, "clz_Torappu_LevelData_EnemyData_ESpData": 0,
            "clz_Torappu_LevelData_EnemyData": 1, "clz_Torappu_Undefinable_1_System_String_": 0,
            "clz_Torappu_Undefinable_1_System_Int32_": 0, "clz_Torappu_Undefinable_1_System_Single_": 0,
            "clz_Torappu_Undefinable_1_System_Boolean_": 0, "clz_Torappu_EnemyDatabase_AttributesData": 1,
            "clz_Torappu_Undefinable_1_Torappu_SourceApplyWay_": 0,
            "clz_Torappu_Undefinable_1_Torappu_MotionMode_": 0, "clz_Torappu_Undefinable_1_System_String___": 0,
            "clz_Torappu_Undefinable_1_Torappu_EnemyLevelType_": 0, "clz_Torappu_EnemyDatabase_EnemyData": 0,
            "clz_Torappu_LevelData_EnemyDataDbReference": 0,
            "clz_Torappu_LevelData_WaveData_FragmentData_ActionData": 1,
            "clz_Torappu_LevelData_WaveData_FragmentData": 0, "clz_Torappu_LevelData_WaveData": 0,
            "clz_Torappu_LevelData_BranchData_PhaseData": 1, "clz_Torappu_LevelData_BranchData": 0,
            "dict__string__clz_Torappu_LevelData_BranchData": 0, "clz_Torappu_CharacterData_UniqueEquipPair": 0,
            "clz_Torappu_CharacterData_MasterInfo": 0, "clz_Torappu_CharacterInst_Metadata": 0,
            "clz_Torappu_LevelData_PredefinedData_PredefinedCharacter": 2,
            "clz_Torappu_LevelData_PredefinedData_PredefinedCard": 2,
            "clz_Torappu_LevelData_PredefinedData_PredefinedTokenCard": 2, "clz_Torappu_LevelData_PredefinedData": 0,
            "clz_Torappu_LevelData": 1,
        },
        {
            "enum__Torappu_BattleFunctionDisableMask": 1, "enum__Torappu_TileData_HeightType": 0,
            "enum__Torappu_BuildableType": 0, "enum__Torappu_MotionMask": 0, "enum__Torappu_PlayerSideMask": 1,
            "enum__Torappu_SharedConsts_Direction": 0, "enum__Torappu_LevelData_Difficulty": 1,
            "enum__Torappu_ProfessionCategory": 0, "enum__Torappu_MotionMode": 0, "enum__Torappu_CheckpointType": 1,
            "enum__Torappu_SourceApplyWay": 0, "enum__Torappu_EnemyLevelType": 0, "enum__Torappu_SpType": 0,
            "enum__Torappu_LevelData_WaveData_FragmentData_ActionData_ActionType": 1,
            "enum__Torappu_LevelData_WaveData_FragmentData_ActionData_RandomType": 0,
            "enum__Torappu_LevelData_WaveData_FragmentData_ActionData_RefreshType": 0, "enum__Torappu_EvolvePhase": 0,
        },
    ),
    "6121fa9": (
        "clz_Torappu_LevelData",
        {
            "clz_Torappu_Blackboard_DataPair": 0, "clz_Torappu_LevelData_Options": 1, "hg__internal__MapData": 0,
            "clz_UnityEngine_Vector3": 0, "clz_Torappu_MapEffectData": 0, "clz_Torappu_TileData": 0,
            "clz_Torappu_GridPosition": 0, "clz_Torappu_MapData_Edge": 0, "clz_Torappu_MapData": 0,
            "clz_Torappu_LegacyInLevelRuneData": 0, "dict__string__list_clz_Torappu_LegacyInLevelRuneData": 0,
            "clz_Torappu_LevelData_GlobalBuffData": 1, "clz_UnityEngine_Vector2": 0,
            "clz_Torappu_RouteData_CheckpointData": 0, "clz_Torappu_RouteData": 0, "clz_Torappu_AttributesData": 1,
            "clz_Torappu_LevelData_EnemyData_ESkillData": 0, "clz_Torappu_LevelData_EnemyData_ESpData": 0,
            "clz_Torappu_LevelData_EnemyData": 1, "clz_Torappu_Undefinable_1_System_String_": 0,
            "clz_Torappu_Undefinable_1_System_Int32_": 0, "clz_Torappu_Undefinable_1_System_Single_": 0,
            "clz_Torappu_Undefinable_1_System_Boolean_": 0, "clz_Torappu_EnemyDatabase_AttributesData": 1,
            "clz_Torappu_Undefinable_1_Torappu_SourceApplyWay_": 0,
            "clz_Torappu_Undefinable_1_Torappu_MotionMode_": 0, "clz_Torappu_Undefinable_1_System_String___": 0,
            "clz_Torappu_Undefinable_1_Torappu_EnemyLevelType_": 0, "clz_Torappu_EnemyDatabase_EnemyData": 0,
            "clz_Torappu_LevelData_EnemyDataDbReference": 0,
            "clz_Torappu_LevelData_WaveData_FragmentData_ActionData": 1,
            "clz_Torappu_LevelData_WaveData_FragmentData": 0, "clz_Torappu_LevelData_WaveData": 0,
            "clz_Torappu_LevelData_BranchData_PhaseData": 1, "clz_Torappu_LevelData_BranchData": 0,
            "dict__string__clz_Torappu_LevelData_BranchData": 0, "clz_Torappu_CharacterData_UniqueEquipPair": 0,
            "clz_Torappu_CharacterData_MasterInfo": 0, "clz_Torappu_CharacterInst_Metadata": 0,
            "clz_Torappu_CharacterInst_TalentInst": 0, "clz_Torappu_LevelData_PredefinedData_PredefinedCharacter": 3,
            "clz_Torappu_LevelData_PredefinedData_PredefinedCard": 3,
            "clz_Torappu_LevelData_PredefinedData_PredefinedTokenCard": 3, "clz_Torappu_LevelData_PredefinedData": 0,
            "clz_Torappu_LevelData": 1,
        },
        {
            "enum__Torappu_BattleFunctionDisableMask": 1, "enum__Torappu_TileData_HeightType": 0,
            "enum__Torappu_BuildableType": 0, "enum__Torappu_MotionMask": 0, "enum__Torappu_PlayerSideMask": 1,
            "enum__Torappu_SharedConsts_Direction": 0, "enum__Torappu_LevelData_Difficulty": 1,
            "enum__Torappu_ProfessionCategory": 0, "enum__Torappu_MotionMode": 0, "enum__Torappu_CheckpointType": 1,
            "enum__Torappu_SourceApplyWay": 0, "enum__Torappu_EnemyLevelType": 0, "enum__Torappu_SpType": 0,
            "enum__Torappu_LevelData_WaveData_FragmentData_ActionData_ActionType": 1,
            "enum__Torappu_LevelData_WaveData_FragmentData_ActionData_RandomType": 0,
            "enum__Torappu_LevelData_WaveData_FragmentData_ActionData_RefreshType": 0, "enum__Torappu_EvolvePhase": 0,
        },
    ),
    "fdeb291": (
        "clz_Torappu_LevelData",
        {
            "clz_Torappu_Blackboard_DataPair": 0, "clz_Torappu_LevelData_Options": 1, "hg__internal__MapData": 0,
            "clz_UnityEngine_Vector3": 0, "clz_Torappu_MapEffectData": 0, "clz_Torappu_TileData": 0,
            "clz_Torappu_GridPosition": 0, "clz_Torappu_MapData_Edge": 0, "clz_Torappu_MapData": 0,
            "clz_Torappu_LegacyInLevelRuneData": 0, "dict__string__list_clz_Torappu_LegacyInLevelRuneData": 0,
            "clz_Torappu_LevelData_GlobalBuffData": 1, "clz_UnityEngine_Vector2": 0,
            "clz_Torappu_RouteData_CheckpointData": 0, "clz_Torappu_RouteData": 0, "clz_Torappu_AttributesData": 2,
            "clz_Torappu_LevelData_EnemyData_ESkillData": 0, "clz_Torappu_LevelData_EnemyData_ESpData": 0,
            "clz_Torappu_LevelData_EnemyData": 1, "clz_Torappu_Undefinable_1_System_String_": 0,
            "clz_Torappu_Undefinable_1_System_Int32_": 0, "clz_Torappu_Undefinable_1_System_Single_": 0,
            "clz_Torappu_Undefinable_1_System_Boolean_": 0, "clz_Torappu_EnemyDatabase_AttributesData": 2,
            "clz_Torappu_Undefinable_1_Torappu_SourceApplyWay_": 0,
            "clz_Torappu_Undefinable_1_Torappu_MotionMode_": 0, "clz_Torappu_Undefinable_1_System_String___": 0,
            "clz_Torappu_Undefinable_1_Torappu_EnemyLevelType_": 0, "clz_Torappu_EnemyDatabase_EnemyData": 0,
            "clz_Torappu_LevelData_EnemyDataDbReference": 0,
            "clz_Torappu_LevelData_WaveData_FragmentData_ActionData": 1,
            "clz_Torappu_LevelData_WaveData_FragmentData": 0, "clz_Torappu_LevelData_WaveData": 0,
            "clz_Torappu_LevelData_BranchData_PhaseData": 1, "clz_Torappu_LevelData_BranchData": 0,
            "dict__string__clz_Torappu_LevelData_BranchData": 0, "clz_Torappu_CharacterData_UniqueEquipPair": 0,
            "clz_Torappu_CharacterData_MasterInfo": 0, "clz_Torappu_CharacterInst_Metadata": 0,
            "clz_Torappu_CharacterInst_TalentInst": 0, "clz_Torappu_LevelData_PredefinedData_PredefinedCharacter": 3,
            "clz_Torappu_LevelData_PredefinedData_PredefinedCard": 3,
            "clz_Torappu_LevelData_PredefinedData_PredefinedTokenCard": 3, "clz_Torappu_LevelData_PredefinedData": 0,
            "clz_Torappu_LevelData": 1,
        },
        {
            "enum__Torappu_BattleFunctionDisableMask": 1, "enum__Torappu_TileData_HeightType": 0,
            "enum__Torappu_BuildableType": 0, "enum__Torappu_MotionMask": 0, "enum__Torappu_PlayerSideMask": 1,
            "enum__Torappu_SharedConsts_Direction": 0, "enum__Torappu_LevelData_Difficulty": 1,
            "enum__Torappu_ProfessionCategory": 0, "enum__Torappu_MotionMode": 0, "enum__Torappu_CheckpointType": 1,
            "enum__Torappu_SourceApplyWay": 0, "enum__Torappu_EnemyLevelType": 0, "enum__Torappu_SpType": 0,
            "enum__Torappu_LevelData_WaveData_FragmentData_ActionData_ActionType": 1,
            "enum__Torappu_LevelData_WaveData_FragmentData_ActionData_RandomType": 0,
            "enum__Torappu_LevelData_WaveData_FragmentData_ActionData_RefreshType": 0, "enum__Torappu_EvolvePhase": 0,
        },
    ),
    "b24069f": (
        "clz_Torappu_LevelData",
        {
            "clz_Torappu_Blackboard_DataPair": 0, "clz_Torappu_LevelData_Options": 2, "hg__internal__MapData": 0,
            "clz_UnityEngine_Vector3": 0, "clz_Torappu_MapEffectData": 0, "clz_Torappu_TileData": 0,
            "clz_Torappu_GridPosition": 0, "clz_Torappu_MapData_Edge": 0, "clz_Torappu_MapData": 0,
            "clz_Torappu_LegacyInLevelRuneData": 0, "dict__string__list_clz_Torappu_LegacyInLevelRuneData": 0,
            "clz_Torappu_LevelData_GlobalBuffData": 1, "clz_UnityEngine_Vector2": 0,
            "clz_Torappu_RouteData_CheckpointData": 0, "clz_Torappu_RouteData": 0, "clz_Torappu_AttributesData": 2,
            "clz_Torappu_LevelData_EnemyData_ESkillData": 0, "clz_Torappu_LevelData_EnemyData_ESpData": 0,
            "clz_Torappu_LevelData_EnemyData": 1, "clz_Torappu_Undefinable_1_System_String_": 0,
            "clz_Torappu_Undefinable_1_System_Int32_": 0, "clz_Torappu_Undefinable_1_System_Single_": 0,
            "clz_Torappu_Undefinable_1_System_Boolean_": 0, "clz_Torappu_EnemyDatabase_AttributesData": 2,
            "clz_Torappu_Undefinable_1_Torappu_SourceApplyWay_": 0,
            "clz_Torappu_Undefinable_1_Torappu_MotionMode_": 0, "clz_Torappu_Undefinable_1_System_String___": 0,
            "clz_Torappu_Undefinable_1_Torappu_EnemyLevelType_": 0, "clz_Torappu_EnemyDatabase_EnemyData": 0,
            "clz_Torappu_LevelData_EnemyDataDbReference": 0,
            "clz_Torappu_LevelData_WaveData_FragmentData_ActionData": 1,
            "clz_Torappu_LevelData_WaveData_FragmentData": 0, "clz_Torappu_LevelData_WaveData": 0,
            "clz_Torappu_LevelData_BranchData_PhaseData": 1, "clz_Torappu_LevelData_BranchData": 0,
            "dict__string__clz_Torappu_LevelData_BranchData": 0, "clz_Torappu_CharacterData_UniqueEquipPair": 0,
            "clz_Torappu_CharacterData_MasterInfo": 0, "clz_Torappu_CharacterInst_Metadata": 0,
            "clz_Torappu_CharacterInst_TalentInst": 0, "clz_Torappu_LevelData_PredefinedData_PredefinedCharacter": 3,
            "clz_Torappu_LevelData_PredefinedData_PredefinedCard": 3,
            "clz_Torappu_LevelData_PredefinedData_PredefinedTokenCard": 3, "clz_Torappu_LevelData_PredefinedData": 0,
            "clz_Torappu_LevelData": 1,
        },
        {
            "enum__Torappu_BattleFunctionDisableMask": 2, "enum__Torappu_TileData_HeightType": 0,
            "enum__Torappu_BuildableType": 0, "enum__Torappu_MotionMask": 0, "enum__Torappu_PlayerSideMask": 1,
            "enum__Torappu_SharedConsts_Direction": 0, "enum__Torappu_LevelData_Difficulty": 1,
            "enum__Torappu_ProfessionCategory": 0, "enum__Torappu_MotionMode": 0, "enum__Torappu_CheckpointType": 1,
            "enum__Torappu_SourceApplyWay": 0, "enum__Torappu_EnemyLevelType": 0, "enum__Torappu_SpType": 0,
            "enum__Torappu_LevelData_WaveData_FragmentData_ActionData_ActionType": 1,
            "enum__Torappu_LevelData_WaveData_FragmentData_ActionData_RandomType": 0,
            "enum__Torappu_LevelData_WaveData_FragmentData_ActionData_RefreshType": 0, "enum__Torappu_EvolvePhase": 0,
        },
    ),
    "f05471a": (
        "clz_Torappu_LevelData",
        {
            "clz_Torappu_Blackboard_DataPair": 0, "clz_Torappu_LevelData_Options": 2, "hg__internal__MapData": 0,
            "clz_UnityEngine_Vector3": 0, "clz_Torappu_MapEffectData": 0, "clz_Torappu_TileData": 0,
            "clz_Torappu_GridPosition": 0, "clz_Torappu_MapData_Edge": 0, "clz_Torappu_MapData": 0,
            "clz_Torappu_LegacyInLevelRuneData": 0, "dict__string__list_clz_Torappu_LegacyInLevelRuneData": 0,
            "clz_Torappu_LevelData_GlobalBuffData": 1, "clz_UnityEngine_Vector2": 0,
            "clz_Torappu_RouteData_CheckpointData": 0, "clz_Torappu_RouteData": 0, "clz_Torappu_AttributesData": 3,
            "clz_Torappu_LevelData_EnemyData_ESkillData": 0, "clz_Torappu_LevelData_EnemyData_ESpData": 0,
            "clz_Torappu_LevelData_EnemyData": 1, "clz_Torappu_Undefinable_1_System_String_": 0,
            "clz_Torappu_Undefinable_1_System_Int32_": 0, "clz_Torappu_Undefinable_1_System_Single_": 0,
            "clz_Torappu_Undefinable_1_System_Boolean_": 0, "clz_Torappu_EnemyDatabase_AttributesData": 3,
            "clz_Torappu_Undefinable_1_Torappu_SourceApplyWay_": 0,
            "clz_Torappu_Undefinable_1_Torappu_MotionMode_": 0, "clz_Torappu_Undefinable_1_System_String___": 0,
            "clz_Torappu_Undefinable_1_Torappu_EnemyLevelType_": 0, "clz_Torappu_EnemyDatabase_EnemyData": 0,
            "clz_Torappu_LevelData_EnemyDataDbReference": 0,
            "clz_Torappu_LevelData_WaveData_FragmentData_ActionData": 1,
            "clz_Torappu_LevelData_WaveData_FragmentData": 0, "clz_Torappu_LevelData_WaveData": 0,
            "clz_Torappu_LevelData_BranchData_PhaseData": 1, "clz_Torappu_LevelData_BranchData": 0,
            "dict__string__clz_Torappu_LevelData_BranchData": 0, "clz_Torappu_CharacterData_UniqueEquipPair": 0,
            "clz_Torappu_CharacterData_MasterInfo": 0, "clz_Torappu_CharacterInst_Metadata": 0,
            "clz_Torappu_CharacterInst_TalentInst": 0, "clz_Torappu_LevelData_PredefinedData_PredefinedCharacter": 3,
            "clz_Torappu_LevelData_PredefinedData_PredefinedCard": 3,
            "clz_Torappu_LevelData_PredefinedData_PredefinedTokenCard": 3, "clz_Torappu_LevelData_PredefinedData": 0,
            "clz_Torappu_LevelData": 1,
        },
        {
            "enum__Torappu_BattleFunctionDisableMask": 2, "enum__Torappu_TileData_HeightType": 0,
            "enum__Torappu_BuildableType": 0, "enum__Torappu_MotionMask": 0, "enum__Torappu_PlayerSideMask": 2,
            "enum__Torappu_SharedConsts_Direction": 0, "enum__Torappu_LevelData_Difficulty": 1,
            "enum__Torappu_ProfessionCategory": 0, "enum__Torappu_MotionMode": 0, "enum__Torappu_CheckpointType": 1,
            "enum__Torappu_SourceApplyWay": 0, "enum__Torappu_EnemyLevelType": 0, "enum__Torappu_SpType": 0,
            "enum__Torappu_LevelData_WaveData_FragmentData_ActionData_ActionType": 1,
            "enum__Torappu_LevelData_WaveData_FragmentData_ActionData_RandomType": 0,
            "enum__Torappu_LevelData_WaveData_FragmentData_ActionData_RefreshType": 0, "enum__Torappu_EvolvePhase": 0,
        },
    ),
}
