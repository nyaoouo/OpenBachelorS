from collections import Counter

from ..const.filepath import CHAR_PATCH_TABLE
from ..util.const_json_loader import const_json_loader
from ..medals.activity_battle import simple_token_count
from ..char_build.equipment import NON_OPERATOR_PROFESSIONS, battle_member_definition, opening_battle_stats


def _squad_professions(members, assist):
    if not isinstance(members, list):
        return Counter()
    # A support can identify the selected form directly. Count each underlying operator once.
    base_ids = {
        form: char_id
        for char_id, info in const_json_loader[CHAR_PATCH_TABLE]["infos"]
        for _, form in info["tmplIds"]
    }
    operators = {}
    for member in [*members, assist]:
        if not isinstance(member, dict):
            continue
        char_id = member.get("charId")
        if not isinstance(char_id, str):
            continue
        base_id = base_ids.get(char_id, char_id)
        form = member.get("currTmplId") or member.get("templateId") or member.get("currentTmpl") or char_id
        if base_id in operators or not isinstance(form, str) or base_ids.get(form, form) != base_id:
            continue
        definition = battle_member_definition(form)
        if definition is not None:
            operators[base_id] = definition["profession"]
    return Counter(operators.values())


def _operator_deployments(rows):
    if not isinstance(rows, list):
        return None
    deployments = Counter()
    for row in rows:
        key = row.get("Key") if isinstance(row, dict) else None
        if not isinstance(key, dict) or "counterType" not in key:
            return None
        counter = key["counterType"]
        if type(counter) is int:
            counter = {0: "SPAWN", 1: "DEAD", 2: "WITHDRAW"}.get(counter)
        if counter in ("DEAD", "WITHDRAW"):
            continue
        if counter != "SPAWN":
            return None
        char_id = key.get("charId")
        actor = battle_member_definition(char_id)
        amount = row.get("Value")
        if actor is None or type(amount) is not int or amount < 0:
            return None
        if actor["profession"] not in NON_OPERATOR_PROFESSIONS:
            deployments[char_id] += amount
    return deployments or None


def _has_deployment_cost(events, deployments, threshold):
    if not isinstance(events, dict) or deployments is None:
        return False
    for key, count in events.items():
        if not isinstance(key, str) or type(count) is not int or count <= 0:
            continue
        fields = key.split(",")
        if len(fields) != 4:
            continue
        category, char_id, attribute, cost = fields
        if (
            category != "ATTRIBUTE" or attribute != "COST" or deployments[char_id] <= 0
            or not cost.isascii() or not cost.isdecimal()
        ):
            continue
        try:
            paid_cost = int(cost)
        except ValueError:
            continue
        if paid_cost >= threshold:
            return True
    return False


def opening_crisis_comment_ids(rules, score, members, assist, summary):
    # Local interpretation of #5 (PRTS 涤墨作战, 圣所评喻): squad jobs include the selected
    # support, deployments count operator spawns. Missing counters never establish a low count.
    professions = _squad_professions(members, assist)
    stats = opening_battle_stats(summary)
    operator_spawns = _operator_deployments(stats.get("charStats"))
    deployments = None if operator_spawns is None else sum(operator_spawns.values())
    events = stats.get("extraBattleInfo")
    matched = []
    for comment_id, rule in sorted(rules, key=lambda item: item[1]["sortId"]):
        condition = rule["condition"]
        params = rule["paramList"].copy()
        if condition == "PassWithDimensionScoreMore":
            dimensions, threshold = params
            met = sum(score[int(index)] for index in dimensions.split(";")) >= int(threshold)
        elif condition == "PassWithSpecProf":
            profession, threshold = params
            met = professions[profession] >= int(threshold)
        elif condition == "PassWithDeployMore":
            met = deployments is not None and deployments >= int(params[0])
        elif condition == "PassWithDeployLess":
            met = deployments is not None and deployments < int(params[0])
        elif condition in ("PassWithEventLess", "PassWithEventMore") and isinstance(events, dict):
            token, threshold = params
            count = simple_token_count(events, token)
            if count is None:
                continue
            met = count <= int(threshold) if condition == "PassWithEventLess" else count >= int(threshold)
        elif condition == "PassWithAttrExistMore" and params[0] == "COST":
            met = _has_deployment_cost(events, operator_spawns, int(params[1]))
        else:
            continue
        if met:
            matched.append(comment_id)
    return matched
