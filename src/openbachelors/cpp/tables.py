# SPDX-License-Identifier: AGPL-3.0-only
# Derived from SaionjiReisaki/cpp-data-worker @ c705d5606c3f6331a6f57976f17fe3492611c5c2,
# src/works/arknights-kengxxiao.ts and src/zutils.ts; ported from TypeScript to Python.
import copy
import hashlib
import logging
import math
import re
import threading
from pathlib import Path
from typing import Literal

from ..const import region
from ..const.filepath import RES_EXCEL_DIRPATH
from ..util.const_json_loader import const_json_loader
from ..char_build.upgrade_cost import GrowthCost, active_growth_cost


logger = logging.getLogger(__name__)

CONTAINER_NAME = "arknights-kengxxiao-zh_CN"
SCHEMA = 9
PROJECTOR_REVISION = "cpp-data-worker@c705d56:arknights-kengxxiao:2"
CONTAINER_TYPE = "@orz/cpp/data-container"
CONTAINER_VERSION = 1
DATA_VERSION_PATH = Path(RES_EXCEL_DIRPATH + "data_version.txt")

# Result key -> table name, in the order of the worker's table list.
TABLES = {
    "exCharacters": "character_table",
    "exPatchCharacters": "char_patch_table",
    "exSkin": "skin_table",
    "exSkills": "skill_table",
    "exUniEquips": "uniequip_table",
    "exItems": "item_table",
    "exBuilding": "building_data",
    "exStage": "stage_table",
    "exRetro": "retro_table",
    "exZone": "zone_table",
    "exEnemies": "enemy_handbook_table",
    "exShop": "shop_client_table",
    "exSpecialOperators": "special_operator_table",
    "charMaster": "char_master_table",
    "gacha": "gacha_table",
}

# Read for exGameConst, which holds the maps Closure++ otherwise has built in.
GAME_CONST_TABLE = "gamedata_const"


class CppDataUnavailable(Exception):
    def __init__(self, code: Literal["unsupported_region", "missing_source"]) -> None:
        super().__init__(code)
        self.code = code


def _source_path(table: str) -> Path:
    return Path(RES_EXCEL_DIRPATH + table + ".json")


def _sources() -> list[Path]:
    return [_source_path(table) for table in (*TABLES.values(), GAME_CONST_TABLE)] + [DATA_VERSION_PATH]


def container_version(name: str, schema: int, revision: str, sources: list[Path]) -> dict:
    digest = hashlib.sha256()
    for part in (name, str(schema), revision):
        digest.update(part.encode("utf-8") + b"\0")
    newest = 0
    try:
        for source in sources:
            digest.update(source.name.encode("utf-8") + b"\0")
            digest.update(hashlib.sha256(source.read_bytes()).digest())
            newest = max(newest, source.stat().st_mtime_ns // 1_000_000)
        version_text = DATA_VERSION_PATH.read_text(encoding="utf-8")
        if not sources:
            newest = DATA_VERSION_PATH.stat().st_mtime_ns // 1_000_000
    except FileNotFoundError as exc:
        raise CppDataUnavailable("missing_source") from exc
    change = next((line for line in version_text.splitlines() if line.startswith("Change:")), None)
    if change is None:
        raise CppDataUnavailable("missing_source")
    return {
        "id": digest.hexdigest(),
        "text": "OBS " + change.strip(),
        "timestamp": int(newest),
        "sources": ["obs:res/excel"],
        "schema": schema,
    }


# zod's parse, written as plain functions: each takes a value and returns the stripped, transformed result.
_UNDEF = object()


class _Invalid(Exception):
    def __init__(self, message: str, path: list | None = None) -> None:
        super().__init__(message)
        self.message = message
        self.path = path if path is not None else []


def _get(obj, key):
    return obj.get(key, _UNDEF) if isinstance(obj, dict) else _UNDEF


def _chain(obj, *keys):
    for key in keys:
        if obj is None or obj is _UNDEF:
            return _UNDEF
        obj = _get(obj, key)
    return obj


def _nullish(value):
    return value is None or value is _UNDEF


def _truthy(value) -> bool:
    if value is None or value is _UNDEF:
        return False
    if isinstance(value, (bool, int, float, str)):
        return bool(value) and value == value
    return True


def _list(value) -> list:
    return value if isinstance(value, list) else []


def _entries(value):
    if isinstance(value, dict):
        return list(value.items())
    if isinstance(value, list):
        return [(str(i), x) for i, x in enumerate(value)]
    if _nullish(value):
        raise TypeError("Cannot convert undefined or null to object")
    return []


_JS_SPACE = "".join(
    map(
        chr,
        [
            *(9, 10, 11, 12, 13, 32, 0xA0, 0x1680),
            *range(0x2000, 0x200B),
            *(0x2028, 0x2029, 0x202F, 0x205F, 0x3000, 0xFEFF),
        ],
    )
)


def _trim(text: str) -> str:
    return text.strip(_JS_SPACE)


def _string(value):
    if isinstance(value, str):
        return value
    raise _Invalid("Expected string")


def _number(value):
    if isinstance(value, bool) or not isinstance(value, (int, float)) or value != value:
        raise _Invalid("Expected number")
    if isinstance(value, float) and value.is_integer() and abs(value) < 2**53:
        return int(value)
    return value


def _boolean(value):
    if isinstance(value, bool):
        return value
    raise _Invalid("Expected boolean")


def _null(value):
    if value is None:
        return None
    raise _Invalid("Expected null")


def _union(*options):
    def parse(value):
        for option in options:
            try:
                return option(value)
            except _Invalid:
                pass
        raise _Invalid("Invalid input")

    return parse


def _enum(*names):
    allowed = frozenset(names)

    def parse(value):
        if isinstance(value, str) and value in allowed:
            return value
        raise _Invalid("Invalid enum value")

    return parse


def _literals(mapping):
    def parse(value):
        if isinstance(value, (int, float)) and not isinstance(value, bool) and value in mapping:
            return mapping[value]
        raise _Invalid("Invalid literal value")

    return parse


def _object(fields, optional=()):
    def parse(value):
        if not isinstance(value, dict):
            raise _Invalid("Expected object")
        out = {}
        for key, field in fields.items():
            item = value.get(key, _UNDEF)
            if item is _UNDEF:
                if key in optional:
                    continue
                raise _Invalid("Required", [key])
            try:
                out[key] = field(item)
            except _Invalid as exc:
                exc.path.insert(0, key)
                raise
        return out

    return parse


def _record(item):
    def parse(value):
        if not isinstance(value, dict):
            raise _Invalid("Expected object")
        out = {}
        for key, entry in value.items():
            try:
                out[key] = item(entry)
            except _Invalid as exc:
                exc.path.insert(0, key)
                raise
        return out

    return parse


def _array(item):
    def parse(value):
        if isinstance(value, dict) and not value:
            value = []
        if not isinstance(value, list):
            raise _Invalid("Expected array")
        out = []
        for index, entry in enumerate(value):
            try:
                out.append(item(entry))
            except _Invalid as exc:
                exc.path.insert(0, index)
                raise
        return out

    return parse


def _unwrap(schema, value):
    try:
        return schema(value)
    except _Invalid as exc:
        raise ValueError(
            "Validation errors: \n\n[invalid] at " + ".".join(str(p) for p in exc.path) + ": " + exc.message
        ) from None


def _null_or(item):
    return _union(item, _null)


_phase = _union(
    _enum("PHASE_0", "PHASE_1", "PHASE_2"),
    _literals({0: "PHASE_0", 1: "PHASE_1", 2: "PHASE_2"}),
)

_rarity = _union(
    _enum("TIER_1", "TIER_2", "TIER_3", "TIER_4", "TIER_5", "TIER_6"),
    _literals({i: f"TIER_{i + 1}" for i in range(6)}),
)

_level_up_cost = _object({"id": _string, "count": _number, "type": _enum("MATERIAL", "GOLD")})
_unlock_cond = _object({"phase": _phase, "level": _number})

_character = _object(
    {
        "name": _string,
        "description": _null_or(_string),
        "displayNumber": _null_or(_string),
        "appellation": _string,
        "profession": _enum(
            "CASTER", "MEDIC", "PIONEER", "SNIPER", "SPECIAL", "SUPPORT", "TANK", "WARRIOR", "TRAP", "TOKEN"
        ),
        "position": _enum("MELEE", "RANGED", "ALL", "NONE"),
        "rarity": _rarity,
        "spTargetType": _string,
        "skills": _array(
            _object(
                {
                    "skillId": _null_or(_string),
                    "levelUpCostCond": _array(
                        _object(
                            {
                                "unlockCond": _unlock_cond,
                                "lvlUpTime": _number,
                                "levelUpCost": _null_or(_array(_level_up_cost)),
                            }
                        )
                    ),
                },
                optional=("levelUpCostCond",),
            )
        ),
        "allSkillLvlup": _array(
            _object({"unlockCond": _unlock_cond, "lvlUpCost": _null_or(_array(_level_up_cost))})
        ),
        "phases": _array(_object({"maxLevel": _number, "evolveCost": _null_or(_array(_level_up_cost))})),
    }
)

_stage = _object(
    {
        "stageId": _string,
        "zoneId": _string,
        "code": _null_or(_string),
        "name": _null_or(_string),
        "difficulty": _enum("NORMAL", "FOUR_STAR", "SIX_STAR"),
        "diffGroup": _enum("NONE", "EASY", "NORMAL", "TOUGH", "ALL"),
        "apCost": _number,
    }
)

_string_array = _array(_string)
_number_rows = _array(_array(_number))

_ARKNIGHTS_KENGXXIAO = _object(
    {
        "exCharacters": _record(_character),
        "exPatchCharacters": _object(
            {
                "infos": _record(_object({"tmplIds": _string_array, "default": _string})),
                "patchChars": _record(_character),
            }
        ),
        "exSkin": _object(
            {
                "buildinEvolveMap": _record(_record(_string)),
                "buildinPatchMap": _record(_record(_string)),
                "charSkins": _record(
                    _object(
                        {
                            "skinId": _string,
                            "charId": _string,
                            "tmplId": _null_or(_string),
                            "dynIllust": _boolean,
                            "displaySkin": _object(
                                {
                                    "skinName": _null_or(_string),
                                    "skinGroupId": _null_or(_string),
                                    "skinGroupName": _null_or(_string),
                                    "sortId": _number,
                                    "getTime": _number,
                                    "obtainApproach": _null_or(_string),
                                    "displayTagId": _null_or(_string),
                                }
                            ),
                        }
                    )
                ),
                "brandList": _record(
                    _object(
                        {
                            "brandId": _string,
                            "brandName": _string,
                            "brandCapitalName": _null_or(_string),
                            "sortId": _number,
                            "groupList": _array(_object({"skinGroupId": _string})),
                        }
                    )
                ),
            }
        ),
        "exSkills": _record(
            _object(
                {
                    "skillId": _string,
                    "iconId": _null_or(_string),
                    "levels": _array(_object({"name": _string})),
                }
            )
        ),
        "exUniEquips": _object(
            {
                "equipDict": _record(
                    _object(
                        {
                            "uniEquipId": _string,
                            "charId": _string,
                            "unlockEvolvePhase": _phase,
                            "typeName1": _string,
                            "typeName2": _null_or(_string),
                            "uniEquipName": _string,
                            "equipShiningColor": _string,
                            "charEquipOrder": _number,
                            "typeIcon": _string,
                            "itemCost": _null_or(_record(_array(_level_up_cost))),
                            "tmplId": _null_or(_string),
                            "missionList": _string_array,
                        }
                    )
                ),
                "missionList": _record(
                    _object(
                        {
                            "template": _string,
                            "desc": _string,
                            "paramList": _string_array,
                            "uniEquipId": _string,
                            "uniEquipMissionSort": _number,
                            "jumpStageId": _null_or(_string),
                        }
                    )
                ),
                "charEquip": _record(_string_array),
            }
        ),
        "exItems": _object(
            {
                "items": _record(
                    _object(
                        {
                            "itemId": _string,
                            "iconId": _string,
                            "name": _string,
                            "rarity": _rarity,
                            "sortId": _number,
                            "itemType": _union(_string, _number),
                            "classifyType": _string,
                        }
                    )
                ),
                "expItems": _record(_object({"id": _string, "gainExp": _number})),
            }
        ),
        "exBuilding": _object(
            {
                "workshopFormulas": _record(
                    _object(
                        {
                            "sortId": _number,
                            "formulaId": _string,
                            "itemId": _string,
                            "count": _number,
                            "goldCost": _number,
                            "apCost": _number,
                            "formulaType": _enum("F_BUILDING", "F_ASC", "F_EVOLVE", "F_SKILL"),
                            "extraOutcomeRate": _number,
                            "extraOutcomeGroup": _array(
                                _object({"weight": _number, "itemId": _string, "itemCount": _number})
                            ),
                            "costs": _array(_level_up_cost),
                        }
                    )
                ),
                "manufactFormulas": _record(
                    _object(
                        {
                            "formulaId": _string,
                            "itemId": _string,
                            "count": _number,
                            "costs": _array(_level_up_cost),
                            "formulaType": _enum("F_EXP", "F_ASC", "F_GOLD", "F_DIAMOND"),
                        }
                    )
                ),
                "rooms": _record(_object({"name": _string})),
                "buffs": _record(
                    _object(
                        {
                            "buffName": _string,
                            "roomType": _string,
                            "skillIcon": _string,
                            "efficiency": _number,
                            "sortId": _number,
                        }
                    )
                ),
                "chars": _record(
                    _object(
                        {
                            "buffChar": _array(
                                _object({"buffData": _array(_object({"buffId": _string, "cond": _unlock_cond}))})
                            )
                        }
                    )
                ),
            }
        ),
        "exStage": _object({"stages": _record(_stage)}),
        "exRetro": _object(
            {
                "zoneToRetro": _record(_string),
                "retroActList": _record(_object({"retroId": _string, "index": _number, "name": _string})),
                "stageList": _record(_stage),
            }
        ),
        "exZone": _object(
            {
                "zones": _record(
                    _object(
                        {
                            "zoneID": _string,
                            "zoneIndex": _number,
                            "zoneNameFirst": _null_or(_string),
                            "zoneNameSecond": _null_or(_string),
                            "type": _enum(
                                "MAINLINE",
                                "WEEKLY",
                                "CAMPAIGN",
                                "CLIMB_TOWER",
                                "ACTIVITY",
                                "SIDESTORY",
                                "GUIDE",
                                "ROGUELIKE",
                                "BRANCHLINE",
                                "MAINLINE_ACTIVITY",
                                "MAINLINE_RETRO",
                            ),
                        }
                    )
                )
            }
        ),
        "exEnemies": _object(
            {"enemyData": _record(_object({"name": _string, "enemyLevel": _enum("NORMAL", "ELITE", "BOSS")}))}
        ),
        "exShop": _object(
            {
                "recommendList": _array(
                    _object(
                        {
                            "tagName": _string,
                            "startDatetime": _number,
                            "endDatetime": _number,
                            "skins": _array(_object({"skinId": _string, "goodId": _null_or(_string)})),
                        }
                    )
                ),
                "carousels": _array(_object({"skinId": _string, "startTime": _number, "endTime": _number})),
            }
        ),
        "exSpecialOperators": _object(
            {
                "modeData": _array(_object({"type": _string, "typeName": _string})),
                "operatorBasicData": _record(
                    _object({"soCharId": _string, "targetType": _string, "targetTopicName": _string})
                ),
                "operatorDetailData": _record(
                    _object(
                        {
                            "specialOperatorExpMap": _array(_array(_number)),
                            "nodeUnlockData": _record(
                                _object(
                                    {
                                        "nodeId": _string,
                                        "nodeType": _enum("EVOLVE", "SKILL", "UNIEQUIP", "MASTER"),
                                        "unlockEvolvePhase": _phase,
                                        "unlockLevel": _number,
                                        "unlockTaskId": _null_or(_string),
                                        "frontNodeId": _null_or(_string),
                                    }
                                )
                            ),
                            "evolveNodeData": _record(_object({"nodeId": _string, "toEvolvePhase": _phase})),
                            "skillNodeData": _record(
                                _object(
                                    {
                                        "nodeId": _string,
                                        "skillKey": _string,
                                        "skillLevel": _number,
                                        "skillSpLevel": _number,
                                    }
                                )
                            ),
                            "uniEquipNodeData": _record(
                                _object({"nodeId": _string, "uniEquipId": _string, "equipLevel": _number})
                            ),
                            "masterNodeData": _record(
                                _object({"nodeId": _string, "masterId": _string, "level": _number})
                            ),
                        }
                    )
                ),
                "nodeUnlockMissionData": _record(_object({"id": _string, "description": _string})),
                "masterNames": _record(_string),
            }
        ),
        "exRecruit": _object(
            {
                "tags": _array(_object({"tagId": _number, "tagName": _string})),
                "pool": _array(_object({"charId": _string, "tags": _array(_number)})),
            }
        ),
        "exGameConst": _object(
            {
                "characterExpMap": _number_rows,
                "characterUpgradeCostMap": _number_rows,
                "evolveGoldCost": _number_rows,
            }
        ),
    },
    optional=("exGameConst",),
)


def _slim_skins(ex_skin):
    char_skins = {}
    for skin_id, skin in _entries(_get(ex_skin, "charSkins")):
        if "@" not in skin_id:
            continue
        d = skin["displaySkin"]
        char_skins[skin_id] = {
            "skinId": _get(skin, "skinId"),
            "charId": _get(skin, "charId"),
            "tmplId": _get(skin, "tmplId"),
            "dynIllust": _truthy(_get(skin, "dynIllustId")),
            "displaySkin": {
                key: _get(d, key)
                for key in (
                    "skinName",
                    "skinGroupId",
                    "skinGroupName",
                    "sortId",
                    "getTime",
                    "obtainApproach",
                    "displayTagId",
                )
            },
        }

    brand_list = {}
    for brand_id, brand in _entries(_get(ex_skin, "brandList")):
        brand_list[brand_id] = {
            "brandId": _get(brand, "brandId"),
            # zh_CN writes one brand as "巫异盛宴 ".
            "brandName": _trim(brand["brandName"]),
            "brandCapitalName": _get(brand, "brandCapitalName"),
            "sortId": _get(brand, "sortId"),
            "groupList": [{"skinGroupId": _get(g, "skinGroupId")} for g in _list(_get(brand, "groupList"))],
        }

    return {
        "buildinEvolveMap": _get(ex_skin, "buildinEvolveMap"),
        "buildinPatchMap": _get(ex_skin, "buildinPatchMap"),
        "charSkins": char_skins,
        "brandList": brand_list,
    }


def _slim_shop(ex_shop):
    recommend_list = []
    for tab in _list(_get(ex_shop, "recommendList")):
        items = [d for g in _list(_get(tab, "groupList")) for d in _list(_get(g, "dataList"))]
        if not any(_get(d, "cmd") == "SKINSHOP" for d in items):
            continue
        skins = []

        def add(skin_id, good_id):
            if not any(s["skinId"] == skin_id for s in skins):
                skins.append({"skinId": skin_id, "goodId": good_id})

        for d in items:
            if _get(d, "cmd") == "SKINSHOP" and _truthy(_get(d, "skinId")):
                param = _get(d, "param1")
                add(_get(d, "skinId"), None if _nullish(param) else param)
        for skin_id in _list(_chain(tab, "templateParam", "normalSkinParam", "skinIds")):
            add(skin_id, None)
        recommend_list.append(
            {
                "tagName": _get(tab, "tagName"),
                "startDatetime": _get(tab, "startDatetime"),
                "endDatetime": _get(tab, "endDatetime"),
                "skins": skins,
            }
        )

    carousels = [
        {"skinId": _get(i, "skinId"), "startTime": _get(i, "startTime"), "endTime": _get(i, "endTime")}
        for c in _list(_get(ex_shop, "carousels"))
        for i in _list(_get(c, "items"))
        if _get(i, "cmd") == "SKINSHOP" and _truthy(_get(i, "skinId"))
    ]
    return {"recommendList": recommend_list, "carousels": carousels}


def _or(value, fallback):
    return fallback if _nullish(value) else value


def _slim_special_operators(table, char_master):
    node_types = ("EVOLVE", "SKILL", "UNIEQUIP", "MASTER")
    mission_ids = {}
    operator_detail_data = {}
    for char_id, detail in _entries(_or(_get(table, "operatorDetailData"), {})):
        node_unlock_data = {}
        for node_id, node in _entries(_or(_get(detail, "nodeUnlockData"), {})):
            if _get(node, "nodeType") not in node_types:
                continue
            if _truthy(_get(node, "unlockTaskId")):
                mission_ids[_get(node, "unlockTaskId")] = None
            node_unlock_data[node_id] = {
                key: _get(node, key)
                for key in (
                    "nodeId",
                    "nodeType",
                    "unlockEvolvePhase",
                    "unlockLevel",
                    "unlockTaskId",
                    "frontNodeId",
                )
            }
        operator_detail_data[char_id] = {
            # -1 marks the levels past the phase's maximum.
            "specialOperatorExpMap": [
                [x for x in _list(exps) if x != -1] for exps in _list(_get(detail, "specialOperatorExpMap"))
            ],
            "nodeUnlockData": node_unlock_data,
            "evolveNodeData": _or(_get(detail, "evolveNodeData"), {}),
            "skillNodeData": _or(_get(detail, "skillNodeData"), {}),
            "uniEquipNodeData": _or(_get(detail, "uniEquipNodeData"), {}),
            "masterNodeData": _or(_get(detail, "masterNodeData"), {}),
        }

    node_unlock_mission_data = {}
    for mission_id in mission_ids:
        mission = _chain(table, "nodeUnlockMissionData", mission_id)
        if _truthy(mission):
            node_unlock_mission_data[mission_id] = {
                "id": _get(mission, "id"),
                "description": _get(mission, "description"),
            }

    # char_master_table groups the candidates by masterId; a table with a single master is that group alone.
    master_names = {}
    if isinstance(_get(char_master, "candidates"), list):
        groups = [char_master]
    else:
        groups = [v for _, v in _entries(_or(char_master, {}))]
    for group in groups:
        for candidate in _list(_chain(group, "candidates")):
            name = _chain(candidate, "talentData", "name")
            master_id = _get(candidate, "masterId")
            if _truthy(master_id) and _truthy(name) and master_id not in master_names:
                master_names[master_id] = name

    return {
        "modeData": _get(table, "modeData"),
        "operatorBasicData": _or(_get(table, "operatorBasicData"), {}),
        "operatorDetailData": operator_detail_data,
        "nodeUnlockMissionData": node_unlock_mission_data,
        "masterNames": master_names,
    }


# The game's own ids for the profession and position tags, which an operator's tagList leaves out.
_PROFESSION_TAGS = {
    "WARRIOR": 1,
    "SNIPER": 2,
    "TANK": 3,
    "MEDIC": 4,
    "SUPPORT": 5,
    "CASTER": 6,
    "SPECIAL": 7,
    "PIONEER": 8,
}
_POSITION_TAGS = {"MELEE": 9, "RANGED": 10}
_RARITY_LINE = re.compile(r"(★+)(?:\\n|\r?\n)([^\r\n]*)")
_MARKUP = re.compile(r"<@[^>]*>|</>")
_QUOTES = re.compile(r"^['\"]+|['\"]+\Z")
_TIER = re.compile(r"TIER_([0-9])")


def _to_number(text):
    try:
        return int(text)
    except (TypeError, ValueError):
        try:
            return float(text)
        except (TypeError, ValueError):
            return math.nan


def _slim_recruit(gacha, characters):
    def bare(name):
        return _QUOTES.sub("", _trim(name))

    def stars(rarity):
        if isinstance(rarity, (int, float)) and not isinstance(rarity, bool):
            total = rarity + 1
            return int(total) if float(total).is_integer() else total
        match = _TIER.fullmatch(str(rarity))
        return int(match.group(1)) if match else math.nan

    by_name = {}
    for char_id, c in _entries(characters):
        if not char_id.startswith("char_"):
            continue
        by_name.setdefault(f"{stars(_get(c, 'rarity'))} {bare(_get(c, 'name'))}", []).append(char_id)

    gacha_tags = _list(_get(gacha, "gachaTags"))
    tag_ids = {_get(t, "tagName"): _get(t, "tagId") for t in gacha_tags}
    # specialTagRarityTable counts rarity from 0
    rarity_tags = {}
    for tag_id, rarities in _entries(_or(_get(gacha, "specialTagRarityTable"), {})):
        for r in _list(rarities):
            rarity_tags.setdefault(r + 1, []).append(_to_number(tag_id))

    pool = []
    recruit_detail = _or(_get(gacha, "recruitDetail"), "")
    detail = _MARKUP.sub("", recruit_detail if isinstance(recruit_detail, str) else str(recruit_detail))
    for match in _RARITY_LINE.finditer(detail):
        rarity = len(match.group(1))
        for name in (_trim(x) for x in match.group(2).split("/")):
            if not name:
                continue
            found = by_name.get(f"{rarity} {bare(name)}", [])
            if len(found) != 1:
                logger.warning("slim_recruit: %d operators of %d* named %s: %s", len(found), rarity, name, found)
                continue
            char_id = found[0]
            c = characters[char_id]
            tags = set(rarity_tags.get(rarity, []))
            profession, position = _get(c, "profession"), _get(c, "position")
            if isinstance(profession, str) and profession in _PROFESSION_TAGS:
                tags.add(_PROFESSION_TAGS[profession])
            if isinstance(position, str) and position in _POSITION_TAGS:
                tags.add(_POSITION_TAGS[position])
            for tag_name in _list(_get(c, "tagList")):
                tag_id = tag_ids.get(tag_name, _UNDEF)
                if tag_id is _UNDEF:
                    logger.warning("slim_recruit: %s carries %s, which is no recruitment tag", char_id, tag_name)
                else:
                    tags.add(tag_id)
            pool.append({"charId": char_id, "tags": sorted(tags)})

    carried = {t for entry in pool for t in entry["tags"]}
    tags = sorted(
        ({"tagId": _get(t, "tagId"), "tagName": _get(t, "tagName")} for t in gacha_tags if _get(t, "tagId") in carried),
        key=lambda t: t["tagId"],
    )
    return {"tags": tags, "pool": pool}


def _sorted_keys(value):
    if isinstance(value, dict):
        return {k: _sorted_keys(value[k]) for k in sorted(value, key=lambda k: k.encode("utf-16-be", "surrogatepass"))}
    if isinstance(value, list):
        return [_sorted_keys(x) for x in value]
    return value


def _table(table: str):
    source = _source_path(table).as_posix()
    if source not in const_json_loader:
        raise CppDataUnavailable("missing_source")
    loaded = const_json_loader[source]
    if not loaded.loaded:
        loaded.load_json_obj()
    return loaded.json_obj


def _scale_rows(rows, cost: GrowthCost) -> None:
    for row in rows or ():
        row["count"] = cost.scale(row["count"])


def _scale_growth(data: dict, cost: GrowthCost) -> None:
    characters = [*data["exCharacters"].values(), *data["exPatchCharacters"]["patchChars"].values()]
    for character in characters:
        for phase in character["phases"]:
            _scale_rows(phase["evolveCost"], cost)
        for level in character["allSkillLvlup"]:
            _scale_rows(level["lvlUpCost"], cost)
        for skill in character["skills"]:
            for condition in skill.get("levelUpCostCond", ()):
                _scale_rows(condition["levelUpCost"], cost)
    for equip in data["exUniEquips"]["equipDict"].values():
        for rows in (equip["itemCost"] or {}).values():
            _scale_rows(rows, cost)
    # Scaled one level at a time, as char_build.upgrade charges them, so the planner's sums are exact.
    for rows in data["exGameConst"].values():
        for row in rows:
            row[:] = [cost.scale(value) for value in row]


def _project(cost: GrowthCost) -> dict:
    raw = {key: _table(table) for key, table in TABLES.items()}
    char_master, gacha = raw.pop("charMaster"), raw.pop("gacha")
    raw["exSkin"] = _slim_skins(raw["exSkin"])
    raw["exShop"] = _slim_shop(raw["exShop"])
    raw["exSpecialOperators"] = _slim_special_operators(raw["exSpecialOperators"], char_master)
    raw["exRecruit"] = _slim_recruit(gacha, raw["exCharacters"])
    if cost.key != "1":
        raw["exGameConst"] = _table(GAME_CONST_TABLE)
    data = _unwrap(_ARKNIGHTS_KENGXXIAO, raw)
    if cost.key != "1":
        _scale_growth(data, cost)
    return _sorted_keys(data)


_version_lock = threading.Lock()
_project_lock = threading.Lock()
_version_cache: dict[tuple[str, str], dict] = {}
_container_cache: dict[str, dict | Exception] = {}


def _require_cn() -> None:
    if region.GAME_REGION != region.GameRegion.GAME_REGION_CN:
        raise CppDataUnavailable("unsupported_region")


def _version(cost: GrowthCost) -> dict:
    key = (CONTAINER_NAME, cost.key)
    with _version_lock:
        if key not in _version_cache:
            revision = PROJECTOR_REVISION if cost.key == "1" else f"{PROJECTOR_REVISION}:growth={cost.key}"
            _version_cache[key] = container_version(CONTAINER_NAME, SCHEMA, revision, _sources())
        return _version_cache[key]


def header(cost: GrowthCost | None = None) -> dict:
    _require_cn()
    return {
        "@type": CONTAINER_TYPE,
        "@version": CONTAINER_VERSION,
        "name": CONTAINER_NAME,
        "version": copy.deepcopy(_version(active_growth_cost() if cost is None else cost)),
    }


def container() -> dict:
    """Return an envelope around the shared cached data, which the caller must not mutate."""
    cost = active_growth_cost()
    head = header(cost)
    version_id = head["version"]["id"]
    with _project_lock:
        data = _container_cache.get(version_id)
        if isinstance(data, Exception):
            raise data.with_traceback(None)
        if data is None:
            try:
                data = _project(cost)
            except Exception as exc:
                _container_cache.clear()
                _container_cache[version_id] = exc
                raise
            _container_cache.clear()
            _container_cache[version_id] = data
    return {**head, "data": data}
