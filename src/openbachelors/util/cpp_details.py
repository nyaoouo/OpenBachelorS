# SPDX-License-Identifier: AGPL-3.0-only
# Derived from SaionjiReisaki/cpp-data-worker @ c705d5606c3f6331a6f57976f17fe3492611c5c2,
# src/works/arknights-kengxxiao-details.ts; ported from TypeScript to Python.
import copy
import logging
import threading

from . import cpp_base_skill
from .cpp_tables import (
    CONTAINER_TYPE,
    CONTAINER_VERSION,
    DATA_VERSION_PATH,
    CppDataUnavailable,  # noqa: F401  (F4: raised by this module's header() and container())
    _array,
    _boolean,
    _enum,
    _Invalid,
    _null,
    _number,
    _object,
    _record,
    _require_cn,
    _sorted_keys,
    _source_path,
    _string,
    _table,
    _union,
    _unwrap,
    container_version,
)


logger = logging.getLogger(__name__)

CONTAINER_NAME = "arknights-kengxxiao-details-zh_CN"
SCHEMA = 3
# Bump on any change to this module's or cpp_base_skill's output: cpp refetches only for a new version id.
PROJECTOR_REVISION = "cpp-data-worker@c705d56:arknights-kengxxiao-details:1"

# Result key -> table name, in the order of the worker's table list.
TABLES = {
    "exSkills": "skill_table",
    "exBattleEquips": "battle_equip_table",
    "exConst": "gamedata_const",
    "exBuilding": "building_data",
    "exCharacters": "character_table",
    "exPatchCharacters": "char_patch_table",
    "exItems": "item_table",
    "exUniEquips": "uniequip_table",
}


def _sources() -> list:
    return [_source_path(table) for table in TABLES.values()] + [DATA_VERSION_PATH]


# ---------------------------------------------------------------------------------------------------------------
# Source schema


def _null_to(fallback):
    def parse(value):
        if value is None:
            return fallback()
        raise _Invalid("Expected null")

    return parse


def _tuple(*items):
    def parse(value):
        if not isinstance(value, list) or len(value) != len(items):
            raise _Invalid("Expected tuple")
        return [item(entry) for item, entry in zip(items, value)]

    return parse


_source_blackboard = _union(
    _array(
        _object(
            {"key": _string, "value": _number, "valueStr": _union(_string, _null)},
            optional=("valueStr",),
        )
    ),
    _null_to(list),
)

_text = _union(_string, _null)

# Some fields are written as their enum number in one source and as the name in another; keep either as a string.
_enum_like = _union(_string, lambda value: str(_number(value)))


def _list(item):
    """A list the tables write as null when there is nothing in it, besides ArknightsAssets' {}."""
    return _union(_array(item), _null_to(list))


# ArknightsAssets writes a phase as its enum number.
_source_phase = _union(
    lambda value: int(_enum("PHASE_0", "PHASE_1", "PHASE_2")(value)[len("PHASE_") :]),
    _number,
)

_source_potential_character = _object(
    {
        "potentialRanks": _list(_object({"description": _text})),
        "talents": _list(
            _object(
                {
                    "candidates": _list(
                        _object(
                            {
                                "unlockCondition": _object({"phase": _source_phase, "level": _number}),
                                "requiredPotentialRank": _number,
                                "name": _text,
                                "description": _text,
                                "isHideTalent": _boolean,
                            },
                            optional=("isHideTalent",),
                        )
                    )
                }
            )
        ),
    }
)

_source_building = _object(
    {
        "buffs": _record(_object({"buffName": _string, "description": _string})),
        "chars": _record(
            _object({"buffChar": _array(_object({"buffData": _array(_object({"buffId": _string}))}))})
        ),
    }
)


def _candidates(fields):
    return _object(
        {
            "candidates": _union(
                _array(_object({**fields, "blackboard": _source_blackboard, "requiredPotentialRank": _number})),
                _null,
            )
        }
    )


_SOURCE = _object(
    {
        "exBuilding": _source_building,
        "exSkills": _record(
            _object(
                {
                    "levels": _array(
                        _object(
                            {
                                "description": _text,
                                "skillType": _enum_like,
                                "durationType": _enum_like,
                                "spData": _object({"spType": _enum_like, "spCost": _number, "initSp": _number}),
                                "duration": _number,
                                "blackboard": _source_blackboard,
                            }
                        )
                    )
                }
            )
        ),
        "exBattleEquips": _record(
            _object(
                {
                    "phases": _array(
                        _object(
                            {
                                "attributeBlackboard": _source_blackboard,
                                "parts": _array(
                                    _object(
                                        {
                                            "target": _enum_like,
                                            "isToken": _boolean,
                                            "overrideTraitDataBundle": _candidates(
                                                {"additionalDescription": _text, "overrideDescripton": _text}
                                            ),
                                            "addOrOverrideTalentDataBundle": _candidates(
                                                {"name": _text, "upgradeDescription": _text, "description": _text}
                                            ),
                                        }
                                    )
                                ),
                            }
                        )
                    )
                }
            )
        ),
        "exConst": _object(
            {"termDescriptionDict": _record(_object({"termName": _string, "description": _string}))}
        ),
    }
)

# ---------------------------------------------------------------------------------------------------------------
# Output schema

_blackboard = _array(_tuple(_string, _number))

_DETAILS = _object(
    {
        "skills": _record(
            _object(
                {
                    "skillType": _string,
                    "spType": _string,
                    "durationType": _string,
                    "texts": _array(_string),
                    "levels": _array(
                        _object(
                            {
                                "text": _number,
                                "duration": _number,
                                "spCost": _number,
                                "initSp": _number,
                                "bb": _blackboard,
                            }
                        )
                    ),
                }
            )
        ),
        "equips": _record(
            _object(
                {
                    "phases": _array(
                        _object(
                            {
                                "attr": _blackboard,
                                "parts": _array(
                                    _object(
                                        {
                                            "target": _string,
                                            "isToken": _boolean,
                                            "trait": _array(
                                                _object(
                                                    {
                                                        "add": _text,
                                                        "over": _text,
                                                        "bb": _blackboard,
                                                        "potential": _number,
                                                    }
                                                )
                                            ),
                                            "talent": _array(
                                                _object(
                                                    {
                                                        "name": _text,
                                                        "upgrade": _text,
                                                        "desc": _text,
                                                        "bb": _blackboard,
                                                        "potential": _number,
                                                    }
                                                )
                                            ),
                                        }
                                    )
                                ),
                            }
                        )
                    )
                }
            )
        ),
        "terms": _record(_object({"name": _string, "desc": _string})),
        "buildingBuffs": _record(
            _object({"text": _string, "effects": _array(cpp_base_skill.EFFECT)}, optional=("effects",))
        ),
        # Keyed by charId, Amiya's other forms (char_patch_table's patchChars) by their own ids.
        "potentials": _record(
            _object(
                {
                    "ranks": _array(_string),
                    "talents": _array(
                        _object(
                            {
                                "candidates": _array(
                                    _object({"potential": _number, "name": _text, "desc": _text})
                                )
                            }
                        )
                    ),
                }
            )
        ),
    }
)

# ---------------------------------------------------------------------------------------------------------------
# Projection


def _blackboard_of(bb: list) -> list:
    """An entry that only has valueStr names a range or a projectile; no description prints it."""
    return [[x["key"], x["value"]] for x in bb if x.get("valueStr") is None]


def _transform(raw: dict) -> dict:
    skills = {}
    for skill_id, skill in raw["exSkills"].items():
        if not skill["levels"]:
            continue
        texts: list = []
        first = skill["levels"][0]
        levels = []
        for level in skill["levels"]:
            text = level["description"] if level["description"] is not None else ""
            if text not in texts:
                texts.append(text)
            levels.append(
                {
                    "text": texts.index(text),
                    "duration": level["duration"],
                    "spCost": level["spData"]["spCost"],
                    "initSp": level["spData"]["initSp"],
                    "bb": _blackboard_of(level["blackboard"]),
                }
            )
        skills[skill_id] = {
            "skillType": first["skillType"],
            "spType": first["spData"]["spType"],
            "durationType": first["durationType"],
            "texts": texts,
            "levels": levels,
        }

    equips = {}
    for equip_id, equip in raw["exBattleEquips"].items():
        if not equip["phases"]:
            continue
        equips[equip_id] = {
            "phases": [
                {
                    "attr": _blackboard_of(phase["attributeBlackboard"]),
                    "parts": [
                        {
                            "target": part["target"],
                            "isToken": part["isToken"],
                            "trait": [
                                {
                                    "add": c["additionalDescription"],
                                    "over": c["overrideDescripton"],
                                    "bb": _blackboard_of(c["blackboard"]),
                                    "potential": c["requiredPotentialRank"],
                                }
                                for c in part["overrideTraitDataBundle"]["candidates"] or []
                            ],
                            "talent": [
                                {
                                    "name": c["name"],
                                    "upgrade": c["upgradeDescription"],
                                    "desc": c["description"],
                                    "bb": _blackboard_of(c["blackboard"]),
                                    "potential": c["requiredPotentialRank"],
                                }
                                for c in part["addOrOverrideTalentDataBundle"]["candidates"] or []
                            ],
                        }
                        for part in phase["parts"]
                    ],
                }
                for phase in equip["phases"]
            ]
        }

    terms = {
        term_id: {"name": term["termName"], "desc": term["description"]}
        for term_id, term in raw["exConst"]["termDescriptionDict"].items()
    }
    return {"skills": skills, "equips": equips, "terms": terms}


def _building_buffs(building: dict, tables: dict) -> dict:
    """The texts are the game's; the effects are parsed from the zh_CN text of the same skill."""
    nouns = cpp_base_skill.noun_tables(
        building_data=tables["exBuilding"],
        character_table=tables["exCharacters"],
        gamedata_const=tables["exConst"],
        item_table=tables["exItems"],
        uniequip_table=tables["exUniEquips"],
    )
    names = cpp_base_skill.region_names(
        gamedata_const=tables["exConst"],
        character_table=tables["exCharacters"],
        item_table=tables["exItems"],
        uniequip_table=tables["exUniEquips"],
    )

    out: dict = {}
    summarised = 0
    failures: list = []
    zh_buffs = tables["exBuilding"]["buffs"]
    for char in building["chars"].values():
        for slot in char["buffChar"]:
            for buff_data in slot["buffData"]:
                buff_id = buff_data["buffId"]
                buff = building["buffs"].get(buff_id)
                if not buff or buff_id in out:
                    continue
                out[buff_id] = {"text": buff["description"]}
                zh_buff = zh_buffs.get(buff_id)
                zh_text = zh_buff.get("description") if isinstance(zh_buff, dict) else None
                if zh_text is None:
                    continue
                parsed = cpp_base_skill.parse_buff(zh_text, zh_buff["roomType"], nouns)
                if "failed" in parsed:
                    failures.append(f"  {buff_id} {buff['buffName']}: {parsed['failed']}")
                    continue
                effects = cpp_base_skill.localize_effects(parsed["effects"], names)
                if effects is None:
                    continue
                out[buff_id]["effects"] = effects
                summarised += 1

    logger.info("base skills summarised: %d / %d", summarised, len(out))
    logger.debug("base skills not summarised:\n%s", "\n".join(failures))
    return out


def _compare_unlock(a: dict, b: dict) -> int:
    return (a["phase"] - b["phase"]) or (a["level"] - b["level"])


def _read_potentials(character_table, patch_table) -> dict:
    """character_table and char_patch_table as fetched; returns Details['potentials']."""
    tables = _unwrap(
        _object({"characterTable": _record(lambda v: v), "patchTable": _object({"patchChars": _record(lambda v: v)})}),
        {"characterTable": character_table, "patchTable": patch_table},
    )
    # Tokens and traps share the table, and never have potentials of their own.
    source = {k: v for k, v in tables["characterTable"].items() if k.startswith("char_")}
    source.update(tables["patchTable"]["patchChars"])
    source = _unwrap(_record(_source_potential_character), source)

    out = {}
    for char_id, char in source.items():
        talents = []
        for talent in char["talents"]:
            candidates = talent["candidates"]
            if any(c.get("isHideTalent") for c in candidates):
                continue
            # Each elite phase and level the talent improves at repeats every potential's text: keep the highest.
            top = candidates[0]["unlockCondition"] if candidates else None
            for c in candidates:
                if _compare_unlock(c["unlockCondition"], top) > 0:
                    top = c["unlockCondition"]
            kept: list = []
            for c in candidates:
                if _compare_unlock(c["unlockCondition"], top) != 0:
                    continue
                if any(k["requiredPotentialRank"] == c["requiredPotentialRank"] for k in kept):
                    continue
                kept.append(c)
            if len(kept) < 2:
                continue
            kept.sort(key=lambda c: c["requiredPotentialRank"])
            talents.append(
                {
                    "candidates": [
                        {"potential": c["requiredPotentialRank"], "name": c["name"], "desc": c["description"]}
                        for c in kept
                    ]
                }
            )
        out[char_id] = {
            "ranks": [r["description"] if r["description"] is not None else "" for r in char["potentialRanks"]],
            "talents": talents,
        }
    return out


def _project() -> dict:
    local = {key: _table(table) for key, table in TABLES.items()}
    raw = _unwrap(_SOURCE, local)
    potentials = _read_potentials(local["exCharacters"], local["exPatchCharacters"])
    changing = sum(len(p["talents"]) for p in potentials.values())
    logger.info("potentials: %d operators, %d talents that change with potential", len(potentials), changing)
    data = _unwrap(
        _DETAILS,
        {**_transform(raw), "buildingBuffs": _building_buffs(raw["exBuilding"], local), "potentials": potentials},
    )
    return _sorted_keys(data)


_version_lock = threading.Lock()
_project_lock = threading.Lock()
_version_cache: dict[str, dict] = {}
_container_cache: dict[str, dict | Exception] = {}


def _version() -> dict:
    with _version_lock:
        if CONTAINER_NAME not in _version_cache:
            _version_cache[CONTAINER_NAME] = container_version(CONTAINER_NAME, SCHEMA, PROJECTOR_REVISION, _sources())
        return _version_cache[CONTAINER_NAME]


def header() -> dict:
    _require_cn()
    return {
        "@type": CONTAINER_TYPE,
        "@version": CONTAINER_VERSION,
        "name": CONTAINER_NAME,
        "version": copy.deepcopy(_version()),
    }


def container() -> dict:
    """Return an envelope around the shared cached data, which the caller must not mutate."""
    head = header()
    version_id = head["version"]["id"]
    with _project_lock:
        data = _container_cache.get(version_id)
        if isinstance(data, Exception):
            raise data.with_traceback(None)
        if data is None:
            try:
                data = _project()
            except Exception as exc:
                _container_cache.clear()
                _container_cache[version_id] = exc
                raise
            _container_cache.clear()
            _container_cache[version_id] = data
    return {**head, "data": data}
