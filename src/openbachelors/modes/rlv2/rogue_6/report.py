from ....const.filepath import ROGUELIKE_TOPIC_TABLE
from ....util.const_json_loader import const_json_loader
from ....util.helper import decode_battle_log
from ....char_build.equipment import NON_OPERATOR_PROFESSIONS, battle_member_definition, opening_battle_stats
from .ending_4 import sun_explorers
from ..battle_report import battle_journal


def _battle_stats(player_data, payload, stage_id, won, metadata, *, require_stage=False):
    data = payload.get("data")
    if not isinstance(data, str):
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
    stats = opening_battle_stats(summary)
    reported = summary.get("stageId")
    if require_stage and reported != stage_id:
        return {}
    if metadata is None:
        return stats if reported == stage_id else {}

    # Blackflow's data can carry an empty stageId and an all-zero battleId. Use the
    # accepted journal from the same finish and require matching totals in that case.
    if reported not in ("", stage_id) or metadata.get("stageId") != stage_id:
        return {}
    total = stats.get("killedEnemiesCnt")
    journal_total = metadata.get("killedEnemiesCnt")
    if reported == "" or (total is not None and journal_total is not None):
        if type(total) is not int or type(journal_total) is not int or total < 0 or total != journal_total:
            return {}
    return stats


def _operator(char_id):
    actor = battle_member_definition(char_id)
    return actor is not None and actor["profession"] not in NON_OPERATOR_PROFESSIONS


def _reported_deployments(logs):
    total = 0
    for entry in logs if isinstance(logs, list) else ():
        if not isinstance(entry, dict):
            continue
        op = entry.get("op")
        actor = entry.get("signiture")
        if op == "SPAWN" or (type(op) is int and op == 0):
            if isinstance(actor, dict) and _operator(actor.get("charId")):
                total += 1
    return total


def _counters(rows):
    for row in rows if isinstance(rows, list) else ():
        key = row.get("Key") if isinstance(row, dict) else None
        if not isinstance(key, dict):
            continue
        counter = key.get("counterType")
        count = row.get("Value")
        if type(counter) in (str, int) and type(count) is int and count > 0:
            yield key, counter, count


def blackflow_frostcrystal_defeat(payload, stage_id):
    journal = battle_journal(payload) if "battleLog" in payload else None
    metadata = journal.get("metadata") if isinstance(journal, dict) else None
    if not isinstance(metadata, dict) or metadata.get("stageId") != stage_id:
        return False
    outcome = metadata.get("gameResult")
    life = metadata.get("remainingLifePoint")
    # The client journal reports GameResult.LOSE as 2 and NOT_YET as 0.
    return type(outcome) is int and outcome == 2 and type(life) is int and life == 0


def blackflow_battle_facts(player_data, payload, stage_id, *, won, damage, remaining_hp):
    """Additional facts for a battle_finish already accepted by the current run."""
    facts = {}
    metadata = None
    deployments = 0
    if "battleLog" in payload:
        journal = battle_journal(payload)
        metadata = journal.get("metadata") if isinstance(journal, dict) else None
        if not isinstance(metadata, dict) or metadata.get("stageId") != stage_id:
            return {}
        result = metadata.get("gameResult")
        if type(result) is not int or (result == 1) != won:
            return {}
        deployments = _reported_deployments(journal.get("logs"))
        if (
            won and type(metadata.get("remainingLifePoint")) is int and type(remaining_hp) is int
            and remaining_hp > 0 and type(damage) is int and damage >= 0
        ):
            facts["perfect"] = damage == 0

    stats = _battle_stats(player_data, payload, stage_id, won, metadata)
    if not deployments:
        deployments = sum(
            count for key, counter, count in _counters(stats.get("charStats"))
            if counter in ("SPAWN", 0) and _operator(key.get("charId"))
        )
    if deployments:
        facts["deployments"] = deployments

    kills = {}
    for key, counter, count in _counters(stats.get("enemyStats")):
        enemy_id = key.get("enemyId")
        invalid = key.get("isInvalidKilled", 0)
        if type(invalid) is not int or invalid != 0:
            continue
        if isinstance(enemy_id, str) and enemy_id and counter in ("HP_ZERO", "FALLDOWN", 0, 1):
            # The counters do not identify individual enemies. A fall can also reduce HP to zero.
            kills[enemy_id] = max(kills.get(enemy_id, 0), count)
    if kills:
        facts["enemyKills"] = kills
    return facts


def blackflow_sun_observation(player_data, payload, stage_id, metadata, expected_seed):
    if (
        not sun_explorers(stage_id) or metadata.get("stageId") != stage_id
        or type(metadata.get("gameResult")) is not int or metadata["gameResult"] != 1
    ):
        return None
    # journal.randomSeed is independent of the seed on the active BATTLE pending.
    current = player_data["rlv2"]["current"]
    pending = current["player"]["pending"]
    if current["game"]["theme"] != "rogue_6" or not len(pending) or pending[0]["type"] != "BATTLE":
        return None
    battle = pending[0]["content"]["battle"]
    if (
        battle["state"] != 1 or type(battle["seed"]) is not int or battle["seed"] != expected_seed
        or ("stageId" in battle and battle["stageId"] != stage_id)
    ):
        return None
    stats = _battle_stats(player_data, payload, stage_id, True, metadata, require_stage=True)
    if not stats:
        return None
    events = stats.get("extraBattleInfo", {})
    if not isinstance(events, dict):
        return None
    constants = const_json_loader[ROGUELIKE_TOPIC_TABLE]["modules"]["rogue_6"]["gridZone"]["moduleConsts"]
    exited = constants["shadvrAliveEventId"]
    killed = constants["shadvrDieEventId"]
    deaths = {
        key.get("charId") for key, counter, _ in _counters(stats.get("charStats"))
        if counter in ("DEAD", 1) and isinstance(key.get("charId"), str)
    }
    observation = None
    for actor, skill in sun_explorers(stage_id):
        exit_count = events.get(f"SIMPLE,{actor},{exited}", 0)
        death_count = events.get(f"SIMPLE,{actor},{killed}", 0)
        if any(type(value) is not int or value < 0 for value in (exit_count, death_count)):
            return None
        dead = actor in deaths or death_count > 0
        if not exit_count and not dead:
            continue
        if observation is not None or (exit_count and dead):
            return None
        observation = {"actorId": actor, "alive": not dead, "skillId": None if dead else skill}
    return observation


def blackflow_shop_loot(player_data, payload, stage_id):
    """Safes taken in a won battle against the merchant, and whether he left with ingots."""
    metadata = None
    if "battleLog" in payload:
        journal = battle_journal(payload)
        metadata = journal.get("metadata") if isinstance(journal, dict) else None
        if not isinstance(metadata, dict):
            return 0, False
    stats = _battle_stats(player_data, payload, stage_id, True, metadata)
    events = stats.get("extraBattleInfo")
    rows = [
        (key, count) for key, count in (events.items() if isinstance(events, dict) else ())
        if key.startswith("SIMPLE,") and type(count) is int and count > 0
    ]
    safes = sum(count for key, count in rows if key.endswith(",trap_shchst_get"))
    return safes, any(key.endswith(",enemy_shcan_exit") for key, _ in rows)


def blackflow_duel_result(player_data, payload, stage_id, *, won):
    """(group, result) of a duel report, or None; groups are left to right, results 1 lost, 2 time up, 3 won."""
    metadata = None
    if "battleLog" in payload:
        journal = battle_journal(payload)
        metadata = journal.get("metadata") if isinstance(journal, dict) else None
        if not isinstance(metadata, dict):
            return None
    events = _battle_stats(player_data, payload, stage_id, won, metadata).get("extraBattleInfo")
    for key, count in events.items() if isinstance(events, dict) else ():
        fields = key.split(",")
        if (
            len(fields) == 4 and fields[0] == "DETAILED" and fields[3] == "rlv2_duel_result"
            and fields[1] in ("1", "2", "3") and fields[2] in ("1", "2", "3") and type(count) is int and count > 0
        ):
            return int(fields[1]), int(fields[2])
    return None
