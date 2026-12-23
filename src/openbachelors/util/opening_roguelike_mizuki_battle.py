import json
import logging
from base64 import b64decode
from io import BytesIO
from zipfile import BadZipFile, ZipFile

from .helper import decode_battle_log
from .opening_equipment import opening_battle_stats
from .opening_roguelike_items import available_run_relics
from .opening_roguelike_phantom_mizuki_squads import squad_buff_fields
from .run_random import choice, random


logger = logging.getLogger(__name__)

BATTLE_DICE_TOKENS = frozenset({"trap_067_dice", "trap_088_dice2", "trap_089_dice3"})
DICE_ITEM = "rogue_2_dice"
# V079 has no contents or odds for these pools; the chances only follow "has" and "higher" in the squad text.
EXTRA_DROP_CHANCE = {"deepsea_1": 0.3, "deepsea_2": 0.45, "idealism": 0.45}


def issued_battle_dice(battle):
    for _, buff in battle["unKeepBuff"]:
        if buff["key"] != "misc_insert_token_card":
            continue
        fields = {field["key"]: field for _, field in buff["blackboard"]}
        if fields["token_key"]["valueStr"] in BATTLE_DICE_TOKENS:
            return fields["token_key"]["valueStr"], int(fields["cnt"]["value"])
    return None


def spent_battle_dice(payload, token_key):
    """Count dice deployments in the battle log; a missing or malformed log counts as none."""
    if "battleLog" not in payload:
        return 0
    try:
        with ZipFile(BytesIO(b64decode(payload["battleLog"]))) as archive:
            logs = json.loads(archive.read(archive.infolist()[0]))["journal"]["logs"]
        return sum(
            1 for entry in logs
            if entry["op"] in (0, "SPAWN") and entry["signiture"]["charId"] == token_key
        )
    except (BadZipFile, IndexError, KeyError, TypeError, ValueError):
        return 0


def battle_journal(payload):
    """Journal of the submitted battle report, or None when it is missing or malformed."""
    if "battleLog" not in payload:
        return None
    try:
        with ZipFile(BytesIO(b64decode(payload["battleLog"]))) as archive:
            return json.loads(archive.read(archive.infolist()[0]))["journal"]
    except (BadZipFile, IndexError, KeyError, TypeError, ValueError):
        return None


def extra_battle_relic(theme, current, groups):
    pool_id = next((fields["id"]["valueStr"] for fields in squad_buff_fields(theme, current, "drop_extra_pool")), None)
    if pool_id not in EXTRA_DROP_CHANCE or random() >= EXTRA_DROP_CHANCE[pool_id]:
        return None
    shown = {item["id"] for group in groups for item in group["items"]}
    relics = available_run_relics(theme, current["inventory"], grade=current["game"]["modeGrade"])
    pool = [item_id for item_id, _ in relics if item_id not in shown]
    return choice(pool) if pool else None


def reported_counter(player_data, payload, suffix):
    """Sum of the battle counters `SIMPLE,<operator>,<suffix>` in the encrypted report; 0 when it is unreadable."""
    if "data" not in payload:
        return 0
    try:
        counters = opening_battle_stats(decode_battle_log(player_data, payload["data"])).get("extraBattleInfo") or {}
        return sum(value for key, value in counters.items() if key.endswith(f",{suffix}") and type(value) is int)
    except (AttributeError, KeyError, TypeError, ValueError, RecursionError) as error:
        logger.warning("Unreadable battle stats in the relic counter data: %s", type(error).__name__)
        return 0
