import logging
from dataclasses import dataclass, field

import orjson

from ..const.filepath import (
    CHARACTER_TABLE, CHAR_PATCH_TABLE, ENEMY_HANDBOOK_TABLE, ITEM_TABLE, RES_EXCEL_DIRPATH, UNIEQUIP_TABLE,
)
from .players import profile_view
from .battle_reports import _dict, _load_table, _stored_response_body
from ..util.helper import str_tag_cn_dict
from ..char_build.equipment import battle_stats
from ..util.profile_store import get_opening_profile_lock, load_opening_profile
from ..resource.inputs import run_file_operation


logger = logging.getLogger(__name__)
SKILL_TABLE = RES_EXCEL_DIRPATH + "skill_table.json"
TOWER_TRAINING_SQUADS = "data/tower_training_squads.json"
SAVE_ROSTER_ROUTES = frozenset(("/quest/battleFinish", "/campaignV2/battleFinish"))
REWARD_FIELDS = (
    "rewards", "additionalRewards", "firstRewards", "unusualRewards", "furnitureRewards",
    "overrideRewards", "itemReturn", "diamondMaterialRewards", "reward",
)


def _id(value):
    return value if isinstance(value, str) and value else None


def _add_id(ids, value):
    if key := _id(value):
        ids.add(key)


def _rows(value):
    return (row for row in value if isinstance(row, dict)) if isinstance(value, list) else ()


def _object(value):
    if isinstance(value, str):
        try:
            value = orjson.loads(value)
        except orjson.JSONDecodeError:
            return {}
    return value if isinstance(value, dict) else {}


def _stats(summary):
    battle = _object(summary.get("battleData"))
    stats = _object(battle.get("stats"))
    return {} if stats.get("omitted") is True else battle_stats({"battleData": {"stats": stats}})


@dataclass
class ArchivedSlot:
    chars: set = field(default_factory=set)
    forms: set = field(default_factory=set)
    modules: set = field(default_factory=set)
    skill_indexes: set = field(default_factory=set)
    from_save_roster: bool = False


@dataclass
class ReportReferences:
    operators: set = field(default_factory=set)
    skills: set = field(default_factory=set)
    selected_skills: set = field(default_factory=set)
    modules: set = field(default_factory=set)
    enemies: set = field(default_factory=set)
    items: set = field(default_factory=set)
    slots: dict = field(default_factory=dict)

    def select_skill(self, char_id, form_id, index):
        if (char_id or form_id) and type(index) is int and index >= 0:
            self.selected_skills.add((char_id, form_id, index))

    def add_member(self, row, char_id=None, *, instance=None, from_save_roster=False):
        char_id = _id(row.get("charId")) or char_id
        form_id = _id(row.get("currentTmpl")) or _id(row.get("tmplId"))
        _add_id(self.operators, char_id)
        _add_id(self.operators, form_id)
        _add_id(self.skills, row.get("skillId"))
        selected = _dict(_dict(row, "tmpl"), form_id)
        equip_ids = {_id(value) for value in
                     (row.get("uniequipId"), row.get("currentEquip"), selected.get("currentEquip"))}
        equip_ids.discard(None)
        self.modules.update(equip_ids)
        skill_index = selected.get("skillIndex", row.get("skillIndex"))
        self.select_skill(char_id, form_id, skill_index)

        instance = row.get("charInstId", instance)
        if row.get("isAssistChar") in (True, 1) or type(instance) not in (int, str):
            return
        slot = self.slots.setdefault(str(instance), ArchivedSlot())
        _add_id(slot.chars, char_id)
        _add_id(slot.forms, form_id)
        slot.modules.update(equip_ids)
        if type(skill_index) is int and skill_index >= 0:
            slot.skill_indexes.add(skill_index)
        slot.from_save_roster |= from_save_roster


def _references(report, deployments, stats, journal):
    refs = ReportReferences()
    start = _dict(_dict(report, "start"), "request")
    assist = _dict(start, "assistFriend")
    assist_index = assist.get("assistSlotIndex", 0)
    assist_slots = assist.get("assistCharList")
    assist_member = {}
    if isinstance(assist_slots, list) and type(assist_index) is int and 0 <= assist_index < len(assist_slots):
        assist_member = _object(assist_slots[assist_index]).copy()
        assist_member.pop("charInstId", None)
        refs.add_member(assist_member)
    # Only these routes tie their battle squad to the save roster. Other modes can reindex it.
    from_save_roster = report["route"] in SAVE_ROSTER_ROUTES
    slots = _dict(start, "squad").get("slots")
    for index, slot in enumerate(slots if isinstance(slots, list) else ()):
        if not isinstance(slot, dict):
            continue
        # Training operators all have instance zero. Resolve their modules independently by slot.
        if report["route"] == "/tower/battleFinish" and slot.get("charInstId") == 0:
            slot = {**slot, "charInstId": f"slot:{index}"}
        refs.add_member(slot, from_save_roster=from_save_roster)
    for row in _rows(journal.get("squad")):
        refs.add_member(row)
    for row in _rows(journal.get("logs")):
        _add_id(refs.operators, _dict(row, "signiture").get("charId"))

    # An unmatched instance in an assisted battle can be borrowed.
    from_owned_deployment = from_save_roster and not assist_member
    for member_id, row in deployments.items():
        instance = member_id if member_id.isdecimal() else None
        char_id = None if instance is not None else member_id
        if isinstance(row, dict):
            refs.add_member(row, char_id, instance=instance, from_save_roster=from_owned_deployment)
        elif isinstance(row, list) and len(row) > 3 and isinstance(snapshot := row[3], list):
            member = {"skillIndex": snapshot[2] if len(snapshot) > 2 else None,
                      "uniequipId": snapshot[6] if len(snapshot) > 6 else None}
            refs.add_member(member, char_id, instance=instance, from_save_roster=from_owned_deployment)
    for field_name in ("charStats", "skillTrigStats"):
        for row in _rows(stats.get(field_name)):
            key = _dict(row, "Key")
            _add_id(refs.operators, key.get("charId"))
            _add_id(refs.skills, key.get("skillId"))
    for key in _object(stats.get("extraBattleInfo")):
        event, _, unit_id = key.partition(",")
        if event == "KILL_COUNT":
            _add_id(refs.operators, unit_id)
    unit_ids = stats.get("idList")
    for unit_id in unit_ids if isinstance(unit_ids, list) else ():
        _add_id(refs.operators, unit_id)
    refs.enemies.update(_object(stats.get("enemyList")))
    for row in _rows(stats.get("enemyStats")):
        _add_id(refs.enemies, _dict(row, "Key").get("enemyId"))

    response = _stored_response_body(report.get("response"))
    for key in REWARD_FIELDS:
        rewards = response.get(key)
        if isinstance(rewards, dict):
            _add_id(refs.items, rewards.get("id"))
        for row in _rows(rewards):
            _add_id(refs.items, row.get("id"))
    return refs


async def _slot_fallback(profile, needed):
    if not needed:
        return {}
    try:
        async with get_opening_profile_lock(profile):
            saved = await load_opening_profile(profile)
            if saved is None:
                return {}
            owned = profile_view(saved)["troop"]["chars"]
            return {
                inst_id: {"charId": char_id, "bestEffort": True} for inst_id in needed
                if inst_id in owned and "charId" in owned[inst_id] and (char_id := _id(owned[inst_id]["charId"]))
            }
    except (OSError, ValueError, KeyError, TypeError, AttributeError) as error:
        logger.warning("Could not resolve battle squad instance IDs: %s", type(error).__name__)
        return {}


def _form_belongs_to(info, char_id, form_id):
    forms = _dict(info, char_id).get("tmplIds")
    return char_id == form_id or (isinstance(forms, list) and form_id in forms)


def _tower_training_slots(report):
    """Use the preset order only when the entire recorded training squad still matches."""
    start = _dict(report, "start")
    request = _dict(start, "request")
    stage = _id(report.get("stageId"))
    if start.get("route") != "/tower/battleStart" or not stage or request.get("stageId") != stage:
        return {}
    cards = (_load_table(TOWER_TRAINING_SQUADS) or {}).get(stage)
    slots = _dict(request, "squad").get("slots")
    if not cards or not isinstance(slots, list) or len(slots) != len(cards):
        return {}
    if any(
        slot != {"charInstId": 0, "skillIndex": card["skillIndex"], "currentEquip": card["currentEquip"]}
        for slot, card in zip(slots, cards)
    ):
        return {}
    return {f"slot:{index}": {"charId": card["charId"]} for index, card in enumerate(cards)}


def _slot_identities(refs, report):
    unresolved = {inst_id: slot for inst_id, slot in refs.slots.items() if not slot.chars and not slot.forms}
    equipped = set().union(*(slot.modules for slot in unresolved.values()))
    table = _load_table(UNIEQUIP_TABLE) if equipped else {}
    equipment = _dict(table, "equipDict")
    patch_info = _dict(_load_table(CHAR_PATCH_TABLE), "infos") if equipped else {}
    owners = {}
    for form_id, modules in _dict(table, "charEquip").items():
        if not isinstance(modules, list):
            continue
        for module in modules:
            if isinstance(module, str) and module in equipped:
                owners.setdefault(module, set()).add(form_id)

    archived = _tower_training_slots(report) if report["route"] == "/tower/battleFinish" else {}
    needed = []
    for inst_id, slot in unresolved.items():
        candidates, ambiguous = set(), False
        for module_id in slot.modules:
            module_owners = owners.get(module_id, ())
            if len(module_owners) > 1:
                ambiguous = True
                break
            module = _dict(equipment, module_id)
            char_id = _id(module.get("charId"))
            if char_id and len(module_owners) == 1:
                form_id = next(iter(module_owners))
                if (
                    module.get("tmplId") not in (None, "", form_id)
                    or not _form_belongs_to(patch_info, char_id, form_id)
                ):
                    ambiguous = True
                    break
                candidates.add((char_id, form_id))
        if ambiguous or len(candidates) > 1:
            continue
        if candidates:
            char_id, form_id = candidates.pop()
            archived[inst_id] = {"charId": char_id}
            if form_id != char_id:
                archived[inst_id]["formId"] = form_id
        elif slot.from_save_roster:
            needed.append(inst_id)
    return archived, needed


def _field_labels(ids, rows, name_field, **fields):
    labels = {}
    for key in sorted(ids):
        row = _dict(rows, key)
        if name := _id(row.get(name_field)):
            labels[key] = {"name": name, **{
                output: value for output, source in fields.items() if (value := _id(row.get(source)))
            }}
    return labels


def _labels(refs, archived, fallback):
    for inst_id, slot in refs.slots.items():
        identity = archived.get(inst_id) or fallback.get(inst_id) or {}
        char_id = next(iter(slot.chars)) if len(slot.chars) == 1 else _id(identity.get("charId"))
        form_id = next(iter(slot.forms)) if len(slot.forms) == 1 else _id(identity.get("formId"))
        _add_id(refs.operators, char_id)
        _add_id(refs.operators, form_id)
        for index in slot.skill_indexes:
            refs.select_skill(char_id, form_id, index)

    characters = (_load_table(CHARACTER_TABLE) or {}) if refs.operators else {}
    patches = (_load_table(CHAR_PATCH_TABLE) or {}) if refs.operators else {}
    forms = _dict(patches, "patchChars")
    info = _dict(patches, "infos")
    operators, operator_skills = {}, {}
    for key in sorted(refs.operators):
        definition = _dict(characters, key) or _dict(forms, key)
        name, profession = _id(definition.get("name")), _id(definition.get("profession"))
        rarity = (_id(definition.get("rarity")) or "").removeprefix("TIER_")
        if name and profession and len(rarity) == 1 and rarity in "123456":
            operators[key] = {
                "name": name, "profession": profession, "rarity": int(rarity),
                "professionLabel": str_tag_cn_dict.get(profession, profession).removesuffix("干员"),
            }
            if key in forms:
                operators[key]["formId"] = key
        skill_definitions = definition.get("skills")
        if isinstance(skill_definitions, list) and skill_definitions:
            operator_skills[key] = [
                _id(skill.get("skillId")) or "" if isinstance(skill, dict) else "" for skill in skill_definitions
            ]
    for char_id, form_id, index in refs.selected_skills:
        if form_id and char_id and not _form_belongs_to(info, char_id, form_id):
            continue
        ids = operator_skills.get(form_id or char_id, ())
        if index < len(ids):
            _add_id(refs.skills, ids[index])

    skills = {}
    skill_table = (_load_table(SKILL_TABLE) or {}) if refs.skills else {}
    for key in sorted(refs.skills):
        definition = _dict(skill_table, key)
        levels = definition.get("levels")
        if isinstance(levels, list) and levels and (name := _id(_object(levels[0]).get("name"))):
            skills[key] = {"name": name}
            if icon := _id(definition.get("iconId")):
                skills[key]["iconId"] = icon

    equipment = _dict(_load_table(UNIEQUIP_TABLE), "equipDict") if refs.modules else {}
    modules = _field_labels(refs.modules, equipment, "uniEquipName", typeIcon="typeIcon")
    for key, label in modules.items():
        row = equipment[key]
        label["isInitial"] = row.get("type") == "INITIAL"
        type_name = "-".join(filter(None, (_id(row.get("typeName1")), _id(row.get("typeName2")))))
        if type_name:
            label["typeName"] = type_name

    enemy_table = _dict(_load_table(ENEMY_HANDBOOK_TABLE), "enemyData") if refs.enemies else {}
    item_table = _dict(_load_table(ITEM_TABLE), "items") if refs.items else {}
    return {key: values for key, values in {
        "operators": operators, "operatorSkills": operator_skills, "skills": skills, "modules": modules,
        "enemies": _field_labels(refs.enemies, enemy_table, "name", index="enemyIndex", level="enemyLevel"),
        "items": _field_labels(refs.items, item_table, "name", itemType="itemType"),
        "slotArchivedIdentity": archived, "slotInstFallback": fallback,
    }.items() if values}


async def enrich_report(profile, report):
    request = _dict(report, "request")
    stats = _stats(_object(request.get("data"))) or _stats(request)
    deployments = _object(stats.get("charList"))
    journal = _dict(_object(request.get("battleLog")), "journal")
    refs = _references(report, deployments, stats, journal)
    archived, needed = await run_file_operation(_slot_identities, refs, report)
    archived.update(_dict(_dict(report, "start"), "towerCards"))
    fallback = await _slot_fallback(profile, needed)
    labels = await run_file_operation(_labels, refs, archived, fallback)
    return dict(report, labels=labels) if labels else report
