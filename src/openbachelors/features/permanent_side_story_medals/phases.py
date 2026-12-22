import hashlib
import json
import re
from collections.abc import Mapping
from dataclasses import dataclass
from functools import cache

from ...const.filepath import RETRO_TABLE, ZONE_TABLE
from ...util.const_json_loader import const_json_loader
from ...util.opening_retro import CHALLENGE_DIFFICULTIES, opening_retro_trail
from ...util.opening_side_story_reopen import ReopenWindow
from . import availability
from .catalog import MedalSuite, permanent_medal_catalog


PHASE_TIERS = ("I", "II", "III")
TIER_TEMPLATES = {"I": "GotCharsBeforeTime", "II": "MissionCompleteSome", "III": "ActivityCoinCost"}
# Medals whose gameplay the permanent version lacks, given as a tier III reward beside the coin medal.
EXTRA_TIER_MEDALS = frozenset(f"medal_activity_{key}" for key in (
    "12side_04", "12side_12", "13d5_08", "13side_04", "13side_055", "17side_05", "25side_105", "27side_05",
    "29side_06", "29side_105", "35side_105", "38side_105", "42side_105", "44side_05", "46side_05",
))
REWARD_ID_PREFIX = "permanentMedal_"
GENERATED_PACING = (0.5, 0.41)  # tier I and II star shares for suites without a native trail
_SPECIAL_STAGE = re.compile(r"_sp\d+$")


@dataclass(frozen=True)
class PhaseRow:
    retro_id: str
    tier: str                      # "I" | "II" | "III"
    medal_id: str
    granted_ids: tuple[str, ...]   # medal_id, preceded by its base medal when it is a plating
    reward_id: str                 # REWARD_ID_PREFIX + medal_id
    star_count: int                # >= 1
    native_reward_id: str | None   # first stock row with starCount == star_count; None without a stock trail


@dataclass(frozen=True)
class SuitePhases:
    retro_id: str
    group_id: str
    source: str                    # "nativeTrail" | "generated"
    trail_start_time: int | None   # stock retroTrailList[rid].trailStartTime for nativeTrail, else None
    star_stage_ids: tuple[str, ...]  # sorted; stock trail stageList or the derived star stages
    totals: tuple[int, int, int]   # main, withoutChallenge, total
    rows: tuple[PhaseRow, ...]     # tier order, then suite.medals order


@dataclass(frozen=True)
class PhaseSelection:
    now: int                       # the single time snapshot the selection was computed at
    selected: tuple[str, ...]      # catalog retro ids in the permanent state at `now`; sorted, unique
    early: tuple[str, ...]         # sorted subset of selected: nativeTrail suites with now < trail_start_time
    next_change: int | None        # first timestamp > now at which selected or early may change; None if unknown


def _star_value(stage):
    return 1 if stage["difficulty"] in CHALLENGE_DIFFICULTIES else 3


def _star_stage_ids(retro_id, trail, stages):
    if trail is not None:
        return tuple(sorted({stage_id for _, stage_id in trail["stageList"]}))
    zones = _suite_zones(retro_id)
    return tuple(sorted(
        stage_id for stage_id, stage in stages
        if stage["zoneId"] in zones and not stage["isStoryOnly"] and stage["code"] != "IS-QT"
        and "-TR-" not in stage["code"] and not _SPECIAL_STAGE.search(stage_id)
    ))


def _suite_zones(retro_id):
    return {zone_id for zone_id, owner in const_json_loader[RETRO_TABLE]["zoneToRetro"] if owner == retro_id}


def _totals(retro_id, star_ids):
    stages = const_json_loader[RETRO_TABLE]["stageList"]
    zone_table = const_json_loader[ZONE_TABLE]["zones"]
    zones = _suite_zones(retro_id)
    index = {zone_id: zone_table[zone_id]["zoneIndex"] if zone_id in zone_table else None for zone_id in zones}
    first_zone = min(zones, key=lambda zone_id: (index[zone_id] is None, index[zone_id]))
    main = without_challenge = total = 0
    for stage_id in star_ids:
        if stage_id not in stages:
            continue
        stage = stages[stage_id]
        value = _star_value(stage)
        challenge = stage["difficulty"] in CHALLENGE_DIFFICULTIES
        total += value
        if not challenge:
            without_challenge += value
            if stage["zoneId"] == first_zone:
                main += value
    return main, without_challenge, total


def _ceil3(value):
    return -(-int(round(value * 1000)) // 3000) * 3


def _native_candidates(thresholds, totals):
    main, without_challenge, total = totals
    first = [value for value in thresholds if value <= main]
    tier_one = first[0] if first else thresholds[0] if thresholds else None
    second = [value for value in thresholds if main < value <= without_challenge]
    if second:
        tier_two = second[0]
    else:
        fallback = [value for value in thresholds if tier_one is not None and tier_one < value <= without_challenge]
        tier_two = fallback[0] if fallback else None
    third = [value for value in thresholds if without_challenge < value <= total]
    if third:
        tier_three = third[0]
    else:
        fallback = [value for value in thresholds if value <= total]
        tier_three = fallback[-1] if fallback else None
    return tier_one, tier_two, tier_three


def _generated_candidates(totals):
    main, without_challenge, total = totals
    pace_one, pace_two = GENERATED_PACING
    return _ceil3(main * pace_one), main + _ceil3((without_challenge - main) * pace_two), total


def _tier_medals(suite):
    medals = {
        tier: [rule["medalId"] for rule in suite.medals if rule["template"] == template and not rule["originMedal"]]
        for tier, template in TIER_TEMPLATES.items()
    }
    medals["III"] = [
        rule["medalId"] for rule in suite.medals
        if rule["medalId"] in medals["III"] or rule["medalId"] in EXTRA_TIER_MEDALS
    ]
    return medals


def _build_suite(suite: MedalSuite):
    retro_id = suite.retro_id
    trail = opening_retro_trail(retro_id)
    stages = const_json_loader[RETRO_TABLE]["stageList"]
    star_ids = _star_stage_ids(retro_id, trail, stages)
    totals = _totals(retro_id, star_ids)
    stock_rows = [row for _, row in trail["trailRewardList"]] if trail is not None else []
    if trail is not None:
        candidates = _native_candidates(sorted({row["starCount"] for row in stock_rows}), totals)
    else:
        candidates = _generated_candidates(totals)

    medals = _tier_medals(suite)
    origins = {rule["medalId"]: rule["originMedal"] for rule in suite.medals}
    rows = []
    previous = None
    for tier, threshold in zip(PHASE_TIERS, candidates):
        if not medals[tier]:
            continue
        if (
            threshold is None or threshold < 1 or threshold > totals[2]
            or (previous is not None and threshold <= previous)
        ):
            continue
        native = next((row["trailRewardId"] for row in stock_rows if row["starCount"] == threshold), None)
        for medal_id in medals[tier]:
            granted = (origins[medal_id], medal_id) if origins[medal_id] else (medal_id,)
            rows.append(PhaseRow(retro_id, tier, medal_id, granted, REWARD_ID_PREFIX + medal_id, threshold, native))
        previous = threshold
    return SuitePhases(
        retro_id, suite.group_id, "nativeTrail" if trail is not None else "generated",
        trail["trailStartTime"] if trail is not None else None, star_ids, totals, tuple(rows),
    )


@cache
def phase_catalog() -> Mapping[str, SuitePhases]:
    return {retro_id: _build_suite(suite) for retro_id, suite in permanent_medal_catalog().items()}


def suite_phases(retro_id: str) -> SuitePhases | None:
    return phase_catalog().get(retro_id)


def phase_row(retro_id: str, reward_id: str) -> PhaseRow | None:
    phases = suite_phases(retro_id)
    if phases is not None:
        return next((row for row in phases.rows if row.reward_id == reward_id), None)


def native_phase_rows(retro_id: str, native_reward_id: str) -> tuple[PhaseRow, ...]:
    phases = suite_phases(retro_id)
    if phases is None:
        return ()
    return tuple(row for row in phases.rows if row.native_reward_id == native_reward_id)


@cache
def phase_catalog_digest() -> str:
    rows = [
        [row.retro_id, row.tier, row.medal_id, row.reward_id, row.star_count, row.native_reward_id]
        for retro_id, phases in sorted(phase_catalog().items()) for row in phases.rows
    ]
    return hashlib.sha256(json.dumps(rows, separators=(",", ":")).encode()).hexdigest()


def suite_early(retro_id: str, now: int) -> bool:
    phases = suite_phases(retro_id)
    return phases is not None and phases.source == "nativeTrail" and now < phases.trail_start_time


def phase_selection(now: int, window: ReopenWindow | None) -> PhaseSelection:
    selected = []
    changes = []
    for retro_id, suite in permanent_medal_catalog().items():
        state = availability.suite_availability(suite, now, reopen=window)
        if state.permanent:
            selected.append(retro_id)
        if state.next_change is not None:
            changes.append(state.next_change)
    selected.sort()
    early = tuple(retro_id for retro_id in selected if suite_early(retro_id, now))
    changes.extend(phase_catalog()[retro_id].trail_start_time for retro_id in early)
    return PhaseSelection(now, tuple(selected), early, min(changes, default=None))
