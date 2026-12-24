from ..const.filepath import MEDAL_TABLE
from . import COUNTERS, MILESTONES
from .base import CounterInput
from ..util.const_json_loader import const_json_loader


def medal_expiration_type(definition, timestamp):
    for _, window in (definition["expireTimes"] or ()):
        if (window["start"] < 0 or window["start"] <= timestamp) and (window["end"] < 0 or timestamp < window["end"]):
            return window["type"]
    return None


def medal_in_window(definition, timestamp):
    # INIT, TEMP and PERM are exclusion intervals. An INIT interval precedes release.
    return definition["displayTime"] <= timestamp and medal_expiration_type(definition, timestamp) is None


def medal_counter_progress(player_data, template, params, counters, timestamp, chars=None):
    return COUNTERS.get(template).value(CounterInput(player_data, counters, timestamp, chars), params)


def medal_milestone_met(player_data, template, params, counters, timestamp):
    milestone = MILESTONES.get(template)
    if milestone is not None:
        return milestone.met(CounterInput(player_data, counters, timestamp), params)
    progress = medal_counter_progress(player_data, template, params, counters, timestamp)
    return progress is not None and progress[0] >= progress[1]


def has_earned_medal(medals, medal_id):
    if medal_id not in medals:
        return False
    record = medals[medal_id]
    return "fts" in record and record["fts"] > 0


def award_opening_medal(player_data, definition, timestamp, *, allow_outside_window=False):
    medals = player_data["medal"]["medals"]
    medal_id = definition["medalId"]
    if timestamp <= 0 or has_earned_medal(medals, medal_id):
        return False
    if not allow_outside_window and not medal_in_window(definition, timestamp):
        return False
    origin = definition["originMedal"]
    if origin and not has_earned_medal(medals, origin):
        return False
    if any(not has_earned_medal(medals, previous) for _, previous in (definition["preMedalIdList"] or ())):
        return False
    reward_time = -1 if definition["medalRewardGroup"] else timestamp
    medals[medal_id] = {"id": medal_id, "val": [], "fts": timestamp, "rts": reward_time}
    return True


def stage_medal_needs_timed_evidence(rule):
    # Dungeon stage states do not establish which event window contained the clear.
    return rule["template"] in {"PassStageSome", "PassStoryStageSome"} and any(
        window["type"] in {"TEMP", "PERM"} for _, window in (rule["expireTimes"] or ())
    )


def refresh_can_award(rule):
    """Whether refresh_opening_medals judges this row by its template, for the overview report."""
    template = rule["template"]
    return (
        (COUNTERS.get(template) is not None or MILESTONES.get(template) is not None)
        and not stage_medal_needs_timed_evidence(rule)
    )


def refresh_opening_medals(
    player_data, timestamp, counters=None, *, excluded_medal_ids=(), templates=None, changed_char_id=None,
):
    medals = player_data["medal"]["medals"]
    dependent_medals = []
    counters = counters or {}
    for _, rule in const_json_loader[MEDAL_TABLE]["medalList"]:
        template, medal_id = rule["template"], rule["medalId"]
        if templates is not None and template not in templates:
            continue
        if (
            COUNTERS.get(template) is None and MILESTONES.get(template) is None
            and not (template is None and rule["preMedalIdList"])
        ):
            continue
        if medal_id in excluded_medal_ids or has_earned_medal(medals, medal_id) or not medal_in_window(rule, timestamp):
            continue
        if stage_medal_needs_timed_evidence(rule):
            continue
        if changed_char_id is not None and template in {"GotChars", "CharPotential"}:
            if changed_char_id not in rule["unlockParam"][0].split(";"):
                continue
        if template is not None and not medal_milestone_met(
            player_data, template, rule["unlockParam"].copy(), counters, timestamp,
        ):
            continue
        if rule["originMedal"] or rule["preMedalIdList"]:
            dependent_medals.append(rule)
        else:
            award_opening_medal(player_data, rule, timestamp)

    # An event's set medal can precede its prerequisites in the table.
    while dependent_medals:
        remaining = [rule for rule in dependent_medals if not award_opening_medal(player_data, rule, timestamp)]
        if len(remaining) == len(dependent_medals):
            break
        dependent_medals = remaining


def set_opening_medal_progress(player_data, medal_id, current, target):
    medals = player_data["medal"]["medals"]
    if not 0 < current < target or has_earned_medal(medals, medal_id):
        return
    values = [[current, target]]
    if medal_id not in medals:
        medals[medal_id] = {"id": medal_id, "val": values, "fts": -1, "rts": -1}
    elif "val" not in medals[medal_id] or medals[medal_id]["val"].copy() != values:
        medals[medal_id]["val"] = values


def show_opening_medal_zero(player_data, medal_id, target):
    """Replace another channel's display value with 0/target on an unearned medal; no row is created."""
    medals = player_data["medal"]["medals"]
    values = [[0, target]]
    if medal_id in medals and not has_earned_medal(medals, medal_id) and (
        "val" not in medals[medal_id] or medals[medal_id]["val"].copy() != values
    ):
        medals[medal_id]["val"] = values


def refresh_opening_medal_progress(player_data, timestamp, counters, chars=None):
    medals = player_data["medal"]["medals"]
    for _, rule in const_json_loader[MEDAL_TABLE]["medalList"]:
        template, medal_id = rule["template"], rule["medalId"]
        if COUNTERS.get(template) is None or stage_medal_needs_timed_evidence(rule):
            continue
        if has_earned_medal(medals, medal_id) or not medal_in_window(rule, timestamp):
            continue
        progress = medal_counter_progress(
            player_data, template, rule["unlockParam"].copy(), counters, timestamp, chars,
        )
        if progress is not None:
            set_opening_medal_progress(player_data, medal_id, *progress)


def claim_opening_medal_reward(player_data, medal_id, group_id, timestamp):
    from ..mission.missions import grant_mission_reward

    medals = player_data["medal"]["medals"]
    if not isinstance(medal_id, str) or medal_id not in medals:
        return []
    earned = medals[medal_id]
    if earned["fts"] <= 0 or earned["rts"] > 0 or ("reward" in earned and earned["reward"]):
        return []

    definition = next(
        (rule for _, rule in const_json_loader[MEDAL_TABLE]["medalList"] if rule["medalId"] == medal_id),
        None,
    )
    if definition is None:
        return []
    group = next((row for _, row in (definition["medalRewardGroup"] or ()) if row["groupId"] == group_id), None)
    if group is None:
        return []

    items = []
    for _, reward in group["itemList"]:
        grant_mission_reward(player_data, reward, items)
    earned["reward"] = group_id
    earned["rts"] = timestamp
    return items
