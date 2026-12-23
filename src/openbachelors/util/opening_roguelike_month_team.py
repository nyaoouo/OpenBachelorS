from dataclasses import replace
from datetime import datetime, timedelta
from hashlib import sha256
from re import search
from zipfile import BadZipFile

from ..const.filepath import CHARACTER_TABLE, CHAR_PATCH_TABLE, RES_EXCEL_DIRPATH, ROGUELIKE_TOPIC_TABLE
from .const_json_loader import const_json_loader
from .helper import decode_battle_replay, get_char_num_id
from .opening_mission import grant_mission_reward
from .opening_roguelike_meta import sync_opening_roguelike_talent_points
from .opening_roguelike_recruit import base_recruit_hope
from .resource_runtime_state import active_resources
from .run_random import choice
from .schedule_inertia import EveryMonths, anchor, next_repeat
from .stock_base import log_off


MONTH_TEAM = "MONTH_TEAM"
MONTH_TEAM_BP_ELIGIBLE = "monthTeamBpEligible"
SKILL_TABLE = RES_EXCEL_DIRPATH + "skill_table.json"
# Match the published starting collectible names to the versioned item IDs.
MONTH_TEAM_RELICS = {
    "rogue_1": ("m07", "r05", "q31", "r35", "q07", "q33", "r29", "n09"),
    "rogue_2": ("fight_127", "fight_107", "fight_130", "fight_30",
                "fight_85", "fight_80", "fight_54", "fight_132"),
    "rogue_3": ("legacy_122", "hand_3", "legacy_143", "explore_3",
                "legacy_157", "fight_18", "legacy_161", "fight_26"),
    "rogue_4": ("fight_11", "fight_5", "fight_2", "legacy_149",
                "legacy_76", "fight_19", "fight_3", "fight_15"),
    "rogue_5": ("fight_15", "blockg_2", "legacy_18", "legacy_46",
                "fight_2", "legacy_80", "fight_4", "legacy_57"),
    "rogue_6": ("legacy_21", "fight_25", "legacy_79", "hand_5", "fight_1", "legacy_56"),
}
# The localized task text identifies deployments of these exact token actors.
MONTH_TEAM_DEPLOY_TOKENS = {
    "char_249_mlyss": ("缪尔赛思的战术点", "token_10030_mlyss_wtrman"),
    "char_003_kalts": ("Mon3tr", "token_10002_kalts_mon3tr"),
}
TICKET_POOLS = (
    ("sniper", "caster", "support", "medic"),
    ("pioneer", "warrior", "tank", "special"),
)


def opening_month_team_init(theme, team_id, grade):
    teams = theme["monthSquad"]
    if not isinstance(team_id, str) or team_id not in teams:
        return None
    return next(
        (row for _, row in theme["init"] if row["modeId"] == MONTH_TEAM
         and row["modeGrade"] == grade and row["predefinedId"] == team_id),
        None,
    )


def opening_month_team_relic(theme_id, team_id):
    """The starting relic of a squad; None while its name is not known, for the tables do not hold it."""
    suffixes = MONTH_TEAM_RELICS.get(theme_id, ())
    index = int(team_id.rsplit("_", 1)[-1]) - 1
    relic = f"{theme_id}_relic_{suffixes[index]}" if 0 <= index < len(suffixes) else None
    if relic in const_json_loader[ROGUELIKE_TOPIC_TABLE]["details"][theme_id]["relics"]:
        return relic
    log_off(f"month-team-relic:{theme_id}:{team_id}", "本期月度小队的初始收藏品未知，开局不发放。")
    return None


def _month_team_active(topic, team, timestamp):
    return max(topic["startTime"], team["startTime"]) <= timestamp < team["endTime"]


def _month_team_target(team):
    if team["zoneId"]:
        return int(team["zoneId"].rsplit("_", 1)[-1])
    return int(search(r"[0-9]+", team["taskDes"]).group())


def _calendar_month(timestamp):
    wall = datetime(1970, 1, 1) + timedelta(seconds=timestamp + 8 * 3600)
    return wall.year * 12 + wall.month


def month_inertia(theme_id, topic, detail):
    updates = [row for _, row in detail["updates"]]
    squads = list(detail["monthSquad"])
    stop = topic["fullStoredTime"]
    try:
        spans = [(row["topicUpdateTime"], row["topicEndTime"] - 1) for row in updates]
        last_end = anchor([*spans, *((row["startTime"], row["endTime"] - 1) for _, row in squads)])
        if last_end is not None and last_end + 1 >= stop:
            return
        if len(spans) < 2:
            raise ValueError
        months = _calendar_month(spans[-1][0]) - _calendar_month(spans[-2][0])
        if months <= 0:
            raise ValueError
    except (KeyError, OverflowError, TypeError, ValueError):
        log_off("inertia-roguelike", f"{theme_id} 的月度轮换模板无效。")
        return

    template, cadence = spans[-1:], EveryMonths(months)
    timestamp = last_end
    while (occ := next_repeat(template, cadence, timestamp, after=last_end)) is not None and occ.start < stop:
        timestamp = occ.start
        if not squads or occ.cycle > len(updates):
            log_off("inertia-roguelike", f"{theme_id} 缺少月度轮换记录（第 {occ.cycle} 轮）。")
            continue
        team_id, team = squads[(occ.cycle - 1) % len(squads)]
        update = updates[occ.cycle - 1]
        if last_end in (team["endTime"] - 1, update["topicEndTime"] - 1):
            log_off("inertia-roguelike", f"{theme_id} 第 {occ.cycle} 轮会覆盖最后一期正式月度记录。")
            continue
        yield replace(occ, end=min(occ.end, stop - 1)), team_id, update


def delivered_month(theme_id, topic, detail, timestamp):
    publication = active_resources()
    if publication is None or not topic["startTime"] <= timestamp < topic["fullStoredTime"]:
        return None
    record = publication.settings.get("roguelikeMonthInertia")
    starts = record.get(theme_id) if isinstance(record, dict) else None
    if not isinstance(starts, list):
        return None
    delivered = {start for start in starts if type(start) is int}
    if not delivered:
        return None
    return next(
        (entry for entry in month_inertia(theme_id, topic, detail)
         if entry[0].start in delivered and entry[0].start <= timestamp <= entry[0].end),
        None,
    )


def start_opening_month_team(game, run_progress):
    table = const_json_loader[ROGUELIKE_TOPIC_TABLE]
    theme_id, team_id, timestamp = game["theme"], game["predefined"], game["start"]
    topic, detail = table["topics"][theme_id], table["details"][theme_id]
    delivered = delivered_month(theme_id, topic, detail, timestamp)
    run_progress[MONTH_TEAM_BP_ELIGIBLE] = (
        (delivered is not None and delivered[1] == team_id)
        or _month_team_active(topic, detail["monthSquad"][team_id], timestamp)
    )


def refresh_opening_month_teams(theme_id, theme, progress, timestamp):
    modes = progress["collect"]["mode"]
    topic = const_json_loader[ROGUELIKE_TOPIC_TABLE]["topics"][theme_id]
    archived = timestamp >= topic["fullStoredTime"]
    valid = []
    if MONTH_TEAM in modes and modes[MONTH_TEAM]["state"] >= 1:
        occurrence = delivered_month(theme_id, topic, theme, timestamp)
        if occurrence is not None:
            valid = [occurrence[1]]
        else:
            valid = [
                team_id for team_id, team in theme["monthSquad"]
                if _month_team_active(topic, team, timestamp)
                or (archived and timestamp >= team["startTime"])
            ]
    if "monthTeam" not in progress:
        progress["monthTeam"] = {"valid": valid, "reward": {}, "mission": {}}
    month = progress["monthTeam"]
    if "valid" not in month or month["valid"].copy() != valid:
        month["valid"] = valid
    for name in ("reward", "mission"):
        if name not in month:
            month[name] = {}
    for team_id in valid:
        team = theme["monthSquad"][team_id]
        if not team["zoneId"] and team_id not in month["mission"]:
            month["mission"][team_id] = [0, _month_team_target(team)]


def opening_month_team_pending(theme_id, team, init, band_choices):
    presets = const_json_loader[ROGUELIKE_TOPIC_TABLE]["constant"]["predefinedChars"]
    characters = [
        {
            "charId": member["teamCharId"],
            "tmplId": member["teamTmplId"],
            "uniEquipIdOfChar": presets[member["teamTmplId"] or member["teamCharId"]]["uniEquipId"],
            "type": "MONTHLY",
        }
        for _, member in team["teamChars"]
    ]
    steps = [("GAME_INIT_TEAM", "initTeam", {"chars": characters, "team": team["id"]})]
    if relic := opening_month_team_relic(theme_id, team["id"]):
        steps.append(("GAME_INIT_MODE_RELIC", "initModeRelic", {"items": [relic]}))
    steps.append(("GAME_INIT_RELIC", "initRelic", {"items": band_choices}))
    if init["initialRecruitGroup"] is not None and len(init["initialRecruitGroup"]):
        steps.append(("GAME_INIT_RECRUIT", "initRecruit", {
            "tickets": [], "showChar": [], "team": team["id"],
        }))
    return [
        {"index": f"e_{index}", "type": kind,
         "content": {key: {"step": [index + 1, len(steps)], **value}}}
        for index, (kind, key, value) in enumerate(steps)
    ]


def opening_month_team_tickets(theme_id):
    return [f"{theme_id}_recruit_ticket_{choice(pool)}" for pool in TICKET_POOLS]


def install_opening_month_team_chars(current, template_roster, members, degrade):
    troop = current["troop"]["chars"]
    characters = const_json_loader[CHARACTER_TABLE]
    for index, member in enumerate(members, 1):
        inst_id = str(index)
        char_id = member["charId"]
        template_id = member["tmplId"]
        character = template_roster[str(get_char_num_id(char_id))].copy()
        degrade(character)
        character["level"] = characters[char_id]["phases"][character["evolvePhase"]]["maxLevel"]
        card = character
        if template_id:
            character["currentTmpl"] = template_id
            card = character["tmpl"][template_id]
        if member["uniEquipIdOfChar"] in card["equip"]:
            card["currentEquip"] = member["uniEquipIdOfChar"]
        character.update(
            instId=inst_id, troopInstId=inst_id, type="MONTHLY",
            upgradeLimited=True, upgradePhase=0, isUpgrade=False, isCure=False,
            population=0, charBuff=[],
        )
        troop[inst_id] = character


def opening_month_team_promotions(current, template_roster, profession):
    if current["game"]["mode"] != MONTH_TEAM:
        return []
    characters = const_json_loader[CHARACTER_TABLE]
    patches = const_json_loader[CHAR_PATCH_TABLE]["patchChars"]
    promotions = []
    for inst_id, owned in current["troop"]["chars"]:
        if owned["type"] != "MONTHLY" or not owned["upgradeLimited"]:
            continue
        char_id = owned["charId"]
        template_id = owned["currentTmpl"] if "currentTmpl" in owned else char_id
        definition = patches[template_id] if template_id in patches else characters[char_id]
        if definition["profession"] != profession:
            continue
        promoted = template_roster[str(get_char_num_id(char_id))].copy()
        if promoted["evolvePhase"] <= owned["evolvePhase"]:
            continue
        if "tmpl" in promoted:
            promoted["currentTmpl"] = template_id
            promoted["tmpl"][template_id]["currentEquip"] = owned["tmpl"][template_id]["currentEquip"]
        else:
            promoted["currentEquip"] = owned["currentEquip"]
        rarity = characters[char_id]["rarity"]
        hope = base_recruit_hope(current["game"]["theme"], rarity, upgrade=True)
        promoted.update(
            troopInstId=inst_id, type="MONTHLY", upgradeLimited=False, upgradePhase=1,
            isUpgrade=True, isCure=False, population=hope, charBuff=owned["charBuff"].copy(),
        )
        promotions.append(promoted)
    return promotions


def opening_month_team_promotion_slot(current, selection):
    if current["game"]["mode"] != MONTH_TEAM or not selection["isUpgrade"]:
        return None
    inst_id = selection["troopInstId"]
    troop = current["troop"]["chars"]
    if inst_id not in troop:
        return None
    owned = troop[inst_id]
    if (
        owned["type"] == "MONTHLY" and owned["charId"] == selection["charId"]
        and owned["upgradeLimited"] and owned["evolvePhase"] < selection["evolvePhase"]
    ):
        return inst_id
    return None


def opening_month_team_skill_goal(team):
    description = team["taskDes"]
    if not description or not description.startswith("累计开启"):
        return None
    skill_name = description.split("的", 1)[1].strip("“”")
    member = team["teamChars"][0]
    char_id = member["teamTmplId"] or member["teamCharId"]
    characters = const_json_loader[CHARACTER_TABLE]
    skills = const_json_loader[SKILL_TABLE]
    matches = [
        skill["skillId"] for _, skill in characters[char_id]["skills"]
        if skills[skill["skillId"]]["levels"][0]["name"].strip("“”") == skill_name
    ]
    return matches[0] if len(matches) == 1 else None


def opening_month_team_deploy_goal(team):
    match = search(r"^累计部署[0-9]+次(.+)$", team["taskDes"] or "")
    if not match:
        return ()
    member = team["teamChars"][0]
    char_id, template = member["teamCharId"], member["teamTmplId"]
    characters = const_json_loader[CHARACTER_TABLE]
    subject = match.group(1)
    if subject == characters[char_id]["name"]:
        return (char_id, template) if template else (char_id,)
    token = MONTH_TEAM_DEPLOY_TOKENS.get(char_id)
    if token and subject == token[0] and token[1] in characters[char_id]["displayTokenDict"]:
        return (token[1],)
    return ()


def record_opening_month_team_battle(current, theme, progress, stage_id, payload):
    team = theme["monthSquad"][current["game"]["predefined"]]
    skill_id = opening_month_team_skill_goal(team)
    deploy_ids = opening_month_team_deploy_goal(team)
    replay = payload.get("battleLog")
    if not replay or (skill_id is None and not deploy_ids):
        return
    digest = sha256(replay.encode()).hexdigest()
    if digest in progress.get("monthTeamBattleLogs", ()):
        return

    try:
        journal = decode_battle_replay(replay)["journal"]
        if journal["metadata"].get("stageId") != stage_id:
            return
        char_id = team["teamChars"][0]["teamCharId"]
        members = [
            (inst_id, card) for inst_id, card in current["troop"]["chars"]
            if card["type"] == "MONTHLY" and card["charId"] == char_id
        ]
        if len(members) != 1:
            return
        inst_id, card = members[0]
        selected = [
            entry for entry in journal["squad"]
            if str(entry["charInstId"]) == inst_id and not entry.get("isAssistChar")
        ]
        if len(selected) != 1 or (skill_id is not None and selected[0]["skillId"] != skill_id):
            return
        current_template = card["currentTmpl"] if "currentTmpl" in card else None
        if selected[0].get("tmplId") not in (None, "", char_id, current_template):
            return
        if skill_id is not None:
            skill_card = card["tmpl"][current_template] if current_template else card
            if not any(
                skill["skillId"] == skill_id and skill["unlock"]
                for _, skill in skill_card["skills"]
            ):
                return
            actor_ids = {char_id}
            if current_template:
                actor_ids.add(current_template)
            operations = (2, "SKILL")
        else:
            actor_ids = deploy_ids
            operations = (0, "SPAWN")
        # The native client appends these operations after a successful manual action.
        count = sum(
            1 for entry in journal["logs"]
            if entry["op"] in operations
            and entry["signiture"]["charId"] in actor_ids
        )
    except (BadZipFile, IndexError, KeyError, TypeError, ValueError):
        return
    if count:
        progress.setdefault("monthTeamBattleLogs", []).append(digest)
        progress["monthTeamActions"] = progress.get("monthTeamActions", 0) + count


def _record_month_chat(theme, progress, team, floor):
    chat_id = team["chatId"]
    collect = progress["collect"]
    if "chat" not in collect:
        collect["chat"] = {}
    if "chatV2" not in collect:
        collect["chatV2"] = {}
    chat, zones = collect["chat"], collect["chatV2"]
    previous_floor = chat[chat_id] if chat_id in chat else 0
    if floor > previous_floor:
        chat[chat_id] = floor
    previous_zones = zones[chat_id].copy() if chat_id in zones else []
    unlocked = [
        item["chatZoneId"] for _, item in theme["archiveComp"]["chat"]["chat"][chat_id]["chatItemList"]
        if item["floor"] <= floor and item["chatZoneId"] not in previous_zones
    ]
    if unlocked:
        zones[chat_id] = previous_zones + unlocked


def _month_team_mission_status(month, team, earned, *, started):
    team_id = team["id"]
    target = _month_team_target(team)
    mission, claimed = month["mission"], month["reward"]
    prior = mission[team_id][0] if team_id in mission else 0
    before = team_id in claimed and bool(claimed[team_id])
    value = prior
    if started:
        value = max(prior, earned) if team["zoneId"] else prior + earned
    value = target if before else min(value, target)
    return {"before": before, "complete": before or value >= target, "process": [value, target]}


def project_opening_month_team_ending(current, theme, progress, actions):
    team_id = current["game"]["predefined"]
    player = current["player"]
    if (team_id not in theme["monthSquad"] or "monthTeam" not in progress
            or ("innerMission" in player and player["innerMission"])):
        return
    team = theme["monthSquad"][team_id]
    if team["zoneId"]:
        return
    status = _month_team_mission_status(
        progress["monthTeam"], team, actions, started=bool(len(current["map"]["zones"])),
    )
    # The ending view caches this current-run progress before calling gameSettle.
    player["innerMission"] = [{"progress": status["process"]}]


def settle_opening_month_team(player_data, theme, progress, brief, timestamp, *, started, actions=0, bp_eligible=None):
    if brief["mode"] != MONTH_TEAM or brief["predefined"] not in theme["monthSquad"]:
        return None
    theme_id, team_id = brief["theme"], brief["predefined"]
    team = theme["monthSquad"][team_id]
    refresh_opening_month_teams(theme_id, theme, progress, timestamp)
    month = progress["monthTeam"]
    earned = brief["level"] if team["zoneId"] else actions
    status = _month_team_mission_status(month, team, earned, started=started)
    if started:
        _record_month_chat(theme, progress, team, brief["level"])
        month["mission"][team_id] = status["process"]

    bp = progress["bp"]
    bp_before = bp["point"]
    gp_before = progress["buff"]["pointOwned"]
    items = []
    if started and status["complete"] and not status["before"]:
        for _, item in team["items"]:
            grant_mission_reward(player_data, item, items)
        if bp_eligible is None:
            topic = const_json_loader[ROGUELIKE_TOPIC_TABLE]["topics"][theme_id]
            bp_eligible = _month_team_active(topic, team, brief["startTs"])
        if bp_eligible:
            bp["point"] += team["tokenRewardNum"]
            sync_opening_roguelike_talent_points(player_data, theme_id)
        month["reward"][team_id] = 1
    return {
        "bp": {"cnt": bp["point"] - bp_before, "from": bp_before, "to": bp["point"]},
        "gp": progress["buff"]["pointOwned"] - gp_before,
        "items": items,
        "mission": status,
    }
