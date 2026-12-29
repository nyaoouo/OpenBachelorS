"""The node map of a special operator: unlocking a node, and taking over what the operator already has."""
from math import inf

from ..const.filepath import ROGUELIKE_TOPIC_TABLE
from ..util.const_json_loader import const_json_loader
from ..util.helper import get_char_num_id
from ..char_build.equipment import active_equipment_node
from ..char_build.upgrade import promote_opening_operator
from ..mission.missions import refresh_opening_missions
from . import NODE_MISSIONS, is_special_operator, table
from .base import normal_band
from .experience import add_experience
from .missions import (
    add_node_progress,
    finish_node_mission,
    forget_node_missions,
    node_mission,
    node_rows,
    owned_special_operators,
    record_weekly,
    write_node_missions,
)


def _detail(char_id):
    return table()["operatorDetailData"][char_id]


def _confirmed(player_data, char_id, node_id):
    troop = player_data["troop"]
    node_type = _detail(char_id)["nodeUnlockData"][node_id]["nodeType"]
    nodes = troop["spOperator"] if "spOperator" in troop else {}
    for key in (char_id, node_type, node_id):
        if key not in nodes:
            return False
        nodes = nodes[key]
    return nodes["state"] == 1


def _write_nodes(player_data, char_id):
    """Every node of the operator, locked where not written yet."""
    troop = player_data["troop"]
    if "spOperator" not in troop:
        troop["spOperator"] = {}
    if char_id not in troop["spOperator"]:
        troop["spOperator"][char_id] = {}
    own = troop["spOperator"][char_id]
    detail = _detail(char_id)
    for _, tab in detail["tabData"]:
        if tab["nodeType"] not in own:
            own[tab["nodeType"]] = {}
    for node_id, node in detail["nodeUnlockData"]:
        nodes = own[node["nodeType"]]
        if node_id not in nodes:
            nodes[node_id] = {"id": node_id, "state": 0, "type": node["nodeType"]}


def _confirm(player_data, char_id, node_id):
    """Confirm a node and the nodes before it."""
    node = _detail(char_id)["nodeUnlockData"][node_id]
    if node["frontNodeId"]:
        _confirm(player_data, char_id, node["frontNodeId"])
    if not _confirmed(player_data, char_id, node_id):
        player_data["troop"]["spOperator"][char_id][node["nodeType"]][node_id]["state"] = 1


def _reaches(char, node):
    """Phase and level are compared separately, as the client does."""
    return char["evolvePhase"] >= int(node["unlockEvolvePhase"][-1]) and char["level"] >= node["unlockLevel"]


def _held(char, detail, node_id):
    """Whether the operator already has what the node gives; MASTER and TALENT nodes give nothing held."""
    if node_id in detail["evolveNodeData"]:
        return char["evolvePhase"] >= int(detail["evolveNodeData"][node_id]["toEvolvePhase"][-1])
    if node_id in detail["skillNodeData"]:
        data = detail["skillNodeData"][node_id]
        return any(
            skill["skillId"] == data["skillKey"] and bool(skill["unlock"])
            and char["mainSkillLvl"] >= data["skillLevel"] and skill["specializeLevel"] >= data["skillSpLevel"]
            for _, skill in char["skills"]
        )
    if node_id in detail["uniEquipNodeData"]:
        data = detail["uniEquipNodeData"][node_id]
        form, _ = active_equipment_node(char, None)
        slots = form["equip"] if "equip" in form and form["equip"] is not None else {}
        equip_id = data["uniEquipId"]
        return equip_id in slots and not slots[equip_id]["locked"] and slots[equip_id]["level"] >= data["equipLevel"]
    return False


def _set_master(char, detail, node_id):
    data = detail["masterNodeData"][node_id]
    if "master" not in char:
        char["master"] = {}
    master = char["master"]
    if data["masterId"] not in master or master[data["masterId"]] < data["level"]:
        master[data["masterId"]] = data["level"]


def _confirm_held(player_data, char):
    """Confirm the nodes of the growth the operator has, then every automatic node now open."""
    char_id = char["charId"]
    detail = _detail(char_id)
    for node_id, _ in detail["nodeUnlockData"]:
        if _held(char, detail, node_id):
            _confirm(player_data, char_id, node_id)
    changed = True
    while changed:
        changed = False
        for node_id, node in detail["nodeUnlockData"]:
            if (
                node["ifAutoUnlock"] and not _confirmed(player_data, char_id, node_id) and _reaches(char, node)
                and (not node["frontNodeId"] or _confirmed(player_data, char_id, node["frontNodeId"]))
            ):
                _confirm(player_data, char_id, node_id)
                changed = True
    for node_id, _ in detail["masterNodeData"]:
        if _confirmed(player_data, char_id, node_id):
            _set_master(char, detail, node_id)


def _finish_missions(player_data, char_id):
    """Finish the tasks whose nodes are all confirmed."""
    users = {}
    for node_id, node in _detail(char_id)["nodeUnlockData"]:
        if node["unlockTaskId"]:
            users.setdefault(node["unlockTaskId"], []).append(node_id)
    for mission_id, node_ids in users.items():
        if all(_confirmed(player_data, char_id, node_id) for node_id in node_ids):
            finish_node_mission(player_data, mission_id)


def _credit_archive(player_data, char_id):
    """Once: what the theme's archive of endings per squad and grade proves."""
    theme_id = table()["operatorBasicData"][char_id]["targetId"]
    rogue = player_data["rlv2"]
    outer = rogue["outer"] if "outer" in rogue else {}
    if theme_id not in outer or "record" not in outer[theme_id] or "bandGrade" not in outer[theme_id]["record"]:
        return
    bands = const_json_loader[ROGUELIKE_TOPIC_TABLE]["details"][theme_id]["bandRef"]
    squads = {}
    for band_id, endings in outer[theme_id]["record"]["bandGrade"].copy().items():
        best = squads.setdefault(normal_band(bands, band_id), {})
        for ending, grade in endings.items():
            best[ending] = max(best.get(ending, grade), grade)
    for mission_id, row in node_rows(char_id):
        entry = NODE_MISSIONS.get(row["template"])
        if entry is not None and entry.archived is not None:
            add_node_progress(player_data, mission_id, entry.archived(squads, row["param"].copy()))


def _adopt(player_data, char, *, from_archive):
    """Write what is missing of an owned special operator; the missing node map marks the first time."""
    char_id = char["charId"]
    troop = player_data["troop"]
    first = "spOperator" not in troop or char_id not in troop["spOperator"]
    _write_nodes(player_data, char_id)
    write_node_missions(player_data, char_id)
    if "master" not in char:
        char["master"] = {}
    _confirm_held(player_data, char)
    if first:
        mission = player_data["mission"]
        if "pinnedSpecialOperator" not in mission or not mission["pinnedSpecialOperator"]:
            mission["pinnedSpecialOperator"] = char_id
        # Stored experience was earned on the ordinary table.
        add_experience(char, 0)
    _finish_missions(player_data, char_id)
    if first and from_archive:
        _credit_archive(player_data, char_id)


def adopt_owned(player_data):
    """At login: take over every owned special operator, also growth raised outside 特勤培训."""
    for _, char in owned_special_operators(player_data):
        _adopt(player_data, char, from_archive=True)


def finish_training(player_data):
    """Train every owned special operator to the last node, except a mastery the training room is raising."""
    adopt_owned(player_data)
    for inst_id, char in owned_special_operators(player_data):
        char_id, chosen = char["charId"], char["currentEquip"]
        detail = _detail(char_id)
        changed = True
        while changed:
            # A node may ask for a level, and a promotion starts again at level 1.
            add_experience(char, inf)
            changed = False
            for node_id, node in detail["nodeUnlockData"]:
                if (
                    _confirmed(player_data, char_id, node_id) or not _reaches(char, node)
                    or (node["frontNodeId"] and not _confirmed(player_data, char_id, node["frontNodeId"]))
                    or _raises_trained_skill(player_data, char, inst_id, node_id)
                ):
                    continue
                _confirm(player_data, char_id, node_id)
                if not _held(char, detail, node_id):
                    _apply(player_data, char, node_id)
                changed = True
        _finish_missions(player_data, char_id)
        # A newly unlocked module equips itself; the player's choice goes back.
        if chosen and char["currentEquip"] != chosen:
            char["currentEquip"] = chosen
    # The weekly tasks close once every operator is at the cap.
    record_weekly(player_data, {})


def operator_obtained(player_data, char_id):
    if not is_special_operator(char_id):
        return
    _adopt(player_data, player_data["troop"]["chars"][str(get_char_num_id(char_id))], from_archive=False)
    # Opens the weekly tasks in the same reply.
    record_weekly(player_data, {})


def operator_removed(view, extra, char_id):
    if is_special_operator(char_id):
        forget_node_missions(view["mission"]["missions"], extra, char_id)


def _raises_trained_skill(player_data, char, inst_id, node_id):
    """Whether the node raises a mastery the training room raises too; a finished one counts until it is collected."""
    from ..building.facilities import TRAINING

    detail = _detail(char["charId"])
    if node_id not in detail["skillNodeData"]:
        return False
    data = detail["skillNodeData"][node_id]
    return any(
        str(training["trainee"]) == inst_id and skill["skillId"] == data["skillKey"]
        and skill["specializeLevel"] < data["skillSpLevel"]
        for training in player_data.extra_save.save_obj.get(TRAINING, {}).values()
        for skill in (char["skills"][training["skillIndex"]],)
    )


def _apply(player_data, char, node_id):
    """Give the operator what a node unlocks; TALENT nodes follow the elite phase."""
    detail = _detail(char["charId"])
    if node_id in detail["evolveNodeData"]:
        phase = int(detail["evolveNodeData"][node_id]["toEvolvePhase"][-1])
        if char["evolvePhase"] < phase:
            promote_opening_operator(player_data, char, phase)
    elif node_id in detail["skillNodeData"]:
        data = detail["skillNodeData"][node_id]
        if char["mainSkillLvl"] < data["skillLevel"]:
            char["mainSkillLvl"] = data["skillLevel"]
        skills = char["skills"].copy()
        for skill in skills:
            if skill["skillId"] == data["skillKey"]:
                skill["specializeLevel"] = max(skill["specializeLevel"], data["skillSpLevel"])
        if skills != char["skills"].copy():
            char["skills"] = skills
    elif node_id in detail["uniEquipNodeData"]:
        data = detail["uniEquipNodeData"][node_id]
        form, _ = active_equipment_node(char, None)
        form["equip"][data["uniEquipId"]] = {"hide": 0, "locked": 0, "level": data["equipLevel"]}
        if data["equipLevel"] == 1:
            form["currentEquip"] = data["uniEquipId"]
    elif node_id in detail["masterNodeData"]:
        _set_master(char, detail, node_id)


def unlock_node(player_data, inst_id, node_id):
    """Unlock one node; returns why not, or None."""
    chars = player_data["troop"]["chars"]
    if inst_id not in chars:
        return "operator_not_owned"
    char = chars[inst_id]
    char_id = char["charId"]
    if not is_special_operator(char_id):
        return "not_a_special_operator"
    nodes = _detail(char_id)["nodeUnlockData"]
    if not isinstance(node_id, str) or node_id not in nodes:
        return "unknown_node"
    if _confirmed(player_data, char_id, node_id):
        return None
    node = nodes[node_id]
    if not _reaches(char, node):
        return "node_level_required"
    if node["frontNodeId"] and not _confirmed(player_data, char_id, node["frontNodeId"]):
        return "front_node_required"
    if node["unlockTaskId"]:
        task = node_mission(player_data, node["unlockTaskId"])
        if task is None or task[0] < 2 or task[1] < task[2]:
            return "node_task_incomplete"
    if _raises_trained_skill(player_data, char, inst_id, node_id):
        return "skill_specialization_training_pending"
    _write_nodes(player_data, char_id)
    _confirm(player_data, char_id, node_id)
    _apply(player_data, char, node_id)
    _confirm_held(player_data, char)
    _finish_missions(player_data, char_id)
    refresh_opening_missions(player_data)
    return None
