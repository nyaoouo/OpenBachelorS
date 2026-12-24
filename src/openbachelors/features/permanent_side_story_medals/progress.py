from ...medals.award import (
    award_opening_medal,
    has_earned_medal,
    medal_counter_progress,
    medal_expiration_type,
)


def award_suite_medals(player_data, suite, qualifying_ids, timestamp):
    qualifying_ids = set(qualifying_ids)
    suite_ids = {rule["medalId"] for rule in suite.medals}
    earned = player_data["medal"]["medals"]
    pending = []
    for rule in suite.medals:
        medal_id = rule["medalId"]
        if has_earned_medal(earned, medal_id) or rule["displayTime"] > timestamp:
            continue
        if medal_expiration_type(rule, timestamp) == "INIT":
            continue
        if rule["template"] is None:
            prerequisites = {medal_id for _, medal_id in rule["preMedalIdList"] or ()}
            if not prerequisites or not prerequisites <= suite_ids:
                continue
        elif medal_id not in qualifying_ids:
            continue
        pending.append(rule)

    awarded = []
    # The suite can list its set medal or coating before the prerequisites earned in this call.
    while pending:
        remaining = []
        for rule in pending:
            if award_opening_medal(player_data, rule, timestamp, allow_outside_window=True):
                awarded.append(rule["medalId"])
            else:
                remaining.append(rule)
        if len(remaining) == len(pending):
            break
        pending = remaining
    return awarded


def stage_clear_rules(suite):
    """The pure-clear rules of the suite whose stages all belong to it."""
    # A clear stored under another chronicle does not establish this suite's condition.
    return [
        rule for rule in suite.medals
        if rule["template"] == "PassStageSome" and set(rule["unlockParam"][1].split(";")) <= suite.stage_ids
    ]


def award_stage_medals(player_data, suite, timestamp):
    qualifying_ids = []
    for rule in stage_clear_rules(suite):
        params = rule["unlockParam"].copy()
        current, target = medal_counter_progress(player_data, "PassStageSome", params, None, timestamp)
        if 0 < target <= current:
            qualifying_ids.append(rule["medalId"])
    return award_suite_medals(player_data, suite, qualifying_ids, timestamp)
