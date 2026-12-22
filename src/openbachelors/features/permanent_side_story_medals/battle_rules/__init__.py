from . import deepsea_components, device_state, enemy_kills, same_battle_at_most, same_battle_positive, scoped_totals


# One module per template family; the caller passes only accepted, non-practice attempts.
MODULES = (
    scoped_totals,
    same_battle_positive,
    enemy_kills,
    deepsea_components,
    same_battle_at_most,
    device_state,
)


def _module_rules(suite):
    for module in MODULES:
        rules = [rule for rule in suite.medals if rule["template"] in module.TEMPLATES]
        if rules:
            yield module, rules


def supported_medals(suite):
    """The ids of the suite's medals that a battle can award."""
    return {medal_id for module, rules in _module_rules(suite) for medal_id in module.supported(suite, rules)}


def qualifying_medals(player_data, suite, attempt, summary, timestamp):
    qualifying = set()
    for module, rules in _module_rules(suite):
        qualifying |= module.qualify(player_data, suite, rules, attempt, summary, timestamp)
    return qualifying


def progress_values(player_data, suite, timestamp):
    values = {}
    for module, rules in _module_rules(suite):
        values.update(module.progress(player_data, suite, rules, timestamp))
    return values
