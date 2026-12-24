"""What the battle conditions make of one suite's medals; `medals.BATTLE_RULES` lists the families."""
from .. import BATTLE_RULES


# The caller passes only accepted, non-practice attempts.
def _family_rules(suite):
    for family in BATTLE_RULES:
        rules = [rule for rule in suite.medals if rule["template"] in family.keys]
        if rules:
            yield family, rules


def supported_medals(suite):
    """The ids of the suite's medals that a battle can award."""
    return {medal_id for family, rules in _family_rules(suite) for medal_id in family.supported(suite, rules)}


def qualifying_medals(player_data, suite, attempt, summary, timestamp):
    qualifying = set()
    for family, rules in _family_rules(suite):
        qualifying |= family.qualify(player_data, suite, rules, attempt, summary, timestamp)
    return qualifying


def progress_values(player_data, suite, timestamp):
    values = {}
    for family, rules in _family_rules(suite):
        if family.progress is not None:
            values.update(family.progress(player_data, suite, rules, timestamp))
    return values
