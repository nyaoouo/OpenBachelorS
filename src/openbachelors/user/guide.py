import re

from ..const.filepath import RES_EXCEL_DIRPATH, STAGE_TABLE, STORY_TABLE, TMPL_JSON
from ..resource import stock_base
from ..util.const_json_loader import const_json_loader
from ..util.faketime import faketime


OPEN_SERVER_TABLE = RES_EXCEL_DIRPATH + "open_server_table.json"
FIRST_HEADHUNTING_GUIDE = "obt/guide/l0-0/1_recruit_adv"
GUIDE_STORIES = {
    "main_missions": "obt/guide/l0-1/0_mission_main",
    "recruitment": "obt/guide/l0-2/0_recruit_normal",
    "periodic_missions": "obt/guide/l0-9/0_mission_others",
    "resource_stages": "obt/guide/l0-10/0_weekly_daily",
    "building": "obt/guide/l0-11/0_building_init",
    "annihilation": "obt/guide/l1-5/0_campaign_stage",
    "chip_stages": "obt/guide/l2-3/0_weekly_evolve",
}
STAGE_STATES = {"PASS": 2, "COMPLETE": 3}
NEWBIE_LIST = "newbieCheckInPackageList"
# 推断 (economy.md 待核 5): the check-in group is the milestone group with new_bp_ swapped for new_login_.
MILESTONE_PREFIX = "new_bp_"
CHECKIN_PREFIX = "new_login_"
# Literals the first build shipped; kept when the table offers no newbie group.
FALLBACK_MILESTONE_GROUP = "new_bp_g_1"


def newcomer_data():
    return const_json_loader[OPEN_SERVER_TABLE]["openServerV3Data"]


def is_opening_feature_unlocked(player_data, feature):
    story = const_json_loader[STORY_TABLE][GUIDE_STORIES[feature]]
    stages = player_data["dungeon"]["stages"]
    return all(
        requirement["stageId"] in stages
        and stages[requirement["stageId"]]["state"]
        >= STAGE_STATES[requirement["minState"]]
        for _, requirement in story["condition"]["requiredStages"]
    )


def refresh_opening_guide_progress(player_data):
    repair_newbie_group(player_data, int(faketime()))
    status = player_data["status"]
    flags = status["flags"]
    stories = const_json_loader[STORY_TABLE]
    progress = max((
        stories[story_id]["setProgress"]
        for story_id, finished in flags
        if finished and story_id in stories
    ), default=status["progress"])
    progress = max(progress, status["progress"])

    if FIRST_HEADHUNTING_GUIDE in stories and not (
        FIRST_HEADHUNTING_GUIDE in flags and flags[FIRST_HEADHUNTING_GUIDE]
    ):
        story = stories[FIRST_HEADHUNTING_GUIDE]
        if progress >= story["condition"]["minProgress"]:
            pool = player_data["gacha"]["newbee"]
            initial = const_json_loader[TMPL_JSON]["gacha"]["newbee"]
            if not pool["openFlag"] or pool["cnt"] <= 0 or (
                pool["poolId"] == initial["poolId"] and pool["cnt"] < initial["cnt"]
            ):
                flags[FIRST_HEADHUNTING_GUIDE] = 1
                progress = max(progress, story["setProgress"])

    if progress > status["progress"]:
        status["progress"] = progress


def skip_opening_guides(status):
    flags = status["flags"]
    progress = status["progress"]
    changed = False
    for story_id, story in const_json_loader[STORY_TABLE]:
        if not story_id.startswith("obt/guide/") or story["repeatable"]:
            continue
        if story_id not in flags or not flags[story_id]:
            flags[story_id] = 1
            changed = True
        progress = max(progress, story["setProgress"])
    if progress > status["progress"]:
        status["progress"] = progress
        changed = True
    return changed


def newbie_row_issue(row, data):
    if "groupId" not in row:
        return "row without groupId"
    group = row["groupId"]
    if group not in data["milestoneGroupData"] or checkin_group_of(group) not in data["checkInData"]:
        return f"{group} has no V3 milestone or check-in group"
    for field in ("trigStartTime", "trigEndTime"):
        if field not in row or type(row[field]) is not int:
            return f"{group} has no int {field}"
    return None


def newbie_group(register_ts):
    data = newcomer_data()
    table = const_json_loader[OPEN_SERVER_TABLE]
    rows = []
    for _, row in table[NEWBIE_LIST] if NEWBIE_LIST in table else ():
        issue = newbie_row_issue(row, data)
        if issue:
            stock_base.log_off("newbie-group", issue)
        else:
            rows.append(row)
    if not rows:
        return None
    ts = register_ts if type(register_ts) is int and register_ts >= 0 else 0
    inside = [row for row in rows if row["trigStartTime"] <= ts <= row["trigEndTime"]]
    if inside:
        return max(inside, key=lambda row: row["trigStartTime"])["groupId"]
    if ts < min(row["trigStartTime"] for row in rows):
        return min(rows, key=lambda row: row["trigStartTime"])["groupId"]
    ended = [row for row in rows if row["trigEndTime"] < ts]
    return max(ended, key=lambda row: row["trigEndTime"])["groupId"]


def selected_newbie_group(register_ts):
    group = newbie_group(register_ts)
    if group is None:
        stock_base.log_off("newbie-group", f"no eligible row in {NEWBIE_LIST}")
    return group


def checkin_group_of(milestone_group):
    return milestone_group.replace(MILESTONE_PREFIX, CHECKIN_PREFIX, 1)


def initial_open_server_v3(register_ts):
    group = selected_newbie_group(register_ts) or FALLBACK_MILESTONE_GROUP
    return {
        "checkIn": {"groupId": checkin_group_of(group), "history": [1]},
        "mission": {"milestone": {"groupId": group, "point": 0, "got": []}},
        "fullOpen": {"today": False, "remain": 0},
    }


def milestone_points(group):
    return {entry["level"]: entry["pointCnt"] for _, entry in group["itemList"]}


def repair_newbie_group(player_data, timestamp):
    if "openServerV3" not in player_data:
        return False
    group = selected_newbie_group(player_data["status"]["registerTs"])
    if group is None:
        return False
    data = newcomer_data()
    open_server = player_data["openServerV3"]
    changed = False

    checkin = open_server["checkIn"]
    target = checkin_group_of(group)
    if checkin["groupId"] != target:
        current = data["checkInData"][checkin["groupId"]] if checkin["groupId"] in data["checkInData"] else None
        history = checkin["history"].copy()
        days = len(data["checkInData"][target]["checkInItemList"])
        # A retired group cannot serve its remaining days. Keep the claim flags for the days that still exist.
        if current is None or (len(history) <= days and history.count(0) < len(current["checkInItemList"])):
            if len(history) > days:
                checkin["history"] = history[:days]
            checkin["groupId"] = target
            changed = True

    milestone = open_server["mission"]["milestone"]
    if milestone["groupId"] != group:
        groups = data["milestoneGroupData"]
        old_points = milestone_points(groups[milestone["groupId"]]) if milestone["groupId"] in groups else None
        if old_points is None or milestone["point"] < max(old_points.values(), default=0):
            new_points = milestone_points(groups[group])
            by_point = {point: level for level, point in new_points.items()}
            if old_points is None:
                # Unknown old group: treat every level up to the point as paid; earlier unclaimed ones are lost.
                paid = [level for level, point in new_points.items() if point <= milestone["point"]]
            else:
                paid = [
                    by_point[old_points[level]]
                    for level in milestone["got"].copy()
                    if level in old_points and old_points[level] in by_point
                ]
            milestone["got"] = paid
            milestone["groupId"] = group
            changed = True
    return changed


def mapping_items(mapping):
    return mapping.items() if isinstance(mapping, dict) else mapping


def count_control_rooms(player_data, level):
    return sum(
        room["roomId"] == "CONTROL" and room["level"] >= level and room["state"] == 2
        for _, room in mapping_items(player_data["building"]["roomSlots"])
    )


def matched_operators(player_data, predicate):
    return sum(
        predicate(char) for _, char in mapping_items(player_data["troop"]["chars"])
    )


def guide_target_met(player_data, rule, stages, counters):
    jump_type = rule["jumpType"]
    stage_id = rule["jumpPlace"]
    description = rule["description"]
    if jump_type == "MAIN_STAGE":
        if "突袭" in description:
            table = const_json_loader[STAGE_TABLE]["stages"]
            zone_id = table[stage_id]["zoneId"]
            return any(
                stage["state"] >= STAGE_STATES["PASS"]
                and key in table
                and table[key]["zoneId"] == zone_id
                and table[key]["difficulty"] == "FOUR_STAR"
                for key, stage in stages.items()
            )
        return stages.get(stage_id, {}).get("state", 0) >= 2
    if jump_type == "NONE":
        level = re.search(r"博士等级达到(\d+)级", description)
        return bool(level and player_data["status"]["level"] >= int(level[1]))
    if jump_type == "WEEKLY":
        if "芯片" in description:
            return any(key.startswith("pro_") and stage["state"] >= 2
                       for key, stage in stages.items())
        difficulty = re.search(r"难度(\d+)", description)
        stage_table = const_json_loader[STAGE_TABLE]["stages"]
        return bool(difficulty and any(
            key in stage_table
            and stage_table[key]["zoneId"].startswith("weekly_")
            and stage_table[key]["dailyStageDifficulty"] == int(difficulty[1])
            and stage["state"] >= 2
            for key, stage in stages.items()
        ))
    if jump_type == "BUILDING":
        level = re.search(r"LV\.(\d+)", description)
        if level:
            return count_control_rooms(player_data, int(level[1])) > 0
        if "专精" in description:
            return matched_operators(
                player_data,
                lambda char: any(
                    skill["specializeLevel"] > 0 for skill in char["skills"].copy()
                ),
            ) > 0
    if jump_type == "CHAR_REPO":
        count = int(re.search(r"任意(\d+)名", description)[1])
        level = re.search(r"(\d+)级", description)
        phase = re.search(r"精英(\d+)阶段", description)
        skill_rank = re.search(r"Rank(\d+)", description)
        if skill_rank:
            return matched_operators(
                player_data, lambda char: char["mainSkillLvl"] >= int(skill_rank[1])
            ) >= count
        if level:
            return matched_operators(
                player_data,
                lambda char: (
                    (phase and char["evolvePhase"] > int(phase[1]))
                    or (
                        char["evolvePhase"] >= (int(phase[1]) if phase else 0)
                        and char["level"] >= int(level[1])
                    )
                ),
            ) >= count
    if jump_type == "CAMPAIGN_STAGE":
        campaigns = player_data["campaignsV2"]["instances"]
        if "100名" in description:
            return stage_id in campaigns and campaigns[stage_id]["maxKills"] >= 100
        return any(
            "rewardStatus" in campaign and len(campaign["rewardStatus"]) and all(
                status == 1 for status in campaign["rewardStatus"].copy()
            )
            for _, campaign in mapping_items(campaigns)
        )
    if jump_type == "SHOP":
        return counters.get("BuyShopItem", 0) >= 1
    return False


def update_opening_guide(player_data, mission, stages, counters):
    data = newcomer_data()
    missions = data["missionData"]
    active = mission["missions"].setdefault("GUIDE_V3", {})
    opened = True
    groups = {}
    for mission_id, rule in missions:
        groups.setdefault(rule["missionGroup"], []).append((mission_id, rule))
    order = sorted(
        groups, key=lambda group_id: data["missionGroupData"][group_id]["sortId"]
    )
    for group_id in order:
        group = groups[group_id]
        if opened:
            mission["missionGroups"][group_id] = 1
        for mission_id, rule in group:
            if active.get(mission_id, {}).get("state") == 3:
                continue
            value = (
                int(guide_target_met(player_data, rule, stages, counters)) if opened else 0
            )
            active[mission_id] = {
                "state": 2 if opened else 1,
                "progress": [{"target": 1, "value": value}],
            }
        opened = opened and all(
            active[mission_id]["state"] == 3
            for mission_id, rule in group
            if rule["openServerMissionType"] == "NORMAL"
        )
