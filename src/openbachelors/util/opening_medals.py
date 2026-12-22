from ..const.filepath import MEDAL_TABLE, RES_EXCEL_DIRPATH, STORY_REVIEW_TABLE
from .const_json_loader import const_json_loader
from .opening_guide import opening_items


FAVOR_TABLE = RES_EXCEL_DIRPATH + "favor_table.json"
OPERATOR_FIELDS = {"CharEvolveCount": "evolvePhase", "CharSkillCount": "mainSkillLvl"}
COUNTER_TEMPLATES = {
    "PlayerLevel", "JoinGameDays", "RecruitCount", "CharNum", "CharFavorCount",
    "PassStageSome", "TotalCheckinCount", "CharSkillSpecCount", *OPERATOR_FIELDS,
}
MILESTONE_TEMPLATES = COUNTER_TEMPLATES | {"GotChars", "CharPotential", "CharEvolvePhase", "UnlockStoryGroup"}


def medal_expiration_type(definition, timestamp):
    for _, window in (definition["expireTimes"] or ()):
        if (window["start"] < 0 or window["start"] <= timestamp) and (window["end"] < 0 or timestamp < window["end"]):
            return window["type"]
    return None


def medal_in_window(definition, timestamp):
    # INIT, TEMP and PERM are exclusion intervals. An INIT interval precedes release.
    return definition["displayTime"] <= timestamp and medal_expiration_type(definition, timestamp) is None


def story_group_unlocked(player_data, group_id):
    groups = player_data["storyreview"]["groups"]
    definitions = const_json_loader[STORY_REVIEW_TABLE]
    if group_id not in definitions or group_id not in groups:
        return False
    required = {
        story["storyId"] for _, story in definitions[group_id]["infoUnlockDatas"] if story["storyCanShow"]
    }
    unlocked = {story["id"] for _, story in groups[group_id]["stories"] if story["uts"] > 0}
    return bool(required) and required <= unlocked


def count_operator_specializations(char, minimum):
    forms = (form for _, form in opening_items(char["tmpl"])) if "tmpl" in char else (char,)
    return len({
        skill["skillId"] for form in forms if "skills" in form for _, skill in form["skills"]
        if skill["specializeLevel"] >= minimum
    })


def medal_counter_progress(player_data, template, params, counters, timestamp, chars=None):
    target = int(params[0])
    if template == "PlayerLevel":
        return player_data["status"]["level"], target
    if template == "JoinGameDays":
        registered_at = player_data["status"]["registerTs"]
        return ((timestamp - registered_at) // 86400, target) if 0 < registered_at <= timestamp else None
    if template == "RecruitCount":
        return (counters["NormalGacha"], target) if "NormalGacha" in counters else None
    if template == "TotalCheckinCount":
        checkin = player_data["checkIn"]
        return (checkin["showCount"], target) if "showCount" in checkin else None
    if template == "PassStageSome":
        stage_ids = set(params[1].split(";"))
        stages = player_data["dungeon"]["stages"]
        cleared = sum(stage_id in stages and stages[stage_id]["state"] >= target for stage_id in stage_ids)
        return cleared, int(params[2]) if len(params) > 2 else len(stage_ids)

    if chars is None:
        chars = {char["charId"]: char for _, char in player_data["troop"]["chars"]}
    if template == "CharNum":
        return len(chars), target
    minimum = int(params[1])
    if template == "CharSkillSpecCount":
        return sum(count_operator_specializations(char, minimum) for char in chars.values()), target
    if template == "CharFavorCount":
        favor = const_json_loader[FAVOR_TABLE]["favorFrames"]
        points = min((row["data"]["favorPoint"] for _, row in favor
                      if row["data"]["percent"] >= minimum), default=None)
        return (sum(char["favorPoint"] >= points for char in chars.values()), target) if points is not None else None
    field = OPERATOR_FIELDS[template]
    return sum(char[field] >= minimum for char in chars.values()), target


def medal_milestone_met(player_data, template, params, counters, timestamp):
    if template in COUNTER_TEMPLATES:
        progress = medal_counter_progress(player_data, template, params, counters, timestamp)
        return progress is not None and progress[0] >= progress[1]
    if template == "UnlockStoryGroup":
        return story_group_unlocked(player_data, params[0])

    chars = {char["charId"]: char for _, char in player_data["troop"]["chars"]}
    if template == "GotChars":
        return set(params[0].split(";")) <= chars.keys()
    if template == "CharEvolvePhase":
        char = chars.get(params[0])
        return char is not None and char["evolvePhase"] >= int(params[1])
    return all(char_id in chars and chars[char_id]["potentialRank"] >= int(params[1])
               for char_id in params[0].split(";"))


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
    # Dungeon stars do not establish which event window contained the clear.
    return rule["template"] == "PassStageSome" and any(
        window["type"] in {"TEMP", "PERM"} for _, window in (rule["expireTimes"] or ())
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
        if template not in MILESTONE_TEMPLATES and not (template is None and rule["preMedalIdList"]):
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
        if template not in COUNTER_TEMPLATES or stage_medal_needs_timed_evidence(rule):
            continue
        if has_earned_medal(medals, medal_id) or not medal_in_window(rule, timestamp):
            continue
        progress = medal_counter_progress(player_data, template, rule["unlockParam"], counters, timestamp, chars)
        if progress is not None:
            set_opening_medal_progress(player_data, medal_id, *progress)


def claim_opening_medal_reward(player_data, medal_id, group_id, timestamp):
    from .opening_mission import grant_mission_reward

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
