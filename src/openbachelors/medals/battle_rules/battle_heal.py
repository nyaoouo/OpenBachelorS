from ...features.permanent_side_story_medals.store import NAMESPACE
from ...char_build.equipment import opening_battle_stats
from ..base import BattleRule


HEAL_TEMPLATE = "ActivityBattleHeal"


def _targets(suite, rules):
    targets = {}
    for rule in rules:
        activity_id, target = rule["unlockParam"].copy()
        if activity_id in suite.activity_ids:
            targets[rule["medalId"]] = int(target)
    return targets


def _healed(player_data, suite):
    return player_data.extra_save.save_obj.get(NAMESPACE, {}).get("healTotals", {}).get(suite.totals_key, 0)


def supported(suite, rules):
    return set(_targets(suite, rules))


def qualify(player_data, suite, rules, attempt, summary, timestamp):
    targets = _targets(suite, rules)
    # The client adds only the HP its own side's healing restored.
    healed = opening_battle_stats(summary).get("totalHeal")
    if targets and type(healed) in (int, float) and healed >= 1:
        saved = player_data.extra_save.save_obj.setdefault(NAMESPACE, {}).setdefault("healTotals", {})
        saved[suite.totals_key] = saved.get(suite.totals_key, 0) + int(healed)
    total = _healed(player_data, suite)
    return {medal_id for medal_id, target in targets.items() if total >= target}


def progress(player_data, suite, rules, timestamp):
    total = _healed(player_data, suite)
    return {medal_id: (total, target) for medal_id, target in _targets(suite, rules).items()}


ENTRY = BattleRule(
    id="battle_heal",
    keys=(HEAL_TEMPLATE,),
    supported=supported,
    qualify=qualify,
    progress=progress,
    every_run=True,
)
