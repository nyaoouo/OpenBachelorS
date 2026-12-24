from collections import Counter
from hashlib import sha1
from typing import NamedTuple

from ...features.permanent_side_story_medals.store import NAMESPACE
from ..activity_battle import TOTAL_TOKEN_TEMPLATE, simple_token_count
from ...char_build.equipment import battle_counter, opening_battle_stats
from ..base import BattleRule
from ._log import warn_once
from .enemy_kills import enemy_counters, valid_kills


ACTIVITY_KILLED_TEMPLATE = "ActivityKilledTotal"
STAGE_KILLED_TEMPLATE = "PassStageKilledTotal"
TILE_TEMPLATE = "ActivityHoldTaichi"
UNIT_TOTAL_TEMPLATE = "PassStageWithActiveTotal"
EVENT_TEMPLATE = "Act25SideSimpleEventAtLeast"
CUT_TEMPLATE = "ActivityCutTree"
CONFINEMENT_TEMPLATE = "ActivityConfinementTotal"
VERIFIED_TOKENS = frozenset({
    "xdturt_weak", "locate_in_magic_circuit", "eradio_fire", "burn_by_player", "char_get_equip", "summon_dragon",
    "ftprg_viewed", "character_deploy_sleep_tile", "cr_camera", "pckstp_manual_active", "trap_boxnma_killed",
    "use_xdmac", "character_balloon_manual_build", "rdrepairFixWoodrd", "gravity_change", "SENDAGPACK",
})
# The table names `act30sre_tr01`, which is no stage anywhere; the suite's own tutorial is `act30side_tr01`.
EXCLUDED_ALIASES = {"medal_activity_30side_09": {"act30sre_tr01": "act30side_tr01"}}


class Condition(NamedTuple):
    medal_id: str
    key: str
    kind: str
    subjects: frozenset
    only: frozenset | None
    exclude: frozenset
    min_state: int
    target: int

    def allows(self, stage_id):
        return stage_id in self.only if self.only is not None else stage_id not in self.exclude


def _key(kind, subjects, only, exclude, min_state):
    scope = ";".join(sorted(only)) if only is not None else "-" + ";".join(sorted(exclude))
    return f"{kind}:{';'.join(sorted(subjects))}:{sha1(f'{min_state}:{scope}'.encode()).hexdigest()[:10]}"


def _condition(suite, rule):
    params = rule["unlockParam"]
    params = params.copy() if params is not None else []
    medal_id, template = rule["medalId"], rule["template"]
    if template in (TOTAL_TOKEN_TEMPLATE, EVENT_TEMPLATE) and len(params) in (3, 4):
        activity_id, token, target, *scope = params
        aliases = EXCLUDED_ALIASES.get(medal_id, {})
        excluded = scope[0].split(";") if scope else ()
        exclude = frozenset(aliases.get(stage_id, stage_id) for stage_id in excluded)
        if activity_id not in suite.activity_ids or token not in VERIFIED_TOKENS or not target.isdigit():
            return None
        if not exclude <= suite.stage_ids:
            warn_once(
                f"Permanent rule {medal_id} skipped: excluded stages {sorted(exclude - suite.stage_ids)} "
                "are not stages of the suite"
            )
            return None
        subjects, only, min_state, kind = frozenset({token}), None, 0, "token"
    elif template == ACTIVITY_KILLED_TEMPLATE or template == STAGE_KILLED_TEMPLATE:
        by_activity = template == ACTIVITY_KILLED_TEMPLATE
        if len(params) != (3 if by_activity else 4):
            return None
        if by_activity:
            activity_id, enemies, target = params
            stars, only = "0", None
        else:
            stars, stages, enemies, target = params
            activity_id, only = None, frozenset(stages.split(";"))
        subjects = frozenset(enemies.split(";"))
        if activity_id is not None and activity_id not in suite.activity_ids:
            return None
        if not (stars.isdigit() and target.isdigit()):
            return None
        if not all(subject.startswith(("enemy_", "trap_")) for subject in subjects):
            warn_once(f"Permanent rule {medal_id} skipped: a listed subject is not an enemy or trap id")
            return None
        exclude, min_state, kind = frozenset(), int(stars), "kills"
    elif template == TILE_TEMPLATE:
        _, target = params
        subjects, kind = frozenset({"locate_on_tile_yinyang"}), "token"
        only, exclude, min_state = None, frozenset(), 0
    elif template == UNIT_TOTAL_TEMPLATE:
        stars, stages, unit, target = params
        subjects, kind = frozenset({f"SIMPLE,{unit},actived_bell"}), "unit"
        only, exclude, min_state = frozenset(stages.split(";")), frozenset(), int(stars)
    elif template in (CUT_TEMPLATE, CONFINEMENT_TEMPLATE):
        _, device, target = params
        if template == CUT_TEMPLATE:
            subjects, kind = frozenset({f"SIMPLE,{device},target_killed"}), "unit"
        else:
            # The client never writes its `prison` key, so casts of the prison's skill are what can be counted.
            subjects, kind = frozenset({device}), "skill"
        only, exclude, min_state = None, frozenset(), 0
    else:
        return None
    key = _key(kind, subjects, only, exclude, min_state)
    return Condition(medal_id, key, kind, subjects, only, exclude, min_state, int(target))


def _conditions(suite, rules):
    return [condition for rule in rules if (condition := _condition(suite, rule)) is not None]


def _stored(player_data, suite):
    return player_data.extra_save.save_obj.get(NAMESPACE, {}).get("scopedTotals", {}).get(suite.totals_key, {})


def _reported(condition, stats, kills):
    if condition.kind in ("token", "unit"):
        counters = stats.get("extraBattleInfo")
        if not isinstance(counters, dict):
            return 0
        subject, = condition.subjects
        if condition.kind == "token":
            return simple_token_count(counters, subject) or 0
        return counters.get(subject, 0)
    if condition.kind == "skill":
        device, = condition.subjects
        return battle_counter(stats, "skillTrigStats", charId=device, skillId="sktok_prison")
    return valid_kills(kills, stats.get("extraBattleInfo") or {}, condition.subjects)


def supported(suite, rules):
    return {condition.medal_id for condition in _conditions(suite, rules)}


def qualify(player_data, suite, rules, attempt, summary, timestamp):
    conditions = _conditions(suite, rules)
    if not conditions:
        return set()

    stats = opening_battle_stats(summary)
    kills = enemy_counters(summary)[0] or Counter()
    counting = {
        condition.key: condition for condition in conditions
        if condition.allows(attempt["stageId"]) and attempt["completeState"] >= condition.min_state
    }
    totals = _stored(player_data, suite)
    added = {key: count for key, condition in counting.items() if (count := _reported(condition, stats, kills))}
    if added:
        saved = player_data.extra_save.save_obj.setdefault(NAMESPACE, {}).setdefault("scopedTotals", {})
        totals = saved.setdefault(suite.totals_key, {})
        for key, count in added.items():
            totals[key] = totals.get(key, 0) + count
    return {condition.medal_id for condition in conditions if totals.get(condition.key, 0) >= condition.target}


def progress(player_data, suite, rules, timestamp):
    totals = _stored(player_data, suite)
    return {
        condition.medal_id: (totals.get(condition.key, 0), condition.target)
        for condition in _conditions(suite, rules)
    }


ENTRY = BattleRule(
    id="scoped_totals",
    keys=(
        TOTAL_TOKEN_TEMPLATE, ACTIVITY_KILLED_TEMPLATE, STAGE_KILLED_TEMPLATE, TILE_TEMPLATE, UNIT_TOTAL_TEMPLATE,
        EVENT_TEMPLATE, CUT_TEMPLATE, CONFINEMENT_TEMPLATE,
    ),
    supported=supported,
    qualify=qualify,
    progress=progress,
)
