from collections import defaultdict
from copy import deepcopy

from ..const.filepath import (
    ACTIVITY_TABLE,
    BUILDING_DATA,
    CHARACTER_TABLE,
    DISPLAY_META_TABLE,
    RES_EXCEL_DIRPATH,
    STAGE_TABLE,
    UNIEQUIP_TABLE,
    ZONE_TABLE,
)
from ..util.const_json_loader import ConstJson, ConstJsonLike, const_json_loader
from ..util.faketime import faketime
from ..push_message import hints
from ..util.helper import get_char_num_id
from ..medals.activity import (
    record_opening_side_story_medal_claim,
    record_opening_side_story_medal_clear,
    refresh_opening_activity_medals,
)
from ..quest.drops import grant_battle_item
from ..user.guide import (
    initial_open_server_v3,
    is_opening_feature_unlocked,
    matched_operators,
    mapping_items,
    newcomer_data,
    update_opening_guide,
)
from ..user.profile_cosmetics import (
    COSMETIC_TYPES,
    CosmeticGrantResult,
    grant_opening_cosmetic,
)
from ..side_story.events import (
    activity_missions,
    failed_events,
    grant_side_story_token,
    is_side_story_stage,
    live_side_stories,
    replicate_reward,
    side_story_battle_activity,
    side_story_can_enter,
    side_story_reward_window,
    side_story_shop_id,
    side_story_token_id,
)
from ..char_build.favor import trust_threshold
from ..user.skin_reward import grant_opening_skin
from ..resource.stock_base import log_off, log_unsupported, unsupported_rows


MISSION_TABLE = RES_EXCEL_DIRPATH + "mission_table.json"
ITEM_TABLE = RES_EXCEL_DIRPATH + "item_table.json"
DAY_SECONDS = 86400
MISSION_PERIODS = ("DAILY", "WEEKLY")
HINTED_MISSION_KINDS = ("WEEKLY", "ACTIVITY")
STAGE_MISSION_TEMPLATES = {"CompleteAnyStage", "CompleteStageAct", "EnemyKill"}
UNREADABLE_MISSION = (AttributeError, IndexError, KeyError, TypeError, ValueError)
MISSION_TEMPLATE_REASON = "当前活动任务含不支持的条件。"
MISSION_PARAMS_REASON = "当前活动任务参数无法读取。"
RECEIVE_CREDIT_AMOUNT = "ReceiveSocialPointAmount"
CREDIT_SHOP_PURCHASE = "BuyShopItem:SOCIAL"
OPENING_COUNTERS = "opening_mission_progress"
CHECKIN_DAY = "opening_newcomer_checkin_day"
STATUS_REWARDS = {
    "GOLD": "gold",
    "DIAMOND_SHD": "diamondShard",
    "HGG_SHD": "hggShard",
    "LGG_SHD": "lggShard",
    "SOCIAL_PT": "socialPoint",
    "TKT_GACHA": "gachaTicket",
    "TKT_GACHA_10": "tenGachaTicket",
    "CLASSIC_TKT_GACHA": "classicGachaTicket",
    "CLASSIC_TKT_GACHA_10": "classicTenGachaTicket",
    "TKT_RECRUIT": "recruitLicense",
    "TKT_INST_FIN": "instantFinishTicket",
}
OPENING_RENAME_CARD_IDS = frozenset({"renamingCard", "renamingCard_0_079", "renamingCard_30_079"})
CONSUMABLE_REWARDS = {
    "AP_SUPPLY",
    "EXTERMINATION_AGENT",
    "MATERIAL_ISSUE_VOUCHER",
    "OPTIONAL_VOUCHER_PICK",
    "RENAMING_CARD",
    "VOUCHER_ELITE_II_4",
    "VOUCHER_ELITE_II_5",
    "VOUCHER_ELITE_II_6",
    "VOUCHER_LEVELMAX_4",
    "VOUCHER_LEVELMAX_5",
    "VOUCHER_LEVELMAX_6",
    "VOUCHER_MGACHA",
    "VOUCHER_PICK",
    "VOUCHER_SKILL_SPECIALLEVELMAX_4",
    "VOUCHER_SKILL_SPECIALLEVELMAX_5",
    "VOUCHER_SKILL_SPECIALLEVELMAX_6",
    "VOUCHER_SKIN",
}


def mission_day(timestamp):
    # 04:00 in China is 20:00 UTC the preceding day.
    return (timestamp + 4 * 3600) // DAY_SECONDS


def get_periodic_groups(timestamp):
    table = const_json_loader[MISSION_TABLE]
    weekday = (mission_day(timestamp) + 3) % 7 + 1
    groups = {}
    for _, period in table["dailyMissionPeriodInfo"]:
        if period["startTime"] <= timestamp <= period["endTime"]:
            daily = next(
                group for _, group in period["periodList"]
                if weekday in group["period"].copy()
            )
            groups["DAILY"] = (daily["missionGroupId"], daily["rewardGroupId"])
            break
    for group_id, group in table["missionGroups"]:
        if (
            group["type"] == "WEEKLY"
            and group["startTs"] <= timestamp <= group["endTs"]
        ):
            groups["WEEKLY"] = (group_id, None)
            break
    return groups


def get_periodic_rewards(kind, group, timestamp):
    table = const_json_loader[MISSION_TABLE]
    if kind == "DAILY" and group is not None:
        rewards = [
            data for _, data in table["periodicalRewards"] if data["groupId"] == group
        ]
    elif kind == "WEEKLY":
        rewards = [
            data for _, data in table["weeklyRewards"]
            if data["beginTime"] <= timestamp <= data["endTime"]
        ]
    else:
        rewards = []
    return sorted(rewards, key=lambda reward: reward["sortIndex"])


def mission_progress(state, target, value):
    return {"state": state, "progress": [{"target": target, "value": min(target, value)}]}


def squad_has_professions(player_data, required):
    troop = player_data["troop"]
    characters = const_json_loader[CHARACTER_TABLE]
    owned = troop["chars"]
    for _, squad in mapping_items(troop["squads"]):
        deployed = set()
        for slot in squad["slots"].copy():
            if slot is not None:
                inst_id = str(slot["charInstId"])
                if inst_id in owned:
                    char_id = owned[inst_id]["charId"]
                    deployed.add(characters[char_id]["profession"])
        if required <= deployed:
            return True
    return False


def has_opening_specialization(player_data, level):
    for _, char in mapping_items(player_data["troop"]["chars"]):
        forms = (node for _, node in mapping_items(char["tmpl"])) if "tmpl" in char else (char,)
        if any(
            skill["specializeLevel"] >= level for node in forms
            if "skills" in node for _, skill in node["skills"]
        ):
            return True
    return False


def count_opening_mission_chars(player_data, param):
    phase, level, rarity, profession = int(param[2]), int(param[3]), param[4], param[5]
    characters = const_json_loader[CHARACTER_TABLE]
    matched = 0
    for _, char in mapping_items(player_data["troop"]["chars"]):
        if char["charId"] not in characters:
            continue
        info = characters[char["charId"]]
        matched += (
            (rarity == "-1" or info["rarity"] == f"TIER_{rarity}")
            and (profession == "ALL" or info["profession"] == profession)
            and (char["evolvePhase"] > phase or (char["evolvePhase"] == phase and char["level"] >= level))
        )
    return matched


def dormitory_comforts(player_data):
    building = player_data["building"]
    if "DORMITORY" not in building["rooms"]:
        return []
    slots = building["roomSlots"]
    return [
        room["comfort"] if "comfort" in room else 0
        for slot_id, room in mapping_items(building["rooms"]["DORMITORY"])
        if slot_id in slots and slots[slot_id]["state"] == 2
    ]


def campaign_best_kills(player_data, stage_id):
    campaign = player_data["campaignsV2"]
    if "instances" not in campaign or stage_id not in campaign["instances"]:
        return 0
    return campaign["instances"][stage_id]["maxKills"]


# The templates regular_mission_value counts, each with the templateType values it knows; None means any.
COUNTED_TEMPLATES = {
    **dict.fromkeys((
        "CompleteMainStage", "CompleteAnyStage", "SquadFormation", "UpgradePlayer", "CharIntimacy", "HasRoom",
        "CompleteStageAnyType", "NormalGacha", "ManufactureItem", "DeliveryOrder", "WorkshopSynthesis",
        "EnemyKillInAnyStage", "StageWithEnemyKill", "StageWithAssistChar", "HasEquipment",
    )),
    **dict.fromkeys((
        "VisitBuilding", "GainIntimacy", "RecoverCharBaseAp", "AdvancedGacha", "WorkshopExBonus",
    ), ("0",)),
    **dict.fromkeys((
        "HasChar", "DiyComfort", "ReceiveSocialPoint", "UpgradeChar", "UpgradeSkill", "UpgradeSpecialization",
    ), ("0", "1")),
    "CompleteStage": ("0", "2", "3"), "BattleWithEnemyKill": ("0",), "EvolveChar": ("1",), "BuyShopItem": ("1",),
}


def mission_is_counted(rule):
    template = rule["template"]
    if template not in COUNTED_TEMPLATES:
        return False
    types = COUNTED_TEMPLATES[template]
    return types is None or rule["templateType"] in types


def regular_mission_value(player_data, rule, counters, stages):
    if not mission_is_counted(rule):
        return 1, 0
    template = rule["template"]
    param = rule["param"].copy()
    if template == "CompleteMainStage":
        target = 1 if len(param) == 2 else int(param[2])
        return target, stages.get(param[1], {}).get("completeTimes", 0)
    if template == "CompleteAnyStage":
        count = any(
            stages.get(stage_id, {}).get("state", 0) >= int(param[2])
            for stage_id in param[1].split("^")
        )
        return 1, int(count)
    if template == "CompleteStage" and rule["templateType"] == "0":
        return int(param[-1]), stages.get(param[1], {}).get("completeTimes", 0)
    if template == "CompleteStage" and rule["templateType"] == "2":
        return int(param[-1]), counters.get(f"CompleteStageAnyType:{param[1]}", 0)
    if template == "CompleteStage" and rule["templateType"] == "3":
        return int(param[-1]), counters.get("CompletePractice", 0)
    if template == "SquadFormation":
        required = set(param[1].split("#"))
        return int(param[-1]), int(squad_has_professions(player_data, required))
    if template == "UpgradePlayer":
        return int(param[-1]), player_data["status"]["level"]
    if template == "CharIntimacy":
        target = int(param[1])
        threshold = trust_threshold(int(param[2]))
        if threshold is None:
            return target, 0
        return target, matched_operators(player_data, lambda char: char["favorPoint"] >= threshold)
    if template == "HasRoom":
        return 1, int(any(
            room["roomId"] == param[3]
            and room["level"] >= int(param[2])
            and room["state"] == 2
            for _, room in mapping_items(player_data["building"]["roomSlots"])
        ))
    if template == "HasChar" and rule["templateType"] in ("0", "1"):
        return int(param[1]), count_opening_mission_chars(player_data, param)
    if template == "DiyComfort" and rule["templateType"] == "0":
        threshold = int(param[2])
        return int(param[1]), sum(comfort >= threshold for comfort in dormitory_comforts(player_data))
    if template == "DiyComfort" and rule["templateType"] == "1":
        return int(param[1]), sum(dormitory_comforts(player_data))
    if template == "BattleWithEnemyKill" and rule["templateType"] == "0":
        return int(param[2]), campaign_best_kills(player_data, param[1])
    if template == "ReceiveSocialPoint" and rule["templateType"] == "0":
        return int(param[-1]), counters.get(RECEIVE_CREDIT_AMOUNT, 0)
    if template == "ReceiveSocialPoint" and rule["templateType"] == "1":
        return int(param[1]), counters.get(template, 0)
    if rule["templateType"] == "1" and template == "UpgradeChar" and len(param) == 4:
        phase, level = int(param[2]), int(param[3])
        return int(param[1]), sum(
            char["evolvePhase"] > phase
            or (char["evolvePhase"] == phase and char["level"] >= level)
            for _, char in mapping_items(player_data["troop"]["chars"])
        )
    if template == "CompleteStageAnyType":
        return int(param[1]), counters.get(f"CompleteStageAnyType:{param[2]}", 0)
    if template == "NormalGacha":
        return int(param[-1]), counters.get(template, 0)
    if template == "EvolveChar" and rule["templateType"] == "1":
        count, phase = int(param[1]), int(param[2])
        return count, sum(
            char["evolvePhase"] >= phase
            for _, char in mapping_items(player_data["troop"]["chars"])
        )
    if template == "ManufactureItem":
        count = int(param[1])
        if rule["templateType"] == "2":
            return count, sum(
                counters.get(f"{template}:{item_id}", 0) > 0
                for item_id in param[2].split("#")
            )
        event = f"{template}:{param[2]}" if len(param) > 2 else template
        return count, counters.get(event, 0)
    if template in ("DeliveryOrder", "WorkshopSynthesis"):
        event = f"{template}:{param[2]}" if len(param) > 2 else template
        return int(param[1]), counters.get(event, 0)
    if template == "BuyShopItem" and rule["templateType"] == "1":
        return int(param[1]), counters.get(CREDIT_SHOP_PURCHASE, 0)
    if rule["templateType"] == "1" and template == "UpgradeSpecialization":
        return 1, int(has_opening_specialization(player_data, int(param[1])))
    if rule["templateType"] == "1" and template == "UpgradeSkill":
        level = int(param[1])
        return 1, int(
            any(
                char["mainSkillLvl"] >= level
                for _, char in mapping_items(player_data["troop"]["chars"])
            )
        )
    if template == "EnemyKillInAnyStage":
        return int(param[1]), counters.get(template, 0)
    if template in ("StageWithEnemyKill", "StageWithAssistChar"):
        return int(param[-1]), counters.get(template, 0)
    if template == "HasEquipment":
        return int(param[-1]), count_opening_mission_equipment(player_data, param[1], param[2])
    if rule["templateType"] == "0" and template in (
        "UpgradeChar", "UpgradeSkill", "VisitBuilding",
        "GainIntimacy", "RecoverCharBaseAp", "AdvancedGacha", "WorkshopExBonus", "UpgradeSpecialization",
    ):
        return int(param[-1]), counters.get(template, 0)
    return 1, 0


def count_opening_mission_equipment(player_data, stars, levels):
    from ..modes.refresh import operator_module_nodes

    definitions = const_json_loader[UNIEQUIP_TABLE]["equipDict"]
    characters = const_json_loader[CHARACTER_TABLE]
    rarities = {f"TIER_{star}" for star in stars.split("^")}
    valid_levels = {int(level) for level in levels.split("^")}
    unlocked = set()
    for _, char in player_data["troop"]["chars"]:
        char_id = char["charId"]
        if char["evolvePhase"] < 2 or char_id not in characters or characters[char_id]["rarity"] not in rarities:
            continue
        for _, node in operator_module_nodes(char):
            unlocked.update(
                equip_id for equip_id, equip in node["equip"]
                if not equip["locked"] and equip["level"] in valid_levels and equip_id in definitions
                and definitions[equip_id]["type"] == "ADVANCED" and definitions[equip_id]["itemCost"]
            )
    return len(unlocked)


def update_regular_bucket(player_data, bucket, rules, counters, stages):
    for rule in rules:
        mission_id = rule["id"]
        if bucket.get(mission_id, {}).get("state") == 3:
            continue
        prerequisites = rule["preMissionIds"]
        opened = prerequisites is None or all(
            bucket.get(previous, {}).get("state") == 3 for _, previous in prerequisites
        )
        if rule["unlockCondition"] == "StageCondition":
            params = rule["unlockParam"]
            opened = (
                opened and stages.get(params[1], {}).get("state", 0) >= int(params[0])
            )
        target, value = regular_mission_value(player_data, rule, counters, stages)
        bucket[mission_id] = mission_progress(
            2 if opened else 1, target, value if opened else 0
        )


def mainline_outfit_mission_groups():
    table = const_json_loader[MISSION_TABLE]
    missions = table["missions"]
    for group_id, group in table["missionGroups"]:
        if not group_id.startswith("permanent_main_") or group["type"] != "RETRO":
            continue
        rules = [missions[mission_id] for _, mission_id in group["missionIds"]]
        if any(reward["type"] in ("CHAR_SKIN", "FURN") for rule in rules for _, reward in rule["rewards"]):
            yield group_id, rules


def mission_template_items():
    """Overview rows for regular-mission templates nothing counts; GUIDE and special operator weeklies are left out."""
    missing = defaultdict(list)
    for mission_id, rule in const_json_loader[MISSION_TABLE]["missions"]:
        try:
            if rule["type"] in ("MAIN", "SUB", "DAILY", "WEEKLY", "RETRO") and not mission_is_counted(rule):
                missing[rule["template"]].append(mission_id)
        except UNREADABLE_MISSION:
            log_unsupported(f"mission:{mission_id}", "任务数据无法读取。")
    return unsupported_rows("mission-template", missing, "{count} 个常规任务用模板 {key}（如 {first}），本地不会计数。")


def side_story_mission_rules(timestamp, activity_id):
    window = side_story_reward_window(activity_id)
    if window is None or not window[0] <= timestamp <= window[1]:
        return {}
    table = const_json_loader[ACTIVITY_TABLE]
    group = next((group for _, group in table["missionGroup"] if group["id"] == activity_id), None)
    if group is None or group["startTs"] > timestamp:
        return {}
    rules = activity_missions(activity_id)
    # A null reward list belongs to a separate claim path such as a map treasure.
    return {
        mission_id: rules[mission_id] for _, mission_id in group["missionIds"]
        if mission_id in rules and rules[mission_id]["rewards"] is not None
    }


def active_side_story_missions(player_data, timestamp, activity_id):
    return side_story_mission_rules(timestamp, activity_id) if side_story_can_enter(player_data) else {}


def _stage_mission_params(rule):
    """(stage ids, threshold, minimum stage state) of a stage-clear mission."""
    current_stages = const_json_loader[STAGE_TABLE]["stages"]
    params = rule["param"]
    stage_ids = [stage_id for stage_id in params[1].split("^") if stage_id in current_stages]
    min_state = int(params[3]) if rule["template"] == "CompleteStageAct" and len(params) > 3 else 0
    return stage_ids, int(params[2]), min_state


def _mission_play(activity_id):
    """The functions of a side story that counts and pays its missions itself, else None."""
    from ..activities import SIDE_STORIES

    play = SIDE_STORIES.get(activity_id)
    return play.missions if play is not None else None


def side_story_mission_items():
    """Overview rows for the live SideStory missions that the refresh skips."""
    timestamp = int(faketime())
    items = []
    for activity_id in live_side_stories(timestamp):
        for mission_id, rule in side_story_mission_rules(timestamp, activity_id).items():
            if rule["template"] in STAGE_MISSION_TEMPLATES:
                try:
                    _stage_mission_params(rule)
                    continue
                except UNREADABLE_MISSION:
                    reason = MISSION_PARAMS_REASON
            elif _mission_play(activity_id) is not None:
                continue
            else:
                reason = MISSION_TEMPLATE_REASON
            items.append({"id": f"activity-mission:{mission_id}", "state": "off", "reason": reason})
    return items


def update_side_story_missions(player_data, missions, timestamp, stages, counters):
    rules = {}
    for activity_id in live_side_stories(timestamp):
        if activity_id not in failed_events(player_data):
            rules.update(active_side_story_missions(player_data, timestamp, activity_id))
    if not rules:
        return
    activity = missions.setdefault("ACTIVITY", {})
    for mission_id, rule in rules.items():
        if activity.get(mission_id, {}).get("state") == 3:
            continue
        template = rule["template"]
        owner = rule["missionGroup"]
        # One unreadable row must not stop the mission refresh of the whole save.
        try:
            play = _mission_play(owner)
            if template not in STAGE_MISSION_TEMPLATES or (
                template == "CompleteStageAct" and play is not None and play.counts_stage_clears
            ):
                progress = play.progress(player_data, rule, owner, stages) if play is not None else None
                if progress is None:
                    log_off(f"activity-mission:{mission_id}", MISSION_TEMPLATE_REASON)
                else:
                    activity[mission_id] = mission_progress(2, *progress)
                continue
            stage_ids, threshold, min_state = _stage_mission_params(rule)
        except UNREADABLE_MISSION:
            log_off(f"activity-mission:{mission_id}", MISSION_PARAMS_REASON)
            continue
        if template == "CompleteAnyStage":
            achieved = any(stages.get(stage_id, {}).get("state", 0) >= threshold for stage_id in stage_ids)
            activity[mission_id] = mission_progress(2, 1, int(achieved))
        elif template == "EnemyKill":
            activity[mission_id] = mission_progress(2, threshold, counters.get(f"EnemyKill:{mission_id}", 0))
        else:
            # Older profiles recorded bonus clears separately from completeTimes.
            count = sum(
                stages.get(stage_id, {}).get("completeTimes", 0) + counters.get(f"SideStoryAutoDeploy:{stage_id}", 0)
                for stage_id in stage_ids
                if stages.get(stage_id, {}).get("state", 0) >= min_state
            )
            activity[mission_id] = mission_progress(2, threshold, count)


def update_opening_missions(player_data, mission, timestamp, counters):
    table = const_json_loader[MISSION_TABLE]
    stages = {
        stage_id: {"state": stage["state"], "completeTimes": stage["completeTimes"]}
        for stage_id, stage in mapping_items(player_data["dungeon"]["stages"])
    }
    missions = mission["missions"]
    lifetime = counters.get("total", {})
    update_side_story_missions(player_data, missions, timestamp, stages, lifetime)
    update_opening_guide(player_data, mission, stages, lifetime)
    guide = missions["GUIDE"]
    guide_groups = sorted(
        table["guideMissionGroupInfo"], key=lambda pair: pair[1]["sortId"]
    )
    for group_id, _ in guide_groups:
        group = table["missionGroups"][group_id]
        ids = group["missionIds"].copy()
        mission["missionGroups"][group_id] = int(all(
            guide.get(mission_id, {}).get("state") == 3 for mission_id in ids
        ))
        if not mission["missionGroups"][group_id]:
            update_regular_bucket(
                player_data,
                guide,
                (table["missions"][key] for key in ids),
                lifetime,
                stages,
            )
            break

    main = missions["MAIN"]
    for mission_id, rule in table["missions"]:
        if rule["type"] == "MAIN" and main.get(mission_id, {}).get("state") != 3:
            update_regular_bucket(player_data, main, (rule,), lifetime, stages)
            break

    for group_id, group in table["missionGroups"]:
        if group["type"] != "SUB" or main.get(group["preMissionGroup"], {}).get("state") != 3:
            continue
        sub = missions.setdefault("SUB", {})
        ids = [mission_id for _, mission_id in group["missionIds"]]
        update_regular_bucket(player_data, sub, (table["missions"][mission_id] for mission_id in ids), lifetime, stages)
        mission["missionGroups"][group_id] = int(all(sub[mission_id]["state"] == 3 for mission_id in ids))

    retro = missions.setdefault("RETRO", {})
    for _, rules in mainline_outfit_mission_groups():
        update_regular_bucket(player_data, retro, rules, lifetime, stages)

    groups = get_periodic_groups(timestamp) if is_opening_feature_unlocked(
        player_data, "periodic_missions"
    ) else {}
    reward_buckets = mission["missionRewards"]["rewards"]
    for kind in MISSION_PERIODS:
        if kind not in groups:
            continue
        group_id, reward_group = groups[kind]
        group_rules = table["missionGroups"][group_id]
        rules = [table["missions"][key] for _, key in group_rules["missionIds"]]
        bucket = missions[kind]
        group_missions = {rule["id"] for rule in rules}
        for old_id in bucket.keys() - group_missions:
            del bucket[old_id]
        values = counters.get(kind, {}).get("values", {})
        update_regular_bucket(player_data, bucket, rules, values, stages)
        rewards = get_periodic_rewards(kind, reward_group, timestamp)
        reward_buckets[kind] = {
            reward["id"]: reward_buckets[kind].get(reward["id"], 0)
            for reward in rewards
        }


def initialize_opening_missions(template, timestamp):
    template["openServerV3"] = initial_open_server_v3(template["status"]["registerTs"])
    update_opening_missions(template, template["mission"], timestamp, {})


def advance_opening_mission_periods(player_data, mission, timestamp):
    counters = player_data.extra_save.save_obj.setdefault(OPENING_COUNTERS, {})
    day = mission_day(timestamp)
    starts = {"DAILY": day, "WEEKLY": day - ((day + 3) % 7)}
    for kind, start in starts.items():
        period = counters.get(kind)
        if period is not None and period["day"] == start:
            continue
        counters[kind] = {"day": start, "values": {}}
        mission["missions"][kind] = {}
        rewards = mission["missionRewards"]
        rewards["rewards"][kind] = {}
        rewards["dailyPoint" if kind == "DAILY" else "weeklyPoint"] = 0
    return counters


def refresh_opening_checkin(player_data, timestamp):
    checkin = player_data["openServerV3"]["checkIn"]
    history = checkin["history"].copy()
    group = newcomer_data()["checkInData"][checkin["groupId"]]
    extra = player_data.extra_save.save_obj
    day = mission_day(timestamp)
    if not history or (
        extra.get(CHECKIN_DAY, day) < day
        and history[-1] == 0
        and len(history) < len(group["checkInItemList"])
    ):
        history.append(1)
        checkin["history"] = history
        extra[CHECKIN_DAY] = day
    else:
        extra.setdefault(CHECKIN_DAY, day)


def copy_mission_state(value):
    if isinstance(value, ConstJson) and not value.is_dict:
        return value.copy()
    if isinstance(value, ConstJsonLike):
        return {key: copy_mission_state(child) for key, child in value}
    return value


def apply_mission_changes(node, previous, current):
    # Remove expired keys explicitly because the overlay merges dictionaries.
    for key in [key for key in previous if key not in current]:
        del node[key]
    for key, value in current.items():
        if key not in previous:
            node[key] = value
        elif value != previous[key]:
            if isinstance(value, dict) and isinstance(previous[key], dict):
                apply_mission_changes(node[key], previous[key], value)
            else:
                node[key] = value


def refresh_opening_mission_medals(player_data, timestamp, counters=None):
    from ..medals.award import refresh_opening_medals

    excluded = refresh_opening_activity_medals(player_data, timestamp)
    refresh_opening_medals(player_data, timestamp, counters, excluded_medal_ids=excluded)


def _claimable(node):
    return all(row["value"] >= row["target"] for row in node["progress"])


def _open_unfinished_missions(missions):
    return [
        (kind, mission_id) for kind in HINTED_MISSION_KINDS for mission_id, node in missions.get(kind, {}).items()
        if node["state"] == 2 and not _claimable(node)
    ]


def _hint_finished_missions(player_data, unfinished, missions):
    for kind, mission_id in unfinished:
        node = missions[kind].get(mission_id)
        if node is None or node["state"] != 2 or not _claimable(node):
            continue
        if kind == "ACTIVITY":
            rules = {row["id"]: row for _, row in const_json_loader[ACTIVITY_TABLE]["missionData"]}
            rule = rules[mission_id]
            # Nearly every first clear of an event finishes one: the first that waits speaks for all.
            if any(
                other["state"] == 2 and _claimable(other) and (kind, other_id) not in unfinished
                and other_id in rules and rules[other_id]["missionGroup"] == rule["missionGroup"]
                for other_id, other in missions[kind].items()
            ):
                continue
        else:
            rule = const_json_loader[MISSION_TABLE]["missions"][mission_id]
        hints.enqueue(player_data, kind, mission_id, rule["description"])


def hint_activity_missions(player_data, before, after):
    """Announce transitions of the pages that update their own mission rows."""
    unfinished = _open_unfinished_missions({"ACTIVITY": before})
    _hint_finished_missions(player_data, unfinished, {"ACTIVITY": after})


def add_mission_totals(player_data, **events):
    """Accumulate account totals independently of the daily and weekly periods."""
    total = player_data.extra_save.save_obj.setdefault(OPENING_COUNTERS, {}).setdefault("total", {})
    for key, amount in events.items():
        total[key] = total.get(key, 0) + amount


def refresh_opening_missions(player_data, events=None, *, evaluate_medals=True):
    from ..activities import refresh_activity_missions
    from ..modes.refresh import refresh_opening_modes
    from ..special_operator.missions import refresh_weekly

    timestamp = int(faketime())
    refresh_opening_modes(player_data, timestamp)
    if "openServerV3" not in player_data:
        player_data["openServerV3"] = initial_open_server_v3(player_data["status"]["registerTs"])
    refresh_opening_checkin(player_data, timestamp)
    previous = copy_mission_state(player_data["mission"])
    mission = deepcopy(previous)
    counters = advance_opening_mission_periods(player_data, mission, timestamp)
    if events:
        total = counters.setdefault("total", {})
        active = is_opening_feature_unlocked(player_data, "periodic_missions")
        targets = [total]
        if active:
            targets.extend(counters[kind]["values"] for kind in MISSION_PERIODS)
        for target in targets:
            for event, amount in events.items():
                target[event] = target.get(event, 0) + amount
    # Taken after the period reset, and only of open missions: neither a reset nor an unlock is told.
    unfinished = _open_unfinished_missions(mission["missions"])
    update_opening_missions(player_data, mission, timestamp, counters)
    refresh_weekly(player_data, mission["missions"], timestamp)
    _hint_finished_missions(player_data, unfinished, mission["missions"])
    if mission != previous:
        apply_mission_changes(player_data["mission"], previous, mission)
    refresh_activity_missions(player_data, timestamp)
    if evaluate_medals:
        refresh_opening_mission_medals(player_data, timestamp, counters.get("total"))


def record_opening_mission_progress(player_data, event, amount=1):
    refresh_opening_missions(player_data, {event: amount})


def record_opening_battle_missions(player_data, attempt):
    from ..special_operator.missions import record_sanity

    record_sanity(player_data, attempt.get("netAp", 0))
    state = attempt["completeState"]
    if attempt["practice"]:
        record_opening_mission_progress(player_data, "CompletePractice")
        return
    if state < 2:
        return
    battle_times = attempt["settledBattleTimes"]
    events = {
        "CompleteStageAnyType:2": battle_times,
        "EnemyKillInAnyStage": attempt["killCnt"],
    }
    if state == 3:
        events["CompleteStageAnyType:3"] = battle_times
    if attempt.get("sideStoryBattleEnd") is not None or is_side_story_stage(attempt["stageId"]):
        timestamp = int(faketime())
        record_opening_side_story_medal_clear(player_data, attempt, timestamp)
        if owner := side_story_battle_activity(attempt):
            for key, rule in side_story_mission_rules(timestamp, owner).items():
                if rule["template"] == "EnemyKill" and attempt["stageId"] in rule["param"][1].split("^"):
                    add_mission_totals(player_data, **{f"EnemyKill:{key}": attempt["killCnt"]})
    stage = const_json_loader[STAGE_TABLE]["stages"][attempt["stageId"]]
    if stage["stageType"] in ("MAIN", "SUB", "DAILY"):
        squad = set(attempt.get("moduleSquad", {}).values())
        if assist := attempt.get("moduleAssist"):
            squad.add(assist)
        add_mission_totals(player_data, **{f"BattleFinishWithChar:{key}": battle_times for key in squad})
    if stage["stageType"] == "MAIN" and stage["apCost"] > 0:
        events["CompleteMainStage"] = battle_times
    if stage["stageType"] == "DAILY":
        category = const_json_loader[ZONE_TABLE]["weeklyAdditionInfo"][stage["zoneId"]]["type"]
        events[f"CompleteDailyStage:{category}"] = battle_times
    if stage["bossMark"] and attempt["killCnt"]:
        events["StageWithEnemyKill"] = battle_times
    if attempt["usedAssist"]:
        events["StageWithAssistChar"] = battle_times
    refresh_opening_missions(player_data, events)


def grant_mission_consumable(player_data, item_id, count, expiration):
    consumable = player_data["consumable"]
    if item_id not in consumable:
        consumable[item_id] = {}
    stock = consumable[item_id]
    for _, entry in stock:
        if entry["ts"] == expiration:
            entry["count"] += count
            return
    slot = 1 + max((int(key) for key, _ in stock), default=-1)
    stock[str(slot)] = {"ts": expiration, "count": count}


def rename_card_expiration(item_id, timestamp):
    if item_id == "renamingCard":
        return -1
    # V079 supplies a duration. Locally count it from grant time to the exclusive expiry.
    days = const_json_loader[ITEM_TABLE]["itemTimeLimit"][item_id]
    return timestamp + days * DAY_SECONDS


def grant_mission_collection(player_data, reward, items):
    """Raise the furniture of a UNI_COLLECTION reward to its stock; an unknown id grants nothing."""
    from ..building.rooms import ensure_opening_furniture_stock
    from ..shop.gp import bundle_furniture_items

    if reward["id"] not in const_json_loader[ITEM_TABLE]["uniCollectionInfo"]:
        return
    now = int(faketime())
    building = player_data["building"]
    furnitures = const_json_loader[BUILDING_DATA]["customData"]["furnitures"]
    for row in bundle_furniture_items(reward):
        if row["type"] == "FURN" and row["count"] > 0 and row["id"] in furnitures and ensure_opening_furniture_stock(
            building["furniture"], row["id"], row["count"]
        ):
            building["solution"]["furnitureTs"][row["id"]] = now
    items.append({"type": "UNI_COLLECTION", "id": reward["id"], "count": 1})


def grant_mission_gallery_item(player_data, reward, items):
    """Add a sticker or magazine page the player lacks; an unknown or owned id grants nothing."""
    from ..user.gallery import grant_gallery_rewards

    meta = const_json_loader[DISPLAY_META_TABLE]
    if "magazineLeafData" in meta and "stickerData" in meta:
        row = {"type": reward["type"], "id": reward["id"], "count": 1}
        items.extend(grant_gallery_rewards(player_data["gallery"], meta, ConstJson([row]), int(faketime())))


def full_potential_letter_char(player_data, item_id):
    """The owned operator a full-potential letter is for, or None."""
    vouchers = const_json_loader[ITEM_TABLE]["fullPotentialCharacters"]
    char_id = next((char_id for char_id, voucher in vouchers if voucher["itemId"] == item_id), None)
    chars = player_data["troop"]["chars"]
    inst_id = None if char_id is None else str(get_char_num_id(char_id))
    return None if inst_id is None or inst_id not in chars else chars[inst_id]


def record_full_potential_letter(player_data, item_id, count):
    """Counts letters that arrive while their operator is above potential 1."""
    char = full_potential_letter_char(player_data, item_id)
    if count > 0 and char is not None and char["potentialRank"] >= 1:
        record_opening_mission_progress(player_data, "FullPotentialOverflow", count)


def grant_mission_reward(player_data, reward, items, multiplier=1):
    kind, item_id = reward["type"], reward["id"]
    if kind in COSMETIC_TYPES:
        if reward["count"] > 0 and multiplier > 0 and grant_opening_cosmetic(
            player_data, kind, item_id, int(faketime()), source="mission"
        ) is CosmeticGrantResult.GRANTED:
            items.append({"type": kind, "id": item_id, "count": 1})
        return
    count = reward["count"] * multiplier
    if kind in ("UNI_COLLECTION", "STICKER", "MAGAZINE_LEAF"):
        if count > 0:
            (grant_mission_collection if kind == "UNI_COLLECTION" else grant_mission_gallery_item)(
                player_data, reward, items
            )
        return
    if kind == "VOUCHER_FULL_POTENTIAL":
        record_full_potential_letter(player_data, item_id, count)
    if kind == "ITEM_PACK":
        pack = const_json_loader[ITEM_TABLE]["itemPackInfos"][item_id]
        for _, item in pack["content"]:
            grant_mission_reward(player_data, item, items, count)
        return
    if kind == "CHAR":
        from ..user.operator_reward import award_opening_operator

        for _ in range(count):
            items.append({
                "type": kind, "id": item_id, "count": 1,
                "charGet": award_opening_operator(player_data, item_id),
            })
        return
    if kind == "CHAR_SKIN":
        if grant_opening_skin(player_data, item_id):
            items.append({"type": kind, "id": item_id, "count": 1})
        return
    if kind == "SO_CHAR_EXP":
        from ..special_operator.missions import gain_pinned_experience

        gain_pinned_experience(player_data, count)
    elif kind == "OPEN_SERVER_CREDIT":
        milestone = player_data["openServerV3"]["mission"]["milestone"]
        milestone["point"] += count
    elif kind == "DIAMOND":
        status = player_data["status"]
        status["androidDiamond"] += count
        status["iosDiamond"] += count
    elif kind in STATUS_REWARDS:
        status = player_data["status"]
        status[STATUS_REWARDS[kind]] += count
    elif kind in CONSUMABLE_REWARDS and (
        kind != "RENAMING_CARD" or item_id in OPENING_RENAME_CARD_IDS
    ):
        expiration = -1
        if kind == "AP_SUPPLY":
            expiration = (
                reward["ts"] if "ts" in reward and reward["ts"] > 0
                else int(faketime()) + 14 * DAY_SECONDS
            )
        elif kind == "RENAMING_CARD":
            expiration = rename_card_expiration(item_id, int(faketime()))
        grant_mission_consumable(player_data, item_id, count, expiration)
    elif kind == "FURN":
        from ..building.rooms import add_opening_furniture

        added = add_opening_furniture(player_data["building"]["furniture"], item_id, count)
        if added:
            items.append({"type": kind, "id": item_id, "count": added})
        return
    else:
        inventory = player_data["inventory"]
        inventory[item_id] = (inventory[item_id] if item_id in inventory else 0) + count
    items.append({"type": kind, "id": item_id, "count": count})


def claim_opening_mission(player_data, mission_id, rule, kind, items, refresh=True):
    missions = player_data["mission"]["missions"]
    if kind not in missions or mission_id not in missions[kind]:
        return False
    node = missions[kind][mission_id]
    if node["state"] != 2 or not all(
        progress["value"] >= progress["target"] for _, progress in node["progress"]
    ):
        return False
    if kind == "SPECIAL_OPERATOR_WEEKLY":
        from ..special_operator.missions import can_claim_weekly

        if not can_claim_weekly(player_data):
            return False
    for _, reward in rule["rewards"] or ():
        if reward["type"] == "CHAR":
            from ..user.operator_reward import award_opening_operator

            items.append({**reward.copy(), "charGet": award_opening_operator(player_data, reward["id"])})
        else:
            grant_mission_reward(player_data, reward, items)
    if kind in MISSION_PERIODS:
        rewards = player_data["mission"]["missionRewards"]
        point_key = "dailyPoint" if kind == "DAILY" else "weeklyPoint"
        rewards[point_key] += rule["periodicalPoint"]
    node["state"] = 3
    if refresh:
        refresh_opening_missions(player_data)
    return True


def claim_opening_main_missions(player_data):
    refresh_opening_missions(player_data)
    main = player_data["mission"]["missions"]["MAIN"]
    table = const_json_loader[MISSION_TABLE]
    rules = table["missions"]
    items = []
    # A claim refreshes and exposes the next main mission in table order.
    for mission_id, rule in rules:
        if rule["type"] != "MAIN" or (mission_id in main and main[mission_id]["state"] == 3):
            continue
        if not claim_opening_mission(player_data, mission_id, rule, "MAIN", items):
            break

    # One pass per chain level: a claim opens its successor only at the next refresh.
    claimed = True
    while claimed:
        claimed = False
        for _, group in table["missionGroups"]:
            prerequisite = group["preMissionGroup"]
            if group["type"] == "SUB" and prerequisite in main and main[prerequisite]["state"] == 3:
                for _, mission_id in group["missionIds"]:
                    claimed |= claim_opening_mission(
                        player_data, mission_id, rules[mission_id], "SUB", items, refresh=False
                    )
        if claimed:
            refresh_opening_missions(player_data)
    return items


def claim_opening_missions(player_data, mission_ids):
    refresh_opening_missions(player_data)
    regular = const_json_loader[MISSION_TABLE]["missions"]
    guide = newcomer_data()["missionData"]
    items = []
    for mission_id in mission_ids:
        if mission_id in guide:
            rule, kind = guide[mission_id], "GUIDE_V3"
        elif mission_id in regular:
            rule, kind = regular[mission_id], regular[mission_id]["type"]
        else:
            continue
        claim_opening_mission(player_data, mission_id, rule, kind, items)
    return items


def grant_side_story_furniture(player_data, reward, items):
    from ..building.rooms import ensure_opening_furniture_stock

    definitions = const_json_loader[BUILDING_DATA]["customData"]["furnitures"]
    item_id = reward["id"]
    if item_id not in definitions or definitions[item_id]["isOnly"] != 1:
        grant_mission_reward(player_data, reward, items)
        return
    furniture = player_data["building"]["furniture"]
    owned = furniture[item_id]["count"] if item_id in furniture else 0
    target = reward["count"]
    if ensure_opening_furniture_stock(furniture, item_id, target):
        items.append({**reward.copy(), "count": target - owned})


def claim_opening_side_story_missions(player_data, activity_id, mission_ids, *, response=None):
    play = _mission_play(activity_id)
    activity_items = {"ACTIVITY_ITEM"}
    if play is not None:
        activity_items.update(play.extra_item_types)
    timestamp = int(faketime())
    if activity_id not in live_side_stories(timestamp):
        return []
    rules = active_side_story_missions(player_data, timestamp, activity_id)
    if not rules:
        return []
    refresh_opening_missions(player_data, evaluate_medals=False)
    activity = player_data["mission"]["missions"]["ACTIVITY"]
    token_id = side_story_token_id(activity_id)
    shop_exists = bool(side_story_shop_id(activity_id))
    items = []
    claimed = False
    for mission_id in mission_ids:
        if not isinstance(mission_id, str) or mission_id not in rules or mission_id not in activity:
            continue
        mission = activity[mission_id]
        if mission["state"] != 2 or not all(
            progress["value"] >= progress["target"] for _, progress in mission["progress"]
        ):
            continue
        # Early events use NONE both for labels beside real rewards and for the event currency.
        rewards = [
            {**reward.copy(), "type": "ACTIVITY_ITEM"}
            if reward["type"] == "NONE" and token_id and reward["id"] == token_id else reward
            for _, reward in rules[mission_id]["rewards"]
            if reward["type"] != "NONE" or reward["count"] != 0
        ]
        if any(
            reward["type"] in activity_items
            and (not play.item_allowed(activity_id, reward) if play is not None and play.item_allowed is not None else
                 not shop_exists or reward["id"] != token_id or reward["count"] <= 0)
            for reward in rewards
        ):
            log_off(f"activity-mission:{mission_id}", "当前活动无法发放任务代币。")
            continue
        for reward in rewards:
            if reward["type"] in activity_items:
                if play is not None and play.grant_item is not None:
                    play.grant_item(player_data, activity_id, reward)
                    items.append(reward.copy())
                elif grant_side_story_token(player_data, reward["id"], reward["count"]):
                    items.append(reward.copy())
            elif reward["type"] == "CHAR":
                from ..user.operator_reward import award_opening_operator

                operator = award_opening_operator(player_data, reward["id"], timestamp)
                items.append({**reward.copy(), "charGet": operator})
            elif reward["type"] in ("FURN", "CHAR_SKIN", "NONE"):
                for grant in replicate_reward(player_data, activity_id, reward):
                    (grant_side_story_furniture if grant["type"] == "FURN" else grant_mission_reward)(
                        player_data, grant, items
                    )
            else:
                grant_mission_reward(player_data, reward, items)
        mission["state"] = 3
        record_opening_side_story_medal_claim(player_data, mission_id, timestamp, activity_id=activity_id)
        claimed = True
    if claimed:
        if play is not None and play.claimed is not None:
            play.claimed(player_data, activity_id)
        if response is not None and play is not None and play.claim_push is not None:
            play.claim_push(player_data, activity_id, items, response)
        refresh_opening_mission_medals(player_data, timestamp)
    return items


def claim_opening_mainline_outfit_group(player_data, group_id):
    for mission_group, rules in mainline_outfit_mission_groups():
        if mission_group == group_id:
            return claim_opening_missions(player_data, [rule["id"] for rule in rules])
    return []


def exchange_opening_mission_rewards(player_data, kind, wanted):
    refresh_opening_missions(player_data)
    timestamp = int(faketime())
    groups = get_periodic_groups(timestamp)
    if kind not in groups:
        return []
    ladder = get_periodic_rewards(kind, groups[kind][1], timestamp)
    rewards = player_data["mission"]["missionRewards"]
    bucket = rewards["rewards"][kind]
    point_key = "dailyPoint" if kind == "DAILY" else "weeklyPoint"
    selected = {
        ladder[entry]["id"] if isinstance(entry, int) and 0 <= entry < len(ladder)
        else entry
        for entry in wanted
    }
    items = []
    for reward in ladder:
        reward_id = reward["id"]
        if reward_id not in bucket or (selected and reward_id not in selected):
            continue
        if bucket[reward_id]:
            # The explicit exchange retry needs its display items after a lost response.
            if selected:
                items.extend(reward["rewards"].copy())
            continue
        cost = reward["periodicalPointCost"]
        if rewards[point_key] < cost:
            continue
        for _, item in reward["rewards"]:
            grant_mission_reward(player_data, item, items)
        rewards[point_key] -= cost
        bucket[reward_id] = 1
    return items
