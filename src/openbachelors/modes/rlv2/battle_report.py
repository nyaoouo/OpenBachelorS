"""Shared observations from the submitted battle report."""
import json
import logging
from base64 import b64decode
from io import BytesIO
from zipfile import BadZipFile, ZipFile

from ...util.helper import decode_battle_log
from ...char_build.equipment import opening_battle_stats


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
