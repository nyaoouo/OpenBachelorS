from collections import Counter

from ..const.filepath import MEDAL_TABLE, ROGUELIKE_TOPIC_TABLE
from .const_json_loader import const_json_loader
from .opening_guide import opening_items
from .opening_medals import award_opening_medal
from .opening_roguelike_band_unlock import opening_roguelike_medal_band_count
from .opening_roguelike_blackflow import BLACKFLOW_RULES
from .opening_roguelike_mizuki_battle import battle_journal
from .opening_roguelike_progress import ORDINARY_MODES


ROGUELIKE_MEDAL_RECORD = "opening_roguelike_medal_record"
ARCHIVE_ATTAINED = 2
BLACKFLOW_HUNT_BADGE = "rogue_6_relic_fight_30"
FACT_COUNTERS = {
    "scrap_move": ("rogue_6", "Rlv2MoveByScrap"),
    "weather_clear": ("rogue_6", "Rlv2KillWeather"),
    "yan_copper_draw": ("rogue_5", "Rlv2CopperDraw"),
    "yan_copper_redraw": ("rogue_5", "Rlv2CopperDraw"),
    "yan_sky_enter": ("rogue_5", "Rlv2SpecialZoneEnter"),
    "alchemy_complete": ("rogue_4", "UseAlchemy"),
}
STORED_COUNTERS = {
    "Rlv2PassNode", "Rlv2PassNodeStrict", "Rlv2Recruit",
    "Rlv2CompleteNodeMission", "Rlv2TotemResonance",
    *(template for _, template in FACT_COUNTERS.values()),
}
SUPPORTED_TEMPLATES = STORED_COUNTERS | {
    "Rlv2BpLevel", "Rlv2EndingCollect", "Rlv2EndingWithModeGrade", "Rlv2FinishBattleWithSpecChar",
    "Rlv2CollectRelic", "Rlv2GetTeamReward", "Rlv2UnlockBand", "Rlv2PassZone",
}


def _mapping(container, key):
    return container[key] if key in container and container[key] is not None else {}


def _archive_relics(theme):
    return _mapping(_mapping(_mapping(theme, "archiveComp"), "relic"), "relic")


def opening_roguelike_medal_squad(current, payload):
    journal = battle_journal(payload)
    squad = journal.get("squad") if isinstance(journal, dict) else None
    if not isinstance(squad, list):
        return []
    chars = current["troop"]["chars"]
    inst_ids = {str(slot["charInstId"]) for slot in squad if isinstance(slot, dict) and "charInstId" in slot}
    return sorted({chars[inst_id]["charId"] for inst_id in inst_ids if inst_id in chars})


def _record_collected_relics(theme, progress, record, facts, *, grouped=False, accepted_reports=()):
    archive = _archive_relics(theme)
    observed = set(record["relicList"])
    observed.update(fact["itemId"] for fact in facts if fact["kind"] == "item_gain" and fact["count"] > 0)
    if grouped:
        # A pursuit escape fact is written only after the badge has been granted.
        if any(
            fact["kind"] == "hunt_escape" and type(fact.get("count")) is int and fact["count"] == 1
            and fact.get("stageId") in theme["stages"] and isinstance(fact.get("reportId"), str)
            and fact["reportId"] and fact["reportId"] in accepted_reports
            for fact in facts
        ):
            observed.add(BLACKFLOW_HUNT_BADGE)
        # The archive has one base entry for each group of difficulty variants.
        for _, group in theme["difficultyUpgradeRelicGroups"]:
            variants = {entry["relicId"] for _, entry in group["relicData"]}
            if not variants.isdisjoint(observed):
                observed.update(item_id for item_id in variants if item_id in archive)
    for relic_id in sorted(item_id for item_id in observed if item_id in archive):
        _record_archive_item(progress["collect"], "relic", relic_id)


def _record_archive_item(collection, kind, item_id):
    if kind not in collection:
        collection[kind] = {}
    entries = collection[kind]
    if item_id not in entries or entries[item_id]["state"] != ARCHIVE_ATTAINED:
        entries[item_id] = {"state": ARCHIVE_ATTAINED, "progress": None}


def _record_blackflow_scrap(theme, collect, brief, run):
    from .opening_roguelike_blackflow_scrap import BLACKFLOW_SCRAP

    scraps = theme["archiveComp"]["scrap"]["scraps"]
    for item_id in run.get(BLACKFLOW_SCRAP, {}).get("acquired", ()):
        if item_id not in scraps:
            continue
        enroll = scraps[item_id]["enrollConditionId"]
        if enroll and (enroll not in theme["enrolls"] or theme["enrolls"][enroll]["enrollTime"] > brief["startTs"]):
            continue
        _record_archive_item(collect, "scrap", item_id)


def _record_blackflow_weather(theme, collect, facts, run):
    from .opening_roguelike_blackflow_weather import BLACKFLOW_WEATHER

    # Weather is visible on entry. The medal separately requires clearing the eye.
    visited = {"zone_" + str(fact["floor"]) for fact in facts if fact["kind"] == "floor_enter"}
    floors = run.get(BLACKFLOW_WEATHER, {}).get("floors", {})
    observed = [state for state in floors.values() if state["zoneId"] in visited]
    observed.extend(fact for fact in facts if fact["kind"] == "weather_clear")
    archive = theme["archiveComp"]["weather"]["weathers"]
    module = const_json_loader[ROGUELIKE_TOPIC_TABLE]["modules"]["rogue_6"]["weather"]
    for state in observed:
        for kind in ("main", "sub"):
            item_id = state.get(kind + "Id")
            if item_id and item_id in archive and item_id in module[kind + "WeatherData"]:
                if "weather" not in collect:
                    collect["weather"] = {"main": {}, "sub": {}}
                _record_archive_item(collect["weather"], kind, item_id)


def _run_action_counters(theme_id, facts):
    counters = Counter()
    blackflow = theme_id == "rogue_6"
    node_template = "Rlv2PassNodeStrict" if theme_id in ("rogue_5", "rogue_6") else "Rlv2PassNode"
    zone_nodes = set()
    known_floor_nodes = set()
    legacy_floor_nodes = set()
    for fact in facts:
        kind = fact["kind"]
        if blackflow:
            node_met = kind == "node_enter" and fact["nodeType"] != "EMPTY"
        else:
            node_met = kind == "node_complete" or (kind == "battle_finish" and fact["won"])
        if node_met and "floor" in fact and "nodeId" in fact:
            floor_node = (fact["floor"], fact["nodeId"])
            if fact.get("zoneIndex") is not None:
                zone_nodes.add((fact["zoneIndex"], fact["nodeId"]))
                known_floor_nodes.add(floor_node)
            else:
                legacy_floor_nodes.add(floor_node)
        if (kind == "recruit" and not fact["isUpgrade"]) or (blackflow and kind == "employ_hire"):
            template = "Rlv2Recruit"
        elif theme_id == "rogue_3" and kind == "totem_use" and fact.get("synergy") is True:
            template = "Rlv2TotemResonance"
        elif kind in FACT_COUNTERS and FACT_COUNTERS[kind][0] == theme_id:
            template = FACT_COUNTERS[kind][1]
        else:
            continue
        counters[template] += 1
    # Older facts without a physical zone cannot distinguish an auxiliary zone from its parent floor.
    nodes = len(zone_nodes) + len(legacy_floor_nodes - known_floor_nodes)
    if nodes:
        counters[node_template] = nodes
    return counters


def record_opening_roguelike_medal_run(player_data, theme, progress, brief, record, run):
    mode, preset = brief["mode"], brief["predefined"]
    ordinary = mode in ORDINARY_MODES and not preset
    month_team = mode == "MONTH_TEAM" and preset in theme["monthSquad"]
    if not (ordinary or month_team):
        return

    theme_id = brief["theme"]
    facts = run.get("facts", ())
    blackflow = (
        theme_id == "rogue_6" and mode == "NORMAL" and not preset
        and run.get(BLACKFLOW_RULES, {}).get("layoutVersion") == 2
    )
    _record_collected_relics(
        theme, progress, record, facts, grouped=blackflow, accepted_reports=run.get("acceptedBattleReports", ()),
    )
    if blackflow:
        _record_blackflow_scrap(theme, progress["collect"], brief, run)
        _record_blackflow_weather(theme, progress["collect"], facts, run)
    stored = player_data.extra_save.save_obj.setdefault(ROGUELIKE_MEDAL_RECORD, {}).setdefault(theme_id, {})
    counters = stored.setdefault("counts", {})
    for template, count in _run_action_counters(theme_id, facts).items():
        counters[template] = counters.get(template, 0) + count
    if theme_id == "rogue_2" and run.get("nodeMission", {}).get("phase") == "claimed":
        counters["Rlv2CompleteNodeMission"] = counters.get("Rlv2CompleteNodeMission", 0) + 1

    battle_wins = stored.setdefault("battles", {})
    relevant_ids = _battle_medal_characters(theme_id)
    for fact in facts:
        if fact["kind"] != "battle_finish" or not fact["won"]:
            continue
        # Keep wins by unique squad members, so two aliases never count as two wins.
        squad = fact.get("squad", ())
        selected = ",".join(sorted(relevant_ids.intersection(squad)))
        if selected:
            battle_wins[selected] = battle_wins.get(selected, 0) + 1

    cleared_zones = {fact["zoneId"] for fact in facts if fact["kind"] == "zone_exit"}
    ending = brief["ending"]
    if brief["success"] and ending in theme["endings"]:
        cleared_zones.add(brief["endZoneId"])
        if ordinary:
            grades = stored.setdefault("grades", {})
            grades[mode] = max(grades.get(mode, -1), brief["modeGrade"])
        else:
            monthly = stored.setdefault("monthEndings", [])
            if ending not in monthly:
                monthly.append(ending)
    zones = stored.setdefault("zones", {})
    for zone_id in cleared_zones:
        zones[zone_id] = zones.get(zone_id, 0) + 1


def _battle_medal_characters(theme_id):
    return {
        char_id
        for _, rule in const_json_loader[MEDAL_TABLE]["medalList"]
        if rule["template"] == "Rlv2FinishBattleWithSpecChar" and rule["unlockParam"][0] == theme_id
        for char_id in rule["unlockParam"].copy()[1:-1]
    }


def _collected_endings(theme, progress, stored):
    endings = set(stored.get("monthEndings", ()))
    by_mode = _mapping(_mapping(progress, "record"), "endingCnt")
    for mode in (*ORDINARY_MODES, "MONTH_TEAM"):
        endings.update(ending_id for ending_id, count in opening_items(_mapping(by_mode, mode)) if count > 0)
    return sum(ending_id in theme["endings"] for ending_id in endings)


def _ending_grade(progress, stored, allowed_modes):
    grades = stored.get("grades", {})
    top = max((grades.get(mode, -1) for mode in allowed_modes), default=-1)
    collected = _mapping(_mapping(progress, "collect"), "modeGrade")
    for mode in allowed_modes:
        for grade, row in opening_items(_mapping(collected, mode)):
            if "progress" in row and row["progress"] is not None and row["progress"].copy() == [1, 1]:
                top = max(top, int(grade))
    if "NORMAL" in allowed_modes:
        band_grade = _mapping(_mapping(progress, "record"), "bandGrade")
        top = max(top, max((grade for _, scores in opening_items(band_grade)
                            for _, grade in opening_items(scores)), default=-1))
    return top


def _condition_met(player_data, theme_id, template, args, theme, progress, stored):
    target = int(args[-1])
    if template == "Rlv2BpLevel":
        bp = _mapping(progress, "bp")
        return "point" in bp and any(
            row["level"] == target and bp["point"] >= row["tokenNum"] for _, row in theme["milestones"]
        )
    if template == "Rlv2EndingCollect":
        return _collected_endings(theme, progress, stored) >= target
    if template == "Rlv2EndingWithModeGrade":
        return _ending_grade(progress, stored, args[0].split(",")) >= target
    if template == "Rlv2CollectRelic":
        relics = _mapping(_mapping(progress, "collect"), "relic")
        archive = _archive_relics(theme)
        return sum(row["state"] == ARCHIVE_ATTAINED and relic_id in archive
                   for relic_id, row in opening_items(relics)) >= target
    if template == "Rlv2GetTeamReward":
        rewards = _mapping(_mapping(progress, "monthTeam"), "reward")
        return sum(bool(claimed) and team_id in theme["monthSquad"]
                   for team_id, claimed in opening_items(rewards)) >= target
    if template == "Rlv2UnlockBand":
        return opening_roguelike_medal_band_count(player_data, theme_id, theme, progress) >= target
    if template == "Rlv2PassZone":
        return stored.get("zones", {}).get(args[0], 0) >= target
    if template == "Rlv2FinishBattleWithSpecChar":
        chars = set(args[:-1])
        return sum(count for squad, count in stored.get("battles", {}).items()
                   if chars.intersection(squad.split(","))) >= target
    return template in STORED_COUNTERS and stored.get("counts", {}).get(template, 0) >= target


def refresh_opening_roguelike_medals(player_data, timestamp, theme_id=None):
    outer = _mapping(player_data["rlv2"], "outer")
    if not outer:
        return
    details = const_json_loader[ROGUELIKE_TOPIC_TABLE]["details"]
    extra = player_data.extra_save.save_obj
    stored = extra.get(ROGUELIKE_MEDAL_RECORD, {})
    eligible = []
    scoped_ids = set()
    suites = []
    for _, rule in const_json_loader[MEDAL_TABLE]["medalList"]:
        template = rule["template"]
        if template is None and rule["medalType"] == "rogueMedal" and rule["preMedalIdList"]:
            suites.append(rule)
        if template not in SUPPORTED_TEMPLATES:
            continue
        theme, *args = rule["unlockParam"].copy()
        if theme not in outer or theme not in details or (theme_id is not None and theme != theme_id):
            continue
        scoped_ids.add(rule["medalId"])
        if _condition_met(player_data, theme, template, args, details[theme], outer[theme], stored.get(theme, {})):
            eligible.append(rule)
    # A difficulty coating checks the base medal, including when both qualify in the same run.
    for rule in sorted(eligible, key=lambda rule: bool(rule["originMedal"])):
        award_opening_medal(player_data, rule, timestamp)
    for rule in suites:
        if scoped_ids.intersection(rule["preMedalIdList"].copy()):
            award_opening_medal(player_data, rule, timestamp)
