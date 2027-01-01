from collections import Counter
from functools import cache

from ...const.filepath import MEDAL_TABLE, ROGUELIKE_TOPIC_TABLE
from ...util.const_json_loader import const_json_loader
from ...user.guide import mapping_items
from ...medals.award import award_opening_medal
from .squad_unlock import roguelike_medal_band_count
from . import THEMES, theme_of
from .archive import ATTAINED, archive_page
from .battle_report import battle_journal
from .progress import ORDINARY_MODES
from .seed_mode import typed_seed


ROGUELIKE_MEDAL_RECORD = "opening_roguelike_medal_record"
COMMON_TEMPLATES = {
    "Rlv2BpLevel", "Rlv2EndingCollect", "Rlv2EndingWithModeGrade", "Rlv2FinishBattleWithSpecChar",
    "Rlv2CollectRelic", "Rlv2GetTeamReward", "Rlv2UnlockBand", "Rlv2PassZone",
}


@cache
def _stored_counters():
    """The templates judged from counts that settled runs add up."""
    return frozenset({"Rlv2PassNode", "Rlv2Recruit"}).union(*(
        (theme.node_medal, *theme.medal_facts.values(), *theme.run_medals) for theme in THEMES
    ))


def medal_templates():
    """The medal templates the mode judges."""
    return COMMON_TEMPLATES | _stored_counters()


def _mapping(container, key):
    return container[key] if key in container and container[key] is not None else {}


def roguelike_medal_squad(current, payload):
    journal = battle_journal(payload)
    squad = journal.get("squad") if isinstance(journal, dict) else None
    if not isinstance(squad, list):
        return []
    chars = current["troop"]["chars"]
    inst_ids = {str(slot["charInstId"]) for slot in squad if isinstance(slot, dict) and "charInstId" in slot}
    return sorted({chars[inst_id]["charId"] for inst_id in sorted(inst_ids) if inst_id in chars})


def _run_action_counters(theme_id, facts):
    counters = Counter()
    own = theme_of(theme_id)
    zone_nodes = set()
    known_floor_nodes = set()
    legacy_floor_nodes = set()
    for fact in facts:
        kind = fact["kind"]
        if own.counts_nodes_on_entry:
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
        if kind == "recruit" and not fact["isUpgrade"]:
            template = "Rlv2Recruit"
        elif kind in own.medal_facts and (own.medal_fact_met is None or own.medal_fact_met(fact)):
            template = own.medal_facts[kind]
        else:
            continue
        counters[template] += 1
    # Older facts without a physical zone cannot distinguish an auxiliary zone from its parent floor.
    nodes = len(zone_nodes) + len(legacy_floor_nodes - known_floor_nodes)
    if nodes:
        counters[own.node_medal] = nodes
    return counters


def recruited(facts):
    return sum(fact["kind"] == "recruit" and not fact["isUpgrade"] for fact in facts)


def passed_zones(theme, brief, facts):
    zones = {fact["zoneId"] for fact in facts if fact["kind"] == "zone_exit"}
    if brief["success"] and brief["ending"] in theme["endings"]:
        zones.add(brief["endZoneId"])
    return zones


def _count_run_medals(counters, own, run, templates):
    for template in templates:
        if own.run_medals[template](run):
            counters[template] = counters.get(template, 0) + 1


def record_roguelike_medal_run(player_data, theme, brief, run):
    mode, preset = brief["mode"], brief["predefined"]
    ordinary = mode in ORDINARY_MODES and not preset
    month_team = mode == "MONTH_TEAM" and preset in theme["monthSquad"]
    theme_id = brief["theme"]
    own = theme_of(theme_id)
    investigation = mode == "CHALLENGE" and bool(own.investigation_medals)
    if not (ordinary or month_team or investigation) or typed_seed(brief):
        return

    facts = run.get("facts", ())
    stored = player_data.extra_save.save_obj.setdefault(ROGUELIKE_MEDAL_RECORD, {}).setdefault(theme_id, {})
    counters = stored.setdefault("counts", {})
    if investigation:
        return _count_run_medals(counters, own, run, own.investigation_medals)
    for template, count in _run_action_counters(theme_id, facts).items():
        counters[template] = counters.get(template, 0) + count
    _count_run_medals(counters, own, run, own.run_medals)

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

    ending = brief["ending"]
    if brief["success"] and ending in theme["endings"]:
        if ordinary:
            grades = stored.setdefault("grades", {})
            grades[mode] = max(grades.get(mode, -1), brief["modeGrade"])
        else:
            monthly = stored.setdefault("monthEndings", [])
            if ending not in monthly:
                monthly.append(ending)
    zones = stored.setdefault("zones", {})
    for zone_id in passed_zones(theme, brief, facts):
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
        endings.update(ending_id for ending_id, count in mapping_items(_mapping(by_mode, mode)) if count > 0)
    return sum(ending_id in theme["endings"] for ending_id in endings)


def _ending_grade(progress, stored, allowed_modes):
    grades = stored.get("grades", {})
    top = max((grades.get(mode, -1) for mode in allowed_modes), default=-1)
    collected = _mapping(_mapping(progress, "collect"), "modeGrade")
    for mode in allowed_modes:
        for grade, row in mapping_items(_mapping(collected, mode)):
            if "progress" in row and row["progress"] is not None and row["progress"].copy() == [1, 1]:
                top = max(top, int(grade))
    if "NORMAL" in allowed_modes:
        band_grade = _mapping(_mapping(progress, "record"), "bandGrade")
        top = max(top, max((grade for _, scores in mapping_items(band_grade)
                            for _, grade in mapping_items(scores)), default=-1))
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
        archive = archive_page(theme, "relic")
        return sum(row["state"] == ATTAINED and relic_id in archive
                   for relic_id, row in mapping_items(relics)) >= target
    if template == "Rlv2GetTeamReward":
        rewards = _mapping(_mapping(progress, "monthTeam"), "reward")
        return sum(bool(claimed) and team_id in theme["monthSquad"]
                   for team_id, claimed in mapping_items(rewards)) >= target
    if template == "Rlv2UnlockBand":
        return roguelike_medal_band_count(player_data, theme_id, theme, progress) >= target
    if template == "Rlv2PassZone":
        return stored.get("zones", {}).get(args[0], 0) >= target
    if template == "Rlv2FinishBattleWithSpecChar":
        chars = set(args[:-1])
        return sum(count for squad, count in stored.get("battles", {}).items()
                   if chars.intersection(squad.split(","))) >= target
    return template in _stored_counters() and stored.get("counts", {}).get(template, 0) >= target


def refresh_roguelike_medals(player_data, timestamp, theme_id=None):
    outer = _mapping(player_data["rlv2"], "outer")
    if not outer:
        return
    details = const_json_loader[ROGUELIKE_TOPIC_TABLE]["details"]
    extra = player_data.extra_save.save_obj
    stored = extra.get(ROGUELIKE_MEDAL_RECORD, {})
    eligible = []
    scoped_ids = set()
    suites = []
    supported = COMMON_TEMPLATES | _stored_counters()
    for _, rule in const_json_loader[MEDAL_TABLE]["medalList"]:
        template = rule["template"]
        if template is None and rule["medalType"] == "rogueMedal" and rule["preMedalIdList"]:
            suites.append(rule)
        if template not in supported:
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
