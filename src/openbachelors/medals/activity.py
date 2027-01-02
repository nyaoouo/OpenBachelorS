from ..const.filepath import ACTIVITY_TABLE, MEDAL_TABLE, STAGE_TABLE
from ..util.const_json_loader import const_json_loader
from ..side_story.local_reopen import local_reopen_ids, local_reopen_record
from ..side_story.records import RECORDS
from .award import (
    award_opening_medal,
    has_earned_medal,
    medal_expiration_type,
    medal_in_window,
    set_opening_medal_progress,
)
from ..side_story.events import (
    ACTIVITY_ID,
    RETRO_STAGE_FIRST_COMPLETES,
    activity_missions,
    live_side_stories,
    open_side_story_ids,
    side_story_battle_activity,
    side_story_stage_activity,
    side_story_reward_window,
    side_story_rewards_open,
    side_story_stage_is_open,
    side_story_token_id,
    transferred_battle,
)
from ..side_story.reopen import json_field, live_reruns, rerun_basic, side_story_basic
from ..resource.stock_base import log_unsupported


PROGRESS_KEY = "opening_side_story_medal_progress"
# Events with hidden medals only: a record says so itself, for the rest the table does.
HISTORICAL_MEDAL_ACTIVITIES = set(local_reopen_ids(medals="hidden")) | {
    activity_id for activity_id, row in const_json_loader[ACTIVITY_TABLE]["basicInfo"]
    if activity_id not in local_reopen_ids()
    and not json_field(row, "medalGroupId") and json_field(row, "ungroupedMedalIds")
}
OWNED_TEMPLATES = {"GotCharsBeforeTime", "ActivityCoinCost", "PassStageSome", "MissionCompleteSome"}
BATTLE_TEMPLATES = {
    "PassStageSome", "TotalSimpleTokenCount", "PassStageWithSimpleTokenCountMore", "PassStageWithSimpleTokenCountLess",
}


def _activity_basic(activity_id):
    basic = side_story_basic(activity_id)
    return basic if basic is not None else rerun_basic(activity_id)


def medal_activity_basic(activity_id):
    """The event's row when its medals are the table's group; hidden medals have their own path."""
    if activity_id in HISTORICAL_MEDAL_ACTIVITIES:
        return None
    return _activity_basic(activity_id)


def medal_activities(timestamp):
    if type(timestamp) is not int:
        return ()
    opened = (key for key in open_side_story_ids() if side_story_rewards_open(timestamp, key))
    return tuple(dict.fromkeys((*live_reruns(timestamp), *opened)))


def _in_reward_window(window, timestamp):
    return window is not None and type(timestamp) is int and window[0] <= timestamp <= window[1]


def _progress(player_data, activity, *, create=False):
    extra = player_data.extra_save.save_obj
    # A verified reopening extends the existing activity rather than resetting its progress.
    activity_id = activity["id"]
    window_id = str(activity["startTime"])
    if create:
        return extra.setdefault(PROGRESS_KEY, {}).setdefault(activity_id, {}).setdefault(window_id, {})
    return extra.get(PROGRESS_KEY, {}).get(activity_id, {}).get(window_id, {})


def _track_earliest(progress, key, entry_id, timestamp):
    entries = progress.setdefault(key, {})
    entries[entry_id] = min(timestamp, entries.get(entry_id, timestamp))


def record_opening_side_story_medal_claim(player_data, mission_id, timestamp, *, activity_id):
    activity = medal_activity_basic(activity_id)
    if activity is not None and _in_reward_window(side_story_reward_window(activity_id), timestamp):
        _track_earliest(_progress(player_data, activity, create=True), "claims", mission_id, timestamp)


def record_opening_side_story_medal_spend(player_data, amount, timestamp, *, activity_id):
    activity = medal_activity_basic(activity_id)
    if amount > 0 and activity is not None and _in_reward_window(side_story_reward_window(activity_id), timestamp):
        progress = _progress(player_data, activity, create=True)
        spent = progress.setdefault("spend", {"count": 0, "ts": 0})
        spent["count"] += amount
        spent["ts"] = max(spent["ts"], timestamp)


def _battle_reward_window(activity, attempt, timestamp, *, practice_counts=False):
    stage_id = attempt["stageId"]
    if (attempt["practice"] and not practice_counts) or side_story_battle_activity(attempt) != activity["id"]:
        return None
    original_end = activity["endTime"]
    battle_end = attempt.get("sideStoryBattleEnd", original_end)
    if type(battle_end) is not int or battle_end < original_end:
        return None

    # Settlement already uses the approved window captured by the server at battle start.
    reward_tail = activity["rewardEndTime"] - original_end
    reward_window = activity["startTime"], battle_end + reward_tail
    started_at = attempt.get("stageConfigTs")
    if not (
        _in_reward_window(reward_window, started_at)
        and _in_reward_window(reward_window, timestamp)
        and started_at <= timestamp
    ):
        return None

    record = RECORDS.get(activity["id"])
    if record is not None and record.level_tables:
        config = const_json_loader[ACTIVITY_TABLE]["activity"][activity["type"]][activity["id"]]
        if started_at <= battle_end and any(stage_id in config[table] for table in record.level_tables):
            return reward_window
        return None
    stages = const_json_loader[STAGE_TABLE]["stages"]
    if stage_id in stages and (
        transferred_battle(attempt) or side_story_stage_is_open(stages[stage_id], started_at, battle_end=battle_end)
    ):
        return reward_window


def side_story_medal_battle_in_window(attempt, timestamp, *, practice_counts=False):
    activity = medal_activity_basic(side_story_battle_activity(attempt))
    return (
        activity is not None
        and _battle_reward_window(activity, attempt, timestamp, practice_counts=practice_counts) is not None
    )


def _track_two_star_clear(player_data, activity, stage_id, timestamp):
    """Keep a clear short of three stars where one of the activity's stage rows accepts it."""
    if any(
        rule["template"] == "PassStageSome" and rule["unlockParam"][0] == "2"
        and stage_id in rule["unlockParam"][1].split(";")
        for rule in _side_story_rules(activity)
    ):
        _track_earliest(_progress(player_data, activity, create=True), "passed", stage_id, timestamp)


def record_opening_side_story_medal_clear(player_data, attempt, timestamp):
    activity_id = side_story_battle_activity(attempt)
    activity = _activity_basic(activity_id)
    if activity is None or attempt["completeState"] < 2:
        return
    window = _battle_reward_window(activity, attempt, timestamp)
    if window is None:
        return
    if attempt["completeState"] == 2:
        _track_two_star_clear(player_data, activity, attempt["stageId"], timestamp)
        return
    if activity_id not in HISTORICAL_MEDAL_ACTIVITIES:
        progress = _progress(player_data, activity, create=True)
        _track_earliest(progress, "threeStar", attempt["stageId"], timestamp)
        return
    rule = _historical_medal_rule(activity_id, "02", "PassStageSome")
    if rule is None:
        return
    params = rule["unlockParam"].copy()
    minimum, stages = params[:2]
    if minimum != "3" or attempt["stageId"] not in stages.split(";"):
        return
    progress = _progress(player_data, activity, create=True)
    _track_earliest(progress, "threeStar", attempt["stageId"], timestamp)
    achieved_at = achievement_time(player_data, "PassStageSome", params, progress, activity, window)
    if achieved_at is not None and achieved_at <= timestamp:
        _award_side_story_medal(player_data, rule, achieved_at, activity, window)


def _historical_medal_rule(activity_id, suffix, template):
    if activity_id in HISTORICAL_MEDAL_ACTIVITIES:
        medal_id = f"medal_hidden_{activity_id[3:]}_{suffix}"
        activity = _activity_basic(activity_id)
        configured = {value for _, value in json_field(activity, "ungroupedMedalIds") or ()}
        return next((rule for rule in _medal_rows(configured | {medal_id}) if rule["template"] == template), None)


def award_historical_shop_medal(player_data, activity_id, item_id, timestamp, medal_id=None):
    if medal_id is None:
        rule = _historical_medal_rule(activity_id, "02", "GotItemBeforeTime")
    else:
        rule = next((
            row for _, row in const_json_loader[MEDAL_TABLE]["medalList"]
            if row["medalId"] == medal_id and row["template"] == "GotItemBeforeTime" and row["unlockParam"][0] == "1"
        ), None)
    if rule is None or rule["unlockParam"][1] != item_id:
        return
    activity = _activity_basic(activity_id)
    window = side_story_reward_window(activity_id)
    cutoff = int(rule["unlockParam"][2])
    if window and timestamp <= window[1] - max(0, activity["rewardEndTime"] - cutoff):
        _award_side_story_medal(player_data, rule, timestamp, activity, window)


def refresh_historical_side_story_operator_medal(player_data, timestamp, *, gained_char_id=None):
    for activity_id in live_side_stories(timestamp):
        _refresh_operator_medal(player_data, activity_id, timestamp, gained_char_id)


def _refresh_operator_medal(player_data, activity_id, timestamp, gained_char_id):
    rule = _historical_medal_rule(activity_id, "01", "GotCharsBeforeTime")
    if rule is None or has_earned_medal(player_data["medal"]["medals"], rule["medalId"]):
        return
    window = side_story_reward_window(activity_id)
    if not _in_reward_window(window, timestamp):
        return
    activity = _activity_basic(activity_id)
    operators, cutoff = rule["unlockParam"].copy()
    required = set(operators.split(";"))
    # Some tables encode the exclusive deadline as the second after the reward window.
    deadline = window[1] - max(0, activity["rewardEndTime"] - int(cutoff))
    if gained_char_id in required and timestamp <= deadline:
        progress = _progress(player_data, activity, create=True)
        _track_earliest(progress, "operators", gained_char_id, timestamp)
    gained = {
        char_id: at for char_id, at in _progress(player_data, activity).get("operators", {}).items()
        if char_id in required and _in_reward_window(window, at) and at <= min(timestamp, deadline)
    }
    original_window = activity["startTime"], activity["rewardEndTime"]
    for _, char in player_data["troop"]["chars"]:
        char_id = char["charId"]
        if char_id not in required or char_id in gained or "gainTime" not in char:
            continue
        gained_at = char["gainTime"]
        if (
            _in_reward_window(original_window, gained_at) and gained_at <= min(timestamp, deadline)
            and medal_in_window(rule, gained_at)
        ):
            gained[char_id] = gained_at
    if required <= gained.keys():
        _award_side_story_medal(player_data, rule, max(gained.values()), activity, window)


_medal_cache = (None, {}, {})


def _medal_index():
    """(group id -> medal ids, medal id -> (table position, row)) of the medal table, built once per table object."""
    global _medal_cache
    table = const_json_loader[MEDAL_TABLE]
    source, groups, rows = _medal_cache
    if source is not table.json_obj:
        groups = {
            group["groupId"]: frozenset(medal_id for _, medal_id in group["medalId"])
            for _, group in table["medalTypeData"]["activityMedal"]["groupData"]
        }
        rows = {row["medalId"]: (position, row) for position, row in table["medalList"]}
        _medal_cache = (table.json_obj, groups, rows)
    return groups, rows


def _medal_rows(ids):
    """The rows of these medals, in table order."""
    rows = _medal_index()[1]
    return [row for _, row in sorted((rows[key] for key in ids if key in rows), key=lambda entry: entry[0])]


def _side_story_base_medal_ids(activity):
    return _medal_index()[0].get(activity["medalGroupId"], frozenset())


def _side_story_rules(activity):
    return _medal_rows(_side_story_base_medal_ids(activity))


def _completion_time(ids, target, evidence):
    if target <= 0:
        return None
    times = sorted(evidence[key] for key in set(ids.split(";")) if key in evidence)
    if len(times) >= target:
        return times[target - 1]


def _rerun_gift_claim_time(progress, activity, char_id):
    """Earliest recorded claim of the rerun's own mission that gifts char_id; None for an original."""
    if not _is_rerun(activity):
        return None
    claims = progress.get("claims", {})
    times = [
        claims[row["id"]] for row in activity_missions(activity["id"]).values()
        if row["id"] in claims
        and any(reward["type"] == "CHAR" and reward["id"] == char_id for _, reward in row["rewards"])
    ]
    return min(times, default=None)


def _is_rerun(activity):
    return json_field(activity, "isReplicate") is True


def names_activity(activity_id, activity):
    """Whether a rule's activity id means this activity: its own, or another of its medal group."""
    basic = const_json_loader[ACTIVITY_TABLE]["basicInfo"]
    return activity_id in basic and basic[activity_id]["medalGroupId"] == activity["medalGroupId"]


def _cleared_stages(progress, minimum):
    """stage id -> time of the recorded clears that reach a stage row's minimum of "2" or "3" stars."""
    three_star = progress.get("threeStar", {})
    return three_star if minimum == "3" else {**progress.get("passed", {}), **three_star}


def achievement_time(player_data, template, params, progress, activity, reward_window, *, backfill_at=None):
    if template == "GotCharsBeforeTime":
        char_id, cutoff = params
        deadline = int(cutoff)
        if reward_window is not None:
            # A reopened window carries the cutoff with it.
            deadline = reward_window[1] - max(0, activity["rewardEndTime"] - deadline)
        for _, char in player_data["troop"]["chars"]:
            if char["charId"] == char_id:
                gained_at = char["gainTime"] if "gainTime" in char else None
                if backfill_at is not None:
                    return gained_at if type(gained_at) is int and 0 < gained_at <= backfill_at else backfill_at
                if _in_reward_window(reward_window, gained_at) and gained_at <= deadline:
                    return gained_at
        claimed_at = _rerun_gift_claim_time(progress, activity, char_id)
        if _in_reward_window(reward_window, claimed_at) and claimed_at <= deadline:
            return claimed_at
        return None

    if template == "ActivityCoinCost":
        act_id, token_id, target = params
        spend = progress.get("spend")
        matches = names_activity(act_id, activity) and token_id == side_story_token_id(activity["id"])
        if matches and spend and spend["count"] >= int(target):
            return spend["ts"]
        return None

    if template == "MissionCompleteSome":
        mission_ids, target = params
        return _completion_time(mission_ids, int(target), progress.get("claims", {}))

    minimum, stage_ids = params[:2]
    if minimum in ("2", "3"):
        target = int(params[2]) if len(params) > 2 else len(set(stage_ids.split(";")))
        return _completion_time(stage_ids, target, _cleared_stages(progress, minimum))


def _side_story_medal_reopened(rule, timestamp, activity):
    return (
        activity["rewardEndTime"] < timestamp
        and rule["displayTime"] <= timestamp
        and medal_expiration_type(rule, timestamp) == "TEMP"
    )


def reopened_rule(rule, timestamp, activity, reward_window):
    """True for a rule of a recorded event whose reopened reward window outlasts the table's."""
    return (
        local_reopen_record(activity["id"]) is not None and reward_window is not None
        and reward_window[1] > activity["rewardEndTime"] and rule["displayTime"] <= timestamp
        and medal_expiration_type(rule, timestamp) in (None, "TEMP", "PERM")
    )


def _award_side_story_medal(player_data, rule, timestamp, activity, reward_window):
    if not _in_reward_window(reward_window, timestamp):
        return False
    if activity["id"] in HISTORICAL_MEDAL_ACTIVITIES:
        reopened = (
            reward_window[1] > activity["rewardEndTime"] and rule["displayTime"] <= timestamp
            and medal_expiration_type(rule, timestamp) == "PERM"
        )
    else:
        reopened = _side_story_medal_reopened(rule, timestamp, activity) or reopened_rule(
            rule, timestamp, activity, reward_window,
        )
    return award_opening_medal(player_data, rule, timestamp, allow_outside_window=reopened)


def award_opening_side_story_medal(player_data, rule, timestamp, *, activity_id, attempt=None, practice_counts=False):
    activity = _activity_basic(activity_id)
    if activity is None:
        return False
    if activity_id in HISTORICAL_MEDAL_ACTIVITIES:
        ids = {medal_id for _, medal_id in json_field(activity, "ungroupedMedalIds") or ()}
    else:
        ids = _side_story_base_medal_ids(activity)
    if rule["medalId"] not in ids and rule["originMedal"] not in ids:
        return False

    if attempt is None:
        reward_window = side_story_reward_window(activity_id)
    else:
        reward_window = _battle_reward_window(activity, attempt, timestamp, practice_counts=practice_counts)

    awarded = _award_side_story_medal(player_data, rule, timestamp, activity, reward_window)
    if awarded:
        for aggregate in _side_story_rules(activity):
            if aggregate["template"] is None and aggregate["preMedalIdList"]:
                _award_side_story_medal(player_data, aggregate, timestamp, activity, reward_window)
    return awarded


def _report_unsupported_medals(activity, rules):
    from .event_suite import supported_event_medals
    from .activity_battle import TOTAL_TOKEN_TEMPLATE, is_activity_total
    from ..activities import SIDE_STORIES

    supported = OWNED_TEMPLATES | BATTLE_TEMPLATES - {TOTAL_TOKEN_TEMPLATE}
    if (play := SIDE_STORIES.get(activity["id"])) is not None and play.medal_templates:
        supported |= play.medal_templates
    shared = supported_event_medals(activity)
    if (not rules and activity["medalGroupId"]) or any(
        not (
            rule["template"] in supported or is_activity_total(rule) or rule["medalId"] in shared
            or (rule["template"] is None and rule["preMedalIdList"])
        )
        for rule in rules
    ):
        log_unsupported(f"activity-medal:{activity['id']}", "当前活动奖章含不支持的条件。")


def _backfill_rerun_progress(player_data, activity, timestamp):
    """Derive a live rerun's earlier progress from the profile, once per window."""
    if "backfilled" in _progress(player_data, activity):
        return
    _retain_migrated_progress(player_data, activity, timestamp, _legacy_progress(player_data, activity, timestamp))
    _progress(player_data, activity, create=True)["backfilled"] = timestamp


def _refresh_activity_medals(player_data, activity, timestamp):
    activity_id = activity["id"]
    side_story_rules = _side_story_rules(activity)
    _report_unsupported_medals(activity, side_story_rules)
    if _is_rerun(activity):
        _backfill_rerun_progress(player_data, activity, timestamp)
    progress = _progress(player_data, activity)
    reward_window = side_story_reward_window(activity_id)
    rules = [rule for rule in side_story_rules if rule["template"] in OWNED_TEMPLATES]
    aggregates = [rule for rule in side_story_rules if rule["template"] is None and rule["preMedalIdList"]]
    medals = player_data["medal"]["medals"]
    for rule in rules:
        if has_earned_medal(medals, rule["medalId"]) or (
            medal_expiration_type(rule, timestamp) == "PERM"
            and not reopened_rule(rule, timestamp, activity, reward_window)
        ):
            continue
        achieved_at = achievement_time(
            player_data, rule["template"], rule["unlockParam"].copy(), progress, activity, reward_window,
        )
        if achieved_at is not None and achieved_at <= timestamp:
            _award_side_story_medal(player_data, rule, achieved_at, activity, reward_window)
    for rule in aggregates:
        _award_side_story_medal(player_data, rule, timestamp, activity, reward_window)
    return {rule["medalId"] for rule in (*rules, *aggregates)}


def refresh_opening_activity_medals(player_data, timestamp):
    from ..modes.season_choice import MODES

    for judge in MODES.hooks("judge_medals"):
        judge(player_data, timestamp)
    refresh_historical_side_story_operator_medal(player_data, timestamp)
    excluded = set()
    for activity_id in medal_activities(timestamp):
        activity = medal_activity_basic(activity_id)
        if activity is not None:
            excluded |= _refresh_activity_medals(player_data, activity, timestamp)
    return excluded


def _publish_activity_progress(player_data, activity, timestamp):
    from .event_suite import publish_event_progress

    activity_id = activity["id"]
    reward_window = side_story_reward_window(activity_id)
    if not _in_reward_window(reward_window, timestamp):
        return
    if _is_rerun(activity):
        _backfill_rerun_progress(player_data, activity, timestamp)
    progress = _progress(player_data, activity)
    for rule in _side_story_rules(activity):
        if not (
            medal_in_window(rule, timestamp) or _side_story_medal_reopened(rule, timestamp, activity)
            or reopened_rule(rule, timestamp, activity, reward_window)
        ):
            continue
        template = rule["template"]
        params = rule["unlockParam"].copy()
        if template == "ActivityCoinCost":
            act_id, token, target = params
            if not names_activity(act_id, activity) or token != side_story_token_id(activity_id):
                continue
            current = progress.get("spend", {}).get("count", 0)
        elif template == "MissionCompleteSome":
            missions, target = params
            current = len(set(missions.split(";")) & progress.get("claims", {}).keys())
        elif template == "PassStageSome" and params[0] in ("2", "3"):
            stages = set(params[1].split(";"))
            target = params[2] if len(params) > 2 else len(stages)
            current = len(stages & _cleared_stages(progress, params[0]).keys())
        else:
            continue
        set_opening_medal_progress(player_data, rule["medalId"], current, int(target))
    _publish_token_total_progress(player_data, activity, timestamp)
    publish_event_progress(player_data, activity, timestamp)


def _publish_token_total_progress(player_data, activity, timestamp):
    from .activity_battle import (
        BATTLE_TOKEN_PROGRESS, TOTAL_TOKEN_TEMPLATE, battle_medal_rules, publish_counter_progress,
    )

    totals = player_data.extra_save.save_obj.get(BATTLE_TOKEN_PROGRESS, {}).get(activity["id"], {})
    totals = totals.get(str(activity["startTime"]), {})
    for rule in battle_medal_rules(activity, {TOTAL_TOKEN_TEMPLATE}):
        params = rule["unlockParam"].copy()
        if names_activity(params[0], activity):
            publish_counter_progress(player_data, activity, rule, timestamp, totals.get(params[1], 0), int(params[2]))


def refresh_opening_activity_medal_progress(player_data, timestamp):
    for activity_id in medal_activities(timestamp):
        activity = medal_activity_basic(activity_id)
        if activity is not None:
            _publish_activity_progress(player_data, activity, timestamp)


def _legacy_progress(player_data, activity, timestamp):
    progress = {}
    shop_id = activity["templateShopId"]
    if "tshop" in player_data and player_data["tshop"] is not None and shop_id in player_data["tshop"]:
        wallet = player_data["tshop"][shop_id]
        if wallet is not None and "coinUsed" in wallet and type(wallet["coinUsed"]) is int and wallet["coinUsed"] > 0:
            progress["spend"] = {"count": wallet["coinUsed"], "ts": timestamp}

    stages = const_json_loader[STAGE_TABLE]["stages"]
    retro_first_completes = player_data.extra_save.save_obj.get(RETRO_STAGE_FIRST_COMPLETES, {})
    progress["threeStar"] = {
        stage_id: timestamp
        for stage_id, row in player_data["dungeon"]["stages"]
        if stage_id not in retro_first_completes and stage_id in stages and row["state"] >= 3
        and side_story_stage_activity(stage_id) == activity["id"]
    }

    missions = player_data["mission"]["missions"]
    if "ACTIVITY" in missions:
        valid_ids = activity_missions(activity["id"])
        progress["claims"] = {
            mission_id: timestamp for mission_id, row in missions["ACTIVITY"]
            if mission_id in valid_ids and row["state"] == 3
        }
    return progress


def _retain_migrated_progress(player_data, activity, timestamp, legacy):
    # A verified reopening can resume migrated partial progress with the same activity.
    # Both values are cumulative amounts, so sum would count the same purchases twice.
    progress = _progress(player_data, activity, create=True)
    if "spend" in legacy and legacy["spend"]["count"] > progress.get("spend", {}).get("count", 0):
        progress["spend"] = legacy["spend"]
    for stage_id in legacy["threeStar"]:
        _track_earliest(progress, "threeStar", stage_id, timestamp)
    for mission_id in legacy.get("claims", {}):
        _track_earliest(progress, "claims", mission_id, timestamp)


def backfill_opening_activity_medals(player_data, timestamp):
    """Recover known act56side conditions once during the opening profile upgrade."""
    activity = side_story_basic(ACTIVITY_ID)
    if activity is None:
        return

    legacy = _legacy_progress(player_data, activity, timestamp)
    rules = [
        rule for rule in _side_story_rules(activity)
        if medal_expiration_type(rule, timestamp) != "PERM"
    ]
    for rule in rules:
        template = rule["template"]
        if template in OWNED_TEMPLATES:
            achieved_at = achievement_time(
                player_data, template, rule["unlockParam"].copy(), legacy, activity, None, backfill_at=timestamp,
            )
            if achieved_at is not None:
                award_opening_medal(player_data, rule, achieved_at, allow_outside_window=True)
    for rule in rules:
        if rule["template"] is None and rule["preMedalIdList"]:
            award_opening_medal(player_data, rule, timestamp, allow_outside_window=True)

    if rules and any(legacy.values()):
        _retain_migrated_progress(player_data, activity, timestamp, legacy)
