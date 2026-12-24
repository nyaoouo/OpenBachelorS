import json
import logging

from ..const.filepath import ENEMY_HANDBOOK_TABLE, STAGE_TABLE
from ..util.const_json_loader import const_json_loader
from ..util.helper import encode_stage_id
from ..char_build.equipment import opening_battle_stats


FIXED_ENCOUNTERS = "data/opening_enemy_fixed_encounters.json"
logger = logging.getLogger(__name__)


def battle_enemy_encounters(summary):
    statistics = opening_battle_stats(summary).get("enemyStats")
    if not isinstance(statistics, list):
        return set()

    encountered = set()
    for row in statistics:
        if not isinstance(row, dict) or not isinstance(row.get("Key"), dict):
            continue
        key, value = row["Key"], row.get("Value")
        if key.get("counterType") not in ("ENCOUNTER", 3) or type(value) is not int or value <= 0:
            continue
        enemy_id = key.get("enemyId")
        if isinstance(enemy_id, str):
            encountered.add(enemy_id)
    return encountered


def record_opening_enemy_encounters(player_data, stage_id, summary):
    register_enemy_encounters(player_data, stage_id, battle_enemy_encounters(summary))


def register_enemy_encounters(player_data, stage_id, encountered):
    definitions = const_json_loader[ENEMY_HANDBOOK_TABLE]["enemyData"]
    encountered = {
        enemy_id for enemy_id in encountered
        if isinstance(enemy_id, str) and enemy_id in definitions and not definitions[enemy_id]["hideInHandbook"]
    }
    if not encountered:
        return

    archive = player_data["dexNav"]["enemy"]
    enemies = archive["enemies"]
    for enemy_id in sorted(encountered):
        if enemy_id not in enemies or enemies[enemy_id] <= 0:
            enemies[enemy_id] = 1

    stages = archive["stage"]
    stage_enemies = stages[stage_id].copy() if stage_id in stages else []
    new_enemies = encountered.difference(stage_enemies)
    if new_enemies:
        stages[stage_id] = stage_enemies + sorted(new_enemies)


def backfill_opening_enemy_archive(player_data):
    archive = player_data["dexNav"]["enemy"]
    for stage_id, enemy_ids in archive["stage"].copy().items():
        if isinstance(enemy_ids, list):
            register_enemy_encounters(player_data, stage_id, enemy_ids)

    if player_data.opening_profile_path is None or FIXED_ENCOUNTERS not in const_json_loader:
        return
    stages = player_data["dungeon"]["stages"]
    current = const_json_loader[STAGE_TABLE]["stages"]
    replay_dir = player_data.opening_profile_path.parent / "replay"
    for stage_id, evidence in const_json_loader[FIXED_ENCOUNTERS]:
        if stage_id not in stages or stages[stage_id]["state"] < 2 or stage_id not in current:
            continue
        level_id = evidence["levelId"]
        if current[stage_id]["levelId"] != level_id:
            continue
        path = replay_dir / f"{encode_stage_id(stage_id)}.json"
        try:
            metadata = json.loads(path.read_text(encoding="utf-8"))["journal"]["metadata"]
            killed, missed = metadata["killedEnemiesCnt"], metadata["missedEnemiesCnt"]
        except FileNotFoundError:
            continue
        except (OSError, ValueError, KeyError, TypeError) as error:
            logger.warning("Unable to recover the enemy archive from replay %s: %s", stage_id, error)
            continue
        if (
            metadata.get("stageId") == stage_id and metadata.get("levelId") == level_id
            and metadata.get("gameResult") == 1 and type(killed) is int and type(missed) is int
            and min(killed, missed) >= 0 and killed + missed == evidence["enemyTotal"]
        ):
            register_enemy_encounters(player_data, stage_id, evidence["enemies"].copy())
