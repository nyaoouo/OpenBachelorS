from ..const.filepath import CHAR_PATCH_TABLE, CHARACTER_TABLE, RES_EXCEL_DIRPATH, UNIEQUIP_TABLE
from .players import OperatorNotOwned, existing_player_path, load_existing_player, profile_view
from ..util.const_json_loader import const_json_loader
from ..util.helper import str_tag_cn_dict
from ..char_build.equipment import MODULE_PROGRESS, module_mission_target
from ..building.facilities import TRAINING
from ..char_build.upgrade import meets_phase_level, update_operator_skills_and_skin
from ..util.profile_store import backup_opening_profile, get_opening_profile_lock, write_opening_profile
from ..char_build.favor import FAVOR_TABLE, add_opening_trust


SKILL_TABLE = RES_EXCEL_DIRPATH + "skill_table.json"
PHASES = ("精零", "精一", "精二")
UNKNOWN_OPERATOR = "该干员不在当前角色表中，无法编辑。"
MASTERY_SKILL_LEVEL = 7


class OperatorEditError(ValueError):
    pass


def _definition(char_id):
    characters = const_json_loader[CHARACTER_TABLE]
    if char_id in characters:
        return characters[char_id].copy()
    patches = const_json_loader[CHAR_PATCH_TABLE]["patchChars"]
    if char_id in patches:
        return patches[char_id].copy()
    return None


def _frames():
    rows = const_json_loader[FAVOR_TABLE]["favorFrames"]
    return [(row["data"]["favorPoint"], row["data"]["percent"]) for _, row in rows]


def _percent(frames, favor):
    return max((percent for point, percent in frames if point <= favor), default=0)


def _threshold(frames, percent):
    return min(point for point, value in frames if value >= percent)


def _form_modules(form_id, node):
    table = const_json_loader[UNIEQUIP_TABLE]
    if form_id not in table["charEquip"]:
        return []
    slots = node.get("equip") or {}
    modules = []
    for _, equip_id in table["charEquip"][form_id]:
        equip = table["equipDict"][equip_id].copy()
        if equip["type"] != "ADVANCED" or not equip["itemCost"]:
            continue
        slot = slots.get(equip_id)
        row = {
            "id": equip_id,
            "name": equip["uniEquipName"],
            "typeName": equip["typeName1"] + (f"-{equip['typeName2']}" if equip["typeName2"] else ""),
            "level": slot["level"] if slot and slot["locked"] == 0 else 0,
            "maxLevel": max(int(key) for key in equip["itemCost"]),
        }
        modules.append((row, equip))
    return modules


def _skill_name(skill_id, index):
    skills = const_json_loader[SKILL_TABLE]
    if skill_id is not None and skill_id in skills:
        return skills[skill_id]["levels"][0]["name"]
    return f"技能{index + 1}"


def _inspect(inst_id, char, extra):
    definition = _definition(char["charId"])
    if definition is None:
        raise OperatorEditError(UNKNOWN_OPERATOR)
    frames = _frames()
    tmpl = char.get("tmpl")
    nodes = list(tmpl.items()) if tmpl else [(char["charId"], char)]
    current_form = char.get("currentTmpl") if tmpl else char["charId"]
    training = {
        (str(entry.get("trainee")), entry.get("form") or char["charId"], entry.get("skillIndex"))
        for entry in (extra.get(TRAINING) or {}).values()
        if isinstance(entry, dict)
    }
    forms, inner = [], {}
    for form_id, node in nodes:
        form_definition = _definition(form_id)
        if form_definition is None:
            raise OperatorEditError(UNKNOWN_OPERATOR)
        name = form_definition["name"]
        if len(nodes) > 1:
            profession = form_definition["profession"]
            name += f"（{str_tag_cn_dict.get(profession, profession).removesuffix('干员')}）"
        skills = []
        for index, skill in enumerate(node["skills"]):
            defined = form_definition["skills"]
            costs = (defined[index]["levelUpCostCond"] or []) if index < len(defined) else []
            skills.append({
                "index": index,
                "skillId": skill["skillId"],
                "name": _skill_name(skill["skillId"], index),
                "specializeLevel": skill["specializeLevel"],
                "maxSpecializeLevel": len(costs),
                "training": (inst_id, form_id, index) in training,
            })
        modules = _form_modules(form_id, node)
        forms.append({
            "id": form_id, "name": name, "current": form_id == current_form,
            "skills": skills, "modules": [row for row, _ in modules],
        })
        inner[form_id] = {"definition": form_definition, "equips": {row["id"]: equip for row, equip in modules}}
    detail = {
        "instId": inst_id,
        "id": char["charId"],
        "name": definition["name"],
        "rarity": int(definition["rarity"].rpartition("_")[2]),
        "phase": char["evolvePhase"],
        "level": char["level"],
        "potential": char["potentialRank"] + 1,
        "trust": _percent(frames, char["favorPoint"]),
        "skillLevel": char["mainSkillLvl"],
        "limits": {
            "maxPhase": len(definition["phases"]) - 1,
            "maxLevel": [phase["maxLevel"] for phase in definition["phases"]],
            "maxPotential": definition["maxPotentialLevel"] + 1,
            "maxTrust": max(percent for _, percent in frames),
            "maxSkillLevel": 1 + len(definition["allSkillLvlup"]),
        },
        "forms": forms,
    }
    return detail, {"definition": definition, "frames": frames, "forms": inner, "favor": char["favorPoint"]}


def _unmet(state, condition):
    if meets_phase_level(state, condition):
        return None
    return PHASES[int(condition["phase"][-1])], condition["level"]


def _plan(detail, context, draft):
    limits = detail["limits"]
    cur_phase, cur_level = detail["phase"], detail["level"]
    phase, level = draft.get("phase"), draft.get("level")
    new_phase = cur_phase if phase is None else phase
    if phase is not None:
        if not 0 <= phase <= limits["maxPhase"]:
            raise OperatorEditError(f"精英阶段超出范围：该干员最高{PHASES[limits['maxPhase']]}。")
        if phase < cur_phase:
            raise OperatorEditError(f"精英阶段只能提高（当前{PHASES[cur_phase]}）。")
    new_level = (1 if new_phase > cur_phase else cur_level) if level is None else level
    if level is not None:
        maximum = limits["maxLevel"][new_phase]
        if not 1 <= level <= maximum:
            raise OperatorEditError(f"等级超出范围：{PHASES[new_phase]}最高 {maximum} 级。")
        if (new_phase, level) < (cur_phase, cur_level):
            raise OperatorEditError(f"等级只能提高（当前{PHASES[cur_phase]} {cur_level} 级）。")
    state = {"evolvePhase": new_phase, "level": new_level}

    potential = draft.get("potential")
    if potential is not None:
        if not 1 <= potential <= limits["maxPotential"]:
            raise OperatorEditError(f"潜能超出范围：该干员最高潜能 {limits['maxPotential']}。")
        if potential < detail["potential"]:
            raise OperatorEditError(f"潜能只能提高（当前潜能 {detail['potential']}）。")

    trust = draft.get("trust")
    if trust is not None:
        if not 0 <= trust <= limits["maxTrust"]:
            raise OperatorEditError(f"信赖超出范围：0% 到 {limits['maxTrust']}%。")
        if trust < detail["trust"]:
            raise OperatorEditError(f"信赖只能提高（当前 {detail['trust']}%）。")
    trust_raised = trust is not None and trust > detail["trust"]
    new_favor = _threshold(context["frames"], trust) if trust_raised else context["favor"]

    skill_level = draft.get("skillLevel")
    new_skill_level = detail["skillLevel"] if skill_level is None else skill_level
    if skill_level is not None:
        if not 1 <= skill_level <= limits["maxSkillLevel"]:
            raise OperatorEditError(f"技能等级超出范围：该干员最高 {limits['maxSkillLevel']} 级。")
        if skill_level < detail["skillLevel"]:
            raise OperatorEditError(f"技能等级只能提高（当前 {detail['skillLevel']} 级）。")
        for k in range(detail["skillLevel"] + 1, skill_level + 1):
            unmet = _unmet(state, context["definition"]["allSkillLvlup"][k - 2]["unlockCond"])
            if unmet:
                raise OperatorEditError(f"技能等级 {k} 需要{unmet[0]} {unmet[1]} 级。")

    form_rows = {form["id"]: form for form in detail["forms"]}
    form_order = {form["id"]: position for position, form in enumerate(detail["forms"])}
    masteries, seen = [], set()
    for entry in draft.get("skills") or []:
        form_id, index, target = entry["form"], entry["index"], entry["specializeLevel"]
        if form_id not in form_rows:
            raise OperatorEditError(f"找不到形态 {form_id}。")
        rows = form_rows[form_id]["skills"]
        if not 0 <= index < len(rows):
            raise OperatorEditError(f"该形态没有第 {index + 1} 个技能。")
        if (form_id, index) in seen:
            raise OperatorEditError("同一技能只能出现一次。")
        seen.add((form_id, index))
        row = rows[index]
        name, maximum, cur = row["name"], row["maxSpecializeLevel"], row["specializeLevel"]
        if maximum == 0 and target > 0:
            raise OperatorEditError(f"{name} 不能专精。")
        if not 0 <= target <= maximum:
            raise OperatorEditError(f"{name} 专精超出范围：最高专精 {maximum}。")
        if target < cur:
            raise OperatorEditError(f"专精只能提高（{name} 当前专精 {cur}）。")
        if target == cur:
            continue
        if row["training"]:
            raise OperatorEditError(f"{name} 正在训练室专精，请先完成训练。")
        if new_skill_level < MASTERY_SKILL_LEVEL:
            raise OperatorEditError("专精需要技能等级 7。")
        defined = context["forms"][form_id]["definition"]["skills"][index]
        unmet = _unmet(state, defined["unlockCond"])
        if unmet:
            raise OperatorEditError(f"{name} 尚未解锁，需要{unmet[0]} {unmet[1]} 级。")
        for k in range(cur + 1, target + 1):
            unmet = _unmet(state, defined["levelUpCostCond"][k - 1]["unlockCond"])
            if unmet:
                raise OperatorEditError(f"{name} 专精 {k} 需要{unmet[0]} {unmet[1]} 级。")
        masteries.append((form_id, index, target))

    modules, seen = [], set()
    for entry in draft.get("modules") or []:
        form_id, module_id, target = entry["form"], entry["id"], entry["level"]
        if form_id not in form_rows:
            raise OperatorEditError(f"找不到形态 {form_id}。")
        rows = form_rows[form_id]["modules"]
        position = next((i for i, row in enumerate(rows) if row["id"] == module_id), None)
        if position is None:
            raise OperatorEditError(f"该形态没有可编辑的模组 {module_id}。")
        if (form_id, module_id) in seen:
            raise OperatorEditError("同一模组只能出现一次。")
        seen.add((form_id, module_id))
        row = rows[position]
        name, cur = row["name"], row["level"]
        if not 0 <= target <= row["maxLevel"]:
            raise OperatorEditError(f"{name} 等级超出范围：最高 {row['maxLevel']} 级。")
        if target < cur:
            raise OperatorEditError(f"模组只能提高（{name} 当前 {cur} 级）。")
        if target == cur:
            continue
        equip = context["forms"][form_id]["equips"][module_id]
        required = (int(equip["unlockEvolvePhase"][-1]), equip["unlockLevel"])
        if (new_phase, new_level) < required:
            raise OperatorEditError(f"{name} 需要{PHASES[required[0]]} {required[1]} 级。")
        favors = equip["unlockFavors"] or {}
        for k in range(max(cur + 1, 2), target + 1):
            if str(k) in favors and new_favor < favors[str(k)]:
                raise OperatorEditError(f"{name} {k} 级需要信赖 {_percent(context['frames'], favors[str(k)])}%。")
        modules.append((form_order[form_id], position, form_id, module_id, target, cur, equip))
    modules.sort(key=lambda item: item[:2])

    plan = {
        "phase": new_phase, "level": new_level, "old_phase": cur_phase,
        "phase_changed": new_phase != cur_phase, "level_changed": new_level != cur_level,
        "skill_level": new_skill_level if new_skill_level > detail["skillLevel"] else None,
        "masteries": masteries,
        "potential": potential if potential is not None and potential > detail["potential"] else None,
        "favor": new_favor if trust_raised else None,
        "modules": [item[2:] for item in modules],
    }
    plan["changed"] = any((
        plan["phase_changed"], plan["level_changed"], plan["skill_level"], plan["masteries"],
        plan["potential"], plan["favor"] is not None, plan["modules"],
    ))
    return plan


def _apply(view, extra, inst_id, plan):
    char = view["troop"]["chars"][inst_id]
    missions = view["equipment"]["missions"]
    if plan["phase_changed"] or plan["level_changed"]:
        char["evolvePhase"] = plan["phase"]
        char["level"] = plan["level"]
        char["exp"] = 0
        update_operator_skills_and_skin(
            char, old_phase=plan["old_phase"] if plan["phase_changed"] else None, module_missions=missions,
        )
    if plan["skill_level"] is not None:
        char["mainSkillLvl"] = plan["skill_level"]
    for form_id, index, target in plan["masteries"]:
        node = char["tmpl"][form_id] if "tmpl" in char and len(char["tmpl"]) else char
        skills = node["skills"].copy()
        skills[index]["specializeLevel"] = target
        node["skills"] = skills
    if plan["potential"] is not None:
        char["potentialRank"] = plan["potential"] - 1
    if plan["favor"] is not None:
        add_opening_trust(view["troop"], inst_id, plan["favor"] - char["favorPoint"])
    rules = const_json_loader[UNIEQUIP_TABLE]["missionList"]
    for form_id, module_id, target, cur, equip in plan["modules"]:
        node = char["tmpl"][form_id] if "tmpl" in char and len(char["tmpl"]) else char
        if "equip" not in node or node["equip"] is None:
            node["equip"] = {}
        node["equip"][module_id] = {"hide": 0, "locked": 0, "level": target}
        if cur == 0:
            node["currentEquip"] = module_id
            for mission_id in equip["missionList"]:
                goal = module_mission_target(rules[mission_id].copy())
                missions[mission_id] = {"value": goal, "target": goal}
                extra.setdefault(MODULE_PROGRESS, {})[mission_id] = goal


def raise_to_limits(view, extra, inst_id, *, trained=True):
    """Raise an owned operator to the limits of the tables; `trained=False` leaves elite, level, skills and modules."""
    detail, context = _inspect(inst_id, view["troop"]["chars"][inst_id].copy(), extra)
    limits = detail["limits"]
    draft = {}
    if detail["potential"] < limits["maxPotential"]:
        draft["potential"] = limits["maxPotential"]
    if detail["trust"] < limits["maxTrust"]:
        draft["trust"] = limits["maxTrust"]
    if trained:
        phase = limits["maxPhase"]
        if (detail["phase"], detail["level"]) < (phase, limits["maxLevel"][phase]):
            draft.update(phase=phase, level=limits["maxLevel"][phase])
        if detail["skillLevel"] < limits["maxSkillLevel"]:
            draft["skillLevel"] = limits["maxSkillLevel"]
        draft["skills"] = [
            {"form": form["id"], "index": skill["index"], "specializeLevel": skill["maxSpecializeLevel"]}
            for form in detail["forms"] for skill in form["skills"]
            if skill["specializeLevel"] < skill["maxSpecializeLevel"] and not skill["training"]
        ]
        draft["modules"] = [
            {"form": form["id"], "id": module["id"], "level": module["maxLevel"]}
            for form in detail["forms"] for module in form["modules"] if module["level"] < module["maxLevel"]
        ]
    _apply(view, extra, inst_id, _plan(detail, context, draft))


def _owned_char(view, inst_id):
    chars = view["troop"]["chars"]
    if inst_id not in chars:
        raise OperatorNotOwned(inst_id)
    return chars[inst_id]


async def get_operator_detail(player_id, inst_id):
    path = existing_player_path(player_id)
    async with get_opening_profile_lock(path):
        profile = await load_existing_player(path)
        char = _owned_char(profile_view(profile), inst_id)
        return _inspect(inst_id, char.copy(), profile["extra"])[0]


async def edit_player_operator(player_id, inst_id, draft):
    path = existing_player_path(player_id)
    async with get_opening_profile_lock(path):
        profile = await load_existing_player(path)
        view = profile_view(profile)
        detail, context = _inspect(inst_id, _owned_char(view, inst_id).copy(), profile["extra"])
        plan = _plan(detail, context, draft)
        if not plan["changed"]:
            return {"operator": detail, "backup": None, "changed": False}
        backup = backup_opening_profile(path, "edit-operator")
        _apply(view, profile["extra"], inst_id, plan)
        write_opening_profile(path, profile)
        operator = _inspect(inst_id, view["troop"]["chars"][inst_id].copy(), profile["extra"])[0]
    return {"operator": operator, "backup": backup.as_posix(), "changed": True}
