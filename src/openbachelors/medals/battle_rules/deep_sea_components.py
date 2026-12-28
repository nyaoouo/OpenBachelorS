"""PassStageWithTechTree (act17side 愚人号): battles judged by the deepSea techs equipped at their start."""
from functools import cache

from ...features.permanent_side_story_medals.catalog import permanent_medal_catalog
from ...features.permanent_side_story_medals.store import NAMESPACE
from ...stages.deep_sea import GROUP_ID, TECH_ACTIVED, deep_sea_tables
from ..base import BattleRule


TEMPLATE = "PassStageWithTechTree"
SNAPSHOT = "deepseaTechs"


def _params(rule):
    stars, stage_id, tech_ids, limit = rule["unlockParam"].copy()
    return int(stars), stage_id, frozenset(tech_ids.split(";")), int(limit)


@cache
def _component_stages():
    suite = permanent_medal_catalog().get(GROUP_ID)
    rules = [rule for rule in suite.medals if rule["template"] == TEMPLATE] if suite is not None else []
    return frozenset(_params(rule)[1] for rule in rules)


def _carried(player_data):
    if "deepSea" not in player_data:
        return None
    techs = player_data["deepSea"].copy().get("techTrees")
    if techs is None:
        return None
    branch_tech = deep_sea_tables()["branch_tech"]
    return sorted(
        tech_id for tech_id, row in techs.items()
        if row.get("state") == TECH_ACTIVED and branch_tech.get(row.get("branch")) == tech_id
    )


def capture(player_data, attempt, request):
    """Store the equipped techs of an accepted new manual battle; replays and probes get no snapshot."""
    from ...activities.act17side import ACTIVITY_IDS

    opened = attempt.get("openedRetro")
    is_replay = request.get("isReplay")
    if type(is_replay) is not int or is_replay != 0:
        return
    if attempt.get("sideStoryActivityId") in ACTIVITY_IDS:
        rules = deep_sea_tables(attempt["sideStoryActivityId"])["rules"]
        if attempt["stageId"] not in _component_stages() and not any(
            rule[0] == "techs" and rule[1] == attempt["stageId"] for rule in rules.values()
        ):
            return
    elif opened is None or opened["retroId"] != GROUP_ID or attempt["stageId"] not in _component_stages():
        return
    carried = _carried(player_data)
    if carried is not None:
        attempt.setdefault(NAMESPACE, {})[SNAPSHOT] = carried


def supported(suite, rules):
    return {rule["medalId"] for rule in rules}


def carried_at_start(attempt):
    return attempt.get(NAMESPACE, {}).get(SNAPSHOT)


def qualify(player_data, suite, rules, attempt, summary, timestamp):
    snapshot = carried_at_start(attempt)
    if snapshot is None:
        return set()
    qualified = set()
    for rule in rules:
        stars, stage_id, tech_ids, limit = _params(rule)
        if (
            stage_id == attempt["stageId"] and attempt["completeState"] >= stars
            and len(tech_ids & set(snapshot)) <= limit
        ):
            qualified.add(rule["medalId"])
    return qualified


ENTRY = BattleRule(
    id="deep_sea_components",
    keys=(TEMPLATE,),
    supported=supported,
    qualify=qualify,
    battle_started=capture,
)
