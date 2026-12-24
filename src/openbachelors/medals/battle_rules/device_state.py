from ...char_build.equipment import battle_counter, opening_battle_stats
from ..base import BattleRule
from ._levels import attempt_level_id, level_unchanged
from ._log import warn_once


CUT_TEMPLATE = "PassStageWithCutTree"
SURVIVED_TEMPLATE = "PassStageWithTrapSurvived"
SURVIVED_LESS_TEMPLATE = "PassStageWithTrapSurvivedLess"
LESS_DEPLOY_TEMPLATE = "PassStageWithLessDeploy"
TOWER_TEMPLATE = "PassStageWithTower"
MACHINE_TEMPLATE = "PassStageWithAtLeast"
REED_TEMPLATE = "PassStageWithReedResidue"
# The level an attempt must have started on where a missing key could award.
LEVELS = {
    "act12d0_08": "Activities/ACT12D0/level_act12d0_08",
    "act15d0_08": "Activities/ACT15D0/level_act15d0_08",
    "act15d0_ex01": "Activities/ACT15D0/level_act15d0_ex01",
    "act15d0_ex08": "Activities/ACT15D0/level_act15d0_ex08",
    "act16d5_10": "Activities/act16d5/level_act16d5_10",
    "act16d5_ex06": "Activities/act16d5/level_act16d5_ex06",
    "act23side_ex01": "Activities/act23side/level_act23side_ex01",
    "act23side_ex03": "Activities/act23side/level_act23side_ex03",
    "act26side_08": "Activities/act26side/level_act26side_08",
}
# What each event adds to one device, which is ours at the end when its sum is 1.
OWNER_EVENTS = {
    "neutral_to_ally": 1, "enemy_to_ally": 1, "ally_to_enemy": -1,
    "ally_default": 1, "ally": 1, "enemy": -1,
}


def _felled(stats, device):
    return stats["extraBattleInfo"].get(f"SIMPLE,{device},target_killed", 0)


def _survivors(stats, device):
    counters = stats["extraBattleInfo"]
    born = f"SIMPLE,{device},born"
    # A wooden road "born" is a hole; the listed stage starts with three, so the key is always logged.
    if device == "tile_woodrd" and born not in counters:
        return None
    return (
        counters.get(born, 0) - counters.get(f"SIMPLE,{device},killed", 0)
        - battle_counter(stats, "charStats", charId=device, counterType="WITHDRAW")
    )


def _deployments(stats, device):
    return battle_counter(stats, "charStats", charId=device, counterType="SPAWN")


def _owned(stats, device):
    sums = {}
    for key, value in stats["extraBattleInfo"].items():
        parts = key.split(",")
        if len(parts) == 4 and parts[:2] == ["DETAILED", device]:
            sums[parts[2]] = sums.get(parts[2], 0) + OWNER_EVENTS.get(parts[3], 0) * value
    return sum(total == 1 for total in sums.values())


def _reeds(stats, device):
    """Reed tiles that end unburnt (mode 0) or burnt out (mode 2)."""
    counters = stats["extraBattleInfo"]
    return counters.get(f"SIMPLE,{device},0", 0) + counters.get(f"SIMPLE,{device},2", 0)


COUNTS = {
    CUT_TEMPLATE: _felled,
    SURVIVED_TEMPLATE: _survivors,
    SURVIVED_LESS_TEMPLATE: _survivors,
    LESS_DEPLOY_TEMPLATE: _deployments,
    TOWER_TEMPLATE: _owned,
    MACHINE_TEMPLATE: _owned,
    REED_TEMPLATE: _reeds,
}


def _parameters(template, params):
    """(stars, stage id, device, whether the bound is a maximum, bound) of one rule."""
    if template == CUT_TEMPLATE:
        stars, stage_id, device, mode, bound = params
        return int(stars), stage_id, device, mode == "0", int(bound)
    if template == MACHINE_TEMPLATE:
        stars, stage_id, bound, device = params
    elif template == REED_TEMPLATE:
        stars, stage_id, bound = params
        device = "tile_reed_mode"
    else:
        stars, stage_id, device, bound = params
    if template == LESS_DEPLOY_TEMPLATE:
        # Strictly fewer than the parameter.
        return int(stars), stage_id, device, True, int(bound) - 1
    return int(stars), stage_id, device, template == SURVIVED_LESS_TEMPLATE, int(bound)


def _condition(rule):
    template, medal_id = rule["template"], rule["medalId"]
    stars, stage_id, device, at_most, bound = _parameters(template, rule["unlockParam"].copy())
    level_id = LEVELS.get(stage_id)
    if level_id is None and (at_most or template == SURVIVED_TEMPLATE):
        warn_once(f"Device rule {medal_id} reads {device} on {stage_id}, which was never verified; it never awards")
        return None
    if level_id and not level_unchanged(medal_id, stage_id, level_id):
        return None
    return stars, stage_id, level_id, device, at_most, bound


def supported(suite, rules):
    return {rule["medalId"] for rule in rules if _condition(rule)}


def qualify(player_data, suite, rules, attempt, summary, timestamp):
    stats = opening_battle_stats(summary)
    qualifying = set()
    for rule in rules:
        condition = _condition(rule)
        if condition is None:
            continue
        template = rule["template"]
        stars, stage_id, level_id, device, at_most, bound = condition
        if attempt["stageId"] != stage_id or attempt["completeState"] < stars:
            continue
        if level_id and attempt_level_id(attempt) != level_id:
            continue
        section, kind = ("charStats", list) if template == LESS_DEPLOY_TEMPLATE else ("extraBattleInfo", dict)
        if not isinstance(stats.get(section), kind):
            continue
        count = COUNTS[template](stats, device)
        if count is not None and (count <= bound if at_most else count >= bound):
            qualifying.add(rule["medalId"])
    return qualifying


ENTRY = BattleRule(
    id="device_state",
    keys=(
        CUT_TEMPLATE, SURVIVED_TEMPLATE, SURVIVED_LESS_TEMPLATE, LESS_DEPLOY_TEMPLATE, TOWER_TEMPLATE,
        MACHINE_TEMPLATE, REED_TEMPLATE,
    ),
    supported=supported,
    qualify=qualify,
)
