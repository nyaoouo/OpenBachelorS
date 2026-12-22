from ..const.filepath import CHARACTER_TABLE, CHAR_PATCH_TABLE, SKIN_TABLE
from .const_json_loader import ConstJsonLike, const_json_loader
from .opening_equipment import initialize_opening_equipment
from .opening_growth import meets_phase_level
from .opening_guide import STAGE_STATES
from .stock_base import log_off


def _is_mapping(node):
    return isinstance(node, dict) or (isinstance(node, ConstJsonLike) and getattr(node, "is_dict", True))


def form_map(char):
    """The operator's tmpl as a mapping, or None when it has none."""
    if "tmpl" not in char:
        return None
    templates = char["tmpl"]
    return templates if _is_mapping(templates) else None


def has_unlocked_form(char, template_id):
    """Whether template_id is a form the operator already holds in tmpl."""
    templates = form_map(char)
    return templates is not None and isinstance(template_id, str) and template_id in templates


def current_profession(char):
    """The profession of the form the operator is in."""
    char_id = char["charId"]
    form_table = const_json_loader[CHAR_PATCH_TABLE]
    form = char["currentTmpl"] if "currentTmpl" in char else None
    if (
        char_id in form_table["infos"] and has_unlocked_form(char, form)
        and form in form_table["infos"][char_id]["tmplIds"].copy() and form in form_table["patchChars"]
    ):
        return form_table["patchChars"][form]["profession"]
    return const_json_loader[CHARACTER_TABLE][char_id]["profession"]


def form_skin_id(char_id, form_id):
    patch_map = const_json_loader[SKIN_TABLE]["buildinPatchMap"]
    if char_id in patch_map and form_id in patch_map[char_id]:
        return patch_map[char_id][form_id]
    return None


def build_form_template(char, form_id):
    """The tmpl node of a form at the operator's current phase and level."""
    skills = []
    for _, skill in const_json_loader[CHAR_PATCH_TABLE]["patchChars"][form_id]["skills"]:
        skills.append(
            {
                "skillId": skill["skillId"],
                "unlock": int(meets_phase_level(char, skill["unlockCond"])),
                "state": 0,
                "specializeLevel": 0,
                "completeUpgradeTime": -1,
            }
        )
    return {
        "skinId": form_skin_id(char["charId"], form_id),
        "defaultSkillIndex": next((index for index, skill in enumerate(skills) if skill["unlock"]), 0),
        "skills": skills,
        "currentEquip": None,
        "equip": {},
    }


def _form_unlocked(player_data, form_id):
    table = const_json_loader[CHAR_PATCH_TABLE]
    if form_id not in table["unlockConds"] or not len(table["unlockConds"][form_id]["conds"]):
        log_off(f"char_forms:{form_id}", "no unlock condition in char_patch_table")
        return False
    if form_id not in table["patchChars"]:
        log_off(f"char_forms:{form_id}", "no definition in char_patch_table.patchChars")
        return False
    conds = [cond for _, cond in table["unlockConds"][form_id]["conds"]]
    needed = [STAGE_STATES.get(cond["completeState"]) for cond in conds]
    if None in needed:
        log_off(f"char_forms:{form_id}", "unsupported completeState in char_patch_table.unlockConds")
        return False
    stages = player_data["dungeon"]["stages"]
    return all(
        cond["stageId"] in stages and stages[cond["stageId"]]["state"] >= state
        for cond, state in zip(conds, needed)
    )


def repair_unlocked_patch_forms(player_data, timestamp) -> bool:
    """Add the forms of every patched operator whose unlock stage is passed; True when anything was added."""
    infos = const_json_loader[CHAR_PATCH_TABLE]["infos"]
    changed = False
    for _, char in player_data["troop"]["chars"]:
        if char["charId"] not in infos:
            continue
        templates = form_map(char)
        if templates is None:
            continue
        added = False
        for _, form_id in infos[char["charId"]]["tmplIds"]:
            if form_id in templates or not _form_unlocked(player_data, form_id):
                continue
            templates[form_id] = build_form_template(char, form_id)
            added = True
        if added:
            initialize_opening_equipment(char, missions=player_data["equipment"]["missions"])
            changed = True
    return changed
