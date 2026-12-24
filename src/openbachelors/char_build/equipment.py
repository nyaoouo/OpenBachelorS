import json
import logging
from collections import Counter, defaultdict
from math import isfinite

from ..const.filepath import CHARACTER_TABLE, CHAR_PATCH_TABLE, STAGE_TABLE, UNIEQUIP_TABLE
from ..util.const_json_loader import const_json_loader
from ..util.helper import encode_stage_id
from .upgrade import spend_upgrade_cost
from .upgrade_cost import active_growth_cost
from ..side_story.events import side_story_battle_activity, side_story_local_rewards, side_story_stage_is_open
from .favor import FAVOR_TABLE
from .favor import add_opening_trust, load_opening_trust_multiplier
from ..util.stock_base import log_unsupported, unsupported_rows


MODULE_PROGRESS = "opening_module_missions"
LEGACY_DOBERMANN_MISSIONS = ("uniequip_002_doberm_1", "uniequip_002_doberm_2")
NON_OPERATOR_PROFESSIONS = {"TOKEN", "TRAP"}
CHAR_LIST_DAMAGE, CHAR_LIST_BURST, CHAR_LIST_BY_TYPE = 4, 5, 6
logger = logging.getLogger(__name__)

BATTLE_COUNT_MODULE_MISSIONS = {
    "EquipmentBattleCharDamage", "EquipmentBattleCharKilled", "EquipmentDeployCharAndKillCnt",
    "EquipmentDeployCharOrder", "EquipmentDeployStage", "EquipmentEventBattleMore",
    "EquipmentSkillCastBattle", "EquipmentSquadProStage", "EquipmentSquadStarStage",
}

MISSION_TARGET_PARAMETER = {
    **dict.fromkeys(BATTLE_COUNT_MODULE_MISSIONS, 0),
    "EquipmentCharKilled": 1,
    "EquipmentDamageTotal": 1,
    "EquipmentDamageTotalWithToken": 1,
    "EquipmentDamageTypeTotal": 1,
    "EquipmentDeployTotal": 0,
    "EquipmentElementBurst": 1,
    "EquipmentEventTotal": 2,
    "EquipmentSkillCast": 2,
}

STAGE_MODULE_MISSIONS = {
    "EquipmentCharKilledStage", "EquipmentDamageStage", "EquipmentDamageTypeStage", "EquipmentDeployOneNoEvac",
    "EquipmentElementBurstStage", "EquipmentEventStageKill",
    "EquipmentEventStageMore", "EquipmentSkillCastStage", "EquipmentSquadNoAnyDead",
    "EquipmentSquadNum", "EquipmentSquadPos", "EquipmentSquadPro", "EquipmentSquadProEx",
    "EquipmentSquadStar", "EquipmentStageDeployCntAndSpec",
}

# module_mission_delta has no case for the star-stage count; only the Dobermann rows of that template are counted.
COUNTED_MODULE_MISSIONS = (MISSION_TARGET_PARAMETER.keys() | STAGE_MODULE_MISSIONS) - {"EquipmentSquadStarStage"}


def active_equipment_node(char, template_id):
    if "tmpl" in char and len(char["tmpl"]):
        form = template_id or char["currentTmpl"]
        if form in char["tmpl"]:
            return char["tmpl"][form], form
        return None, None
    if template_id and template_id != char["charId"]:
        return None, None
    return char, char["charId"]


def equipment_definition_for_form(form, equip_id):
    table = const_json_loader[UNIEQUIP_TABLE]
    if form in table["charEquip"] and any(choice == equip_id for _, choice in table["charEquip"][form]):
        return table["equipDict"][equip_id]
    return None


def initialize_opening_equipment(char, *, missions=None):
    if char["evolvePhase"] < 2:
        return
    table = const_json_loader[UNIEQUIP_TABLE]
    by_form = table["charEquip"]
    nodes = char["tmpl"] if "tmpl" in char and len(char["tmpl"]) else ((char["charId"], char),)
    for form, node in nodes:
        if form not in by_form:
            continue
        if "equip" not in node or node["equip"] is None:
            node["equip"] = {}
        slots = node["equip"]
        for _, equip_id in by_form[form]:
            definition = table["equipDict"][equip_id]
            initial = definition["type"] == "INITIAL"
            if equip_id not in slots:
                # The client renders a level-one preview even for locked modules.
                slots[equip_id] = {"hide": 0, "locked": int(not initial), "level": 1}
                if initial and ("currentEquip" not in node or not node["currentEquip"]):
                    node["currentEquip"] = equip_id
            elif slots[equip_id]["level"] < 1:
                slots[equip_id]["level"] = 1
                slots[equip_id]["locked"] = int(not initial)
            if missions is not None and slots[equip_id]["locked"]:
                # An omitted objective appears complete to the client.
                for _, mission_id in definition["missionList"]:
                    if mission_id not in missions:
                        rule = table["missionList"][mission_id]
                        missions[mission_id] = {"value": 0, "target": module_mission_target(rule)}


def upgrade_opening_module(player_data, char, template_id, equip_id, level):
    node, form = active_equipment_node(char, template_id)
    equip = equipment_definition_for_form(form, equip_id)
    if node is None or equip is None or equip["type"] != "ADVANCED" or not equip["itemCost"]:
        return "module_unavailable"
    requirement = int(equip["unlockEvolvePhase"][-1]), equip["unlockLevel"]
    if (char["evolvePhase"], char["level"]) < requirement:
        return "module_level_requirement"
    slots = node["equip"]
    current = slots[equip_id]["level"] if equip_id in slots and not slots[equip_id]["locked"] else 0
    costs = equip["itemCost"]
    if level != current + 1 or str(level) not in costs:
        return "invalid_module_level"
    favors = equip["unlockFavors"]
    if favors and str(level) in favors and char["favorPoint"] < favors[str(level)]:
        return "module_trust_requirement"
    if level == 1:
        missions = const_json_loader[UNIEQUIP_TABLE]["missionList"]
        for _, mission_id in equip["missionList"]:
            if module_mission_count(player_data, mission_id) < module_mission_target(missions[mission_id]):
                return "module_objective_incomplete"
    materials, gold = active_growth_cost().materials_and_gold(costs[str(level)].copy())
    if not spend_upgrade_cost(player_data, materials, gold):
        return "not_enough_module_materials"
    slots[equip_id] = {"hide": 0, "locked": 0, "level": level}
    if level == 1:
        node["currentEquip"] = equip_id
    return None


def opening_equipment_available(char, equip_id, template_id=None):
    if char["evolvePhase"] < 2:
        return False
    node, form = active_equipment_node(char, template_id)
    equip = equipment_definition_for_form(form, equip_id)
    if node is None or equip is None:
        return False
    slots = node["equip"]
    if equip_id in slots:
        return not slots[equip_id]["locked"] and slots[equip_id]["level"] > 0
    return equip["type"] == "INITIAL"


def select_opening_equipment(char, equip_id, template_id=None):
    if not opening_equipment_available(char, equip_id, template_id):
        return False
    node, _ = active_equipment_node(char, template_id)
    if equip_id not in node["equip"]:
        node["equip"][equip_id] = {"hide": 0, "locked": 0, "level": 1}
    return True


def opening_squad_equipment_available(player_data, slots):
    owned = player_data["troop"]["chars"]
    for slot in slots:
        if not slot:
            continue
        selections = {slot.get("currentTmpl"): slot.get("currentEquip")}
        selections.update((form, patch.get("currentEquip")) for form, patch in (slot.get("tmpl") or {}).items())
        instance = str(slot["charInstId"])
        for form, equip in selections.items():
            if equip and (instance not in owned or not opening_equipment_available(owned[instance], equip, form)):
                return False
    return True


def remember_opening_battle_squad(player_data, attempt, squad, squad_id=None, assist=None):
    if isinstance(assist, dict):
        slots = assist.get("assistCharList") or []
        index = assist.get("assistSlotIndex", 0)
        if isinstance(slots, list) and type(index) is int and 0 <= index < len(slots):
            if isinstance(slots[index], dict):
                attempt["moduleAssist"] = slots[index].get("charId")
    if squad is None and squad_id is not None:
        squads = player_data["troop"]["squads"]
        squad_id = str(squad_id)
        if squad_id in squads:
            squad = squads[squad_id].copy()
    if not squad:
        return
    owned = player_data["troop"]["chars"]
    members = {}
    eligible = []
    for slot in squad["slots"]:
        if not slot or str(slot["charInstId"]) not in owned:
            continue
        instance = str(slot["charInstId"])
        char = owned[instance]
        _, form = active_equipment_node(char, slot.get("currentTmpl"))
        members[instance] = form or char["charId"]
        if form is not None and char["evolvePhase"] >= 2:
            eligible.append(instance)
    attempt["moduleSquad"] = members
    attempt["moduleEligible"] = eligible


def opening_battle_stats(summary):
    battle = summary.get("battleData", {})
    if isinstance(battle, str):
        try:
            battle = json.loads(battle)
        except ValueError:
            return {}
    if not isinstance(battle, dict):
        return {}
    stats = battle.get("stats")
    if not isinstance(stats, dict):
        return {}
    # The battle request can encode each individual statistics entry as JSON text.
    decoded = stats.copy()
    for field in ("charList", "charStats", "charAdvancedStats", "enemyStats", "skillTrigStats", "extraBattleInfo"):
        value = decoded.get(field)
        if isinstance(value, str):
            try:
                decoded[field] = json.loads(value)
            except ValueError:
                continue
    return decoded


def opening_battle_deployments(summary):
    deployed = opening_battle_stats(summary).get("charList")
    return deployed if isinstance(deployed, dict) else {}


def award_opening_battle_trust(player_data, attempt, summary):
    net_ap = attempt.get("netAp", 0)
    if not net_ap:
        return False
    troop = player_data["troop"]
    chars = troop["chars"]
    squad = attempt.get("moduleSquad")
    if squad is None:
        assist = attempt.get("moduleAssist")
        if attempt.get("usedAssist") and not assist:
            return False
        by_char = {char["charId"]: inst_id for inst_id, char in chars}
        squad = {
            inst_id
            for key in opening_battle_deployments(summary)
            if (inst_id := key if key in chars else by_char.get(key)) is not None
            and chars[inst_id]["charId"] != assist
        }
    if not squad:
        return False

    stage_id = attempt["stageId"]
    boost = ()
    if activity_id := side_story_battle_activity(attempt):
        stages = const_json_loader[STAGE_TABLE]["stages"]
        if stage_id in stages and side_story_stage_is_open(
            stages[stage_id], attempt["stageConfigTs"], battle_end=attempt.get("sideStoryBattleEnd"),
        ):
            data = side_story_local_rewards(activity_id)
            if data is not None:
                boost = data["favorOperators"].copy()
    battle_times = attempt.get("settledBattleTimes", 1)
    return add_opening_squad_trust(troop, squad, net_ap // battle_times, battle_times=battle_times, boost=boost)


def add_opening_squad_trust(troop, squad, amount, *, battle_times=1, boost=()):
    chars = troop["chars"]
    multiplier = load_opening_trust_multiplier()
    gained = 0
    for inst_id in squad:
        if inst_id not in chars:
            continue
        gain = amount * 3 // 2 if chars[inst_id]["charId"] in boost else amount
        gained += add_opening_trust(troop, inst_id, gain * battle_times, multiplier=multiplier)
    return gained > 0


def module_mission_target(rule):
    position = MISSION_TARGET_PARAMETER.get(rule["template"])
    return int(rule["paramList"][position]) if position is not None else 1


def module_mission_template_items():
    """Overview rows for the templates of module missions that no battle counts."""
    missing = defaultdict(list)
    for mission_id, rule in const_json_loader[UNIEQUIP_TABLE]["missionList"]:
        try:
            if mission_id not in LEGACY_DOBERMANN_MISSIONS and rule["template"] not in COUNTED_MODULE_MISSIONS:
                missing[rule["template"]].append(mission_id)
        except (KeyError, TypeError):
            log_unsupported(f"module-mission:{mission_id}", "模组任务数据无法读取。")
    return unsupported_rows(
        "module-mission-template", missing, "{count} 个模组任务用模板 {key}（如 {first}），本地没有计数规则。",
    )


def module_mission_count(player_data, mission_id):
    missions = player_data["equipment"]["missions"]
    previous = player_data.extra_save.save_obj.get(MODULE_PROGRESS, {}).get(mission_id, 0)
    if mission_id in missions:
        return max(previous, missions[mission_id]["value"])
    return previous


def refresh_opening_module_missions(player_data):
    legacy = player_data.extra_save.save_obj.get(MODULE_PROGRESS)
    if not legacy:
        return
    rules = const_json_loader[UNIEQUIP_TABLE]["missionList"]
    missions = player_data["equipment"]["missions"]
    for mission_id, count in legacy.items():
        if type(count) is not int or count <= 0 or mission_id not in rules:
            continue
        rule = rules[mission_id]
        if rule["template"] not in MISSION_TARGET_PARAMETER and rule["template"] not in STAGE_MODULE_MISSIONS:
            continue
        target = module_mission_target(rule)
        value = min(module_mission_count(player_data, mission_id), target)
        wire = {"value": value, "target": target}
        if mission_id not in missions or missions[mission_id].copy() != wire:
            missions[mission_id] = wire


def add_module_mission_count(player_data, mission_id, delta, target):
    previous = module_mission_count(player_data, mission_id)
    if delta > 0 and previous < target:
        value = min(previous + delta, target)
        # The older runtime reads a non-zero counter as done unless it is the star-stage count, so write partial counts only for Dobermann.
        if mission_id in LEGACY_DOBERMANN_MISSIONS or value >= target:
            player_data.extra_save.save_obj.setdefault(MODULE_PROGRESS, {})[mission_id] = value
        player_data["equipment"]["missions"][mission_id] = {
            "value": value, "target": target,
        }


def battle_counter(stats, field, **expected):
    rows = stats.get(field)
    if not isinstance(rows, list):
        return 0
    return sum(
        row["Value"] for row in rows
        if isinstance(row, dict) and isinstance(row.get("Key"), dict)
        and all(row["Key"].get(key) == value for key, value in expected.items())
        and type(row.get("Value")) is int and row["Value"] > 0
    )


def positive_count(count):
    return count if type(count) is int and count > 0 else 0


def wildcard_match(pattern, name):
    parts = name.split(",")
    return len(parts) == len(pattern) and all(expected in ("*", part) for expected, part in zip(pattern, parts))


def extra_battle_count(stats, key):
    counters = stats.get("extraBattleInfo")
    if not isinstance(counters, dict):
        return 0
    keys = (key,) if key in counters else dict.fromkeys(key.split(";"))
    total = 0
    for counter in keys:
        if "*" in (pattern := counter.split(",")):
            total += sum(positive_count(count) for name, count in counters.items() if wildcard_match(pattern, name))
        else:
            total += positive_count(counters.get(counter))
    return total


def actor_totals(stats, counter, actors):
    return sum(extra_battle_count(stats, f"{counter},{actor}") for actor in actors.split(";"))


def damage_total(stats, actors):
    counters = stats.get("extraBattleInfo")
    if not isinstance(counters, dict):
        return 0
    return sum(
        abs(count) for actor in actors.split(";")
        if type(count := counters.get(f"OUTPUT_DAMAGE_TOTAL,{actor}")) is int
    )


def list_amount(values, index, magnitude=False, integer=False):
    index = int(index)
    if not isinstance(values, list) or not 0 <= index < len(values):
        return 0
    amount = values[index]
    if type(amount) not in ((int,) if integer else (int, float)) or type(amount) is float and not isfinite(amount):
        return 0
    amount = abs(amount) if magnitude else amount
    return round(amount) if amount > 0 else 0


def char_list_count(row, section, index, magnitude=False, integer=False):
    values = row[section] if isinstance(row, list) and len(row) > section else None
    return list_amount(values, index, magnitude, integer)


def element_damage_count(stats, char_id, element, char_row=None):
    if element == "0":
        return damage_total(stats, char_id) or char_list_count(char_row, CHAR_LIST_DAMAGE, 0, magnitude=True)
    return char_list_count(char_row, CHAR_LIST_DAMAGE, element, magnitude=True)


def element_burst_count(char_row, element):
    return char_list_count(char_row, CHAR_LIST_BURST, int(element) - 1, integer=True)


def deployment_count(stats, actors):
    return sum(battle_counter(stats, "charStats", charId=actor, counterType="SPAWN")
               for actor in actors.split(";"))


def skill_count(stats, char_id, skills):
    return sum(battle_counter(stats, "skillTrigStats", charId=char_id, skillId=skill)
               for skill in skills.split(";"))


def battle_member_definition(char_id):
    characters = const_json_loader[CHARACTER_TABLE]
    forms = const_json_loader[CHAR_PATCH_TABLE]["patchChars"]
    if isinstance(char_id, str):
        if char_id in characters:
            return characters[char_id]
        if char_id in forms:
            return forms[char_id]
    return None


def first_deployed_operator(stats):
    counters = stats.get("charStats")
    if not isinstance(counters, list):
        return None
    # The client appends new manual spawn counters in deployment order.
    for entry in counters:
        key = entry.get("Key") if isinstance(entry, dict) else None
        if not isinstance(key, dict) or key.get("counterType") != "SPAWN":
            continue
        char_id = key.get("charId")
        definition = battle_member_definition(char_id)
        if definition is None:
            return None
        if definition["profession"] in NON_OPERATOR_PROFESSIONS:
            continue
        value = entry.get("Value")
        return char_id if type(value) is int and value > 0 else None
    return None


def matching_module_squad(members, field, requirements):
    definitions = [battle_member_definition(member) for member in members]
    if any(definition is None for definition in definitions):
        return False
    limits = {}
    for pair in requirements.split(";"):
        count, category = pair.split(",", 1)
        limits[f"TIER_{category}" if field == "rarity" else category] = int(count)
    return all(count <= limits.get(category, 0) for category, count in
               Counter(definition[field] for definition in definitions).items())


def module_mission_delta(rule, attempt, stats, char_id, other_members, char_row=None):
    template, params = rule["template"], rule["paramList"]
    if template in STAGE_MODULE_MISSIONS and (
        attempt["stageId"] != params[1] or attempt["completeState"] < int(params[0])
    ):
        return 0
    match template:
        case "EquipmentCharKilled" if params[2] == char_id:
            return actor_totals(stats, "KILL_COUNT", params[0])
        case "EquipmentSkillCast" if params[3] == char_id:
            return skill_count(stats, params[0], params[1])
        case "EquipmentDeployTotal" if params[2] == char_id:
            return deployment_count(stats, params[1])
        case "EquipmentDeployCharOrder" if params[2] == char_id and params[1] == "1":
            return int(attempt.get("moduleFirstDeployed") == char_id)
        case "EquipmentDamageTotal" if params[0] == char_id:
            return element_damage_count(stats, char_id, params[2], char_row)
        case "EquipmentDamageTypeTotal" if params[0] == char_id:
            return char_list_count(char_row, CHAR_LIST_BY_TYPE, params[2])
        case "EquipmentElementBurst" if params[0] == char_id:
            return element_burst_count(char_row, params[2])
        case "EquipmentDamageTotalWithToken" if params[2] == char_id:
            return damage_total(stats, params[0])
        case "EquipmentEventTotal" if params[0] == char_id:
            return extra_battle_count(stats, params[1])
        case "EquipmentBattleCharDamage" if params[1] == char_id:
            return int(element_damage_count(stats, char_id, "0", char_row) >= int(params[2]))
        case "EquipmentBattleCharKilled" if char_id in (actors := params[1].replace(",", ";")).split(";"):
            return int(actor_totals(stats, "KILL_COUNT", actors) >= int(params[2]))
        case "EquipmentDeployStage" if params[3] == char_id:
            return int(deployment_count(stats, params[2]) >= int(params[1]))
        case "EquipmentDeployCharAndKillCnt" if params[2] == char_id:
            return int(deployment_count(stats, char_id) >= int(params[1])
                       and actor_totals(stats, "KILL_COUNT", params[3]) >= int(params[4]))
        case "EquipmentEventBattleMore" if params[1] == char_id:
            return int(extra_battle_count(stats, params[2]) >= int(params[3]))
        case "EquipmentSkillCastBattle" if params[3] == char_id:
            return int(skill_count(stats, char_id, params[1]) >= int(params[2]))
        case "EquipmentSquadProStage" if params[1] == char_id:
            return int(matching_module_squad(other_members, "profession", params[2]))
        case "EquipmentSquadNum" if params[2] == char_id:
            return int(len(other_members) <= int(params[3]))
        case "EquipmentSquadPro" if params[2] == char_id:
            return int(matching_module_squad(other_members, "profession", params[3]))
        case "EquipmentSquadPos" if params[2] == char_id:
            return int(matching_module_squad(other_members, "position", params[3]))
        case "EquipmentSquadStar" if params[2] == char_id:
            return int(matching_module_squad(other_members, "rarity", params[3]))
        case "EquipmentSquadProEx" if params[2] == char_id:
            excluded = set(params[3].split(";"))
            definitions = [battle_member_definition(member) for member in other_members]
            return int(all(definition is not None and definition["profession"] not in excluded
                           for definition in definitions))
        case "EquipmentCharKilledStage" if params[4] == char_id:
            return int(actor_totals(stats, "KILL_COUNT", params[2]) >= int(params[3]))
        case "EquipmentDamageStage" if params[2] == char_id:
            return int(element_damage_count(stats, char_id, params[4], char_row) >= int(params[3]))
        case "EquipmentDamageTypeStage" if params[2] == char_id:
            return int(char_list_count(char_row, CHAR_LIST_BY_TYPE, params[4]) >= int(params[3]))
        case "EquipmentElementBurstStage" if params[2] == char_id:
            return int(element_burst_count(char_row, params[4]) >= int(params[3]))
        case "EquipmentEventStageKill" if params[2] == char_id:
            return int(actor_totals(stats, "KILL_COUNT", char_id) >= int(params[3])
                       and extra_battle_count(stats, params[4]) >= int(params[5]))
        case "EquipmentEventStageMore" if params[2] == char_id:
            return int(extra_battle_count(stats, params[3]) >= int(params[4]))
        case "EquipmentSkillCastStage" if params[4] == char_id:
            return int(skill_count(stats, char_id, params[2]) >= int(params[3]))
        case "EquipmentSquadNoAnyDead" if params[2] == char_id:
            return int(isinstance(stats.get("charStats"), list) and None not in other_members
                       and not any(battle_counter(stats, "charStats", charId=member, counterType="DEAD")
                                   for member in (char_id, *other_members)))
        case "EquipmentStageDeployCntAndSpec" if params[2] == char_id:
            return int(isinstance(stats.get("charStats"), list) and None not in other_members
                       and sum(bool(deployment_count(stats, member)) for member in other_members) <= int(params[3]))
    return 0


def record_dobermann_module_battle(player_data, attempt, squad):

    # This module's two objectives use the deployed operator and the submitted squad.
    char_id = "char_130_doberm"
    if attempt["usedAssist"] or any(
        value != char_id and battle_member_definition(value)["rarity"] != "TIER_3"
        for value in squad.values()
    ):
        return
    total, stage_mission = LEGACY_DOBERMANN_MISSIONS
    missions = const_json_loader[UNIEQUIP_TABLE]["missionList"]
    if total in missions:
        add_module_mission_count(
            player_data, total, attempt["settledBattleTimes"], module_mission_target(missions[total]),
        )
    if attempt["stageId"] == "main_01-12" and attempt["completeState"] == 3:
        add_module_mission_count(player_data, stage_mission, 1, 1)


def record_opening_module_battle(player_data, attempt, summary):
    squad = attempt.get("moduleSquad", {})
    eligible = attempt.get("moduleEligible", ())
    if not eligible or attempt["practice"] or attempt["completeState"] < 2:
        return
    stats = opening_battle_stats(summary)
    first_deployed = first_deployed_operator(stats)
    if first_deployed is not None:
        attempt["moduleFirstDeployed"] = first_deployed
    for field, expected in (("charStats", list), ("skillTrigStats", list), ("extraBattleInfo", dict)):
        if field in stats and not isinstance(stats[field], expected):
            logger.warning("Ignoring unreadable module objective battle counters in %s", field)
    deployments = stats.get("charList")
    if not isinstance(deployments, dict):
        deployments = {}
    table = const_json_loader[UNIEQUIP_TABLE]
    for inst_id in eligible:
        char_id = squad[inst_id]
        if not (
            deployments.get(char_id) or deployments.get(inst_id)
            or battle_counter(stats, "charStats", charId=char_id, counterType="SPAWN")
        ):
            continue
        if char_id == "char_130_doberm":
            record_dobermann_module_battle(player_data, attempt, squad)
        if char_id not in table["charEquip"]:
            continue
        others = [member for key, member in squad.items() if key != inst_id]
        if attempt["usedAssist"]:
            others.append(attempt.get("moduleAssist"))
        for _, equip_id in table["charEquip"][char_id]:
            for _, mission_id in table["equipDict"][equip_id]["missionList"]:
                if mission_id in LEGACY_DOBERMANN_MISSIONS:
                    continue
                rule = table["missionList"][mission_id]
                try:
                    params = rule["paramList"]
                    if (
                        rule["template"] == "EquipmentDeployOneNoEvac"
                        and attempt["stageId"] == params[1] and attempt["completeState"] >= int(params[0])
                        and params[2] == char_id and deployment_count(stats, char_id)
                        and not any(battle_counter(stats, "charStats", charId=char_id, counterType=event)
                                    for event in ("DEAD", "WITHDRAW"))
                    ):
                        attempt.setdefault("moduleNoEvac", []).append(mission_id)
                    delta = module_mission_delta(rule, attempt, stats, char_id, others, deployments.get(inst_id))
                    target = module_mission_target(rule)
                except (IndexError, ValueError):
                    logger.warning("Invalid module objective parameters for %s", mission_id)
                    continue
                if rule["template"] in BATTLE_COUNT_MODULE_MISSIONS:
                    delta *= attempt["settledBattleTimes"]
                add_module_mission_count(player_data, mission_id, delta, target)


def record_opening_module_replay(player_data, attempt, replay):
    if (
        not attempt or attempt["practice"] or attempt.get("completeState") != 3
        or attempt.get("moduleReplayRecorded") or not isinstance(replay, dict)
    ):
        return
    journal = replay.get("journal")
    metadata = journal.get("metadata") if isinstance(journal, dict) else None
    stages = const_json_loader[STAGE_TABLE]["stages"]
    stage_id = attempt["stageId"]
    if (
        not isinstance(metadata, dict) or metadata.get("gameResult") != 1
        or metadata.get("stageId") != stage_id or stage_id not in stages
        or metadata.get("levelId") != stages[stage_id]["levelId"]
    ):
        return

    deployed = replay_deployment_order(journal)
    if deployed is None:
        return
    squad = attempt.get("moduleSquad", {})
    own = {squad[instance] for instance in attempt.get("moduleEligible", ())}
    rules = const_json_loader[UNIEQUIP_TABLE]["missionList"]
    for mission_id in matching_replay_missions(own, deployed, attempt.get("moduleNoEvac", ())):
        rule = rules[mission_id]
        if ("moduleFirstDeployed" in attempt and rule["template"] == "EquipmentDeployCharOrder"
                and rule["paramList"][1] == "1"):
            continue
        add_module_mission_count(player_data, mission_id, 1, module_mission_target(rule))
    attempt["moduleReplayRecorded"] = True


def replay_deployment_order(journal):
    logs = journal.get("logs")
    if not isinstance(logs, list):
        return None
    deployed = []
    for row in logs:
        if not isinstance(row, dict) or type(row.get("op")) is not int or row["op"] != 0:
            continue
        signature = row.get("signiture")
        char_id = signature.get("charId") if isinstance(signature, dict) else None
        definition = battle_member_definition(char_id)
        if definition is None:
            break
        if definition["profession"] not in NON_OPERATOR_PROFESSIONS:
            deployed.append(char_id)
    return deployed


def matching_replay_missions(own, deployed, no_evac=()):
    table = const_json_loader[UNIEQUIP_TABLE]
    for char_id in own.intersection(deployed):
        if char_id not in table["charEquip"]:
            continue
        for _, equip_id in table["charEquip"][char_id]:
            for _, mission_id in table["equipDict"][equip_id]["missionList"]:
                rule = table["missionList"][mission_id]
                params = rule["paramList"]
                kind = rule["template"]
                if kind == "EquipmentDeployCharOrder" and params[2] == char_id:
                    ordinal = int(params[1])
                elif kind == "EquipmentDeployOneNoEvac" and mission_id in no_evac:
                    ordinal = int(params[3])
                else:
                    continue
                if 1 <= ordinal <= len(deployed) and deployed[ordinal - 1] == char_id:
                    yield mission_id


def backfill_ordered_module_replays(player_data):
    if player_data.opening_profile_path is None:
        return
    table = const_json_loader[UNIEQUIP_TABLE]
    rules = table["missionList"]
    owned = {}
    for instance, char in player_data["troop"]["chars"]:
        char_id = char["charId"]
        if char_id in table["charEquip"] and any(
            rules[mission_id]["template"] == "EquipmentDeployCharOrder"
            for _, equip_id in table["charEquip"][char_id]
            for _, mission_id in table["equipDict"][equip_id]["missionList"]
        ):
            owned[instance] = char
    if not owned:
        return

    replay_dir = player_data.opening_profile_path.parent / "replay"
    stages = const_json_loader[STAGE_TABLE]["stages"]
    recovered = Counter()
    for stage_id, progress in player_data["dungeon"]["stages"]:
        if stage_id not in stages or progress["state"] < 2:
            continue
        path = replay_dir / f"{encode_stage_id(stage_id)}.json"
        try:
            journal = json.loads(path.read_text(encoding="utf-8"))["journal"]
            metadata, squad = journal["metadata"], journal["squad"]
        except FileNotFoundError:
            continue
        except (OSError, ValueError, KeyError, TypeError) as error:
            logger.warning("Unable to recover module progress from replay %s: %s", stage_id, error)
            continue
        if (
            not isinstance(metadata, dict) or metadata.get("stageId") != stage_id
            or metadata.get("levelId") != stages[stage_id]["levelId"]
            or metadata.get("gameResult") != 1 or not isinstance(squad, list)
        ):
            continue
        deployed = replay_deployment_order(journal)
        if not deployed:
            continue
        own = set()
        for member in squad:
            if not isinstance(member, dict) or member.get("isAssistChar") is not False or member.get("phase") != 2:
                continue
            char = owned.get(str(member.get("charInstId")))
            if char is not None:
                _, form = active_equipment_node(char, member.get("tmplId") or char["charId"])
                if form is not None:
                    own.add(form)
        recovered.update(set(matching_replay_missions(own, deployed)))
    # The saved replay represents at most one verified clear per stage.
    for mission_id, count in recovered.items():
        previous = module_mission_count(player_data, mission_id)
        add_module_mission_count(player_data, mission_id, count - previous, module_mission_target(rules[mission_id]))
