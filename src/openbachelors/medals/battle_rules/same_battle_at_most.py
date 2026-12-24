from ..activity_battle import AT_MOST_TOKEN_TEMPLATE
from ...char_build.equipment import opening_battle_stats
from ..base import BattleRule
from ._levels import attempt_level_id, level_unchanged
from ._log import warn_once


UNIT_COUNT_TEMPLATE = "PassStageWithSimpleCountLess"
DEAD_IN_TEMPLATE = "PassStageWithDeadInLess"
ACTIVE_TEMPLATE = "PassStageWithActiveLess"
BOSS_SHIELD_TEMPLATE = "PassStageWithoutBossShield"
ENEMY_ACTIVE_TEMPLATE = "PassStageWithEnemyActiveLess"
# stage: (level whose data holds a source of the counter, so that a missing key reads as 0, the counter)
STAGES = {
    "act12side_mo01": ("Activities/ACT12SIDE/level_act12side_mo01", "chock_withdraw"),
    "act14side_08": ("Activities/ACT14SIDE/level_act14side_08", "trigger"),
    "act16d5_ex08": ("Activities/act16d5/level_act16d5_ex08", "shield_broken"),
    "act16side_ex02": ("Activities/act16side/level_act16side_ex02", "ATTRIBUTE,enemy_1216_cansld_2,SP,"),
    "act18d0_08": ("Activities/act18d0/level_act18d0_08", "empgrd_instant_kill"),
    "act18d3_09": ("Activities/act18d3/level_act18d3_09", "actived_bell"),
    "act18d3_ex06": ("Activities/act18d3/level_act18d3_ex06", "actived_bell"),
    "act18d3_ex07": ("Activities/act18d3/level_act18d3_ex07", "actived_bell"),
    "act18side_08": ("Activities/act18side/level_act18side_08", "finish_when_enemy_white_crazy"),
    "act18side_ex07": ("Activities/act18side/level_act18side_ex07", "gameover_survive"),
    "act19side_08": ("Activities/act19side/level_act19side_08", "killed_by_geo_projectile"),
    "act22side_08": ("Activities/act22side/level_act22side_08", "locate_on_tile_mire"),
    "act22side_ex07": ("Activities/act22side/level_act22side_ex07", "locate_on_tile_mire"),
    "act23side_ex04": ("Activities/act23side/level_act23side_ex04", "land_highland"),
    "act26side_ex03": ("Activities/act26side/level_act26side_ex03", "ltstatBeDestroyed"),
    "act26side_ex07": ("Activities/act26side/level_act26side_ex07", "born"),
    "act28side_06": ("Activities/act28side/level_act28side_06", "egun_over_energy"),
    "act30side_06": ("Activities/act30side/level_act30side_06", "extingushi_winfire"),
    "act33side_ex07": ("Activities/act33side/level_act33side_ex07", "character_enter_rope_stun_state"),
    "act34side_08": ("Activities/act34side/level_act34side_08", "kill_with_phase2_skill2"),
    "act37side_ex05": ("Activities/act37side/level_act37side_ex05", "on_born"),
    "act40side_08": ("Activities/act40side/level_act40side_08", "prey"),
    "act41side_04": ("Activities/act41side/level_act41side_04", "fttree_born"),
    "act41side_08": ("Activities/act41side/level_act41side_08", "fthlgj_reborn"),
    "act43side_07": ("Activities/act43side/level_act43side_07", "crblt_boom"),
    "act47side_06": ("Activities/act47side/level_act47side_06", "killed_by_nstree"),
    "act47side_08": ("Activities/act47side/level_act47side_08", "killed_by_ray"),
    "act49side_10": ("Activities/act49side/level_act49side_10", "sui_part_sealed"),
    "act51side_05": ("Activities/act51side/level_act51side_05", "ubtower_warning"),
    "act51side_08": ("Activities/act51side/level_act51side_08", "ubprison_lock_character"),
    "act52side_08": ("Activities/act52side/level_act52side_08", "boss_fireboom"),
}
# The parameters name no entity, and other devices log `born` too.
STAGE_UNITS = {"act26side_ex07": frozenset({"tile_woodrd"})}


def _parameters(template, params):
    """(stars, stage id, counter, listed units or None, bound) of one at-most rule."""
    units = None
    if template == AT_MOST_TOKEN_TEMPLATE:
        stars, stage_id, token, bound = params
        units = STAGE_UNITS.get(stage_id)
    elif template == UNIT_COUNT_TEMPLATE:
        stars, stage_id, listed, token, bound = params
        units = frozenset(unit.strip() for unit in listed.split(";"))
    elif template == DEAD_IN_TEMPLATE:
        stars, stage_id, bound = params
        token = "empgrd_instant_kill"
    elif template == ACTIVE_TEMPLATE:
        stars, stage_id, unit, bound = params
        token, units = "actived_bell", frozenset({unit})
    elif template == BOSS_SHIELD_TEMPLATE:
        stars, stage_id = params
        token, bound = "shield_broken", 0
    else:
        stars, stage_id, enemy, _, bound = params
        # A key prefix: the client appends the changed SP value to the key.
        token = f"ATTRIBUTE,{enemy},SP,"
    return stars, stage_id, token, units, bound


def _condition(rule):
    stars, stage_id, token, units, bound = _parameters(rule["template"], rule["unlockParam"].copy())
    medal_id = rule["medalId"]
    level_id, verified = STAGES.get(stage_id, (None, None))
    if token != verified:
        warn_once(f"At-most rule {medal_id} reads {token} on {stage_id}, which was never verified; it never awards")
        return None
    if not level_unchanged(medal_id, stage_id, level_id):
        return None
    return int(stars), stage_id, level_id, token, units, int(bound)


def supported(suite, rules):
    return {rule["medalId"] for rule in rules if _condition(rule)}


def _count(counters, token, units):
    if token.startswith("ATTRIBUTE,"):
        return sum(value for key, value in counters.items() if key.startswith(token))
    return sum(
        value for key, value in counters.items()
        if len(parts := key.split(",")) == 3 and parts[0] == "SIMPLE" and parts[2] == token
        and (units is None or parts[1] in units)
    )


def qualify(player_data, suite, rules, attempt, summary, timestamp):
    counters = opening_battle_stats(summary).get("extraBattleInfo")
    if not isinstance(counters, dict):
        return set()
    qualifying = set()
    for rule in rules:
        condition = _condition(rule)
        if condition is None:
            continue
        stars, stage_id, level_id, token, units, bound = condition
        if attempt["stageId"] != stage_id or attempt["completeState"] < stars:
            continue
        if attempt_level_id(attempt) == level_id and _count(counters, token, units) <= bound:
            qualifying.add(rule["medalId"])
    return qualifying


ENTRY = BattleRule(
    id="same_battle_at_most",
    keys=(
        AT_MOST_TOKEN_TEMPLATE, UNIT_COUNT_TEMPLATE, DEAD_IN_TEMPLATE, ACTIVE_TEMPLATE, BOSS_SHIELD_TEMPLATE,
        ENEMY_ACTIVE_TEMPLATE,
    ),
    supported=supported,
    qualify=qualify,
)
