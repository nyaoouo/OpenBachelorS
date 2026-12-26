from collections import Counter

from ..const.filepath import (
    CHARACTER_TABLE,
    CHAR_PATCH_TABLE,
    GAMEDATA_CONST,
    RES_EXCEL_DIRPATH,
    SKIN_TABLE,
)
from ..util.const_json_loader import const_json_loader
from .upgrade_cost import active_growth_cost


ITEM_TABLE = f"{RES_EXCEL_DIRPATH}item_table.json"


def spend_upgrade_cost(player_data, materials, gold=0):
    inventory = player_data["inventory"]
    status = player_data["status"]
    if status["gold"] < gold or any(
        item_id not in inventory or inventory[item_id] < count
        for item_id, count in materials.items()
    ):
        return False
    for item_id, count in materials.items():
        inventory[item_id] -= count
    if gold:
        status["gold"] -= gold
    return True


def collect_material_cost(items):
    material_cost = Counter()
    for item in items:
        material_cost[item["id"]] += item["count"]
    return material_cost


def meets_phase_level(char, condition):
    required_phase = int(condition["phase"][-1])
    return (char["evolvePhase"], char["level"]) >= (required_phase, condition["level"])


def builtin_skin(skin_map, phase):
    """The default outfit at an elite phase; most operators list only phases 0 and 2."""
    return skin_map[str(max(int(key) for key, _ in skin_map if int(key) <= phase))]


def update_operator_skills_and_skin(char, old_phase=None, *, module_missions=None):
    from .equipment import initialize_opening_equipment

    character_table = const_json_loader[CHARACTER_TABLE]
    patch_chars = const_json_loader[CHAR_PATCH_TABLE]["patchChars"]
    skins = const_json_loader[SKIN_TABLE]["buildinEvolveMap"]
    if "tmpl" in char:
        nodes = char["tmpl"]
        skin_field = "skinId"
    else:
        nodes = {char["charId"]: char}.items()
        skin_field = "skin"

    for char_id, node in nodes:
        definition = (
            character_table[char_id] if char_id in character_table else patch_chars[char_id]
        )
        skills = node["skills"].copy()
        for index, skill in enumerate(skills):
            condition = definition["skills"][index]["unlockCond"]
            skill["unlock"] = int(meets_phase_level(char, condition))
        if skills != node["skills"].copy():
            node["skills"] = skills
        if node["defaultSkillIndex"] < 0:
            unlocked = next(
                (index for index, skill in enumerate(skills) if skill["unlock"]), None
            )
            if unlocked is not None:
                node["defaultSkillIndex"] = unlocked

        if old_phase is not None and char_id in skins:
            skin_map = skins[char_id]
            if node[skin_field] == builtin_skin(skin_map, old_phase):
                node[skin_field] = builtin_skin(skin_map, char["evolvePhase"])

    if old_phase is not None:
        initialize_opening_equipment(char, missions=module_missions)


def upgrade_opening_operator(player_data, char, exp_mats):
    from ..mission.missions import add_mission_totals

    level, exp, phase = char["level"], char["exp"], char["evolvePhase"]
    definition = const_json_loader[CHARACTER_TABLE][char["charId"]]
    max_level = definition["phases"][phase]["maxLevel"]
    if level >= max_level:
        return "operator_level_cap"

    exp_items = const_json_loader[ITEM_TABLE]["expItems"]
    if not exp_mats or any(
        item["id"] not in exp_items
        or not isinstance(item["count"], int)
        or item["count"] <= 0
        for item in exp_mats
    ):
        return "invalid_exp_material"
    materials = collect_material_cost(exp_mats)
    exp_gain = sum(
        exp_items[item_id]["gainExp"] * count for item_id, count in materials.items()
    )

    game = const_json_loader[GAMEDATA_CONST]
    cost = active_growth_cost()
    exp_per_level = [cost.scale(value) for value in game["characterExpMap"][phase].copy()]
    gold_per_level = [cost.scale(value) for value in game["characterUpgradeCostMap"][phase].copy()]
    # Keep costs consistent across partial progress and a later full level.
    need = exp_per_level[level - 1]
    gold = -((2 * gold_per_level[level - 1] * exp + need) // (2 * need))
    exp += exp_gain
    while level < max_level and exp >= exp_per_level[level - 1]:
        exp -= exp_per_level[level - 1]
        gold += gold_per_level[level - 1]
        level += 1
    if level == max_level:
        exp_gain = max(0, exp_gain - exp)
        exp = 0
    else:
        need = exp_per_level[level - 1]
        gold += (2 * gold_per_level[level - 1] * exp + need) // (2 * need)

    # Stored exp may exceed a lowered need; never refund LMD for it.
    gold = max(gold, 0)
    if not spend_upgrade_cost(player_data, materials, gold):
        return "not_enough_upgrade_materials_or_gold"
    add_mission_totals(player_data, OperatorExp=exp_gain, CostGoldPlus=gold)
    char["level"] = level
    char["exp"] = exp
    update_operator_skills_and_skin(char)
    return None


def upgrade_opening_skill(player_data, char, target_level):
    definition = const_json_loader[CHARACTER_TABLE][char["charId"]]
    skill_levels = definition["allSkillLvlup"]
    if target_level != char["mainSkillLvl"] + 1 or target_level - 2 >= len(skill_levels):
        return "invalid_skill_level"
    upgrade = skill_levels[target_level - 2]
    if not meets_phase_level(char, upgrade["unlockCond"]):
        return "skill_upgrade_locked"
    if upgrade["lvlUpCost"] is None:
        return "skill_cost_unavailable"
    materials = active_growth_cost().materials(upgrade["lvlUpCost"].copy())
    if not spend_upgrade_cost(player_data, materials):
        return "not_enough_skill_materials"
    char["mainSkillLvl"] = target_level
    return None


def evolve_opening_operator(player_data, char, target_phase):
    from ..mission.missions import add_mission_totals

    definition = const_json_loader[CHARACTER_TABLE][char["charId"]]
    phases = definition["phases"]
    phase = char["evolvePhase"]
    if target_phase != phase + 1 or target_phase >= len(phases):
        return "invalid_evolve_phase"
    if phases[target_phase]["evolveCost"] is None:
        return "evolve_cost_unavailable"
    if char["level"] != phases[phase]["maxLevel"]:
        return "operator_level_required"
    rarity = int(definition["rarity"][-1])
    cost = active_growth_cost()
    gold = cost.scale(const_json_loader[GAMEDATA_CONST]["evolveGoldCost"][rarity - 1][phase])
    materials = cost.materials(phases[target_phase]["evolveCost"].copy())
    if not spend_upgrade_cost(player_data, materials, gold):
        return "not_enough_evolve_materials_or_gold"
    add_mission_totals(player_data, CostGoldPlus=gold)
    promote_opening_operator(player_data, char, target_phase)
    return None


def promote_opening_operator(player_data, char, target_phase):
    from .equipment import refresh_opening_module_missions

    old_phase = char["evolvePhase"]
    char["evolvePhase"] = target_phase
    char["level"] = 1
    char["exp"] = 0
    update_operator_skills_and_skin(
        char, old_phase=old_phase, module_missions=player_data["equipment"]["missions"]
    )
    if target_phase == 2:
        refresh_opening_module_missions(player_data)


def boost_opening_potential(player_data, char, target_rank, item_id):
    definition = const_json_loader[CHARACTER_TABLE][char["charId"]]
    if (
        target_rank != char["potentialRank"] + 1
        or target_rank > definition["maxPotentialLevel"]
    ):
        return "invalid_potential_rank"
    if not item_id:
        return "invalid_potential_material"
    if item_id in (definition["potentialItemId"], definition["classicPotentialItemId"]):
        count = 1
    elif definition["canUseGeneralPotentialItem"]:
        rarity = str(int(definition["rarity"][-1]) - 1)
        potential_items = const_json_loader[ITEM_TABLE]["potentialItems"]
        if item_id != potential_items[rarity][definition["profession"]]:
            return "invalid_potential_material"
        count = active_growth_cost().scale(const_json_loader[GAMEDATA_CONST]["commonPotentialLvlUpCount"])
    else:
        return "invalid_potential_material"
    if not spend_upgrade_cost(player_data, {item_id: count}):
        return "not_enough_potential_materials"
    char["potentialRank"] = target_rank
    return None
