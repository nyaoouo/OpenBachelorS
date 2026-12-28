"""Shared observations from the submitted battle report."""
import json
import logging
from base64 import b64decode
from io import BytesIO
from math import isfinite
from zipfile import BadZipFile, ZipFile

from ...util.helper import decode_battle_log
from ...char_build.equipment import (
    NON_OPERATOR_PROFESSIONS, battle_counter, battle_member_definition, battle_stats,
)
from ...special_operator import watched_events


# The existing warning category is kept for log filters.
logger = logging.getLogger("openbachelors.modes.rlv2.rogue_2.battle")


def battle_journal(payload):
    """Journal of the submitted battle report, or None when it is missing or malformed."""
    if "battleLog" not in payload:
        return None
    try:
        with ZipFile(BytesIO(b64decode(payload["battleLog"]))) as archive:
            return json.loads(archive.read(archive.infolist()[0]))["journal"]
    except (BadZipFile, IndexError, KeyError, TypeError, ValueError):
        return None


# The operations of a journal, by the number or the name the client writes.
DEPLOYED, SKILL_USED = (0, "SPAWN"), (2, "SKILL")


def logged_characters(journal, operation):
    """The character ids of the logged actions of one operation, in order."""
    return [entry["signiture"]["charId"] for entry in journal["logs"] if entry["op"] in operation]


def reported_counter(player_data, payload, suffix):
    """Sum of the battle counters `SIMPLE,<operator>,<suffix>` in the encrypted report; 0 when it is unreadable."""
    if "data" not in payload:
        return 0
    try:
        counters = battle_stats(decode_battle_log(player_data, payload["data"])).get("extraBattleInfo") or {}
        return sum(value for key, value in counters.items() if key.endswith(f",{suffix}") and type(value) is int)
    except (AttributeError, KeyError, TypeError, ValueError, RecursionError) as error:
        logger.warning("Unreadable battle stats in the relic counter data: %s", type(error).__name__)
        return 0


def report_stats(player_data, payload, stage_id, won):
    """Statistics of the encrypted report which belongs to this finish, {} when there are none."""
    data = payload.get("data")
    if not isinstance(data, str):
        return {}
    metadata = None
    if "battleLog" in payload:
        journal = battle_journal(payload)
        metadata = journal.get("metadata") if isinstance(journal, dict) else None
        if not isinstance(metadata, dict) or metadata.get("stageId") != stage_id:
            return {}
    try:
        summary = decode_battle_log(player_data, data)
    except (ValueError, RecursionError):
        return {}
    if not isinstance(summary, dict):
        return {}
    outcome = summary.get("completeState")
    if type(outcome) is not int or outcome not in (1, 2, 3) or (outcome >= 2) != won:
        return {}
    stats = battle_stats(summary)
    reported = summary.get("stageId")
    if metadata is None:
        return stats if reported == stage_id else {}
    # The data may carry an empty stageId; then the totals of both reports of the finish must agree.
    if reported not in ("", stage_id):
        return {}
    total, journal_total = stats.get("killedEnemiesCnt"), metadata.get("killedEnemiesCnt")
    if reported == "" or (total is not None and journal_total is not None):
        if type(total) is not int or type(journal_total) is not int or total < 0 or total != journal_total:
            return {}
    return stats


def _counters(rows):
    for row in rows if isinstance(rows, list) else ():
        key = row.get("Key") if isinstance(row, dict) else None
        if not isinstance(key, dict):
            continue
        counter, count = key.get("counterType"), row.get("Value")
        if type(counter) in (str, int) and type(count) is int and count > 0:
            yield key, counter, count


def enemy_totals(stats, *counters):
    """{enemy id: count} of the valid enemy counters named, such as "HP_ZERO" and 0."""
    totals = {}
    for key, counter, count in _counters(stats.get("enemyStats")):
        enemy_id, invalid = key.get("enemyId"), key.get("isInvalidKilled", 0)
        if type(invalid) is int and invalid == 0 and isinstance(enemy_id, str) and enemy_id and counter in counters:
            # The counters do not identify single enemies, and a fall can also take the life to zero.
            totals[enemy_id] = max(totals.get(enemy_id, 0), count)
    return totals


def escaped(stats):
    """How many enemies reached the goal; an enemy ends in one of the two ways only."""
    return sum(
        sum(enemy_totals(stats, *names).values()) for names in (("REACH_EXIT", 2), ("DEADLIKE_REACH_EXIT", 4))
    )


def _operator(char_id):
    actor = battle_member_definition(char_id)
    return actor is not None and actor["profession"] not in NON_OPERATOR_PROFESSIONS


def deployments(payload, stats):
    """How often operators were deployed, by the journal and else by the statistics."""
    journal = battle_journal(payload)
    logs = journal.get("logs") if isinstance(journal, dict) else None
    total = sum(
        isinstance(entry, dict) and (entry.get("op") == "SPAWN" or type(entry.get("op")) is int and entry["op"] == 0)
        and isinstance(entry.get("signiture"), dict) and _operator(entry["signiture"].get("charId"))
        for entry in (logs if isinstance(logs, list) else ())
    )
    return total or sum(
        count for key, counter, count in _counters(stats.get("charStats"))
        if counter in ("SPAWN", 0) and _operator(key.get("charId"))
    )


def unit_deaths(stats, char_id):
    """How often a unit of the player's side, such as a trap or a token, died in the battle."""
    return sum(
        count for key, counter, count in _counters(stats.get("charStats"))
        if counter in ("DEAD", 1) and key.get("charId") == char_id
    )


def skill_uses(stats, char_id):
    """How often a unit of the player's side, such as a trap, started a skill."""
    return battle_counter(stats, "skillTrigStats", charId=char_id)


def common_battle_facts(player_data, payload, stage_id, *, won, damage):
    """perfect, deployments, enemyKills and escaped of an accepted battle, as far as its report says them."""
    facts, stats = {}, report_stats(player_data, payload, stage_id, won)
    journal = battle_journal(payload) if "battleLog" in payload else None
    metadata = journal.get("metadata") if isinstance(journal, dict) else None
    if "battleLog" in payload:
        result = metadata.get("gameResult") if isinstance(metadata, dict) else None
        if type(result) is not int or metadata.get("stageId") != stage_id or (result == 1) != won:
            return facts
        if won and type(metadata.get("remainingLifePoint")) is int and damage is not None:
            facts["perfect"] = damage == 0
    if count := deployments(payload, stats):
        facts["deployments"] = count
    if kills := enemy_totals(stats, "HP_ZERO", "FALLDOWN", 0, 1):
        facts["enemyKills"] = kills
    if left := escaped(stats):
        facts["escaped"] = left
    if events := named_events(player_data, payload, stage_id, won, watched_events(stage_id)):
        facts["events"] = events
    return facts


def named_events(player_data, payload, stage_id, won, names):
    """{name: count} of the watched events the report holds, under keys `...,<name>`."""
    if not names:
        return {}
    reported = report_events(player_data, payload, stage_id, won)
    totals = {name: sum(count for key, count in reported.items() if key.split(",")[-1] == name) for name in names}
    return {name: total for name, total in totals.items() if total}


def report_events(player_data, payload, stage_id, won):
    """The events of the accepted report, {key of extraBattleInfo: positive count}."""
    events = report_stats(player_data, payload, stage_id, won).get("extraBattleInfo")
    if not isinstance(events, dict):
        return {}
    return {key: count for key, count in events.items() if type(count) is int and count > 0}


def hp_ratios(events, enemy_id):
    """The shares of life logged for an enemy, from the keys `ATTRIBUTE,<enemy>,HP_RATIO,<ratio>`."""
    for key in events:
        parts = key.split(",")
        if len(parts) == 4 and parts[:3] == ["ATTRIBUTE", enemy_id, "HP_RATIO"]:
            try:
                ratio = float(parts[3])
            except ValueError:
                continue
            if isfinite(ratio) and ratio >= 0:
                yield ratio


def duel_result(player_data, payload, stage_id, won):
    """(group, result) of a duel report, or None; groups are left to right, results 1 lost, 2 time up, 3 won."""
    for key in report_events(player_data, payload, stage_id, won):
        fields = key.split(",")
        if (
            len(fields) == 4 and fields[0] == "DETAILED" and fields[3] == "rlv2_duel_result"
            and fields[1] in ("1", "2", "3") and fields[2] in ("1", "2", "3")
        ):
            return int(fields[1]), int(fields[2])
    return None
