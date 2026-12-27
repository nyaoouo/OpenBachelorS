import json
from base64 import b64decode
from io import BytesIO
from zipfile import BadZipFile, ZipFile


BATTLE_DICE_TOKENS = frozenset({"trap_067_dice", "trap_088_dice2", "trap_089_dice3"})
DICE_ITEM, KEY_ITEM = "rogue_2_dice", "rogue_2_key"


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
