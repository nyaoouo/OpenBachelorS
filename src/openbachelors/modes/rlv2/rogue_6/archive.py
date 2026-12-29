"""rogue_6 沉沦者的黑流树海: parts, 理想域 and 乌托邦 on the archive and the settlement page."""
from collections import Counter

from ....const.filepath import ROGUELIKE_TOPIC_TABLE
from ....util.const_json_loader import const_json_loader
from ..base import ArchivePage
from .portal_utopia import UTOPIAS, utopias_met
from .rules import BLACKFLOW_PORTAL, MEMORY_ZONE
from .scrap import BLACKFLOW_SCRAP, scrap_enrolled
from .weather import BLACKFLOW_WEATHER


HUNT_BADGE = "rogue_6_relic_fight_30"


def _badge_met(current, run):
    # The fact of an escaped pursuit is written only after the badge has been granted.
    accepted = run.get("acceptedBattleReports", ())
    escaped = any(fact["kind"] == "hunt_escape" and fact.get("reportId") in accepted for fact in run.get("facts", ()))
    return [HUNT_BADGE] if escaped else []


def _parts_met(current, run):
    start = current["game"]["start"]
    return [item_id for item_id in run.get(BLACKFLOW_SCRAP, {}).get("acquired", ()) if scrap_enrolled(item_id, start)]


def _parts_gained(current, run):
    # A run of an older version kept no repeats; those still held are counted here.
    held = current["module"]["scrap"]["inventory"].values() if "scrap" in current["module"] else ()
    return dict(Counter(run.get(BLACKFLOW_SCRAP, {}).get("acquired", ())) | Counter(part["id"] for part in held))


def _weathers_met(current, run):
    # Weather is visible on entry. The medal separately requires clearing the eye.
    facts = run.get("facts", ())
    visited = {f"zone_{fact['floor']}" for fact in facts if fact["kind"] == "floor_enter"} | {MEMORY_ZONE["id"]}
    seen = [
        state for state in run.get(BLACKFLOW_WEATHER, {}).get("floors", {}).values() if state["zoneId"] in visited
    ]
    seen += [fact for fact in facts if fact["kind"] == "weather_clear"]
    met = {state[name] for state in seen for name in ("mainId", "subId") if state.get(name)}
    return met.union(utopias_met(run.get(BLACKFLOW_PORTAL, {})))


def _weather_place(item_id):
    """The client reads 乌托邦 from `buff`, not from `weather`."""
    if UTOPIAS.get(item_id) is not None:
        return "collect", "buff"
    module = const_json_loader[ROGUELIKE_TOPIC_TABLE]["modules"]["rogue_6"]["weather"]
    return "collect", "weather", "main" if item_id in module["mainWeatherData"] else "sub"


def _legacies_gained(current, run):
    legacies = const_json_loader[ROGUELIKE_TOPIC_TABLE]["details"]["rogue_6"]["legacyItems"]
    return [
        item_id for fact in run.get("facts", ()) if fact["kind"] == "seed_identify"
        for item_id in fact.get("gains", ()) if item_id in legacies
    ]


ARCHIVE = (
    ArchivePage(page="relic", met=_badge_met, listed=lambda _: (HUNT_BADGE,)),
    ArchivePage(page="scrap", met=_parts_met),
    ArchivePage(page="weather", met=_weathers_met, place=_weather_place, parts=("main", "sub")),
)
ENDING_LISTS = {
    "scrapCounter": _parts_gained,
    "legacyList": _legacies_gained,
}
