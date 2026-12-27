"""rogue_6 沉沦者的黑流树海: what a settled run adds to the archive besides its relics."""
from ....const.filepath import ROGUELIKE_TOPIC_TABLE
from ....util.const_json_loader import const_json_loader
from ..medals import _record_collected_relics, archive_relics, record_archive_item
from ..progress import ordinary_map
from .portal_utopia import utopias_met
from .rules import BLACKFLOW_PORTAL, BLACKFLOW_RULES, MEMORY_ZONE
from .scrap import BLACKFLOW_SCRAP
from .weather import BLACKFLOW_WEATHER


BLACKFLOW_HUNT_BADGE = "rogue_6_relic_fight_30"


def _add_grouped_relics(theme, observed, facts, accepted_reports):
    # A pursuit escape fact is written only after the badge has been granted.
    if any(
        fact["kind"] == "hunt_escape" and type(fact.get("count")) is int and fact["count"] == 1
        and fact.get("stageId") in theme["stages"] and isinstance(fact.get("reportId"), str)
        and fact["reportId"] and fact["reportId"] in accepted_reports
        for fact in facts
    ):
        observed.add(BLACKFLOW_HUNT_BADGE)
    # The archive has one base entry for each group of difficulty variants.
    archive = archive_relics(theme)
    for _, group in theme["difficultyUpgradeRelicGroups"]:
        variants = {entry["relicId"] for _, entry in group["relicData"]}
        if not variants.isdisjoint(observed):
            observed.update(item_id for item_id in variants if item_id in archive)


def _record_scrap(theme, collect, brief, run):
    scraps = theme["archiveComp"]["scrap"]["scraps"]
    for item_id in run.get(BLACKFLOW_SCRAP, {}).get("acquired", ()):
        if item_id not in scraps:
            continue
        enroll = scraps[item_id]["enrollConditionId"]
        if enroll and (enroll not in theme["enrolls"] or theme["enrolls"][enroll]["enrollTime"] > brief["startTs"]):
            continue
        record_archive_item(collect, "scrap", item_id)


def _record_weather(theme, collect, facts, run):
    # Weather is visible on entry. The medal separately requires clearing the eye.
    visited = {"zone_" + str(fact["floor"]) for fact in facts if fact["kind"] == "floor_enter"} | {MEMORY_ZONE["id"]}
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
                record_archive_item(collect["weather"], kind, item_id)


def _record_utopias(theme, collect, run):
    for utopia in utopias_met(run.get(BLACKFLOW_PORTAL, {})):
        if utopia in theme["variationData"]:
            # The weather page of the client reads them from `buff`, not from `weather`.
            record_archive_item(collect, "buff", utopia)


def collect_run(theme, progress, brief, record, run):
    """A run on the ordinary map archives relic variants as one entry each and has scrap and weather pages."""
    facts = run.get("facts", ())
    ordinary = ordinary_map(brief) and BLACKFLOW_RULES in run
    _record_collected_relics(
        theme, progress, record, facts, accepted_reports=run.get("acceptedBattleReports", ()),
        add_seen=_add_grouped_relics if ordinary else None,
    )
    if ordinary:
        _record_scrap(theme, progress["collect"], brief, run)
        _record_weather(theme, progress["collect"], facts, run)
        _record_utopias(theme, progress["collect"], run)
